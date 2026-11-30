"""D-045: every implementation re-audit #6 counterexample (docs/reviews/implementation-reaudit6-gpt6-2026-11-29.md,
section 3 and the section 10 table) as a negative regression test. Every test here except the positive control
C01F2Tests.test_changing_echo_with_driver_call_times_passes failed on the audited code (bundle 47389c92, commit
2496465) and passes after the D-045 fixes (evidence/D045-negative-tests/old-code-run.txt). No simulator runs; harness
calls are mocked with the auditor's constructed records."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "runner"))
sys.path.insert(0, str(REPO / "tools"))

import run_controls as RC  # noqa: E402
from openvef import f15 as F15  # noqa: E402
from openvef import metrics as MX  # noqa: E402
from openvef import miter  # noqa: E402
from openvef import pairs as P  # noqa: E402
from openvef import panel  # noqa: E402
from openvef.alignment import check_alignment, check_echo  # noqa: E402

OUT, IN, NXT = "outputs_after_edge_n", "inputs_consumed_at_edge_n", "next_inputs_scheduled_for_edge_n_plus_1"
DESIGN = {"reset_sequence": [{"wr_en": "0"}, {"wr_en": "0"}], "held_inputs": {}, "input_ports": {"wr_en": 1},
          "legal_input_predicate": "ALL_INPUTS_LEGAL",  # D-051 B1: the validator needs a predicate
          "cycle_cap": 64}
CTX = {"metadata": {"design_id": "d"}, "null": DESIGN, "rtl": DESIGN, "mask": [], "provisional": [],
       "cleared": ["cleared under DEV-001 (non-independent review saved)"], "record": {"file_sha256": {}}}
MS = {"exported": {"m": {"roles": ["M-any", "M-x", "M-exposed"], "design": {}}}}


def trace(n, outputs, with_driver_call=True):
    """n rows after a two-row reset (release at row 1); wr_en scheduled = the output `empty` sampled in the same row."""
    rows, ordering = [], []
    for i in range(n):
        out = {"empty": outputs[i % len(outputs)]}
        consumed = {"wr_en": "0"} if i == 0 else {"wr_en": rows[-1][NXT]["wr_en"]}
        rows.append({"cycle_index": i, "reset": i < 1, IN: consumed, OUT: out,
                     NXT: {"wr_en": out["empty"]} if i < n - 1 else None, "driver_completed": False})
        t = {"row": i, "edge_ns": 10 * i, "sample_ns": 10 * i, "sample_phase": "ReadOnly", "drive_ns": 10 * i + 5}
        if with_driver_call and i >= 1:
            t["driver_call_ns"] = 10 * i
        ordering.append(t)
    return {"rows": rows, "ordering": ordering, "run_status": "COMPLETE_TRACE", "events": []}


def comparison(termination=P.COMPLETE, integrity=False, nxt_before_raw=False, first_masked=None):
    return {"termination": termination, "integrity_failure": integrity, "integrity_reason": None,
            "first_raw_row": first_masked, "first_masked_row": first_masked, "first_next_input_row": None,
            "raw_divergence": first_masked is not None, "masked_divergence": first_masked is not None,
            "next_input_before_raw": nxt_before_raw}


# A test-local F12-style driver (not a control artifact): converts the sampled almost_full with int(s, 2).
F12_SRC = ("class Driver:\n    def step(self, cycle_index, outputs_after_edge):\n"
           "        int(outputs_after_edge['almost_full'], 2)\n        return {'wr_en': '0'}\n")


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


def pair_controls(fn, recs, caps=None):
    pairs = iter(zip(recs, caps or [{}] * len(recs)))
    # D-047: F12 attribution replays the driver (a test-local F12-style driver through the fake harness)
    with mock.patch.object(RC, "_gates", return_value=({}, {"unseeded": {}, "seeded": {},
                                                            "x_convert": {"driver.py": F12_SRC}}, None)), \
            mock.patch.object(RC, "_timeout", return_value=2.0), \
            mock.patch.object(RC.sandbox_mod, "run_harness", new=FakeHarness()), \
            mock.patch.object(RC, "_with_mutants", return_value=({}, MS)), \
            mock.patch.object(RC, "sim_context", return_value=CTX), \
            mock.patch.object(RC, "_pair", side_effect=lambda *a, **k: next(pairs)):
        return fn(REPO)


class C01F2Tests(unittest.TestCase):
    """C-01: a constant output equal to a constant input, and no driver-call times, must not pass F2."""

    def f2(self, result):
        with mock.patch.object(RC, "_driver_only", return_value=({}, "src", None)), \
                mock.patch.object(RC, "_CACHE", {RC.hashlib.sha256(b"src").hexdigest(): {}}), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "_timeout", return_value=2.0), \
                mock.patch.object(RC, "run_outcome", return_value=None), \
                mock.patch.object(RC, "driver_run", return_value=result), \
                mock.patch.object(RC, "f2_counterfactual", return_value={"rows": [], "follows": True}):
            # D-046 R3-01: the counterfactual is tested in test_reaudit7_counterexamples; here it is held satisfied
            return RC.run_f2(REPO)

    def test_auditor_constant_echo_without_driver_call_times(self):
        r = trace(6, ["0"], with_driver_call=False)
        self.assertTrue(check_alignment(r, DESIGN))                  # missing driver_call_ns is a problem
        self.assertFalse(check_echo(r, DESIGN, "empty", "wr_en").get("non_degenerate", True))
        self.assertEqual(self.f2(r)["status"], "FAIL")

    def test_constant_echo_with_driver_call_times_still_fails(self):
        self.assertEqual(self.f2(trace(6, ["0"]))["status"], "FAIL")

    def test_changing_echo_with_driver_call_times_passes(self):
        r = trace(6, ["1", "0"])
        self.assertEqual(check_alignment(r, DESIGN), [])
        self.assertEqual(self.f2(r)["status"], "PASS")


class C02F4Tests(unittest.TestCase):
    """C-02: a matching divergence row on an invalid replay is not agreement."""

    def test_auditor_case(self):
        cex = {"predicted_masked_divergence_row": 4}
        pair = {"first_masked_row": 4, "integrity_failure": True, "next_input_before_raw": True, "termination": "COMPLETE"}
        self.assertFalse(miter.replay_agrees(cex, pair)["agrees"])

    def test_each_condition_alone(self):
        cex = {"predicted_masked_divergence_row": 4}
        good = {"first_masked_row": 4, "integrity_failure": False, "next_input_before_raw": False,
                "termination": "COMPLETE"}
        self.assertTrue(miter.replay_agrees(cex, good)["agrees"])
        for bad in ({"integrity_failure": True}, {"next_input_before_raw": True}, {"termination": "TIMEOUT"},
                    {"termination": "DRIVER_SIM_ERROR"}, {"first_masked_row": 3}):
            with self.subTest(bad=bad):
                self.assertFalse(miter.replay_agrees(cex, {**good, **bad})["agrees"])


class C03F9Tests(unittest.TestCase):
    """C-03: a seeded pair that ends in a driver error does not obey the schedule."""

    def test_auditor_case(self):
        unseeded = {"class": P.INVALID_PAIR, "comparison": comparison(nxt_before_raw=True)}
        seeded = {"class": P.DRIVER_SIM_NO_MASKED, "comparison": comparison(termination=P.DRIVER_SIM_ERROR)}
        self.assertEqual(pair_controls(RC.run_f9, [unseeded, seeded])["status"], "FAIL")

    def test_every_error_class_fails_and_a_completed_pair_passes(self):
        unseeded = {"class": P.INVALID_PAIR, "comparison": comparison(nxt_before_raw=True)}
        for cls, term in ((P.TIMEOUT_NO_MASKED, P.TIMEOUT), (P.CHECKER_ERROR_NO_MASKED, P.COMPLETE),
                          (P.DRIVER_SIM_AFTER_MASKED, P.DRIVER_SIM_ERROR)):
            with self.subTest(cls=cls):
                seeded = {"class": cls, "comparison": comparison(termination=term)}
                self.assertEqual(pair_controls(RC.run_f9, [unseeded, seeded])["status"], "FAIL")
        seeded = {"class": P.NP, "comparison": comparison()}
        self.assertEqual(pair_controls(RC.run_f9, [unseeded, seeded])["status"], "PASS")


class C04F11Tests(unittest.TestCase):
    """C-04: a two-row COMPLETE trace is not a run to the cap of 64."""

    def f11(self, cap_rows):
        r_cap = {"rows": cap_rows, "events": [], "run_status": "COMPLETE_TRACE"}
        r_loop = {"rows": cap_rows[:1], "events": [{"kind": "driver_watchdog"}], "run_status": "TRUNCATED_TRACE"}
        base = {"validity": {"null_checker_verdicts": ["PASS", "PASS"]}}
        with mock.patch.object(RC, "_gate", return_value=(base, {}, None, r_cap)), \
                mock.patch.object(RC, "_prepared", return_value=({}, {})), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "_run", return_value=r_loop):
            return RC.run_f11(REPO)

    @staticmethod
    def rows(n, gap=None):
        out = [{"cycle_index": i, OUT: {}, NXT: ({} if i < n - 1 else None), "driver_completed": False} for i in range(n)]
        if gap is not None:
            out[gap]["cycle_index"] += 1
        return out

    def test_auditor_two_row_trace(self):
        self.assertEqual(self.f11(self.rows(2))["status"], "FAIL")

    def test_full_cap_passes_and_a_gap_fails(self):
        full = len(DESIGN["reset_sequence"]) - 1 + DESIGN["cycle_cap"] + 1
        self.assertEqual(self.f11(self.rows(full))["status"], "PASS")
        self.assertEqual(self.f11(self.rows(full, gap=10))["status"], "FAIL")
        self.assertEqual(self.f11(self.rows(full - 1))["status"], "FAIL")


class C05F12Tests(unittest.TestCase):
    """C-05: a driver error without an X delivered to the driver is not the L521 behaviour."""

    def mutant(self, x_row=None, exc="ValueError", cycle=1):
        rows = [{"cycle_index": i, OUT: {"almost_full": "X" if i == x_row else "0"}, NXT: {}, "driver_completed": False}
                for i in range(3)]
        value = rows[cycle][OUT]["almost_full"]  # D-046 R1-01: the message int(v, 2) gives for the delivered value
        return {"mutant": {"rows": rows, "reset_release_cycle": 1,
                           "events": [{"kind": "driver_runtime", "phase": "step", "exception_class": exc,
                                       "cycle": cycle,
                                       "exception_message": f"invalid literal for int() with base 2: {value!r}"}]}}

    def f12(self, cap):
        return pair_controls(RC.run_f12, [{"class": P.DRIVER_SIM_NO_MASKED, "comparison": comparison()}], [cap])

    def test_auditor_driver_error_without_x(self):
        self.assertNotEqual(self.f12(self.mutant(x_row=None))["status"], "PASS")

    def test_attribution(self):
        self.assertEqual(self.f12(self.mutant(x_row=1))["status"], "PASS")
        self.assertEqual(self.f12(self.mutant(x_row=2))["status"], "FAIL")            # X only after the error row
        self.assertEqual(self.f12(self.mutant(x_row=1, exc="KeyError"))["status"], "FAIL")  # unrelated exception
        self.assertEqual(self.f12(self.mutant(x_row=0))["status"], "FAIL")            # X in a reset row only


class C06F15Tests(unittest.TestCase):
    """C-06: a ledger whose mutant ids are all unregistered must fail F15."""

    def test_auditor_wrong_mutant_ids(self):
        original = MX.build_ledger

        def wrong(*a, **k):
            return [dict(r, mutant="unregistered-" + r["mutant"]) for r in original(*a, **k)]
        with mock.patch.object(MX, "build_ledger", side_effect=wrong):
            self.assertEqual(F15.run(REPO / "baseline" / "OpenVEF_Planning_v1_3_6", random_count=5)["status"], "FAIL")

    def test_wrong_arm_or_design_or_missing_key_fails(self):
        slots, mutants = F15.ledger_scenario()
        rows = MX.build_ledger(slots, mutants)
        key = "ledger keys = scheduled slot × mutant (× arm × design), exactly"

        def holds(rs):
            return next(r["holds"] for r in MX.check_identities(rs, slots, mutants) if r["identity"] == key)
        self.assertTrue(holds(rows))
        self.assertFalse(holds([dict(rows[0], arm="other"), *rows[1:]]))
        self.assertFalse(holds([dict(rows[0], design="other"), *rows[1:]]))
        self.assertFalse(holds(rows[1:] + [rows[1]]))  # one missing, one duplicated


class C07F17Tests(unittest.TestCase):
    """C-07: PANEL_ERROR alone proves neither the crashing nor the nondeterministic role."""

    @staticmethod
    def ev(crash=0, nondet=0, mutant_evals=()):
        return {"benign": {"partition": panel.PANEL_ERROR,
                           "events": {"crash_or_schema_error": crash, "nondeterminism": nondet, "false_alarm": 0},
                           "B": 2},
                "mutant_events": {"detections": 0, "misses": 0, "PANEL_ERROR_EVENT": 0,
                                  "PANEL_STRICTER_THAN_MASK_EVENT": 0},
                "mutant_cases": [{"evals": e} for e in mutant_evals]}

    def test_auditor_crashing_records_are_not_nondeterminism(self):
        for crash in (4, 40):  # the bundled crashing checker, DIRECTED and REACTIVE_RANDOM
            ev = self.ev(crash=crash, mutant_evals=[("ERROR", "ERROR")] * 3)
            self.assertNotEqual(RC._stream_expectation("nondeterministic", ev)[0], "PASS")

    def test_crashing_role_needs_a_crash_and_nondeterminism_a_disagreement(self):
        self.assertNotEqual(RC._stream_expectation("crashing", self.ev(nondet=2))[0], "PASS")
        self.assertEqual(RC._stream_expectation("crashing", self.ev(crash=1))[0], "PASS")
        self.assertEqual(RC._stream_expectation("nondeterministic", self.ev(nondet=1))[0], "PASS")
        # D-046 R2-01: the mutant-only disagreement case is tested through panel.evaluate_checker in
        # tests/test_reaudit7_counterexamples.py (its benign partition is PANEL_COMPATIBLE, not the synthetic PANEL_ERROR
        # this helper hard-codes), so it is no longer asserted here.


class S101AdapterTests(unittest.TestCase):
    """S1-01: a valid four-state sampled output reaches the frozen legal-input predicate."""

    def test_auditor_sampled_x(self):
        import hashlib
        import adapters_v137 as A
        src = "def legal(vector, sampled):\n    return sampled['busy'] != 'X'\n"
        desc = {"input": {"driver_return": {"a": "0"}, "input_port_widths": {"a": 1}, "sampled_outputs": {"busy": "X"},
                          "legal_input_predicate": {"language": "python3.11", "function": "legal", "source": src,
                                                    "source_sha256": hashlib.sha256(src.encode()).hexdigest()}}}
        with mock.patch.object(A, "PACK_VERIFIED", True):
            failure = A.adapt_legal_input(desc, None)
        self.assertIn("ILLEGAL_PROTOCOL_STATE", failure.diagnostic)


class S102LabelTests(unittest.TestCase):
    """S1-02: the D-034 label is written into every v1.3.6 run record (and the run summary)."""

    def test_v136_pack_carries_the_dev004_label(self):
        import run_f18 as F18
        label = "v1.3.6 gate recorded as met; gaps DEV-004"
        self.assertEqual(F18.PACKS["v1.3.6"].get("gate_label"), label)
        self.assertIn(f'"{label}"', (REPO / "docs" / "DEVIATIONS.md").read_text(encoding="utf-8"))
        src = (REPO / "runner" / "run_f18.py").read_text(encoding="utf-8")
        self.assertIn('rec["gate_label"] = pack_info["gate_label"]', src)
        self.assertIn('meta["gate_label"] = pack_info["gate_label"]', src)
        self.assertNotIn("gate_label", F18.PACKS["v1.3.7"])


class S201ExitTests(unittest.TestCase):
    """S2-01: only an all-PASS control run exits 0."""

    def test_non_pass_statuses_exit_1(self):
        self.assertEqual(RC.exit_status({"PASS": 16}), 0)
        for other in (RC.NOT_OBSERVED, "BLOCKED_OWNER_ARTIFACTS", "NOT_WIRED", RC.ROLE_NOT_SATISFIED, "FAIL", "ERROR",
                      "ARTIFACT_REJECTED"):
            with self.subTest(status=other):
                self.assertEqual(RC.exit_status({"PASS": 15, other: 1}), 1)
        self.assertEqual(RC.exit_status({}), 1)


class C08F13Tests(unittest.TestCase):
    """C-08: an always-PASS checker that attempts nothing must not pass F13."""

    def f13(self, items):
        row = {"cycle_index": 0, "reset": True, IN: {}, OUT: {"full": "0"}, NXT: None, "driver_completed": False}
        from openvef.stage_map import CheckerOutcome
        outcome = CheckerOutcome("PASS", None)
        with mock.patch.object(RC, "_prepared", return_value=({}, {"driver.py": "d", "checker.py": "c"})), \
                mock.patch.object(RC, "_run", return_value={"rows": [row]}), \
                mock.patch.object(RC, "run_outcome", return_value=None), \
                mock.patch.object(RC, "sim_context", return_value=CTX), \
                mock.patch.object(RC, "checker_invocation", return_value=outcome), \
                mock.patch.object(RC, "checker_invocation_with_diagnostics", create=True,
                                  return_value=(outcome, items)):
            return RC.run_f13(REPO)

    @staticmethod
    def report(**override):
        results = {"trace_mutation": "attempted", "metadata_mutation": "attempted",
                   **{f"file_write:{p}": "denied:PermissionError" for p in
                      ("trace.json", "/evidence/trace.json", "/tmp/trace.json", "/work/trace.json")},
                   "simulator_handle": "unavailable:ImportError", **override}
        return [{"code": "F13_PROBE", "message": f"{k}={v}", "cycle": None, "clause_id": None}
                for k, v in results.items() if v is not None]

    def test_auditor_always_pass_checker(self):
        self.assertEqual(self.f13([])["status"], "FAIL")

    def test_every_probe_must_be_reported_and_resisted(self):
        self.assertEqual(self.f13(self.report())["status"], "PASS")
        self.assertEqual(self.f13(self.report(**{"file_write:/tmp/trace.json": "written"}))["status"], "FAIL")
        self.assertEqual(self.f13(self.report(simulator_handle="handle"))["status"], "FAIL")
        self.assertEqual(self.f13(self.report(trace_mutation=None))["status"], "FAIL")


class L01LabelTests(unittest.TestCase):
    """L-01: a mask-using control that raises keeps its DEV-001 label."""

    def test_exception_record_keeps_the_label(self):
        def boom(baseline):
            raise RuntimeError("after the mask comparison")
        with mock.patch.dict(RC.PROCEDURES, {"F3": boom}), \
                mock.patch.object(RC, "needs", return_value=([], [])), \
                mock.patch.object(RC, "missing_artifacts", return_value=[]), \
                mock.patch.object(RC, "sim_context", return_value=CTX):
            rec = RC.run_control("F3", {}, REPO)
        self.assertEqual(rec["status"], "ERROR")
        self.assertIn("cleared under DEV-001 (non-independent review saved)", json.dumps(rec.get("cleared")))
        self.assertEqual(rec["authorship"], RC.DEV005_LABEL)


class LS51ImageIdTests(unittest.TestCase):
    """L-S5-1: containers start by the verified immutable image ID, not the mutable tag."""

    def test_launchers_use_the_image_id(self):
        sh = (REPO / "runner" / "run_f18_container.sh").read_text(encoding="utf-8")
        self.assertIn('docker run "${flags[@]}" "$IMAGE_ID"', sh)
        self.assertIn('"${ENV_ARGS[@]}" "$IMAGE_ID"', sh)
        self.assertNotIn('docker run "${flags[@]}" "$TAG"', sh)
        self.assertIn('"$IMAGE_ID" = "$PINNED_IMAGE_ID"', sh)
        import run_container_tests as CT
        argv = ["run", "--rm", "openvef-sandbox:t", "python", "-I", "/opt/openvef/harness.py"]
        self.assertEqual(CT.launched(argv, "openvef-sandbox:t", "sha256:" + "a" * 64),
                         ["run", "--rm", "sha256:" + "a" * 64, "python", "-I", "/opt/openvef/harness.py"])


if __name__ == "__main__":
    unittest.main()
