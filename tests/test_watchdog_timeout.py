"""Regression test for D-042 / A-064: a driver step that never returns is the driver watchdog (TIMEOUT), never a
simulator error (DRIVER_SIM_ERROR).

Protocol L153: "Driver step watchdog expires | `DRIVER_WATCHDOG` | `WATCHDOG_TIMEOUT` |
`WATCHDOG_TIMEOUT|phase=driver_step`; repair". L333: "A wall-clock watchdog firing is `TIMEOUT`." L520 (F11):
"watchdog is timeout". The frozen item 9 (B3) applies one T per run and per step, so every test here gives both
timers the same value, as production does (simulation.py, pair_runner.py, run_controls.py). The test before D-042
(test_simulation.test_watchdog) used 2 s per step against a 30 s budget and so never met the equal-T case.

The decision tests need no Docker; the end-to-end test is skipped only if Docker is absent (a skip is never a pass).
"""
from __future__ import annotations

import shutil
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Importing sandbox/sim.py must not write sandbox/__pycache__ (check_harness_permissions refuses a writable one).
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "src"))
sys.path.insert(0, str(HERE.parent / "sandbox"))
sys.path.insert(0, str(HERE))

import sim  # noqa: E402  (sandbox/sim.py; harness-side, imports nothing from cocotb at module level)
from openvef import pair_runner  # noqa: E402
from openvef import pairs as P  # noqa: E402

DOCKER = shutil.which("docker") is not None
T = 4.0


class ExpiryDecisionTests(unittest.TestCase):
    """sim._expiry(phase, step_elapsed_s, run_elapsed_s, step_timeout_s, budget_s)."""

    def test_run_limit_first_during_step_is_driver_watchdog(self):
        # The run clock started earlier (cocotb start-up, earlier steps), so it reaches T first (A-064 item 3).
        self.assertEqual(sim._expiry("step", T - 1.5, T + 0.01, T, T), {"kind": "driver_watchdog"})

    def test_step_watchdog_is_checked_first(self):
        # Both limits exceeded in the same poll: the step watchdog decides (A-064 item 2).
        self.assertEqual(sim._expiry("step", T + 0.01, T + 3.0, T, T), {"kind": "driver_watchdog"})

    def test_run_limit_in_sim_phase_stays_simulator_error(self):
        e = sim._expiry("sim", None, T + 0.01, T, T)
        self.assertEqual(e, {"kind": "simulator_error", "exception_class": "TimeoutExpired"})

    def test_run_limit_in_import_or_factory_is_a037(self):
        for phase in ("import", "factory"):
            self.assertEqual(sim._expiry(phase, None, T + 0.01, T, T), "A-037")

    def test_nothing_expired(self):
        self.assertIsNone(sim._expiry("step", T - 0.5, T - 0.1, T, T))
        self.assertIsNone(sim._expiry("sim", None, T - 0.1, T, T))

    def test_mapped_to_timeout_never_driver_sim_error(self):
        result = {"events": [sim._expiry("step", 0.1, T + 0.01, T, T)], "rows": []}
        self.assertEqual(pair_runner._status(result)[0], P.TIMEOUT)
        self.assertNotEqual(pair_runner._status(result)[0], P.DRIVER_SIM_ERROR)


@unittest.skipUnless(DOCKER, "docker not available")
class InfiniteLoopStepEndToEndTests(unittest.TestCase):
    """The real sandbox: two slow steps, then a step that never returns, with step timeout = run budget = T."""

    @classmethod
    def setUpClass(cls):
        from openvef import sandbox
        sandbox.ensure_image()

    def test_infinite_loop_step_is_timeout(self):
        from openvef.simulation import driver_run, run_outcome
        import test_simulation as ts
        src = ts.driver("        n = 0\n        while n < 3000000:\n            n += 1\n"
                        "        while cycle_index >= 2:\n            pass\n"
                        "        return {'rst': '0', 'a': '01', 'b': '1'}\n")
        result = driver_run(src, ts.design(), "null", 0, step_timeout_s=T, budget_s=T)
        kinds = [e["kind"] for e in result.get("events", [])]
        self.assertEqual(kinds, ["driver_watchdog"], result.get("events"))
        self.assertEqual(run_outcome(result).diagnostic, "WATCHDOG_TIMEOUT|phase=driver_step")
        self.assertEqual(pair_runner._status(result)[0], P.TIMEOUT)
        self.assertLess(len(result.get("rows") or []), ts.design()["cycle_cap"])  # truncated (L328)


if __name__ == "__main__":
    unittest.main()
