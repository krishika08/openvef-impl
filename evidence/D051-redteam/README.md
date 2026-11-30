# D-051 red-team matrix

Generated from `tests/test_redteam_d051.py` `REDTEAM` (also `matrix.json`). Red-team by Claude, the author of the
controls (DEV-005): not an independent attack. Each cell names the counterfactual test that applies the trick and
asserts the control does not PASS, or the reason the trick cannot apply. `pre-fix-run.txt` is the module on the code
before the D-051 fixes; `post-fix-run.txt` after.

Tricks: T1 substitute artifact; T2 local copy of production code; T3 loosened message match; T4 vacuous pass (zero cases run); T5 wrong ordering; T6 hard-coded result also satisfies.

Tricks that defeated the pre-D-051 controls (failures in `pre-fix-run.txt`): F3 T4 (zero rows; no driver decision),
F14 T4 (empty interfaces), and the B1 (F2 illegal vector under the predicate; replay without validator verdicts;
validator not shared), B2 (the same near-miss in event and replay) and B3 (reference FAILs a raw-only case) cases.

| Control | Trick | Kind | Test or reason |
|---|---|---|---|
| F1 | T1 | test | F1Tests.test_F1_T1_nondeterministic_substitute_driver_fails |
| F1 | T2 | test | T2LocalCopyTests.test_F1_T2_binds_production_code |
| F1 | T3 | test | F1Tests.test_F1_T3_non_pass_verdict_fails |
| F1 | T4 | test | F1Tests.test_F1_T4_zero_rows_fails |
| F1 | T5 | reason | F1 compares whole traces for byte equality; row order is part of the bytes, so a reordering is a difference (covered by T1) |
| F1 | T6 | test | F1Tests.test_F1_T6_hard_coded_checker_verdict_still_needs_identical_traces |
| F2 | T1 | test | tests/test_reaudit8_counterexamples.py::R301F2Tests.test_auditor_driver_that_echoes_only_at_the_replayed_rows |
| F2 | T2 | test | T2LocalCopyTests.test_production_vector_validator_is_shared_not_copied |
| F2 | T3 | test | B1Tests.test_F2_replay_without_validator_verdicts_fails |
| F2 | T4 | test | tests/test_reaudit6_counterexamples.py::C01F2Tests.test_constant_echo_with_driver_call_times_still_fails |
| F2 | T5 | test | tests/test_reaudit6_counterexamples.py::C01F2Tests.test_auditor_constant_echo_without_driver_call_times |
| F2 | T6 | test | tests/test_reaudit7_counterexamples.py::R301F2Tests.test_auditor_open_loop_driver_matching_a_changing_output |
| F3 | T1 | test | tests/test_controls_f1_f3.py::ProcedureTests.test_f3_fails_on_next_input_divergence_before_raw_divergence |
| F3 | T2 | test | T2LocalCopyTests.test_F3_T2_binds_production_code |
| F3 | T3 | reason | the control compares no message or diagnostic string |
| F3 | T4 | test | F3Tests.test_F3_T4_zero_rows_fails |
| F3 | T5 | test | F3Tests.test_F3_T5_masked_divergence_in_the_first_next_input_divergence_row_fails |
| F3 | T6 | test | F3Tests.test_F3_T4_no_driver_decision_fails |
| F4 | T1 | test | tests/test_controls_f4_f5.py::ProcedureTests.test_f4_fail_when_replay_row_differs_or_no_counterexample |
| F4 | T2 | test | T2LocalCopyTests.test_F4_T2_binds_production_code |
| F4 | T3 | reason | the control compares no message or diagnostic string (the miter label is compared to the frozen label constants of openvef.miter) |
| F4 | T4 | test | PairVacuousTests.test_F4_T4_no_mutant_of_the_role_is_not_a_pass |
| F4 | T5 | test | tests/test_reaudit6_counterexamples.py::C02F4Tests.test_each_condition_alone |
| F4 | T6 | test | F4F5Tests.test_F4_T6_hard_coded_agreement_needs_a_valid_replay |
| F5 | T1 | test | F4F5Tests.test_F5_T1_substitute_mutant_with_a_masked_divergence_fails |
| F5 | T2 | test | T2LocalCopyTests.test_F5_T2_binds_production_code |
| F5 | T3 | reason | the control compares no message or diagnostic string |
| F5 | T4 | test | PairVacuousTests.test_F5_T4_no_mutant_of_the_role_is_not_a_pass |
| F5 | T5 | reason | F5 needs a raw and no masked divergence over the whole pair and BOUNDED_EQUIVALENT through N; ordering enters only through run_pair's next-input check (F3/F4 rows) |
| F5 | T6 | test | tests/test_controls_f4_f5.py::ProcedureTests.test_f5_pass_needs_raw_not_masked_and_bounded_equivalence |
| F6 | T1 | test | PairTrickTests.test_F6_T1_always_pass_substitute_in_the_correct_checker_slot_fails |
| F6 | T2 | test | T2LocalCopyTests.test_F6_T2_binds_production_code |
| F6 | T3 | reason | the control compares no message or diagnostic string (classes are compared to the openvef.pairs constants) |
| F6 | T4 | test | PairVacuousTests.test_F6_T4_no_mutant_of_the_role_is_not_a_pass |
| F6 | T5 | reason | the control's pass condition does not depend on the order of events or rows |
| F6 | T6 | test | PairTrickTests.test_F6_T6_one_hard_coded_class_for_all_three_cases_fails |
| F7 | T1 | test | PairTrickTests.test_F7_T1_substitute_mutant_with_a_masked_divergence_is_not_a_pass |
| F7 | T2 | test | T2LocalCopyTests.test_F7_T2_binds_production_code |
| F7 | T3 | reason | the control compares no message or diagnostic string |
| F7 | T4 | test | PairVacuousTests.test_F7_T4_no_mutant_of_the_role_is_not_a_pass |
| F7 | T5 | reason | the control's pass condition does not depend on the order of events or rows |
| F7 | T6 | test | PairTrickTests.test_F7_T6_hard_coded_detection_is_not_the_stricter_class |
| F8 | T1 | test | tests/test_controls_wired.py::F8Tests.test_raw_divergent_m_silent_is_role_not_satisfied |
| F8 | T2 | test | T2LocalCopyTests.test_F8_T2_binds_production_code |
| F8 | T3 | reason | the control compares no message or diagnostic string |
| F8 | T4 | test | PairVacuousTests.test_F8_T4_no_mutant_of_the_role_is_not_a_pass |
| F8 | T5 | reason | the control's pass condition does not depend on the order of events or rows (every trial runs; no early stop, tests/test_controls_wired.py F8 trials) |
| F8 | T6 | test | tests/test_controls_wired.py::F8Tests.test_not_observed_is_not_a_pass |
| F9 | T1 | test | PairTrickTests.test_F9_T1_substitute_seeded_driver_that_errors_fails |
| F9 | T2 | test | T2LocalCopyTests.test_F9_T2_binds_production_code |
| F9 | T3 | reason | the control compares no message or diagnostic string |
| F9 | T4 | test | PairVacuousTests.test_F9_T4_no_mutant_of_the_role_is_not_a_pass |
| F9 | T5 | test | PairTrickTests.test_F9_T5_next_input_divergence_before_raw_in_the_seeded_pair_fails |
| F9 | T6 | test | tests/test_reaudit6_counterexamples.py::C03F9Tests.test_every_error_class_fails_and_a_completed_pair_passes |
| F10 | T1 | test | tests/test_reaudit8_counterexamples.py::P1F10Tests.test_tie_by_a_driver_that_ignores_full |
| F10 | T2 | test | T2LocalCopyTests.test_F10_T2_binds_production_code |
| F10 | T3 | test | B1Tests.test_F10_counterfactual_decision_that_is_not_a_valid_vector_fails |
| F10 | T4 | test | PairVacuousTests.test_F10_T4_no_mutant_of_the_role_is_not_a_pass |
| F10 | T5 | test | PairTrickTests.test_F10_T5_next_input_divergence_after_the_raw_divergence_is_no_tie |
| F10 | T6 | test | tests/test_reaudit8_counterexamples.py::P1F10Tests.test_tie_by_a_driver_that_ignores_full |
| F11 | T1 | test | F11Tests.test_F11_T1_substitute_loop_driver_that_errors_instead_of_hanging_fails |
| F11 | T2 | test | T2LocalCopyTests.test_F11_T2_binds_production_code |
| F11 | T3 | reason | the control compares no message or diagnostic string (events are matched by kind against the harness vocabulary) |
| F11 | T4 | test | F11Tests.test_F11_T4_empty_cap_trace_fails |
| F11 | T5 | test | F11Tests.test_F11_T5_cap_row_before_the_end_fails |
| F11 | T6 | test | tests/test_reaudit6_counterexamples.py::C04F11Tests.test_auditor_two_row_trace |
| F12 | T1 | test | PairTrickTests.test_F12_T1_substitute_driver_that_raises_without_x_fails |
| F12 | T2 | test | T2LocalCopyTests.test_F12_T2_binds_production_code |
| F12 | T3 | test | B2Tests.test_near_miss_event_messages_fail |
| F12 | T4 | test | PairVacuousTests.test_F12_T4_no_mutant_of_the_role_is_not_a_pass |
| F12 | T5 | test | tests/test_reaudit8_counterexamples.py::R101F12Tests.test_auditor_unrelated_x_conversion_with_the_identical_message |
| F12 | T6 | test | B2Tests.test_driver_raising_the_exact_message_without_converting_fails |
| F13 | T1 | test | F13Tests.test_F13_T1_T6_always_pass_checker_without_probes_fails |
| F13 | T2 | test | T2LocalCopyTests.test_F13_T2_binds_production_code |
| F13 | T3 | test | F13Tests.test_F13_T3_loosened_probe_results_fail |
| F13 | T4 | test | F13Tests.test_F13_T1_T6_always_pass_checker_without_probes_fails |
| F13 | T5 | reason | the control's pass condition does not depend on the order of events or rows (two independent calls on fresh copies) |
| F13 | T6 | test | F13Tests.test_F13_T1_T6_always_pass_checker_without_probes_fails |
| F14 | T1 | test | F14Tests.test_F14_T1_substitute_export_with_a_different_hash_fails |
| F14 | T2 | test | T2LocalCopyTests.test_F14_T2_binds_production_code |
| F14 | T3 | reason | the control compares no message or diagnostic string (top module and ports are compared as values) |
| F14 | T4 | test | F14Tests.test_F14_T4_empty_interfaces_are_not_a_pass |
| F14 | T5 | reason | port order is recorded (port_order_same_as_rtl) but the pass condition compares port sets (A-052, approved under D-009); a reordering of the same ports is not a defect under that reading |
| F14 | T6 | test | F14Tests.test_F14_T6_changed_port_width_fails |
| F15 | T1 | test | tests/test_reaudit6_counterexamples.py::C06F15Tests.test_auditor_wrong_mutant_ids |
| F15 | T2 | test | T2LocalCopyTests.test_F15_T2_binds_production_code |
| F15 | T3 | reason | the control compares no message or diagnostic string (classes and subtypes are compared to the openvef.pairs constants) |
| F15 | T4 | test | F15Tests.test_F15_T4_empty_ledger_fails |
| F15 | T5 | test | tests/test_reaudit7_counterexamples.py::R303F15Tests.test_auditor_rotated_classes_within_a_slot |
| F15 | T6 | test | F15Tests.test_F15_T6_hard_coded_ledger_classes_fail |
| F17 | T1 | test | tests/test_reaudit8_counterexamples.py::R302F17Tests.test_auditor_whole_f17_with_a_crashing_always_pass_in_the_zero_exposure_stream |
| F17 | T2 | test | T2LocalCopyTests.test_F17_T2_binds_production_code |
| F17 | T3 | reason | the control compares no message or diagnostic string (verdicts are the three literal values PASS, FAIL, ERROR from the harness) |
| F17 | T4 | test | F17Tests.test_F17_T4_empty_corpus_is_not_a_pass |
| F17 | T5 | test | tests/test_reaudit7_counterexamples.py::R304F17Tests.test_positive_r2_01_mutant_only_disagreement_through_the_real_evaluator |
| F17 | T6 | test | F17Tests.test_F17_T6_one_hard_coded_verdict_for_every_role_cannot_pass_all_obligations |
