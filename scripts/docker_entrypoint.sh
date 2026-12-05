#!/usr/bin/env bash
set -euo pipefail
export PYTHONUNBUFFERED=1

cd /workspace
PINNED_SHA="8b19813f2bfca99f1018a587a8cf54fc959f2e5d"

echo "=== [1/5] Verifying vendored Click commit SHA ==="
ACTUAL_SHA="$(git -C /workspace/click rev-parse HEAD)"
if [ "$ACTUAL_SHA" != "$PINNED_SHA" ]; then
  echo "FAIL: Click HEAD=$ACTUAL_SHA != $PINNED_SHA" >&2
  exit 1
fi
echo "OK: Click @ $ACTUAL_SHA"

echo ""
echo "=== [2/5] Offline deterministic replay into /tmp/replay_out ==="
rm -rf /tmp/replay_out
python3 -m specforge.cli run \
  --repo /workspace/click \
  --commit "$PINNED_SHA" \
  --n 5 \
  --out /tmp/replay_out \
  --cassettes /workspace/cassettes \
  --replay

echo ""
echo "=== [3/5] Byte-identical comparison against /workspace/outputs ==="
python3 - <<'PY'
import filecmp, sys
from pathlib import Path

replay = Path("/tmp/replay_out")
committed = Path("/workspace/outputs")
checked = 0
diffs = []
for f in sorted(replay.rglob("*")):
    if not f.is_file():
        continue
    rel = f.relative_to(replay)
    if rel.parts[0] == ".staging":
        continue
    if "__pycache__" in rel.parts:
        continue
    target = committed / rel
    checked += 1
    if not target.is_file():
        diffs.append(f"MISSING in committed outputs: {rel}")
    elif not filecmp.cmp(f, target, shallow=False):
        diffs.append(f"BYTE DIFF: {rel}")

if diffs:
    print(f"FAIL: {len(diffs)} mismatches out of {checked} replayed files:", file=sys.stderr)
    for d in diffs[:30]:
        print(" ", d, file=sys.stderr)
    sys.exit(1)
print(f"OK: {checked}/{checked} replayed files are 100% byte-identical to committed /workspace/outputs")
PY

echo ""
echo "=== [4/5] Running verify-submission & selftest ==="
python3 -m specforge.cli verify-submission --out /workspace/outputs --cassettes /workspace/cassettes
python3 -m specforge.cli selftest

echo ""
echo "=== [5/5] SpecForge Compact Summary ==="
python3 - <<'PY'
import json
from pathlib import Path

out = Path("/workspace/outputs")
print(f"{'Task':<8} {'Slug':<22} {'F2P':>4} {'P2P':>5} {'Nop':>4} {'Ora':>4} {'Mut':>7} {'Realism':>8} {'G2b':>5}")
print("-" * 74)
for line in (out / "ledger.jsonl").read_text().splitlines():
    if not line.strip():
        continue
    r = json.loads(line)
    g2b = r.get("gates", {}).get("G2b", "-")
    print(
        f"{r['task']:<8} {r['slug']:<22} {r['f2p_count']:>4} {r['p2p_count']:>5} "
        f"{r['nop']:>4} {r['oracle']:>4} {r['mutationPct']:>7} {r['realism']:>8} {g2b:>5}"
    )
gs = json.loads((out / "reports" / "gate_sensitivity.json").read_text())
rt_path = out / "reports" / "redteam.json"
if not rt_path.is_file():
    rt_path = out / "reports" / "redteam_hardened.json"
rt = json.loads(rt_path.read_text()) if rt_path.is_file() else {}
print("-" * 74)
print(f"Selftest sensitivity: {gs['sensitivity']['tripped']}/{gs['sensitivity']['fixtures']} tripped | specificity FP: {gs['specificity']['false_positives']}/{gs['specificity']['real_tasks']}")
if rt:
    ce = rt.get("critical_exploits", [])
    print(f"Red-team hardened:    {rt.get('passed')}/{rt.get('total_runs')} passed | critical exploits: {len(ce)}")
PY
