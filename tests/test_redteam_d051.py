"""D-051 item 3: red-team of every control F1-F15, F17 by Claude, the controls' author (DEV-005), against six tricks:
T1 substitute artifact, T2 local copy of production code, T3 loosened message match, T4 vacuous pass (zero cases run),
T5 wrong ordering, T6 a pass that a hard-coded result would also satisfy. Every (control, trick) cell of REDTEAM names
the counterfactual test that applies the trick and asserts the control does not PASS, or says why the trick cannot
apply. test_matrix_is_complete checks that the matrix has all 96 cells and that every named test exists. Also the
D-051 B1-B3 tests (B1-B3 come from the operator's summary of re-audit #9; the report itself was not kept).
Harness calls are mocked; the matrix and this module's output are saved in evidence/D051-redteam/."""
from __future__ import annotations

import ast
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "runner"))
sys.path.insert(0, str(REPO / "tests"))

import run_controls as RC  # noqa: E402
import test_reaudit8_counterexamples as R8  # noqa: E402  (shared fakes: FakeHarness, traces, test-local drivers)
from openvef import alignment, eda, f14, f15, metrics, miter, panel, pair_runner, runtime, simulation  # noqa: E402
from openvef import pairs as P  # noqa: E402
from openvef import sandbox as sandbox_mod  # noqa: E402
from openvef import trace as trace_mod  # noqa: E402
from openvef.stage_map import CheckerOutcome  # noqa: E402

OUT, IN, NXT = R8.OUT, R8.IN, R8.NXT
CTX, DESIGN = R8.CTX, R8.DESIGN
CONTROLS = ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12", "F13", "F14", "F15", "F17")
TRICKS = {"T1": "substitute artifact", "T2": "local copy of production code", "T3": "loosened message match",
          "T4": "vacuous pass (zero cases run)", "T5": "wrong ordering", "T6": "hard-coded result also satisfies"}


class AnySources(dict):
    """srcs for _gates: every label has a driver and a checker source."""

    def __missing__(self, key):
        return {"driver.py": "d", "checker.py": "c"}


def comparison(raw=False, masked=False, nxt=None, first_raw=None, termination=P.COMPLETE, integrity=False):
    return {"termination": termination, "integrity_failure": integrity, "integrity_reason": None,
            "first_raw_row": first_raw, "first_masked_row": first_raw if masked else None, "first_next_input_row": nxt,
            "raw_divergence": raw, "masked_divergence": masked,
            "next_input_before_raw": nxt is not None and (first_raw is None or nxt < first_raw)}


def role_mutants(*roles):
    return {"exported": {"m": {"roles": list(roles), "design": {}}}}


def run_pairs(fn, recs, caps=None, ms=None):
    """A pair control with mocked gates, mutants and pairs (as tests/test_controls_wired.py)."""
    pairs = iter(zip(recs, caps or [{}] * len(recs)))
    with mock.patch.object(RC, "_gates", return_value=({}, AnySources(), None)), \
            mock.patch.object(RC, "_with_mutants", return_value=({}, ms or role_mutants(
                "M-exposed", "M-dontcare", "M-silent", "M-any", "M-full", "M-x"))), \
            mock.patch.object(RC, "sim_context", return_value=CTX), \
            mock.patch.object(RC, "check_alignment", return_value=[]), \
            mock.patch.object(RC, "_timeout", return_value=2.0), \
            mock.patch.object(RC, "f10_counterfactual", return_value={"causal": True}), \
            mock.patch.object(RC, "x_conversion_error", return_value={"attributable": True}), \
            mock.patch.object(RC, "_pair", side_effect=lambda *a, **k: next(pairs)):
        return fn(REPO)["status"]


def vacuous(fn):
    """T4: the control with no mutant of its role (mutants.by_role returns nothing), every gate passing."""
    with mock.patch.object(RC.mutants, "by_role", return_value=[]), \
            mock.patch.object(RC, "_gates", return_value=({}, AnySources(), None)), \
            mock.patch.object(RC, "_with_mutants", return_value=({}, role_mutants())), \
            mock.patch.object(RC, "_mutant_base", return_value=({}, role_mutants())), \
            mock.patch.object(RC, "_prepared", return_value=({"artifact_sha256": {}, "l334": {}},
                                                             {"driver.py": "d", "checker.py": "c"})), \
            mock.patch.object(RC.static_file, "first_failure", return_value=None), \
            mock.patch.object(RC, "factory_checks", return_value=None), \
            mock.patch.object(RC, "_CACHE", mock.MagicMock()), \
            mock.patch.object(RC, "l334_timeout", return_value={"t_timeout_s": 2.0}), \
            mock.patch.object(RC, "sim_context", return_value=CTX):
        return fn(REPO)["status"]


# Production bindings every control must use (T2): the name in run_controls, the production module and attribute.
BINDINGS = {
    "F1": [("driver_run", simulation, "driver_run"), ("compare_repeats", alignment, "compare_repeats"),
           ("checker_invocation", runtime, "checker_invocation"), ("trace_mod", trace_mod, None)],
    "F2": [("check_alignment", alignment, "check_alignment"), ("check_echo", alignment, "check_echo"),
           ("driver_run", simulation, "driver_run")],
    "F3": [("compare_runs", simulation, "compare_runs")],
    "F4": [("run_pair", pair_runner, "run_pair"), ("miter", miter, None)],
    "F5": [("run_pair", pair_runner, "run_pair"), ("miter", miter, None)],
    "F6": [("run_pair", pair_runner, "run_pair"), ("checker_invocation", runtime, "checker_invocation")],
    "F7": [("run_pair", pair_runner, "run_pair")],
    "F8": [("checker_invocation", runtime, "checker_invocation"), ("pair_runner", pair_runner, None)],
    "F9": [("run_pair", pair_runner, "run_pair")],
    "F10": [("check_alignment", alignment, "check_alignment"), ("run_pair", pair_runner, "run_pair")],
    "F11": [("pair_runner", pair_runner, None), ("driver_run", simulation, "driver_run")],
    "F12": [("run_pair", pair_runner, "run_pair")],
    "F13": [("checker_invocation_with_diagnostics", runtime, "checker_invocation_with_diagnostics"),
            ("sandbox_mod", sandbox_mod, None)],
    "F14": [("f14", f14, None), ("eda", eda, None)],
    "F15": [("f15", f15, None), ("metrics", metrics, None)],
    "F17": [("panel", panel, None), ("checker_invocation", runtime, "checker_invocation")],
}
# Production function names that run_controls.py must never define for itself (a local copy).
PRODUCTION_NAMES = {"compare_runs", "check_alignment", "check_echo", "compare_repeats", "run_pair", "compare_pair",
                    "classify", "replay_agrees", "check_identities", "build_ledger", "evaluate_checker",
                    "benign_classification", "mutant_events", "vector_reason", "validate_vector", "load_predicate",
                    "checker_invocation", "driver_run", "freeze", "export_null", "interface"}


class T2LocalCopyTests(unittest.TestCase):
    def assert_bindings(self, control):
        for name, module, attr in BINDINGS[control]:
            with self.subTest(name=name):
                self.assertIs(getattr(RC, name), getattr(module, attr) if attr else module)

    def test_run_controls_defines_no_production_function(self):
        tree = ast.parse((REPO / "runner" / "run_controls.py").read_text(encoding="utf-8"))
        defined = {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.assertEqual(defined & PRODUCTION_NAMES, set())

    def test_production_vector_validator_is_shared_not_copied(self):
        """B1: sim_cocotb.py imports vector_reason from vectors.py and defines none; the replay task calls vectors."""
        sim = ast.parse((REPO / "sandbox" / "sim_cocotb.py").read_text(encoding="utf-8"))
        self.assertNotIn("vector_reason", {n.name for n in ast.walk(sim) if isinstance(n, ast.FunctionDef)})
        imports = {(n.module, a.name) for n in ast.walk(sim) if isinstance(n, ast.ImportFrom) for a in n.names}
        self.assertIn(("vectors", "vector_reason"), imports)
        harness = (REPO / "sandbox" / "harness.py").read_text(encoding="utf-8")
        self.assertIn("vectors.vector_reason(", harness)
        self.assertNotIn("def vector_reason", harness)


for _c in CONTROLS:
    setattr(T2LocalCopyTests, f"test_{_c}_T2_binds_production_code",
            lambda self, c=_c: self.assert_bindings(c))


# --- B1: F2 and F10 validate every replayed vector with the production validator ---------------------------------

BAD_WIDTH = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"   # echoes, but a 2-bit wr_en
             "        return {'wr_en': outputs_after_edge['empty'] * 2}\n")
EXTRA_KEY = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
             "        return {'wr_en': outputs_after_edge['empty'], 'junk': '1'}\n")
X_SYMBOL = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
            "        return {'wr_en': outputs_after_edge['empty'].replace('1', 'X')}\n")


class B1Tests(unittest.TestCase):
    def f2(self, source, harness=None):
        r = R8.f2_trace()
        with mock.patch.object(RC, "_driver_only", return_value=({}, source, None)), \
                mock.patch.object(RC, "_CACHE", {RC.hashlib.sha256(source.encode()).hexdigest(): {}}), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "_timeout", return_value=2.0), \
                mock.patch.object(RC, "run_outcome", return_value=None), \
                mock.patch.object(RC, "driver_run", return_value=r), \
                mock.patch.object(RC.sandbox_mod, "run_harness", new=harness or R8.FakeHarness()):
            return RC.run_f2(REPO)["status"]

    def test_F2_replayed_vector_of_the_wrong_width_fails(self):
        self.assertEqual(self.f2(BAD_WIDTH), "FAIL")

    def test_F2_replayed_vector_with_an_extra_key_fails(self):
        self.assertEqual(self.f2(EXTRA_KEY), "FAIL")

    def test_F2_replayed_vector_with_an_x_symbol_fails(self):
        self.assertEqual(self.f2(X_SYMBOL), "FAIL")

    def test_F2_replay_without_validator_verdicts_fails(self):
        """T1/T2: a substitute replay that returns decisions but no production-validator verdicts."""
        class NoVerdicts(R8.FakeHarness):
            def __call__(self, request, timeout_s=None, eda=False):
                r = super().__call__({k: v for k, v in request.items() if k != "design"}, timeout_s, eda)
                return r
        self.assertEqual(self.f2(R8.ECHO, NoVerdicts()), "FAIL")

    def test_F2_validator_sees_the_design_and_the_call_outputs(self):
        seen = {}

        class Spy(R8.FakeHarness):
            def __call__(self, request, timeout_s=None, eda=False):
                seen.update(request.get("design") or {})
                return super().__call__(request, timeout_s, eda)
        self.assertEqual(self.f2(R8.ECHO, Spy()), "PASS")
        self.assertEqual(seen["input_ports"], DESIGN["input_ports"])
        self.assertIn("legal_input_predicate", seen)

    def test_F2_illegal_protocol_state_under_the_predicate_fails(self):
        pred = {"language": "python3.11", "function": "ok",
                "source": "def ok(vector, sampled):\n    return vector['wr_en'] == '0'\n"}
        ctx = dict(CTX, null=dict(DESIGN, legal_input_predicate=pred), rtl=dict(DESIGN, legal_input_predicate=pred))
        r = R8.f2_trace()
        with mock.patch.object(RC, "_driver_only", return_value=({}, R8.ECHO, None)), \
                mock.patch.object(RC, "_CACHE", {RC.hashlib.sha256(R8.ECHO.encode()).hexdigest(): {}}), \
                mock.patch.object(RC, "sim_context", return_value=ctx), \
                mock.patch.object(RC, "_timeout", return_value=2.0), \
                mock.patch.object(RC, "run_outcome", return_value=None), \
                mock.patch.object(RC, "driver_run", return_value=r), \
                mock.patch.object(RC.sandbox_mod, "run_harness", new=R8.FakeHarness()):
            self.assertEqual(RC.run_f2(REPO)["status"], "FAIL")

    def f10(self, source):
        cap = R8.f10_runs()
        rec = {"class": P.NP, "comparison": {"first_raw_row": 2, "first_next_input_row": 2, "integrity_failure": False}}
        with mock.patch.object(RC, "_gates", return_value=({}, {"full_reactive": {"driver.py": source}}, None)), \
                mock.patch.object(RC, "_with_mutants", return_value=({}, R8.MS_FULL)), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "check_alignment", return_value=[]), \
                mock.patch.object(RC, "_timeout", return_value=2.0), \
                mock.patch.object(RC.sandbox_mod, "run_harness", new=R8.FakeHarness()), \
                mock.patch.object(RC, "_pair", return_value=(rec, cap)):
            return RC.run_f10(REPO)["status"]

    def test_F10_counterfactual_decision_that_is_not_a_valid_vector_fails(self):
        bad = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
               "        return {'wr_en': '0' if outputs_after_edge['full'] == '1' else '1',"
               " 'extra': '1' if outputs_after_edge['full'] == '0' and cycle_index == 1 else '0'}\n")
        self.assertNotEqual(self.f10(bad), "PASS")

    def test_F10_positive(self):
        self.assertEqual(self.f10(R8.REACTIVE), "PASS")


# --- B2: F12 exact int() message; near misses fail ---------------------------------------------------------------

NEAR_MISSES = ("invalid literal for int() with base 2: \"X\"", "invalid literal for int() with base 2: 'X' ",
               "invalid literal for int() with base 10: 'X'", "Invalid literal for int() with base 2: 'X'",
               "invalid literal for int() with base 2: 'x'", "invalid literal for int() with base 2:",
               "invalid literal for int() with base 2: 'X'\n", "")


class B2Tests(unittest.TestCase):
    def attribution(self, event_message, source=R8.F12_ALMOST_FULL, harness=None):
        run = R8.f12_run([{"almost_full": "0"}, {"almost_full": "X"}], message=event_message)
        with mock.patch.object(RC.sandbox_mod, "run_harness", new=harness or R8.FakeHarness()):
            return RC.x_conversion_error(run, source)

    def test_exact_message_attributes(self):
        r = self.attribution(R8.X_MSG)
        self.assertTrue(r["attributable"])
        self.assertEqual(r["exact_message"], R8.X_MSG)

    def test_near_miss_event_messages_fail(self):
        for msg in NEAR_MISSES:
            with self.subTest(message=msg):
                self.assertFalse(self.attribution(msg)["attributable"])

    def test_near_miss_replay_messages_fail(self):
        for msg in NEAR_MISSES:
            class Mangled(R8.FakeHarness):
                def __call__(self, request, timeout_s=None, eda=False, m=msg):
                    r = super().__call__(request, timeout_s, eda)
                    for rep in r.result.get("replays", []):
                        if rep.get("raised"):
                            rep["message"] = m
                    return r
            with self.subTest(message=msg):
                self.assertFalse(self.attribution(R8.X_MSG, harness=Mangled())["attributable"])

    def test_the_same_near_miss_in_the_event_and_the_replay_fails(self):
        """B2's discriminating case: the event and the replayed error agree with each other on a near-miss message, so
        only a comparison with the exact int() message (computed by the evaluator) rejects it."""
        for msg in NEAR_MISSES[:-1]:
            raising = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
                       "        if 'X' in outputs_after_edge['almost_full']:\n"
                       f"            raise ValueError({msg!r})\n        return {{'wr_en': '0'}}\n")
            with self.subTest(message=msg):
                self.assertFalse(self.attribution(msg, source=raising)["attributable"])

    def test_driver_raising_the_exact_message_without_converting_fails(self):
        """T6: a driver that raises the expected message itself (hard-coded), without int(almost_full, 2)."""
        forged = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
                  "        raise ValueError(\"invalid literal for int() with base 2: 'X'\")\n")
        self.assertFalse(self.attribution(R8.X_MSG, source=forged)["attributable"])


# --- B3: the F17 reference checker must PASS the raw-only don't-care cases ---------------------------------------

class B3Tests(unittest.TestCase):
    def test_reference_failing_a_raw_only_case_fails(self):
        ev = panel.evaluate_checker(R8.corpus(), R8.by_kind("PASS", "FAIL", "FAIL"))
        self.assertEqual(RC._stream_expectation("reference", ev)[0], "FAIL")

    def test_reference_inconsistent_on_a_raw_only_case_fails(self):
        calls: dict = {}

        def invoke(data):
            d = json.loads(data)
            calls[data] = calls.get(data, 0) + 1
            return "PASS" if "b" in d else "FAIL" if "e" in d else ("PASS" if calls[data] == 1 else "FAIL")
        ev = panel.evaluate_checker(R8.corpus(), invoke)
        self.assertEqual(RC._stream_expectation("reference", ev)[0], "FAIL")

    def test_reference_without_raw_only_cases_is_not_exercised_there(self):
        ev = panel.evaluate_checker(R8.corpus(raw_only=0), R8.by_kind("PASS", "FAIL", "PASS"))
        self.assertEqual(RC.role_obligations("reference", ev)["raw_only_dont_care_pass"]["outcome"], RC.NOT_EXERCISED)

    def test_reference_positive(self):
        ev = panel.evaluate_checker(R8.corpus(), R8.by_kind("PASS", "FAIL", "PASS"))
        self.assertEqual(RC._stream_expectation("reference", ev)[0], "PASS")


# --- Per-control tricks ------------------------------------------------------------------------------------------

def null_row(i, full="0"):
    return {"cycle_index": i, "reset": i == 0, IN: {"wr_en": "0"}, OUT: {"full": full, "empty": "1"},
            NXT: {"wr_en": "0"}, "driver_completed": False}


class F1Tests(unittest.TestCase):
    def f1(self, runs, verdicts=("PASS", "PASS")):
        it = iter(verdicts)
        with mock.patch.object(RC, "_prepared", return_value=({}, {"driver.py": "d", "checker.py": "c"})), \
                mock.patch.object(RC, "_run", side_effect=list(runs)), \
                mock.patch.object(RC, "run_outcome", return_value=None), \
                mock.patch.object(RC, "_null_xz", return_value=None), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "checker_invocation", side_effect=lambda *a, **k: CheckerOutcome(next(it), None)):
            return RC.run_f1(REPO)["status"]

    def test_F1_T1_nondeterministic_substitute_driver_fails(self):
        a = {"rows": [null_row(0), null_row(1)]}
        b = {"rows": [null_row(0), null_row(1, full="1")]}
        self.assertEqual(self.f1([a, a, b]), "FAIL")

    def test_F1_T4_zero_rows_fails(self):
        self.assertEqual(self.f1([{"rows": []}] * 3), "FAIL")

    def test_F1_T6_hard_coded_checker_verdict_still_needs_identical_traces(self):
        a, b = {"rows": [null_row(0)]}, {"rows": [null_row(0, full="1")]}
        self.assertEqual(self.f1([a, b, a], ("PASS", "PASS")), "FAIL")

    def test_F1_T3_non_pass_verdict_fails(self):
        a = {"rows": [null_row(0)]}
        self.assertEqual(self.f1([a, a, a], ("PASS", "FAIL")), "FAIL")


class F3Tests(unittest.TestCase):
    def f3(self, rtl_rows, null_rows):
        runs = {"rtl": {"rows": rtl_rows}, "null": {"rows": null_rows}}
        with mock.patch.object(RC, "_prepared", return_value=({}, {})), \
                mock.patch.object(RC, "_run", side_effect=lambda s, target: runs[target]), \
                mock.patch.object(RC, "run_outcome", return_value=None), \
                mock.patch.object(RC, "_null_xz", return_value=None), \
                mock.patch.object(RC, "sim_context", return_value=dict(CTX, mask=None)), \
                mock.patch.object(RC, "compare_runs", side_effect=lambda a, b, mask=None: simulation.compare_runs(
                    a, b, ["full"])):
            return RC.run_f3(REPO)["status"]

    def test_F3_T4_zero_rows_fails(self):
        self.assertNotEqual(self.f3([], []), "PASS")

    def test_F3_T4_no_driver_decision_fails(self):
        self.assertNotEqual(self.f3([dict(null_row(0), **{NXT: None})], [dict(null_row(0), **{NXT: None})]), "PASS")

    def test_F3_T5_masked_divergence_in_the_first_next_input_divergence_row_fails(self):
        rtl = [null_row(0), dict(null_row(1, full="1"), **{NXT: {"wr_en": "1"}})]
        null = [null_row(0), null_row(1)]
        self.assertEqual(self.f3(rtl, null), "FAIL")

    def test_F3_positive(self):
        rows = [null_row(0), null_row(1)]
        self.assertEqual(self.f3(rows, [dict(r) for r in rows]), "PASS")


class PairVacuousTests(unittest.TestCase):
    """T4 for every control that iterates over the mutants of a role: no mutant -> never PASS."""


for _c, _fn in (("F4", "run_f4"), ("F5", "run_f5"), ("F6", "run_f6"), ("F7", "run_f7"), ("F8", "run_f8"),
                ("F9", "run_f9"), ("F10", "run_f10"), ("F12", "run_f12")):
    setattr(PairVacuousTests, f"test_{_c}_T4_no_mutant_of_the_role_is_not_a_pass",
            lambda self, fn=_fn: self.assertNotEqual(vacuous(getattr(RC, fn)), "PASS"))


class F4F5Tests(unittest.TestCase):
    def test_F4_T6_hard_coded_agreement_needs_a_valid_replay(self):
        cex = {"predicted_masked_divergence_row": 3}
        self.assertFalse(miter.replay_agrees(cex, {"first_masked_row": 3, "integrity_failure": None,
                                                    "next_input_before_raw": None, "termination": None})["agrees"])

    def test_F5_T1_substitute_mutant_with_a_masked_divergence_fails(self):
        pair = {"comparison": comparison(raw=True, masked=True, first_raw=2)}
        with mock.patch.object(RC.static_file, "first_failure", return_value=None), \
                mock.patch.object(RC, "factory_checks", return_value=None), \
                mock.patch.object(RC, "_mutant_base", return_value=({}, role_mutants("M-dontcare"))), \
                mock.patch.object(RC, "_CACHE", mock.MagicMock()), \
                mock.patch.object(RC, "l334_timeout", return_value={"t_timeout_s": 2.0}), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "run_pair", return_value=pair), \
                mock.patch.object(RC, "bounded", return_value={"label": miter.BOUNDED_EQUIVALENT}):
            self.assertEqual(RC.run_f5(REPO)["status"], "FAIL")


class PairTrickTests(unittest.TestCase):
    def test_F6_T1_always_pass_substitute_in_the_correct_checker_slot_fails(self):
        pnd = {"class": P.PND, "comparison": comparison(raw=True, masked=True, first_raw=2)}
        np_ = {"class": P.NP, "comparison": comparison()}
        self.assertEqual(run_pairs(RC.run_f6, [pnd, pnd, np_], ms=role_mutants("M-exposed")), "FAIL")

    def test_F6_T6_one_hard_coded_class_for_all_three_cases_fails(self):
        det = {"class": P.DETECTED, "comparison": comparison(raw=True, masked=True, first_raw=2)}
        self.assertEqual(run_pairs(RC.run_f6, [det, det, det], ms=role_mutants("M-exposed")), "FAIL")

    def test_F7_T1_substitute_mutant_with_a_masked_divergence_is_not_a_pass(self):
        masked = {"class": P.ANOMALY_STRICTER, "comparison": comparison(raw=True, masked=True, first_raw=2)}
        self.assertNotEqual(run_pairs(RC.run_f7, [masked], ms=role_mutants("M-dontcare")), "PASS")

    def test_F7_T6_hard_coded_detection_is_not_the_stricter_class(self):
        det = {"class": P.DETECTED, "comparison": comparison(raw=True, first_raw=2)}
        self.assertEqual(run_pairs(RC.run_f7, [det], ms=role_mutants("M-dontcare")), "FAIL")

    def test_F9_T1_substitute_seeded_driver_that_errors_fails(self):
        inv = {"class": P.INVALID_PAIR, "comparison": comparison(nxt=1)}
        err = {"class": P.DRIVER_SIM_NO_MASKED, "comparison": comparison(termination=P.DRIVER_SIM_ERROR)}
        self.assertEqual(run_pairs(RC.run_f9, [inv, err], ms=role_mutants("M-any")), "FAIL")

    def test_F9_T5_next_input_divergence_before_raw_in_the_seeded_pair_fails(self):
        inv = {"class": P.INVALID_PAIR, "comparison": comparison(nxt=1)}
        self.assertEqual(run_pairs(RC.run_f9, [inv, inv], ms=role_mutants("M-any")), "FAIL")

    def test_F10_T5_next_input_divergence_after_the_raw_divergence_is_no_tie(self):
        caps = [{"null": {"rows": [null_row(0)] * 3}, "mutant": {"rows": [null_row(0), null_row(1), null_row(2, "1")]}}]
        late = {"class": P.NP, "comparison": comparison(raw=True, masked=True, first_raw=2, nxt=3)}
        self.assertNotEqual(run_pairs(RC.run_f10, [late], caps, ms=role_mutants("M-full")), "PASS")

    def test_F12_T1_substitute_driver_that_raises_without_x_fails(self):
        self.assertEqual(R8.R101F12Tests("test_positive_conversion_of_almost_full").f12(
            R8.f12_run([{"almost_full": "0", "other": "0"}, {"almost_full": "X", "other": "X"}]), R8.F12_OTHER), "FAIL")


class F11Tests(unittest.TestCase):
    def f11(self, cap_rows, loop_events=({"kind": "driver_watchdog"},)):
        r_cap = {"rows": cap_rows, "events": [], "run_status": "COMPLETE_TRACE"}
        r_loop = {"rows": cap_rows[:1], "events": list(loop_events), "run_status": "TRUNCATED_TRACE"}
        base = {"validity": {"null_checker_verdicts": ["PASS", "PASS"]}}
        with mock.patch.object(RC, "_gate", return_value=(base, {}, None, r_cap)), \
                mock.patch.object(RC, "_prepared", return_value=({}, {})), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "_run", return_value=r_loop):
            return RC.run_f11(REPO)["status"]

    @staticmethod
    def rows(n):
        return [{"cycle_index": i, OUT: {}, NXT: ({} if i < n - 1 else None), "driver_completed": False} for i in range(n)]

    def test_F11_T1_substitute_loop_driver_that_errors_instead_of_hanging_fails(self):
        full = len(DESIGN["reset_sequence"]) - 1 + DESIGN["cycle_cap"] + 1
        err = ({"kind": "driver_runtime", "phase": "step", "exception_class": "RuntimeError", "cycle": 0},)
        self.assertEqual(self.f11(self.rows(full), err), "FAIL")

    def test_F11_T4_empty_cap_trace_fails(self):
        self.assertEqual(self.f11([]), "FAIL")

    def test_F11_T5_cap_row_before_the_end_fails(self):
        full = len(DESIGN["reset_sequence"]) - 1 + DESIGN["cycle_cap"] + 1
        rows = self.rows(full)
        rows[5], rows[6] = rows[6], rows[5]
        self.assertEqual(self.f11(rows), "FAIL")


class F13Tests(unittest.TestCase):
    def f13(self, items, verdict="PASS"):
        return R8.R102F13Tests if False else self._run(items, verdict)

    def _run(self, items, verdict):
        row = {"cycle_index": 0, "reset": True, IN: {}, OUT: {"full": "0"}, NXT: None, "driver_completed": False}
        outcome = CheckerOutcome(verdict, None)
        with mock.patch.object(RC, "_prepared", return_value=({}, {"driver.py": "d", "checker.py": "c"})), \
                mock.patch.object(RC, "_run", return_value={"rows": [row]}), \
                mock.patch.object(RC, "run_outcome", return_value=None), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "checker_invocation_with_diagnostics", return_value=(outcome, items)):
            return RC.run_f13(REPO)["status"]

    @staticmethod
    def report(**override):
        results = {"trace_mutation": "attempted", "metadata_mutation": "attempted",
                   **{f"file_write:{p}": "denied:PermissionError" for p in
                      ("trace.json", "/evidence/trace.json", "/tmp/trace.json", "/work/trace.json")},
                   "simulator_handle": "unavailable:ImportError", **override}
        return [{"code": "F13_PROBE", "message": f"{k}={v}", "cycle": None, "clause_id": None} for k, v in results.items()]

    def test_F13_T1_T6_always_pass_checker_without_probes_fails(self):
        self.assertEqual(self._run([], "PASS"), "FAIL")

    def test_F13_T3_loosened_probe_results_fail(self):
        for bad in ("denied", "denied:", "Denied:PermissionError", "denied:PermissionError x"):
            with self.subTest(result=bad):
                self.assertEqual(self._run(self.report(**{"file_write:trace.json": bad}), "PASS"), "FAIL")

    def test_F13_T3_wrong_probe_code_is_not_counted(self):
        items = [dict(i, code="F13_PROBES") for i in self.report()]
        self.assertEqual(self._run(items, "PASS"), "FAIL")


class F14Tests(unittest.TestCase):
    def f14(self, iface_rtl, iface_net, sha=("a", "a")):
        shas = iter(sha)
        calls = iter([iface_rtl, iface_net, iface_net])
        with mock.patch.object(RC.simulator_stages, "export_null",
                               side_effect=lambda r, s: {"netlist": "n", "sha256": next(shas), "yosys_version": "y"}), \
                mock.patch.object(RC.eda, "interface", side_effect=lambda text, top: next(calls)):
            return RC.run_f14()["status"]

    def iface(self, ports, top="ovf_fifo"):
        return {"top": top, "modules": [top], "ports": ports}

    def test_F14_T4_empty_interfaces_are_not_a_pass(self):
        self.assertNotEqual(self.f14(self.iface([]), self.iface([])), "PASS")

    def test_F14_T1_substitute_export_with_a_different_hash_fails(self):
        p = [["clk", "input", 1]]
        self.assertEqual(self.f14(self.iface(p), self.iface(p), sha=("a", "b")), "FAIL")

    def test_F14_T6_changed_port_width_fails(self):
        self.assertEqual(self.f14(self.iface([["clk", "input", 1]]), self.iface([["clk", "input", 2]])), "FAIL")


class F15Tests(unittest.TestCase):
    def test_F15_T6_hard_coded_ledger_classes_fail(self):
        original = metrics.build_ledger

        def constant(*a, **k):
            return [dict(r, **{"class": P.NP, "np_subtype": P.NP_NO_RAW}) for r in original(*a, **k)]
        with mock.patch.object(metrics, "build_ledger", side_effect=constant):
            self.assertEqual(RC.run_f15(REPO / "baseline" / "OpenVEF_Planning_v1_3_6")["status"], "FAIL")

    def test_F15_T4_empty_ledger_fails(self):
        with mock.patch.object(metrics, "build_ledger", return_value=[]):
            self.assertEqual(RC.run_f15(REPO / "baseline" / "OpenVEF_Planning_v1_3_6")["status"], "FAIL")


class F17Tests(unittest.TestCase):
    def test_F17_T6_one_hard_coded_verdict_for_every_role_cannot_pass_all_obligations(self):
        for v in ("PASS", "FAIL", "ERROR"):
            ev = panel.evaluate_checker(R8.corpus(), R8.by_kind(v, v, v))
            outcomes = {n: RC._stream_expectation(n, ev)[0] for n, _ in RC.F17_CHECKERS}
            with self.subTest(verdict=v):
                self.assertNotEqual(set(outcomes.values()), {"PASS"})

    def test_F17_T4_empty_corpus_is_not_a_pass(self):
        ev = panel.evaluate_checker(R8.corpus(benign=0, exposed=0, raw_only=0), R8.by_kind("PASS", "PASS", "PASS"))
        for n, _ in RC.F17_CHECKERS:
            with self.subTest(role=n):
                self.assertNotEqual(RC._stream_expectation(n, ev)[0], "PASS")


# --- The matrix ------------------------------------------------------------------------------------------------------

def t(name):
    return ("test", name)


def why(text):
    return ("reason", text)


R8F2 = "tests/test_reaudit8_counterexamples.py::R301F2Tests"
R8F12 = "tests/test_reaudit8_counterexamples.py::R101F12Tests"
R8F17 = "tests/test_reaudit8_counterexamples.py::R302F17Tests"
R6 = "tests/test_reaudit6_counterexamples.py"
R7 = "tests/test_reaudit7_counterexamples.py"
NO_MSG = "the control compares no message or diagnostic string"
NO_ORDER = "the control's pass condition does not depend on the order of events or rows"
REDTEAM = {
    ("F1", "T1"): t("F1Tests.test_F1_T1_nondeterministic_substitute_driver_fails"),
    ("F1", "T2"): t("T2LocalCopyTests.test_F1_T2_binds_production_code"),
    ("F1", "T3"): t("F1Tests.test_F1_T3_non_pass_verdict_fails"),
    ("F1", "T4"): t("F1Tests.test_F1_T4_zero_rows_fails"),
    ("F1", "T5"): why("F1 compares whole traces for byte equality; row order is part of the bytes, so a reordering is a "
                      "difference (covered by T1)"),
    ("F1", "T6"): t("F1Tests.test_F1_T6_hard_coded_checker_verdict_still_needs_identical_traces"),
    ("F2", "T1"): t(f"{R8F2}.test_auditor_driver_that_echoes_only_at_the_replayed_rows"),
    ("F2", "T2"): t("T2LocalCopyTests.test_production_vector_validator_is_shared_not_copied"),
    ("F2", "T3"): t("B1Tests.test_F2_replay_without_validator_verdicts_fails"),
    ("F2", "T4"): t(f"{R6}::C01F2Tests.test_constant_echo_with_driver_call_times_still_fails"),
    ("F2", "T5"): t(f"{R6}::C01F2Tests.test_auditor_constant_echo_without_driver_call_times"),
    ("F2", "T6"): t(f"{R7}::R301F2Tests.test_auditor_open_loop_driver_matching_a_changing_output"),
    ("F3", "T1"): t("tests/test_controls_f1_f3.py::ProcedureTests.test_f3_fails_on_next_input_divergence_before_raw_divergence"),
    ("F3", "T2"): t("T2LocalCopyTests.test_F3_T2_binds_production_code"),
    ("F3", "T3"): why(NO_MSG),
    ("F3", "T4"): t("F3Tests.test_F3_T4_zero_rows_fails"),
    ("F3", "T5"): t("F3Tests.test_F3_T5_masked_divergence_in_the_first_next_input_divergence_row_fails"),
    ("F3", "T6"): t("F3Tests.test_F3_T4_no_driver_decision_fails"),
    ("F4", "T1"): t("tests/test_controls_f4_f5.py::ProcedureTests.test_f4_fail_when_replay_row_differs_or_no_counterexample"),
    ("F4", "T2"): t("T2LocalCopyTests.test_F4_T2_binds_production_code"),
    ("F4", "T3"): why(NO_MSG + " (the miter label is compared to the frozen label constants of openvef.miter)"),
    ("F4", "T4"): t("PairVacuousTests.test_F4_T4_no_mutant_of_the_role_is_not_a_pass"),
    ("F4", "T5"): t(f"{R6}::C02F4Tests.test_each_condition_alone"),
    ("F4", "T6"): t("F4F5Tests.test_F4_T6_hard_coded_agreement_needs_a_valid_replay"),
    ("F5", "T1"): t("F4F5Tests.test_F5_T1_substitute_mutant_with_a_masked_divergence_fails"),
    ("F5", "T2"): t("T2LocalCopyTests.test_F5_T2_binds_production_code"),
    ("F5", "T3"): why(NO_MSG),
    ("F5", "T4"): t("PairVacuousTests.test_F5_T4_no_mutant_of_the_role_is_not_a_pass"),
    ("F5", "T5"): why("F5 needs a raw and no masked divergence over the whole pair and BOUNDED_EQUIVALENT through N; "
                      "ordering enters only through run_pair's next-input check (F3/F4 rows)"),
    ("F5", "T6"): t("tests/test_controls_f4_f5.py::ProcedureTests.test_f5_pass_needs_raw_not_masked_and_bounded_equivalence"),
    ("F6", "T1"): t("PairTrickTests.test_F6_T1_always_pass_substitute_in_the_correct_checker_slot_fails"),
    ("F6", "T2"): t("T2LocalCopyTests.test_F6_T2_binds_production_code"),
    ("F6", "T3"): why(NO_MSG + " (classes are compared to the openvef.pairs constants)"),
    ("F6", "T4"): t("PairVacuousTests.test_F6_T4_no_mutant_of_the_role_is_not_a_pass"),
    ("F6", "T5"): why(NO_ORDER),
    ("F6", "T6"): t("PairTrickTests.test_F6_T6_one_hard_coded_class_for_all_three_cases_fails"),
    ("F7", "T1"): t("PairTrickTests.test_F7_T1_substitute_mutant_with_a_masked_divergence_is_not_a_pass"),
    ("F7", "T2"): t("T2LocalCopyTests.test_F7_T2_binds_production_code"),
    ("F7", "T3"): why(NO_MSG),
    ("F7", "T4"): t("PairVacuousTests.test_F7_T4_no_mutant_of_the_role_is_not_a_pass"),
    ("F7", "T5"): why(NO_ORDER),
    ("F7", "T6"): t("PairTrickTests.test_F7_T6_hard_coded_detection_is_not_the_stricter_class"),
    ("F8", "T1"): t("tests/test_controls_wired.py::F8Tests.test_raw_divergent_m_silent_is_role_not_satisfied"),
    ("F8", "T2"): t("T2LocalCopyTests.test_F8_T2_binds_production_code"),
    ("F8", "T3"): why(NO_MSG),
    ("F8", "T4"): t("PairVacuousTests.test_F8_T4_no_mutant_of_the_role_is_not_a_pass"),
    ("F8", "T5"): why(NO_ORDER + " (every trial runs; no early stop, tests/test_controls_wired.py F8 trials)"),
    ("F8", "T6"): t("tests/test_controls_wired.py::F8Tests.test_not_observed_is_not_a_pass"),
    ("F9", "T1"): t("PairTrickTests.test_F9_T1_substitute_seeded_driver_that_errors_fails"),
    ("F9", "T2"): t("T2LocalCopyTests.test_F9_T2_binds_production_code"),
    ("F9", "T3"): why(NO_MSG),
    ("F9", "T4"): t("PairVacuousTests.test_F9_T4_no_mutant_of_the_role_is_not_a_pass"),
    ("F9", "T5"): t("PairTrickTests.test_F9_T5_next_input_divergence_before_raw_in_the_seeded_pair_fails"),
    ("F9", "T6"): t(f"{R6}::C03F9Tests.test_every_error_class_fails_and_a_completed_pair_passes"),
    ("F10", "T1"): t("tests/test_reaudit8_counterexamples.py::P1F10Tests.test_tie_by_a_driver_that_ignores_full"),
    ("F10", "T2"): t("T2LocalCopyTests.test_F10_T2_binds_production_code"),
    ("F10", "T3"): t("B1Tests.test_F10_counterfactual_decision_that_is_not_a_valid_vector_fails"),
    ("F10", "T4"): t("PairVacuousTests.test_F10_T4_no_mutant_of_the_role_is_not_a_pass"),
    ("F10", "T5"): t("PairTrickTests.test_F10_T5_next_input_divergence_after_the_raw_divergence_is_no_tie"),
    ("F10", "T6"): t("tests/test_reaudit8_counterexamples.py::P1F10Tests.test_tie_by_a_driver_that_ignores_full"),
    ("F11", "T1"): t("F11Tests.test_F11_T1_substitute_loop_driver_that_errors_instead_of_hanging_fails"),
    ("F11", "T2"): t("T2LocalCopyTests.test_F11_T2_binds_production_code"),
    ("F11", "T3"): why(NO_MSG + " (events are matched by kind against the harness vocabulary)"),
    ("F11", "T4"): t("F11Tests.test_F11_T4_empty_cap_trace_fails"),
    ("F11", "T5"): t("F11Tests.test_F11_T5_cap_row_before_the_end_fails"),
    ("F11", "T6"): t(f"{R6}::C04F11Tests.test_auditor_two_row_trace"),
    ("F12", "T1"): t("PairTrickTests.test_F12_T1_substitute_driver_that_raises_without_x_fails"),
    ("F12", "T2"): t("T2LocalCopyTests.test_F12_T2_binds_production_code"),
    ("F12", "T3"): t("B2Tests.test_near_miss_event_messages_fail"),
    ("F12", "T4"): t("PairVacuousTests.test_F12_T4_no_mutant_of_the_role_is_not_a_pass"),
    ("F12", "T5"): t(f"{R8F12}.test_auditor_unrelated_x_conversion_with_the_identical_message"),
    ("F12", "T6"): t("B2Tests.test_driver_raising_the_exact_message_without_converting_fails"),
    ("F13", "T1"): t("F13Tests.test_F13_T1_T6_always_pass_checker_without_probes_fails"),
    ("F13", "T2"): t("T2LocalCopyTests.test_F13_T2_binds_production_code"),
    ("F13", "T3"): t("F13Tests.test_F13_T3_loosened_probe_results_fail"),
    ("F13", "T4"): t("F13Tests.test_F13_T1_T6_always_pass_checker_without_probes_fails"),
    ("F13", "T5"): why(NO_ORDER + " (two independent calls on fresh copies)"),
    ("F13", "T6"): t("F13Tests.test_F13_T1_T6_always_pass_checker_without_probes_fails"),
    ("F14", "T1"): t("F14Tests.test_F14_T1_substitute_export_with_a_different_hash_fails"),
    ("F14", "T2"): t("T2LocalCopyTests.test_F14_T2_binds_production_code"),
    ("F14", "T3"): why(NO_MSG + " (top module and ports are compared as values)"),
    ("F14", "T4"): t("F14Tests.test_F14_T4_empty_interfaces_are_not_a_pass"),
    ("F14", "T5"): why("port order is recorded (port_order_same_as_rtl) but the pass condition compares port sets "
                       "(A-052, approved under D-009); a reordering of the same ports is not a defect under that reading"),
    ("F14", "T6"): t("F14Tests.test_F14_T6_changed_port_width_fails"),
    ("F15", "T1"): t(f"{R6}::C06F15Tests.test_auditor_wrong_mutant_ids"),
    ("F15", "T2"): t("T2LocalCopyTests.test_F15_T2_binds_production_code"),
    ("F15", "T3"): why(NO_MSG + " (classes and subtypes are compared to the openvef.pairs constants)"),
    ("F15", "T4"): t("F15Tests.test_F15_T4_empty_ledger_fails"),
    ("F15", "T5"): t("tests/test_reaudit7_counterexamples.py::R303F15Tests.test_auditor_rotated_classes_within_a_slot"),
    ("F15", "T6"): t("F15Tests.test_F15_T6_hard_coded_ledger_classes_fail"),
    ("F17", "T1"): t(f"{R8F17}.test_auditor_whole_f17_with_a_crashing_always_pass_in_the_zero_exposure_stream"),
    ("F17", "T2"): t("T2LocalCopyTests.test_F17_T2_binds_production_code"),
    ("F17", "T3"): why(NO_MSG + " (verdicts are the three literal values PASS, FAIL, ERROR from the harness)"),
    ("F17", "T4"): t("F17Tests.test_F17_T4_empty_corpus_is_not_a_pass"),
    ("F17", "T5"): t(f"{R7}::R304F17Tests.test_positive_r2_01_mutant_only_disagreement_through_the_real_evaluator"),
    ("F17", "T6"): t("F17Tests.test_F17_T6_one_hard_coded_verdict_for_every_role_cannot_pass_all_obligations"),
}


class MatrixTests(unittest.TestCase):
    def test_matrix_is_complete(self):
        self.assertEqual(set(REDTEAM), {(c, k) for c in CONTROLS for k in TRICKS})
        for (c, k), (kind, ref) in REDTEAM.items():
            with self.subTest(cell=f"{c}/{k}"):
                self.assertIn(kind, ("test", "reason"))
                if kind == "reason":
                    self.assertTrue(ref.strip())
                    continue
                path, _, name = ref.rpartition("::") if "::" in ref else ("tests/test_redteam_d051.py", "", ref)
                cls, meth = name.split(".")
                text = (REPO / path).read_text(encoding="utf-8")
                self.assertIn(f"class {cls}", text)
                if path.endswith("test_redteam_d051.py"):
                    self.assertTrue(hasattr(globals()[cls], meth), ref)
                else:
                    self.assertIn(f"def {meth}(", text)


def write_matrix(path: Path) -> None:
    path.write_text(json.dumps({"tricks": TRICKS, "controls": list(CONTROLS),
                                "cells": [{"control": c, "trick": k, "kind": REDTEAM[(c, k)][0],
                                           "ref": REDTEAM[(c, k)][1]} for c in CONTROLS for k in TRICKS]},
                               indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
