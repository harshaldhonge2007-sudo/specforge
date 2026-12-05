#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
HARBOR="${HARBOR:-.venv-harbor/bin/harbor}"
if [ ! -x "$HARBOR" ]; then
  HARBOR="$(command -v harbor || true)"
fi
JOBS_DIR="outputs/harbor_jobs"

if [ -z "$HARBOR" ] || [ ! -x "$HARBOR" ]; then
  echo "ERROR: harbor CLI not found (.venv-harbor/bin/harbor or PATH). Install harbor==0.25.0 or set HARBOR=/path/to/harbor." >&2
  exit 1
fi

echo "=== Harbor Lint x5 ==="
for k in 1 2 3 4 5; do
  echo "[lint] outputs/task_${k}"
  "$HARBOR" lint "outputs/task_${k}"
done

rm -rf "$JOBS_DIR"
mkdir -p "$JOBS_DIR"

echo ""
echo "=== Harbor nop x5 & oracle -k 3 x5 (20 Docker trials, --force-build) ==="
for k in 1 2 3 4 5; do
  echo ""
  echo "--- task_${k}: nop ---"
  "$HARBOR" run -p "outputs/task_${k}" -a nop --force-build -o "$JOBS_DIR" --job-name "t${k}_nop" \
    | tee "outputs/task_${k}/logs/harbor_nop.log"

  echo "--- task_${k}: oracle -k 3 -n 3 ---"
  "$HARBOR" run -p "outputs/task_${k}" -a oracle -k 3 -n 3 -o "$JOBS_DIR" --job-name "t${k}_oracle3x" \
    | tee "outputs/task_${k}/logs/harbor_oracle3x.log"
done

echo ""
echo "=== Verifying all 20 Harbor trials ==="
python3 - <<'PY'
import json, sys
from pathlib import Path

jobs = Path("outputs/harbor_jobs")
ok = True
print(f"{'Task':<8} {'nop_mean':>9} {'nop_err':>8} {'ora_mean':>9} {'ora_trials':>11} {'ora_err':>8}")
print("-" * 58)
for k in range(1, 6):
    nj = json.loads((jobs / f"t{k}_nop" / "result.json").read_text())
    oj = json.loads((jobs / f"t{k}_oracle3x" / "result.json").read_text())
    nev = next(iter(nj["stats"]["evals"].values()))
    oev = next(iter(oj["stats"]["evals"].values()))
    nmean = float(nev["metrics"][0]["mean"])
    nerr = int(nev["n_errors"])
    omean = float(oev["metrics"][0]["mean"])
    otrials = int(oev["n_trials"])
    oerr = int(oev["n_errors"])
    print(f"task_{k:<3} {nmean:>9.3f} {nerr:>8d} {omean:>9.3f} {otrials:>11d} {oerr:>8d}")
    if nmean != 0.0 or nerr != 0 or omean != 1.0 or otrials != 3 or oerr != 0:
        ok = False

if not ok:
    print("FAIL: Harbor validation threshold check failed!", file=sys.stderr)
    sys.exit(1)
print("OK: All 20 Harbor Docker trials passed (nop=0.0 x5, oracle=1.0 x15, 0 errors).")
PY
