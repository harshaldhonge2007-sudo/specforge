# SpecForge Fixing Plan — Pre-Freeze Execution & Post-Audit Roadmap

**Branch:** `audit-fixes` (HEAD `ec5910b`, branched from `winning-push` / `submission-final-4`; `submission-final-3` untouched as fallback)  
**Audit Evidence Branch:** `audit` (`e31c0cb` — `audit/AUDIT_REPORT.md`, `audit/SCORECARD.md`, `audit/claims_ledger.csv`, `audit/evidence/`)  
**Code Freeze:** 2026-12-06 15:00 IST | **Submission Deadline:** 2026-12-06 23:55 IST

---

## 1. Completed Fixes (Verified on `audit-fixes`)

All S0–S2 automated fixes have been implemented with test-first regression coverage, regenerated through `--replay` (zero hand-edited task outputs), and verified green (`doctor` READY, `15/15` unit tests, `94/94` byte-identical replay, `13/13` `verify-submission --run-selftest --deep`, `913/913` manifest SHA-256, `0` secrets, read-only `git status` clean):

| Priority | Finding(s) | Sev | Fix Summary | Commit | Verification |
|---:|---|---|---|---|---|
| 1 | **F-01, F-05** | S0 / S1 | Closed 4 AST anti-tamper bypasses (`exec`, `eval`, `compile`, `import builtins`, dynamic `importlib.import_module`, dynamic `getattr` on `sys`/`builtins`) in `specforge/antitamper.py`; added runtime `pytest.Function.runtest` / `Item.runtest` identity guard in `specforge/validate.py` (`SF_PLUGIN_CODE`); fixed `.modules` false positive on custom objects | `f6f13a8` | All 6 hostile bypasses score `0.0` (BLOCKED); all 4 negative controls score `1.0` |
| 2 | **F-08, F-13** | S2 | Hardened `specforge/packager.py` `DOCKERFILE` template to strip `.git` after checkout and re-init a single-commit repo at the pinned base tree (zero future commits/tags/remotes); hardened `GRADE_PY` to reject `pytest_rc not in (0, 1)` -> `0.0` | `f6f13a8`, `ec5910b` | `partial_f2p_with_crash_rc2` -> `0.0`; all 5 `outputs/task_*/environment/Dockerfile` & `tests/*` regenerated via `--replay` |
| 3 | **F-03, F-10, F-11** | S0 / S2 | Fixed `README.md` Path B fresh-clone by adding `git clone -b pinned-base vendor/click.bundle ./click`; guarded missing `git` in `specforge/doctor.py` & `specforge/cli.py`; set `PYTHONPATH` in `bin/specforge` and `pyproject.toml` | `e237e2e`, `adf3b9a` | `pytest tests_specforge/` `15/15` green without `PYTHONPATH=.`; `bin/specforge` runs from `/tmp` |
| 4 | **F-09, F-12** | S2 | Made `verify-submission --run-selftest` strictly read-only (writes selftest output to temp dir instead of mutating `outputs/reports/gate_sensitivity.{json,md}`); added `--deep` recomputation mode (Checks 12–13: `EVIDENCE_MANIFEST.sha256` re-hash + live AST anti-tamper + local F2P `nop=0.0`/`oracle=1.0`) | `adf3b9a` | `verify-submission --run-selftest --deep` passes `13/13` with clean `git status` |
| 5 | **F-04, F-14, F-17** | S1 / S2 / S3 | Corrected factually inverted `task_5_amplified` scores (`flash-lite 3/3` vs `flash 2/3`) in `JUDGE_QA.md` and `PRESENTATION_AND_DEMO_GUIDE.md`; synced all prose metrics (`31/31` cassettes, `11/13` checks, `16/16` selftest, `152/158` G4, `mutmut==3.10.0`) across `README.md`, `SUBMISSION_REPORT.md`, `outputs/reports/mutation_survivors.md`, and `scripts/sync_showcase_data.py` -> `data.js`; updated demo script live slot to use `--deep` (~8s) | `79f9d0b` | `scripts/sync_docs.py --check` OK; `data.js` regenerated |
| 6 | **Regen + Manifest** | — | Regenerated `outputs/task_1..task_5` strictly via offline `--replay` and rebuilt `outputs/EVIDENCE_MANIFEST.sha256` (913 entries) | `ec5910b` | `94/94` files byte-identical; `913/913` manifest SHA-256 OK |

---

## 2. Mandatory Pre-Freeze Steps (Human Execution Required — ~25 min)

These items could not run in the audit session because Docker Desktop was stopped and remote GitHub push requires your credentials. **Execute in order before 3:00 PM IST:**

### Step 1 — Start Docker Desktop & Run Clean-Room Verification (~6 min)
```bash
# Verify Docker daemon is up
docker info >/dev/null && echo "DOCKER UP"

# Run the exact Judge Quickstart Path A (clean-room offline replay + byte-identical check + verify-submission + selftest)
docker build -t specforge . && docker run --rm --network none specforge
```
**Expected:** `OK: 94/94 replayed files are 100% byte-identical to committed /workspace/outputs`, `verify-submission` `11/11` pass, `selftest` `16/16` sensitivity (`0/5` FP).

### Step 2 — Re-Validate Hardened Task Dockerfiles & Verifier in Real Harbor v0.25 (~10 min)
```bash
# Re-run nop=0.0 (5/5) and 3x oracle=1.0 (15/15) on the contamination-hardened single-commit Dockerfiles
bash scripts/validate_all_harbor.sh

# Spot-check contamination fix inside a built task_1 container (must show ONLY 1 commit, 0 remotes, 0 tags)
docker run --rm $(docker build -q outputs/task_1/environment) bash -c 'git log --all --oneline && git remote -v && git tag -l'
```
**Expected:** `nop = 0.000 (5/5)`, `oracle = 1.000 (15/15, 0 errors)`, and `git log --all --oneline` prints a single line `base 8b19813f2bfca99f1018a587a8cf54fc959f2e5d` with empty `git remote -v` and `git tag -l`.

### Step 3 — Re-Run Harbor Docker Red-Team Suite (~5 min)
```bash
.venv/bin/python scripts/redteam.py --workers 4
```
**Expected:** `22/22 passed, critical_exploits=0`.

### Step 4 — Merge, Rebuild Release Archive, Push to GitHub & Publish Release (**Closes S0 F-02**, ~4 min)
```bash
# Merge audit-fixes into main (keep submission-final-3 tag untouched)
git checkout main
git merge --no-ff audit-fixes -m "Merge adversarial audit fixes (F-01..F-17)"

# Rebuild clean-room release zip + SHA-256
bash scripts/make_release.sh

# Tag and push main + tags to GitHub (updates origin/main from submission-final-3 -> submission-final-5)
git tag -a submission-final-5 -m "SpecForge audited & hardened final submission"
git push origin main --tags

# Publish GitHub Release asset for README Path C
gh release create submission-final-5 \
  specforge_submission_final4.zip \
  specforge_submission_final4.zip.sha256 \
  --title "SpecForge Submission Final 5" \
  --notes "Audited & hardened final submission for Innodata AI Hackathon Track 1."
```

### Step 5 — Final 60-Second Judge Smoke Test
```bash
# Confirm fresh clone from GitHub works with README Path B literally
rm -rf /tmp/judge_final_check
git clone https://github.com/harshaldhonge2007-sudo/specforge.git /tmp/judge_final_check
cd /tmp/judge_final_check
git clone -b pinned-base vendor/click.bundle ./click
./bin/specforge doctor
./bin/specforge verify-submission --out ./outputs --cassettes ./cassettes --deep
rm -rf /tmp/judge_final_check
```

---

## 3. Optional BUILD-Scope Fixes (Only If You Decide to Expand Scope)

These items address the remaining Pillar 2/3 score ceilings (`F-06`, `F-07`, `F-16`). **Do not start unless you have >=2 hours and Docker + funded API keys ready**, because they modify task packages or require new live LLM runs:

| ID | Pillar | Scope & Spec | Est. Effort | Risk |
|---|---|---|---:|---|
| **F-06 (V3)** | P3 (+0.8 to +1.2) | **Swap `task_5_amplified` into `outputs/task_5`:** Replace the 8-line `testing_result_json` task with `outputs_amplified/task_5_amplified` (30 added lines, 9/9 gates PASS, `G4 = 95.2%`, `G7 = Medium 0.8333`), move its cassettes into `cassettes/task_5/`, regenerate `matrix.json` & `ledger.jsonl`, and re-run `validate_all_harbor.sh` + `difficulty.json` + `sync_showcase_data.py`. | 45–60 min | Medium (changes task_5 hash & requires full Harbor + matrix re-run) |
| **F-16 (V5)** | P2 (+0.5 to +0.8) | **Cross-Family Blind Solver Validation:** Fund an OpenAI/Anthropic/OpenRouter key (or start local Ollama with `qwen2.5-coder:32b`), run `k=3` blind solvers across all 5 tasks via `specforge/difficulty.py`, and append the cross-family pass@1 table to `outputs/reports/difficulty.json` & `README.md`. | 30–45 min | Low (additive evidence only; does not alter task packages) |
| **F-07 (V4)** | P1/P3 (+0.5) | **Repo-Agnostic Parameterization:** Replace hardcoded `pallets/click` / `8.5.0` strings in `specforge/prompts.py`, `specforge/seam_miner.py`, `specforge/packager.py`, and `specforge/verify_submission.py` with `--repo-name` / `--base-tag` CLI parameters, and run a dry-run smoke test against a second Python repo (e.g., `pallets/itsdangerous`). | 60–90 min | Medium (touches prompt templates -> would invalidate existing cassette SHA-256 digests unless default prompt text stays byte-identical for Click) |

---

## 4. Known Won't-Fix Items (Accepted & Disclosed)

- **F-15 (`task_2` mutant M14 `continue -> break`):** Minor test gap when an `Argument` precedes an `Option` in `Command.params`. Already disclosed in `outputs/reports/mutation_survivors.md`; `task_2` G4 kill rate is `95.5%` (well above the `85%` gate threshold).
- **`outputs_factory/.staging` & `outputs_amplified/.staging_amp`:** Retained intentionally as raw audit trail for the live Stage `03b` ideator funnel and Complexity Amplifier runs.
