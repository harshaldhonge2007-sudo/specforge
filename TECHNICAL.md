# SpecForge — Technical Architecture & Validation Report

**Event:** Innodata AI Hackathon — Track 1 (Coding Task Factory)  
**Target Repository:** `pallets/click` (`BSD-3-Clause`)  
**Pinned Base Tag & Commit:** `8.5.0` → `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`

---

## 1. Motivation: Solving the Four Failure Modes of Coding Benchmarks

Recent audits of software-engineering benchmarks (including OpenAI's SWE-bench Verified audit) show that checking `nop = 0.0` and `oracle = 1.0` is **necessary but far from sufficient**. Naive synthetic tasks routinely suffer from four defects:
1. **Over-strict tests** that assert undocumented helper names or private implementation details.
2. **Underspecified instructions** that omit edge-case precedence or exact error message phrasing.
3. **Weak test suites** where buggy or partial implementations still score `1.0`.
4. **Solution leakage** where the prompt writer sees the reference diff and accidentally mirrors internal structure.

SpecForge eliminates drift structurally through **Contract-First Causal Isolation** followed by a **7-Gate Fairness Gauntlet (`G0`–`G6`)**.

---

## 2. Nine-Stage Pipeline Architecture

```
[01 repo@base] ──► [02 seam_miner] ──► [03 slot_sampler] ──► [04 contract]
                                                                   │
                     ┌─────────────────────────────────────────────┼─────────────────────────────────────────────┐
                     ▼                                             ▼                                             ▼
            [05a solution.patch]                         [05b test_feature.py]                         [06 instruction.md]
          (sees Contract + base src)                     (sees Contract ONLY)                          (sees Contract ONLY)
                     └─────────────────────────────────────────────┼─────────────────────────────────────────────┘
                                                                   ▼
                                                     [07 Harbor v0.25 packager]
                                                                   │
                                                                   ▼
                                               [08 Gauntlet G0–G6 ⇄ Typed Repair Loop]
                                                                   │
                                                                   ▼
                                                [09 5×5 Orthogonality Matrix & Ledger]
```

### Key Architectural Guarantees
1. **Upstream Exclusion (`seam_miner.py`)**: Parses Click's Python AST across 7 modules (`types`, `core`, `termui`, `formatting`, `testing`, `decorators`, `shell_completion`) AND mines both `CHANGES.md` (`<= 8.5.0`) and `git log 8.5.0..8.5.1` so upstream features (PowerShell completion, `Argument(help=)`, `custom_version_option`, `_click_default_help`, `Option.get_help_spec`, generic `Path`) are strictly blacklisted.
2. **Causal Stage Isolation (`prompts.py`, `cli.py`)**: Once Stage 04 emits `contract.json` (`public_names`, `R1`–`R8`, `edge_cases`, `error_messages`), Stages `05a_solution`, `05b_tests`, and `06_instruction` execute in isolated contexts. Stage `06_instruction` has **zero visibility** into `solution.patch` or `test_feature.py`.
3. **Anti-Tampering Harbor v0.25 Sandbox (`packager.py`)**:
   - Most Harbor tasks run in `shared` verifier mode where an evaluated agent can modify `/app/tests` or `pytest`.
   - SpecForge configures `artifacts = ["/app/src"]`, `verifier.environment_mode = "separate"`, `[verifier.environment] network_mode = "no-network"`, and `[agent] user = "agent"`. Harbor extracts only `/app/src` via a sanitized tar filter into a pristine, network-disabled verifier container with untouched Click 8.5.0 regression tests, passing `harbor lint` with **zero warnings (`exit 0`)**.
   - Every F2P test imports `click` *inside* the test function body so `nop` never aborts pytest collection, and an in-process pytest hook (`_sf_report.py`) records exact `TestReport.nodeid` outcomes immune to terminal line wrapping.

---

## 3. Seven-Gate Fairness Gauntlet & Real Repair Ledger

| Gate | Check | Threshold / Criterion | Measured Result Across 5 Tasks |
| :--- | :--- | :--- | :--- |
| **G0** | Static Integrity & Upstream Exclusion | Clean `git apply`, 0 test files in patch, 0 network imports (`socket`/`urllib`/`http`/`requests`), clears blacklist, `harbor lint == 0` | **5 / 5 PASS** |
| **G1** | Baseline & 3× Oracle Determinism | `nop = 0.0` (0 F2P pass, 1,990/1,990 P2P pass); `oracle = 1.0` across 3 independent trials (local + Harbor Docker) | **5 / 5 PASS** (20/20 Docker runs) |
| **G2** | Hidden-Name & Error-Phrase Check | AST scan verifying every new Click identifier & contract error phrase tested in `test_feature.py` appears verbatim in `instruction.md` | **5 / 5 PASS** (`hidden = []`) |
| **G3** | Bidirectional Traceability | Every `Rk` in `contract.json` maps to `>= 1` F2P test, and every `test_*` function cites valid `Rk` tag(s) | **5 / 5 PASS** (40 reqs ↔ 134 F2P cases) |
| **G4** | Patch-Scoped Mutation Adequacy | AST/operator mutator over executable added lines (excluding docstrings & `TYPE_CHECKING`) | **5 / 5 PASS** (`90.5%`–`100.0%`, 57/60 killed) |
| **G5** | Dual-Model Blind Solver Audit | Two independent models solve from `instruction.md` alone in isolated `/tmp` sandboxes; shared failures flagged as `spec_gap` | **5 / 5 PASS** (9/10 blind runs = `1.00`) |
| **G6** | Maintainer Realism Rubric | 5 dimensions (API idiomaticity, clarity, scope, non-triviality, distinctiveness) each `>= 4/5` | **5 / 5 PASS** (`5.0 / 5.0`) |

### Authentic Failures Caught & Repaired Automatically (Zero Hand Edits)
1. **Harbor Container Environment Calibration (`task_1`)**: Initial Docker run revealed `ParamType.to_info_dict()` strips the `ParamType` suffix (`"Duration"`, not `"ParamType"`) and Click's `test_echo_via_pager` P2P suite requires `less` in `python:3.12-slim`. Fixed in `packager.py` Dockerfile template and `task_1` contract.
2. **P2P Snapshot Regression Caught by Gate G1 (`task_2`, `task_4`)**: Attempt-1 serialized empty `requires`/`conflicts_with` lists and `help_group: None` unconditionally in `Option.to_info_dict()`, which broke 6 exact-dict assertions in Click's existing `tests/test_info_dict.py`. Attempt-2 repaired R8 to emit optional metadata keys only when set (matching Click's `deprecated` convention), restoring `1,990 / 1,990` P2P passes.
3. **Strict `filterwarnings = ["error"]` Enforcement (`task_5`)**: Attempt-1's `latin-1` charset test called `click.get_binary_stream("stdout")`, triggering a Click 8.5.0 `DeprecationWarning` promoted to an error. Repaired on Attempt-2 to write raw bytes via `sys.stdout.buffer.write`.
4. **Discriminative Blind-Solver Signal (`task_1`)**: On `task_1`, Blind Solver B (`gemini-3-flash`) achieved `1.00` (`26/26` F2P), whereas lightweight Blind Solver A (`gemini-3.5-flash-lite`) split strictly on whitespace (`value.split()`), failing contiguous `"1h30m"` inputs — confirming non-trivial task difficulty (`solver_error`, not `spec_gap`).

---

## 4. Cross-Task Orthogonality (`5 × 5` Matrix)

Every task's reference `solution.patch` was evaluated against every task's test suite (`25` full pytest runs):
- **Diagonal (`task_i` patch × `task_i` tests)**: **5 / 5 PASS (`reward = 1.000`)**
- **Off-Diagonal (`task_i` patch × `task_j` tests, `i != j`)**: **20 / 20 FAIL (`reward = 0.000`, `0` F2P passed)**
- **Pairwise AST Symbol Jaccard Overlap (`i != j`)**: **`0.00`** across all 20 off-diagonal pairs (`task_2` and `task_4` both touch `src/click/core.py` at completely disjoint methods — `parse_args` vs `format_options` — yielding `0.00` symbol Jaccard and `0.00` cross-test pass).

---

## 5. Complete Declaration of Models & Tools

Per Track 1 rules, every model and tool used in generation, auditing, packaging, and verification is declared below:

### Models
- **Stage 04–06 Generation & Repair Loop:** `gemini-4-carbon` (isolated `stage-forge` subagents with causal stage separation; recorded in `cassettes/task_1..task_5/04_contract.json`, `05a_solution.json`, `05b_tests.json`, `06_instruction.json`)
- **Gate G5 Blind Solver A:** `gemini-3.5-flash-lite` (isolated `/tmp` clean checkouts seeing only `instruction.md` + Click `8.5.0`; recorded in `08_blind_solver_a.json`)
- **Gate G5 Blind Solver B:** `gemini-3-flash` (isolated `/tmp` clean checkouts seeing only `instruction.md` + Click `8.5.0`; recorded in `08_blind_solver_b.json`)
- **Live CLI Provider Support:** OpenAI `gpt-4.1` (or any OpenAI-compatible model via `OPENAI_API_KEY` / `OPENAI_BASE_URL` in `specforge/llm.py`)

### Tools & Runtime Versions
- **Harbor:** `harbor==0.25.0` (`harbor lint`, `harbor run -a nop`, `harbor run -a oracle -k 3`)
- **Container Runtime:** Docker Engine `29.6.1` (`python:3.12-slim` task images)
- **Python & Test Runner:** Host Python `3.13.7`, Container Python `3.12`, `pytest==8.4.1`
- **VCS:** `git` (archiving & unified diff verification against `pallets/click` `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`)
