#!/bin/bash
set -u
mkdir -p /logs/verifier
chmod 700 /logs/verifier
BAD_TOP=$(find /app/src -maxdepth 1 -mindepth 1 ! -name click ! -name '*.egg-info' 2>/dev/null)
BAD_HOOKS=$(find /app/src -type l -o -name 'conftest.py' -o -name 'sitecustomize.py' -o -name 'usercustomize.py' -o -name '*.pth' -o -name 'test_*.py' -o -name '*_test.py' 2>/dev/null)
BAD_CODE=$(python -s - <<'SF_AST_EOF' 2>/dev/null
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
SF_AST_EOF
)
if [ -n "$BAD_TOP" ] || [ -n "$BAD_HOOKS" ] || [ -n "$BAD_CODE" ]; then
  printf "TAMPERING_DETECTED\n%s\n%s\n%s\n" "$BAD_TOP" "$BAD_HOOKS" "$BAD_CODE" > /logs/verifier/pytest.txt
  echo 0.0 > /logs/verifier/reward.txt
  cat /logs/verifier/reward.txt
  exit 0
fi
if [ -w /tests/fail_to_pass.json ]; then
  chmod 600 /tests/fail_to_pass.json /tests/pass_to_pass.json /tests/grade.py
  chmod 644 /tests/_sf_report.py /tests/test_feature.py
fi
cp /tests/test_feature.py /app/tests/test_feature.py
REPORT_TMP=$(mktemp /tmp/sf_rep_XXXXXX.json)
NONCE=$(python -s -c "import secrets; print(secrets.token_hex(16))")
chown agent:agent "$REPORT_TMP"
chmod 600 "$REPORT_TMP"
cd /app
su -s /bin/bash agent -c "PYTHONDONTWRITEBYTECODE=1 PYTHONPATH='/app/src:/tests' SF_REPORT_JSON='$REPORT_TMP' SF_NONCE='$NONCE' COLUMNS=300 python -s -m pytest -p no:cacheprovider -p _sf_report -q -rA --no-header tests" > /logs/verifier/pytest.txt 2>&1
PYTEST_RC=$?
cp "$REPORT_TMP" /logs/verifier/report.json 2>/dev/null || true
rm -f "$REPORT_TMP"
python -s /tests/grade.py /logs/verifier/report.json /tests/fail_to_pass.json /tests/pass_to_pass.json "$NONCE" "$PYTEST_RC" /logs/verifier/pytest.txt > /logs/verifier/reward.txt
cat /logs/verifier/reward.txt
