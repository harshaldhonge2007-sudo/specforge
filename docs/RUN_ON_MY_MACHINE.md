# Commands to Run on Your Machine (Docker / Harbor / GitHub Release)

Docker Desktop daemon was not running during this automated sprint (`Cannot connect to the Docker daemon`), so container-backed validations are marked **NOT YET RE-VERIFIED ON WINNING-PUSH** in the docs until you execute the commands below after starting Docker Desktop.

## 1. Start Docker Desktop & Re-Verify Harbor + Clean-Room Container

```bash
cd /path/to/specforge

# 1. Clean-room Docker build & offline replay (judge Path A)
docker build --no-cache -t specforge .
docker run --rm --network none specforge | tee outputs/evidence/winning_push/docker_cleanroom.log

# 2. Full Harbor v0.25.0 validation (5 lint + 5 nop=0.0 + 15 oracle=1.0)
bash scripts/validate_all_harbor.sh | tee outputs/evidence/winning_push/harbor_validate_all.log

# 3. Harbor Docker Red-Team (all 20 exploit/control cases + 2 new docstring/comment negative controls = 22/22)
.venv/bin/python scripts/redteam.py --out outputs/reports/redteam.json | tee outputs/evidence/winning_push/harbor_redteam.log
```

## 2. Push to GitHub & Create Release Archive Asset

```bash
git push origin main --tags
gh release create submission-final-4 \
  specforge_submission_final4.zip \
  specforge_submission_final4.zip.sha256 \
  --title "SpecForge Submission Final 4" \
  --notes "Innodata AI Hackathon Track 1 (Coding Task Factory) — verified release archive."
```

## 3. Portal Upload & Demo Video

- Open `docs/PORTAL_SUBMISSION_CHEATSHEET.md` for pre-filled Hack2Skill portal fields.
- Record the `<= 3 min` walkthrough video following `PRESENTATION_AND_DEMO_GUIDE.md`.

## 4. Optional Showcase Live Browser Screenshots (G12)

Chrome remote debugging was not active during the sprint (`DevToolsActivePort` absent). Static JS/DOM/data QA passed (`node --check app.js`, `node --check data.js`, 0 external asset requests). To capture fresh screenshots of `#funnel`, `#difficulty`, and `#evidence`:

```bash
python3 -m http.server 8787 --bind 127.0.0.1
# Open http://127.0.0.1:8787/ in Chrome and verify #funnel, #difficulty, #evidence (desktop + 390px mobile)
```
