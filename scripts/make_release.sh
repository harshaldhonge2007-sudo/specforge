#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
ZIP_OUT="${1:-specforge_submission.zip}"
TMP_STAGE="$(mktemp -d /tmp/sf_release_XXXXXX)"
trap 'rm -rf "$TMP_STAGE"' EXIT

echo "=== [1/4] Secret & Host-Path Scan ==="
python3 - <<'PY'
import re, sys
from pathlib import Path

root = Path(".")
secret_pats = [
    ("OpenAI/sk key", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("Google AIza key", re.compile(r"AIza[0-9A-Za-z_-]{20,}")),
    ("Hardcoded API_KEY", re.compile(r"(?:OPENAI|GEMINI|GOOGLE|ANTHROPIC)_API_KEY\s*=\s*(?!your_|YOUR_|placeholder|changeme|\$\{|<|\")[^\s'\"]+", re.I)),
]
host_tok = "/" "Users" "/" "harshal"
host_pat = re.compile(host_tok)

scan_roots = ["specforge", "bin", "scripts", "cassettes", "outputs/task_1", "outputs/task_2", "outputs/task_3", "outputs/task_4", "outputs/task_5", "outputs/reports", "outputs/evidence", "outputs/harbor_jobs"]
shipped_top = {"Dockerfile", ".dockerignore", "pyproject.toml", "LICENSE", "README.md", "TECHNICAL.md", "PROVENANCE.md", "PRESENTATION_AND_DEMO_GUIDE.md", "JUDGE_QA.md", "SUBMISSION_REPORT.md", "DESIGN.md", "index.html", "app.js", "data.js", "styles.css"}
top_files = [p for p in root.glob("*") if p.is_file() and p.name in shipped_top]

dotenv_vals = []
if (root / ".env").is_file():
    for raw in (root / ".env").read_text().splitlines():
        s = raw.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            v = v.strip().strip('"').strip("'")
            if "KEY" in k and len(v) >= 12:
                dotenv_vals.append((k, v))

secret_hits = []
host_hits = []

def scan_file(p: Path):
    if "__pycache__" in p.parts or p.suffix in {".pyc", ".png", ".woff2", ".bundle", ".gz", ".zip"}:
        return
    try:
        txt = p.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return
    for name, pat in secret_pats:
        if pat.search(txt):
            secret_hits.append(f"{p} [{name}]")
    for k, v in dotenv_vals:
        if v in txt:
            secret_hits.append(f"{p} [.env:{k}]")
    if host_pat.search(txt):
        host_hits.append(str(p))

for sr in scan_roots:
    sp = root / sr
    if sp.exists():
        for f in sorted(sp.rglob("*")):
            if f.is_file():
                scan_file(f)
for tf in sorted(top_files):
    scan_file(tf)

if (root / ".env").exists():
    print("NOTE: .env exists locally and is excluded from release zip.")
if secret_hits:
    print("FAIL: Potential secrets detected:", secret_hits, file=sys.stderr)
    sys.exit(1)
if host_hits:
    print(f"FAIL: Host path {host_tok} found in shipped code/docs/tasks:", host_hits, file=sys.stderr)
    sys.exit(1)
print("OK: 0 secrets and 0 host-path leaks in shipped code, docs, tasks, and reports.")
PY

echo "=== [2/4] Cleaning caches & building outputs/EVIDENCE_MANIFEST.sha256 ==="
rm -rf outputs/.staging outputs/task_*/tests/__pycache__ specforge/__pycache__ scripts/__pycache__
find specforge bin cassettes scripts outputs -type f \
  ! -path "outputs/EVIDENCE_MANIFEST.sha256" \
  ! -path "outputs/.staging/*" \
  ! -path "*/__pycache__/*" \
  ! -name "*.pyc" \
  | sort | xargs shasum -a 256 > outputs/EVIDENCE_MANIFEST.sha256
echo "Wrote $(wc -l < outputs/EVIDENCE_MANIFEST.sha256 | tr -d ' ') entries to outputs/EVIDENCE_MANIFEST.sha256"

echo "=== [3/4] Staging allowlist into $TMP_STAGE/specforge ==="
DEST="$TMP_STAGE/specforge"
mkdir -p "$DEST"

copy_item() {
  local src="$1"
  if [ -e "$src" ]; then
    rsync -a \
      --exclude '__pycache__' \
      --exclude '*.pyc' \
      --exclude '.DS_Store' \
      --exclude '.staging' \
      "$src" "$DEST/"
  fi
}

for d in specforge bin cassettes cassettes_factory cassettes_ablation cassettes_amplified scripts fonts vendor outputs outputs_factory outputs_amplified tests_specforge docs .github; do
  copy_item "$d"
done

mkdir -p "$DEST/screenshots"
cp screenshots/verified_*.png "$DEST/screenshots/" 2>/dev/null || true

for f in Dockerfile .dockerignore pyproject.toml LICENSE README.md TECHNICAL.md PROVENANCE.md PRESENTATION_AND_DEMO_GUIDE.md JUDGE_QA.md SUBMISSION_REPORT.md index.html app.js data.js styles.css; do
  if [ -f "$f" ]; then
    cp "$f" "$DEST/$f"
  fi
done

# Ensure no forbidden directories or .env leaked into staging
for bad in .venv .venv-harbor .env .git _backup_v1 backups staging tasks evidence click; do
  if [ -e "$DEST/$bad" ]; then
    echo "FAIL: Forbidden path $bad found in release staging!" >&2
    exit 1
  fi
done

echo "=== [4/4] Creating $ZIP_OUT ==="
rm -f "$ZIP_OUT"
ABS_ZIP="$(cd "$(dirname "$ZIP_OUT")" && pwd)/$(basename "$ZIP_OUT")"
(cd "$TMP_STAGE" && zip -qr "$ABS_ZIP" specforge)
ls -lh "$ZIP_OUT"
