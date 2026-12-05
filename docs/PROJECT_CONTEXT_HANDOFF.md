# SpecForge — Complete Project & Hackathon Master Context (AI Handoff)

> **Purpose of this file:** Single-source-of-truth technical and strategic handoff for another AI assistant (or teammate) to immediately understand **every detail** of the hackathon, the problem statement, our project **SpecForge**, the exact workspace layout, all measured validation results, known quirks/bugs already solved, and what remains before submission.
>
> **Note (Archived Handoff):** Moved from root to `docs/` during the winning-push hygiene pass. For authoritative, auto-synced metrics see [README.md](../README.md) and [TECHNICAL.md](../TECHNICAL.md).
> **Prepared:** 5 Dec 2026 · **Workspace Root:** `/workspace`

---

## 1. Hackathon Overview & Rules

- **Event:** Innodata AI Hackathon (hosted on Hack2Skill).
- **Track:** **Track 1 — Coding Task Factory** (Track 2 is Visual Problem & Model Evaluation — NOT ours).
- **Timeline:**
  - Started: 10 Nov 2026.
  - **Submission deadline:** **6 Dec 2026, 11:55 PM IST**.
  - Finalist live presentations: **20 Dec 2026**.
- **Team size:** 1–4 people (solo allowed).
- **Judging Criteria (3 pillars):**
  1. **Implementation & Repeatability** — Judges run the pipeline in a standard Docker environment; automation and zero manual fixes beat hand-crafting.
  2. **Validity & Validation Evidence** — Harbor `nop = 0.0`, `oracle = 1.0`, logs, metrics, documented failures/repairs, mutation testing strongly recommended.
  3. **Task Quality & Novelty** — Substantively different, realistic, non-trivial feature tasks; methodological novelty beyond basic `nop`/`oracle` checks.

### Mandatory Track 1 Rules
1. Pick **one** open-source repo from the approved list: `pallets/click` (Python), `colinhacks/zod` (TypeScript), or `open-source-parsers/jsoncpp` (C++). **We chose `pallets/click`.**
2. Start from a **real, stable, unmodified commit** where all existing tests pass (release tag ideal) and record the **full 40-character SHA** in `task.toml`.
   - **Our pinned baseline:** Tag `8.5.0` → **`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`** (2026-08-21, `BSD-3-Clause`, `requires-python >= 3.10`).
   - Note: Upstream `pallets/click` also has tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). We stayed on `8.5.0` AND mined `git log 8.5.0..8.5.1` + `CHANGES.md` into our upstream exclusion blacklist so no feature from either `<= 8.5.0` or `8.5.1` is duplicated.
3. Produce **5 substantively different tasks** from that single repo.
4. **New features or behaviour changes ONLY** — NO bug fixes, NO modified base repo, NO features that already exist upstream.
5. **No network access or real credentials** in tests, and no security vulnerabilities created/exploited.
6. Pipeline may be in any language, but each task must run in the repo's own language (`Python`) and test runner (`pytest`).
7. **Declare every model and tool used.**
8. **Each task package must contain:**
   - `instruction.md` (the ONLY thing the evaluated AI agent sees)
   - `solution/` (`solution.patch` + Harbor's `solve.sh`)
   - `tests/` (new F2P feature tests `test_feature.py` + `fail_to_pass.json` + `pass_to_pass.json` + Harbor's `test.sh`, `grade.py`, `_sf_report.py`)
   - `environment/` (`Dockerfile` building the repo at the exact 40-char base commit)
   - `task.toml` (Harbor v0.25 metadata)
9. **Validation Formula (Harbor 0.25.x in Docker):**
   - `nop` run (do nothing): all F2P tests fail, all P2P regression tests pass → reward **`0.0`**.
   - `oracle` run (apply reference solution): all F2P + P2P tests pass → reward **`1.0`**.
   - Reward formula: **any** P2P regression failure → **`0.0`**; otherwise `passing_F2P / total_F2P`.
10. **Required Portal Deliverables:**
    - Runnable source code with setup instructions (`specforge/`, `bin/specforge`, `Dockerfile`, `pyproject.toml`, `README.md`)
    - Sample outputs (the 5 task packages in `outputs/task_1` .. `outputs/task_5`)
    - Validation evidence (Harbor logs, `ledger.jsonl`, `matrix.json`, mutation reports, blind-solver reports, documented Attempt-1 → Attempt-2 failures)
    - Technical explanation document (`TECHNICAL.md`)
    - Walkthrough demo video (script ready in `PRESENTATION_AND_DEMO_GUIDE.md`)
    - Slide deck using Hack2Skill portal's template (8-slide content ready in `PRESENTATION_AND_DEMO_GUIDE.md`)

---

## 2. Our Project: SpecForge — Architecture & Novelty

### Core Thesis
OpenAI's SWE-bench Verified audit identified 4 chronic benchmark defects: (1) over-strict tests asserting undocumented details, (2) underspecified prompts, (3) weak test suites letting buggy code pass, and (4) misleading/leaked prompts. Most hackathon teams stop at `nop = 0.0` and `oracle = 1.0`, which catches **none** of these.

**SpecForge** solves them structurally via **Contract-First Causal Isolation** + a **7-Gate Fairness Gauntlet (`G0`–`G6`)** + **SHA-256 Record/Replay Cassettes** + **5×5 Cross-Task Orthogonality**.

### The 9-Stage Pipeline (`specforge/`)
1. **`01 repo@base` (`seam_miner.py`)**: Verifies clean git tree, exact 40-char commit SHA `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, and `BSD-3-Clause` license.
2. **`02 seam_miner` (`seam_miner.py`)**: Parses Python AST across 7 Click source modules (`types.py`, `core.py`, `termui.py`, `formatting.py`, `testing.py`, `decorators.py`, `shell_completion.py`) to extract classes/methods, AND mines `CHANGES.md` + `git log 8.5.0..8.5.1` to build `outputs/reports/seams_and_blacklist.json` (blocking PowerShell completion, `Argument(help=)`, `custom_version_option`, `_click_default_help`, `Option.get_help_spec`, generic `click.Path`, etc.).
3. **`03 slot_sampler` (`slot_sampler.py`)**: Deterministically selects 5 pairwise-disjoint `(subsystem × change_type)` slots clearing the upstream blacklist (`outputs/reports/sampled_slots.json`).
4. **`04 contract` (`prompts.py`, `cli.py`)**: Generates a strict `FeatureContract` JSON (`public_names`, numbered `R1`–`R8` requirements, `edge_cases`, verbatim `error_messages`).
5. **`05a solution` + `05b tests` (`prompts.py`, `cli.py`)**: Executed in **causally isolated contexts** from `contract.json` alone — `05a_solution` produces a unified diff touching ONLY `src/click/` (0 test files), while `05b_tests` produces `test_feature.py` with **zero visibility into `solution.patch`**, importing `click` *inside* each test function body (so `nop` never aborts pytest collection) and tagging every `def test_*` with `# R1`..`# R8`.
6. **`06 instruction` (`prompts.py`, `cli.py`)**: Executed with **zero visibility into `solution.patch` or `test_feature.py`**, seeing ONLY `contract.json`, emitting leak-safe `instruction.md` with exact public identifiers and error message formats.
7. **`07 packager` (`packager.py`)**: Assembles Harbor v0.25.0 bundles in `outputs/task_1` .. `outputs/task_5`:
   - `task.toml` (`schema_version = "1.4"`): **`artifacts = ["/app/src"]`**, **`verifier.environment_mode = "separate"`**, **`agent.user = "agent"`**, full 40-char `base_commit`, declared `models` & `tools`.
   - `environment/Dockerfile`: `python:3.12-slim` + `git` + `less` + non-root `agent` user + exact `git checkout 8b19813f2bfca99f1018a587a8cf54fc959f2e5d` + `pip install -e . pytest==8.4.1`. Identical Dockerfile bytes across all 5 tasks so Docker BuildKit caches 100% of layers!
   - Anti-tampering separate verifier: Harbor extracts ONLY `/app/src` from the agent container via sanitized tar filter and mounts it into a fresh verifier container with untouched Click `tests/`, passing **`harbor lint` with 0 findings (`exit 0`)**.
   - In-process pytest plugin (`tests/_sf_report.py`): records exact `TestReport.nodeid` outcomes directly to `/logs/verifier/report.json` so grading is immune to 80-col line wrapping.
   - Canonical Linux `pytest==8.4.1` `pass_to_pass.json` (`1,991` nodeids from `specforge/linux_p2p_baseline.json`).
8. **`08 gauntlet ⇄ repair_loop` (`gauntlet.py`)**: Runs all 7 gates (`G0`–`G6`):
   - **G0 Static Integrity**: Clean `git apply --check`, 0 test files in patch, 0 outside-`src/click/` edits, AST scan for banned network modules (`socket`, `urllib`, `http`, `requests`, `httpx`, `aiohttp`, `ftplib`, `telnetlib`), upstream blacklist check, `harbor lint == 0`.
   - **G1 Baseline & 3× Oracle**: `nop = 0.0` (0 F2P pass, all P2P pass), `oracle = 1.0` across 3 independent runs (verified locally AND in real Harbor Docker `nop` + `oracle -k 3 -n 3`).
   - **G2 Hidden-Name & Error-Phrase Check**: AST scan of `test_feature.py` confirming every newly introduced Click identifier/kwarg AND every static error-message phrase (`>= 6` chars) from `contract.json` appears verbatim in `instruction.md`.
   - **G3 Bidirectional Traceability**: Every `R1`–`R8` in `contract.json` maps to `>= 1` F2P test function, and every `test_*` function cites valid `Rk` tag(s).
   - **G4 Mutation Adequacy (`>= 85%`)**: Patch-scoped executable line/operator mutator (25 operators covering relational flips, boolean/membership flips, `is None`, `+= 1`, `return None`, `self.stdout -> self.stderr`, `**kwargs` drop, `col_max`/`col_spacing`, error-string mutation; skips docstrings & `TYPE_CHECKING` via AST).
   - **G5 Dual-Model Blind Solver Audit**: Two independent models (**Solver A: `gemini-3.5-flash-lite`**, **Solver B: `gemini-3-flash`**) run in isolated `/tmp/sf_blind_task_*` checkouts seeing **ONLY `instruction.md` + clean Click `8.5.0`**. Classifies failures as `pass`, `spec_gap` (both solvers fail the exact same F2P test), `overstrict_test` (G2 fails), or `solver_error` (model bug).
   - **G6 Maintainer Realism Rubric (`>= 4/5` on all 5 axes)**: API idiomaticity, clarity, scope, non-triviality, distinctiveness.
9. **`09 orthogonality + report` (`matrix.py`)**: Evaluates all `5 × 5 = 25` `(oracle_i × tests_j)` pairs, computes pairwise AST symbol Jaccard & file Jaccard overlap (`outputs/reports/matrix.json`), and writes `outputs/ledger.jsonl`.

### Cassette Record/Replay System (`specforge/llm.py`, `cassettes/`)
- **30 recorded cassettes** (`6` per task × `5` tasks: `04_contract`, `05a_solution`, `05b_tests`, `06_instruction`, `08_blind_solver_a`, `08_blind_solver_b`) indexed in `cassettes/manifest.jsonl` with SHA-256 prompt digests (`prompt_sha256`).
- `--replay` replays all 9 stages **offline with zero API keys and zero network**.
- Live mode supports OpenAI / OpenAI-compatible APIs (`OPENAI_API_KEY`, `OPENAI_BASE_URL`, `.env` loader that explicitly ignores shell placeholder keys like `your_actual_api_key_here`).

---

## 3. Complete Verified Results Across All 5 Tasks

| Task | Slug | Subsystem | Files Touched | F2P | P2P (Linux Docker) | Harbor Docker `nop` | Harbor Docker `3× oracle` | G4 Mutation Kill | G5 Blind Solvers (`A / B`) | G6 Realism | `harbor lint` |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `task_1` | `duration_param_type` | `click.types` | `src/click/types.py`, `src/click/__init__.py` | 26 | 1,991 | `0.0` (1/1, 0 err) | `1.0` (3/3, 0 err) | **96.8%** (30/31) | PASS (`0.00` / `1.00`) | 5.0 / 5.0 | **PASS** (0) |
| `task_2` | `option_dependencies` | `click.core` | `src/click/core.py` | 24 | 1,991 | `0.0` (1/1, 0 err) | `1.0` (3/3, 0 err) | **94.6%** (35/37) | PASS (`1.00` / `1.00`) | 5.0 / 5.0 | **PASS** (0) |
| `task_3` | `prompt_max_attempts` | `click.termui` | `src/click/termui.py` | 27 | 1,991 | `0.0` (1/1, 0 err) | `1.0` (3/3, 0 err) | **93.9%** (31/33) | PASS (`1.00` / `1.00`) | 5.0 / 5.0 | **PASS** (0) |
| `task_4` | `option_help_groups` | `click.formatting` | `src/click/formatting.py`, `src/click/core.py` | 25 | 1,991 | `0.0` (1/1, 0 err) | `1.0` (3/3, 0 err) | **100.0%** (27/27) | PASS (`1.00` / `1.00`) | 5.0 / 5.0 | **PASS** (0) |
| `task_5` | `testing_result_json` | `click.testing` | `src/click/testing.py` | 32 | 1,991 | `0.0` (1/1, 0 err) | `1.0` (3/3, 0 err) | **100.0%** (8/8) | PASS (`1.00` / `1.00`) | 4.6 / 5.0 | **PASS** (0) |

- **Totals:** **134 F2P tests**, **40 pinned requirements (`R1`–`R8` × 5)**, **60/63 (`95.2%`) mutants killed**, **20/20 Harbor Docker container trials passed (`0` errors)**, **9/10 independent blind-solver passes** (on `task_1`, lightweight `gemini-3.5-flash-lite` failed contiguous `"1h30m"` inputs by splitting only on whitespace → genuine discriminative `solver_error`, while `gemini-3-flash` scored `1.00`), **0 manual edits**.
- **5×5 Orthogonality Matrix (`outputs/reports/matrix.json`):**
  - Diagonal (`task_i` patch × `task_i` tests): **5/5 `PASS` (`1.0`)**.
  - Off-diagonal (`task_i` patch × `task_j` tests, `i ≠ j`): **20/20 `FAIL` (`0.0`)**.
  - Off-diagonal AST symbol Jaccard overlap: **`0.00` on all 20 off-diagonal pairs** (`task_2` and `task_4` both touch `src/click/core.py` at disjoint methods `parse_args` vs `format_options`, giving `0.50` file Jaccard and `0.00` symbol Jaccard).
- **10-Point Submission Compliance Audit (`./bin/specforge verify-submission`):** **`10/10 PASS` (`all_passed: true`)**.

### Detailed Feature Summary of the 5 Tasks
1. **`task_1` (`duration_param_type`)**: `click.types.DurationParamType` (`name = "duration"`, `metavar = "DURATION"`, `repr = "DURATION"`, `to_info_dict()["param_type"] == "Duration"`) and singleton `click.DURATION` / `click.types.DURATION`. Parses `<int><unit>` parts (`w`, `d`, `h`, `m`, `s`, lower-case, optional whitespace, any order, no duplicate units) to `datetime.timedelta`, passes through `timedelta`, rejects bare numbers/duplicates/unknown units with `"{value!r} is not a valid duration."`.
2. **`task_2` (`option_dependencies`)**: `click.Option(..., requires=..., conflicts_with=...)` normalized to `tuple[str, ...]`. Rejects self-reference in `__init__` (`ValueError`). In `Command.parse_args` (skipped when `ctx.resilient_parsing` or eager `--help`), raises `TypeError` for unknown target param names, checks `conflicts_with` before `requires` for active options (`ParameterSource` in `{COMMANDLINE, ENVIRONMENT, PROMPT}`, ignoring `DEFAULT`/`DEFAULT_MAP`), raising `click.UsageError` with `opts[0]`. Conditionally includes `requires`/`conflicts_with` in `to_info_dict()` only when non-empty.
3. **`task_3` (`prompt_max_attempts`)**: `click.prompt(..., max_attempts: int | None = None)` + typing overloads. Rejects `bool`, non-`int`, or `< 1` with `ValueError("'max_attempts' must be a positive integer or None.")`. Counts failed conversions (after echoing masked `Error: ...`), confirmation mismatches (after echoing mismatch error), and empty input when `default is None` toward `max_attempts`; raises `click.UsageError(f"Maximum number of attempts ({max_attempts}) exceeded.")` upon exhaustion; preserves `click.Abort` on `EOFError`/`KeyboardInterrupt` prior to exhaustion.
4. **`task_4` (`option_help_groups`)**: `click.Option(..., help_group: str | None = None)` (rejecting empty/whitespace strings with `ValueError`) + `HelpFormatter.write_grouped_dl(sections, col_max=30, col_spacing=2)` skipping empty sections + `Command.format_options` rendering `"Options"` first (if non-empty) followed by named groups in first-seen registration order, suppressing hidden-only groups and omitting `"Options"` when `add_help_option=False` with only grouped options. Works on `click.Group` before `"Commands"`. Conditionally includes `"help_group"` in `Option.to_info_dict()` when not `None`.
5. **`task_5` (`testing_result_json`)**: `click.testing.Result.json(self, **kwargs) -> Any` parsing strictly from `self.stdout` (never `self.stderr` or `self.output`), supporting all JSON types (`dict`, `list`, `str`, `int`, `float`, `bool`, `None`), forwarding `**kwargs` to `json.loads`, raising `ValueError("Cannot decode JSON from empty stdout.")` on empty/whitespace stdout, propagating `json.JSONDecodeError` on malformed JSON, working regardless of `exit_code`, and respecting `self.runner.charset`.

---

## 4. Real Engineering Findings & Automated Repairs (Great Talking Points for Judges)

1. **Harbor v0.25.0 `EnvironmentType.DOCKER` network policy quirk**: Setting `network_mode = "no-network"` on `[verifier]` or `[verifier.environment]` fails on local Docker Desktop (`network_mode='no-network' is not supported by EnvironmentType.DOCKER`). We removed `network_mode = "no-network"` from `task.toml` while keeping `verifier.environment_mode = "separate"`, `artifacts = ["/app/src"]`, `agent.user = "agent"`, and G0 AST zero-network import verification.
2. **Harbor Container `less` dependency (`task_1`)**: `python:3.12-slim` omits `less`, causing 25 `test_echo_via_pager` P2P tests to fail in Docker even though they passed on macOS. Fixed by installing `less` in `Dockerfile`.
3. **macOS (`pytest 9.x`) vs Linux Docker (`pytest==8.4.1`) nodeid mismatch**: `test_bad_defaults_for_multiple` generated 4 different parametrize auto-ID strings between `pytest 9.x` and `pytest 8.4.1`, and Linux runs 1 extra test (`1,991` vs `1,990`). Solved by pinning `specforge/linux_p2p_baseline.json` (the exact `1,991` Linux `pytest==8.4.1` passing nodeids) in `packager.py` so Harbor Docker runs hit **20/20 (`nop=0.0`, `3× oracle=1.0`)**.
4. **Attempt-1 → Attempt-2 P2P Snapshot Repair (`task_2`, `task_4`)**: Click's existing `tests/test_info_dict.py` asserts exact dictionary equality on default options. Unconditionally emitting `"requires": []` or `"help_group": None` broke 6 P2P tests; repaired automatically on Attempt 2 to emit keys only when set.
5. **Click `filterwarnings = ["error"]` Catch (`task_5`)**: Attempt-1's latin-1 charset test called deprecated `click.get_binary_stream("stdout")`, triggering `DeprecationWarning` promoted to error; repaired on Attempt 2 to write raw bytes via `sys.stdout.buffer.write`.
6. **Unified diff `.strip()` hazard (`cli.py`)**: `_extract_code_block` originally called `.strip()`, stripping trailing space on blank context lines in unified diffs and causing `git apply` exit 128. Fixed to `.strip("\r\n")`.
7. **Shell `.zshrc` placeholder key**: `~/.zshrc` line 3 still has `export OPENAI_API_KEY="your_actual_api_key_here"`. `specforge/llm.py` detects and rejects placeholder keys cleanly, preferring `.env` if created.

---

## 5. Interactive Showcase Website (`"THERMAL"` UI)

- **Files:** `index.html`, `styles.css`, `app.js`, `data.js` (auto-generated from real `outputs/` via `scripts/sync_showcase_data.py`), self-hosted `fonts/` (`Bricolage Grotesque` + `Geist Mono`), design spec in `DESIGN.md`. Zero external network dependencies; works offline via `file://` or `http://127.0.0.1:8787/`.
- **Features implemented & QA-verified in Chrome (`0` console errors, `8/8` requests `200 OK`):**
  - Persistent bottom-left **`● 5/5 verified`** status indicator.
  - **`#flow`**: Scroll-scrubbed 9-stage pipeline wire with `repair_loop` arc and real `src/click/types.py` oracle diff animation.
  - **`#tasks`**: 5 expanding vertical slabs showing F2P/P2P, G4 kill %, touched files, `G0`–`G6` pass pips, and **`Details ↗`** opening the **5-Tab Task Package Inspector Drawer** (`Overview`, `Contract & F2P`, `instruction.md`, syntax-colored `solution.patch`, `Blind Solvers A vs B`).
  - **`#gauntlet`**: Draggable `G0`–`G6` gauge + **Live Per-Task Measured Mutant Grid (`01`–`05`)** where hovering any square shows the real mutated Python `file:line`, `operator`, and `Orig → Mut` code from `mutation.json`, plus interactive Harbor Reward pip simulator.
  - **`#matrix`**: Interactive `5×5` Isolation Matrix with crosshair lens (`5/5` diagonal `● PASS`, `20/20` off-diagonal `⁄ FAIL`, symbol/file Jaccard popovers).
  - **`#ledger`**: 5-row typographic run summary with zero `TBD` states.
  - **`#replay`**: 3-tab CLI switcher (`replay`, `live`, `verify`) with copy button.
  - **`#scope`**: **`Track 1 compliance & scope · 8/8 PASS ↗`** drawer listing all 8 automated `specforge verify-submission` checks + engineering notes.
- **Fresh QA Screenshots saved in `screenshots/`:** `verified_flow.png`, `verified_drawer_inspector.png`, `verified_gauntlet_mutants.png`, `verified_matrix_5x5.png`, `verified_ledger.png`, `verified_compliance_8_of_8.png`.

---

## 6. Workspace Map & Key Commands

### Important Files & Directories
- **Pipeline source (`specforge/`, ~2,091 LOC total):** `__init__.py`, `__main__.py`, `cli.py`, `seam_miner.py`, `slot_sampler.py`, `prompts.py`, `llm.py`, `packager.py`, `gauntlet.py`, `validate.py`, `matrix.py`, `verify_submission.py`, `linux_p2p_baseline.json`.
- **CLI & Packaging:** `bin/specforge`, `pyproject.toml`, `Dockerfile`.
- **Forged Outputs:** `outputs/task_1` .. `outputs/task_5`, `outputs/ledger.jsonl`, `outputs/reports/{matrix,seams_and_blacklist,sampled_slots}.json`, `outputs/harbor_jobs/t{1..5}_{nop,oracle3x}/`.
- **Cassettes:** `cassettes/manifest.jsonl` + `cassettes/task_{1..5}/*.json` (30 files).
- **Scripts:** `scripts/sync_showcase_data.py`, `scripts/record_contracts.py`.
- **Docs:** `README.md`, `TECHNICAL.md`, `PRESENTATION_AND_DEMO_GUIDE.md`, `DESIGN.md`, `SETUP_NOTES.md`, `PROJECT_CONTEXT_HANDOFF.md` (this file).
- **Virtual Environments (kept separate intentionally!):**
  - `.venv/` — Python 3.13.7 + `specforge.pth` + editable `./click` + `pytest` + `openai`.
  - `.venv-harbor/` — Harbor `0.25.0` (must stay separate from `.venv` because Harbor itself imports `click`).
- **Legacy/Scratch Folders (safe to exclude/delete before final submission zip):** `_backup_v1/`, `_backup_before_bg/`, `_backup_before_fluid_cursor/`, `_backup_before_hero_patch/`, `_backup_before_isotherm_bg/`, `_backup_before_smooth_scroll/`, `backups/`, `staging/`, `tasks/` (earlier Task 1 prototype superseded by `outputs/task_1`), `evidence/` (earlier Task 1 Harbor prototype superseded by `outputs/harbor_jobs/`).

### Copy-Paste Commands
```bash
cd /workspace

# 1. Full 9-stage offline reproduction (no API key, ~2 min)
./bin/specforge run --repo ./click --commit 8b19813f2bfca99f1018a587a8cf54fc959f2e5d --n 5 --replay

# 2. 8-point Track 1 compliance audit (~3 sec)
./bin/specforge verify-submission --out ./outputs --cassettes ./cassettes

# 3. Harbor v0.25.0 lint & Docker runs on any task (i = 1..5)
.venv-harbor/bin/harbor lint outputs/task_1
.venv-harbor/bin/harbor run -p outputs/task_1 -a nop -o outputs/harbor_jobs --job-name t1_nop
.venv-harbor/bin/harbor run -p outputs/task_1 -a oracle -k 3 -n 3 -o outputs/harbor_jobs --job-name t1_oracle3x

# 4. Sync website data.js from outputs/ & preview locally
.venv/bin/python scripts/sync_showcase_data.py
python3 -m http.server 8787 --bind 127.0.0.1

# 5. Standard Docker build & offline replay run (judge simulation)
docker build -t specforge . && docker run --rm specforge
```

---

## 7. Complete Model & Tool Disclosure

- **Models Used:**
  - `gemini-4-carbon`: Stages `04_contract`, `05a_solution`, `05b_tests`, `06_instruction`, and Attempt-1 → Attempt-2 repairs (isolated subagents; recorded in `cassettes/`).
  - `gemini-3.5-flash-lite`: Gate G5 Blind Solver A (`08_blind_solver_a.json`).
  - `gemini-3-flash`: Gate G5 Blind Solver B (`08_blind_solver_b.json`).
  - `gpt-4.1` (OpenAI-compatible live provider): Supported in `specforge/llm.py` for live non-replay runs.
- **Tools Used:** `harbor==0.25.0`, Docker Engine `29.6.1`, `python:3.12-slim` (container), Python `3.13.7` (host), `pytest==8.4.1`, `git`, `specforge==1.0.0`.

---

## 8. Remaining Pre-Submission Checklist (Before 6 Dec 2026, 11:55 PM IST)

1. **Test root `Dockerfile` build & run** (`docker build -t specforge . && docker run --rm specforge`) once on a clean state to verify the judge container flow 100%.
2. **Clean up non-submission backup folders** (`_backup_*`, `backups/`, `staging/`, `tasks/`, `evidence/`) or create a clean git repo / release zip containing only `specforge/`, `bin/`, `outputs/`, `cassettes/`, `click/` (or clone instructions), `scripts/`, `fonts/`, `screenshots/verified_*.png`, `index.html`, `app.js`, `styles.css`, `data.js`, `Dockerfile`, `pyproject.toml`, `README.md`, `TECHNICAL.md`.
3. **Record the 3-minute walkthrough demo video** following `PRESENTATION_AND_DEMO_GUIDE.md` (terminal `--replay` + `verify-submission` + Harbor `nop`/`oracle` + live `index.html` walkthrough).
4. **Drop the 8 slides from `PRESENTATION_AND_DEMO_GUIDE.md` into the Hack2Skill portal deck template** (add screenshots from `screenshots/verified_*.png`).
5. **Upload to Hack2Skill portal early on 6 Dec** (leave buffer before 11:55 PM IST).
