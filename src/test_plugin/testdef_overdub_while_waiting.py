#! /usr/bin/env python3
"""
Tests for NO_LOOP_PULSE_FIX (plugin.cc): Overdub, Multiply, Insert,
Replace, or Substitute pressed with no loop to work on.

Each sends a pulse on the sync output when it acts at once, for what
follows this loop: its other channels, and loops that sync to it.  Stock
sends it even when there is no loop, so that nothing starts.  With Sync on
and a stereo loop's first take waiting for the beat, the other channel took
that pulse for the beat and started recording at the press, while channel 0
waited: two loops of different lengths, drifting apart.
"""

import unittest
import test_engine
from testdef_late_stop_any_command import LateStopAnyCommandTestCase


class OverdubWhileWaitingTestCase(LateStopAnyCommandTestCase):

    CHANNELS = 2

    def setUp(self):
        super().setUp()
        test_engine.cvar.g_late_hit_window_ms = 0.0
        self.looper.set_port(test_engine.MuteQuantized, 0.0)
        self.looper.set_replace_quantized(0, False)
        self.looper.set_replace_quantized(1, False)
        self.wait_cycles(1)
        self.looper.sync_inject_period = 1 << 40     # none by itself
        self.wait_buffers(3)
        self.looper.split_blocks = 0

    def channel_states(self):
        return [self.looper.get_channel_state(c) for c in (0, 1)]

    def beat(self, after):
        """The next beat, `after` samples from now; return its frame.
        There are no others: the test says when they come, so nothing here
        depends on how fast it runs."""
        at = self.looper.sync_clock + after
        self.looper.sync_pulse_at = at
        return at

    def wait_for_beat(self):
        """Press Record; the take waits for the beat."""
        self.press_at("RECORD", self.looper.sync_clock)
        self.assertEqual(self.state(), "WaitStart")

    def finish_take(self):
        """The beat comes; two cycles later the take ends on another."""
        start = self.beat(4 * self.buf)
        self.wait_state("Recording")
        self.press_at("RECORD", start + self.cycle)
        self.assertEqual(self.state(), "WaitStop")
        end = self.beat(self.cycle)
        self.wait_state("Playing")
        self.assertEqual(self.length(), end - start)

    def assertChannelsAlike(self, what):
        self.assertEqual(self.looper.split_blocks, 0,
                         f"{what}: the channels differed (states now"
                         f" {self.channel_states()}, lengths"
                         f" {[self.looper.get_channel_loop_length(c) for c in (0, 1)]})")


class TestOverdubWhileWaiting(OverdubWhileWaitingTestCase):

    def check(self, command):
        self.wait_for_beat()
        self.press_at(command, self.looper.sync_clock)
        self.assertEqual(self.channel_states(), [test_engine.LooperStateWaitStart] * 2,
                         f"{command} should not start a waiting take")
        self.finish_take()
        self.assertChannelsAlike(f"{command} while the first take waits")

    def testOverdub(self):
        self.check("OVERDUB")

    def testReplace(self):
        self.check("REPLACE")

    def testSubstitute(self):
        self.check("SUBSTITUTE")

    def testSubstitute_QuantizeOff(self):
        # Stock's Substitute sends the pulse only with Quantize off.
        self.looper.set_port(test_engine.Quantize, 0.0)
        self.check("SUBSTITUTE")

    def testNoLoop_NoPulse(self):
        # Loops that sync to this one must not start on it either.
        self.looper.set_port(test_engine.Sync, 0.0)
        self.wait_buffers(3)
        for command in ("OVERDUB", "REPLACE", "MULTIPLY", "INSERT", "SUBSTITUTE"):
            with self.subTest(command=command):
                before = self.looper.syncout_edge_count
                self.press_at(command, self.looper.sync_clock)
                self.wait_buffers(2)
                self.assertEqual(self.state(), "Off")
                self.assertEqual(self.looper.syncout_edge_count, before)

    def testOnALoop_StillSendsItsPulse(self):
        self.wait_for_beat()
        self.finish_take()
        # Quantize stays on: with it off a loop marks every sample as a
        # boundary, so no single pulse can be told apart.
        self.looper.set_port(test_engine.Sync, 0.0)
        self.wait_buffers(3)
        for command, state in (("OVERDUB", "Overdubbing"), ("REPLACE", "Replacing")):
            with self.subTest(command=command):
                before = self.looper.syncout_edge_count
                s = self.press_at(command, self.looper.sync_clock)
                self.wait_state(state)
                self.wait_buffers(2)
                self.assertEqual(self.looper.syncout_edge_count - before, 1)
                self.assertEqual(self.looper.syncout_edge_frame,
                                 s + self.looper.input_minus_sync)
                self.assertChannelsAlike(f"{command} on a loop")
                self.press_at(command, self.looper.sync_clock)
                self.wait_state("Playing")

    def testOverdubWhileATakeWaitsOverALoop(self):
        # Here there is something to overdub: it starts, on both channels.
        self.wait_for_beat()
        self.finish_take()
        self.wait_for_beat()
        self.press_at("OVERDUB", self.looper.sync_clock)
        self.wait_cycles(0.3)
        self.beat(4 * self.buf)
        self.wait_cycles(1.5)
        self.assertChannelsAlike("Overdub while a take waits over a loop")


if __name__ == "__main__":
    unittest.main()
