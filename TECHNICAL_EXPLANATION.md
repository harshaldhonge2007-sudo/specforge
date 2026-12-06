# SpecForge Technical Explanation

**Innodata AI Hackathon — Track 1: Coding Task Factory**  
**Target Baseline:** `pallets/click` @ tag `8.5.0` (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, `BSD-3-Clause`)

---

## 1. System Overview and End-to-End Pipeline

SpecForge is an automated coding-benchmark task factory that generates, packages, and verifies Harbor `0.25.0` feature-implementation tasks from a pinned open-source repository. Rather than relying solely on baseline failure (`nop = 0.0`) and reference success (`oracle = 1.0`), SpecForge enforces **contract-first causal isolation**, a **9-check Fairness Gauntlet (`G0`–`G6`, including `G2b` and `G2c`)**, **patch-scoped mutation testing**, **dual blind-solver auditing**, and **5×5 cross-task orthogonality verification**.

Every empirical claim in this document is tagged by evidence class:
- **[Recorded Offline Replay Evidence]**: Executed deterministically from `cassettes/` under `--network none` or read from committed `outputs/reports/*.json` and `outputs/ledger.jsonl`.
- **[Verified Environment]**: Checked directly against `Dockerfile`, `pyproject.toml`, `outputs/task_*/task.toml`, or offline container execution.
- **[Live-API Capability]**: Implemented in `specforge/llm.py` and `specforge/cli.py`, not exercised in the 5-task recorded replay set.

### 1.1 The 9-Stage Pipeline

The CLI entrypoint (`specforge/cli.py`, invoked via `./bin/specforge` or `python -m specforge`) orchestrates nine numbered stages. In code, Stage 05 splits into two causally isolated LLM calls (`05a_solution` and `05b_tests`), Stage 06 includes an automated `06b` rewrite pass when `G2c` flags implementation expressions, and Stage 08 executes blind-solver patch generation (`08a`) prior to packaging (`07`) so `task.toml` declares every model used across both generation and evaluation.

```mermaid
flowchart LR
    S1["01 Verify Baseline<br/>seam_miner.py"] --> S2["02 Seam Mining & Blacklist<br/>seam_miner.py"]
    S2 --> S3["03 Slot Sampling / Ideation<br/>slot_sampler.py / ideator.py"]
    S3 --> S4["04 Feature Contract<br/>prompts.py + llm.py"]
    S4 --> S5A["05a Solution Patch<br/>prompts.py (isolated)"]
    S4 --> S5B["05b F2P Tests<br/>prompts.py (isolated)"]
    S4 --> S6["06 Instruction Writer<br/>prompts.py (isolated)"]
    S6 --> G2C{"06b G2c Check<br/>gauntlet.py"}
    G2C -- "flagged spans" --> S6R["06b Behavioral Rewrite<br/>cli.py + llm.py"]
    G2C -- "clean" --> S8A["08a Blind Solvers A & B<br/>prompts.py + llm.py"]
    S6R --> S8A
    S5A --> S7["07 Harbor v0.25 Packager<br/>packager.py"]
    S5B --> S7
    S8A --> S7
    S7 --> S8B["08b Gauntlet G0-G6<br/>gauntlet.py"]
    S8B -- "all_passed" --> S9["09 5x5 Matrix & Ledger<br/>matrix.py"]
    S8B -- "fail" --> REJ["Exit 1 (Reject Task)"]
```

| Stage | Module(s) | Entry Point / CLI | Inputs | Outputs |
|---|---|---|---|---|
| `01` Baseline Verification | `specforge/seam_miner.py` (`verify_baseline`) | `specforge run` | `--repo ./click`, `--commit 8b19813f...` | Verified 40-char SHA, clean git tree, license (`BSD-3-Clause`) |
| `02` Seam Mining & Blacklist | `specforge/seam_miner.py` (`mine_seams_and_blacklist`) | `specforge run` | 7 Click AST modules, `CHANGES.md`, `8.5.1`/`origin/main` logs | `outputs/reports/seams_and_blacklist.json` |
| `03` Slot Sampling / Ideation | `specforge/slot_sampler.py` (`sample_slots`) or `specforge/ideator.py` (`ideate_slots`) | `specforge run` (`--ideate` optional) | Mined seams, upstream blacklist, `--n 5`, `--seed 0` | `outputs/reports/sampled_slots.json` |
| `04` Feature Contract | `specforge/prompts.py` (`contract_prompt`), `specforge/llm.py` | `specforge run` | Sampled slot, blacklist, target seam excerpt | `.staging/<tid>/contract.json` (`R1`–`R8`) |
| `05a` Reference Solution | `specforge/prompts.py` (`solution_prompt`), `specforge/llm.py` | `specforge run` | `contract.json` + 220-line base excerpts of `target_files` | `.staging/<tid>/solution.patch` (`src/click/` only) |
| `05b` Feature Test Suite | `specforge/prompts.py` (`tests_prompt`), `specforge/llm.py` | `specforge run` | `contract.json` only | `.staging/<tid>/test_feature.py` |
| `06` / `06b` Instruction & G2c Rewrite | `specforge/prompts.py` (`instruction_prompt`), `specforge/gauntlet.py` (`g2c_behavioral_spec`) | `specforge run` | `contract.json` only (`06b` sees flagged spans + draft `instruction.md`) | `.staging/<tid>/instruction.md` |
| `07` Harbor Packager | `specforge/packager.py` (`package_task`) | `specforge run` | Staged artifacts, `base_commit`, model list | `outputs/task_1`..`task_5` |
| `08` Fairness Gauntlet | `specforge/gauntlet.py` (`evaluate_blind_solvers`, `run_gauntlet`) | `specforge run`, `specforge gauntlet <dir>` | `outputs/task_N`, blind-solver patches | `reports/{gauntlet,mutation,blind_solvers,realism}.json`, `logs/{nop,oracle}.log` |
| `09` Matrix & Ledger | `specforge/matrix.py` (`compute_orthogonality_matrix`, `write_ledger`) | `specforge run`, `specforge matrix` | `outputs/task_1`..`task_5` | `outputs/reports/matrix.json`, `outputs/ledger.jsonl` |

Additional standalone CLI subcommands in `specforge/cli.py`:
- `specforge doctor`: Checks host dependencies (Python, `git`, `less`, `pytest`, Click SHA, Docker, Harbor).
- `specforge selftest`: Runs `specforge/selftest.py` (16 negative-control defect fixtures + 5 real tasks).
- `specforge verify-submission`: Runs the 11-point (13-point with `--deep`) compliance audit in `specforge/verify_submission.py`.

### 1.2 Anatomy of a Generated Task Package

Below is the actual directory tree of `outputs/task_1` (`duration_param_type`):

```text
outputs/task_1/
├── instruction.md
├── task.toml
├── environment/
│   └── Dockerfile
├── logs/
│   ├── harbor_nop.log
│   ├── harbor_oracle3x.log
│   ├── nop.log
│   └── oracle.log
├── reports/
│   ├── blind_solvers.json
│   ├── contract.json
│   ├── gauntlet.json
│   ├── mutation.json
│   └── realism.json
├── solution/
│   ├── solution.patch
│   └── solve.sh
└── tests/
    ├── _sf_report.py
    ├── fail_to_pass.json
    ├── grade.py
    ├── pass_to_pass.json
    ├── test.sh
    └── test_feature.py
```

Mapping to the Harbor `0.25.0` specification (`[Verified Environment]` in `outputs/task_1/task.toml` and `specforge/packager.py`):
- `instruction.md`: The sole specification file exposed to an evaluated agent.
- `task.toml`: Harbor `schema_version = "1.4"` manifest. Declares `artifacts = ["/app/src/click"]`, `[verifier] environment_mode = "separate"`, `[agent] user = "agent"`, `[environment] network_mode = "public"`, `base_commit`, `models`, and `tools`.
- `environment/Dockerfile`: Builds `python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016`, installs `git` and `less`, creates non-root `agent` user, checks out `pallets/click` at `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, and runs `pip install --no-cache-dir -e . pytest==8.4.1`.
- `solution/solution.patch` and `solution/solve.sh`: Unified git diff scoped strictly to `src/click/` and the Harbor oracle script (`git apply --whitespace=nowarn /solution/solution.patch`).
- `tests/test_feature.py`: Requirement-tagged (`# R1`..`# R8`) pytest feature tests. Every test imports `click` inside the function body so `nop` collection never aborts.
- `tests/fail_to_pass.json` and `tests/pass_to_pass.json`: Empirical nodeid lists (`26` F2P and `1,991` P2P for `task_1`).
- `tests/test.sh`, `tests/_sf_report.py`, and `tests/grade.py`: Anti-tampering verifier entrypoint, in-process pytest `TestReport` plugin keyed by `SF_NONCE`, and reward grader (`0.0` if any P2P fails or tampering is detected; otherwise `passing_F2P / total_F2P`).
- `logs/*` and `reports/*`: Local/Harbor execution transcripts and per-gate JSON audit artifacts.

---

## 2. Design Decisions

### 2.1 Contract-First Isolated Generation

In `specforge/cli.py` and `specforge/prompts.py`, task synthesis is decoupled around an intermediate JSON specification (`contract.json`) containing `public_names`, numbered requirements `R1`–`R8`, `edge_cases`, and verbatim `error_messages`.

| Stage | Exact Inputs Passed in Code (`specforge/cli.py`) | Artifacts Withheld |
|---|---|---|
| `04_contract` | `slot` descriptor, `upstream_blacklist["banned_features"]`, AST `seam_info` for `slot["subsystem_key"]` | No solution, tests, or instruction exists yet |
| `05a_solution` | `contract.json` + first `220` lines of each `target_files` at `base_commit` | `test_feature.py`, `instruction.md` |
| `05b_tests` | `contract.json` only | `solution.patch`, `instruction.md`, base source excerpts |
| `06_instruction` | `contract.json` only | `solution.patch`, `test_feature.py`, base source excerpts |
| `06b` (`06_instruction_g2c_repair`) | `g2c_pre["flagged_implementation_spans"]` + draft `instruction.md` | `solution.patch`, `test_feature.py` |
| `08a` (`08_blind_solver_a/b`) | `instruction.md` only (plus clean Click `8.5.0` checkout in evaluation) | `contract.json`, `solution.patch`, `test_feature.py` |

**Audit of potential leakage paths:**
1. **`05a_solution` → `06_instruction` / `05b_tests`:** No cross-feed exists in `cli.py`; `05b` and `06` receive only `contract.json`.
2. **Contract-mediated implementation leakage:** Because `04_contract` writes `public_names`, `requirements`, `edge_cases`, and `error_messages`, an overly prescriptive `contract.json` could cause `06_instruction` to emit internal-looking expressions. Gate `G2c` (`g2c_behavioral_spec`) specifically audits `instruction.md` for such spans and triggers `06b` to strip them.
3. **`06b` repair loop:** Sees only `flagged_implementation_spans` and the draft `instruction.md`, so it cannot leak `solution.patch` or `test_feature.py`.

### 2.2 The Fairness Gauntlet (`specforge/gauntlet.py`)

`run_gauntlet()` executes nine checks (`G0`, `G1`, `G2`, `G2b`, `G2c`, `G3`, `G4`, `G5`, `G6`):

| Gate | Function in `gauntlet.py` | What It Checks | Pass Criterion | Failure Action |
|---|---|---|---|---|
| `G0` | `g0_static_integrity` | Clean `git apply --check` on base; non-empty patch; `0` test files in patch; `0` files outside `src/click/`; AST scan for `BANNED_MODULES` (`socket`, `urllib`, `http`, `requests`, `httpx`, `aiohttp`, `ftplib`, `telnetlib`); upstream blacklist hits in `instruction.md` or added patch identifiers; `harbor lint` (when installed) | All boolean checks true and `harbor_lint_clean == true` | `gauntlet["all_passed"] = False`; `specforge run` exits `1` |
| `G1` | `g1_baseline_and_oracle` | `nop` on clean base + `3` independent `oracle` runs on full `tests/` | `nop` F2P `0` passed & all P2P pass; all `3` oracle runs `reward == 1.0`; strict feature-test audit passes | `gauntlet["all_passed"] = False`; `specforge run` exits `1` |
| `G2` | `g2_hidden_names` | AST scan of `test_feature.py` for new Click attributes/imports/kwargs not in `base_commit` `src/`; checks every new identifier, contract `public_names` leaf, and static error span (`>= 6` chars) appears verbatim in `instruction.md` | `hidden_identifiers`, `missing_contract_names`, and `missing_error_phrases` all empty | `gauntlet["all_passed"] = False`; `specforge run` exits `1` |
| `G2b` | `g2b_prompt_leakage` | (i) `>= 3` consecutive normalized `+` lines copied from `solution.patch` (exempting public `def` signatures and contract error spans); (ii) `test_*` function names, `tests/`, `fail_to_pass`, `pass_to_pass`, `test_feature`, or `R1`–`R9` tags in `instruction.md`; (iii) private `_name` symbols introduced in patch appearing in `instruction.md` | All five finding lists empty | `gauntlet["all_passed"] = False`; `specforge run` exits `1` |
| `G2c` | `g2c_behavioral_spec` | Regex scan of inline backtick spans and non-example fenced code blocks in `instruction.md` against 6 internal-implementation patterns (`stdlib_call_on_self`, `negated_self_method_expr`, `private_attr_access`, `internal_reflect_call`, `internal_dict_mutation`, `control_flow_statement`) | `flagged_count == 0` | In `cli.py`, triggers `06b` behavioral rewrite before packaging; in `run_gauntlet`, fails gate and exits `1` |
| `G3` | `g3_traceability` | AST scan of `test_feature.py` `test_*` functions for `# Rk` tags | `>= 1` test function; `uncovered_requirements == []`; `untagged_tests == []`; `unknown_tags == []` | `gauntlet["all_passed"] = False`; `specforge run` exits `1` |
| `G4` | `g4_mutation` | Applies `MUTATION_OPERATORS` and `DEF_LINE_MUTATIONS` to added executable Python lines (skipping docstrings, `@overload`, `TYPE_CHECKING`), capping at `max_mutants=50`, running F2P tests per mutant | `kill_rate >= 0.85` (`85%`) | `gauntlet["all_passed"] = False`; `specforge run` exits `1` |
| `G5` | `evaluate_blind_solvers` | Grades Solver A and Solver B patches (generated from `instruction.md` alone) on F2P + P2P; classifies each as `pass`, `overstrict_test` (if `G2` fails), `partial_solver_miss`, `solver_error`, or `spec_gap` (if both applied solvers fail the exact same F2P test) | `any_valid == True` (at least one solver scores `1.0`) AND `has_spec_or_test_defect == False` | `gauntlet["all_passed"] = False`; `specforge run` exits `1` |
| `G6` | `g6_realism` | 5-axis rubric (`idiomaticity`, `clarity`, `scope`, `non_triviality`, `distinctiveness`) | Every criterion `>= 4` out of `5` | `gauntlet["all_passed"] = False`; `specforge run` exits `1` |

### 2.3 Repair Loops and Rejection Behavior

Two distinct repair mechanisms appear in the project:
1. **Automated in-pipeline `06b` G2c rewrite (`specforge/cli.py` lines 209–234):** Immediately after `06_instruction`, `cli.py` runs `G.g2c_behavioral_spec(stage_dir)`. If `flagged_count > 0`, it invokes `client.complete(..., stage="06_instruction_g2c_repair", role="REPAIR")` once, passing only `flagged_implementation_spans` and the draft `instruction.md`. In the recorded `task_5` run, `G2c` flagged 4 implementation spans and rewrote `instruction.md` cleanly (`06b` cassette recorded with `gemini-3.5-flash-lite`).
2. **Recorded multi-attempt generation repairs (`PROVENANCE.md`, `scripts/sync_showcase_data.py`):** During cassette recording, `task_2` and `task_4` hit `G1` P2P regressions in `tests/test_info_dict.py` on Attempt 1 (unconditional `to_info_dict()` keys) and were regenerated on Attempt 2; `task_5` hit a `filterwarnings = ["error"]` failure on Attempt 1 (`click.get_binary_stream` deprecation) and passed on Attempt 2. **Important implementation observation:** `specforge/cli.py` does *not* implement an automated retry loop around `G0`–`G6` failure—if `gauntlet["all_passed"]` is `False`, `run_pipeline()` prints `[!] Task {tid} failed Gauntlet!` and returns exit code `1`.

### 2.4 Cassette Replay and `scripts/sync_showcase_data.py`

- **Cassette Replay (`specforge/llm.py`):** Every LLM call hashes `(system_prompt, user_prompt)` with `SHA-256` (`system_prompt + "\x00" + user_prompt`). Under `--replay`, `CassetteClient.complete()` loads `cassettes/<task_id>/<stage>.json`, recomputes the prompt digest, and raises `RuntimeError("Replay prompt drift detected...")` on mismatch. Replay guarantees deterministic *prompt-to-LLM-output* mapping and offline execution, but does **not** guarantee byte-identical filesystem output across differing line-ending conventions (CRLF vs LF) or differing `pytest` major versions (`pytest 8.4.1` vs `9.x`) unless normalized (`_normalize_task_artifacts` in `cli.py` and `linux_p2p_baseline.json`).
- **Showcase Sync (`scripts/sync_showcase_data.py`):** Reads `outputs/ledger.jsonl`, `outputs/task_*/`, `outputs/reports/*.json`, and `cassettes/manifest.jsonl` to regenerate `data.js` (`window.SPECFORGE_DATA`) for the static zero-dependency showcase (`index.html`, `app.js`, `styles.css`).

---

## 3. Core Assumptions

| Assumption | Mechanism / Location | Status |
|---|---|---|
| Target repo provenance (`pallets/click` @ `8.5.0`, `8b19813f...`) | `seam_miner.verify_baseline` checks 40-char SHA, clean git tree, and `BSD-3-Clause`; `vendor/click.bundle` cloned offline | **Enforced by Stage 01 & Dockerfile** |
| Existing `pytest` suite determinism (`1,991` P2P tests) | `packager.py` intersects empirical P2P with `specforge/linux_p2p_baseline.json`; `test.sh` pins `COLUMNS=300`, `PYTHONDONTWRITEBYTECODE=1`, `python -s`; `outputs/reports/flakiness_matrix.json` documents `test_custom_parser` fails at `COLUMNS=60` | **Enforced by `G1`, `packager.py`, `test.sh`** |
| Verifier isolation from agent tampering | `task.toml` sets `verifier.environment_mode = "separate"`, `artifacts = ["/app/src/click"]`, `agent.user = "agent"`; `test.sh` + `antitamper.py` scan `/app/src` for symlinks, `conftest.py`, `sitecustomize.py`, `.pth`, test files, and AST hooks; `SF_NONCE` authenticates `_sf_report.py` output | **Enforced by `test.sh`, `grade.py`, `G0`, `verify-submission` Check 05** |
| Offline / no-network execution | `G0` AST-scans patches and `test_feature.py` for `BANNED_MODULES`; Docker clean-room check runs with `--network none` | **Enforced by `G0` for generated code;** *note:* `task.toml` sets `environment.network_mode = "public"` because Harbor `0.25.0` `EnvironmentType.DOCKER` rejects `no-network` |
| `instruction.md` completeness & zero leakage | `G2` checks every tested new identifier, contract public name, and `>= 6`-char error span in `instruction.md`; `G2b` checks `>= 3`-line patch copies, test/infra refs, `R1`–`R9` tags, and `_private` names; `G2c` checks implementation expressions | **Enforced by `G2`, `G2b`, `G2c`** |
| `G6` realism quality | `g6_realism()` computes deterministic heuristics on patch line count, F2P count, `## ` headings, and Click class names | **Assumed heuristic, not enforced by independent human/LLM judge** |
| Upstream novelty past `8.5.0` | `seam_miner.py` reads `8.5.1` git log + recorded `outputs/reports/upstream_freshness.json` snapshot (`08b803cf32`, 86 commits past `8.5.0`) | **Static snapshot during offline replay; live git/GitHub freshness assumed** |
| Line endings & host `pytest` parity | `Dockerfile` pins `python:3.12-slim` and `pytest==8.4.1`; no `.gitattributes` enforces LF on Windows hosts | **Assumed, not enforced on Windows checkouts** |

---

## 4. Reused Components

| Component | Version (Observed Source) | License | Role | How SpecForge Integrates It |
|---|---|---|---|---|
| `pallets/click` | `8.5.0` (`8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, `vendor/click.bundle`) | `BSD-3-Clause` | Target open-source repository | Cloned offline from `vendor/click.bundle`; patched only in `src/click/` |
| Harbor | `0.25.0` (`outputs/task_1/task.toml`, `README.md`) | — | Sandboxed agent/verifier container runner & linter | `packager.py` emits `task.toml` (`schema_version = "1.4"`), `solve.sh`, `test.sh`; `G0`/`verify-submission` call `harbor lint` if installed |
| `python:3.12-slim` | `sha256:5b5fe805...` (`Dockerfile`, `packager.py`) | Python / Debian | Container base image | Used for both the SpecForge clean-room image and all 5 task `environment/Dockerfile`s |
| Python | `>=3.11` (`pyproject.toml`); `3.12` in Docker | PSF | Pipeline runtime | Executes `specforge` CLI, AST analyzers, and task verifiers |
| `pytest` | `8.4.1` (`Dockerfile`, `packager.py`) | MIT | Test runner for F2P & P2P suites | Invoked via `python -s -m pytest -p no:cacheprovider -p _sf_report` |
| `openai` Python SDK | `>=1.40.0` (`pyproject.toml`); `3.63.0` (`Dockerfile`) | Apache-2.0 | OpenAI-compatible HTTP client | Imported lazily in `CassetteClient.complete()` for live mode only |
| `git` & `less` | System packages (`Dockerfile`) | GPLv2 / BSD | Repo checkout/diff & Click pager tests | `git` manages base checkouts and `apply --check`; `less` is required by Click's `test_echo_via_pager` |

**Implemented by SpecForge itself:** AST seam mining, upstream blacklist mining, slot taxonomy/ideation, isolated prompt templates, SHA-256 cassette record/replay engine, 9-check Fairness Gauntlet (`G0`–`G6`, `G2b`, `G2c`), patch-scoped mutation engine, `_sf_report.py` nonce-authenticated pytest plugin, `antitamper.py`, `matrix.py`, `evidence_chain.py`, `selftest.py`, `verify_submission.py`, and the static showcase.

---

## 5. Model Choices and Inference Strategy

### 5.1 Adapter Interface and Supported Providers (`specforge/llm.py`)

`CassetteClient` in `specforge/llm.py` provides a single OpenAI-compatible `OpenAI(api_key=..., base_url=..., timeout=90.0)` interface with per-role routing (`SPECFORGE_<ROLE>_MODEL`, `SPECFORGE_<ROLE>_API_KEY_ENV`, `SPECFORGE_<ROLE>_BASE_URL`). Built-in `PROVIDER_BASE_URLS` presets support:
- OpenAI (`OPENAI_API_KEY`, default model `gpt-4.1` in `cli.py`)
- Google Gemini OpenAI-compatible endpoint (`GEMINI_API_KEY`)
- OpenRouter (`OPENROUTER_API_KEY`), Groq (`GROQ_API_KEY`), Together (`TOGETHER_API_KEY`)
- Local servers: Ollama (`OLLAMA_API_KEY`, `127.0.0.1:11434/v1`) and LM Studio (`LMSTUDIO_API_KEY`, `127.0.0.1:1234/v1`)

Live mode enforces guardrails (`SPECFORGE_MAX_CALLS=80`, `SPECFORGE_MAX_TOKENS=600000`, `SPECFORGE_MAX_OUTPUT_TOKENS=12288`, `SPECFORGE_MAX_CONSECUTIVE_ERRORS=4`) and rejects placeholder keys.

### 5.2 Exact Models Recorded per Stage (`cassettes/manifest.jsonl`)

Reading all 31 entries in `cassettes/manifest.jsonl` (`[Recorded Offline Replay Evidence]`):

| Stage | `task_1` | `task_2` | `task_3` | `task_4` | `task_5` |
|---|---|---|---|---|---|
| `04_contract` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` |
| `05a_solution` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` |
| `05b_tests` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` |
| `06_instruction` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` | `gemini-4-carbon` |
| `06_instruction_g2c_repair` | — | — | — | — | `gemini-3.5-flash-lite` |
| `08_blind_solver_a` | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` |
| `08_blind_solver_b` | `gemini-3-flash` | `gemini-3-flash` | `gemini-3-flash` | `gemini-3-flash` | `gemini-3.5-flash-lite` |

*Discrepancy noted:* `PROVENANCE.md` (written for 30 cassettes) lists `gemini-3-flash` for `task_5` `08_blind_solver_b`, whereas the current `cassettes/manifest.jsonl` (31 entries, updated after the `06_instruction_g2c_repair` pass) records `gemini-3.5-flash-lite` for both `08_blind_solver_a` and `08_blind_solver_b` on `task_5`.

*Author rationale:* Using a stronger generator (`gemini-4-carbon`) for Stages 04–06 and pairing a lightweight solver (`gemini-3.5-flash-lite`) with a stronger solver (`gemini-3-flash`) for Gate `G5` allows `G5` to distinguish prompt ambiguities (`spec_gap`, where both fail the same F2P test) from genuine model capability gaps (`solver_error`, observed on `task_1` where `gemini-3.5-flash-lite` scored `0.00` by splitting durations only on whitespace while `gemini-3-flash` scored `1.00`).

### 5.3 Switching Between Replay and Live Generation

- **Offline Replay (`[Recorded Offline Replay Evidence]`):** Pass `--replay` to `specforge run`; requires zero API keys and zero network.
- **Live Generation (`[Live-API Capability]`):** Omit `--replay`, set a valid `OPENAI_API_KEY` (or provider key + `SPECFORGE_<ROLE>_*` env vars), and optionally pass `--ideate` to run Stage `03b` LLM feature ideation instead of `slot_sampler.CANDIDATE_TAXONOMY`. Note that `README.md` documents OpenAI `429` quota errors (`RateLimitError 429: You have no credits remaining`) during pre-submission smoke tests.

---

## 6. Task Variation and Orthogonality

### 6.1 Seam Mining, Blacklist, and Slot Sampling

1. **Seam Mining (`specforge/seam_miner.py`):** Parses Python AST across 7 Click modules (`types.py`, `core.py`, `termui.py`, `formatting.py`, `testing.py`, `decorators.py`, `shell_completion.py`) to extract public classes, base classes, line numbers, and public methods, producing `outputs/reports/seams_and_blacklist.json`.
2. **Release Blacklist (`specforge/seam_miner.py`):** Extracts backticked tokens from `CHANGES.md` (above `## Version 8.3.0`), collects `git log --oneline` for `8.5.0..8.5.1` / `origin/main` / `main`, and enforces 8 explicit `banned_features`: `powershell shell completion`, `Argument(help=...)`, `Positional arguments help section`, `custom_version_option`, `_click_default_help`, `Option.get_help_spec`, `click.Path generic path_type`, and `unstyle full CSI grammar`. *Author rationale:* Prevents forging features that already exist in Click `8.5.0` or were added in `8.5.1`/`main`.
3. **Slot Sampling (`specforge/slot_sampler.py`):** With default `--seed 0` (without `--ideate`), `sample_slots()` selects 5 pairwise-disjoint `(subsystem × change_type)` slots from `CANDIDATE_TAXONOMY` and verifies each clears the blacklist.

### 6.2 Summary of the 5 Forged Tasks (`outputs/ledger.jsonl`, `outputs/reports/mutation_deep.json`)

| Task | Slug | Subsystem | Behavior Pattern (`change_type`) | Files Touched | F2P / P2P | Mutation Kill Rate (`G4`) |
|---|---|---|---|---|---|---|
| `task_1` | `duration_param_type` | `click.types` | `new_param_type` | `src/click/types.py`, `src/click/__init__.py` | `26` / `1,991` | `94.7%` (`36/38`) |
| `task_2` | `option_dependencies` | `click.core` | `declarative_validation` | `src/click/core.py` | `24` / `1,991` | `95.5%` (`42/44`) |
| `task_3` | `prompt_max_attempts` | `click.termui` | `bounded_retry_flow` | `src/click/termui.py` | `27` / `1,991` | `94.4%` (`34/36`) |
| `task_4` | `option_help_groups` | `click.formatting` | `help_section_grouping` | `src/click/core.py`, `src/click/formatting.py` | `25` / `1,991` | `100.0%` (`30/30`) |
| `task_5` | `testing_result_json` | `click.testing` | `testing_helper_api` | `src/click/testing.py` | `32` / `1,991` | `100.0%` (`10/10`) |
| **Total** | — | **5 disjoint subsystems** | **5 distinct patterns** | **6 unique files** | **`134` F2P / `1,991` P2P per task** | **`96.2%` (`152/158`)** |

### 6.3 5×5 Orthogonality Matrix (`outputs/reports/matrix.json`)

`specforge/matrix.py` evaluates every `(oracle_i, tests_j)` pair across `i, j ∈ {1..5}` (`25` cells total):
- **Cell definition:** Applies `task_i/solution/solution.patch` to clean Click `8.5.0`, runs `task_j/tests/test_feature.py`, and records `reward`, `f2p_passed / f2p_total`, `symbol_jaccard`, and `file_jaccard`.
- **Observed result (`[Recorded Offline Replay Evidence]`):** `5/5` diagonal cells pass (`reward = 1.0`) and `20/20` off-diagonal cells fail (`reward = 0.0`, `0` F2P passed in every off-diagonal cell). All `20` off-diagonal pairs have `symbol_jaccard = 0.0`. `task_2` and `task_4` share `src/click/core.py` (`file_jaccard = 0.50`) at disjoint symbols (`parse_args` vs `format_options`), so `symbol_jaccard` remains `0.00`.
- **Scope of the claim:** The 5×5 matrix proves **zero cross-task interference** (applying one task's patch never satisfies another task's tests). It does **not** by itself measure conceptual diversity—diversity is enforced by `slot_sampler.py` selecting disjoint `(subsystem × change_type)` pairs. Similarly, `G4` mutation testing (`94.4%`–`100.0%`) measures **test suite strength**, not task variation.

---

## 7. Limitations and Threats to Validity

1. **Single-repository and single-language lock-in:** `seam_miner.py`, `gauntlet.py` (`outside_src` checks `src/click/`), `packager.py`, and `linux_p2p_baseline.json` are coupled to `pallets/click` and Python/`pytest`. Extending to other repositories requires replacing these adapters.
2. **No automated `G0`–`G6` retry loop in `cli.py`:** While `cli.py` auto-repairs `G2c` via `06b`, any `G1`/`G4`/`G5` failure aborts `run_pipeline()` (`return 1`).
3. **`G6` realism is a structural heuristic:** `g6_realism()` explicitly records `"method": "deterministic structural heuristic ... NOT an independent LLM/human judge"`.
4. **Blinded model consistency on `task_5`:** In `cassettes/manifest.jsonl`, `task_5` `08_blind_solver_b` used `gemini-3.5-flash-lite` rather than `gemini-3-flash` (`task_1`–`task_4`).
5. **Live OpenAI generation unverified in this workspace:** Live OpenAI calls were blocked by `429` insufficient credits (`outputs/evidence/model_smoke_test.json`).
6. **Windows CRLF line-ending friction:** Without `.gitattributes` enforcing LF, a Windows git checkout causes `scripts/docker_entrypoint.sh` (`set: pipefail\r`) and step `[3/5]` (`94/94` `BYTE DIFF`) to fail inside the Linux Docker container unless normalized to LF.
7. **Host Harbor CLI absent during our audit:** `harbor==0.25.0` was not installed in this environment, so `harbor lint` and `harbor run` were not re-executed live during this audit (existing `outputs/task_*/logs/harbor_*.log` artifacts were inspected on disk).

---

## 8. Appendices

### Appendix A: Reproduce Offline

**Linux / macOS (Clean-Room Docker, `--network none`):**
```bash
docker build -t specforge .
docker run --rm --network none specforge
```

**Windows PowerShell (when repo is checked out with CRLF, stripping `\r` for the entrypoint and running `verify-submission` + `selftest`):**
```powershell
docker build -t specforge .
docker run --rm --network none --entrypoint /bin/bash specforge -c "tr -d '\r' < /workspace/scripts/docker_entrypoint.sh > /tmp/ep.sh && /bin/bash /tmp/ep.sh"
docker run --rm --network none --entrypoint /bin/bash specforge -c "python3 -m specforge.cli verify-submission --out /workspace/outputs --cassettes /workspace/cassettes --run-selftest"
```

### Appendix B: Metrics Provenance

| Metric | Value | What It Measures | Source File | Command to Reproduce |
|---|---|---|---|---|
| Total F2P tests | `134` (`26+24+27+25+32`) | New feature tests across `task_1`..`task_5` | `outputs/ledger.jsonl` | `python3 -m specforge.cli verify-submission --out ./outputs --cassettes ./cassettes` |
| P2P regression suite | `1,991` per task | Existing Click `8.5.0` tests on Linux `pytest==8.4.1` | `outputs/ledger.jsonl`, `specforge/linux_p2p_baseline.json` | `python3 -m specforge.cli gauntlet outputs/task_1` |
| Requirement mapping | `40/40` (`8` × `5`) | Contract `R1`–`R8` mapped to `>= 1` F2P test | `outputs/reports/requirement_evidence.json` | `python3 -m specforge.cli gauntlet outputs/task_1` (`G3`) |
| Exclusive mutant attributions | `21/40` requirements | Requirements whose removal leaves `>= 1` surviving mutant | `outputs/reports/requirement_evidence.json` | `python3 -m specforge.evidence_chain` |
| Mutation kill rates (`G4`) | `94.4%`–`100.0%` (`152/158` total) | Patch-scoped executable mutants killed by F2P | `outputs/ledger.jsonl`, `outputs/reports/mutation_deep.json` | `python3 -m specforge.cli gauntlet outputs/task_1` |
| Orthogonality matrix | `5/5` diag pass; `20/20` off-diag fail | Cross-task `(oracle_i, tests_j)` interference & `0.00` sym Jaccard | `outputs/reports/matrix.json` | `python3 -m specforge.cli matrix --out ./outputs` |
| Submission compliance checks | `11/11` (`13/13` with `--deep`) | Track 1 package, metadata, gate, cassette, selftest, leakage checks | `specforge/verify_submission.py` | `python3 -m specforge.cli verify-submission --out ./outputs --cassettes ./cassettes` |
| Replayed file parity | `94` files | Replay output vs committed `outputs/` (excluding `.staging`, `__pycache__`) | `scripts/docker_entrypoint.sh` | `docker run --rm --network none specforge` |
| Gate sensitivity / specificity | `16/16` tripped; `0/5` FP | Synthetic defect detection vs real tasks (`selftest`) | `outputs/reports/gate_sensitivity.json` | `python3 -m specforge.cli selftest` |
| Security red-team runs | `20/20` pass (`0` critical exploits) | Verifier anti-tampering variants `E1`–`E9` + controls | `outputs/reports/redteam.json` | `python3 scripts/redteam.py` (requires Docker) |
| Recorded LLM cassettes | `31` entries | SHA-256 prompt-verified recorded calls in `cassettes/` | `cassettes/manifest.jsonl` | `python3 -m specforge.cli verify-submission --out ./outputs --cassettes ./cassettes` |
