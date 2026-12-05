# SpecForge — Contract-First Coding Task Factory (`pallets/click` @ `8.5.0`)

**Innodata AI Hackathon — Track 1: Coding Task Factory**

SpecForge is an automated, zero-manual-edit coding benchmark factory that mines extension seams from `pallets/click` (`8.5.0`, commit `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, `BSD-3-Clause`) and produces **5 orthogonal feature-development task packages** verified through a **7-gate Fairness Gauntlet (`G0`–`G6`)**, **20 Harbor v0.25.0 Docker container runs** (`nop` + `3× oracle` per task), **60 executable AST/operator mutants**, **10 independent Blind Solver runs**, and a **25-run (`5×5`) cross-task orthogonality matrix**.

---

## Quick Start (Reproduce Everything Offline — No API Key Required)

Judges can reproduce the entire 9-stage pipeline from recorded SHA-256-verified LLM cassettes in either standard Docker or local Python:

### Option A: One-Command Docker Reproduction

```bash
docker build -t specforge .
docker run --rm specforge
```

### Option B: Local CLI Reproduction & Compliance Audit

```bash
# 1. Replay all 9 pipeline stages offline (verifies SHA-256 cassette digests, runs G0-G6 & 5x5 matrix)
./bin/specforge run --repo ./click --commit 8b19813f2bfca99f1018a587a8cf54fc959f2e5d --n 5 --replay

# 2. Run the 8-point Track 1 Hackathon & Harbor v0.25 compliance audit
./bin/specforge verify-submission --out ./outputs --cassettes ./cassettes
```

### Option C: Live Generation Mode (Requires API Key)

```bash
export OPENAI_API_KEY="sk-..."
./bin/specforge run --repo ./click --commit 8b19813f2bfca99f1018a587a8cf54fc959f2e5d --n 5 --model gpt-4.1
```

### Harbor v0.25.0 Container Validation (`nop = 0.0`, `3× oracle = 1.0`)

```bash
# Static Harbor linter (0 warnings: non-root agent, separate verifier, no-network verifier, pinned deps)
.venv-harbor/bin/harbor lint outputs/task_1

# Run baseline (nop -> reward 0.000) and reference oracle 3x (oracle -> reward 1.000)
.venv-harbor/bin/harbor run -p outputs/task_1 -a nop -o outputs/harbor_jobs --job-name t1_nop
.venv-harbor/bin/harbor run -p outputs/task_1 -a oracle -k 3 -n 3 -o outputs/harbor_jobs --job-name t1_oracle3x
```

---

## Forged Task Summary (`outputs/task_1` .. `outputs/task_5`)

| Task | Slug | Click Subsystem | Files Modified | F2P / P2P | Harbor `nop` / `3× oracle` | G4 Mutation Kill | G5 Blind Solvers (A / B) | `harbor lint` |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `task_1` | `duration_param_type` | `click.types` | `src/click/types.py`, `src/click/__init__.py` | 26 / 1,990 | `0.000` / `1.000` (3/3) | **91.7%** (11/12) | PASS (`0.00` / `1.00`) | **PASS** (0 findings) |
| `task_2` | `option_dependencies` | `click.core` | `src/click/core.py` | 24 / 1,990 | `0.000` / `1.000` (3/3) | **90.5%** (19/21) | PASS (`1.00` / `1.00`) | **PASS** (0 findings) |
| `task_3` | `prompt_max_attempts` | `click.termui` | `src/click/termui.py` | 27 / 1,990 | `0.000` / `1.000` (3/3) | **100.0%** (15/15) | PASS (`1.00` / `1.00`) | **PASS** (0 findings) |
| `task_4` | `option_help_groups` | `click.formatting` | `src/click/formatting.py`, `src/click/core.py` | 25 / 1,990 | `0.000` / `1.000` (3/3) | **100.0%** (7/7) | PASS (`1.00` / `1.00`) | **PASS** (0 findings) |
| `task_5` | `testing_result_json` | `click.testing` | `src/click/testing.py` | 32 / 1,990 | `0.000` / `1.000` (3/3) | **100.0%** (5/5) | PASS (`1.00` / `1.00`) | **PASS** (0 findings) |

---

## Repository Layout

- `specforge/` — Runnable 9-stage Python task factory (`seam_miner.py`, `slot_sampler.py`, `prompts.py`, `llm.py`, `packager.py`, `gauntlet.py`, `validate.py`, `matrix.py`, `verify_submission.py`, `cli.py`)
- `bin/specforge` — CLI entrypoint wrapper
- `outputs/task_1` .. `outputs/task_5` — Five Harbor v0.25.0 task packages (`instruction.md`, `solution/`, `tests/`, `environment/Dockerfile`, `task.toml`, `logs/`, `reports/`)
- `outputs/ledger.jsonl` & `outputs/reports/matrix.json` — Measured run ledger & `5×5` cross-task orthogonality matrix
- `cassettes/` — Recorded LLM calls + `manifest.jsonl` with SHA-256 prompt digests for key-free `--replay`
- `index.html`, `app.js`, `styles.css`, `data.js` — Interactive SpecForge `"THERMAL"` engineering showcase (synced from real `outputs/` via `scripts/sync_showcase_data.py`)
- `TECHNICAL.md` — Full architectural, validation, repair-ledger, and model/tool disclosure document
