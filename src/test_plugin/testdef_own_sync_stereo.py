#! /usr/bin/env python3
"""
Tests for a stereo loop that is its own sync source ("Sync to Loop 1" and
this is loop 1, the engine's default).

Channel 0 runs with Sync off there.  The other channels used to run with
Sync on and wait for the pulses channel 0 sends when it starts, stops, or
restarts.  The fork places such edges on the press, so a take can start
before its command (trigger_latency + free_preroll_ms > input_latency) or
after it, and a restart is placed by the press.  A waiting channel knew
nothing of that: it missed the start of an early take and recorded the
pass after it, and restarted at another position.  Now every channel runs
with Sync off, so all act on the press alike.  Only a take that waits for
the trigger threshold still starts where channel 0's did (bFollowsChannel0,
plugin.hpp), since channel 0's input decides when.

Also: a take sends its pulse on its first recorded sample wherever it
starts, for other loops that sync to this one.  It used to send it at loop
position 0 only, which an early take never records live.

The harness gives both channels the same input, and counts the blocks after
which they are not alike (split_blocks).
"""

import unittest
import test_engine
from testdef_trigger_latency_all_edges import (TriggerLatencyAllEdgesTestCase,
                                               ENABLED, PREROLL)

# Every command that ends a take, and the state it leaves.
ENDS = (("RECORD", "Playing"), ("OVERDUB", "Overdubbing"), ("MUTE", "Muted"),
        ("MUTE_TRIGGER", "Muted"), ("TRIGGER", "Playing"),
        ("ONESHOT", "OneShot"), ("PAUSE", "Paused"), ("REVERSE", "Playing"),
        ("MULTIPLY", "Multiplying"), ("INSERT", "Inserting"),
        ("REPLACE", "Replacing"), ("SUBSTITUTE", "Substitute"))


@unittest.skipUnless(ENABLED, "TRIGGER_LATENCY_ALL_EDGES is 0")
class OwnSyncStereoTestCase(TriggerLatencyAllEdgesTestCase):

    CHANNELS = 2

    def setUp(self):
        super().setUp()
        self.looper.own_sync = True
        self.wait_buffers(2)
        self.looper.split_blocks = 0

    def press(self, command, after=0.1):
        """Press `command`, then let `after` cycles go by."""
        frame = self.press_at(command, self.looper.sync_clock)
        self.wait_cycles(after)
        return frame

    def assertChannelsAlike(self, what):
        """The channels were alike after every block so far."""
        n = self.looper.split_blocks
        self.assertEqual(n, 0, f"{what}: the channels differed after {n} blocks"
                         f" (states now {self.channel_states()}, lengths"
                         f" {[self.looper.get_channel_loop_length(c) for c in (0, 1)]})")
    def channel_states(self):
        return [self.looper.get_channel_state(c) for c in (0, 1)]

    def clear(self):
        self.press("UNDO_ALL")
        if self.state() == "OffMuted":
            self.press("MUTE_OFF")
        self.wait_state("Off")
        self.wait_cycles(0.1)
        self.looper.split_blocks = 0


class OwnSyncStereoMixin:

    def testTakeAndStop(self):
        s0, s1 = self.take(int(0.6 * self.cycle))
        self.assertEqual(self.length(), s1 - s0)
        self.wait_cycles(1.5)
        self.assertChannelsAlike("Record, Record")

    def testEveryEndOfATake(self):
        for command, state in ENDS:
            with self.subTest(command=command):
                self.press("RECORD", 0.6)
                self.assertEqual(self.state(), "Recording")
                self.press(command, 0.3)
                self.assertEqual(self.state(), state)
                self.assertChannelsAlike(f"a take ended by {command}")
            self.clear()

    def testRestarts(self):
        self.take(int(0.6 * self.cycle))
        for commands in (("TRIGGER",), ("MUTE", "MUTE_TRIGGER"), ("ONESHOT",)):
            with self.subTest(commands=commands):
                for command in commands:
                    self.press(command, 0.25)
                self.assertChannelsAlike("a restart by " + ", ".join(commands))
            self.looper.split_blocks = 0

    def testNextTakes(self):
        # Over the playing loop, and out of an overdub.
        self.take(int(0.6 * self.cycle))
        self.press("RECORD", 0.5)
        self.press("RECORD", 0.3)
        self.assertChannelsAlike("a take over a playing loop")
        self.press("OVERDUB", 0.3)
        self.press("RECORD", 0.5)
        self.press("RECORD", 0.3)
        self.assertChannelsAlike("a take out of an overdub")

    def testQuantizedCommands(self):
        self.looper.set_port(test_engine.Quantize, 1.0)
        self.looper.set_port(test_engine.OverdubQuantized, 1.0)
        self.take(int(0.6 * self.cycle))
        for command in ("OVERDUB", "OVERDUB", "MUTE", "MUTE", "MULTIPLY", "MULTIPLY"):
            self.press(command, 0.8)
            self.assertChannelsAlike(f"quantized {command}")

    def testPulseOnTheFirstSample(self):
        # What a loop that syncs to this one waits for.
        before = self.looper.syncout_edge_count
        s0 = self.press_at("RECORD", self.looper.sync_clock + 2 * self.buf)
        self.wait_state("Recording")
        self.wait_buffers(2)
        self.assertEqual(self.looper.syncout_edge_count - before, 1,
                         "a take should send one pulse as it starts")
        first = max(0, self.IL - self.TL - self.P())
        self.assertEqual(self.looper.syncout_edge_frame,
                         s0 + self.looper.input_minus_sync + first)


class TestOwnSyncEqual(OwnSyncStereoMixin, OwnSyncStereoTestCase):
    IL = TL = 600


class TestOwnSyncTakesWait(OwnSyncStereoMixin, OwnSyncStereoTestCase):
    """trigger_latency < input_latency: the edges wait after the command."""


class TestOwnSyncTakesEarly(OwnSyncStereoMixin, OwnSyncStereoTestCase):
    """The engine's own setting when nothing is set: 0 and one period."""
    IL = 0
    TL = 1024


@unittest.skipUnless(PREROLL, "FREE_PREROLL is 0")
class TestOwnSyncPreroll(OwnSyncStereoMixin, OwnSyncStereoTestCase):
    IL = 743
    OL = 743
    TL = 611
    PREROLL_MS = 30


@unittest.skipUnless(PREROLL, "FREE_PREROLL is 0")
class TestOwnSyncPrerollUnderWait(OwnSyncStereoMixin, OwnSyncStereoTestCase):
    """A pre-roll shorter than the wait: the take starts at position 0."""
    PREROLL_MS = 5


class OwnSyncThresholdTestCase(OwnSyncStereoTestCase):
    """With a trigger threshold channel 0's input decides when a take
    starts.  The other channel's is quieter here and never passes the
    threshold, so it starts only if it follows."""

    QUIET, LOUD = 0.1, 0.7

    def setUp(self):
        super().setUp()
        self.looper.input_ramp = False
        self.looper.others_input_scale = 0.5
        self.looper.input_inject_value = self.QUIET
        self.looper.set_port(test_engine.TriggerThreshold, 0.5)
        self.wait_buffers(2)
        self.looper.split_blocks = 0

    def threshold_take(self, end, press_while_waiting=None):
        self.press("RECORD", 0.2)
        if press_while_waiting:
            self.press(press_while_waiting, 0.2)
        self.assertEqual(self.channel_states(),
                         [test_engine.LooperStateWaitStart] * 2)
        self.looper.input_inject_value = self.LOUD
        self.wait_cycles(1.2)    # long enough that a Once is still on after
        self.assertEqual(self.channel_states(),
                         [test_engine.LooperStateRecording] * 2)
        self.press(end, 0.3)
        self.looper.input_inject_value = self.QUIET


class OwnSyncThresholdMixin:

    def testEveryEndOfATake(self):
        for command, state in ENDS:
            with self.subTest(command=command):
                self.threshold_take(command)
                self.assertEqual(self.state(), state)
                self.assertChannelsAlike(f"a threshold take ended by {command}")
            self.clear()

    def testRestarts(self):
        self.threshold_take("RECORD")
        for command in ("TRIGGER", "MUTE", "MUTE_TRIGGER", "ONESHOT"):
            self.press(command, 0.25)
            self.assertChannelsAlike(f"{command} after a threshold take")

    def testCommandsWhileWaiting(self):
        # With nothing there to work on (NO_LOOP_PULSE_FIX, plugin.cc).
        for command in ("OVERDUB", "MULTIPLY", "INSERT", "REPLACE", "SUBSTITUTE"):
            with self.subTest(command=command):
                self.threshold_take("RECORD", press_while_waiting=command)
                self.assertChannelsAlike(f"{command} while a threshold take waits")
            self.clear()


class TestOwnSyncThresholdEqual(OwnSyncThresholdMixin, OwnSyncThresholdTestCase):
    IL = TL = 600


class TestOwnSyncThresholdEarly(OwnSyncThresholdMixin, OwnSyncThresholdTestCase):
    """trigger_latency > input_latency: takes end before their command."""
    IL = 0
    TL = 1024


if __name__ == "__main__":
    unittest.main()
