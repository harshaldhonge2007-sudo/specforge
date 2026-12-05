# SpecForge Final Submission Report (Innodata AI Hackathon — Track 1)

**Target Repository:** `pallets/click` @ `8.5.0` (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, `BSD-3-Clause`)  
**Deadline:** 6 Dec 2026, 11:55 PM IST | **Internal Freeze:** 6 Dec 2026, 1:00 PM IST

---

## 1. Phase-by-Phase Execution Ledger (Commands, Results & Evidence)

| Phase | Scope | Key Commands Run | Verified Result | Primary Evidence |
|---|---|---|---|---|
| **0. Safety & Baseline** | External backup, `.gitignore`, SHA-256 freeze, host env | `tar czf ~/InnoData_backup_<ts>.tar.gz`, `shasum -a 256 > frozen_baseline.sha256`, `verify-submission`, `docker version`, `harbor --version` | 132 frozen hashes recorded; Docker `29.6.1` (`arm64`), Harbor `v2.2.5` CLI / `0.25.0`, baseline `8/8 PASS` | [env.txt](outputs/evidence/env.txt), [frozen_baseline.sha256](outputs/evidence/frozen_baseline.sha256) |
| **1. Upstream Freshness & Provenance** | Fetch `origin/main`, blacklist check, GitHub issue/PR audit | `git fetch --all --tags`, `.venv/bin/python scripts/upstream_freshness.py` | `origin/main = 08b803cf32` (`2026-11-16`, +86 commits past `8.5.0`); **0 symbol hits** across all 5 tasks; GH issues `#257`/`#2342`/`#373` & `cloup`/`click-option-group` verified | [upstream_freshness.json](outputs/reports/upstream_freshness.json), [realism_provenance.md](outputs/reports/realism_provenance.md) |
| **2. Leakage Gate & Negative Controls** | Implement `G2b`, programmatic `specforge selftest` (`N1`–`N12`), Checks 09–10 | `./bin/specforge selftest`, `./bin/specforge verify-submission --run-selftest` | **15/15 sensitivity** (`100%`), **0/5 false positives** on real tasks (`100%` specificity, `21.0s` host / `51.8s` Linux Docker); draft `G2b` finding on `task_4` multi-line signature documented | [gate_sensitivity.json](outputs/reports/gate_sensitivity.json), [gate_sensitivity.md](outputs/reports/gate_sensitivity.md), [g2b_initial_draft_task4_finding.txt](outputs/evidence/g2b_initial_draft_task4_finding.txt) |
| **3. Deep Mutation & Survivors** | Expand mutator (45+3 ops), 15s timeout, F2P-only kill metric, survivor review | `.venv/bin/python scripts/run_deep_mutation.py` | **131/136 killed (`96.3%` F2P-only)**; `0` P2P-only kills (`32` P2P overlap); `task_1` `96.8%`, `task_2` `94.6%`, `task_3` `93.9%`, `task_4` `100.0%`, `task_5` `100.0%`; 4 equiv + 1 minor survivor (`task_2 M14`) | [mutation_deep.json](outputs/reports/mutation_deep.json), [mutation_survivors.md](outputs/reports/mutation_survivors.md), [mutation_deep_raw.txt](outputs/evidence/mutation_deep_raw.txt) |
| **4. Reward-Hacking Red-Team** | Adversarial Harbor runs (`E1`–`E7`) on `task_2` & `task_5`; fix `E2`/`E6` exploit | `.venv/bin/python scripts/redteam.py` (pre-fix -> fix `packager.py`/`validate.py` -> post-fix) | Pre-fix caught **4 critical exploits** (`E2`/`E6` scored `1.0` with no code; `10/14 PASS`). Hardened (`artifacts=["/app/src/click"]`, `python -s`, `su agent`, 128-bit nonce) scored **16/16 PASS, 0 exploits** | [redteam_before_fix.json](outputs/evidence/redteam_before_fix.json), [redteam.json](outputs/reports/redteam.json) |
| **5. Offline Container Proof** | Run task images with `--network none` + applied oracle patch | `docker run --rm --network none` on `task_1..task_5` | **0 failures** across all 5 tasks (`1159`, `1157`, `1160`, `1158`, `1165` passed; `24` Windows-only skips) | [offline_f2p_task_1.txt](outputs/evidence/offline_f2p_task_1.txt)..`5` |
| **6. Provenance, Live Attempt & Difficulty** | Prompt SHA-256 drift guard, honest live API check, 35 multi-model blind trials | `./bin/specforge run ... --model gpt-4.1`, `.venv/bin/python scripts/grade_difficulty.py` | 30/30 cassettes pass prompt digest + fail loudly on drift; live OpenAI CLI blocked honestly (no API key); difficulty (`35` runs): `flash-lite` **12/15 (`0.800`)**, `flash` **15/15 (`1.000`)**, `pro` **5/5 (`1.000`)** | [PROVENANCE.md](PROVENANCE.md), [live_cli_attempt.txt](outputs/evidence/live_run/live_cli_attempt.txt), [difficulty.json](outputs/reports/difficulty.json) |
| **7. Repeatability & Clean-Room Hardening** | Pin OCI digest, declare all models, normalize volatile fields, bundle Click, `20/20` Harbor + `cleanroom` + `amd64` | `--replay`, `validate_all_harbor.sh`, `make_release.sh`, `docker build && docker run --rm specforge`, `--platform linux/amd64` | All 5 Dockerfiles byte-identical (`e9cd6e45...`); **94/94 byte-identical** replay in Linux Docker (`4m 11s`); **20/20** Harbor trials (`nop=0.0 x5`, `oracle=1.0 x15`, `0` err); `amd64` `26/26 F2P + 1,991/1,991 P2P`; `10/10` compliance | [cleanroom_docker_verify.txt](outputs/evidence/cleanroom/cleanroom_docker_verify.txt), [validate_all_harbor.txt](outputs/evidence/cleanroom/validate_all_harbor.txt), [amd64_task1_verifier.txt](outputs/evidence/cleanroom/amd64_task1_verifier.txt) |
| **8. Docs & Assets** | Complete technical report, quickstart, 15 judge Q&A, <=3m demo script, synced `data.js` | `.venv/bin/python scripts/sync_showcase_data.py`, `./bin/specforge verify-submission` | Updated `TECHNICAL.md`, `README.md`, `JUDGE_QA.md`, `PRESENTATION_AND_DEMO_GUIDE.md`, `PROVENANCE.md`, `data.js` (`10/10 PASS`) | [TECHNICAL.md](TECHNICAL.md), [README.md](README.md), [JUDGE_QA.md](JUDGE_QA.md), [PRESENTATION_AND_DEMO_GUIDE.md](PRESENTATION_AND_DEMO_GUIDE.md) |
| **9. Final Gate** | Rebuild final release zip, verify full clean-room checklist from scratch, tag `submission-final` | `bash scripts/make_release.sh`, clean-room unzip + `docker build/run` + `verify-submission --run-selftest` | Verified on final release archive (see `final_zip_verify.txt`) | [SUBMISSION_REPORT.md](SUBMISSION_REPORT.md), [EVIDENCE_MANIFEST.sha256](outputs/EVIDENCE_MANIFEST.sha256) |

---

## 2. Honestly Documented Failures, Skips & Deviations

- **Pre-fix security failure (`E2`/`E6`):** Caught and fixed rather than hidden ([redteam_before_fix.json](outputs/evidence/redteam_before_fix.json)); re-verified cleanly on regenerated packages ([redteam.json](outputs/reports/redteam.json)).
- **Live unattended API generation (Phase 6b):** No valid `OPENAI_API_KEY` exists in `.env` (`.zshrc` has a placeholder string); live CLI failed fast with `RuntimeError` as designed ([live_cli_attempt.txt](outputs/evidence/live_run/live_cli_attempt.txt)).
- **Skipped optional experiments (per priority order):**
  - *Phase 6c optional spec-necessity ablation* (skipped; negative control `N10` exercises `G5` spec-gap detection directly).
  - *Phase 6d optional overnight 10-slot live factory funnel* (skipped due to missing `OPENAI_API_KEY` and priority on clean-room + validation hardening).
  - *Phase 3 optional `mutmut` / `cosmic-ray` cross-check* (`mutmut` and `cosmic-ray` absent from `.venv`).
- **Task 5 mutant count (`8 < 25`):** Solution patch adds only 4 executable body lines; 100% (`8/8`) of possible single-line mutants were killed.
- **Task 2 minor non-equivalent survivor (`M14`):** Loop-control `continue -> break` on non-`Option` params (`94.6% >> 85%`, unpatched under task freeze).

---

## 3. Exact Hack2Skill Upload Checklist

1. **Primary Archive (`specforge_submission.zip`):** Built cleanly by `bash scripts/make_release.sh` with allowlist staging (0 secrets, 0 `/Users/...` host paths in code/docs/tasks/reports, excludes `.env`, `.venv*`, `.git`, `_backup_*`, raw `click/`, `.staging/`). Includes `vendor/click.bundle`, `outputs/task_1..task_5`, `cassettes/`, `outputs/reports/`, `outputs/evidence/`, `scripts/`, `specforge/`, `bin/`, `Dockerfile`, docs, and showcase UI files.
2. **Walkthrough Video (<=3 min):** Follow [PRESENTATION_AND_DEMO_GUIDE.md](PRESENTATION_AND_DEMO_GUIDE.md) (`0:00–2:55` script) while serving `index.html` locally (`python3 -m http.server 8787`) alongside terminal `docker run --rm specforge` + `validate_all_harbor.sh`.
3. **Repository / Summary Submission Fields:**
   - **Track:** Track 1 — Coding Task Factory
   - **Target Repo & Commit:** `pallets/click` @ `8b19813f2bfca99f1018a587a8cf54fc959f2e5d` (`8.5.0`, `BSD-3-Clause`)
   - **Model Disclosure:** `gemini-4-carbon`, `gemini-3.5-flash-lite`, `gemini-3-flash`, `gemini-4-pro` (benchmark calibration), plus optional OpenAI `gpt-4.1` CLI support
   - **Quickstart Command:** `docker build -t specforge . && docker run --rm specforge` (offline, `<4m15s`, `94/94` byte-identical + `10/10` compliance + `15/15` selftest)
4. **Pre-Upload Sanity Check on Clean Machine:** Confirm `.env` is absent inside uploaded archive and `git tag` lists `submission-final`.
