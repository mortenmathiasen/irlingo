"""Unit tests of tools/ircapture.py (run with PYTHONPATH=tools)"""

import contextlib
import glob
import io
import json
import os
import queue
import tempfile
import unittest

import ir2irlingo
import ircapture

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def nec(command, address=0x00):
    """An NEC code as the receiver logs it: marks positive, spaces negative,
    with the receiver's idle time as a final space."""
    values = [9000, -4500]
    for byte in (address, address ^ 0xFF, command, command ^ 0xFF):
        for i in range(8):
            values += [560, -1690 if byte >> i & 1 else -560]
    return values + [560, -25000]


class Log:
    """Builds a log as `esphome logs` prints it."""

    def __init__(self, start=12 * 3600):
        self.time = start
        self.lines = ["INFO Successfully connected to ir-carrier"]

    def line(self, text, after=0.0):
        self.time += after
        h, rest = divmod(self.time, 3600)
        m, s = divmod(rest, 60)
        self.lines.append("\x1b[0;32m[%02d:%02d:%06.3f][I][ircapture:042]: %s\x1b[0m"
                          % (h, m, s, text))

    def press(self, code, frequency=37810, duty=0.37, repeats=0, gap=3.0):
        if frequency:
            self.line("carrier frequency=%d duty=%.2f cycles=189" % (frequency, duty), gap)
        else:
            self.time += gap
        self.line("code begin count=%d" % len(code), 0.07)
        for i in range(0, len(code), 40):
            self.line("code %d: %s" % (i, ",".join(str(v) for v in code[i:i + 40])))
        self.line("code end")
        for _ in range(repeats):
            # NEC repeats are short; a remote repeating the whole code is
            # one press too
            self.line("code begin count=%d" % len(code), 0.11)
            self.line("code 0: %s" % ",".join(str(v) for v in code))
            self.line("code end")


def recorder(log, timeout=0.5):
    events = queue.Queue()
    ircapture.parse_log(log.lines, events)
    return ircapture.Recorder(events, timeout=timeout, out=io.StringIO())


class ParseLogTest(unittest.TestCase):
    def test_events(self):
        log = Log()
        log.press(nec(0x45))
        log.lines.append("[12:00:09.000][D][sensor:093]: unrelated")
        events = queue.Queue()
        ircapture.parse_log(log.lines, events)
        carrier = events.get_nowait()
        self.assertEqual(("carrier", 37810, 0.37), carrier[:3])
        code = events.get_nowait()
        self.assertEqual("code", code[0])
        self.assertEqual(nec(0x45), code[1])
        self.assertAlmostEqual(12 * 3600 + 3.07, code[2], places=2)
        self.assertEqual("eof", events.get_nowait()[0])

    def test_incomplete_code_is_dropped(self):
        events = queue.Queue()
        ircapture.parse_log(["[12:00:00.000][I][ircapture:042]: code begin count=3",
                             "[12:00:00.001][I][ircapture:042]: code 0: 1,-2,3"], events)
        self.assertEqual("eof", events.get_nowait()[0])


class RecordTest(unittest.TestCase):
    def test_two_presses(self):
        log = Log()
        log.press(nec(0x45), frequency=37800)
        log.press(nec(0x45), frequency=37820)
        capture = recorder(log).record("ON")
        self.assertEqual({"key": "ON"}, capture["features"])
        self.assertEqual(38000, capture["frequency"])
        self.assertEqual(37810, capture["measured_frequency"])
        self.assertEqual(0.37, capture["measured_dutycycle"])
        # the receiver's idle time is not part of the code
        self.assertEqual([abs(v) for v in nec(0x45)[:-1]], capture["durations"])

    def test_presses_are_averaged(self):
        log = Log()
        log.press([9000, -4500, 560, -1700, 600, -25000])
        log.press([9100, -4500, 580, -1680, 560, -25000])
        capture = recorder(log).record("ON")
        self.assertEqual([9050, 4500, 570, 1690, 580], capture["durations"])

    def test_repeats_belong_to_the_press(self):
        log = Log()
        log.press(nec(0x45), repeats=3)
        log.press(nec(0x45), repeats=2)
        rec = recorder(log)
        rec.record("ON")
        # only the end of the log is left: the repeats were not taken as presses
        self.assertEqual(["eof"], [e[0] for e in rec.pending])
        self.assertTrue(rec.events.empty())

    def test_presses_that_differ_are_recorded_again(self):
        log = Log()
        log.press(nec(0x45))
        log.press(nec(0x47))
        log.press(nec(0x47))
        log.press(nec(0x47))
        rec = recorder(log)
        capture = rec.record("OFF")
        self.assertEqual([abs(v) for v in nec(0x47)[:-1]], capture["durations"])
        self.assertIn("differ", rec.out.getvalue())

    def test_without_carrier(self):
        log = Log()
        log.press(nec(0x45), frequency=0)
        log.press(nec(0x45), frequency=0)
        capture = recorder(log).record("ON")
        self.assertNotIn("frequency", capture)

    def test_no_press(self):
        with self.assertRaises(ircapture.IrCaptureError):
            recorder(Log(), timeout=0.05).record("ON")

    def test_no_second_press(self):
        log = Log()
        log.press(nec(0x45))
        with self.assertRaisesRegex(ircapture.IrCaptureError, "second"):
            recorder(log, timeout=0.05).record("ON")


class MainTest(unittest.TestCase):
    def test_replay_and_derive(self):
        commands = {"ON": 0x45, "OFF": 0x47, "TIMER": 0x46, "ON_1": 0x44, "OFF_1": 0x43}
        log = Log()
        for command in commands.values():
            log.press(nec(command))
            log.press(nec(command))
        with tempfile.TemporaryDirectory() as tmp:
            replay = os.path.join(tmp, "candles.log")
            with open(replay, "w") as f:
                f.write("\n".join(log.lines) + "\n")
            output = os.path.join(tmp, "candles.jsonl")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                args = ["--replay", replay, "-o", output, "--timeout", "0.5"]
                for key in commands:
                    args += ["--key", key]
                ircapture.main(args)
            self.assertIn("--dutycycle 0.37", out.getvalue())
            captures = ir2irlingo.load_captures([output])
        self.assertEqual(list(commands), [c["features"]["key"] for c in captures])
        remote, failures = ir2irlingo.build_remote(captures, "Candles")
        self.assertEqual([], failures)
        self.assertEqual(38000, remote["frequency"])

    def test_needs_a_source(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            ircapture.main(["-o", "x.jsonl"])


class RecordedRemotesTest(unittest.TestCase):
    """Every recording tests/ircapture/NAME.jsonl derives the remote
    conf/remotes/MANUFACTURER/NAME.json again, with the remote's duty cycle"""

    def test_recordings(self):
        recordings = sorted(glob.glob(os.path.join(HERE, "ircapture", "*.jsonl")))
        self.assertTrue(recordings)
        for recording in recordings:
            name = os.path.splitext(os.path.basename(recording))[0]
            with self.subTest(name):
                remotes = glob.glob(os.path.join(ROOT, "conf", "remotes", "*", name + ".json"))
                self.assertEqual(1, len(remotes), "conf/remotes/*/%s.json" % name)
                with open(remotes[0]) as f:
                    stored = json.load(f)
                captures = ir2irlingo.load_captures([recording])
                # as recording does: hard-coding the codes ir2irlingo cannot
                # explain only when needed
                for fallback in (False, True):
                    try:
                        remote, failures = ir2irlingo.build_remote(
                            captures, "", dutycycle=stored.get("dutycycle"), fallback=fallback)
                    except ir2irlingo.Ir2IrlingoError:
                        continue
                    if not failures:
                        break
                self.assertEqual([], failures)
                for setting in ("frequency", "dutycycle", "symboldefinitions", "checksums", "template", "features"):
                    self.assertEqual(stored.get(setting), remote.get(setting), setting)


if __name__ == "__main__":
    unittest.main()
