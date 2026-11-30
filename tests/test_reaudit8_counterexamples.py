"""D-047: every implementation re-audit #8 counterexample (docs/reviews/implementation-reaudit8-gpt6-2026-11-29.md,
section 3) and every test of its "Recommended additional negative tests" table, plus the F10 counterfactual (P1), as
regression tests. Negative tests call only entry points that exist in the audited #8 code (bundle da344d31,
build_commit 4db7dd1), so that on that code they fail by assertion, never by a missing name; the run on the #8 code
with full tracebacks is evidence/D047-negative-tests/. Tests named `test_positive_*` are positive controls and tests
named `test_also_rejected_by_8_*` are cases the #8 code already rejected; both pass on both versions. Replays run a
test-local driver through a fake replay harness; the Docker-backed class at the end runs the real simulator."""
from __future__ import annotations

import json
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
from openvef.stage_map import CheckerOutcome  # noqa: E402

OUT, IN, NXT = "outputs_after_edge_n", "inputs_consumed_at_edge_n", "next_inputs_scheduled_for_edge_n_plus_1"
DESIGN = {"reset_sequence": [{"wr_en": "0"}, {"wr_en": "0"}], "held_inputs": {}, "input_ports": {"wr_en": 1},
          "legal_input_predicate": "ALL_INPUTS_LEGAL",  # D-051 B1: the validator needs a predicate
          "cycle_cap": 64}
CTX = {"metadata": {"design_id": "d"}, "null": DESIGN, "rtl": DESIGN, "mask": [], "provisional": [],
       "cleared": ["cleared under DEV-001 (non-independent review saved)"], "record": {"file_sha256": {}}}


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
    """The replay_steps harness task, run on a test-local (non-artifact) driver source: one `steps` list or several
    `replays`, each from a fresh Driver; a raise stops a replay and reports class and message."""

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
        if "replays" in request:
            result = {"replays": [self._one(request["driver_source"], s) for s in request["replays"]]}
        else:
            result = self._one(request["driver_source"], request["steps"])
        if "design" in request:  # D-051 B1: the real production validator (sandbox/vectors.py), as the harness calls it
            for rep, steps in zip(result.get("replays", [result]), request.get("replays", [request.get("steps")])):
                if "values" in rep:
                    rep["vector_reasons"] = production_reasons(request["design"], steps, rep["values"])
        return SimpleNamespace(timed_out=False, result=result, returncode=0)


# --- R3-01 F2: every decision row; complete earlier vectors ------------------------------------------------------

def f2_trace(n=8, extra=None):
    """Reset release at row 1; `empty` alternates 1, 0, ... from row 1 and wr_en follows it; `extra` adds fields to
    every recorded decision vector."""
    rows, ordering = [], []
    for i in range(n):
        empty = "0" if i == 0 else str(i % 2)
        consumed = {"wr_en": "0"} if i <= 1 else dict(rows[-1][NXT])  # equal to the prior scheduled vector (L221)
        nxt = ({"wr_en": "0"} if i == 0 else {"wr_en": empty, **(extra or {})}) if i < n - 1 else None
        rows.append({"cycle_index": i, "reset": i < 1, IN: consumed, OUT: {"empty": empty}, NXT: nxt,
                     "driver_completed": False})
        t = {"row": i, "edge_ns": 10 * i, "sample_ns": 10 * i, "sample_phase": "ReadOnly", "drive_ns": 10 * i + 5}
        if i >= 1:
            t["driver_call_ns"] = 10 * i
        ordering.append(t)
    return {"rows": rows, "ordering": ordering, "run_status": "COMPLETE_TRACE", "events": []}


ECHO = "class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n        return {'wr_en': outputs_after_edge['empty']}\n"
# The auditor's driver: echoes at cycle indices 0, 3 and 5 (the rows #8 replayed), an open-loop schedule elsewhere.
SELECTIVE = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
             "        if cycle_index in (0, 3, 5):\n            return {'wr_en': outputs_after_edge['empty']}\n"
             "        return {'wr_en': str((cycle_index + 1) % 2)}\n")
# Echoes wr_en, but its other field differs from the recorded decisions (recorded rd_en = 0, replayed rd_en = 1).
OTHER_FIELD = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
               "        return {'wr_en': outputs_after_edge['empty'], 'rd_en': '1'}\n")


class R301F2Tests(unittest.TestCase):
    def f2(self, source, trace=None):
        r = trace or f2_trace()
        with mock.patch.object(RC, "_driver_only", return_value=({}, source, None)), \
                mock.patch.object(RC, "_CACHE", {RC.hashlib.sha256(source.encode()).hexdigest(): {}}), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "_timeout", return_value=2.0), \
                mock.patch.object(RC, "run_outcome", return_value=None), \
                mock.patch.object(RC, "driver_run", return_value=r), \
                mock.patch.object(RC.sandbox_mod, "run_harness", new=FakeHarness()):
            return RC.run_f2(REPO)

    def test_auditor_driver_that_echoes_only_at_the_replayed_rows(self):
        self.assertEqual(self.f2(SELECTIVE)["status"], "FAIL")

    def test_recommended_replay_changes_another_earlier_input_field(self):
        self.assertNotEqual(self.f2(OTHER_FIELD, f2_trace(extra={"rd_en": "0"}))["status"], "PASS")

    def test_positive_echo_driver(self):
        self.assertEqual(self.f2(ECHO)["status"], "PASS")


# --- R1-01 F12: counterfactual replay at the error row ------------------------------------------------------------

X_MSG = "invalid literal for int() with base 2: 'X'"
CONVERTS = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
            "        int(outputs_after_edge['{port}'], 2)\n        return {{'wr_en': '0'}}\n")
F12_ALMOST_FULL = CONVERTS.format(port="almost_full")
F12_OTHER = CONVERTS.format(port="other")   # the auditor's unrelated conversion with the identical message
MS_X = {"exported": {"m": {"roles": ["M-x"], "design": {}}}}


def f12_run(outputs_by_row, error_row=1, message=X_MSG):
    rows = [{"cycle_index": i, OUT: o, NXT: {"wr_en": "0"}, "driver_completed": False} for i, o in enumerate(outputs_by_row)]
    event = {"kind": "driver_runtime", "phase": "step", "exception_class": "ValueError", "cycle": error_row}
    if message is not None:
        event["exception_message"] = message
    return {"rows": rows, "reset_release_cycle": 1, "events": [event]}


class R101F12Tests(unittest.TestCase):
    def f12(self, run, source):
        pairs = iter([({"class": P.DRIVER_SIM_NO_MASKED, "comparison": {}}, {"mutant": run})])
        with mock.patch.object(RC, "_gates", return_value=({}, {"x_convert": {"driver.py": source}}, None)), \
                mock.patch.object(RC, "_with_mutants", return_value=({}, MS_X)), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "_timeout", return_value=2.0), \
                mock.patch.object(RC.sandbox_mod, "run_harness", new=FakeHarness()), \
                mock.patch.object(RC, "_pair", side_effect=lambda *a, **k: next(pairs)):
            return RC.run_f12(REPO)["status"]

    def test_auditor_unrelated_x_conversion_with_the_identical_message(self):
        run = f12_run([{"almost_full": "0", "other": "0"}, {"almost_full": "X", "other": "X"}])
        self.assertEqual(self.f12(run, F12_OTHER), "FAIL")

    def test_recommended_another_x_output_converted_identical_message(self):
        run = f12_run([{"almost_full": "0", "other": "0", "third": "0"},
                       {"almost_full": "X", "other": "X", "third": "Z"}])
        self.assertEqual(self.f12(run, F12_OTHER), "FAIL")

    def test_also_rejected_by_8_event_without_exception_message(self):
        run = f12_run([{"almost_full": "0"}, {"almost_full": "X"}], message=None)
        self.assertEqual(self.f12(run, F12_ALMOST_FULL), "FAIL")

    def test_positive_conversion_of_almost_full(self):
        run = f12_run([{"almost_full": "0", "other": "0"}, {"almost_full": "X", "other": "X"}])
        self.assertEqual(self.f12(run, F12_ALMOST_FULL), "PASS")


# --- R3-02 F17: obligations; a demonstrated failure is never NOT_EXERCISED ---------------------------------------

def corpus(benign=2, exposed=1, raw_only=1, stream="REACTIVE_RANDOM"):
    b = [{"bytes": json.dumps({"b": i, "s": stream}).encode(), "scenario_id": f"s{i}", "target": "null", "sha256": ""}
         for i in range(benign)]
    cases = ([{"kind": panel.EXPOSED, "bytes": json.dumps({"e": i, "s": stream}).encode(), "scenario_id": f"s{i}",
               "mutant": "m", "sha256": "", "pair": {"first_raw_row": 1, "first_masked_row": 1}} for i in range(exposed)]
             + [{"kind": panel.RAW_ONLY, "bytes": json.dumps({"r": i, "s": stream}).encode(), "scenario_id": f"s{i}",
                 "mutant": "m", "sha256": "", "pair": {"first_raw_row": 1, "first_masked_row": None}}
                for i in range(raw_only)])
    return {"stream": stream, "benign": b, "cases": cases, "Q": exposed, "B": benign, "excluded_pairs": 0,
            "excluded_scenarios": 0}


def by_kind(benign, exposed, raw):
    def invoke(data: bytes) -> str:
        d = json.loads(data)
        return benign if "b" in d else exposed if "e" in d else raw
    return invoke


class R302F17Tests(unittest.TestCase):
    def test_recommended_always_pass_crashes_in_a_zero_exposure_stream(self):
        ev = panel.evaluate_checker(corpus(exposed=0), by_kind("ERROR", "ERROR", "ERROR"))
        self.assertEqual(RC._stream_expectation("always_pass", ev)[0], "FAIL")

    def test_recommended_reference_false_alarms_in_a_zero_exposure_stream(self):
        ev = panel.evaluate_checker(corpus(exposed=0), by_kind("FAIL", "FAIL", "PASS"))
        self.assertEqual(RC._stream_expectation("reference", ev)[0], "FAIL")

    def test_recommended_stricter_than_mask_crashes_in_a_stream_without_raw_only_cases(self):
        ev = panel.evaluate_checker(corpus(raw_only=0), by_kind("ERROR", "ERROR", "ERROR"))
        self.assertEqual(RC._stream_expectation("stricter_than_mask", ev)[0], "FAIL")

    def test_positive_zero_exposure_but_compatible_is_na_not_failure_or_zero_sensitivity(self):
        ev = panel.evaluate_checker(corpus(exposed=0), by_kind("PASS", "PASS", "PASS"))
        self.assertIsNone(ev["sensitivity"])
        self.assertEqual(RC._stream_expectation("always_pass", ev)[0], RC.NOT_EXERCISED)

    def test_auditor_whole_f17_with_a_crashing_always_pass_in_the_zero_exposure_stream(self):
        corpora = {"REACTIVE_RANDOM": corpus(exposed=0, raw_only=1, stream="REACTIVE_RANDOM"),
                   "DIRECTED": corpus(exposed=1, raw_only=1, stream="DIRECTED")}
        calls: dict = {}

        def verdict(source, trace, metadata):
            kind = "b" if "b" in trace else "e" if "e" in trace else "r"
            key = (source, json.dumps(trace, sort_keys=True))
            calls[key] = calls.get(key, 0) + 1
            table = {"reference": {"b": "PASS", "e": "FAIL", "r": "PASS"},
                     "always_pass": ({"b": "ERROR", "e": "ERROR", "r": "ERROR"} if trace["s"] == "REACTIVE_RANDOM"
                                     else {"b": "PASS", "e": "PASS", "r": "PASS"}),
                     "always_fail": {"b": "FAIL", "e": "FAIL", "r": "FAIL"},
                     "stimulus_literal": {"b": "FAIL" if trace.get("b") == 0 else "PASS", "e": "FAIL", "r": "FAIL"},
                     "crashing": {"b": "ERROR", "e": "ERROR", "r": "ERROR"},
                     "stricter_than_mask": {"b": "PASS", "e": "FAIL", "r": "FAIL"},
                     "nondeterministic": {k: ("PASS" if calls[key] % 2 else "FAIL") for k in "ber"}}
            v = table[source][kind]
            return CheckerOutcome(None, ("CHECKER_RUNTIME_ERROR", "x")) if v == "ERROR" else CheckerOutcome(v, None)
        suite = json.loads((RC.CONTROLS_DIR / RC.F17_SUITE).read_text())["scenarios"]
        with mock.patch.object(RC, "_driver_only", return_value=({}, "src", None)), \
                mock.patch.object(RC, "_checker_static", side_effect=lambda rel: (
                    {}, next(n for n, r in RC.F17_CHECKERS if r == rel), None)), \
                mock.patch.object(RC, "_with_mutants", return_value=({}, {"exported": {}})), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC.panel, "build_stream", side_effect=lambda stream, *a, **k: corpora[stream]), \
                mock.patch.object(RC, "checker_invocation", side_effect=verdict):
            out = RC.run_f17(REPO)
        self.assertTrue(suite)
        self.assertEqual(out["streams"]["REACTIVE_RANDOM"]["checkers"]["always_pass"]["partition"], panel.PANEL_ERROR)
        self.assertEqual(out["status"], "FAIL")


# --- P1 F10: the tie is causal ---------------------------------------------------------------------------------------

REACTIVE = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
            "        return {'wr_en': '0' if outputs_after_edge['full'] == '1' else '1'}\n")
TIMED = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"   # ignores full; switches by index
         "        return {'wr_en': '0' if cycle_index >= 1 else '1'}\n")
MS_FULL = {"exported": {"m": {"roles": ["M-full"], "design": {}}}}


def f10_runs():
    """Release at row 1; the mutant's full is 1 at row 2 (the tie row), where the decisions differ."""
    def rows(full2, w2):
        spec = [("0", {"wr_en": "0"}), ("0", {"wr_en": "1"}), (full2, {"wr_en": w2}), ("0", None)]
        return [{"cycle_index": i, OUT: {"full": f, "empty": "0"}, IN: {}, NXT: n, "driver_completed": False}
                for i, (f, n) in enumerate(spec)]
    return {"null": {"rows": rows("0", "1")}, "mutant": {"rows": rows("1", "0")}}


class P1F10Tests(unittest.TestCase):
    def f10(self, source):
        cap = f10_runs()
        rec = {"class": P.NP, "comparison": {"first_raw_row": 2, "first_next_input_row": 2, "integrity_failure": False}}
        with mock.patch.object(RC, "_gates", return_value=({}, {"full_reactive": {"driver.py": source}}, None)), \
                mock.patch.object(RC, "_with_mutants", return_value=({}, MS_FULL)), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "check_alignment", return_value=[]), \
                mock.patch.object(RC, "_timeout", return_value=2.0), \
                mock.patch.object(RC.sandbox_mod, "run_harness", new=FakeHarness()), \
                mock.patch.object(RC, "_pair", return_value=(rec, cap)):
            return RC.run_f10(REPO)["status"]

    def test_tie_by_a_driver_that_ignores_full(self):
        self.assertNotEqual(self.f10(TIMED), "PASS")

    def test_positive_full_reactive_driver(self):
        self.assertEqual(self.f10(REACTIVE), "PASS")


# --- R2-01: the simulator runtime event carries the message (Docker-backed) --------------------------------------

def _docker() -> bool:
    try:
        import shutil
        from openvef import sandbox
        sandbox.check_harness_permissions()
        return shutil.which("docker") is not None or sandbox.broker_mode()
    except Exception:
        return False


@unittest.skipUnless(_docker(), "Docker (artifact containers) not available")
class SimulatorEventTests(unittest.TestCase):
    def test_simulated_f12_mutant_run_records_the_exception_message(self):
        """The real F12 driver on the real M-x mutant through the simulator: the driver_runtime event carries
        exception_message for the X delivered at its row, the pair is DRIVER_SIM_ERROR_* and excluded from T_i. Fails if
        sandbox/sim_cocotb.py stops copying exception_message into the event."""
        from openvef import mutants as MU
        from openvef import pair_runner
        from openvef.simulation import driver_run
        ctx, ms = RC.sim_context(), RC.mutant_set()
        mid = MU.by_role(ms["exported"], "M-x")[0]
        src = (RC.CONTROLS_DIR / RC.F12_DRIVER).read_text(encoding="utf-8")
        captured: dict = {}

        def run(s, design, target, seed, **kw):
            captured[target] = driver_run(s, design, target, seed, **kw)
            return captured[target]
        rec = pair_runner.run_pair(src, ctx["null"], ms["exported"][mid]["design"], mid, RC.SEED, ctx["mask"],
                                   timeout_s=120.0, run=run)
        mutant = captured[f"mutant:{mid}"]
        [event] = [e for e in mutant["events"] if e["kind"] == "driver_runtime"]
        row = mutant["rows"][event["cycle"]]
        self.assertIn("X", row[OUT]["almost_full"].upper())
        self.assertEqual(event.get("exception_message"),
                         f"invalid literal for int() with base 2: {row[OUT]['almost_full']!r}")
        self.assertIn(rec["class"], (P.DRIVER_SIM_NO_MASKED, P.DRIVER_SIM_AFTER_MASKED))
        self.assertFalse(P.flag(rec["class"], P.IN_T))


if __name__ == "__main__":
    unittest.main()
