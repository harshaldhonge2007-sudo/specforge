#!/usr/bin/env python3
"""G10: 5x Multi-Environment Flakiness Matrix for SpecForge Tasks.

Runs each task's F2P + P2P suite 5 times across varied environment variables:
  - PYTHONHASHSEED (0, 42, 1337, 9999, 314159)
  - COLUMNS (60, 80, 120, 200, 300) — tests help-formatting width sensitivity
  - TZ (UTC, America/New_York, Asia/Kolkata, Europe/London, Pacific/Auckland)
  - LANG / LC_ALL (C.UTF-8 / en_US.UTF-8)
  - CI (0 / 1)
  - Shuffled F2P test execution order (deterministic per run)

Writes `outputs/reports/flakiness_matrix.json`.
"""
from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from specforge import validate as V

ENV_MATRIX = [
    {"run": 1, "PYTHONHASHSEED": "0", "COLUMNS": "60", "TZ": "UTC", "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "CI": "0", "shuffle_seed": 101},
    {"run": 2, "PYTHONHASHSEED": "42", "COLUMNS": "80", "TZ": "America/New_York", "LC_ALL": "en_US.UTF-8", "LANG": "en_US.UTF-8", "CI": "1", "shuffle_seed": 202},
    {"run": 3, "PYTHONHASHSEED": "1337", "COLUMNS": "120", "TZ": "Asia/Kolkata", "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "CI": "1", "shuffle_seed": 303},
    {"run": 4, "PYTHONHASHSEED": "9999", "COLUMNS": "200", "TZ": "Europe/London", "LC_ALL": "en_US.UTF-8", "LANG": "en_US.UTF-8", "CI": "0", "shuffle_seed": 404},
    {"run": 5, "PYTHONHASHSEED": "314159", "COLUMNS": "300", "TZ": "Pacific/Auckland", "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "CI": "1", "shuffle_seed": 505},
]

SHUFFLE_CONFTEST = """import os, random
def pytest_collection_modifyitems(items):
    seed = os.environ.get("SF_SHUFFLE_SEED")
    if seed is not None:
        rng = random.Random(int(seed))
        rng.shuffle(items)
"""


def run_task_matrix(task_dir: Path) -> dict[str, Any]:
    cfg = tomllib.loads((task_dir / "task.toml").read_text())
    base_commit = cfg["metadata"]["base_commit"]
    f2p = json.loads((task_dir / "tests" / "fail_to_pass.json").read_text())
    p2p = json.loads((task_dir / "tests" / "pass_to_pass.json").read_text())

    tmp = Path(tempfile.mkdtemp(prefix=f"sf_flake_{task_dir.name}_"))
    try:
        repo = V.checkout(base_commit, tmp / "repo")
        V.apply_patch(repo, task_dir / "solution" / "solution.patch")
        shutil.copy(task_dir / "tests" / "test_feature.py", repo / "tests" / "test_feature.py")

        plugin_dir = repo / ".sf_flake_plugin"
        plugin_dir.mkdir(exist_ok=True)
        (plugin_dir / "_sf_report.py").write_text(V.SF_PLUGIN_CODE)
        (plugin_dir / "_sf_shuffle.py").write_text(SHUFFLE_CONFTEST)

        runs: list[dict[str, Any]] = []
        for spec in ENV_MATRIX:
            rep_file = plugin_dir / f"rep_{spec['run']}.json"
            if rep_file.exists():
                rep_file.unlink()
            env = {
                **os.environ,
                "PYTHONPATH": f"{repo / 'src'}:{plugin_dir}",
                "PYTHONDONTWRITEBYTECODE": "1",
                "SF_REPORT_JSON": str(rep_file),
                "SF_SHUFFLE_SEED": str(spec["shuffle_seed"]),
                "PYTHONHASHSEED": spec["PYTHONHASHSEED"],
                "COLUMNS": spec["COLUMNS"],
                "TZ": spec["TZ"],
                "LC_ALL": spec["LC_ALL"],
                "LANG": spec["LANG"],
                "CI": spec["CI"],
            }
            t0 = time.time()
            p = subprocess.run(
                [
                    str(V.PY), "-m", "pytest",
                    "-p", "no:cacheprovider",
                    "-p", "_sf_report",
                    "-p", "_sf_shuffle",
                    "-q", "tests",
                ],
                cwd=repo,
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
            )
            dt = round(time.time() - t0, 2)
            res = json.loads(rep_file.read_text()) if rep_file.is_file() else {}
            f2p_pass = sum(1 for t in f2p if res.get(t) == "passed")
            f2p_fail = [t for t in f2p if res.get(t) != "passed"]
            p2p_fail = [k for k, v in res.items() if not k.startswith("tests/test_feature.py::") and v in ("failed", "error")]
            rew = round(V.compute_reward(res, f2p, p2p), 4)
            runs.append({
                "run": spec["run"],
                "env": {k: spec[k] for k in ("PYTHONHASHSEED", "COLUMNS", "TZ", "LANG", "CI", "shuffle_seed")},
                "reward": rew,
                "f2p_passed": f2p_pass,
                "f2p_total": len(f2p),
                "f2p_failed": f2p_fail[:5],
                "p2p_failed": p2p_fail[:5],
                "pytest_rc": p.returncode,
                "seconds": dt,
                "pass": rew == 1.0 and p.returncode == 0,
            })
        return {
            "task_id": task_dir.name,
            "slug": cfg["metadata"]["slug"],
            "runs_total": len(runs),
            "runs_passed": sum(1 for r in runs if r["pass"]),
            "flakes": sum(1 for r in runs if not r["pass"]),
            "zero_flake": all(r["pass"] for r in runs),
            "runs": runs,
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    out_root = ROOT / "outputs"
    tdirs = sorted(p for p in out_root.glob("task_*") if p.is_dir())
    report: dict[str, Any] = {"matrix_runs_per_task": len(ENV_MATRIX), "tasks": {}}
    for td in tdirs:
        print(f"[flakiness] Running 5x env/order matrix on {td.name} ...", flush=True)
        r = run_task_matrix(td)
        report["tasks"][td.name] = r
        print(f"  {td.name}: {r['runs_passed']}/{r['runs_total']} passed, flakes={r['flakes']}", flush=True)
    report["total_runs"] = sum(t["runs_total"] for t in report["tasks"].values())
    report["total_passed"] = sum(t["runs_passed"] for t in report["tasks"].values())
    report["total_flakes"] = sum(t["flakes"] for t in report["tasks"].values())
    report["all_zero_flake"] = report["total_flakes"] == 0

    dest = out_root / "reports" / "flakiness_matrix.json"
    dest.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Flakiness matrix complete: {report['total_passed']}/{report['total_runs']} passed, flakes={report['total_flakes']}")
    return 0 if report["all_zero_flake"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
