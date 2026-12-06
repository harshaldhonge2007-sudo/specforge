# SpecForge — Contract-First Coding Task Factory (`pallets/click` @ `8.5.0`)

[![SpecForge CI](https://github.com/harshaldhonge2007-sudo/specforge/actions/workflows/ci.yml/badge.svg)](https://github.com/harshaldhonge2007-sudo/specforge/actions/workflows/ci.yml)

**Innodata AI Hackathon — Track 1: Coding Task Factory**

## Documentation & Submission Artifacts

- [TECHNICAL_EXPLANATION.md](./TECHNICAL_EXPLANATION.md) — Engineering specification covering the 9-stage pipeline, contract-first isolation, Fairness Gauntlet gates, model/cassette strategy, task orthogonality, and metrics provenance.

## Judge Quickstart (3 Working Offline Verification Paths)

No API keys or live GitHub clones of `pallets/click` are required (`vendor/click.bundle` is included in this repository with branch `pinned-base` verified at `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`).

### Path A — Clean-Room Docker One-Liner (Recommended, Zero Host Python/Harbor Deps)

```bash
git clone https://github.com/harshaldhonge2007-sudo/specforge.git && cd specforge
docker build -t specforge . && docker run --rm --network none specforge
```

### Path B — Direct Local Host Verification (Starts with `specforge doctor`)

```bash
git clone https://github.com/harshaldhonge2007-sudo/specforge.git && cd specforge
git clone -b pinned-base vendor/click.bundle ./click
python3 -m venv .venv && .venv/bin/pip install -e ./click pytest==8.4.1 openai==3.63.0 && .venv/bin/pip install --no-deps -e .
./bin/specforge doctor
./bin/specforge verify-submission --out ./outputs --cassettes ./cassettes --run-selftest
./bin/specforge run --repo ./click --commit 8b19813f2bfca99f1018a587a8cf54fc959f2e5d --n 5 --replay --out /tmp/sf_replay
```

### Path C — GitHub Release Archive (Pre-Packaged Zip)

Download `specforge_submission_final4.zip` from the GitHub Release assets (published via `gh release create submission-final-5 specforge_submission_final4.zip specforge_submission_final4.zip.sha256 --title "SpecForge Submission Final 5"`):

```bash
unzip -q specforge_submission_final4.zip -d /tmp/judge && cd /tmp/judge/specforge
docker build -t specforge . && docker run --rm --network none specforge
```

> **Optional Full Harbor v0.25 Container Suite** (requires `harbor==0.25.0` in `.venv-harbor` or `PATH` + Docker):
> ```bash
> bash scripts/validate_all_harbor.sh
> ```

**Expected Verification Outputs:**
- `OK: 94/94 replayed files are 100% byte-identical to committed /workspace/outputs`
- `verify-submission`: `all_passed: true` (`11/11` checks including `G2b`/`G2c` & read-only `selftest`; add `--deep` for `13/13` checks re-hashing `EVIDENCE_MANIFEST.sha256` + live AST anti-tamper + local F2P `nop=0.0`/`oracle=1.0`)
- `selftest`: `sensitivity 16/16, false positives 0/5` (`N10` uses mutant-derived stub patches; `N12` uses a 1-line stub + `G6` structural heuristic; `N13` tests `G2c`)
- Harbor Docker: `nop = 0.000` (`5/5`), `oracle = 1.000` (`15/15`, `0` errors), `3×` Docker P2P flakiness (`1,991` passed, `0` flakes), `--platform linux/amd64` (`1,991` P2P + `26` F2P on `task_1`)
- Security red-team: **`22/22 PASS`, `0` critical exploits** ([redteam.json](outputs/reports/redteam.json)), closing pre-Phase-4 `E2`/`E6` `sitecustomize.py` ([redteam_before_fix.json](outputs/evidence/redteam_before_fix.json)), post-freeze `_sf_report._OUT` hijack ([redteam_hostile.json](outputs/evidence/hostile/redteam_hostile.json)), and adversarial-audit `exec`/`eval`/`compile`/dynamic `import_module` bypasses via hardened AST anti-tamper + runtime `Function.runtest` guard (with `NC1` docstring/comment negative controls passing at `1.0`)

> **Provenance, Live Runs & OpenAI Block Disclosure ([PHASE_AUDIT.md](outputs/evidence/PHASE_AUDIT.md), [HOSTILE_AUDIT.md](outputs/evidence/HOSTILE_AUDIT.md)):**
> - **Recorded Cassettes & Difficulty:** Task generation & G5 cassettes (`31/31` SHA-256 prompt-verified, including `task_5` G2c behavioral repair) and `25` additional difficulty trials (`32/35 = 91.4%` pass@1; tasks are **Easy-to-Moderate**) were recorded via helper script & IDE subagents (`gemini-4-carbon`, `gemini-3.5-flash-lite`, `gemini-3-flash`, `gemini-4-pro`) and replayed/graded offline.
> - **Live `.env` Gemini Runs (Executed):** Live single-slot generation (`outputs_live_demo/task_live_1` with `gemini-4-hydrogen` + `gemini-3.5-flash-lite` / `gemini-3.5-flash`) repaired an import regression and cleanly rejected `G5 spec_gap` ([live_demo_3a.json](outputs/evidence/live_run/live_demo_3a.json)). Live independent second-implementation validation scored **`5/5` at `1.0`** from `instruction.md` alone ([second_impl_experiment.json](outputs/evidence/hostile/second_impl_experiment.json)). Live Stage `03b` ideator funnel ([funnel.json](outputs_factory/reports/funnel.json)), live Complexity Amplifier (`task_5_amplified`, 9/9 gates + `G7 Medium 0.8333` in [difficulty_ladder.json](outputs/reports/difficulty_ladder.json)), and `15` live spec-necessity ablations ([requirement_evidence.md](outputs/reports/requirement_evidence.md)) were also executed.
> - **Blocked Items:** OpenAI strongest-solver calls (`gpt-6.2-sol`, `gpt-5.4`, `gpt-4.1`, `gpt-4o-mini`) remain **`BLOCKED`** (`RateLimitError 429: You have no credits remaining` in [model_smoke_test.json](outputs/evidence/model_smoke_test.json)); cross-family non-Gemini solver validation awaits a funded non-Gemini key or local Ollama model.

---

## Summary of 5 Forged Click `8.5.0` Tasks (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`)

<!-- BEGIN:SYNC:TASKS_TABLE -->
| Task | Slug | Click Subsystem | F2P / P2P | Harbor `nop` / `3× oracle` | F2P Mutation (`G4`) | Blind Diff (`lite`/`flash`/`pro`) | `G2b` / `lint` |
|---|---|---|---|---|---|---|---|
| `task_1` | `duration_param_type` | `click.types` | `26` / `1,991` | `0.000` / `1.000` (`3/3`) | **94.7%** (`36/38`) | `2/3` · `3/3` · `1/1` | **PASS** |
| `task_2` | `option_dependencies` | `click.core` | `24` / `1,991` | `0.000` / `1.000` (`3/3`) | **95.5%** (`42/44`) | `2/3` · `3/3` · `1/1` | **PASS** |
| `task_3` | `prompt_max_attempts` | `click.termui` | `27` / `1,991` | `0.000` / `1.000` (`3/3`) | **94.4%** (`34/36`) | `3/3` · `3/3` · `1/1` | **PASS** |
| `task_4` | `option_help_groups` | `click.formatting` | `25` / `1,991` | `0.000` / `1.000` (`3/3`) | **100.0%** (`30/30`) | `2/3` · `3/3` · `1/1` | **PASS** |
| `task_5` | `testing_result_json` | `click.testing` | `32` / `1,991` | `0.000` / `1.000` (`3/3`) | **100.0%** (`10/10`) | `3/3` · `3/3` · `1/1` | **PASS** |
<!-- END:SYNC:TASKS_TABLE -->

- **Orthogonality Matrix (`outputs/reports/matrix.json`):** `5/5` diagonal PASS (`1.0`), `20/20` off-diagonal FAIL (`0.0`), `0.00` symbol Jaccard.
- **Upstream Freshness (`outputs/reports/upstream_freshness.json`):** `0` collisions on `pallets/click` `origin/main` (`08b803cf32`, 86 commits past `8.5.0`).
- **Offline Container Proof:** `docker run --rm --network none` passes (`0` failures across all 5 tasks in `outputs/evidence/offline_f2p_task_*.txt`).

---

## Live Generation Mode (Optional, Requires API Key)

```bash
export OPENAI_API_KEY="sk-..."
./bin/specforge run --repo ./click --commit 8b19813f2bfca99f1018a587a8cf54fc959f2e5d --n 5 --model gpt-4.1
```

Without a valid key, live mode intentionally fails fast with a clear `RuntimeError` (see [live_cli_attempt.txt](outputs/evidence/live_run/live_cli_attempt.txt)).

---

## Repository Layout

- `specforge/` — 9-stage Python factory (`seam_miner.py`, `ideator.py`, `slot_sampler.py`, `prompts.py`, `llm.py`, `packager.py`, `antitamper.py`, `gauntlet.py`, `difficulty.py`, `amplifier.py`, `evidence_chain.py`, `selftest.py`, `validate.py`, `matrix.py`, `doctor.py`, `verify_submission.py`, `cli.py`)
- `bin/specforge` — CLI entrypoint wrapper (`doctor`, `run`, `gauntlet`, `matrix`, `selftest`, `verify-submission`)
- `vendor/click.bundle` — Offline verified Click `8.5.0` git bundle (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, plus `main`/`8.5.1`)
- `outputs/task_1..task_5` — Five Harbor v0.25.0 task packages (`python:3.12-slim@sha256:5b5fe805...`)
- `outputs/reports/` — `matrix.json`, `gate_sensitivity.{json,md}`, `redteam.json`, `mutation_deep.json`, `difficulty.json`, `upstream_freshness.json`
- `outputs/evidence/` — Raw red-team logs (before/after fix), offline `--network none` proof, `/tmp/cleanroom` & `linux/amd64` Docker transcripts, frozen SHA-256 baseline
- `cassettes/` — 30 SHA-256 prompt-digest-verified LLM cassettes (`PROVENANCE.md`)
- `scripts/` — `validate_all_harbor.sh`, `make_release.sh`, `redteam.py`, `run_deep_mutation.py`, `grade_difficulty.py`, `upstream_freshness.py`, `sync_showcase_data.py`
- `TECHNICAL.md`, `PROVENANCE.md`, `JUDGE_QA.md`, `PRESENTATION_AND_DEMO_GUIDE.md` — Full documentation, Q&A, and demo guide
- `index.html`, `app.js`, `styles.css`, `data.js` — Interactive showcase synced directly from `outputs/`
