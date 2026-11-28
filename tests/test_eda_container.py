"""Owner decision D-041 (citing D-015): the Yosys/SAT task runs in its own EDA container with 1 GB; every artifact
container keeps 256 MB, and no artifact task can use the EDA container."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "runner"))
sys.path.insert(0, str(REPO / "tools"))

from openvef import eda, freeze, sandbox  # noqa: E402
import run_controls as RC  # noqa: E402
import run_container_tests as CT  # noqa: E402


def body(path: Path) -> list[str]:
    return [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]


class FlagsTests(unittest.TestCase):
    def test_only_memory_differs_from_the_artifact_flags(self):
        art, eda_ = body(sandbox.ARTIFACT_ARGS), body(sandbox.EDA_ARGS)
        self.assertEqual(len(art), len(eda_))
        diff = [(a, b) for a, b in zip(art, eda_) if a != b]
        self.assertEqual(diff, [("--memory=256m", "--memory=1g"), ("--memory-swap=256m", "--memory-swap=1g")])

    def test_artifact_containers_keep_256m(self):
        flags = sandbox.artifact_flags("N")
        self.assertIn("--memory=256m", flags)
        self.assertIn("--memory-swap=256m", flags)

    def test_eda_command_is_fixed(self):
        self.assertEqual(sandbox.HARNESS_EDA_COMMAND, ("python", "-I", "/opt/openvef/harness.py", "--eda"))


class RefusalTests(unittest.TestCase):
    def harness(self, args: list[str], request: dict) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-I", "-B", str(REPO / "sandbox" / "harness.py"), *args],
                              input=json.dumps(request), capture_output=True, text=True, timeout=60)

    def test_harness_refuses_every_artifact_task_with_eda(self):
        for task in ("factory", "checker", "simulate", "export", "interface", "icarus"):
            with self.subTest(task=task):
                p = self.harness(["--eda"], {"task": task, "driver_source": "", "checker_source": "", "seed": 0})
                line = [ln for ln in p.stdout.splitlines() if ln.startswith("OPENVEF_SANDBOX_RESULT ")]
                self.assertEqual(len(line), 1, p.stdout + p.stderr)
                result = json.loads(line[0][len("OPENVEF_SANDBOX_RESULT "):])
                self.assertIn("refused in the EDA container (D-041)", result["error"])

    def test_harness_rejects_unknown_arguments(self):
        p = self.harness(["--memory"], {"task": "yosys"})
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("OPENVEF_SANDBOX_RESULT", p.stdout)

    def test_launcher_refuses_eda_for_other_tasks(self):
        with self.assertRaises(sandbox.SandboxUnavailable):
            sandbox.run_harness({"task": "checker"}, 5, eda=True)
        with self.assertRaises(sandbox.SandboxUnavailable):
            sandbox.run_in_sandbox(["python", "-I", "/opt/openvef/harness.py"], b"{}", 5, eda=True)

    def test_run_yosys_uses_the_eda_container(self):
        with mock.patch.object(eda, "run_harness",
                               return_value=sandbox.SandboxResult(False, 0, {"runs": []}, "")) as rh:
            eda.run_yosys({}, ["stat"], 10)
        self.assertTrue(rh.call_args.kwargs["eda"])

    def test_broker_mode_marks_eda_requests(self):
        sent = []
        with mock.patch.object(sandbox.sys, "__stdout__") as out, \
                mock.patch.object(sandbox.sys, "__stdin__") as inp:
            out.write.side_effect = sent.append
            inp.readline.return_value = "OPENVEF_SANDBOX_REPLY TIMEOUT\n"
            sandbox._via_broker(b"{}", 5.0, eda=True)
            sandbox._via_broker(b"{}", 5.0)
        self.assertTrue(sent[0].startswith("OPENVEF_SANDBOX_REQUEST_EDA 5 "))
        self.assertTrue(sent[1].startswith("OPENVEF_SANDBOX_REQUEST 5 "))


class BrokerTests(unittest.TestCase):
    def test_broker_script_starts_the_eda_container_with_the_fixed_command(self):
        script = (REPO / "runner" / "run_f18_container.sh").read_text(encoding="utf-8")
        self.assertIn('"OPENVEF_SANDBOX_REQUEST_EDA "*)', script)
        self.assertIn('mapfile -t flags < <(eda_flags "$name"); cmd=(python -I /opt/openvef/harness.py --eda)', script)
        self.assertIn("OPENVEF_EDA_FLAGS_B64", script)

    def test_container_test_broker_allows_eda_only_with_its_command(self):
        tag, name = "openvef-sandbox:t", "openvef-0123456789ab"
        ok = ["run", *sandbox.eda_flags(name), tag, *sandbox.HARNESS_EDA_COMMAND]
        self.assertTrue(CT.allowed(ok, tag))
        self.assertFalse(CT.allowed(["run", *sandbox.eda_flags(name), tag, "python", "-I", "/opt/openvef/harness.py"],
                                    tag))
        self.assertFalse(CT.allowed(["run", *sandbox.eda_flags(name), tag, "sh", "-c", "id"], tag))


class FreezeTests(unittest.TestCase):
    def test_record_verifies_and_is_listed_in_the_addendum(self):
        record = freeze.load(REPO, RC.EDA_FREEZE_RECORD)
        self.assertEqual(freeze.verify(REPO, record)["changed"], [])
        addendum = (REPO / "docs" / "FREEZE-RECORD-2026-11-24.md").read_text(encoding="utf-8")
        self.assertIn("### Addendum D-041 to Amendment D-037", addendum)
        for rel in (RC.EDA_ARGS_REL, RC.EDA_FREEZE_RECORD):
            self.assertIn(f"| `{rel}` | `{freeze.ref_sha256(rel, REPO)}` |", addendum)

    def test_d037_record_unchanged(self):
        self.assertEqual(freeze.ref_sha256(RC.MITER_FREEZE_RECORD, REPO),
                         "52bb84607250051f913b3cfed48f56fb7d9bdf9b3615bad1cb3a2a0b18f0aba0")

    def test_miter_settings_carry_the_memory_and_timeout_stays(self):
        s = RC.miter_settings(64)
        self.assertEqual((s["eda_memory"]["memory"], s["solver_timeout_s"]), ("1g", 300))

    def test_changed_flags_file_stops(self):
        real = freeze.verify

        def changed(repo, record):
            v = real(repo, record)
            return {**v, "changed": ["M2"]} if record["record_id"].endswith("D-041") else v
        with mock.patch.object(RC.freeze, "verify", side_effect=changed):
            with self.assertRaises(RC.MiterFreezeError):
                RC.miter_settings(64)


if __name__ == "__main__":
    unittest.main()
