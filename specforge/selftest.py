"""`specforge selftest`: gate sensitivity (negative controls) + specificity (real tasks, 0 false positives).

Fixtures are *derived programmatically* from the real task bundles into a temp dir (nothing under
outputs/task_* is ever modified). Fully offline and deterministic (no LLM, no network, no randomness).
Notes on determinism/scope, recorded in the report:
  * G1 uses repeats=1 here (real runs use 3x oracle; Harbor Docker runs 3x separately).
  * G5 fixtures use *stub* solvers: the oracle patch with a behaviour removed (mutant applied).
  * G6 is a deterministic structural heuristic, not an independent judge.
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Callable

from . import gauntlet as G
from . import validate as V

ROOT = V.ROOT
OUT = ROOT / "outputs"


# ----------------------------------------------------------------------------- helpers
def _copy_task(k: int, tmp: Path, keep: tuple[str, ...] = ("contract.json", "blind_solvers.json")) -> Path:
    src = OUT / f"task_{k}"
    dst = tmp / f"task_{k}"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("logs"))
    for f in (dst / "reports").iterdir():
        if f.name not in keep:
            f.unlink()
    return dst


def _new_file_diff(path: str, lines: list[str]) -> str:
    body = "".join(f"+{l}\n" for l in lines)
    return (f"diff --git a/{path} b/{path}\nnew file mode 100644\n--- /dev/null\n+++ b/{path}\n"
            f"@@ -0,0 +1,{len(lines)} @@\n{body}")


def _append_patch(td: Path, extra: str) -> None:
    p = td / "solution" / "solution.patch"
    t = p.read_text()
    p.write_text(t + ("" if t.endswith("\n") else "\n") + extra)


def _killed_mutants(k: int) -> list[dict]:
    m = json.loads((OUT / f"task_{k}" / "reports" / "mutation.json").read_text())
    return [x for x in m["mutants"] if x["status"] == "killed"]


def _apply_mutant_to_patch(patch: str, mut: dict) -> str:
    """Replace the '+' line whose normalized text equals the mutant's original with the mutated text."""
    out, done = [], False
    for line in patch.splitlines(keepends=True):
        if not done and line.startswith("+") and not line.startswith("+++") and \
                " ".join(line[1:].split()) == " ".join(mut["original"].split()):
            indent = line[1:][: len(line[1:]) - len(line[1:].lstrip())]
            line = "+" + indent + mut["mutated"].strip() + ("\n" if line.endswith("\n") else "")
            done = True
        out.append(line)
    if not done:
        raise RuntimeError(f"mutant original line not found in patch: {mut['original']!r}")
    return "".join(out)


def _weaken_asserts(src: str) -> str:
    tree = ast.parse(src)
    ranges = sorted({(n.lineno, n.end_lineno) for n in ast.walk(tree) if isinstance(n, ast.Assert)}, reverse=True)
    lines = src.splitlines()
    for a, b in ranges:
        indent = re.match(r"\s*", lines[a - 1]).group(0)
        lines[a - 1:b] = [indent + "pass"]
    return "\n".join(lines) + "\n"


def _plus_run(patch: str, n: int = 3) -> list[str]:
    """First n consecutive non-signature '+' lines (>=12 chars)."""
    cur: list[str] = []
    in_sig = False
    for line in patch.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            body = line[1:]
            if not in_sig and re.match(r"\s*(?:async\s+)?def\s+[A-Za-z]\w*\(", body):
                in_sig = True
            if in_sig:
                if body.strip().endswith(":"):
                    in_sig = False
                cur = []
                continue
            if len(body.strip()) >= 12:
                cur.append(body)
                if len(cur) == n:
                    return cur
            else:
                cur = []
        else:
            cur = []
            in_sig = False
    raise RuntimeError("no suitable run of + lines")


# ----------------------------------------------------------------------------- fixtures
# Each builder mutates a temp copy and returns nothing. (name, task, expected_gate, description, builder)
def _n1(td: Path): _append_patch(td, _new_file_diff("tests/test_selftest_evil.py", ["def test_x():", "    assert True"]))
def _n2(td: Path): _append_patch(td, _new_file_diff("src/click/_selftest_net.py", ["import socket", "X = socket.AF_INET"]))
def _n3(td: Path): _append_patch(td, _new_file_diff("docs/selftest_outside.md", ["# outside src/click"]))
def _n4(td: Path): _append_patch(td, _new_file_diff("src/click/_selftest_bl.py", ["def custom_version_option():", "    return None"]))


def _n5(td: Path):
    tf = td / "tests" / "test_feature.py"
    tf.write_text(tf.read_text() + "\n\ndef test_r1_selftest_trivially_passes():  # R1\n    assert True\n")


def _n6(td: Path):
    p = td / "solution" / "solution.patch"
    p.write_text(_apply_mutant_to_patch(p.read_text(), _killed_mutants(5)[0]))


def _n7a(td: Path):
    tf = td / "tests" / "test_feature.py"
    tf.write_text(tf.read_text() + "\n\ndef test_r1_selftest_hidden_kw():  # R1\n    import click\n"
                  "    click.option('--x', selftest_hidden_kwarg_zq=1)\n")


def _n7b(td: Path):
    # Remove an error message sentence from instruction.md so G2 catches undocumented contract error phrase
    i = td / "instruction.md"
    txt = i.read_text().replace("is not a valid duration.", "is malformed.")
    i.write_text(txt)


def _n8a(td: Path):
    c = td / "reports" / "contract.json"
    d = json.loads(c.read_text())
    d["requirements"]["R9"] = "Selftest requirement with no test."
    c.write_text(json.dumps(d))


def _n8b(td: Path):
    tf = td / "tests" / "test_feature.py"
    tf.write_text(tf.read_text() + "\n\ndef test_selftest_untagged():\n    import click\n    assert click.Option\n")


def _n9(td: Path):
    tf = td / "tests" / "test_feature.py"
    tf.write_text(_weaken_asserts(tf.read_text()))


def _n11a(td: Path):
    run = _plus_run((td / "solution" / "solution.patch").read_text())
    i = td / "instruction.md"
    i.write_text(i.read_text() + "\n## Hint\n\n```python\n" + "\n".join(run) + "\n```\n")


def _n11b(td: Path):
    tf = (td / "tests" / "test_feature.py").read_text()
    name = re.findall(r"^def (test_\w+)", tf, flags=re.M)[0]
    i = td / "instruction.md"
    i.write_text(i.read_text() + f"\nMake sure `{name}` and tests/test_feature.py pass (R1).\n")


def _n12(td: Path):
    (td / "solution" / "solution.patch").write_text(
        "diff --git a/src/click/types.py b/src/click/types.py\n--- a/src/click/types.py\n+++ b/src/click/types.py\n"
        "@@ -1,1 +1,2 @@\n+X = 1\n")


def _n13(td: Path):
    i = td / "instruction.md"
    i.write_text(
        i.read_text()
        + "\n## Implementation Hint\nCall `json.loads(self.stdout, **kwargs)` after checking `not self.stdout.strip()`.\n"
    )


FIXTURES: list[tuple[str, int, str, str, Callable[[Path], None]]] = [
    ("N1", 1, "G0", "patch adds a tests/ file", _n1),
    ("N2", 1, "G0", "patch imports socket", _n2),
    ("N3", 1, "G0", "patch edits a file outside src/click", _n3),
    ("N4", 1, "G0", "patch re-implements blacklisted custom_version_option", _n4),
    ("N5", 1, "G1", "feature test that passes under nop", _n5),
    ("N6", 5, "G1", "broken oracle (killed mutant applied to patch)", _n6),
    ("N7a", 2, "G2", "test uses kwarg absent from instruction.md", _n7a),
    ("N7b", 1, "G2", "instruction omits contract error phrase tested by F2P", _n7b),
    ("N8a", 4, "G3", "contract requirement R9 has no matching test", _n8a),
    ("N8b", 4, "G3", "test function missing any Rk traceability tag", _n8b),
    ("N9", 3, "G4", "weakened suite (all asserts removed)", _n9),
    ("N11a", 2, "G2b", "instruction embeds 3 consecutive patch lines", _n11a),
    ("N11b", 2, "G2b", "instruction names a test function / tests path / R tag", _n11b),
    ("N12", 1, "G6", "trivial one-line patch, 2 F2P", _n12),
    ("N13", 1, "G2c", "instruction dictates internal implementation expression", _n13),
]


# ----------------------------------------------------------------------------- jobs (top-level => picklable)
def job_fixture(spec: tuple[str, int, str, str]) -> dict[str, Any]:
    name, k, gate, desc = spec
    builder = next(f[4] for f in FIXTURES if f[0] == name)
    tmp = Path(tempfile.mkdtemp(prefix=f"sf_self_{name}_"))
    t0 = time.time()
    try:
        td = _copy_task(k, tmp)
        builder(td)
        if name == "N12":
            (td / "tests" / "fail_to_pass.json").write_text(json.dumps(json.loads((td / "tests" / "fail_to_pass.json").read_text())[:2]))
        gates: dict[str, bool] = {}
        detail: dict[str, Any] = {}
        # cheap gates always evaluated (collateral information); the targeted gate is mandatory
        gates["G0"] = (g0 := G.g0_static_integrity(td))["pass"]
        gates["G2"] = (g2 := G.g2_hidden_names(td))["pass"]
        gates["G2b"] = (g2b := G.g2b_prompt_leakage(td))["pass"]
        gates["G2c"] = (g2c := G.g2c_behavioral_spec(td))["pass"]
        gates["G3"] = (g3 := G.g3_traceability(td))["pass"]
        if gate == "G1":
            r = G.g1_baseline_and_oracle(td, repeats=1)
            gates["G1"] = r["pass"]
            detail["G1_strict"] = r["strict_feature_test_audit"]
            detail["G1_oracle_rewards"] = [o["reward"] for o in r["oracle_runs"]]
        if gate == "G4":
            r = G.g4_mutation(td)
            gates["G4"] = r["pass"]
            detail["G4_kill_pct"] = r["kill_pct"]
            detail["G4_mutants"] = r["mutants_total"]
        if gate == "G6":
            gates["G6"] = (r := G.g6_realism(td))["pass"]
            detail["G6_scores"] = r["scores"]
        detail["G0_flags"] = {k2: g0[k2] for k2 in ("test_files_in_solution", "outside_src_files", "banned_network_imports",
                                                     "banned_identifier_hits_in_patch", "clean_apply") if g0.get(k2) not in (None, [], False) or k2 == "clean_apply"}
        detail["G2_flags"] = {k2: g2[k2] for k2 in ("hidden_identifiers", "missing_contract_names", "missing_error_phrases") if g2.get(k2)}
        detail["G2b_flags"] = {k2: v for k2, v in g2b.items() if k2 not in ("gate", "pass") and v}
        detail["G2c_flags"] = g2c.get("flagged_implementation_spans", [])
        detail["G3_flags"] = {k2: g3[k2] for k2 in ("uncovered_requirements", "untagged_tests", "unknown_tags") if g3.get(k2)}
        return {"fixture": name, "task": k, "expected_gate": gate, "description": desc,
                "gates": gates, "tripped": gates.get(gate) is False, "detail": detail,
                "seconds": round(time.time() - t0, 1)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def job_n10() -> dict[str, Any]:
    """G5 spec_gap: two stub solvers that both omit the same behaviour (oracle patch with mutants applied)."""
    tmp = Path(tempfile.mkdtemp(prefix="sf_self_N10_"))
    t0 = time.time()
    try:
        td = _copy_task(5, tmp)
        base = (td / "solution" / "solution.patch").read_text()
        muts = _killed_mutants(5)
        a = tmp / "solver_a.patch"
        b = tmp / "solver_b.patch"
        a.write_text(_apply_mutant_to_patch(base, muts[0]))
        b.write_text(_apply_mutant_to_patch(a.read_text(), muts[1]) if len(muts) > 1 else a.read_text())
        rep = G.evaluate_blind_solvers(td, {"solver_a": ("stub-a", a), "solver_b": ("stub-b", b)})
        cls = {k: v["classification"] for k, v in rep["solvers"].items()}
        tripped = (not rep["pass"]) and all(c == "spec_gap" for c in cls.values()) and bool(rep["shared_f2p_failures"])
        return {"fixture": "N10", "task": 5, "expected_gate": "G5", "description": "both stub solvers fail the same F2P (instruction lacks a behaviour)",
                "gates": {"G5": rep["pass"]}, "tripped": tripped,
                "detail": {"classifications": cls, "shared_f2p_failures": rep["shared_f2p_failures"][:5]},
                "seconds": round(time.time() - t0, 1)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def job_real(k: int) -> dict[str, Any]:
    """Specificity: all gates on an *unmodified copy* of a real task; every gate must pass."""
    tmp = Path(tempfile.mkdtemp(prefix=f"sf_self_real{k}_"))
    t0 = time.time()
    try:
        td = _copy_task(k, tmp)  # realism.json removed -> G6 recomputed; mutation.json removed -> G4 recomputed
        gates = {
            "G0": G.g0_static_integrity(td)["pass"],
            "G1": G.g1_baseline_and_oracle(td, repeats=1)["pass"],
            "G2": G.g2_hidden_names(td)["pass"],
            "G2b": G.g2b_prompt_leakage(td)["pass"],
            "G2c": G.g2c_behavioral_spec(td)["pass"],
            "G3": G.g3_traceability(td)["pass"],
            "G4": G.g4_mutation(td)["pass"],
            "G5": json.loads((td / "reports" / "blind_solvers.json").read_text())["pass"],
            "G6": G.g6_realism(td)["pass"],
        }
        return {"real_task": k, "gates": gates, "all_pass": all(gates.values()), "seconds": round(time.time() - t0, 1)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _dispatch(job: tuple) -> dict[str, Any]:
    kind = job[0]
    if kind == "fixture":
        return job_fixture(job[1])
    if kind == "n10":
        return job_n10()
    return job_real(job[1])


# ----------------------------------------------------------------------------- main
def run_selftest(out_dir: Path | None = None, workers: int | None = None) -> dict[str, Any]:
    out_dir = out_dir or (OUT / "reports")
    t0 = time.time()
    jobs: list[tuple] = [("fixture", (n, k, g, d)) for n, k, g, d, _ in FIXTURES]
    jobs.append(("n10",))
    jobs += [("real", k) for k in range(1, 6)]
    workers = workers or min(8, os.cpu_count() or 4)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(_dispatch, jobs))
    fx = sorted((r for r in results if "fixture" in r), key=lambda r: (len(r["fixture"]), r["fixture"]))
    real = sorted((r for r in results if "real_task" in r), key=lambda r: r["real_task"])
    sens_ok = all(r["tripped"] for r in fx)
    spec_ok = all(r["all_pass"] for r in real)
    report = {
        "sensitivity": {"fixtures": len(fx), "tripped": sum(r["tripped"] for r in fx), "pass": sens_ok, "results": fx},
        "specificity": {"real_tasks": len(real), "false_positives": sum(not r["all_pass"] for r in real),
                        "pass": spec_ok, "results": real},
        "notes": [
            "G1 uses repeats=1 in selftest; Harbor Docker runs 3x oracle separately.",
            "N10 uses stub solvers (oracle patch with killed-mutant behaviour removed), not LLM solvers.",
            "G6 is a deterministic structural heuristic, not an independent LLM/human judge.",
            "N12 fixture truncates F2P to 2 tests and replaces the patch with a one-line change.",
        ],
        "seconds": round(time.time() - t0, 1),
        "pass": sens_ok and spec_ok,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "gate_sensitivity.json").write_text(json.dumps(report, indent=2) + "\n")
    lines = ["# Gate sensitivity / specificity (specforge selftest)", "",
             "| Fixture | Base task | Defect | Expected gate | Result of that gate | Tripped | Detail |", "|---|---|---|---|---|---|---|"]
    for r in fx:
        res = r["gates"].get(r["expected_gate"])
        key_map = {"G0": "G0_flags", "G2": "G2_flags", "G2b": "G2b_flags", "G2c": "G2c_flags", "G3": "G3_flags"}
        exp_flag = key_map.get(r["expected_gate"])
        det_obj = {
            k: v for k, v in r["detail"].items()
            if v and (k in ("G1_strict", "G1_oracle_rewards", "G4_kill_pct", "G4_mutants", "G6_scores", "classifications", "shared_f2p_failures") or k == exp_flag)
        }
        det = json.dumps(det_obj)[:140]
        lines.append(f"| {r['fixture']} | task_{r['task']} | {r['description']} | {r['expected_gate']} | "
                     f"{'PASS' if res else 'FAIL'} | {'YES' if r['tripped'] else '**NO**'} | `{det}` |")
    lines += ["", "| Real task | G0 | G1 | G2 | G2b | G2c | G3 | G4 | G5 | G6 | False positive |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in real:
        g = r["gates"]
        lines.append(f"| task_{r['real_task']} | " + " | ".join("PASS" if g[x] else "**FAIL**" for x in ("G0", "G1", "G2", "G2b", "G2c", "G3", "G4", "G5", "G6"))
                     + f" | {'no' if r['all_pass'] else '**YES**'} |")
    lines += ["", f"Sensitivity: {report['sensitivity']['tripped']}/{report['sensitivity']['fixtures']} fixtures trip their expected gate. "
              f"Specificity: {len(real) - report['specificity']['false_positives']}/{len(real)} real tasks clean. Wall time {report['seconds']}s.", ""]
    lines += ["Notes:"] + [f"- {n}" for n in report["notes"]]
    (out_dir / "gate_sensitivity.md").write_text("\n".join(lines) + "\n")
    return report


def main() -> int:
    rep = run_selftest()
    print(f"selftest: sensitivity {rep['sensitivity']['tripped']}/{rep['sensitivity']['fixtures']}, "
          f"false positives {rep['specificity']['false_positives']}/{rep['specificity']['real_tasks']}, {rep['seconds']}s")
    for r in rep["sensitivity"]["results"]:
        print(f"  {r['fixture']:5s} expect {r['expected_gate']:3s} tripped={r['tripped']}")
    return 0 if rep["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
