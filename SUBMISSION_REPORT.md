# SpecForge Final Submission Report (Innodata AI Hackathon — Track 1)

**Target Repository:** `pallets/click` @ `8.5.0` (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, `BSD-3-Clause`)  
**Post-Audit Tag:** `submission-final-3` (supersedes `submission-final-2` & `submission-final`; prior archives retained as `specforge_submission_v1.zip` & `specforge_submission_v2.zip`)  
**Deadline:** 6 Dec 2026, 11:55 PM IST | **Target Upload:** 6 Dec 2026, 6:00 PM IST

---

## 1. Truth Audit, Live Runs & Post-Hostile-Audit Ledger

Full per-item provenance matrix: [PHASE_AUDIT.md](outputs/evidence/PHASE_AUDIT.md) and adversarial judge audit: [HOSTILE_AUDIT.md](outputs/evidence/HOSTILE_AUDIT.md).

| Phase / Step | Scope | Key Commands & Observed Result | Status | Primary Evidence |
|---|---|---|---|---|
| **Step 0: Truth Audit** | Audited provenance of every phase, fixture, cassette, and clean-room transcript | Identified `N10`/`N12` stub/co-fail behavior, IDE-subagent calibration (`25` trials), and `G6` heuristic rubric | **PASS** | [PHASE_AUDIT.md](outputs/evidence/PHASE_AUDIT.md) |
| **Step 1–3: Live API Discovery & Routing** | Checked `.env` `OPENAI_API_KEY` + `GEMINI_API_KEY`; added per-role routing & guardrails to `llm.py` | OpenAI chat calls returned **`429: You have no credits remaining`**; Gemini `gemini-4-hydrogen`, `gemini-3.8-flash`, `gemini-3.5-flash`, `gemini-3.5-flash-lite` responded **`OK`**; `--replay` stayed 100% byte-identical | **PARTIAL (OpenAI $0)** | [available_models.json](outputs/evidence/available_models.json), [model_smoke_test.json](outputs/evidence/model_smoke_test.json) |
| **Step 3a (6b): Live CLI 1-Slot Run** | Live generation on `seed=1` (`task_live_1`: `click.echo_json`) via `.env` Gemini keys | `10` calls (`92,828` tokens): caught `test_imports.py` error -> auto-repaired -> Harbor `nop=0.0`, `oracle=1.0`, `G4=95.5%` -> cleanly **rejected at `G5 spec_gap`** across 2 rounds | **PASS (loop proven)** | [live_demo_3a.json](outputs/evidence/live_run/live_demo_3a.json) |
| **Phase A–D: Hostile Audit & Verifier Hardening** | Audited cold zip build (`--no-cache`), `linux/amd64`, `3×` P2P flakiness, assertion trace, live 2nd impls, and 7 new Docker exploits | Caught **`E6_sf_report_out_hijack = 1.0`** despite `32` failed tests; hardened `TEST_SH`/`GRADE_PY`/`_sf_report.py` -> re-packaged `--replay` -> **`20/20` Harbor trials (`0` errors), `20/20` red-team (`0` exploits), `3×` P2P `1,991` passed, `--network none` x5 passed, `amd64` `26/26 + 1,991/1,991` (`0` stderr)** | **PASS** | [HOSTILE_AUDIT.md](outputs/evidence/HOSTILE_AUDIT.md), [redteam.json](outputs/reports/redteam.json), [FREEZE_NOTE_PHASE_D.md](outputs/evidence/FREEZE_NOTE_PHASE_D.md) |
| **Second-Impl Experiment** | Live independent implementations from `instruction.md` + Click `8.5.0` alone (Gemini models) | **`5/5` tasks scored `reward = 1.0`** (`F2P = 100%`, `P2P = 1,991/1,991`), confirming zero over-strict assertions (`0/134` ungrounded) | **PASS (Gemini)** | [second_impl_experiment.json](outputs/evidence/hostile/second_impl_experiment.json) |
| **Difficulty Calibration (`35` Trials)** | `10` recorded G5 cassettes + `25` IDE `blind-solver` subagent runs | `flash-lite` `12/15 (0.800)`, `flash` `15/15 (1.000)`, `pro` `5/5 (1.000)` -> **honestly rated Easy-to-Moderate (`91.4%`)** | **IDE-RUN (`35`)** | [difficulty.json](outputs/reports/difficulty.json) |
| **Blocked / Unexecuted Items** | Cross-family OpenAI strongest solver (`gpt-5.4`/`gpt-6.2-sol`), API `k=3` temperature sweep, spec-necessity ablation, 10-slot seed-2 funnel | OpenAI `429 no credits remaining`; live funnel/ablation skipped before freeze to prioritize Phase D P0 hardening | **BLOCKED / SKIPPED** | [model_smoke_test.json](outputs/evidence/model_smoke_test.json), [HOSTILE_AUDIT.md](outputs/evidence/HOSTILE_AUDIT.md) |
| **Phase F: Final Clean-Room Release** | Rebuild final zip, scan zip + git history vs `.env` secrets & `/Users/` host paths, cold `docker build --no-cache` + `--network none`, tag `submission-final-3` | `0` secrets, `0` `/Users/` paths, clean-room offline verify & `selftest 15/15` pass | **PASS** | [final_cleanroom_v3.txt](outputs/evidence/cleanroom/final_cleanroom_v3.txt) |

---

## 2. Known Limitations, Blocked Items & Provenance (Honest Summary)

1. **Two Verifier Exploits Caught & Fixed:** Pre-Phase-4 `E2`/`E6` `sitecustomize.py` ([redteam_before_fix.json](outputs/evidence/redteam_before_fix.json)) AND Phase A2 **`E6_sf_report_out_hijack`** ([redteam_hostile.json](outputs/evidence/hostile/redteam_hostile.json), scoring `1.0` via lazy `__getattr__` replacing `_sf_report._OUT` while `pytest` failed 32 tests). Both are closed under Phase D; post-fix Harbor red-team passes **`20/20`, `0` critical exploits** ([redteam.json](outputs/reports/redteam.json)).
2. **Blocked by `$0` OpenAI Credits / Skipped Before Freeze:** OpenAI models (`gpt-*`) returned `429 - You have no credits remaining`. Standalone OpenAI cross-family strongest-solver runs, explicit API `k=3` temperature calibration, live spec-necessity ablation, and the 10-slot live factory funnel (`seed=2`) remain unexecuted.
3. **Difficulty & `task_5` Caveats:** Recorded/subagent pass rate is `32/35` (`91.4%`; `100%` on `flash`/`pro`), plus `5/5` on live Gemini second implementations — all 5 tasks are **Easy-to-Moderate**, and `task_5` (`Result.json`) is a 4-executable-line helper with only **`8` mutants**. `task_2` overlaps declined upstream `pallets/click#257`.
4. **Stubbed / Recorded / Heuristic Components:** `30/30` generation/G5 cassettes & `25` difficulty trials used helper scripts / IDE subagents (`gemini-4-carbon`, `gemini-3.5-flash-lite`, `gemini-3-flash`, `gemini-4-pro`). `G6` is a deterministic structural heuristic (not an LLM judge); `N10` uses synthetic stubs & `N12` co-fails `G0`+`G6`; `mutmut` was not run. Root `Dockerfile` leaves Debian `apt` packages unpinned (Python `pytest==8.4.1`, `openai==3.63.0`, and `python:3.12-slim@sha256:...` are pinned); `git remote -v` has no remote configured yet.

---

## 3. Exact Hack2Skill Upload Checklist

1. **Archive to Upload:** `specforge_submission_final.zip` (clean-room verified in [final_cleanroom_v3.txt](outputs/evidence/cleanroom/final_cleanroom_v3.txt); SHA-256 recorded in `specforge_submission_final.zip.sha256`). Prior archives retained as `specforge_submission_v1.zip` and `specforge_submission_v2.zip`.
2. **GitHub Remote Push:** Push `submission-final-3` (and `main`) to your GitHub repo if Hack2Skill asks for a repo URL (`git remote -v` is currently unset).
3. **Walkthrough Video (<=3 min, record yourself before 6 Dec 6:00 PM IST):** Follow [PRESENTATION_AND_DEMO_GUIDE.md](PRESENTATION_AND_DEMO_GUIDE.md) (`0:00–2:55`).
4. **Presentation Deck (build in Hack2Skill template):** Use the 8-slide outline in [PRESENTATION_AND_DEMO_GUIDE.md](PRESENTATION_AND_DEMO_GUIDE.md) and verified metrics in [TECHNICAL.md](TECHNICAL.md).
5. **Metadata Fields:** Track 1 (Coding Task Factory) · `pallets/click` @ `8.5.0` (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, `BSD-3-Clause`) · Models: `gemini-4-carbon`, `gemini-3.5-flash-lite`, `gemini-3-flash`, `gemini-4-pro` (recorded/IDE subagents); `gemini-4-hydrogen`, `gemini-3.8-flash`, `gemini-3.5-flash`, `gemini-3.5-flash-lite` (live Gemini runs) · Judge Quickstart: `unzip -q specforge_submission_final.zip -d /tmp/judge && cd /tmp/judge/specforge && docker build -t specforge . && docker run --rm --network none specforge`.
