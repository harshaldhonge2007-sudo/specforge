"""Preflight environment checker (`specforge doctor`).

Verifies host dependencies before running `specforge run` or `specforge verify-submission`,
producing clear, actionable fix hints instead of cryptic downstream test failures
(such as 61 `test_echo_via_pager` failures when `less` is missing).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import llm as L
from . import validate as V

PINNED_COMMIT = "8b19813f2bfca99f1018a587a8cf54fc959f2e5d"
RECOMMENDED_PYTEST = "8.4.1"


def _check_python() -> dict[str, Any]:
    ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    ok = sys.version_info >= (3, 11)
    return {
        "name": "python>=3.11",
        "required": True,
        "status": "PASS" if ok else "FAIL",
        "detail": f"Python {ver}",
        "hint": "" if ok else "Install Python >= 3.11 (e.g. brew install python@3.12 or apt-get install python3.12).",
    }


def _check_binary(name: str, required: bool, hint: str) -> dict[str, Any]:
    path = shutil.which(name)
    ok = path is not None
    return {
        "name": name,
        "required": required,
        "status": "PASS" if ok else ("FAIL" if required else "INFO"),
        "detail": path if ok else f"`{name}` not found on PATH",
        "hint": "" if ok else hint,
    }


def _check_pytest() -> dict[str, Any]:
    try:
        p = subprocess.run(
            [str(V.PY), "-m", "pytest", "--version"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        out = (p.stdout + p.stderr).strip().splitlines()[0] if (p.stdout + p.stderr).strip() else ""
        if p.returncode != 0:
            return {
                "name": f"pytest=={RECOMMENDED_PYTEST}",
                "required": True,
                "status": "FAIL",
                "detail": f"pytest not available in {V.PY}: {out}",
                "hint": f"Run `{V.PY} -m pip install pytest=={RECOMMENDED_PYTEST}`.",
            }
        exact = RECOMMENDED_PYTEST in out
        return {
            "name": f"pytest=={RECOMMENDED_PYTEST}",
            "required": True,
            "status": "PASS" if exact else "WARN",
            "detail": out,
            "hint": ""
            if exact
            else f"Recommended pytest=={RECOMMENDED_PYTEST} for exact Linux P2P nodeid parity (`pip install pytest=={RECOMMENDED_PYTEST}`).",
        }
    except Exception as exc:
        return {
            "name": f"pytest=={RECOMMENDED_PYTEST}",
            "required": True,
            "status": "FAIL",
            "detail": f"Failed to invoke pytest: {exc}",
            "hint": f"Install pytest=={RECOMMENDED_PYTEST} into the active environment.",
        }


def _check_click_checkout(repo_dir: Path, expected_commit: str = PINNED_COMMIT) -> dict[str, Any]:
    bundle = V.ROOT / "vendor" / "click.bundle"
    if not shutil.which("git"):
        return {
            "name": "click@pinned-commit",
            "required": True,
            "status": "FAIL",
            "detail": "Cannot verify Click checkout because `git` is not on PATH",
            "hint": "Install `git` first (`brew install git` or `apt-get install -y git`).",
        }
    if not (repo_dir / ".git").exists():
        hint = (
            f"Run `git clone -b pinned-base {bundle} {repo_dir}` (offline) "
            f"or `git clone https://github.com/pallets/click.git {repo_dir} && git -C {repo_dir} checkout {expected_commit}`."
        )
        return {
            "name": "click@pinned-commit",
            "required": True,
            "status": "FAIL",
            "detail": f"Click repo not found at {repo_dir}",
            "hint": hint,
        }
    p = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", f"{expected_commit}^{{commit}}"],
        capture_output=True,
        text=True,
    )
    if p.returncode != 0 or p.stdout.strip() != expected_commit:
        return {
            "name": "click@pinned-commit",
            "required": True,
            "status": "FAIL",
            "detail": f"Commit {expected_commit} not present in {repo_dir}",
            "hint": f"Run `git -C {repo_dir} fetch --tags` or re-clone from `vendor/click.bundle`.",
        }
    head = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    return {
        "name": "click@pinned-commit",
        "required": True,
        "status": "PASS",
        "detail": f"{repo_dir.name} has pinned commit {expected_commit[:12]} (HEAD={head[:12]})",
        "hint": "",
    }


def _check_docker() -> dict[str, Any]:
    path = shutil.which("docker")
    if not path:
        return {
            "name": "docker (optional)",
            "required": False,
            "status": "INFO",
            "detail": "docker CLI not found (optional for host replay; required for clean-room Docker & Harbor runs)",
            "hint": "Install Docker Desktop or Docker Engine to run containerized Harbor verification.",
        }
    p = subprocess.run(["docker", "info"], capture_output=True, text=True, timeout=10)
    if p.returncode == 0:
        return {
            "name": "docker (optional)",
            "required": False,
            "status": "PASS",
            "detail": f"docker daemon reachable ({path})",
            "hint": "",
        }
    return {
        "name": "docker (optional)",
        "required": False,
        "status": "INFO",
        "detail": f"docker CLI installed ({path}) but daemon is not running",
        "hint": "Start Docker Desktop / dockerd before running `docker build` or `scripts/validate_all_harbor.sh`.",
    }


def _check_harbor() -> dict[str, Any]:
    harbor_bin = V.HARBOR if V.HARBOR.is_file() else (Path(shutil.which("harbor")) if shutil.which("harbor") else None)
    if harbor_bin and harbor_bin.is_file():
        return {
            "name": "harbor (optional)",
            "required": False,
            "status": "PASS",
            "detail": f"harbor CLI available ({harbor_bin.name})",
            "hint": "",
        }
    return {
        "name": "harbor (optional)",
        "required": False,
        "status": "INFO",
        "detail": "harbor CLI not installed (optional for offline replay; required for Docker Harbor trials)",
        "hint": "Install into an isolated venv: `python3 -m venv .venv-harbor && .venv-harbor/bin/pip install harbor==0.25.0`.",
    }


def _check_env_keys(root: Path) -> dict[str, Any]:
    L.load_dotenv_clean(root)
    valid_keys = []
    for k in ("GEMINI_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY", "GROQ_API_KEY", "TOGETHER_API_KEY"):
        if L.is_valid_api_key(os.environ.get(k)):
            valid_keys.append(k)
    if valid_keys:
        return {
            "name": "api_keys (optional)",
            "required": False,
            "status": "PASS",
            "detail": f"Valid API key(s) configured for live mode: {', '.join(valid_keys)}",
            "hint": "",
        }
    return {
        "name": "api_keys (optional)",
        "required": False,
        "status": "INFO",
        "detail": "No live API keys configured (not needed for --replay or verify-submission)",
        "hint": "For live generation, set GEMINI_API_KEY or OPENAI_API_KEY in `.env`.",
    }


def run_doctor(
    repo_dir: Path | None = None,
    *,
    expected_commit: str = PINNED_COMMIT,
    root: Path | None = None,
) -> dict[str, Any]:
    root = root or V.ROOT
    repo_dir = repo_dir or (root / "click")
    checks = [
        _check_python(),
        _check_binary("git", True, "Install git (`brew install git` or `apt-get install -y git`)."),
        _check_binary(
            "less",
            True,
            "Install `less` (`brew install less` on macOS, `apt-get install -y less` on Debian/Ubuntu). "
            "Without `less`, Click's `test_echo_via_pager` P2P tests fail!",
        ),
        _check_pytest(),
        _check_click_checkout(repo_dir, expected_commit=expected_commit),
        _check_docker(),
        _check_harbor(),
        _check_env_keys(root),
    ]
    failed_required = [c for c in checks if c["required"] and c["status"] == "FAIL"]
    return {
        "ok": len(failed_required) == 0,
        "failed_required": [c["name"] for c in failed_required],
        "checks": checks,
    }


def format_doctor_report(rep: dict[str, Any]) -> str:
    lines = ["SpecForge Doctor (Preflight Environment Check)", "=" * 48]
    for c in rep["checks"]:
        tag = f"[{c['status']:<4}]"
        lines.append(f"  {tag} {c['name']:<22} {c['detail']}")
        if c["hint"]:
            lines.append(f"         -> Fix: {c['hint']}")
    lines.append("=" * 48)
    lines.append("Result: READY" if rep["ok"] else f"Result: BLOCKED ({', '.join(rep['failed_required'])})")
    return "\n".join(lines)


def preflight_or_die(
    repo_dir: Path | None = None,
    *,
    expected_commit: str = PINNED_COMMIT,
    quiet_on_ok: bool = True,
) -> dict[str, Any]:
    rep = run_doctor(repo_dir=repo_dir, expected_commit=expected_commit)
    if not rep["ok"]:
        print(format_doctor_report(rep), file=sys.stderr)
        raise SystemExit(2)
    if not quiet_on_ok:
        print(format_doctor_report(rep))
    return rep
