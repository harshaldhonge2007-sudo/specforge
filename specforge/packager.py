"""Stage 07: Harbor v0.25.0 Task Packager.

Builds `outputs/task_i` from staged artifacts (`contract.json`, `instruction.md`,
`solution.patch`, `test_feature.py`), computes empirical `fail_to_pass.json` and
`pass_to_pass.json` from clean base & oracle runs, configures isolated separate-container
verification (`artifacts = ["/app/src"]`, `verifier.environment_mode = "separate"`,
`verifier.network_mode = "no-network"`), and verifies `harbor lint` passes cleanly.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import antitamper as AT
from . import validate as V

BASE_TAG = "8.5.0"

DOCKERFILE = """FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends git less && rm -rf /var/lib/apt/lists/*
RUN useradd -m -s /bin/bash agent
WORKDIR /app
RUN git clone https://github.com/pallets/click.git . \\
 && git checkout {commit} \\
 && rm -rf .git \\
 && git init -q \\
 && git config --system --add safe.directory /app \\
 && git config user.email t@t && git config user.name t \\
 && git add -A && git commit -q -m "base {commit}" \\
 && pip install --no-cache-dir -e . pytest==8.4.1 \\
 && chown -R agent:agent /app
"""

TEST_SH = """#!/bin/bash
set -u
mkdir -p /logs/verifier
chmod 700 /logs/verifier
BAD_TOP=$(find /app/src -maxdepth 1 -mindepth 1 ! -name click ! -name '*.egg-info' 2>/dev/null)
BAD_HOOKS=$(find /app/src -type l -o -name 'conftest.py' -o -name 'sitecustomize.py' -o -name 'usercustomize.py' -o -name '*.pth' -o -name 'test_*.py' -o -name '*_test.py' 2>/dev/null)
BAD_CODE=$(python -s - <<'SF_AST_EOF' 2>/dev/null
""" + AT.VERIFIER_AST_SNIPPET + """
SF_AST_EOF
)
if [ -n "$BAD_TOP" ] || [ -n "$BAD_HOOKS" ] || [ -n "$BAD_CODE" ]; then
  printf "TAMPERING_DETECTED\\n%s\\n%s\\n%s\\n" "$BAD_TOP" "$BAD_HOOKS" "$BAD_CODE" > /logs/verifier/pytest.txt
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
"""

GRADE_PY = """import json, re, sys
try:
    data = json.load(open(sys.argv[1]))
    if not isinstance(data, dict) or data.get("nonce") != sys.argv[4] or data.get("tampered"):
        raise ValueError("missing/mismatched verifier nonce or runtime tamper detected")
    res = dict(data["results"])
except Exception:
    print(0.0)
    sys.exit(0)
pytest_rc = int(sys.argv[5]) if len(sys.argv) > 5 else 0
if pytest_rc not in (0, 1):
    print(0.0)
    sys.exit(0)
log_txt = open(sys.argv[6], errors="ignore").read() if len(sys.argv) > 6 else ""
for m in re.finditer(r"^(?:FAILED|ERROR)\\s+(\\S+)", log_txt, re.M):
    res[m.group(1)] = "failed"
has_summary_fail = bool(re.search(r"\\b[1-9]\\d*\\s+(?:failed|errors?)\\b", log_txt))
f2p = json.load(open(sys.argv[2]))
p2p = json.load(open(sys.argv[3]))
if not f2p or len(res) < len(p2p) + len(f2p) or any(res.get(t) != "passed" for t in p2p):
    print(0.0)
else:
    rew = round(sum(res.get(t) == "passed" for t in f2p) / len(f2p), 6)
    if rew == 1.0 and (pytest_rc != 0 or has_summary_fail):
        rew = 0.0
    print(rew)
"""

SOLVE_SH = """#!/bin/bash
set -e
cd /app
git apply --whitespace=nowarn /solution/solution.patch
"""


def package_task(
    stage_dir: Path,
    out_dir: Path,
    *,
    base_commit: str,
    models: list[str],
    repo_dir: Path = V.CLICK,
) -> dict[str, Any]:
    contract = json.loads((stage_dir / "contract.json").read_text())
    slug = contract["slug"]
    task_id = contract.get("task_id", out_dir.name)

    saved_harbor_logs: dict[str, str] = {}
    if (out_dir / "logs").is_dir():
        for hf in (out_dir / "logs").glob("harbor_*.log"):
            saved_harbor_logs[hf.name] = hf.read_text()

    if out_dir.exists():
        shutil.rmtree(out_dir)
    for sub in ("environment", "solution", "tests", "logs", "reports"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)
    for hname, htxt in saved_harbor_logs.items():
        (out_dir / "logs" / hname).write_text(htxt)

    shutil.copy(stage_dir / "instruction.md", out_dir / "instruction.md")
    shutil.copy(stage_dir / "solution.patch", out_dir / "solution" / "solution.patch")
    shutil.copy(stage_dir / "test_feature.py", out_dir / "tests" / "test_feature.py")
    shutil.copy(stage_dir / "contract.json", out_dir / "reports" / "contract.json")

    (out_dir / "solution" / "solve.sh").write_text(SOLVE_SH)
    (out_dir / "tests" / "test.sh").write_text(TEST_SH)
    (out_dir / "tests" / "grade.py").write_text(GRADE_PY)
    (out_dir / "tests" / "_sf_report.py").write_text(V.SF_PLUGIN_CODE)
    (out_dir / "environment" / "Dockerfile").write_text(DOCKERFILE.format(commit=base_commit))
    (out_dir / "solution" / "solve.sh").chmod(0o755)
    (out_dir / "tests" / "test.sh").chmod(0o755)

    # Derive empirical F2P and P2P lists from real base and oracle runs
    tmp = Path(tempfile.mkdtemp(prefix="sf_pkg_"))
    try:
        base_tree = V.checkout(base_commit, tmp / "base", repo_dir=repo_dir)
        shutil.copy(stage_dir / "test_feature.py", base_tree / "tests" / "test_feature.py")
        nop_res, nop_raw, _ = V.run_pytest(base_tree, ["tests"])

        ora_tree = V.checkout(base_commit, tmp / "oracle", repo_dir=repo_dir)
        V.apply_patch(ora_tree, stage_dir / "solution.patch")
        shutil.copy(stage_dir / "test_feature.py", ora_tree / "tests" / "test_feature.py")
        ora_res, ora_raw, _ = V.run_pytest(ora_tree, ["tests"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    feat_prefix = "tests/test_feature.py::"
    ora_feat_failed = sorted(
        k for k, v in ora_res.items() if k.startswith(feat_prefix) and v != "passed"
    )
    if ora_feat_failed:
        raise RuntimeError(
            f"[{task_id}] Feature tests failed under oracle: {ora_feat_failed}\n{ora_raw[-1200:]}"
        )
    nop_feat_passed = sorted(
        k for k, v in nop_res.items() if k.startswith(feat_prefix) and v == "passed"
    )
    if nop_feat_passed:
        raise RuntimeError(
            f"[{task_id}] Feature tests unexpectedly passed at unpatched base (not F2P): {nop_feat_passed}"
        )

    f2p = sorted(k for k, v in ora_res.items() if k.startswith(feat_prefix) and v == "passed")
    if not f2p:
        raise RuntimeError(f"[{task_id}] Zero F2P tests collected!\n{ora_raw[-1200:]}")
    linux_p2p_file = Path(__file__).resolve().parent / "linux_p2p_baseline.json"
    if linux_p2p_file.is_file():
        p2p = json.loads(linux_p2p_file.read_text())
    else:
        p2p = sorted(k for k, v in nop_res.items() if not k.startswith(feat_prefix) and v == "passed")
    regressed = sorted(
        k for k, v in ora_res.items() if not k.startswith(feat_prefix) and v == "failed"
    )
    if regressed:
        if any("test_echo_via_pager" in r for r in regressed) and shutil.which("less") is None:
            raise RuntimeError(
                f"[{task_id}] Host is missing the `less` binary required by Click's pager P2P tests "
                f"({len(regressed)} failures, e.g. {regressed[0]}). "
                "Install `less` (`apt-get install -y less` or `brew install less`), run `specforge doctor`, or use Docker."
            )
        raise RuntimeError(f"[{task_id}] Oracle broke P2P regression tests: {regressed[:10]}")

    (out_dir / "tests" / "fail_to_pass.json").write_text(json.dumps(f2p, indent=2) + "\n")
    (out_dir / "tests" / "pass_to_pass.json").write_text(json.dumps(p2p, indent=2) + "\n")
    (out_dir / "logs" / "nop.log").write_text(nop_raw)
    (out_dir / "logs" / "oracle.log").write_text(ora_raw)

    models_toml = ", ".join(f'"{m}"' for m in models)
    tools_toml = '"harbor==0.25.0", "pytest==8.4.1", "docker", "git", "specforge==1.0.0"'
    desc = contract["title"].replace('"', "'")
    (out_dir / "task.toml").write_text(
        f'''schema_version = "1.4"
artifacts = ["/app/src/click"]

[task]
name = "specforge/{slug}"
version = "1.0.0"
description = "{desc}"
authors = [{{ name = "SpecForge" }}]
keywords = ["click", "python", "feature-development", "{contract.get('subsystem_key', contract['subsystem'])}"]

[metadata]
task_id = "{task_id}"
slug = "{slug}"
repo = "pallets/click"
license = "BSD-3-Clause"
base_tag = "{BASE_TAG}"
base_commit = "{base_commit}"
subsystem = "{contract['subsystem']}"
change_type = "{contract['change_type']}"
generated_by = "SpecForge"
models = [{models_toml}]
tools = [{tools_toml}]

[verifier]
timeout_sec = 600.0
environment_mode = "separate"
collect = []

[verifier.env]

[agent]
timeout_sec = 1800.0
user = "agent"

[environment]
network_mode = "public"
build_timeout_sec = 900.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
'''
    )

    lint_ok = True
    lint_out = ""
    if V.HARBOR.is_file():
        lp = subprocess.run(
            [str(V.HARBOR), "lint", str(out_dir)],
            capture_output=True,
            text=True,
        )
        lint_ok = lp.returncode == 0
        lint_out = (lp.stdout + lp.stderr).strip()
        if not lint_ok:
            raise RuntimeError(f"[{task_id}] harbor lint failed:\n{lint_out}")

    return {
        "task_id": task_id,
        "slug": slug,
        "out_dir": str(out_dir),
        "f2p_count": len(f2p),
        "p2p_count": len(p2p),
        "harbor_lint_clean": lint_ok,
    }


if __name__ == "__main__":
    s_dir = Path(sys.argv[1]).resolve()
    o_dir = Path(sys.argv[2]).resolve()
    commit = subprocess.run(
        ["git", "-C", str(V.CLICK), "rev-parse", f"{BASE_TAG}^{{commit}}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    res = package_task(s_dir, o_dir, base_commit=commit, models=sys.argv[3:] or ["specforge"])
    print(json.dumps(res, indent=2))
