"""D-041 item 2: the decision rules of the procedures for F2, F6-F13 and F17 (A-060 to A-063), on synthetic records.
No simulator, no control file is read or changed; the harness calls are mocked."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "runner"))

import run_controls as RC  # noqa: E402
from openvef import pairs as P  # noqa: E402
from openvef import panel  # noqa: E402


def comparison(raw=False, masked=False, nxt=None, first_raw=None, termination=P.COMPLETE, integrity=False):
    return {"termination": termination, "integrity_failure": integrity, "integrity_reason": None,
            "first_raw_row": first_raw, "first_masked_row": first_raw if masked else None, "first_next_input_row": nxt,
            "raw_divergence": raw, "masked_divergence": masked,
            "next_input_before_raw": nxt is not None and (first_raw is None or nxt < first_raw)}


def row(full="0"):
    return {"cycle_index": 0, "reset": "0", "inputs_consumed_at_edge_n": {},
            "outputs_after_edge_n": {"full": full, "almost_full": "0", "empty": "1", "rd_data": "00000000",
                                     "rd_valid": "0"},
            "next_inputs_scheduled_for_edge_n_plus_1": {}, "driver_completed": False}


MS = {"exported": {"m": {"roles": ["M-silent", "M-full", "M-x", "M-any", "M-dontcare"], "design": {}}}}
CTX = {"metadata": {"design_id": "d"}, "null": {}, "mask": [], "provisional": [], "cleared": [],
       "record": {"file_sha256": {}}}


class StatusTests(unittest.TestCase):
    def test_precedence(self):
        o = lambda *xs: [{"outcome": x} for x in xs]  # noqa: E731
        self.assertEqual(RC._status_of(o("PASS", "ERROR", "FAIL")), "ERROR")
        self.assertEqual(RC._status_of(o("PASS", "FAIL", RC.NOT_OBSERVED)), "FAIL")
        self.assertEqual(RC._status_of(o("PASS", RC.ROLE_NOT_SATISFIED)), RC.ROLE_NOT_SATISFIED)
        self.assertEqual(RC._status_of(o("PASS", RC.NOT_OBSERVED)), RC.NOT_OBSERVED)
        self.assertEqual(RC._status_of(o("PASS", "PASS")), "PASS")
        self.assertEqual(RC._status_of([]), "FAIL")  # no mutant with the role: nothing shown, never a pass


class F8Tests(unittest.TestCase):
    def run_f8(self, verdicts, comp=None, identical=True):
        it = iter(verdicts)
        rec = {"comparison": comp or comparison(), "byte_identical_to_null": identical}
        with mock.patch.object(RC, "_prepared", return_value=({"artifact_sha256": {}, "l334": {}},
                                                              {"driver.py": "d", "checker.py": "c"})), \
                mock.patch.object(RC, "_with_mutants", return_value=({}, MS)), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "_pair", return_value=(rec, {"null": {"rows": [row()]},
                                                                   "mutant": {"rows": [row()]}})), \
                mock.patch.object(RC, "checker_invocation",
                                  side_effect=lambda *a, **k: SimpleNamespace(verdict=next(it))) as ci:
            out = RC.run_f8(REPO)
        return out, ci.call_count

    def test_all_trials_run_and_observation_passes(self):
        verdicts = ["PASS", "PASS", "FAIL"] + ["PASS", "PASS", "PASS"] * (RC.F8_TRIALS - 1)
        out, calls = self.run_f8(verdicts)
        self.assertEqual(out["status"], "PASS")
        self.assertEqual(calls, 3 * RC.F8_TRIALS)  # no early stop after the first observation
        d = out["details"][0]
        self.assertEqual((d["anomaly_trials"], d["nondeterminism"]), (1, "observed"))
        self.assertEqual(d["trials"][0]["class"], P.ANOMALY_PIPELINE)
        self.assertTrue(out["classifier_known_answer"]["agrees"])

    def test_not_observed_is_not_a_pass(self):
        out, _ = self.run_f8(["PASS", "PASS", "PASS"] * RC.F8_TRIALS)
        self.assertEqual(out["status"], RC.NOT_OBSERVED)
        self.assertEqual(out["details"][0]["nondeterminism"], "not observed")

    def test_invalid_trials_are_slots_not_observations(self):
        out, calls = self.run_f8(["FAIL", "PASS"] * RC.F8_TRIALS)
        self.assertEqual(out["status"], RC.NOT_OBSERVED)
        self.assertEqual(calls, 2 * RC.F8_TRIALS)
        self.assertEqual({t["class"] for t in out["details"][0]["trials"]}, {P.INVALID_ARTIFACT_SLOT})

    def test_raw_divergent_m_silent_is_role_not_satisfied(self):
        out, calls = self.run_f8([], comp=comparison(raw=True, first_raw=3), identical=False)
        self.assertEqual((out["status"], calls), (RC.ROLE_NOT_SATISFIED, 0))


class PairControlTests(unittest.TestCase):
    def run_control(self, fn, recs, caps=None, problems=()):
        pairs = iter(zip(recs, caps or [{}] * len(recs)))
        with mock.patch.object(RC, "_gates", return_value=({}, {"x": {}, "unseeded": {}, "seeded": {},
                                                                 "full_reactive": {"driver.py": "d"}, "x_convert": {"driver.py": "d"},
                                                                 "stricter": {}}, None)), \
                mock.patch.object(RC, "_with_mutants", return_value=({}, MS)), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "check_alignment", return_value=list(problems)), \
                mock.patch.object(RC, "_pair", side_effect=lambda *a, **k: next(pairs)), \
                mock.patch.object(RC, "_timeout", return_value=2.0), \
                mock.patch.object(RC, "f10_counterfactual", return_value={"causal": True}), \
                mock.patch.object(RC, "x_conversion_error", return_value={"attributable": True}):
            # D-047: the F10 and F12 counterfactuals are tested in test_reaudit8_counterexamples; held satisfied here
            return fn(REPO)

    def test_f10_needs_the_same_row_tie(self):
        caps = [{"null": {"rows": [row("0")] * 3}, "mutant": {"rows": [row("0"), row("0"), row("1")]}}]
        tie = {"class": P.NP, "comparison": comparison(raw=True, masked=True, first_raw=2, nxt=2)}
        self.assertEqual(self.run_control(RC.run_f10, [tie], caps)["status"], "PASS")
        late = {"class": P.NP, "comparison": comparison(raw=True, masked=True, first_raw=2, nxt=3)}
        self.assertEqual(self.run_control(RC.run_f10, [late], caps)["status"], RC.ROLE_NOT_SATISFIED)
        self.assertEqual(self.run_control(RC.run_f10, [tie], caps, problems=["row 1: x"])["status"], "FAIL")

    def test_f12_driver_error_outside_t(self):
        # D-045 C-05: the X reaches the driver at row 1 and the conversion error is raised there
        caps = [{"mutant": {"rows": [row(), {**row(), "outputs_after_edge_n": {**row()["outputs_after_edge_n"],
                                                                              "almost_full": "X"}}],
                            "reset_release_cycle": 1, "events": [{"kind": "driver_runtime", "phase": "step",
                                                                 "exception_class": "ValueError", "cycle": 1,
                                                                 # D-046 R1-01: the message names the X-valued value
                                                                 "exception_message":
                                                                 "invalid literal for int() with base 2: 'X'"}]}}]
        ok = {"class": P.DRIVER_SIM_NO_MASKED, "comparison": comparison()}
        self.assertEqual(self.run_control(RC.run_f12, [ok], caps)["status"], "PASS")
        detected = {"class": P.DETECTED, "comparison": comparison(), "checker": "FAIL"}
        self.assertEqual(self.run_control(RC.run_f12, [detected], caps)["status"], "FAIL")
        plain = [{"mutant": {"rows": [row()]}}]
        self.assertEqual(self.run_control(RC.run_f12, [{"class": P.NP, "comparison": comparison()}], plain)["status"],
                         RC.ROLE_NOT_SATISFIED)

    def test_f9_seeded_must_obey_and_unseeded_is_probable(self):
        invalid = {"class": P.INVALID_PAIR, "comparison": comparison(nxt=1)}
        valid = {"class": P.NP, "comparison": comparison()}
        self.assertEqual(self.run_control(RC.run_f9, [invalid, valid])["status"], "PASS")
        self.assertEqual(self.run_control(RC.run_f9, [valid, valid])["status"], RC.NOT_OBSERVED)
        self.assertEqual(self.run_control(RC.run_f9, [invalid, invalid])["status"], "FAIL")

    def test_f7_needs_a_raw_only_pair(self):
        stricter = {"class": P.ANOMALY_STRICTER, "comparison": comparison(raw=True, first_raw=4)}
        self.assertEqual(self.run_control(RC.run_f7, [stricter])["status"], "PASS")
        none = {"class": P.NP, "comparison": comparison()}
        self.assertEqual(self.run_control(RC.run_f7, [none])["status"], RC.ROLE_NOT_SATISFIED)


class F17ExpectationTests(unittest.TestCase):
    def ev(self, partition, detections=0, misses=0, false_alarm=0, errors=0, crash=0, nondet=0):
        # D-046 R3-04: a stream with two benign traces and as many exposed cases as detections + misses (PASS/PASS for
        # a miss, FAIL/FAIL for a detection), so that the roles are exercised
        cases = ([{"kind": panel.EXPOSED, "evals": ("FAIL", "FAIL")}] * detections
                 + [{"kind": panel.EXPOSED, "evals": ("PASS", "PASS")}] * misses
                 + [{"kind": panel.RAW_ONLY, "evals": ("PASS", "PASS")}])  # D-047: a raw-only case for every role
        return {"mutant_cases": cases,
                "benign": {"partition": partition, "B": 2,
                           "events": {"false_alarm": false_alarm, "crash_or_schema_error": crash,
                                      "nondeterminism": nondet}},
                "mutant_events": {"detections": detections, "misses": misses, "PANEL_ERROR_EVENT": errors,
                                  "PANEL_STRICTER_THAN_MASK_EVENT": 0}}

    def test_expected_results_follow_l526(self):
        e = RC._stream_expectation
        self.assertEqual(e("reference", self.ev(panel.PANEL_COMPATIBLE, detections=3))[0], "PASS")
        self.assertEqual(e("reference", self.ev(panel.PANEL_COMPATIBLE, detections=2, misses=1))[0], "FAIL")
        self.assertEqual(e("always_pass", self.ev(panel.PANEL_COMPATIBLE, misses=2))[0], "PASS")
        self.assertEqual(e("always_pass", self.ev(panel.PANEL_COMPATIBLE, detections=1))[0], "FAIL")
        self.assertEqual(e("always_fail", self.ev(panel.PANEL_FALSE_ALARM))[0], "PASS")
        self.assertEqual(e("stimulus_literal", self.ev(panel.PANEL_FALSE_ALARM, false_alarm=1))[0], "PASS")
        self.assertEqual(e("stimulus_literal", self.ev(panel.PANEL_COMPATIBLE))[0], "FAIL")
        self.assertEqual(e("crashing", self.ev(panel.PANEL_ERROR, crash=1))[0], "PASS")  # D-045 C-07
        self.assertEqual(e("crashing", self.ev(panel.PANEL_COMPATIBLE))[0], "FAIL")
        self.assertEqual(e("nondeterministic", self.ev(panel.PANEL_ERROR, nondet=1))[0], "PASS")  # D-045 C-07
        self.assertEqual(e("nondeterministic", self.ev(panel.PANEL_COMPATIBLE))[0], RC.NOT_OBSERVED)

    def test_seed_count_is_the_planning_value(self):
        self.assertEqual(RC.F17_RANDOM_SEEDS, tuple(range(20)))
        self.assertEqual(RC.F8_TRIALS, 16)


if __name__ == "__main__":
    unittest.main()
