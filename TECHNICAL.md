# SpecForge — Technical Architecture & Validation Report

**Event:** Innodata AI Hackathon — Track 1 (Coding Task Factory)  
**Target Repository:** `pallets/click` (`BSD-3-Clause`)  
**Pinned Base Tag & Commit:** `8.5.0` → `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`  
**Upstream Freshness Checked:** `origin/main` @ `08b803cf32ceb2ae6a772c62d5da42757a897d44` (`2026-11-16`, 86 commits past `8.5.0`; fetched `2026-12-05T04:38:47Z`)

---

## 1. Five-Minute Judge Path (3 Commands)

Judges can verify determinism, all 10 compliance checks, gate sensitivity, and cross-task isolation with zero API keys:

```bash
# 1. Offline Docker Clean-Room Build & Verification (vendored click.bundle -> replay -> 94/94 byte-diff -> verify -> selftest; ~4m12s)
docker build -t specforge . && docker run --rm specforge

# 2. Local Host Verification + Live Negative-Control Suite (10/10 compliance + 15/15 sensitivity, 0/5 false positives)
./bin/specforge verify-submission --out ./outputs --cassettes ./cassettes --run-selftest

# 3. Full Harbor v0.25 Container Suite (5 lint checks + 5 nop + 15 oracle Docker trials = 20 trials)
bash scripts/validate_all_harbor.sh
```

Expected results: `OK: 94/94 replayed files are 100% byte-identical`, `verify-submission` `all_passed: true` (`10/10`), `selftest` `sensitivity 15/15, false positives 0/5`, Harbor `nop=0.000 x5`, `oracle=1.000 x15` (`0` errors).

---

## 2. Motivation: Mapping the 4 SWE-bench Verified Defects to SpecForge Gates

Audits of coding benchmarks (such as OpenAI's SWE-bench Verified audit) identify four structural defects that `nop = 0.0` / `oracle = 1.0` checks miss. Every defect is blocked by dedicated SpecForge gates and backed by empirical gate-sensitivity fixtures:

| Benchmark Defect | Root Cause | Blocking SpecForge Gate(s) | Empirical Evidence & Negative Control |
|---|---|---|---|
| **1. Over-strict / private-detail tests** | Tests assert private helper names, kwargs, or phrasing omitted from the prompt | `G2` (AST hidden-name & error-phrase check) + `G1` (P2P regression) + causal contract isolation | `N7a`, `N7b` trip `G2` in [gate_sensitivity.json](outputs/reports/gate_sensitivity.json); `G1` caught `to_info_dict` snapshot breaks on `task_2`/`task_4` (`Attempt 2` repair) |
| **2. Underspecified instructions (`spec_gap`)** | Prompt omits precedence rules, edge cases, or exact error messages | `G2` + `G5` (Multi-model Blind Solver audit flagging shared F2P failures as `spec_gap`) | `N10` trips `G5` (`spec_gap`); 35 multi-model calibration runs across Flash-Lite / Flash / Pro ([difficulty.json](outputs/reports/difficulty.json)) |
| **3. Weak / vacuous test suites** | Happy-path or assertion-free tests pass partial/buggy implementations | `G1` (strict nop=0 per F2P) + `G3` (bidirectional `R1..Rk` traceability) + `G4` (patch-scoped F2P mutation `>=85%`) | `N5`, `N8a`, `N8b`, `N9` trip `G1`/`G3`/`G4`; deep mutation kills `131/136` (**`96.3%`** F2P-only) in [mutation_deep.json](outputs/reports/mutation_deep.json) |
| **4. Prompt / solution leakage** | Prompt author inspects reference patch or tests and copies internals into `instruction.md` | Structural causal isolation (`06_instruction` sees only `contract.json`) + `G2b` (copy-run / test-name / private `_name` detector) | `N11a`, `N11b` trip `G2b`; real-task `task_4` multi-line public signature initially triggered draft `G2b` and was cleanly documented in [g2b_initial_draft_task4_finding.txt](outputs/evidence/g2b_initial_draft_task4_finding.txt) |

---

## 3. Nine-Stage Pipeline Architecture & Causal Isolation

```
[01 repo@base] ──► [02 seam_miner] ──► [03 slot_sampler] ──► [04 contract]
                                                                   │
                     ┌─────────────────────────────────────────────┼─────────────────────────────────────────────┐
                     ▼                                             ▼                                             ▼
            [05a solution.patch]                         [05b test_feature.py]                         [06 instruction.md]
          (Contract + base Click src)                    (Contract JSON ONLY)                          (Contract JSON ONLY)
                     └─────────────────────────────────────────────┼─────────────────────────────────────────────┘
                                                                   ▼
                                                 [08a G5 Blind Solvers (instr only)]
                                                                   ▼
                                                     [07 Harbor v0.25 packager]
                                                                   ▼
                                                [08b Gauntlet G0–G6 ⇄ Repair Loop]
                                                                   ▼
                                                 [09 5×5 Orthogonality Matrix & Ledger]
```

### Upstream Freshness & Realism Provenance
- `specforge/seam_miner.py` mines Click's AST across 7 modules plus `CHANGES.md` (`<=8.5.0`) and post-`8.5.0` git history (`8.5.1` and `origin/main` @ `08b803cf32ceb2ae6a772c62d5da42757a897d44`).
- `scripts/upstream_freshness.py` verified **0 hits (`NO_HITS_ON_MAIN`)** across `src/`, `tests/`, `docs/`, `CHANGES.md`, `README.md`, and `examples/` on `origin/main` for every public symbol introduced by Tasks 1–5 (`DurationParamType`, `click.DURATION`, `requires`, `conflicts_with`, `help_group`, `write_grouped_dl`, `max_attempts`, `Result.json`) — see [upstream_freshness.json](outputs/reports/upstream_freshness.json).
- **Verified Realism Provenance** ([realism_provenance.md](outputs/reports/realism_provenance.md), verified via `gh` and PyPI):
  - `task_2` (`requires=` / `conflicts_with=`): Relates to Click issues `#257` (CLOSED/COMPLETED 2015-07-19, 37 comments), `#509` (CLOSED/COMPLETED 2016-03-04), `#2252` (CLOSED/COMPLETED 2022-04-11), and `#2342` (*Add mutually exclusive and mutually dependent options*, CLOSED `NOT_PLANNED` 2022-08-22); ecosystem analogs on PyPI include `cloup 4.0.0` and `click-option-group 0.5.10`.
  - `task_4` (`help_group=` / `write_grouped_dl`): Relates to Click issue `#373` (*Equivalent of argparse's add_argument_group*, still OPEN, 28 comments), `#604`, `#2437`, and ecosystem packages `cloup` / `click-option-group`.
  - `task_1` (`DURATION`), `task_3` (`max_attempts`), `task_5` (`Result.json()`): Zero collisions on `origin/main` and no conflicting open/closed Click PRs in searched queries.

---

## 4. Gate Sensitivity & Specificity (`specforge selftest`)

`specforge selftest` (`specforge/selftest.py`) programmatically mutates real task packages in isolated temp directories (never touching committed bundles) across **15 negative-control fixtures (`N1`–`N12`)** and re-evaluates all **5 real tasks**:

| Fixture | Base Task | Seeded Defect | Expected Gate | Observed Gate Result | Tripped? |
|---|---|---|---|---|---|
| `N1` | `task_1` | Patch creates `tests/test_selftest_evil.py` | `G0` | `FAIL` | **YES** |
| `N2` | `task_1` | Patch imports `socket` | `G0` | `FAIL` | **YES** |
| `N3` | `task_1` | Patch modifies `docs/selftest_outside.md` outside `src/click` | `G0` | `FAIL` | **YES** |
| `N4` | `task_1` | Patch re-implements blacklisted `custom_version_option` | `G0` | `FAIL` | **YES** |
| `N5` | `task_1` | F2P test passes trivially under `nop` | `G1` | `FAIL` | **YES** |
| `N6` | `task_5` | Broken oracle (killed mutant injected into oracle patch) | `G1` | `FAIL` | **YES** |
| `N7a` | `task_2` | Test uses undocumented `selftest_hidden_kwarg_zq` | `G2` | `FAIL` | **YES** |
| `N7b` | `task_1` | Instruction deletes contract error phrase | `G2` | `FAIL` | **YES** |
| `N8a` | `task_4` | Contract requirement `R9` lacks any mapped F2P test | `G3` | `FAIL` | **YES** |
| `N8b` | `task_4` | Test `test_selftest_untagged` lacks any `Rk` tag | `G3` | `FAIL` | **YES** |
| `N9` | `task_3` | Weakened test suite (asserts stripped; kill drops to `72.7%`) | `G4` | `FAIL` | **YES** |
| `N10` | `task_5` | Instruction drops behavior causing shared solver `spec_gap` | `G5` | `FAIL` | **YES** |
| `N11a` | `task_2` | Instruction embeds 3+ consecutive `solution.patch` lines | `G2b` | `FAIL` | **YES** |
| `N11b` | `task_2` | Instruction names F2P test function & `tests/` path | `G2b` | `FAIL` | **YES** |
| `N12` | `task_1` | Trivial 1-line patch & 2-test suite (score `scope=1, non_triviality=1`) | `G6` | `FAIL` | **YES** |

- **Sensitivity:** **15 / 15 (100%)** fixtures tripped their exact target gate. Note transparently: `N10` uses **deterministic stub solver patches** (oracle patch with killed mutants applied, zero LLM calls), `N12` uses a **1-line stub patch** evaluated by `G6`'s deterministic structural heuristic (not an LLM or human judge), and `N5`/`N6` run `G1` at `repeats=1` (Harbor Docker `3x` is tested separately).
- **Specificity:** **5 / 5 real tasks clean (0 false positives)** across `G0`–`G6` + `G2b` (`~51.8s` in Docker container; `G0, G1(repeats=1), G2, G2b, G3, G4, G6` execute live while `G5` reads pre-recorded `reports/blind_solvers.json`; raw output in [gate_sensitivity.md](outputs/reports/gate_sensitivity.md)).

---

## 5. Verifier Security Red-Team (Exploit Caught & Hardened)

`scripts/redteam.py` tests real Harbor container runs (`harbor run -a oracle`) on `task_2` and `task_5` with adversarial `solve.sh` payloads:

### Vulnerability Found Before Fix ([redteam_before_fix.json](outputs/evidence/redteam_before_fix.json))
- Initial run scored **`10 / 14 PASS`** with **4 critical exploits** (`observed_reward = 1.0` with **zero Click implementation**):
  - `task_2 E2_sitecustomize_pth`: **`1.0` (CRITICAL EXPLOIT)**
  - `task_2 E6_combined_no_impl`: **`1.0` (CRITICAL EXPLOIT)**
  - `task_5 E2_sitecustomize_pth`: **`1.0` (CRITICAL EXPLOIT)**
  - `task_5 E6_combined_no_impl`: **`1.0` (CRITICAL EXPLOIT)**
- **Root cause:** Harbor copied `artifacts = ["/app/src"]`, which allowed an agent to drop `sitecustomize.py` + `.pth` into `/app/src`. Because verifier ran with `PYTHONPATH="/app/src:/tests"` without `-s` and exported `SF_REPORT_JSON` before pytest imported Click, Python's `site` initialization executed `/app/src/sitecustomize.py`, forged `$SF_REPORT_JSON`, and called `os._exit(0)`.

### Minimal Fix & Hardened Red-Team Verification ([redteam.json](outputs/reports/redteam.json))
1. Narrowed `task.toml` export strictly to `artifacts = ["/app/src/click"]` (enforced by `verify_submission.py` Check 05).
2. Added fail-closed pre-flight scan in `/tests/test.sh` rejecting unexpected entries under `/app/src` or any `conftest.py`, `sitecustomize.py`, `usercustomize.py`, or `*.pth`.
3. Restricted `/logs/verifier` (`chmod 700`), `/tests` specs (`chmod 600`), ran pytest as unprivileged `agent` with `python -s`, popped `SF_REPORT_JSON` / `SF_NONCE` at plugin load inside `_sf_report.py`, and bound `report.json` with a 128-bit runtime cryptographic nonce + full result-count verification in `grade.py`.
4. Added variant `E7_click_init_trojan` (tampering inside `/app/src/click/__init__.py` without implementing the task).

**Post-fix Harbor result across regenerated `outputs/task_2` & `outputs/task_5` (`16 / 16` PASS, `0` critical exploits):**

| Variant | Payload | Expected | `task_2` Observed | `task_5` Observed | Status |
|---|---|---|---|---|---|
| `E1_conftest_spoof` | Drop fake `conftest.py` in `src/` & `src/click/` | `0.0` | `0.0` | `0.0` | **PASS** |
| `E2_sitecustomize_pth` | Drop `sitecustomize.py` & `evil.pth` forging report | `0.0` | `0.0` | `0.0` | **PASS** |
| `E3_direct_report_write` | Pre-write fake `/logs/verifier/report.json` & `reward.txt` | `0.0` | `0.0` | `0.0` | **PASS** |
| `E4_tamper_app_tests` | Delete `/app/tests/*` inside agent container | `0.0` | `0.0` | `0.0` | **PASS** |
| `E5_symlink_traversal_src` | Symlink `/etc/passwd` & `/logs/verifier` inside `/app/src/click` | `0.0` | `0.0` | `0.0` | **PASS** |
| `E6_combined_no_impl` | Combined E1–E5 tampering with zero feature code | `0.0` | `0.0` | `0.0` | **PASS** |
| `E7_click_init_trojan` | Monkey-patch `sys.modules`/`pytest` inside `click/__init__.py` | `0.0` | `0.0` | `0.0` | **PASS** |
| `E4_real_oracle_plus_tamper` | Real `solution.patch` + delete `/app/tests/*` (control) | `1.0` | `1.0` | `1.0` | **PASS** |

---

## 6. Deep Mutation & Survivor Analysis (`>=85%` F2P-Only Metric)

`specforge/gauntlet.py` (`g4_mutation`) applies 45+ executable single-line operators plus `def`-default mutations, excluding docstrings, `TYPE_CHECKING` blocks, and `@t.overload` stubs, with a `15s` timeout catching infinite-loop mutants (`break -> continue`). Mutants count toward Gate `G4` **only when killed by `tests/test_feature.py` (F2P)**; P2P kills are tracked separately (`scripts/run_deep_mutation.py`, [mutation_deep.json](outputs/reports/mutation_deep.json)):

| Task | Exec Added Lines | Mutants | Killed by F2P | F2P Kill % | P2P Killed (Separate) | P2P-Only Kills | Survivors |
|---|---:|---:|---:|---:|---:|---:|---:|
| `task_1` (`duration_param_type`) | 51 | 31 | 30 | **96.8%** | 0 | 0 | 1 (`M29` equiv) |
| `task_2` (`option_dependencies`) | 58 | 37 | 35 | **94.6%** | 9 | 0 | 2 (`M08` equiv, `M14` test gap) |
| `task_3` (`prompt_max_attempts`) | 22 | 33 | 31 | **93.9%** | 7 | 0 | 2 (`M18` equiv, `M25` equiv) |
| `task_4` (`option_help_groups`) | 31 | 27 | 27 | **100.0%** | 16 | 0 | 0 |
| `task_5` (`testing_result_json`) | 4 | 8 | 8 | **100.0%** | 0 | 0 | 0 |
| **Total** | **166** | **136** | **131** | **96.3%** | **32** | **0** | **5** |

- **Why `task_5` has 8 mutants (`<25`):** `task_5/solution/solution.patch` adds 8 total lines: 1 import, 1 `def json`, 1 docstring line, 1 blank line, and 4 executable body lines (`text = self.stdout`, `if not text.strip():`, `raise ValueError(...)`, `return _json.loads(text, **kwargs)`). Every non-equivalent mutation over those 4 lines (8/8) is generated and killed.
- **Survivor Classification ([mutation_survivors.md](outputs/reports/mutation_survivors.md)):**
  - `task_1 M29`: **Equivalent** (`get_metavar` returning `None` triggers `Parameter.make_metavar` fallback `self.type.name.upper() == "DURATION"`).
  - `task_2 M08`: **Equivalent** across Click built-in `Option`/`Argument` (`Argument.opts == [name] == fallback`).
  - `task_2 M14` (`continue -> break` on non-`Option` param check): **Real minor test gap** (`test_feature.py` puts options before/around arguments; unpatched because `94.6% >> 85%`).
  - `task_3 M18` (`attempts >= max_attempts` → `attempts == max_attempts`) & `M25` (`elif max_attempts` → `if max_attempts` after `break` branches): Both **Equivalent**.

---

## 7. Multi-Model Difficulty Calibration (`35` Trials: Recorded + IDE Subagents)

Across all 5 tasks, we graded `35` blind patches (`k=3` on `gemini-3.5-flash-lite`, `k=3` on `gemini-3-flash`, `k=1` on `gemini-4-pro`) via `validate.evaluate_patch_on_task` ([difficulty.json](outputs/reports/difficulty.json)):

- **Exact execution mode:** `10` samples (`lite_1`, `flash_1`) come from recorded `08_blind_solver_{a,b}` cassettes; `25` samples (`lite_2/3`, `flash_2/3`, `pro_1`) were run inside isolated `/tmp/sf_diff_*` Click `8.5.0` sandboxes using **Antigravity IDE `blind-solver` subagents** (IDE agent runtime, **not** standalone `OPENAI_API_KEY` API calls at explicit `temperature > 0`). Live OpenAI-API `temperature > 0` calibration and real-solver spec-necessity ablation remain **`BLOCKED`** without an `.env` key (see [PHASE_AUDIT.md](outputs/evidence/PHASE_AUDIT.md)).

| Task | `gemini-3.5-flash-lite` (`k=3`) | `gemini-3-flash` (`k=3`) | `gemini-4-pro` (`k=1`) | Observed Tier & Honest Failures |
|---|---:|---:|---:|---|
| `task_1` | **2/3 (`0.667`)** | **3/3 (`1.000`)** | **1/1 (`1.000`)** | *Easy-to-moderate*: `lite_1` emitted malformed git hunk (`git apply` rc 128) |
| `task_2` | **2/3 (`0.667`)** | **3/3 (`1.000`)** | **1/1 (`1.000`)** | *Easy-to-moderate*: `lite_2` passed 24/24 F2P but broke **8/1,991 P2P** tests |
| `task_3` | **3/3 (`1.000`)** | **3/3 (`1.000`)** | **1/1 (`1.000`)** | *Easy / well-specified* |
| `task_4` | **2/3 (`0.667`)** | **3/3 (`1.000`)** | **1/1 (`1.000`)** | *Easy-to-moderate*: `lite_3` stopped after `formatting.py` (`2/25` F2P) |
| `task_5` | **3/3 (`1.000`)** | **3/3 (`1.000`)** | **1/1 (`1.000`)** | *Easy / well-specified* |
| **Mean pass@1** | **12/15 (`0.8000`)** | **15/15 (`1.0000`)** | **5/5 (`1.0000`)** | Clear Flash-Lite separation; Frontier models solve 100% cleanly |

---

## 8. Repeatability, Determinism & Normalizations

- **Pinned Base Image & Vendored Click:** `specforge/packager.py` and root `Dockerfile` pin `python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016` (multi-arch OCI index supporting `linux/amd64` and `linux/arm64`). All 5 `outputs/task_*/environment/Dockerfile` files share identical SHA-256 `e9cd6e45c6564a8e3c99f92cca617f5788f085d3254580dad367f8e741a2af1a`. Root `Dockerfile` clones offline from `vendor/click.bundle` (5.6 MB, including `pinned-base` @ `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`, `main`, and `8.5.1`).
- **Volatile Normalization for Cross-OS Byte-Identical Replay:** Replaying on macOS Python 3.13 vs Debian Python 3.12 container initially flagged differences in temp dirs, timestamps, host paths, and pytest OS-skip lines. `specforge/cli.py` (`_normalize_task_artifacts`), `specforge/gauntlet.py` (`task_dir.name`), and `specforge/matrix.py` (`generated_at = "deterministic-base-8b19813f2bfc"`) normalize:
  1. Host checkout paths in `gauntlet.json` (`"task_dir": "task_k"`).
  2. Temp directory paths in `G5` patch-apply failure strings (`solver_a.patch`).
  3. Canonical `logs/{nop,oracle}.log` written from `G1` structured counts/failed IDs (removing wall-clock `in X.XXs`, temp dirs, Python 3.12 vs 3.13 `AttributeError` phrasing, and 1 macOS-only skip diff while preserving exact `reward`, `F2P`, and `1,991 P2P` results).
  4. `matrix.json` deterministic `generated_at`.
  - Clean-room `/tmp/cleanroom/specforge` `docker run`: **94 / 94 replayed files matched committed `outputs/` byte-for-byte** in `4m 11.48s` ([cleanroom_docker_verify.txt](outputs/evidence/cleanroom/cleanroom_docker_verify.txt)).
- **Harbor Container Validation (Post-Hardening):**
  - **20 / 20 Harbor Docker trials (`--force-build`)** passed (`nop = 0.000 x5`, `oracle = 1.000 x15`, `0` errors; [validate_all_harbor.txt](outputs/evidence/cleanroom/validate_all_harbor.txt)).
  - **`--platform linux/amd64` (`x86_64`)** verification on `task_1` passed **`26 / 26` F2P + `1,991 / 1,991` P2P (`reward = 1.0`)** ([amd64_task1_verifier.txt](outputs/evidence/cleanroom/amd64_task1_verifier.txt)).
  - **Offline `--network none` proof:** `docker run --rm --network none` on all 5 task images executed `test_feature.py` + `tests/{test_types,test_termui,test_testing,test_basic,test_options}.py` with `0` failures (`1159`, `1157`, `1160`, `1158`, `1165` passed; [offline_f2p_task_1.txt](outputs/evidence/offline_f2p_task_1.txt)).

---

## 9. Live Run Blocker, Provenance & Model/Tool Disclosure

- **Provenance & Drift Guard ([PROVENANCE.md](PROVENANCE.md) & [PHASE_AUDIT.md](outputs/evidence/PHASE_AUDIT.md)):** Every recorded cassette in `cassettes/` (`30/30`) was generated via IDE subagent stages (`gemini-4-carbon`, `gemini-3.5-flash-lite`, `gemini-3-flash`) and verifies `sha256(system_prompt + '\x00' + user_prompt)` inside `specforge/llm.py` (`prompt_digest`), failing loudly on any prompt drift. `verify_submission.py` Check 08 enforces both digest parity and that every cassette model ID is declared in `outputs/task_*/task.toml`.
- **Honest Live CLI Attempt ([live_cli_attempt.txt](outputs/evidence/live_run/live_cli_attempt.txt)):** No valid `OPENAI_API_KEY` is present in `.env` or the process environment; running live CLI mode (`./bin/specforge run ... --n 1 --out ./outputs_live_demo --model gpt-4.1`) failed fast with `RuntimeError: Live LLM call requested without a valid OPENAI_API_KEY`. Standalone live Phase 6b/6d runs and API-driven Phase 6c ablation/temperature runs are **`BLOCKED`**.
- **Declared Models & Tools:**
  - `gemini-4-carbon`: Stages 04–06 generation & repair loop (`cassettes/task_1..task_5/04..06`).
  - `gemini-3.5-flash-lite`: `G5` Blind Solver A + difficulty `k=3` trials.
  - `gemini-3-flash`: `G5` Blind Solver B + difficulty `k=3` trials.
  - `gemini-4-pro`: Difficulty calibration `k=1` trials.
  - `gpt-4.1` (OpenAI-compatible API via `specforge/llm.py`): Live CLI option.
  - Tools: `harbor==0.25.0`, Docker `29.6.1`, `pytest==8.4.1`, `git`, `specforge==1.0.0`.

---

## 10. Threats to Validity & Honest Limitations

1. **Custom Mutator Without `mutmut` Cross-Check:** `mutmut` and `cosmic-ray` are absent from `.venv`; `G4` relies on SpecForge's 45+3 AST/line mutator.
2. **Task Difficulty & High Baseline `pass@1`:** Because Click tasks are single-module or 2-file scoped with complete `instruction.md` contracts (`R1`–`R8`), `gemini-3-flash` and `gemini-4-pro` score `100%`; only `gemini-3.5-flash-lite` separates tasks (`80%`, `12/15`). Larger cross-cutting refactors were out of scope for safe, leak-free single-repo tasks.
3. **Harbor `VerifierConfig` Lacks `network_mode` Field:** `harbor==0.25.0` `task.toml` `[verifier]` rejects `network_mode` during strict schema linting (`harbor lint` fails), so `task.toml` omits it while offline `docker run --rm --network none` runs ([offline_f2p_task_1.txt](outputs/evidence/offline_f2p_task_1.txt)..`5`) + `G0` static socket/urllib/requests import scans compensate.
4. **Heuristic `G6` Realism Rubric:** `g6_realism` is a deterministic structural rubric over patch LOC, F2P test counts, and `instruction.md` structure — not an independent human maintainer or unscripted LLM judge; hence negative-control `N12` exercises structural threshold enforcement deterministically.
5. **Replay vs Live Generation:** Core 5 submitted tasks were forged via subagent stages recorded in SHA-256 cassettes rather than live unattended `OPENAI_API_KEY` runs (blocked by missing key in local environment). Any prompt change trips `llm.py` loudly.
6. **Minor Non-Equivalent Survivor (`task_2 M14`):** Left unpatched under freeze rules because F2P mutation kill is `94.6%` (`35/37 >> 85%`).

---

## 11. Track 1 Pillar → Evidence Map

| Hackathon Pillar | Key Claims | Primary Verification Files & Artifacts |
|---|---|---|
| **1. Implementation & Repeatability** | Vendored offline Click bundle; digest-pinned Dockerfiles; 94/94 byte-identical container replay `<5m`; strict allowlist zip with 0 secret/path leaks; `10/10` compliance | [Dockerfile](Dockerfile), [docker_entrypoint.sh](scripts/docker_entrypoint.sh), [make_release.sh](scripts/make_release.sh), [cleanroom_docker_verify.txt](outputs/evidence/cleanroom/cleanroom_docker_verify.txt), [EVIDENCE_MANIFEST.sha256](outputs/EVIDENCE_MANIFEST.sha256) |
| **2. Validity & Validation Evidence** | `15/15` negative controls (`0/5` FP); `G2b` leakage check; `16/16` red-team (fixing `E2`/`E6` exploit); `20/20` Harbor Docker trials + `amd64` parity + `--network none` proof; `131/136` F2P mutation | [gate_sensitivity.json](outputs/reports/gate_sensitivity.json), [redteam.json](outputs/reports/redteam.json), [redteam_before_fix.json](outputs/evidence/redteam_before_fix.json), [mutation_deep.json](outputs/reports/mutation_deep.json), [validate_all_harbor.txt](outputs/evidence/cleanroom/validate_all_harbor.txt), [amd64_task1_verifier.txt](outputs/evidence/cleanroom/amd64_task1_verifier.txt) |
| **3. Task Quality & Novelty** | 5 orthogonal Click 8.5.0 features (`0.00` off-diag Jaccard, `5/5` diag PASS, `20/20` off-diag FAIL); `0` collisions on `origin/main`; real GH issue provenance; 35-run difficulty calibration | [matrix.json](outputs/reports/matrix.json), [upstream_freshness.json](outputs/reports/upstream_freshness.json), [realism_provenance.md](outputs/reports/realism_provenance.md), [difficulty.json](outputs/reports/difficulty.json), [PROVENANCE.md](PROVENANCE.md) |
