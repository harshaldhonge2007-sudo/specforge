# SpecForge Provenance & Isolation Audit

This document records the exact provenance, prompt SHA-256 verification, and causal isolation boundaries for every LLM artifact in `cassettes/`.

## 1. Stage Isolation Architecture

| Stage | Cassette Name | What the Model Could See | Enforced Isolation Boundary |
|---|---|---|---|
| `04_contract` | `04_contract.json` | Sampled slot descriptor, Click 8.5.0 AST class/method map (`seam_miner`), upstream blacklist | No solution, no tests, no instruction exists yet |
| `05a_solution` | `05a_solution.json` | `contract.json` + target `src/click/*.py` base excerpts (220 lines) | Zero visibility into `test_feature.py` or `instruction.md`; patch scoped strictly to `src/click/` |
| `05b_tests` | `05b_tests.json` | `contract.json` ONLY | Separate `stage-forge` read-only subagent with zero access to `solution.patch` or disk task bundles |
| `06_instruction` | `06_instruction.json` | `contract.json` ONLY | Separate `stage-forge` read-only subagent with zero visibility into `solution.patch` or `test_feature.py` |
| `08_blind_solver_a` | `08_blind_solver_a.json` | `instruction.md` + clean `/tmp/sf_blind_task_*` Click 8.5.0 checkout | Isolated `blind-solver` sandbox under `/tmp/`; forbidden from reading repo `outputs/`, `cassettes/`, `tests/test_feature.py` |
| `08_blind_solver_b` | `08_blind_solver_b.json` | `instruction.md` + clean `/tmp/sf_blind_task_*` Click 8.5.0 checkout | Independent stronger model (`gemini-3-flash`) in separate `/tmp/` checkout |

## 2. Replay Prompt-Digest Verification

- `specforge/llm.py` (`CassetteClient.complete(..., replay=True)`) recomputes `sha256(system_prompt + '\x00' + user_prompt)` on every stage during `--replay` and raises `RuntimeError` immediately if any prompt differs from `recorded['prompt_sha256']`.
- Verified empirically: all 30/30 cassettes match their live-computed stage prompt SHA-256 digests (`True` on `task_1..task_5` × 6 stages), and mutated prompts fail loudly with `Replay prompt drift detected`.

## 3. Model ID Audit (`cassettes/manifest.jsonl` vs `task.toml` vs `TECHNICAL.md`)

- Models in `cassettes/manifest.jsonl`: `gemini-4-carbon` (stages 04–06), `gemini-3.5-flash-lite` (G5 Blind Solver A), `gemini-3-flash` (G5 Blind Solver B).
- `TECHNICAL.md` declares all three (`gemini-4-carbon`, `gemini-3.5-flash-lite`, `gemini-3-flash`) plus optional live OpenAI `gpt-4.1` support.
- **Post-Phase-7 `task.toml` Resolution:** During Phase 7's single package-change window, `specforge/cli.py` was updated to collect blind-solver models prior to `package_task`, and all 5 `outputs/task_*/task.toml` files now declare `models = ["gemini-3-flash", "gemini-3.5-flash-lite", "gemini-4-carbon"]`, verified automatically by `verify_submission.py` Check 08.

## 4. Complete Cassette Ledger (30 Cassettes)

| Task | Stage | Model ID | Recorded At (UTC) | Prompt SHA-256 | Cassette Digest Verified | Repair Metadata |
|---|---|---|---|---|---|---|
| `task_1` | `04_contract` | `gemini-4-carbon` | `2026-12-04T21:37:54.387429+00:00` | `3e98d7feb0f8b9e1...` | PASS | attempt 1 |
| `task_1` | `05a_solution` | `gemini-4-carbon` | `2026-12-04T21:41:11.734883+00:00` | `57637f08b4472d1c...` | PASS | attempt 1 |
| `task_1` | `05b_tests` | `gemini-4-carbon` | `2026-12-04T21:41:11.763084+00:00` | `672b788da405ef9a...` | PASS | attempt 1 |
| `task_1` | `06_instruction` | `gemini-4-carbon` | `2026-12-04T21:41:11.763614+00:00` | `3036a1b1ca7f4ad6...` | PASS | attempt 1 |
| `task_1` | `08_blind_solver_a` | `gemini-3.5-flash-lite` | `2026-12-05T03:08:14.056447+00:00` | `92c94b3e4cfe180d...` | PASS | attempt 1 |
| `task_1` | `08_blind_solver_b` | `gemini-3-flash` | `2026-12-05T03:08:14.072799+00:00` | `92c94b3e4cfe180d...` | PASS | attempt 1 |
| `task_2` | `04_contract` | `gemini-4-carbon` | `2026-12-05T02:59:31.347924+00:00` | `78f8812c1a2b4f63...` | PASS | attempt 2 (p2p_regression:tests/test_info_dict.py) |
| `task_2` | `05a_solution` | `gemini-4-carbon` | `2026-12-05T02:59:31.555665+00:00` | `4b57aa72cced724e...` | PASS | attempt 2 (p2p_regression:tests/test_info_dict.py) |
| `task_2` | `05b_tests` | `gemini-4-carbon` | `2026-12-05T03:01:29.156619+00:00` | `1cc5a6bcf79cb137...` | PASS | attempt 2 (p2p_regression:tests/test_info_dict.py) |
| `task_2` | `06_instruction` | `gemini-4-carbon` | `2026-12-05T02:59:31.556310+00:00` | `86613781632edd11...` | PASS | attempt 2 (p2p_regression:tests/test_info_dict.py) |
| `task_2` | `08_blind_solver_a` | `gemini-3.5-flash-lite` | `2026-12-05T03:08:14.087255+00:00` | `724d29cfa0953127...` | PASS | attempt 1 |
| `task_2` | `08_blind_solver_b` | `gemini-3-flash` | `2026-12-05T03:08:14.101778+00:00` | `724d29cfa0953127...` | PASS | attempt 1 |
| `task_3` | `04_contract` | `gemini-4-carbon` | `2026-12-04T21:37:54.388392+00:00` | `3a4e0067ef4e58c5...` | PASS | attempt 1 |
| `task_3` | `05a_solution` | `gemini-4-carbon` | `2026-12-04T21:41:14.557931+00:00` | `7003285c7c296a5b...` | PASS | attempt 1 |
| `task_3` | `05b_tests` | `gemini-4-carbon` | `2026-12-05T02:56:06.472033+00:00` | `06d532aaf34b3ef4...` | PASS | attempt 1 |
| `task_3` | `06_instruction` | `gemini-4-carbon` | `2026-12-04T21:41:54.827379+00:00` | `3e70eef8bd01fa8a...` | PASS | attempt 1 |
| `task_3` | `08_blind_solver_a` | `gemini-3.5-flash-lite` | `2026-12-05T03:08:14.115767+00:00` | `b912cf3d09adcb5c...` | PASS | attempt 1 |
| `task_3` | `08_blind_solver_b` | `gemini-3-flash` | `2026-12-05T03:08:14.130630+00:00` | `b912cf3d09adcb5c...` | PASS | attempt 1 |
| `task_4` | `04_contract` | `gemini-4-carbon` | `2026-12-05T02:59:31.557214+00:00` | `10b2d393e9d434ae...` | PASS | attempt 2 (p2p_regression:tests/test_info_dict.py) |
| `task_4` | `05a_solution` | `gemini-4-carbon` | `2026-12-05T02:59:31.776088+00:00` | `5d489a4b93e2ec15...` | PASS | attempt 2 (p2p_regression:tests/test_info_dict.py) |
| `task_4` | `05b_tests` | `gemini-4-carbon` | `2026-12-05T02:59:31.777359+00:00` | `cf5d0090b9fc0818...` | PASS | attempt 2 (p2p_regression:tests/test_info_dict.py) |
| `task_4` | `06_instruction` | `gemini-4-carbon` | `2026-12-05T02:59:31.776767+00:00` | `c84d5032aa813ee8...` | PASS | attempt 2 (p2p_regression:tests/test_info_dict.py) |
| `task_4` | `08_blind_solver_a` | `gemini-3.5-flash-lite` | `2026-12-05T03:08:14.145674+00:00` | `bb06bb10c1d672d9...` | PASS | attempt 1 |
| `task_4` | `08_blind_solver_b` | `gemini-3-flash` | `2026-12-05T03:08:14.160706+00:00` | `bb06bb10c1d672d9...` | PASS | attempt 1 |
| `task_5` | `04_contract` | `gemini-4-carbon` | `2026-12-04T21:37:54.389154+00:00` | `d03ac9495d1e61e4...` | PASS | attempt 1 |
| `task_5` | `05a_solution` | `gemini-4-carbon` | `2026-12-05T03:01:29.359014+00:00` | `97f4c26b8bc32b92...` | PASS | attempt 1 |
| `task_5` | `05b_tests` | `gemini-4-carbon` | `2026-12-05T03:03:48.788613+00:00` | `1129f2eb10f49681...` | PASS | attempt 2 (deprecated_test_helper:get_binary_stream) |
| `task_5` | `06_instruction` | `gemini-4-carbon` | `2026-12-04T21:41:54.828832+00:00` | `c9e1a875ba60ef5e...` | PASS | attempt 1 |
| `task_5` | `08_blind_solver_a` | `gemini-3.5-flash-lite` | `2026-12-05T03:08:14.172968+00:00` | `68818f0e94812a7d...` | PASS | attempt 1 |
| `task_5` | `08_blind_solver_b` | `gemini-3-flash` | `2026-12-05T03:08:14.188396+00:00` | `68818f0e94812a7d...` | PASS | attempt 1 |
