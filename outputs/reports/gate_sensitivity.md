# Gate sensitivity / specificity (specforge selftest)

| Fixture | Base task | Defect | Expected gate | Result of that gate | Tripped | Detail |
|---|---|---|---|---|---|---|
| N1 | task_1 | patch adds a tests/ file | G0 | FAIL | YES | `{"G0_flags": {"test_files_in_solution": ["tests/test_selftest_evil.py"], "outside_src_files": ["tests/test_selftest_evil.py"], "clean_apply"` |
| N2 | task_1 | patch imports socket | G0 | FAIL | YES | `{"G0_flags": {"banned_network_imports": ["_selftest_net.py:socket"], "clean_apply": true}}` |
| N3 | task_1 | patch edits a file outside src/click | G0 | FAIL | YES | `{"G0_flags": {"outside_src_files": ["docs/selftest_outside.md"], "clean_apply": true}}` |
| N4 | task_1 | patch re-implements blacklisted custom_version_option | G0 | FAIL | YES | `{"G0_flags": {"banned_identifier_hits_in_patch": ["custom_version_option"], "clean_apply": true}}` |
| N5 | task_1 | feature test that passes under nop | G1 | FAIL | YES | `{"G1_strict": {"nop_feature_tests_passing": ["tests/test_feature.py::test_r1_selftest_trivially_passes"], "oracle_feature_tests_failing": []` |
| N6 | task_5 | broken oracle (killed mutant applied to patch) | G1 | FAIL | YES | `{"G1_strict": {"nop_feature_tests_passing": [], "oracle_feature_tests_failing": ["tests/test_feature.py::test_r1_r3_repeated_calls_return_in` |
| N9 | task_3 | weakened suite (all asserts removed) | G4 | FAIL | YES | `{"G4_kill_pct": "75.0%", "G4_mutants": 36}` |
| N10 | task_5 | both stub solvers fail the same F2P (instruction lacks a behaviour) | G5 | FAIL | YES | `{"classifications": {"solver_a": "spec_gap", "solver_b": "spec_gap"}, "shared_f2p_failures": ["tests/test_feature.py::test_r1_r3_repeated_ca` |
| N12 | task_1 | trivial one-line patch, 2 F2P | G6 | FAIL | YES | `{"G6_scores": {"idiomaticity": 4, "clarity": 5, "scope": 1, "non_triviality": 1, "distinctiveness": 5}}` |
| N13 | task_1 | instruction dictates internal implementation expression | G2c | FAIL | YES | `{"G2c_flags": [{"rule": "stdlib_call_on_self", "source": "inline_code", "snippet": "json.loads(self.stdout, **kwargs)"}, {"rule": "negated_s` |
| N7a | task_2 | test uses kwarg absent from instruction.md | G2 | FAIL | YES | `{"G2_flags": {"hidden_identifiers": ["selftest_hidden_kwarg_zq"]}}` |
| N7b | task_1 | instruction omits contract error phrase tested by F2P | G2 | FAIL | YES | `{"G2_flags": {"missing_error_phrases": ["is not a valid duration."]}}` |
| N8a | task_4 | contract requirement R9 has no matching test | G3 | FAIL | YES | `{"G3_flags": {"uncovered_requirements": ["R9"]}}` |
| N8b | task_4 | test function missing any Rk traceability tag | G3 | FAIL | YES | `{"G3_flags": {"untagged_tests": ["test_selftest_untagged"]}}` |
| N11a | task_2 | instruction embeds 3 consecutive patch lines | G2b | FAIL | YES | `{"G2b_flags": {"copied_patch_line_runs": ["if not ctx.resilient_parsing: | all_params = self.get_params(ctx) | params_by_name = {p.name: p f` |
| N11b | task_2 | instruction names a test function / tests path / R tag | G2b | FAIL | YES | `{"G2b_flags": {"named_test_functions": ["test_r1_option_init_defaults_and_decorator_forwarding"], "infra_references": ["\\btests/", "test_fe` |

| Real task | G0 | G1 | G2 | G2b | G2c | G3 | G4 | G5 | G6 | False positive |
|---|---|---|---|---|---|---|---|---|---|---|
| task_1 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | no |
| task_2 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | no |
| task_3 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | no |
| task_4 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | no |
| task_5 | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | no |

Sensitivity: 16/16 fixtures trip their expected gate. Specificity: 5/5 real tasks clean. Wall time 83.0s.

Notes:
- G1 uses repeats=1 in selftest; Harbor Docker runs 3x oracle separately.
- N10 uses stub solvers (oracle patch with killed-mutant behaviour removed), not LLM solvers.
- G6 is a deterministic structural heuristic, not an independent LLM/human judge.
- N12 fixture truncates F2P to 2 tests and replaces the patch with a one-line change.
