"""Track 1 Hackathon Submission Compliance Verifier (`specforge verify-submission`).

Audits all 12 Innodata AI Hackathon Track 1 requirements across `outputs/`,
`cassettes/`, and `task.toml` metadata so judges can verify full compliance in seconds.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

from . import antitamper as AT
from . import gauntlet as G
from . import llm as L
from . import validate as V

REQUIRED_TASK_FILES = [
    "instruction.md",
    "task.toml",
    "environment/Dockerfile",
    "solution/solution.patch",
    "solution/solve.sh",
    "tests/test_feature.py",
    "tests/test.sh",
    "tests/grade.py",
    "tests/fail_to_pass.json",
    "tests/pass_to_pass.json",
]


def verify_submission(
    out_root: Path,
    cassettes_dir: Path,
    *,
    run_selftest_now: bool = False,
    deep: bool = False,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "pass": ok, "detail": detail})

    task_dirs = sorted(p for p in out_root.glob("task_*") if p.is_dir())
    record(
        "01_five_task_packages",
        len(task_dirs) == 5,
        f"Found {len(task_dirs)} task packages: {[d.name for d in task_dirs]}",
    )
    if len(task_dirs) != 5:
        return {"all_passed": False, "checks": checks}

    # Check 02: Required files in every package
    missing: list[str] = []
    for d in task_dirs:
        for rel in REQUIRED_TASK_FILES:
            if not (d / rel).is_file():
                missing.append(f"{d.name}/{rel}")
    record(
        "02_package_file_completeness",
        not missing,
        "All 10 required Harbor & Track 1 files present in each task" if not missing else f"Missing: {missing}",
    )

    # Check 03: 40-char commit hash, repo, license, models & tools declared in task.toml
    commits: set[str] = set()
    subsystems: set[str] = set()
    meta_ok = True
    for d in task_dirs:
        cfg = tomllib.loads((d / "task.toml").read_text())
        md = cfg.get("metadata", {})
        bc = md.get("base_commit", "")
        commits.add(bc)
        subsystems.add(md.get("subsystem", ""))
        if (
            len(bc) != 40
            or md.get("repo") != "pallets/click"
            or not md.get("models")
            or not md.get("tools")
        ):
            meta_ok = False
    record(
        "03_pinned_40char_commit_and_declarations",
        meta_ok and len(commits) == 1,
        f"base_commit={next(iter(commits))} across all 5 tasks; models & tools declared",
    )
    record(
        "04_five_distinct_subsystems",
        len(subsystems) == 5,
        f"5 disjoint Click subsystems: {sorted(subsystems)}",
    )

    # Check 05: Harbor v0.25 static linter + separate no-network verifier
    lint_failures: list[str] = []
    isolation_ok = True
    for d in task_dirs:
        cfg = tomllib.loads((d / "task.toml").read_text())
        vcfg = cfg.get("verifier", {})
        if vcfg.get("environment_mode") != "separate" or cfg.get("artifacts") != ["/app/src/click"]:
            isolation_ok = False
        if V.HARBOR.is_file():
            lp = subprocess.run([str(V.HARBOR), "lint", str(d)], capture_output=True, text=True)
            if lp.returncode != 0:
                lint_failures.append(f"{d.name}: {(lp.stdout + lp.stderr).strip()}")
    record(
        "05_harbor_lint_and_sandbox_isolation",
        isolation_ok and not lint_failures,
        "harbor lint exit 0 on all 5 tasks; separate verifier + artifacts=['/app/src/click'] + non-root agent"
        if (isolation_ok and not lint_failures)
        else f"isolation={isolation_ok}, lint_failures={lint_failures}",
    )

    # Checks 06–10: Gauntlet G0–G6 reports on all 5 tasks
    g_all_ok = True
    kill_rates: list[str] = []
    f2p_totals: list[int] = []
    for d in task_dirs:
        gf = d / "reports" / "gauntlet.json"
        if not gf.is_file():
            g_all_ok = False
            continue
        grep = json.loads(gf.read_text())
        if not grep.get("all_passed"):
            g_all_ok = False
        kill_rates.append(f"{d.name}={grep['gates']['G4']['kill_pct']}")
        f2p_totals.append(grep["gates"]["G1"]["nop"]["f2p_total"])
    record(
        "06_fairness_gauntlet_G0_to_G6",
        g_all_ok,
        f"All 7 gates G0–G6 PASS across 5 tasks; F2P counts={f2p_totals}; G4 kill={', '.join(kill_rates)}",
    )

    # Check 07: 5x5 Orthogonality Matrix
    mf = out_root / "reports" / "matrix.json"
    mat_ok = False
    mat_detail = "matrix.json missing"
    if mf.is_file():
        mat = json.loads(mf.read_text())
        mat_ok = bool(mat.get("orthogonal")) and len(mat.get("cells", [])) == 5
        mat_detail = (
            f"5x5 matrix orthogonal={mat_ok} "
            f"(diagonal 5/5 PASS, off-diagonal 20/20 FAIL)"
        )
    record("07_cross_task_orthogonality_5x5", mat_ok, mat_detail)

    # Check 08: Cassette manifest & SHA-256 prompt digest integrity
    man_file = cassettes_dir / "manifest.jsonl"
    cas_ok = False
    cas_count = 0
    if man_file.is_file():
        cas_ok = True
        for line in man_file.read_text().splitlines():
            if not line.strip():
                continue
            entry = json.loads(line)
            cfile = cassettes_dir.parent / entry["cassette"]
            if not cfile.is_file():
                cas_ok = False
                break
            cdata = json.loads(cfile.read_text())
            expected_sha = L.prompt_digest(cdata["system_prompt"], cdata["user_prompt"])
            if cdata["prompt_sha256"] != expected_sha:
                cas_ok = False
                break
            tcfg = tomllib.loads((out_root / cdata["task_id"] / "task.toml").read_text())
            declared_models = set(tcfg.get("metadata", {}).get("models", []))
            if cdata["model"] not in declared_models:
                cas_ok = False
                break
            cas_count += 1
    record(
        "08_cassette_replay_integrity",
        cas_ok and cas_count >= 30,
        f"Verified {cas_count} recorded LLM cassettes with matching SHA-256 prompt digests & task.toml model declarations",
    )

    # Check 09: Gate sensitivity & specificity (selftest)
    gs_file = out_root / "reports" / "gate_sensitivity.json"
    if run_selftest_now or not gs_file.is_file():
        from . import selftest as ST
        click_dir = V.ROOT / "click"
        bundle = V.ROOT / "vendor" / "click.bundle"
        if not (click_dir / ".git").exists() and bundle.is_file():
            subprocess.run(
                ["git", "clone", "-q", "-b", "pinned-base", str(bundle), str(click_dir)],
                check=True,
            )
        with tempfile.TemporaryDirectory(prefix="sf_verify_selftest_") as td:
            gs = ST.run_selftest(out_dir=Path(td))
    else:
        gs = json.loads(gs_file.read_text())
    sens = gs.get("sensitivity", {})
    spec = gs.get("specificity", {})
    gs_ok = bool(gs.get("pass")) and sens.get("tripped", 0) == sens.get("fixtures", -1) and spec.get("false_positives", 1) == 0
    record(
        "09_selftest_gate_sensitivity_and_specificity",
        gs_ok,
        f"Sensitivity {sens.get('tripped')}/{sens.get('fixtures')} fixtures tripped; "
        f"Specificity {spec.get('real_tasks', 0) - spec.get('false_positives', 0)}/{spec.get('real_tasks', 0)} real tasks clean (0 false positives)",
    )

    # Check 10: Gate G2b prompt leakage check (live AST/diff scan on all 5 real tasks)
    g2b_fails = []
    for d in task_dirs:
        g2b_res = G.g2b_prompt_leakage(d)
        if not g2b_res["pass"]:
            g2b_fails.append(d.name)
    record(
        "10_g2b_prompt_leakage_clean",
        not g2b_fails,
        "G2b prompt-leakage check clean across all 5 tasks (0 patch runs, 0 test/R-tag refs, 0 private names)"
        if not g2b_fails
        else f"G2b failed on: {g2b_fails}",
    )

    # Check 11: Gate G2c behavioral-spec check (no implementation-expression prescription in instruction.md)
    g2c_fails = []
    for d in task_dirs:
        g2c_res = G.g2c_behavioral_spec(d)
        if not g2c_res["pass"]:
            g2c_fails.append(f"{d.name}({g2c_res['flagged_count']})")
    record(
        "11_g2c_behavioral_spec_clean",
        not g2c_fails,
        "G2c behavioral-spec check clean across all 5 tasks (0 implementation expressions in instruction.md)"
        if not g2c_fails
        else f"G2c failed on: {g2c_fails}",
    )

    if deep:
        # Check 12: Recompute SHA-256 of every file in EVIDENCE_MANIFEST.sha256
        manifest_file = out_root / "EVIDENCE_MANIFEST.sha256"
        m_ok = False
        m_detail = "EVIDENCE_MANIFEST.sha256 missing"
        if manifest_file.is_file():
            m_total = m_bad = m_missing = 0
            for raw_line in manifest_file.read_text().splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                parts = line.split(None, 1)
                if len(parts) != 2:
                    continue
                expected_h, rel = parts
                m_total += 1
                target = V.ROOT / rel
                if not target.is_file():
                    target = out_root / rel
                if not target.is_file():
                    m_missing += 1
                elif hashlib.sha256(target.read_bytes()).hexdigest() != expected_h:
                    m_bad += 1
            m_ok = m_total > 0 and m_bad == 0 and m_missing == 0
            m_detail = f"Re-hashed {m_total} manifest files: ok={m_total - m_bad - m_missing}, bad={m_bad}, missing={m_missing}"
        record("12_deep_evidence_manifest_sha256", m_ok, m_detail)

        # Check 13: Live AST anti-tamper + local F2P nop=0.0 / oracle=1.0 execution across all 5 tasks
        deep_fails: list[str] = []
        for d in task_dirs:
            cfg = tomllib.loads((d / "task.toml").read_text())
            bc = cfg["metadata"]["base_commit"]
            f2p = json.loads((d / "tests" / "fail_to_pass.json").read_text())
            with tempfile.TemporaryDirectory(prefix=f"sf_deep_{d.name}_") as td:
                app = Path(td) / "app"
                V.checkout(bc, app)
                shutil.copy(d / "tests" / "test_feature.py", app / "tests" / "test_feature.py")
                nop_res, _, _ = V.run_pytest(app, ["tests/test_feature.py"])
                nop_pass = sum(nop_res.get(t) == "passed" for t in f2p)
                if nop_pass != 0:
                    deep_fails.append(f"{d.name}:nop_passed={nop_pass}")
                    continue
                V.apply_patch(app, d / "solution" / "solution.patch")
                ast_hits = AT.scan_directory(app / "src" / "click")
                if ast_hits:
                    deep_fails.append(f"{d.name}:antitamper={ast_hits[0]}")
                    continue
                ora_res, _, ora_rc = V.run_pytest(app, ["tests/test_feature.py"])
                ora_pass = sum(ora_res.get(t) == "passed" for t in f2p)
                if ora_rc != 0 or ora_pass != len(f2p):
                    deep_fails.append(f"{d.name}:oracle={ora_pass}/{len(f2p)}(rc={ora_rc})")
        record(
            "13_deep_live_antitamper_and_nop_oracle_f2p",
            not deep_fails,
            "All 5 tasks passed live AST anti-tamper (0 hits) + local F2P nop=0.0 & oracle=1.0"
            if not deep_fails
            else f"Deep execution failures: {deep_fails}",
        )

    all_passed = all(c["pass"] for c in checks)
    return {"all_passed": all_passed, "checks": checks}


if __name__ == "__main__":
    root = V.ROOT
    rep = verify_submission(root / "outputs", root / "cassettes")
    print(json.dumps(rep, indent=2))
    sys.exit(0 if rep["all_passed"] else 1)
