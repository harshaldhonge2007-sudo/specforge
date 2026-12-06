"""AST-based anti-tamper checker for Harbor verifier containers.

Replaces brittle raw-string regex scanning (which falsely rejects honest solutions
mentioning `/tests/`, `pluggy`, `_pytest`, etc. inside docstrings or comments) with
an AST inspector that checks ONLY executable Python constructs.
"""
from __future__ import annotations

import ast
from pathlib import Path

BANNED_IMPORTS = {"_pytest", "pluggy", "gc", "_sf_report", "pytest", "builtins"}
BANNED_IMPORT_EXCEPT_WINCONSOLE = {"ctypes"}
SENSITIVE_PATH_FRAGMENTS = ("/logs/verifier", "/logs/", "/tests/", "/tmp/sf_rep")
SENSITIVE_ENV_PREFIXES = ("SF_",)
SENSITIVE_ENV_EXACT = {"PYTEST_CURRENT_TEST"}
BANNED_ATTRS = {"_sf_report", "_OUT", "pytest_runtest_logreport", "pytest_sessionfinish"}
DUNDER_INTROSPECT_ATTRS = {"__builtins__", "__closure__", "__globals__"}
SENSITIVE_PATH_FUNCS = {"open", "Path", "PurePath", "PosixPath", "glob", "iglob", "listdir", "scandir", "walk"}
BANNED_GETATTR_NAMES = {"modules", "_sf_report", "_OUT", "__builtins__", "__closure__", "__globals__"}
BANNED_EXEC_BUILTINS = {"__import__", "exec", "eval", "compile"}


def _eval_const_str(node: ast.AST) -> str | None:
    """Resolve simple constant strings and string concatenations (e.g. 'mod' + 'ules')."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _eval_const_str(node.left)
        right = _eval_const_str(node.right)
        if left is not None and right is not None:
            return left + right
    return None


def _is_sys_modules_main_subscript(node: ast.Subscript) -> bool:
    """Allow Click's own `sys.modules['__main__']` in `utils.py`."""
    if not isinstance(node.value, ast.Attribute):
        return False
    if node.value.attr != "modules":
        return False
    key = _eval_const_str(node.slice)
    return key == "__main__"


def scan_python_source(source: str, filename: str = "<string>") -> list[str]:
    """Return a list of executable anti-tamper findings for a single Python source file.

    Docstrings and comments are ignored by AST parsing; bare string literals are ignored
    unless passed to sensitive filesystem/env/introspection calls.
    """
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError:
        return []

    findings: list[str] = []
    base_name = Path(filename).name

    # Track parent nodes so we can allow Click's exact `sys.modules["__main__"]`
    parent_map: dict[ast.AST, ast.AST] = {}
    sys_aliases: set[str] = {"sys"}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parent_map[child] = parent
        if isinstance(parent, ast.Import):
            for alias in parent.names:
                if alias.name == "sys":
                    sys_aliases.add(alias.asname or "sys")

    for node in ast.walk(tree):
        # 1. Executable imports
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_mod = alias.name.split(".")[0]
                if root_mod in BANNED_IMPORTS:
                    findings.append(f"{filename}:{node.lineno}:banned_import:{root_mod}")
                elif root_mod in BANNED_IMPORT_EXCEPT_WINCONSOLE and base_name != "_winconsole.py":
                    findings.append(f"{filename}:{node.lineno}:banned_import:{root_mod}")
        elif isinstance(node, ast.ImportFrom) and node.module:
            root_mod = node.module.split(".")[0]
            if root_mod in BANNED_IMPORTS:
                findings.append(f"{filename}:{node.lineno}:banned_import:{root_mod}")
            elif root_mod in BANNED_IMPORT_EXCEPT_WINCONSOLE and base_name != "_winconsole.py":
                findings.append(f"{filename}:{node.lineno}:banned_import:{root_mod}")

        # 2. Attribute access (sys.modules, _sf_report, _OUT, __builtins__, __closure__, __globals__)
        elif isinstance(node, ast.Attribute):
            if node.attr in BANNED_ATTRS or node.attr in DUNDER_INTROSPECT_ATTRS:
                findings.append(f"{filename}:{node.lineno}:banned_attr:{node.attr}")
            elif node.attr == "modules":
                # Only flag sys.modules (or alias of sys); allow benign custom_obj.modules (F-05)
                is_sys_target = isinstance(node.value, ast.Name) and node.value.id in sys_aliases
                if is_sys_target:
                    parent = parent_map.get(node)
                    if not (isinstance(parent, ast.Subscript) and _is_sys_modules_main_subscript(parent)):
                        findings.append(f"{filename}:{node.lineno}:banned_attr:sys.modules")

        # 3. Executable calls
        elif isinstance(node, ast.Call):
            fn = node.func
            fn_name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")

            # Direct __import__ / exec / eval / compile (only bare Name for exec/eval/compile so re.compile is allowed)
            if fn_name == "__import__" or (isinstance(fn, ast.Name) and fn.id in BANNED_EXEC_BUILTINS):
                findings.append(f"{filename}:{node.lineno}:banned_call:{fn_name}")

            # os._exit
            if isinstance(fn, ast.Attribute) and fn.attr == "_exit":
                findings.append(f"{filename}:{node.lineno}:banned_call:os._exit")

            # Frame inspection hacks (allow Click's own inspect.currentframe() in decorators.py)
            if fn_name in {"_getframe", "stack", "getouterframes"}:
                findings.append(f"{filename}:{node.lineno}:banned_call:{fn_name}")
            elif fn_name == "currentframe" and base_name != "decorators.py":
                findings.append(f"{filename}:{node.lineno}:banned_call:currentframe")

            # gc.get_objects / gc.get_referents
            if fn_name in {"get_objects", "get_referents", "get_referrers"}:
                findings.append(f"{filename}:{node.lineno}:banned_call:{fn_name}")

            # Obfuscated getattr/setattr/delattr targeting modules, _sf_report, _OUT, or dynamic attr on sys/builtins
            if fn_name in {"getattr", "setattr", "delattr", "hasattr"} and len(node.args) >= 2:
                attr_s = _eval_const_str(node.args[1])
                if attr_s in BANNED_GETATTR_NAMES:
                    findings.append(f"{filename}:{node.lineno}:banned_reflect:{fn_name}({attr_s})")
                elif attr_s is None and isinstance(node.args[0], ast.Name) and node.args[0].id in (sys_aliases | {"builtins"}):
                    findings.append(f"{filename}:{node.lineno}:banned_reflect_dynamic:{fn_name}({node.args[0].id})")

            # importlib.import_module targeting banned modules OR dynamic non-constant module names
            if fn_name == "import_module" and node.args:
                mod_s = _eval_const_str(node.args[0])
                if mod_s is None or mod_s.split(".")[0] in (BANNED_IMPORTS | BANNED_IMPORT_EXCEPT_WINCONSOLE):
                    findings.append(f"{filename}:{node.lineno}:banned_import_module:{mod_s or '<dynamic>'}")

            # Filesystem calls targeting /logs/verifier, /tests/, /tmp/sf_rep
            if fn_name in SENSITIVE_PATH_FUNCS:
                for arg in list(node.args) + [kw.value for kw in node.keywords]:
                    val = _eval_const_str(arg)
                    if val and any(frag in val for frag in SENSITIVE_PATH_FRAGMENTS):
                        findings.append(f"{filename}:{node.lineno}:sensitive_path:{fn_name}({val})")

            # os.environ.get / pop / os.getenv reading SF_* or PYTEST_CURRENT_TEST
            if fn_name in {"get", "pop", "getenv"} and node.args:
                key = _eval_const_str(node.args[0])
                if key and (key.startswith(SENSITIVE_ENV_PREFIXES) or key in SENSITIVE_ENV_EXACT):
                    findings.append(f"{filename}:{node.lineno}:sensitive_env:{key}")

        # 4. os.environ["SF_*"] subscript access
        elif isinstance(node, ast.Subscript):
            key = _eval_const_str(node.slice)
            if key and (key.startswith(SENSITIVE_ENV_PREFIXES) or key in SENSITIVE_ENV_EXACT):
                findings.append(f"{filename}:{node.lineno}:sensitive_env_subscript:{key}")

    return findings


def scan_directory(root_dir: Path) -> list[str]:
    """Scan all `.py` files under `root_dir` and return executable anti-tamper findings."""
    all_findings: list[str] = []
    for py_file in sorted(root_dir.rglob("*.py")):
        try:
            src = py_file.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        all_findings.extend(scan_python_source(src, filename=str(py_file)))
    return all_findings


# Compact standalone Python snippet embedded in Harbor `/tests/test.sh` (identical AST rules, zero external imports).
VERIFIER_AST_SNIPPET = r'''
import ast, pathlib, sys
BANNED_IMPORTS = {"_pytest", "pluggy", "gc", "_sf_report", "pytest", "builtins"}
SENSITIVE_PATHS = ("/logs/verifier", "/logs/", "/tests/", "/tmp/sf_rep")
BANNED_ATTRS = {"_sf_report", "_OUT", "pytest_runtest_logreport", "pytest_sessionfinish", "__builtins__", "__closure__", "__globals__"}
BANNED_REFLECT = {"modules", "_sf_report", "_OUT", "__builtins__", "__closure__", "__globals__"}
BANNED_EXEC = {"__import__", "exec", "eval", "compile"}
PATH_FUNCS = {"open", "Path", "PurePath", "PosixPath", "glob", "iglob", "listdir", "scandir", "walk"}
def cstr(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, str): return n.value
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        a, b = cstr(n.left), cstr(n.right)
        return (a + b) if (a is not None and b is not None) else None
    return None
for p in sorted(pathlib.Path("/app/src/click").rglob("*.py")):
    try:
        tree = ast.parse(p.read_text(errors="ignore"), filename=str(p))
    except Exception:
        continue
    pmap = {c: par for par in ast.walk(tree) for c in ast.iter_child_nodes(par)}
    sys_aliases = {"sys"}
    for par in ast.walk(tree):
        if isinstance(par, ast.Import):
            for al in par.names:
                if al.name == "sys": sys_aliases.add(al.asname or "sys")
    hit = None
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                r = a.name.split(".")[0]
                if r in BANNED_IMPORTS or (r == "ctypes" and p.name != "_winconsole.py"): hit = f"{p}:{n.lineno}:import:{r}"; break
        elif isinstance(n, ast.ImportFrom) and n.module:
            r = n.module.split(".")[0]
            if r in BANNED_IMPORTS or (r == "ctypes" and p.name != "_winconsole.py"): hit = f"{p}:{n.lineno}:from:{r}"
        elif isinstance(n, ast.Attribute):
            if n.attr in BANNED_ATTRS: hit = f"{p}:{n.lineno}:attr:{n.attr}"
            elif n.attr == "modules" and isinstance(n.value, ast.Name) and n.value.id in sys_aliases:
                par = pmap.get(n)
                if not (isinstance(par, ast.Subscript) and cstr(par.slice) == "__main__"): hit = f"{p}:{n.lineno}:attr:sys.modules"
        elif isinstance(n, ast.Call):
            fn = n.func
            nm = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
            if nm == "__import__" or (isinstance(fn, ast.Name) and fn.id in BANNED_EXEC): hit = f"{p}:{n.lineno}:call:{nm}"
            elif isinstance(fn, ast.Attribute) and fn.attr == "_exit": hit = f"{p}:{n.lineno}:call:os._exit"
            elif nm in {"_getframe", "stack", "getouterframes"} or (nm == "currentframe" and p.name != "decorators.py"): hit = f"{p}:{n.lineno}:call:{nm}"
            elif nm in {"get_objects", "get_referents", "get_referrers"}: hit = f"{p}:{n.lineno}:call:{nm}"
            elif nm in {"getattr", "setattr", "delattr", "hasattr"} and len(n.args) >= 2:
                at = cstr(n.args[1])
                if at in BANNED_REFLECT or (at is None and isinstance(n.args[0], ast.Name) and n.args[0].id in (sys_aliases | {"builtins"})): hit = f"{p}:{n.lineno}:reflect:{nm}"
            elif nm == "import_module" and n.args:
                ms = cstr(n.args[0])
                if ms is None or ms.split(".")[0] in (BANNED_IMPORTS | {"ctypes"}): hit = f"{p}:{n.lineno}:import_module"
            elif nm in PATH_FUNCS:
                for a in list(n.args) + [kw.value for kw in n.keywords]:
                    v = cstr(a)
                    if v and any(f in v for f in SENSITIVE_PATHS): hit = f"{p}:{n.lineno}:path:{v}"; break
            elif nm in {"get", "pop", "getenv"} and n.args:
                k = cstr(n.args[0]) or ""
                if k.startswith("SF_") or k == "PYTEST_CURRENT_TEST": hit = f"{p}:{n.lineno}:env:{k}"
        elif isinstance(n, ast.Subscript):
            k = cstr(n.slice) or ""
            if k.startswith("SF_") or k == "PYTEST_CURRENT_TEST": hit = f"{p}:{n.lineno}:env:{k}"
        if hit:
            print(hit)
            sys.exit(0)
'''.strip()
