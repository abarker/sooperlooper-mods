#! /usr/bin/env python3
"""
Regression tests for MULTIPLY_MEMORY_END_FIX (plugin.cc): a Multiply, with
Round on, that runs until the loop memory is used up.

Background
----------
The multiplied loop then needs the place of the loop it is made from, and
the Multiply has to stop.  With Round on, stock 1.7.9 only marked it as
ending, to go on to the end of the cycle, and tried the same sample again,
for ever: the audio thread hung.  With the fix it ends there, as it does
with Round off: the loop plays, whole cycles long, and is silent from
where the memory ran out.

Each scenario runs in a child process, as in testdef_trig_stop_memory.py,
with SL_SAMPLE_TIME=3 (2^18 samples: 5.46 s at 48 kHz).  A child whose
JACK callbacks stop says so, and ends.

The memory is first filled with a take at JUNK, removed again; the take
that is multiplied is at LEVEL, and the input silent after it.  So a
sample of the new loop is LEVEL (or 0.96 times it, and so on), 0, or
between them in a fade.  One below 0 is old memory.
"""

import json
import os
import subprocess
import sys
import time
import unittest

import engine_wrapper
import test_engine

HERE = os.path.dirname(os.path.abspath(__file__))
LEVEL, JUNK = 0.5, -0.2
FADE = 64


# ----------------------------------------------------------------------
# Child side (also used by testdef_overdub_long_multiply.py)

class Child:
    def __init__(self, client, chans, round_mode):
        self.chans = chans
        self.engine = engine_wrapper.Engine(client, chans)
        self.looper = L = self.engine.looper
        self.buf = int(L.get_buffer_size())
        self.sr = int(self.engine.get_sample_rate())
        test_engine.cvar.g_late_hit_window_ms = 0.0
        for port, value in ((test_engine.Sync, 0.0), (test_engine.Quantize, 0.0),
                            (test_engine.Round, float(round_mode)),
                            (test_engine.FadeSamples, float(FADE)),
                            (test_engine.InputLatency, 300.0),
                            (test_engine.OutputLatency, 500.0)):
            L.set_port(port, value)
        self.wait(2)
        # Old memory.
        L.input_inject_value = JUNK
        self.press("RECORD")
        self.secs(5.0)
        self.press("RECORD")
        self.press("UNDO_ALL")

    def wait(self, n):
        target = self.looper.process_count + n
        deadline = time.time() + 5 + 3.0 * n * self.buf / self.sr
        while self.looper.process_count < target:
            if time.time() > deadline:
                print("HANG", flush=True)
                os._exit(3)          # the audio thread cannot be joined
            time.sleep(0.001)

    def secs(self, s):
        self.wait(int(s * self.sr / self.buf) + 1)

    def press(self, command):
        self.engine.request(command)
        self.wait(3)

    def state(self):
        return engine_wrapper.states[self.engine.getState()]

    def take(self, secs):
        self.looper.input_inject_value = LEVEL
        self.press("RECORD")
        self.secs(secs)
        self.press("RECORD")
        self.looper.input_inject_value = 0.0
        self.wait(2)
        return self.looper.get_channel_loop_length(0)

    def report(self, **more):
        """State, length, and content of every channel, and whether it
        plays on and takes a new recording."""
        L = self.looper
        out = dict(more, sr=self.sr, state=self.state(), chans=[])
        for c in range(self.chans):
            n = L.get_channel_loop_length(c)
            x = [L.get_loop_sample(c, i) for i in range(0, n, 8)]
            out["chans"].append({
                "state": engine_wrapper.states[L.get_channel_state(c)],
                "length": n,
                "lowest": min(x) if x else None,
                "full": sum(8 for v in x if v > 0.7 * LEVEL),
                "silent": sum(8 for v in x if v == 0.0),
            })
        p0 = L.get_control_value(test_engine.LoopPosition)
        self.secs(0.3)
        out["position_moved"] = L.get_control_value(test_engine.LoopPosition) != p0
        self.press("UNDO_ALL")
        out["new_take"] = self.take(0.3)
        out["new_state"] = self.state()
        print(json.dumps(out), flush=True)


def _scenario(name, chans, round_mode):
    c = Child("SL_test_multmem", chans, round_mode)
    cycle = c.take(0.5)
    c.press("MULTIPLY")
    multiplying = c.state()
    c.secs(5.7)
    c.report(cycle=cycle, multiplying=multiplying)


# ----------------------------------------------------------------------
# Parent side

class MemoryTestCase(unittest.TestCase):

    script = os.path.abspath(__file__)

    def result(self, name, chans=1, round_mode=1):
        env = dict(os.environ, SL_SAMPLE_TIME="3",
                   PYTHONPATH=HERE + os.pathsep + os.environ.get("PYTHONPATH", ""))
        p = subprocess.run(
            [sys.executable, self.script, "--scenario", name, str(chans), str(round_mode)],
            cwd=HERE, env=env, capture_output=True, text=True, timeout=120)
        said = p.stdout + p.stderr[-2000:]
        self.assertNotIn("HANG", p.stdout, "the audio thread hung")
        self.assertGreaterEqual(p.returncode, 0, f"crashed (signal {-p.returncode})\n{said}")
        self.assertEqual(p.returncode, 0, said)
        lines = [l for l in p.stdout.splitlines() if l.startswith("{")]
        self.assertTrue(lines, said)
        return json.loads(lines[-1])

    def check_channels(self, r, state):
        self.assertEqual(r["state"], state)
        for ch in r["chans"]:
            self.assertEqual(ch["state"], state)
            self.assertGreaterEqual(ch["lowest"], 0.0, "old memory in the loop")
        for ch in r["chans"][1:]:
            self.assertEqual(ch, r["chans"][0], "the channels differ")
        self.assertGreater(r["new_take"], 0.2 * r["sr"])
        self.assertEqual(r["new_state"], "Playing", "no new take afterwards")


class TestMultiplyMemoryEnd(MemoryTestCase):

    def check(self, r):
        self.assertEqual(r["multiplying"], "Multiplying", "setup")
        self.check_channels(r, "Playing")
        n, cycle = r["chans"][0]["length"], r["cycle"]
        self.assertEqual(n % cycle, 0, f"loop {n} is not whole cycles of {cycle}")
        self.assertGreaterEqual(n, 2 * cycle)
        self.assertLessEqual(n, 1 << 18)
        # The multiplied part is kept: all but the cycle that did not fit
        # and what comes before the press in the first one.
        self.assertGreater(r["chans"][0]["full"], n - 2 * cycle)

    def testRoundOn(self):
        r = self.result("fills_memory")
        self.check(r)
        self.assertTrue(r["position_moved"])

    def testRoundOn_Stereo(self):
        self.check(self.result("fills_memory", chans=2))

    def testRoundOff_AsBefore(self):
        self.check(self.result("fills_memory", round_mode=0))


if __name__ == "__main__":
    if len(sys.argv) >= 5 and sys.argv[1] == "--scenario":
        _scenario(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    else:
        unittest.main()
