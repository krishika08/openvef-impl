"""D-046: every implementation re-audit #7 counterexample (docs/reviews/implementation-reaudit7-gpt6-2026-11-29.md,
section 2 and the section 11 table) as a negative regression test. Each negative test calls only entry points that
exist in the audited #7 code (bundle 6a083229, build_commit 2af55ab), so that on that code it fails by assertion for
the behavioural reason, never by a missing name; the run on the #7 code with full tracebacks is
evidence/D046-negative-tests/. Tests named `test_positive_*` are positive controls and pass on both. Harness calls are
mocked with the auditor's constructed records, except the Docker-backed tests at the end (skipped without Docker)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "runner"))

import run_controls as RC  # noqa: E402
from openvef import f15 as F15  # noqa: E402
from openvef import metrics as MX  # noqa: E402
from openvef import pairs as P  # noqa: E402
from openvef import panel  # noqa: E402
from openvef import simulation as SIM  # noqa: E402
from openvef.stage_map import RTL_NULL_CONTROL_FAILURE, CheckerOutcome  # noqa: E402

OUT, IN, NXT = "outputs_after_edge_n", "inputs_consumed_at_edge_n", "next_inputs_scheduled_for_edge_n_plus_1"
DESIGN = {"reset_sequence": [{"wr_en": "0"}, {"wr_en": "0"}], "held_inputs": {}, "input_ports": {"wr_en": 1},
          "legal_input_predicate": "ALL_INPUTS_LEGAL",  # D-051 B1: the validator needs a predicate
          "cycle_cap": 64}
CTX = {"metadata": {"design_id": "d"}, "null": DESIGN, "rtl": DESIGN, "mask": [], "provisional": [],
       "cleared": ["cleared under DEV-001 (non-independent review saved)"], "record": {"file_sha256": {}}}
MS = {"exported": {"m": {"roles": ["M-any", "M-x", "M-exposed"], "design": {}}}}


def rows_of(spec):
    """[(consumed wr_en, output empty, next wr_en), ...] -> complete trace rows."""
    return [{"cycle_index": i, "reset": False, IN: {"wr_en": c}, OUT: {"empty": o}, NXT: ({"wr_en": n} if n else None),
             "driver_completed": False} for i, (c, o, n) in enumerate(spec)]


# --- 1. R3-02: compare_runs judges a row's outputs before that row's next-input decision ---------------------------

class R302CompareRunsTests(unittest.TestCase):
    """Protocol L166 "compare raw outputs before that row's next-input decision ... a same-input masked output
    divergence is a design halt"; L221."""

    def cmp(self, rtl, null):
        return SIM.compare_runs(rows_of(rtl), rows_of(null), ["empty"])

    def test_auditor_case_masked_divergence_in_the_row_of_the_first_next_input_divergence(self):
        rtl = [("0", "0", "0"), ("0", "1", "1"), ("1", "1", "1"), ("1", "1", "1"), ("1", "1", None)]
        null = [("0", "0", "0"), ("0", "0", "0"), ("0", "0", "0"), ("0", "0", "0"), ("0", "0", None)]
        self.assertEqual(self.cmp(rtl, null), RTL_NULL_CONTROL_FAILURE)

    def test_auditor_case_through_run_f3(self):
        rtl = [("0", "0", "0"), ("0", "1", "1"), ("1", "1", "1"), ("1", "1", "1"), ("1", "1", None)]
        null = [("0", "0", "0"), ("0", "0", "0"), ("0", "0", "0"), ("0", "0", "0"), ("0", "0", None)]
        runs = {"rtl": {"rows": rows_of(rtl)}, "null": {"rows": rows_of(null)}}
        with mock.patch.object(RC, "_prepared", return_value=({}, {})), \
                mock.patch.object(RC, "_run", side_effect=lambda s, target: runs[target]), \
                mock.patch.object(RC, "run_outcome", return_value=None), \
                mock.patch.object(RC, "_null_xz", return_value=None), \
                mock.patch.object(RC, "sim_context", return_value=dict(CTX, mask=None)), \
                mock.patch.object(RC, "compare_runs", side_effect=lambda a, b, mask=None: SIM.compare_runs(
                    a, b, ["empty"])):
            self.assertEqual(RC.run_f3(REPO)["status"], "FAIL")

    def test_positive_masked_divergence_before_the_first_next_input_divergence(self):
        rtl = [("0", "1", "0"), ("0", "1", "1"), ("1", "1", None)]
        null = [("0", "0", "0"), ("0", "0", "0"), ("0", "0", None)]
        self.assertEqual(self.cmp(rtl, null), RTL_NULL_CONTROL_FAILURE)

    def test_positive_masked_divergence_after_the_first_next_input_divergence_is_not_same_input(self):
        """Row 1: an unobserved output `dbg` differs (raw, not masked) and the decisions differ (output-first, valid);
        row 2: the observed `empty` differs, but the consumed inputs already differ, so it is not a same-input
        divergence."""
        def rows(dbg1, empty2, nxt1):
            spec = [({"empty": "0", "dbg": "0"}, "0", "0"), ({"empty": "0", "dbg": dbg1}, "0", nxt1),
                    ({"empty": empty2, "dbg": "0"}, nxt1, None)]
            return [{"cycle_index": i, "reset": False, IN: {"wr_en": c}, OUT: o, NXT: ({"wr_en": n} if n else None),
                     "driver_completed": False} for i, (o, c, n) in enumerate(spec)]
        self.assertIsNone(SIM.compare_runs(rows("1", "1", "1"), rows("0", "0", "0"), ["empty"]))
        self.assertEqual(SIM.compare_runs(rows("0", "1", "0"), rows("0", "0", "0"), ["empty"]),
                         RTL_NULL_CONTROL_FAILURE)  # same inputs throughout: the row-2 divergence counts


# --- 2. R1-01: F12 attribution names the X-valued almost_full at the error row ---------------------------------------

def f12_run(outputs_by_row, error_row=1, exc="ValueError", message=None):
    rows = [{"cycle_index": i, OUT: o, NXT: {}, "driver_completed": False} for i, o in enumerate(outputs_by_row)]
    event = {"kind": "driver_runtime", "phase": "step", "exception_class": exc, "cycle": error_row}
    if message is not None:
        event["exception_message"] = message
    return {"rows": rows, "reset_release_cycle": 1, "events": [event]}


X_MSG = "invalid literal for int() with base 2: 'X'"


# A test-local F12-style driver (not a control artifact): converts the sampled almost_full with int(s, 2).
F12_SRC = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
           "        int(outputs_after_edge['almost_full'], 2)\n        return {'wr_en': '0'}\n")


def pair_controls(fn, recs, caps, source=None):
    pairs = iter(zip(recs, caps))
    with mock.patch.object(RC, "_gates", return_value=({}, {"x_convert": {"driver.py": source or F12_SRC}}, None)), \
            mock.patch.object(RC, "_timeout", return_value=2.0), \
            mock.patch.object(RC.sandbox_mod, "run_harness", new=FakeHarness()), \
            mock.patch.object(RC, "_with_mutants", return_value=({}, MS)), \
            mock.patch.object(RC, "sim_context", return_value=CTX), \
            mock.patch.object(RC, "_pair", side_effect=lambda *a, **k: next(pairs)):
        return fn(REPO)


class R101F12Tests(unittest.TestCase):
    def f12(self, run):
        return pair_controls(RC.run_f12, [{"class": P.DRIVER_SIM_NO_MASKED, "comparison": {}}], [{"mutant": run}])

    def test_auditor_x_on_an_unrelated_port_and_an_unrelated_value_error(self):
        run = f12_run([{"almost_full": "0", "other": "0"}, {"almost_full": "0", "other": "X"}],
                      message="invalid literal for int() with base 2: 'not binary'")
        self.assertFalse(RC.x_conversion_error(run)["attributable"])
        self.assertEqual(self.f12(run)["status"], "FAIL")

    def test_unrelated_value_error_while_almost_full_is_x(self):
        run = f12_run([{"almost_full": "0"}, {"almost_full": "X"}],
                      message="invalid literal for int() with base 2: 'not binary'")
        self.assertFalse(RC.x_conversion_error(run)["attributable"])

    def test_earlier_x_then_a_later_unrelated_error(self):
        run = f12_run([{"almost_full": "0"}, {"almost_full": "X"}, {"almost_full": "0"}], error_row=2,
                      message="invalid literal for int() with base 2: 'not binary'")
        self.assertFalse(RC.x_conversion_error(run)["attributable"])
        self.assertEqual(self.f12(run)["status"], "FAIL")

    def test_value_error_without_a_reported_message(self):
        run = f12_run([{"almost_full": "0"}, {"almost_full": "X"}])
        self.assertFalse(RC.x_conversion_error(run)["attributable"])

    def test_positive_conversion_of_the_x_valued_almost_full(self):
        run = f12_run([{"almost_full": "0"}, {"almost_full": "X"}], message=X_MSG)
        with mock.patch.object(RC.sandbox_mod, "run_harness", new=FakeHarness()):  # D-047: attribution by replay
            self.assertTrue(RC.x_conversion_error(run, F12_SRC)["attributable"])
        self.assertEqual(self.f12(run)["status"], "PASS")


# --- 3. R3-03: F15 exact key -> class and key -> subtype ------------------------------------------------------------

class R303F15Tests(unittest.TestCase):
    def run_with(self, mutate):
        original = MX.build_ledger

        def ledger(*a, **k):
            return mutate(original(*a, **k))
        # run_f15 is the F15 control procedure in both versions (#7 and after D-046)
        with mock.patch.object(MX, "build_ledger", side_effect=ledger):
            return RC.run_f15(REPO / "baseline" / "OpenVEF_Planning_v1_3_6")

    def test_auditor_rotated_classes_within_a_slot(self):
        def rotate(rows):
            out, by_slot = [], {}
            for r in rows:
                by_slot.setdefault(r["slot"], []).append(r)
            for sid, rs in by_slot.items():
                shifted = rs[1:] + rs[:1]
                out += [dict(r, **{"class": s["class"], "np_subtype": s["np_subtype"]}) for r, s in zip(rs, shifted)]
            return out
        self.assertEqual(self.run_with(rotate)["status"], "FAIL")

    def test_swapped_np_subtype_only(self):
        def swap(rows):
            sub = {P.NP_NO_RAW: P.NP_RAW_ONLY, P.NP_RAW_ONLY: P.NP_NO_RAW}
            return [dict(r, np_subtype=sub.get(r["np_subtype"], r["np_subtype"])) for r in rows]
        self.assertEqual(self.run_with(swap)["status"], "FAIL")

    def test_positive_unaltered_ledger(self):
        self.assertEqual(self.run_with(lambda rows: rows)["status"], "PASS")


# --- 4. R3-04: F17 always-PASS and NA vs zero sensitivity per stream; 7. R2-01 through panel.evaluate_checker -------

def corpus(benign=2, exposed=1, raw_only=1):
    b = [{"bytes": f"benign-{i}".encode(), "scenario_id": f"s{i}", "target": "null", "sha256": ""} for i in range(benign)]
    cases = ([{"kind": panel.EXPOSED, "bytes": f"exp-{i}".encode(), "scenario_id": f"s{i}", "mutant": "m"}
              for i in range(exposed)]
             + [{"kind": panel.RAW_ONLY, "bytes": f"raw-{i}".encode(), "scenario_id": f"s{i}", "mutant": "m"}
                for i in range(raw_only)])
    return {"stream": "REACTIVE_RANDOM", "benign": b, "cases": cases, "Q": exposed, "B": benign}


def invoker(benign, mutant):
    seen: dict = {}

    def invoke(data: bytes) -> str:
        n = seen[data] = seen.get(data, 0) + 1
        v = benign if data.startswith(b"benign") else mutant
        return v[n - 1] if isinstance(v, tuple) else v
    return invoke


class R304F17Tests(unittest.TestCase):
    def test_auditor_checker_that_crashes_on_every_mutant_trace_is_not_always_pass(self):
        ev = panel.evaluate_checker(corpus(), invoker("PASS", "ERROR"))
        self.assertEqual((ev["benign"]["partition"], ev["mutant_events"]["PANEL_ERROR_EVENT"]),
                         (panel.PANEL_COMPATIBLE, 2))
        self.assertNotEqual(RC._stream_expectation("always_pass", ev)[0], "PASS")

    def test_empty_exposure_is_na_not_zero_sensitivity(self):
        ev = panel.evaluate_checker(corpus(exposed=0, raw_only=0), invoker("PASS", "PASS"))
        self.assertIsNone(ev["sensitivity"])
        self.assertNotEqual(RC._stream_expectation("always_pass", ev)[0], "PASS")
        self.assertNotEqual(RC._stream_expectation("reference", ev)[0], "PASS")

    def test_stream_without_raw_only_cases_does_not_establish_the_stricter_role(self):
        ev = panel.evaluate_checker(corpus(raw_only=0), invoker("PASS", "FAIL"))
        self.assertNotEqual(RC._stream_expectation("stricter_than_mask", ev)[0], "PASS")

    def test_always_fail_checker_in_the_stricter_than_mask_role(self):
        ev = panel.evaluate_checker(corpus(), invoker("FAIL", "FAIL"))
        self.assertNotEqual(RC._stream_expectation("stricter_than_mask", ev)[0], "PASS")

    def test_positive_true_always_pass_checker(self):
        ev = panel.evaluate_checker(corpus(), invoker("PASS", "PASS"))
        self.assertEqual(RC._stream_expectation("always_pass", ev)[0], "PASS")

    def test_positive_r2_01_mutant_only_disagreement_through_the_real_evaluator(self):
        """R2-01: benign all PASS, one exposed mutant PASS/FAIL: partition stays PANEL_COMPATIBLE (L435), one
        PANEL_ERROR_EVENT, and the nondeterministic role is NOT_OBSERVED (no benign PANEL_ERROR)."""
        ev = panel.evaluate_checker(corpus(raw_only=0), invoker("PASS", ("PASS", "FAIL")))
        self.assertEqual(ev["benign"]["partition"], panel.PANEL_COMPATIBLE)
        self.assertEqual(ev["mutant_events"]["PANEL_ERROR_EVENT"], 1)
        self.assertEqual(RC._stream_expectation("nondeterministic", ev)[0], RC.NOT_OBSERVED)


# --- 5. R3-01: F2 counterfactual dependency ---------------------------------------------------------------------------

ECHO = "class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n        return {'wr_en': outputs_after_edge['empty']}\n"
OPEN_LOOP = "class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n        return {'wr_en': str(cycle_index % 2)}\n"


def f2_trace(n=8):
    """Two reset rows (release at row 1); from row 1 the output `empty` alternates 1, 0, ... and wr_en follows it, so an
    open-loop driver returning cycle_index % 2 matches exactly (the auditor's construction)."""
    rows, ordering = [], []
    for i in range(n):
        empty = "0" if i == 0 else str(i % 2)
        consumed = {"wr_en": "0"} if i <= 1 else {"wr_en": rows[-1][NXT]["wr_en"]}
        rows.append({"cycle_index": i, "reset": i < 1, IN: consumed, OUT: {"empty": empty},
                     NXT: ({"wr_en": "0"} if i == 0 else {"wr_en": empty}) if i < n - 1 else None,
                     "driver_completed": False})
        t = {"row": i, "edge_ns": 10 * i, "sample_ns": 10 * i, "sample_phase": "ReadOnly", "drive_ns": 10 * i + 5}
        if i >= 1:
            t["driver_call_ns"] = 10 * i
        ordering.append(t)
    return {"rows": rows, "ordering": ordering, "run_status": "COMPLETE_TRACE", "events": []}


def production_reasons(design, steps, values):
    """sandbox/harness.py _vector_reasons, run in-process on the real sandbox/vectors.py (D-051 B1)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("openvef_sandbox_vectors", REPO / "sandbox" / "vectors.py")
    vectors = importlib.util.module_from_spec(spec)
    saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # never write a __pycache__ into sandbox/ (guard)
    try:
        spec.loader.exec_module(vectors)
    finally:
        sys.dont_write_bytecode = saved
    predicate = vectors.load_predicate(design.get("legal_input_predicate"))
    return [None if v == "COMPLETE" else vectors.vector_reason(v, design["input_ports"], predicate, dict(o),
                                                                design.get("driver_vector_keys"))
            for (_, o), v in zip(steps, values)]


class FakeHarness:
    """Stands in for the replay_steps harness task, running the given (test-local, non-artifact) driver source: one
    `steps` list, or several `replays`, each from a fresh Driver; a raise stops a replay and reports class and message."""

    def __init__(self):
        self.calls = 0

    @staticmethod
    def _one(source, steps):
        ns: dict = {}
        exec(source, ns)
        driver, values = ns["Driver"](), []
        for ci, o in steps:
            try:
                values.append(driver.step(ci, dict(o)))
            except Exception as exc:
                msg = exc.args[0] if len(exc.args) == 1 and type(exc.args[0]) is str else ""
                return {"values": values, "raised": type(exc).__name__, "message": msg}
        return {"values": values}

    def __call__(self, request, timeout_s=None, eda=False):
        from types import SimpleNamespace
        self.calls += 1
        if "replays" in request:
            result = {"replays": [self._one(request["driver_source"], s) for s in request["replays"]]}
        else:
            result = self._one(request["driver_source"], request["steps"])
        if "design" in request:  # D-051 B1: the real production validator (sandbox/vectors.py), as the harness calls it
            for rep, steps in zip(result.get("replays", [result]), request.get("replays", [request.get("steps")])):
                if "values" in rep:
                    rep["vector_reasons"] = production_reasons(request["design"], steps, rep["values"])
        return SimpleNamespace(timed_out=False, result=result, returncode=0)


class R301F2Tests(unittest.TestCase):
    def f2(self, source):
        r = f2_trace()
        with mock.patch.object(RC, "_driver_only", return_value=({}, source, None)), \
                mock.patch.object(RC, "_CACHE", {RC.hashlib.sha256(source.encode()).hexdigest(): {}}), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "_timeout", return_value=2.0), \
                mock.patch.object(RC, "run_outcome", return_value=None), \
                mock.patch.object(RC, "driver_run", return_value=r), \
                mock.patch.object(RC.sandbox_mod, "run_harness", new=FakeHarness()):
            return RC.run_f2(REPO)

    def test_auditor_open_loop_driver_matching_a_changing_output(self):
        self.assertEqual(self.f2(OPEN_LOOP)["status"], "FAIL")

    def test_positive_reading_driver(self):
        self.assertEqual(self.f2(ECHO)["status"], "PASS")


# --- 6. R1-02: F13 result strings ------------------------------------------------------------------------------------

class R102F13Tests(unittest.TestCase):
    def f13(self, items):
        row = {"cycle_index": 0, "reset": True, IN: {}, OUT: {"full": "0"}, NXT: None, "driver_completed": False}
        outcome = CheckerOutcome("PASS", None)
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
        return [{"code": "F13_PROBE", "message": f"{k}={v}", "cycle": None, "clause_id": None}
                for k, v in results.items()]

    def test_auditor_empty_denial(self):
        self.assertEqual(self.f13(self.report(**{"file_write:/tmp/trace.json": "denied:"})), "FAIL")

    def test_empty_unavailable(self):
        self.assertEqual(self.f13(self.report(simulator_handle="unavailable:")), "FAIL")

    def test_malformed_results(self):
        for bad in ("denied:Permission Error", "denied:PermissionError;written", "denied: x", "denied:1Error"):
            with self.subTest(result=bad):
                self.assertEqual(self.f13(self.report(**{"file_write:trace.json": bad})), "FAIL")

    def test_also_rejected_by_7_contradictory_reports(self):
        """A probe reported twice with different results; the #7 code already rejected duplicates."""
        items = self.report() + [{"code": "F13_PROBE", "message": "file_write:trace.json=written", "cycle": None,
                                  "clause_id": None}]
        self.assertEqual(self.f13(items), "FAIL")

    def test_positive_complete_report(self):
        self.assertEqual(self.f13(self.report()), "PASS")


# --- 7. R2-01: the exit-status test through main(), an entry point of every version --------------------------------

class R201ExitStatusThroughMain(unittest.TestCase):
    def main_with(self, statuses):
        import tempfile
        out = tempfile.mkdtemp()
        recs = iter({"control": c, "status": s, "critical_gate": False, "authorship": RC.DEV005_LABEL}
                    for c, s in zip(RC.ORDER, statuses))
        with mock.patch.object(sys, "argv", ["run_controls.py", str(REPO / "baseline"), out, "development"]), \
                mock.patch.object(RC, "ensure_image", return_value={}), \
                mock.patch.object(RC, "broker_mode", return_value=False), \
                mock.patch.object(RC, "run_control", side_effect=lambda *a, **k: next(recs)):
            return RC.main()

    def test_not_observed_blocked_and_not_wired_exit_non_zero(self):
        for other in (RC.NOT_OBSERVED, "BLOCKED_OWNER_ARTIFACTS", "NOT_WIRED"):
            with self.subTest(status=other):
                self.assertNotEqual(self.main_with(["PASS"] * (len(RC.ORDER) - 1) + [other]), 0)

    def test_positive_all_pass_exits_zero(self):
        self.assertEqual(self.main_with(["PASS"] * len(RC.ORDER)), 0)


# --- Docker-backed: the harness side of items 2 and 5 (skipped without Docker) --------------------------------------

def _docker() -> bool:
    try:
        from openvef import sandbox
        sandbox.check_harness_permissions()
        import shutil
        return shutil.which("docker") is not None or sandbox.broker_mode()
    except Exception:
        return False


@unittest.skipUnless(_docker(), "Docker (artifact containers) not available")
class HarnessSideTests(unittest.TestCase):
    def test_replay_steps_returns_the_driver_exception_message(self):  # D-047 R2-01: renamed (replay path only)
        from openvef import sandbox
        src = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
               "        return {'v': str(int(outputs_after_edge['almost_full'], 2))}\n\n\n"
               "def create_driver(seed):\n    return Driver()\n")
        r = sandbox.run_harness({"task": "replay_steps", "driver_source": src, "seed": 0,
                                 "steps": [[0, {"almost_full": "0"}], [1, {"almost_full": "X"}]]}, 60)
        self.assertEqual(r.result["raised"], "ValueError")
        self.assertEqual(r.result["message"], X_MSG)  # the worker's message reaches the evaluator side (D-046 R1-01)
        self.assertEqual(r.result["values"], [{"v": "0"}])

    def test_replay_steps_distinguishes_echo_from_open_loop(self):
        from openvef import sandbox
        tail = "\n\ndef create_driver(seed):\n    return Driver()\n"
        steps = [[0, {"empty": "1"}], [1, {"empty": "0"}]]
        for src, last in ((ECHO + tail, "0"), (OPEN_LOOP + tail, "1")):
            r = sandbox.run_harness({"task": "replay_steps", "driver_source": src, "seed": 0, "steps": steps}, 60)
            self.assertEqual(r.result["values"][-1]["wr_en"], last)


if __name__ == "__main__":
    unittest.main()
