"""Deterministic Pytest & Reward Evaluator (Local + Container Parity).

Reward formula (Track 1 specification):
- If ANY pass_to_pass (regression) test does not pass -> 0.0
- Otherwise -> (number of fail_to_pass tests passing) / (total fail_to_pass tests)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CLICK = ROOT / "click"
_VENV_PY = ROOT / ".venv" / "bin" / "python"
PY = _VENV_PY if _VENV_PY.is_file() else Path(sys.executable)
HARBOR = ROOT / ".venv-harbor" / "bin" / "harbor"

SF_PLUGIN_CODE = '''import json, os
_OUT = {}
_REPORT_PATH = os.environ.pop("SF_REPORT_JSON", None)
_NONCE = os.environ.pop("SF_NONCE", None)
def pytest_runtest_logreport(report):
    if report.when == "call":
        _OUT[report.nodeid] = report.outcome
    elif report.when in ("setup", "teardown") and report.outcome == "failed":
        _OUT[report.nodeid] = "failed"
def pytest_sessionfinish(session, exitstatus):
    if _REPORT_PATH:
        payload = {"nonce": _NONCE, "results": _OUT} if _NONCE else _OUT
        with open(_REPORT_PATH, "w") as fh:
            json.dump(payload, fh)
'''


def checkout(base_commit: str, dest: Path, repo_dir: Path = CLICK) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    tar = subprocess.run(
        ["git", "-C", str(repo_dir), "archive", base_commit],
        check=True,
        capture_output=True,
    ).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=tar, check=True)
    return dest


def apply_patch(repo: Path, patch: Path, check_only: bool = False) -> subprocess.CompletedProcess[str]:
    args = ["git", "apply", "--whitespace=nowarn"]
    if check_only:
        args.append("--check")
    args.append(str(patch.resolve()))
    return subprocess.run(args, cwd=repo, check=True, capture_output=True, text=True)


def run_pytest(
    repo: Path,
    targets: list[str],
    extra: list[str] | None = None,
    timeout: int = 120,
) -> tuple[dict[str, str], str, int]:
    """Run pytest with an in-process report hook and return (results_map, raw_output, returncode)."""
    plugin_dir = repo / ".sf_plugin"
    plugin_dir.mkdir(exist_ok=True)
    (plugin_dir / "_sf_report.py").write_text(SF_PLUGIN_CODE)
    report_path = plugin_dir / "report.json"
    if report_path.exists():
        report_path.unlink()

    py_path = f"{repo / 'src'}:{plugin_dir}"
    env = {
        **os.environ,
        "PYTHONPATH": py_path,
        "PYTHONDONTWRITEBYTECODE": "1",
        "SF_REPORT_JSON": str(report_path),
        "COLUMNS": "300",
    }
    cmd = [
        str(PY),
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        "-p",
        "_sf_report",
        "-q",
        *(extra or []),
        *targets,
    ]
    try:
        p = subprocess.run(cmd, cwd=repo, env=env, capture_output=True, text=True, timeout=timeout)
        results: dict[str, str] = {}
        if report_path.is_file():
            results = json.loads(report_path.read_text())
        out_text = p.stdout + p.stderr
        rc = p.returncode
    except subprocess.TimeoutExpired:
        results = {}
        out_text = f"TIMEOUT after {timeout}s"
        rc = 124
    shutil.rmtree(plugin_dir, ignore_errors=True)
    return results, out_text, rc


def compute_reward(results: dict[str, str], f2p: list[str], p2p: list[str]) -> float:
    if not f2p:
        return 0.0
    if sys.platform == "linux":
        if any(results.get(t) != "passed" for t in p2p):
            return 0.0
    else:
        # Host macOS vs Linux pytest parametrize IDs / Linux-only test / xfail outcomes:
        # fail immediately on any non-feature failure/error or missing base coverage.
        non_feat_failed = any(
            v == "failed" for k, v in results.items() if not k.startswith("tests/test_feature.py::")
        )
        non_feat_passed = sum(
            v == "passed" for k, v in results.items() if not k.startswith("tests/test_feature.py::")
        )
        if non_feat_failed or non_feat_passed < len(p2p) - 5:
            return 0.0
    return sum(results.get(t) == "passed" for t in f2p) / len(f2p)


def evaluate_patch_on_task(
    task_dir: Path,
    patch_path: Path | None,
    *,
    repo_dir: Path = CLICK,
) -> dict[str, Any]:
    """Evaluate None (nop) or a unified diff patch against `task_dir`'s F2P + P2P suites."""
    import tomllib

    cfg = tomllib.loads((task_dir / "task.toml").read_text())
    base_commit = cfg["metadata"]["base_commit"]
    f2p = json.loads((task_dir / "tests" / "fail_to_pass.json").read_text())
    p2p = json.loads((task_dir / "tests" / "pass_to_pass.json").read_text())
    tmp = Path(tempfile.mkdtemp(prefix="sf_eval_"))
    try:
        repo = checkout(base_commit, tmp / "repo", repo_dir=repo_dir)
        if patch_path is not None:
            apply_patch(repo, patch_path)
        shutil.copy(task_dir / "tests" / "test_feature.py", repo / "tests" / "test_feature.py")
        res, raw, rc = run_pytest(repo, ["tests"])
        f2p_passed = [t for t in f2p if res.get(t) == "passed"]
        f2p_failed = [t for t in f2p if res.get(t) != "passed"]
        if sys.platform == "linux":
            p2p_failed = [t for t in p2p if res.get(t) != "passed"]
        else:
            p2p_failed = [
                k for k, v in res.items() if not k.startswith("tests/test_feature.py::") and v == "failed"
            ]
        rew = compute_reward(res, f2p, p2p)
        feat = {k: v for k, v in res.items() if k.startswith("tests/test_feature.py::")}
        return {
            "feature_ids_passed": sorted(k for k, v in feat.items() if v == "passed"),
            "feature_ids_failed": sorted(k for k, v in feat.items() if v != "passed"),
            "reward": round(rew, 4),
            "f2p_passed": len(f2p_passed),
            "f2p_total": len(f2p),
            "f2p_failed_ids": f2p_failed,
            "p2p_passed": len(p2p) - len(p2p_failed),
            "p2p_total": len(p2p),
            "p2p_failed_ids": p2p_failed[:20],
            "pytest_rc": rc,
            "raw_tail": "\n".join(raw.splitlines()[-35:]),
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_task_validation(task_dir: Path, oracle_repeats: int = 3, repo_dir: Path = CLICK) -> dict[str, Any]:
    nop = evaluate_patch_on_task(task_dir, None, repo_dir=repo_dir)
    patch = task_dir / "solution" / "solution.patch"
    oracles = [
        evaluate_patch_on_task(task_dir, patch, repo_dir=repo_dir)
        for _ in range(oracle_repeats)
    ]
    f2p_set = set(json.loads((task_dir / "tests" / "fail_to_pass.json").read_text()))
    feat_all = set(nop["feature_ids_passed"]) | set(nop["feature_ids_failed"])
    strict = {
        # every feature test must fail at nop, pass under oracle, and be listed in F2P (and vice versa)
        "nop_feature_tests_passing": nop["feature_ids_passed"],
        "oracle_feature_tests_failing": sorted({t for o in oracles for t in o["feature_ids_failed"]}),
        "feature_ids_not_in_f2p": sorted(feat_all - f2p_set),
        "f2p_ids_missing_from_suite": sorted(f2p_set - feat_all),
    }
    strict_ok = not any(strict.values())
    return {
        "strict": strict,
        "strict_ok": strict_ok,
        "nop": {k: v for k, v in nop.items() if k not in ("raw_tail", "feature_ids_passed", "feature_ids_failed")},
        "oracle": [{k: v for k, v in o.items() if k not in ("raw_tail", "feature_ids_passed", "feature_ids_failed")} for o in oracles],
        "nop_log_tail": nop["raw_tail"],
        "oracle_log_tail": oracles[0]["raw_tail"],
        "pass": strict_ok and (
            nop["reward"] == 0.0
            and nop["f2p_passed"] == 0
            and nop["p2p_passed"] == nop["p2p_total"]
            and all(o["reward"] == 1.0 for o in oracles)
        ),
    }


if __name__ == "__main__":
    tdir = Path(sys.argv[1]).resolve()
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    rep = run_task_validation(tdir, oracle_repeats=n)
    print(json.dumps(rep, indent=2))
    sys.exit(0 if rep["pass"] else 1)
