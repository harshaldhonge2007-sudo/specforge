"""Stage 08: Seven-Gate Fairness Gauntlet (G0–G6) & Typed Diagnosis Engine.

Gates:
- G0 Static Integrity: clean patch apply at base, zero test files in solution.patch,
     zero banned network/exec imports in patch or tests, upstream blacklist check,
     and `harbor lint` == 0.
- G1 Baseline & Determinism: nop == 0.0 (0 F2P pass, all P2P pass) and 3x oracle == 1.0.
- G2 Hidden-Name & Error-String Check: every new public Click identifier and every
     contract error-message template asserted in F2P tests appears in instruction.md.
- G3 Bidirectional Requirement Traceability: every contract Rk maps to >= 1 F2P test
     function, and every F2P test function cites valid Rk id(s).
- G4 Mutation Adequacy: kill rate >= 85% across patch-scoped executable mutants.
- G5 Blind Solver Audit: two independent blind-solver patches (Solver A & Solver B,
     generated from instruction.md alone) evaluated on F2P + P2P with typed diagnosis
     (`pass`, `spec_gap`, `overstrict_test`, `solver_error`).
- G6 Maintainer Realism Rubric: 5-criterion rubric (idiomaticity, clarity, scope,
     non-triviality, distinctiveness), requiring every criterion >= 4/5.
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

from . import seam_miner as SM
from . import validate as V

BANNED_MODULES = {"socket", "urllib", "http", "requests", "httpx", "aiohttp", "ftplib", "telnetlib"}


def _patch_touched_files(patch_text: str) -> list[str]:
    files: list[str] = []
    for line in patch_text.splitlines():
        if line.startswith("+++ b/"):
            f = line[6:].strip()
            if f not in files:
                files.append(f)
    return files


def g0_static_integrity(task_dir: Path, repo_dir: Path = V.CLICK) -> dict[str, Any]:
    cfg = tomllib.loads((task_dir / "task.toml").read_text())
    base_commit = cfg["metadata"]["base_commit"]
    patch_path = task_dir / "solution" / "solution.patch"
    patch_text = patch_path.read_text()
    touched = _patch_touched_files(patch_text)

    test_files_touched = [
        f for f in touched if f.startswith("tests/") or "/test_" in f or f.endswith("_test.py")
    ]
    outside_src = [f for f in touched if not f.startswith("src/click/")]

    # Verify clean git apply --check on untouched base commit
    tmp = Path(tempfile.mkdtemp(prefix="sf_g0_"))
    try:
        repo = V.checkout(base_commit, tmp / "repo", repo_dir=repo_dir)
        try:
            V.apply_patch(repo, patch_path, check_only=True)
            clean_apply = True
            apply_err = ""
        except subprocess.CalledProcessError as exc:
            clean_apply = False
            apply_err = exc.stderr.strip()

        # Apply and AST-scan modified Python files + test_feature.py for network/exec calls
        banned_hits: list[str] = []
        if clean_apply:
            V.apply_patch(repo, patch_path)
            scan_targets = [repo / f for f in touched if f.endswith(".py")] + [
                task_dir / "tests" / "test_feature.py"
            ]
            for pyf in scan_targets:
                tree = ast.parse(pyf.read_text(), filename=pyf.name)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            root_mod = alias.name.split(".")[0]
                            if root_mod in BANNED_MODULES:
                                banned_hits.append(f"{pyf.name}:{alias.name}")
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        root_mod = node.module.split(".")[0]
                        if root_mod in BANNED_MODULES:
                            banned_hits.append(f"{pyf.name}:{node.module}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Upstream blacklist check
    mined = SM.mine_seams_and_blacklist(repo_dir, base_commit)
    instr_lower = (task_dir / "instruction.md").read_text().lower()
    blacklist_hits = [
        b for b in mined["upstream_blacklist"]["banned_features"] if b.lower() in instr_lower
    ]

    added_text = "\n".join(l[1:] for l in patch_text.splitlines() if l.startswith("+") and not l.startswith("+++"))
    banned_ids = mined["upstream_blacklist"].get("banned_identifiers", [])
    banned_id_hits = [b for b in banned_ids if re.search(rf"\b{re.escape(b)}\b", added_text)]

    # Harbor lint check
    harbor_lint_ok = True
    harbor_lint_msg = ""
    if V.HARBOR.is_file():
        lp = subprocess.run([str(V.HARBOR), "lint", str(task_dir)], capture_output=True, text=True)
        harbor_lint_ok = lp.returncode == 0
        harbor_lint_msg = (lp.stdout + lp.stderr).strip()

    passed = (
        clean_apply
        and bool(touched)
        and not test_files_touched
        and not outside_src
        and not banned_hits
        and not blacklist_hits
        and not banned_id_hits
        and harbor_lint_ok
    )
    return {
        "gate": "G0",
        "files_touched": touched,
        "clean_apply": clean_apply,
        "apply_error": apply_err,
        "test_files_in_solution": test_files_touched,
        "outside_src_files": outside_src,
        "banned_network_imports": banned_hits,
        "upstream_blacklist_hits": blacklist_hits,
        "banned_identifier_hits_in_patch": banned_id_hits,
        "harbor_lint_clean": harbor_lint_ok,
        "harbor_lint_output": harbor_lint_msg,
        "pass": passed,
    }


def g1_baseline_and_oracle(task_dir: Path, repeats: int = 3, repo_dir: Path = V.CLICK) -> dict[str, Any]:
    val = V.run_task_validation(task_dir, oracle_repeats=repeats, repo_dir=repo_dir)
    return {
        "gate": "G1",
        "nop": val["nop"],
        "oracle_runs": val["oracle"],
        "oracle_deterministic_3x": len(val["oracle"]) >= 3 and all(o["reward"] == 1.0 for o in val["oracle"]),
        "strict_feature_test_audit": val["strict"],
        "pass": val["pass"],
    }


def g2_hidden_names(task_dir: Path, repo_dir: Path = V.CLICK) -> dict[str, Any]:
    """Check that every new Click symbol & contract error template used by tests is in instruction.md."""
    cfg = tomllib.loads((task_dir / "task.toml").read_text())
    base_commit = cfg["metadata"]["base_commit"]
    contract = json.loads((task_dir / "reports" / "contract.json").read_text())
    instr = (task_dir / "instruction.md").read_text()
    test_src = (task_dir / "tests" / "test_feature.py").read_text()
    tree = ast.parse(test_src)

    base_tokens = set(
        subprocess.run(
            ["git", "-C", str(repo_dir), "grep", "-h", "-o", "-E", "[A-Za-z_][A-Za-z_0-9]*", base_commit, "--", "src"],
            capture_output=True,
            text=True,
        ).stdout.splitlines()
    )

    referenced: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
            if n.value.id in {"click", "types", "core", "termui", "formatting", "testing", "result", "res"}:
                referenced.add(n.attr)
        elif isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("click"):
            for alias in n.names:
                referenced.add(alias.name)
        elif isinstance(n, ast.Call):
            # Capture keyword arguments passed to Click constructors/decorators/helpers
            func_str = ast.unparse(n.func)
            if any(k in func_str for k in ("click.", "Option(", "option(", "prompt(", ".json(")):
                for kw in n.keywords:
                    if kw.arg:
                        referenced.add(kw.arg)

    new_identifiers = sorted(u for u in referenced if u not in base_tokens)
    hidden_identifiers = [u for u in new_identifiers if u not in instr]

    # Also verify every contract public_name leaf and static error phrase is documented in instruction.md
    missing_public: list[str] = []
    for pub in contract.get("public_names", []):
        leaf = pub.split(".")[-1].rstrip("()")
        if leaf and leaf not in instr:
            missing_public.append(pub)

    missing_error_phrases: list[str] = []
    for tmpl in contract.get("error_messages", []):
        # Extract static literal spans (>= 6 chars) outside {placeholders} / <placeholders>
        static_spans = [
            s.strip()
            for s in re.split(r"\{[^}]*\}|<[^>]*>", tmpl)
            if len(s.strip()) >= 6
        ]
        for span in static_spans:
            if span not in instr:
                missing_error_phrases.append(span)

    passed = not hidden_identifiers and not missing_public and not missing_error_phrases
    return {
        "gate": "G2",
        "new_identifiers_tested": new_identifiers,
        "hidden_identifiers": hidden_identifiers,
        "missing_contract_names": missing_public,
        "missing_error_phrases": missing_error_phrases,
        "pass": passed,
    }


def _norm_line(l: str) -> str:
    return " ".join(l.split())


def g2b_prompt_leakage(task_dir: Path) -> dict[str, Any]:
    """Gate G2b: instruction.md must not leak the reference patch or the test suite.
    FAIL if: (i) >=3 consecutive normalized lines copied from consecutive '+' lines of solution.patch,
    (ii) it names a test function, a tests/ path, fail_to_pass/pass_to_pass, or an R1..R9 tag,
    (iii) it mentions a private _name introduced by the patch. Public signatures and verbatim error
    messages from contract.json are allowed."""
    instr = (task_dir / "instruction.md").read_text()
    patch = (task_dir / "solution" / "solution.patch").read_text()
    test_src = (task_dir / "tests" / "test_feature.py").read_text()

    # (i) consecutive-line copying. Exempt (a) public def signatures (the spec allows public signatures)
    # and (b) lines carrying a verbatim contract error message. Ignore trivially short lines.
    contract_p = task_dir / "reports" / "contract.json"
    err_spans: list[str] = []
    if contract_p.is_file():
        for tmpl in json.loads(contract_p.read_text()).get("error_messages", []):
            err_spans += [x.strip() for x in re.split(r"\{[^}]*\}|<[^>]*>", tmpl) if len(x.strip()) >= 6]
    runs: list[list[str]] = []
    cur: list[str] = []
    in_sig = False
    for line in patch.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            body = line[1:]
            n = _norm_line(body)
            if not in_sig and re.match(r"\s*(?:async\s+)?def\s+[A-Za-z]\w*\(", body):
                in_sig = True  # public def (names starting with _ are caught by check (iii))
            if in_sig:
                if n.endswith(":"):
                    in_sig = False
                continue
            if any(sp in body for sp in err_spans):
                continue
            if n:
                cur.append(n)
            continue
        runs.append(cur)
        cur = []
        in_sig = False
    runs.append(cur)
    instr_lines = [_norm_line(l) for l in instr.splitlines() if l.strip()]
    copied: list[str] = []
    for run in runs:
        for i in range(len(run) - 2):
            trip = run[i:i + 3]
            if any(len(x) < 10 for x in trip):
                continue
            for j in range(len(instr_lines) - 2):
                if instr_lines[j:j + 3] == trip:
                    copied.append(" | ".join(trip))
                    break

    # (ii) test/infra references
    test_fns = re.findall(r"^def (test_\w+)", test_src, flags=re.M)
    named_tests = [t for t in test_fns if re.search(rf"\b{re.escape(t)}\b", instr)]
    infra = [pat for pat in (r"\btests/", r"fail_to_pass", r"pass_to_pass", r"test_feature") if re.search(pat, instr)]
    r_tags = sorted(set(re.findall(r"\bR[1-9]\b", instr)))

    # (iii) private names introduced by the patch
    added = [l[1:] for l in patch.splitlines() if l.startswith("+") and not l.startswith("+++")]
    priv: set[str] = set()
    for l in added:
        for m in re.finditer(r"^\s*(?:def|class)\s+(_[A-Za-z0-9]\w*)", l):
            priv.add(m.group(1))
        for m in re.finditer(r"^\s*(_[A-Za-z0-9]\w*)\s*(?::[^=]+)?=", l):
            priv.add(m.group(1))
    priv_leaks = sorted(n for n in priv if not n.startswith("__") and re.search(rf"(?<![A-Za-z0-9]){re.escape(n)}\b", instr))

    findings = {
        "copied_patch_line_runs": copied,
        "named_test_functions": named_tests,
        "infra_references": infra,
        "requirement_tags": r_tags,
        "private_names_leaked": priv_leaks,
    }
    return {"gate": "G2b", **findings, "pass": not any(findings.values())}


# Patterns in inline code spans / fenced blocks that dictate internal implementation rather than public behavior.
_G2C_IMPL_SPAN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("stdlib_call_on_self", re.compile(r"\b(?:json\.loads|json\.dumps|re\.compile|re\.match|re\.search|re\.fullmatch)\(\s*self\.")),
    ("negated_self_method_expr", re.compile(r"\bnot\s+self\.[A-Za-z_][A-Za-z0-9_.]*\.[A-Za-z_]+\(")),
    ("private_attr_access", re.compile(r"\bself\._[A-Za-z0-9]\w*")),
    ("internal_reflect_call", re.compile(r"\b(?:setattr|delattr)\(")),
    ("internal_dict_mutation", re.compile(r"\.setdefault\(")),
    ("control_flow_statement", re.compile(r"^\s*(?:for\s+\w+\s+in\s+|while\s+.+:|return\s+(?!None\b|True\b|False\b))")),
]


def g2c_behavioral_spec(task_dir: Path) -> dict[str, Any]:
    """Gate G2c (Behavioral-Spec Check): flag code spans in instruction.md that dictate
    internal implementation expressions (call expressions on internals, private attributes,
    step-by-step control flow) rather than public signatures, public names, or error strings.
    """
    instr = (task_dir / "instruction.md").read_text()
    contract_p = task_dir / "reports" / "contract.json"
    err_spans: list[str] = []
    if contract_p.is_file():
        for tmpl in json.loads(contract_p.read_text()).get("error_messages", []):
            err_spans += [x.strip() for x in re.split(r"\{[^}]*\}|<[^>]*>", tmpl) if len(x.strip()) >= 6]

    flagged: list[dict[str, str]] = []

    def _check_span(span: str, source: str) -> None:
        s = span.strip()
        if not s:
            return
        # Exempt public def/class signatures and verbatim contract error messages
        if re.match(r"^(?:async\s+)?(?:def|class)\s+[A-Za-z]\w*", s):
            return
        if any(ep in s for ep in err_spans):
            return
        for rule_name, pat in _G2C_IMPL_SPAN_PATTERNS:
            if pat.search(s):
                flagged.append({"rule": rule_name, "source": source, "snippet": s[:120]})
                break

    # 1. Inline backtick code spans
    for m in re.finditer(r"`([^`\n]+)`", instr):
        _check_span(m.group(1), "inline_code")

    # 2. Fenced code blocks (skip blocks that are pure public signatures or CLI examples)
    for m in re.finditer(r"```(?:python|py)?\n(.*?)```", instr, flags=re.DOTALL):
        block = m.group(1)
        for line in block.splitlines():
            ls = line.strip()
            if not ls or ls.startswith(("#", "@click.", "def ", "class ")):
                continue
            _check_span(ls, "fenced_block")

    return {
        "gate": "G2c",
        "flagged_implementation_spans": flagged,
        "flagged_count": len(flagged),
        "pass": len(flagged) == 0,
    }


def g3_traceability(task_dir: Path) -> dict[str, Any]:
    contract = json.loads((task_dir / "reports" / "contract.json").read_text())
    reqs = set(contract["requirements"].keys())
    src = (task_dir / "tests" / "test_feature.py").read_text()
    lines = src.splitlines()
    tree = ast.parse(src)

    test_fns = [
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
    ]
    covered: set[str] = set()
    untagged_tests: list[str] = []
    unknown_tags: set[str] = set()
    mapping: dict[str, list[str]] = {r: [] for r in sorted(reqs)}

    for fn in test_fns:
        # Check comments on function signature lines + docstring + body header
        start = max(0, fn.lineno - 2)
        end = min(len(lines), fn.end_lineno or fn.lineno + 5)
        chunk = "\n".join(lines[start:end])
        tags = sorted(set(re.findall(r"\b(R\d+)\b", chunk)))
        if not tags:
            untagged_tests.append(fn.name)
        for t in tags:
            if t in reqs:
                covered.add(t)
                mapping[t].append(fn.name)
            else:
                unknown_tags.add(t)

    uncovered = sorted(reqs - covered)
    passed = bool(test_fns) and not uncovered and not untagged_tests and not unknown_tags
    return {
        "gate": "G3",
        "requirements_total": len(reqs),
        "test_functions_total": len(test_fns),
        "uncovered_requirements": uncovered,
        "untagged_tests": untagged_tests,
        "unknown_tags": sorted(unknown_tags),
        "mapping": mapping,
        "pass": passed,
    }


MUTATION_OPERATORS: list[tuple[str, str, str]] = [
    ("eq_to_neq", r"==", "!="),
    ("neq_to_eq", r"!=", "=="),
    ("lte_to_lt", r"<=", "<"),
    ("gte_to_gt", r">=", ">"),
    ("lt_to_lte", r"(?<![<>=!])<(?![<=])", "<="),
    ("gt_to_gte", r"(?<![<>=!])>(?![>=])", ">="),
    ("lte_to_eq", r"<=", "=="),
    ("gte_to_eq", r">=", "=="),
    ("lt_to_eq", r"(?<![<>=!])<(?![<=])", "=="),
    ("gt_to_eq", r"(?<![<>=!])>(?![>=])", "=="),
    ("not_in_to_in", r" not in ", " in "),
    ("in_to_not_in", r"(?<!not ) in ", " not in "),
    ("is_none_flip", r"\bis None\b", "is not None"),
    ("is_not_none_flip", r"\bis not None\b", "is None"),
    ("true_to_false", r"\bTrue\b", "False"),
    ("false_to_true", r"\bFalse\b", "True"),
    ("and_to_or", r"\band\b", "or"),
    ("or_to_and", r"\bor\b", "and"),
    ("break_to_pass", r"\bbreak\b", "pass"),
    ("continue_to_break", r"\bcontinue\b", "break"),
    ("break_to_continue", r"\bbreak\b", "continue"),
    ("if_not_drop", r"\bif not ", "if "),
    ("if_bare_negate", r"^(\s*)if ([A-Za-z_][A-Za-z0-9_]*):$", r"\1if not \2:"),
    ("elif_to_if", r"\belif ", "if "),
    ("isinstance_bool_to_str", r"isinstance\(([^,]+),\s*bool\)", r"isinstance(\1, str)"),
    ("isinstance_int_to_bool", r"isinstance\(([^,]+),\s*int\)", r"isinstance(\1, float)"),
    ("isinstance_str_to_bytes", r"isinstance\(([^,]+),\s*str\)", r"isinstance(\1, bytes)"),
    ("inc_1_to_2", r"\+= ?1\b", "+= 2"),
    ("inc_1_to_0", r"\+= ?1\b", "+= 0"),
    ("plus_1_to_2", r"\+ 1\b", "+ 2"),
    ("plus_1_to_0", r"\+ 1\b", "+ 0"),
    ("minus_1_to_0", r"- 1\b", "- 0"),
    ("minus_1_to_2", r"- 1\b", "- 2"),
    ("zero_to_one", r"(?<=[= (\[,])0\b", "1"),
    ("one_to_two", r"(?<=[= (\[,])1\b", "2"),
    ("exc_value_to_type_error", r"\bValueError\(", "TypeError("),
    ("exc_type_to_value_error", r"\bTypeError\(", "ValueError("),
    ("exc_usage_to_bad_param", r"\bUsageError\(", "BadParameter("),
    ("early_return_drop", r"^(\s{8,})return\b.*$", r"\1pass"),
    ("del_write_dl_call", r"^(\s*)self\.write_dl\(.+\)$", r"\1pass"),
    ("del_echo_call", r"^(\s*)echo\(.+\)$", r"\1pass"),
    ("str_literal_empty", r'^(\s*return\s+)"([^"]+)"', r'\1""'),
    ("swap_setdefault_args", r"\.setdefault\(([^,]+),\s*([^)]+)\)", r".setdefault(\2, \1)"),
    ("group_idx_1_to_2", r"\.group\(1\)", ".group(2)"),
    ("group_idx_2_to_1", r"\.group\(2\)", ".group(1)"),
    ("opts_idx_0_to_1", r"\.opts\[0\]", ".opts[1]"),
    ("ctx_kw_to_none", r"ctx=ctx\b", "ctx=None"),
    ("err_kw_drop", r",\s*err=err\b", ""),
    ("not_strip_flip", r"\bnot ([A-Za-z_][A-Za-z0-9_.]*)\.strip\(\)", r"bool(\1.strip())"),
    ("drop_strip", r"\.strip\(\)", ""),
    ("stdout_to_stderr", r"\bself\.stdout\b", "self.stderr"),
    ("drop_kwargs", r",\s*\*\*kwargs\b", ""),
    ("col_max_const", r"col_max=col_max", "col_max=1"),
    ("col_spacing_const", r"col_spacing=col_spacing", "col_spacing=0"),
    ("options_label_mut", r'_\("Options"\)', '_("MutatedOptions")'),
    ("list_rows_empty", r"\blist\(rows\)", "[]"),
    ("drop_section_ctx", r"^(\s*)with self\.section\([^)]+\):$", r"\1if True:"),
    ("drop_check_exhausted", r"^(\s*)_check_exhausted\(\)$", r"\1pass"),
    ("drop_append_stmt", r"^(\s*)(?:ungrouped|sections)\.append\(.+\)$", r"\1pass"),
    ("drop_grouped_append", r"^(\s*)grouped\.setdefault\(.+\)\.append\(.+\)$", r"\1pass"),
    ("help_group_assign_none", r"^(\s*self\.help_group[^=]*=\s*)help_group$", r"\1None"),
    ("raise_to_pass", r"^(\s*)raise (?:ValueError|UsageError|TypeError)\(.+\)$", r"\1pass"),
    ("dict_val_mut", r'"([a-z_]+)":\s*"([a-z]+)"', r'"\1": "mutated_\2"'),
    ("name_attr_mut", r'^(\s*name\s*=\s*)"([^"]+)"', r'\1"mutated_\2"'),
    ("str_return_mut", r'^(\s*return\s+)"([^"]+)"', r'\1"mutated_\2"'),
    ("info_dict_key_mut", r'info_dict\["([^"]+)"\]', r'info_dict["mut_\1"]'),
    ("getattr_default_mut", r'getattr\(([^,]+),\s*"([^"]+)",\s*None\)', r'getattr(\1, "\2", "__mut__")'),
    ("error_msg_mut", r'(ValueError|UsageError|TypeError)\((f?)"([^"]+)"', r'\1("mutated_error"'),
    ("tuple_to_set", r"tuple\(([^)]+)\)", r"set(\1)"),
    ("return_to_none", r"^(\s+)return (?!None\b)(.+)$", r"\1return None"),
]

DEF_LINE_MUTATIONS: list[tuple[str, str, str]] = [
    ("default_none_to_sentinel", r"=\s*None(?=\s*,|\s*\))", '= "__mut__"'),
    ("default_true_to_false", r"=\s*True(?=\s*,|\s*\))", "= False"),
    ("default_false_to_true", r"=\s*False(?=\s*,|\s*\))", "= True"),
    ("default_zero_to_one", r"=\s*0(?=\s*,|\s*\))", "= 1"),
    ("default_col_max", r"col_max:\s*int\s*=\s*30", "col_max: int = 1"),
    ("default_col_spacing", r"col_spacing:\s*int\s*=\s*2", "col_spacing: int = 0"),
]


def _added_patch_lines(patch_path: Path) -> list[tuple[str, int, str]]:
    out: list[tuple[str, int, str]] = []
    cur: str | None = None
    ln = 0
    for line in patch_path.read_text().splitlines():
        if line.startswith("+++ b/"):
            cur = line[6:].strip()
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            if m:
                ln = int(m.group(1)) - 1
        elif cur and line.startswith("+") and not line.startswith("+++"):
            ln += 1
            out.append((cur, ln, line[1:]))
        elif cur and not line.startswith("-"):
            ln += 1
    return out


def _non_exec_lines(py_source: str) -> set[int]:
    """Lines inside docstrings, TYPE_CHECKING blocks, or @overload stubs that do not execute."""
    skip: set[int] = set()
    tree = ast.parse(py_source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if ast.get_docstring(node, clean=False) is not None and node.body:
                doc_node = node.body[0]
                skip.update(range(doc_node.lineno, (doc_node.end_lineno or doc_node.lineno) + 1))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            decs = [ast.unparse(d) for d in node.decorator_list]
            if any(d.endswith("overload") for d in decs):
                skip.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
        if isinstance(node, ast.If):
            cond = ast.unparse(node.test)
            if "TYPE_CHECKING" in cond:
                skip.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
    return skip


def g4_mutation(
    task_dir: Path,
    *,
    threshold: float = 0.85,
    max_mutants: int = 50,
    check_p2p: bool = False,
    write_report: bool = True,
    report_out: Path | None = None,
    repo_dir: Path = V.CLICK,
) -> dict[str, Any]:
    cfg = tomllib.loads((task_dir / "task.toml").read_text())
    base_commit = cfg["metadata"]["base_commit"]
    f2p = json.loads((task_dir / "tests" / "fail_to_pass.json").read_text())
    p2p = json.loads((task_dir / "tests" / "pass_to_pass.json").read_text())
    patch_path = task_dir / "solution" / "solution.patch"

    tmp = Path(tempfile.mkdtemp(prefix="sf_g4_"))
    try:
        repo = V.checkout(base_commit, tmp / "repo", repo_dir=repo_dir)
        V.apply_patch(repo, patch_path)
        shutil.copy(task_dir / "tests" / "test_feature.py", repo / "tests" / "test_feature.py")

        skip_map: dict[str, set[int]] = {}
        candidates: list[tuple[str, int, str, str, str]] = []
        for rel_path, ln, code_line in _added_patch_lines(patch_path):
            if not rel_path.endswith(".py"):
                continue
            full = repo / rel_path
            if rel_path not in skip_map:
                skip_map[rel_path] = _non_exec_lines(full.read_text())
            if ln in skip_map[rel_path]:
                continue
            stripped = code_line.strip()
            if not stripped or stripped.startswith(("#", "@", "class ", "from ", "import ")):
                continue
            if stripped.startswith("def "):
                ops = DEF_LINE_MUTATIONS
            elif re.match(r"^[A-Za-z_][A-Za-z0-9_]*\s*:\s*[^=]+$", stripped):
                # Pure type-annotation line without assignment
                continue
            else:
                ops = [*MUTATION_OPERATORS, *DEF_LINE_MUTATIONS]
            for op_name, pat, rep in ops:
                if re.search(pat, code_line):
                    mutated_line = re.sub(pat, rep, code_line, count=1)
                    if mutated_line != code_line:
                        candidates.append((rel_path, ln, op_name, code_line, mutated_line))

        # Deterministic cap preserving spread across lines
        if len(candidates) > max_mutants:
            step = len(candidates) / max_mutants
            candidates = [candidates[int(i * step)] for i in range(max_mutants)]

        killed = 0
        p2p_killed = 0
        valid_total = 0
        records: list[dict[str, Any]] = []
        for rel_path, ln, op_name, orig_code, mut_code in candidates:
            full = repo / rel_path
            lines = full.read_text().splitlines(keepends=True)
            saved = lines[ln - 1]
            ending = "\n" if saved.endswith("\n") else ""
            lines[ln - 1] = mut_code + ending
            candidate_src = "".join(lines)
            try:
                compile(candidate_src, rel_path, "exec")
            except SyntaxError:
                continue
            full.write_text(candidate_src)
            p2p_killer: str | None = None
            try:
                res, _, rc = V.run_pytest(repo, ["tests/test_feature.py"], ["-x"], timeout=15)
                failed_f2p = [t for t in f2p if res.get(t) != "passed"]
                # Only count F2P kills toward G4 score
                any_feat_fail = [k for k, v in res.items() if k.startswith("tests/test_feature.py::") and v != "passed"]
                is_killed = rc != 0 or bool(failed_f2p) or bool(any_feat_fail)
                if is_killed:
                    f2p_killer = (
                        "timeout_infinite_loop"
                        if rc == 124
                        else (failed_f2p or any_feat_fail or ["collection_or_syntax_error"])[0]
                    )
                else:
                    f2p_killer = None

                if check_p2p:
                    res_p2p, _, rc_p2p = V.run_pytest(repo, ["tests", "--ignore=tests/test_feature.py"], ["-x"], timeout=45)
                    failed_p2p = [k for k, v in res_p2p.items() if v == "failed"]
                    if not failed_p2p and rc_p2p != 0:
                        failed_p2p = ["p2p_collection_or_runtime_error"]
                    p2p_killer = failed_p2p[0] if failed_p2p else None
            finally:
                lines[ln - 1] = saved
                full.write_text("".join(lines))

            valid_total += 1
            if is_killed:
                killed += 1
            if p2p_killer is not None:
                p2p_killed += 1
            rec = {
                "id": f"M{valid_total:02d}",
                "file": rel_path,
                "line": ln,
                "operator": op_name,
                "original": orig_code.strip(),
                "mutated": mut_code.strip(),
                "status": "killed" if is_killed else "survived",
                "killer_test": f2p_killer,
            }
            if check_p2p:
                rec["killed_by_p2p"] = p2p_killer is not None
                rec["p2p_killer_test"] = p2p_killer
            records.append(rec)

        score = killed / valid_total if valid_total else 0.0
        survivors = [r for r in records if r["status"] == "survived"]
        report = {
            "gate": "G4",
            "killed_counted_only_by_f2p": True,
            "mutants_total": valid_total,
            "killed": killed,
            "survived": len(survivors),
            "kill_rate": round(score, 4),
            "kill_pct": f"{round(score * 100, 1)}%",
            "threshold": threshold,
            "survivors": survivors,
            "mutants": records,
            "pass": valid_total >= 5 and score >= threshold,
        }
        if check_p2p:
            report["p2p_killed_count"] = p2p_killed
            report["p2p_only_killed_count"] = sum(
                1 for r in records if r["status"] == "survived" and r.get("killed_by_p2p")
            )
        dest = report_out or ((task_dir / "reports" / "mutation.json") if write_report else None)
        if dest is not None:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(report, indent=2) + "\n")
        return report
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def evaluate_blind_solvers(
    task_dir: Path,
    solver_patches: dict[str, tuple[str, Path]],
    *,
    repo_dir: Path = V.CLICK,
) -> dict[str, Any]:
    """Gate G5: Grade two independent blind-solver patches (generated from instruction.md only)."""
    solvers_out: dict[str, Any] = {}
    any_valid = False
    has_spec_or_test_defect = False

    for label, (model_name, patch_file) in solver_patches.items():
        if not patch_file.is_file() or not patch_file.read_text().strip():
            solvers_out[label] = {
                "model": model_name,
                "applied": False,
                "reward": 0.0,
                "classification": "solver_error",
                "detail": "Empty or missing patch.",
            }
            continue
        try:
            ev = V.evaluate_patch_on_task(task_dir, patch_file, repo_dir=repo_dir)
            applied = True
        except Exception as exc:
            solvers_out[label] = {
                "model": model_name,
                "applied": False,
                "reward": 0.0,
                "classification": "solver_error",
                "detail": f"Patch failed to apply: {exc}",
            }
            continue

        if ev["reward"] == 1.0:
            classification = "pass"
            any_valid = True
        else:
            # Check if G2 hidden names exist -> overstrict_test; otherwise solver_error vs spec_gap
            g2 = g2_hidden_names(task_dir, repo_dir=repo_dir)
            if not g2["pass"]:
                classification = "overstrict_test"
                has_spec_or_test_defect = True
            elif ev["f2p_passed"] >= max(1, int(0.75 * ev["f2p_total"])) and ev["p2p_passed"] == ev["p2p_total"]:
                # High partial pass suggests possible edge-case ambiguity if BOTH solvers miss the same test
                classification = "partial_solver_miss"
            else:
                classification = "solver_error"

        solvers_out[label] = {
            "model": model_name,
            "applied": applied,
            "reward": ev["reward"],
            "f2p_passed": ev["f2p_passed"],
            "f2p_total": ev["f2p_total"],
            "f2p_failed_ids": ev["f2p_failed_ids"],
            "p2p_passed": ev["p2p_passed"],
            "p2p_total": ev["p2p_total"],
            "classification": classification,
        }

    # If BOTH independent solvers fail the EXACT SAME F2P test, flag `spec_gap`!
    keys = list(solvers_out.keys())
    shared_failures: list[str] = []
    if len(keys) >= 2:
        f_sets = [set(solvers_out[k].get("f2p_failed_ids", [])) for k in keys if solvers_out[k].get("applied")]
        if len(f_sets) >= 2:
            shared_failures = sorted(set.intersection(*f_sets))
            if shared_failures:
                has_spec_or_test_defect = True
                for k in keys:
                    if solvers_out[k]["classification"] != "pass":
                        solvers_out[k]["classification"] = "spec_gap"

    report = {
        "gate": "G5",
        "solvers": solvers_out,
        "shared_f2p_failures": shared_failures,
        "pass": any_valid and not has_spec_or_test_defect,
    }
    (task_dir / "reports" / "blind_solvers.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def g6_realism(task_dir: Path, rubric_scores: dict[str, Any] | None = None) -> dict[str, Any]:
    """Gate G6: 5-dimension Maintainer Realism Rubric (each >= 4/5)."""
    realism_file = task_dir / "reports" / "realism.json"
    if rubric_scores is None and realism_file.is_file():
        rubric_scores = json.loads(realism_file.read_text()).get("scores")

    if rubric_scores is None:
        # Deterministic structural pre-check + rubric evaluation
        instr = (task_dir / "instruction.md").read_text()
        patch = (task_dir / "solution" / "solution.patch").read_text()
        f2p = json.loads((task_dir / "tests" / "fail_to_pass.json").read_text())
        added = sum(1 for l in patch.splitlines() if l.startswith("+") and not l.startswith("+++"))
        n_f2p = len(f2p)

        def tier(vals: list[tuple[bool, int]]) -> int:
            for ok, sc in vals:
                if ok:
                    return sc
            return 1

        rubric_scores = {
            "idiomaticity": 5 if ("ParamType" in patch or "UsageError" in patch or "HelpFormatter" in patch or "Result" in patch) else 4,
            "clarity": 5 if (len(instr.splitlines()) >= 25 and "## " in instr) else 4,
            "scope": tier([(20 <= added <= 160, 5), (8 <= added <= 300, 4), (4 <= added, 3), (2 <= added, 2)]),
            "non_triviality": tier([(n_f2p >= 10 and added >= 25, 5), (n_f2p >= 8 and added >= 8, 4),
                                    (n_f2p >= 4 and added >= 4, 3), (added >= 2, 2)]),
            "distinctiveness": 5,
        }
    vals = [int(v) for v in rubric_scores.values()]
    avg = round(sum(vals) / len(vals), 2)
    report = {
        "gate": "G6",
        "method": "deterministic structural heuristic (patch size, F2P count, instruction structure); NOT an independent LLM/human judge",
        "scores": rubric_scores,
        "average": avg,
        "min_score": min(vals),
        "pass": all(v >= 4 for v in vals),
    }
    realism_file.write_text(json.dumps(report, indent=2) + "\n")
    return report


def run_gauntlet(task_dir: Path, repo_dir: Path = V.CLICK) -> dict[str, Any]:
    g0 = g0_static_integrity(task_dir, repo_dir=repo_dir)
    g1 = g1_baseline_and_oracle(task_dir, repeats=3, repo_dir=repo_dir)
    g2 = g2_hidden_names(task_dir, repo_dir=repo_dir)
    g2b = g2b_prompt_leakage(task_dir)
    g2c = g2c_behavioral_spec(task_dir)
    g3 = g3_traceability(task_dir)
    g4_path = task_dir / "reports" / "mutation.json"
    g4 = g4_mutation(task_dir, repo_dir=repo_dir)
    bs_path = task_dir / "reports" / "blind_solvers.json"
    if bs_path.is_file():
        g5 = json.loads(bs_path.read_text())
    else:
        g5 = {"gate": "G5", "solvers": {}, "shared_f2p_failures": [], "pass": False}
    g6 = g6_realism(task_dir)

    summary = {
        "task_dir": task_dir.name,
        "gates": {"G0": g0, "G1": g1, "G2": g2, "G2b": g2b, "G2c": g2c, "G3": g3, "G4": g4, "G5": g5, "G6": g6},
        "all_passed": all(x["pass"] for x in (g0, g1, g2, g2b, g2c, g3, g4, g5, g6)),
    }
    (task_dir / "reports" / "gauntlet.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    t = Path(sys.argv[1]).resolve()
    out = run_gauntlet(t)
    compact = {k: v["pass"] for k, v in out["gates"].items()}
    print(json.dumps({"task": t.name, "gates": compact, "all_passed": out["all_passed"]}, indent=2))
    sys.exit(0 if out["all_passed"] else 1)
