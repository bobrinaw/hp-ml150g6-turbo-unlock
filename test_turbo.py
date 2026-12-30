# SPDX-License-Identifier: GPL-2.0-only
"""Simulate the complete service in memory. No real devices or root required."""
import contextlib
import io
from pathlib import Path
import unittest
from unittest.mock import patch, mock_open

SCRIPT = compile(Path(__file__).with_name("xeon-turbo.py").read_text(),
                 "xeon-turbo.py", "exec")


class TurboTests(unittest.TestCase):
    def setUp(self):
        self.initial = {(c, 0x1A0): 0x4000850089 for c in (0, 4)}
        self.initial.update({(c, 0x199): 0x15 for c in range(16)})
        self.state = self.initial.copy()
        self.writes = []
        self.sensors = 8
        self.temp = 64000
        self.fail_once = None
        self.model = "X5560"

    def simulate(self):
        def read_text(p):
            if p.name == "cpuinfo":
                return self.model
            if p.name == "online":
                return "0-15"
            if p.name == "physical_package_id":
                return str(int(p.parents[1].name[3:]) // 4 % 2)
            if p.name.startswith("temp"):
                return str(self.temp if self.writes else 50000)
            raise AssertionError(str(p))

        def device(path, *args, **kwargs):
            cpu = int(Path(path).parent.name)
            handle = mock_open()()
            handle.fileno.return_value = cpu
            return handle

        def pread(cpu, count, reg):
            return self.state[cpu, reg].to_bytes(count, "little")

        def pwrite(cpu, data, reg):
            self.writes.append((cpu, reg))
            self.state[cpu, reg] = int.from_bytes(data, "little")
            if self.fail_once == (cpu, reg):
                self.fail_once = None
                raise IOError("simulated failure")
            return len(data)

        ns = {"open": device}

        def stop_after_poll(seconds):
            self.assertEqual(len(self.writes), 18)
            for key, value in self.state.items():
                self.assertEqual(value, 0x16 if key[1] == 0x199 else 0x850089)
            ns["finish"]()

        with contextlib.ExitStack() as stack:
            for target, func in [
                ("os.pread", pread), ("os.pwrite", pwrite),
                ("signal.signal", lambda *args: None),
                ("time.sleep", stop_after_poll),
                ("pathlib.Path.read_text", read_text),
                ("pathlib.Path.glob", lambda *args: [Path(f"temp{i}") for i in range(self.sensors)]),
            ]:
                stack.enter_context(patch(target, func))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            exec(SCRIPT, ns)

    def test_stop_restores(self):
        self.simulate()
        self.assertEqual(self.state, self.initial)
        self.assertEqual(len(self.writes), 36)

    def test_hot_restores(self):
        self.temp = 80000
        with self.assertRaisesRegex(RuntimeError, "Temperature stop"):
            self.simulate()
        self.assertEqual(self.state, self.initial)

    def test_partial_failure_restores(self):
        self.fail_once = (5, 0x199)
        with self.assertRaisesRegex(IOError, "simulated failure"):
            self.simulate()
        self.assertEqual(self.state, self.initial)

    def test_wrong_model(self):
        self.model = "other"
        with self.assertRaisesRegex(RuntimeError, "model"):
            self.simulate()
        self.assertFalse(self.writes)

    def test_missing_sensor(self):
        self.sensors = 7
        with self.assertRaisesRegex(RuntimeError, "sensors"):
            self.simulate()
        self.assertFalse(self.writes)

    def test_wrong_register(self):
        self.state[15, 0x199] = 0x16
        with self.assertRaisesRegex(RuntimeError, "MSR"):
            self.simulate()
        self.assertFalse(self.writes)


if __name__ == "__main__":
    unittest.main()
