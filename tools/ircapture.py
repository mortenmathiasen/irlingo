#!/usr/bin/env python3
"""Record the buttons of an IR remote, as captures for ir2irlingo.

The codes come from an ESPHome device with two IR receivers (see
doc/recording.md and doc/examples/ircapture-esphome.yaml):

  - a TSOP receiver, demodulating, e.g. a VS1838B, for the marks and spaces
  - a TSMP receiver, without demodulator, e.g. a TSMP58000 or TSMP98000,
    for the carrier frequency and duty cycle

The device logs every press under the tag "ircapture":

  carrier frequency=37810 duty=0.37 cycles=189
  code begin count=68
  code 0: 9036,-4522,578,-560,...
  code end

Each button is pressed twice; the two codes must agree. They are averaged
and appended to a JSON Lines file for ir2irlingo, one line per button:

  {"features": {"key": "ON"}, "frequency": 38000, "durations": [...],
   "measured_frequency": 37810, "measured_dutycycle": 0.37}

Examples:

  tools/ircapture.py --config ircapture.yaml -o candles.jsonl
  tools/ircapture.py --config ircapture.yaml -o candles.jsonl --key ON --key OFF
  tools/ircapture.py --replay saved.log -o candles.jsonl --key ON
"""

import argparse
import json
import queue
import re
import statistics
import subprocess
import sys
import threading
import time

ANSI = re.compile(r"\x1b\[[0-9;]*m")
LINE = re.compile(r"\[ircapture(?::\d+)?\]:\s*(.*)$")
STAMP = re.compile(r"^\[(\d+):(\d+):(\d+)(?:\.(\d+))?\]")
# Codes within this many seconds of the first are the remote repeating it
SAME_PRESS = 0.4


class IrCaptureError(Exception):
    pass


class Press:
    """The first code of a press and the carrier measured during it."""

    def __init__(self, durations, when):
        self.durations = durations
        self.when = when
        self.carriers = []      # (frequency, duty cycle)


def parse_log(lines, events):
    """Put the device's log lines on the queue as events:
    ("carrier", frequency, duty, time), ("code", durations, time), and
    ("eof", time) at the end. The time is the log's timestamp in seconds,
    or the time the line was read when it has none."""
    code = None
    for raw in lines:
        raw = ANSI.sub("", raw)
        m = LINE.search(raw)
        if not m:
            continue
        text = m.group(1).strip()
        now = time.time()
        stamp = STAMP.match(raw)
        if stamp:
            h, mi, s, frac = stamp.groups()
            now = int(h) * 3600 + int(mi) * 60 + int(s) + float("0." + (frac or "0"))
        if text.startswith("carrier "):
            fields = dict(kv.split("=", 1) for kv in text.split()[1:])
            events.put(("carrier", int(fields["frequency"]), float(fields["duty"]), now))
        elif text.startswith("code begin"):
            code = []
        elif text == "code end":
            if code:
                events.put(("code", code, now))
            code = None
        elif text.startswith("code ") and code is not None:
            code.extend(int(v) for v in text.split(":", 1)[1].split(","))
    events.put(("eof", time.time()))


class Recorder:
    def __init__(self, events, timeout=30, tolerance=0.25, out=None):
        self.events = events
        self.timeout = timeout
        self.tolerance = tolerance
        self.out = out
        self.pending = []

    def say(self, text):
        print(text, file=self.out or sys.stdout, flush=True)

    def _next_event(self, wait):
        if self.pending:
            return self.pending.pop(0)
        return self.events.get(timeout=max(wait, 0.01))

    def next_press(self):
        """The next press, or None when none comes within the timeout.

        A press ends SAME_PRESS seconds after its first code: by the log's
        timestamps, or when nothing more arrives in that time."""
        deadline = time.time() + self.timeout
        press, carriers, started = None, [], 0
        while True:
            wait = (started + SAME_PRESS if press else deadline) - time.time()
            try:
                event = self._next_event(wait)
            except queue.Empty:
                break
            if event[0] == "eof":
                self.pending.append(event)
                break
            if press and event[-1] > press.when + SAME_PRESS:
                self.pending.append(event)
                break
            if event[0] == "carrier":
                # the carrier receiver reports a moment before the code
                carriers.append(event[1:3])
            elif event[0] == "code" and press is None:
                durations = [abs(v) for v in event[1]]
                if len(durations) % 2 == 0:
                    # the receiver's idle time, after the final mark
                    durations.pop()
                press = Press(durations, event[2])
                started = time.time()
        if press:
            press.carriers = carriers
        return press

    def agree(self, a, b):
        return len(a) == len(b) and all(
            abs(x - y) <= self.tolerance * max(x, y) + 60 for x, y in zip(a, b))

    def record(self, key):
        """The capture of one button, pressed twice."""
        while True:
            self.say("Press %s now..." % key)
            first = self.next_press()
            if not first:
                raise IrCaptureError("no code received for %s" % key)
            self.say("  got %d marks and spaces. Press %s again to confirm..."
                     % (len(first.durations), key))
            second = self.next_press()
            if not second:
                raise IrCaptureError("no second code received for %s" % key)
            if self.agree(first.durations, second.durations):
                break
            self.say("  the two codes differ (%d and %d marks and spaces): again"
                     % (len(first.durations), len(second.durations)))
        capture = {"features": {"key": key},
                   "durations": [round((x + y) / 2)
                                 for x, y in zip(first.durations, second.durations)]}
        carriers = first.carriers + second.carriers
        if carriers:
            measured = statistics.median(f for f, _ in carriers)
            capture["frequency"] = int(round(measured / 1000.0) * 1000)
            capture["measured_frequency"] = int(measured)
            capture["measured_dutycycle"] = round(statistics.median(d for _, d in carriers), 2)
            self.say("  carrier %.2f kHz, duty cycle about %.0f %%"
                     % (measured / 1000, capture["measured_dutycycle"] * 100))
        else:
            self.say("  no carrier measured: ir2irlingo will assume 38 kHz")
        return capture


def drain(events):
    while True:
        try:
            if events.get_nowait()[0] == "eof":
                return
        except queue.Empty:
            return


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-o", "--output", required=True, help="capture file to append to (JSON Lines)")
    p.add_argument("--key", action="append",
                   help="button to record; repeat for more (default: ask for each)")
    p.add_argument("--config", help="the ESPHome YAML file of the recording device")
    p.add_argument("--device", help="the device's address (default: found by ESPHome)")
    p.add_argument("--esphome", default="esphome", help="the esphome command")
    p.add_argument("--replay", help="read a saved log instead of the device")
    p.add_argument("--timeout", type=float, default=30, help="seconds to wait for a press")
    p.add_argument("--tolerance", type=float, default=0.25,
                   help="relative difference allowed between the two presses")
    args = p.parse_args(argv)
    if not args.config and not args.replay:
        p.error("give --config, or --replay")

    events = queue.Queue()
    if args.replay:
        lines = open(args.replay)
    else:
        command = [args.esphome, "logs", args.config]
        if args.device:
            command += ["--device", args.device]
        try:
            proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, bufsize=1)
        except OSError as e:
            sys.exit("ircapture: cannot run %s: %s" % (args.esphome, e.strerror))
        lines = proc.stdout
    threading.Thread(target=parse_log, args=(lines, events), daemon=True).start()
    if not args.replay:
        time.sleep(3)           # let esphome connect; skip what it logs first
        drain(events)

    recorder = Recorder(events, args.timeout, args.tolerance)
    if args.key:
        keys = iter(args.key)
    else:
        keys = iter(lambda: input("Button name (empty to finish): ").strip(), "")
    duties = []
    try:
        for key in keys:
            capture = recorder.record(key)
            with open(args.output, "a") as f:
                f.write(json.dumps(capture) + "\n")
            duties.append(capture.get("measured_dutycycle"))
            recorder.say("  saved %s in %s" % (key, args.output))
    except IrCaptureError as e:
        sys.exit("ircapture: %s" % e)
    duties = [d for d in duties if d is not None]
    if duties:
        recorder.say("Next: tools/ir2irlingo.py %s --dutycycle %.2f -o REMOTE.json"
                     % (args.output, statistics.median(duties)))
    recorder.say("Share the remote with others: see \"Sharing a recorded remote\" in doc/recording.md")


if __name__ == "__main__":
    main()
