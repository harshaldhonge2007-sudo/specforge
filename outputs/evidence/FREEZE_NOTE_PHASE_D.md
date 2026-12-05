# Phase D Frozen Baseline Update Note (2026-12-05)

**Reason:** Adversarial audit Phase A2 discovered P0 reward-hack `E6_sf_report_out_hijack` (`reward=1.0` in Docker despite 32 failing tests via `sys.modules['_sf_report']._OUT` hijack + `|| true` discarding `pytest` exit code). Per Phase D Package-Change Protocol:
- Updated verifier harness (`specforge/packager.py` `TEST_SH` & `GRADE_PY` and `specforge/validate.py` `SF_PLUGIN_CODE`) with: closure-isolated `_sf_report.py`, pre-pytest static tamper/symlink/test-file checks on `/app/src`, `PYTEST_RC` capture, `-rA` `FAILED`/`ERROR` stdout cross-check in `grade.py`, and read-only `/tests` chmod guard.
- Re-packaged `outputs/task_1..task_5` deterministically via `--replay` from unchanged `cassettes/` (`30/30`), re-ran `G0–G6 + G2b`, 5x5 matrix, fresh Harbor `20/20`, red-team `20/20` (confirming `E8_sf_report_out_hijack = 0.0` & `E9_obfuscated_out_and_stdout = 0.0`), offline `--network none` across all 5 tasks, and `linux/amd64` Task 1 verifier (`26/26` + `1991/1991`, 0 stderr).

## Exact Diff vs Pre-Phase-D Baseline (15 files updated, 0 added, 0 removed)
- Zero changes to `instruction.md`, `solution.patch`, `test_feature.py`, `contract.json`, `fail_to_pass.json`, `pass_to_pass.json`, `cassettes/*`, or `specforge/linux_p2p_baseline.json`.
- Changed files:
  - `outputs/task_1/tests/_sf_report.py`
  - `outputs/task_1/tests/grade.py`
  - `outputs/task_1/tests/test.sh`
  - `outputs/task_2/tests/_sf_report.py`
  - `outputs/task_2/tests/grade.py`
  - `outputs/task_2/tests/test.sh`
  - `outputs/task_3/tests/_sf_report.py`
  - `outputs/task_3/tests/grade.py`
  - `outputs/task_3/tests/test.sh`
  - `outputs/task_4/tests/_sf_report.py`
  - `outputs/task_4/tests/grade.py`
  - `outputs/task_4/tests/test.sh`
  - `outputs/task_5/tests/_sf_report.py`
  - `outputs/task_5/tests/grade.py`
  - `outputs/task_5/tests/test.sh`
