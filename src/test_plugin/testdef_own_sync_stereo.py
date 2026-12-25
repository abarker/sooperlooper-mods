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

Also, for other loops that sync to this one: a take sends a pulse on its
first recorded sample wherever it starts, and one on the sample where it
ends, whatever ends it.  Both used to come at loop position 0 only.  An
early take never records that live, and is cut back at its end, so the
state after it starts past position 0 too.

And playback sync: such a loop must not lock to its own pulses.  It has
one buffer for its sync input and output, so it read back what it had just
sent, and moved to IL + OL past its start: on every pass, or, where a take
ends early, to the start of the loop instead of past it.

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

    def pulse_counts(self):
        return self.looper.syncout_count, self.looper.syncout_edge_count

    def assertPulseWhereItEnds(self, counts, pressed, what):
        """The first pulse since `counts` (pulse_counts(), read while the
        take records) is on the sample where the take ends: the press that
        ended it, plus the wait if there is one."""
        new = self.looper.syncout_count - counts[0]
        self.assertLess(new, 64, "more pulses than the harness keeps")
        frames = [self.looper.get_syncout_frame(counts[0] + k)
                  for k in range(new)]
        if self.looper.syncout_edge_count > counts[1]:
            frames.append(self.looper.syncout_edge_frame)
        end = (pressed + self.looper.input_minus_sync
               + max(0, self.IL - self.TL - self.P()))
        self.assertTrue(frames, f"{what}: no pulse at its end")
        self.assertEqual(min(frames) - end, 0,
                         f"{what}: samples from its end to the pulse")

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

    def testPulseWhereATakeEnds(self):
        # What a loop that syncs to this one, and records with it, stops on.
        # Quantize on (off, every sample has a pulse), and Mute's quant box,
        # so that no command sends the pulse by itself.
        self.looper.set_port(test_engine.MuteQuantized, 1.0)
        commands = [command for command, _ in ENDS]
        if self.IL == self.TL and not self.P():
            # Nothing moves the end: Reverse turns around at once and sends
            # no pulse there, as in stock.
            commands.remove("REVERSE")
        # Multiply and Insert also on 8th and loop: their own pulses come at
        # fewer places than an overdub's.  A tempo, or an 8th is one sample.
        self.looper.set_port(test_engine.TempoInput, 120.0)
        layers = ("MULTIPLY", "INSERT")
        for quantize, commands in ((1.0, commands), (2.0, layers), (3.0, layers)):
            self.looper.set_port(test_engine.Quantize, quantize)
            for command in commands:
                with self.subTest(command=command, quantize=quantize):
                    self.press("RECORD", 0.6)
                    self.assertEqual(self.state(), "Recording")
                    counts = self.pulse_counts()
                    s1 = self.press(command, 0.3)
                    self.assertPulseWhereItEnds(counts, s1, f"a take ended by {command}")
                self.clear()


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


class OwnSyncPlaybackSyncTestCase(OwnSyncStereoTestCase):
    """Playback sync on, Quantize on, a tempo, and one buffer for channel
    0's sync input and output, as in the engine."""

    def setUp(self):
        super().setUp()
        self.looper.own_sync_in_place = True
        self.looper.set_port(test_engine.Quantize, 1.0)
        self.looper.set_port(test_engine.MuteQuantized, 1.0)
        # Playback sync does nothing without both of these.
        self.looper.set_port(test_engine.TempoInput, 120.0)
        self.looper.set_port(test_engine.EighthPerCycleLoop, 8.0)
        self.wait_buffers(2)
        self.looper.split_blocks = 0

    def tearDown(self):
        for port in (test_engine.PlaybackSync, test_engine.MuteQuantized,
                     test_engine.TempoInput, test_engine.EighthPerCycleLoop):
            self.looper.set_port(port, 0.0)
        self.looper.own_sync_in_place = False
        super().tearDown()

    def exact_take(self, end, playback_sync):
        """A take of a whole number of blocks ended with `end`; return the
        frame of the press that ended it, and the length."""
        self.looper.set_port_next_block(test_engine.PlaybackSync, playback_sync)
        self.wait_buffers(2)
        blocks = int(0.6 * self.cycle) // self.buf
        s0 = self.press_at("RECORD", self.looper.sync_clock + 2 * self.buf)
        s1 = self.press_at(end, s0 + blocks * self.buf)
        self.assertEqual(s1 - s0, blocks * self.buf)
        return s1, s1 - s0

    def place(self, since, length, direction=1):
        """The loop's position less the time since the press at sync frame
        `since` (plus it, where the loop runs backwards; 0: neither), less
        whole passes."""
        for _ in range(100):
            clock = self.looper.input_clock
            while self.looper.input_clock == clock:
                pass                      # until a block has just ended
            clock = self.looper.input_clock
            blocks = self.looper.process_count
            pos = self.looper.get_control_value(test_engine.LoopPosition)
            if (self.looper.input_clock == clock
                    and self.looper.process_count == blocks):
                gone = clock - self.looper.input_minus_sync - since
                return round(pos * self.sr - direction * gone) % length
        self.fail("never read a position between two blocks")


class TestOwnSyncPlaybackSync(OwnSyncPlaybackSyncTestCase):
    """The latencies set: the loop lost IL + OL on every pass."""
    IL = OL = TL = 743

    def testEveryPassIsWhole(self):
        s1, length = self.exact_take("RECORD", 1.0)
        for k in range(4):
            self.assertEqual(self.place(s1, length), self.IL + self.OL,
                             f"about {k} passes after the take")
            self.wait_cycles(length / self.cycle)
        self.assertPlaysWithOffset(length, self.IL + self.OL)
        self.assertChannelsAlike("playback sync on")

    def testEveryPassIsWhole_8thAndLoop(self):
        for quantize in (2.0, 3.0):
            with self.subTest(quantize=quantize):
                self.looper.set_port(test_engine.Quantize, quantize)
                s1, length = self.exact_take("RECORD", 1.0)
                self.wait_cycles(3 * length / self.cycle)
                self.assertEqual(self.place(s1, length), self.IL + self.OL)
                self.assertChannelsAlike("playback sync on")
            self.clear()


class TestOwnSyncPlaybackSyncTakesEarly(OwnSyncPlaybackSyncTestCase):
    """The engine's own setting when nothing is set: a take came back one
    trigger_latency late."""
    IL = 0
    TL = 1024

    # The commands that send a pulse where the take ends, and which way the
    # loop then runs.
    COMMANDS = (("RECORD", 1), ("TRIGGER", 1), ("ONESHOT", 1), ("MUTE", 1),
                ("MUTE_TRIGGER", 1), ("PAUSE", 0), ("REVERSE", -1),
                ("SCRATCH", -1))

    def testEveryEndOfATake(self):
        for command, direction in self.COMMANDS:
            with self.subTest(command=command):
                places = []
                for playback_sync in (0.0, 1.0):
                    s1, length = self.exact_take(command, playback_sync)
                    places.append(self.place(s1, length, direction))
                    self.assertChannelsAlike(f"a take ended by {command}")
                    self.clear()
                self.assertEqual(places[1], places[0],
                                 f"the place in the loop ({length} samples), with"
                                 " playback sync on and off")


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
        counts = self.pulse_counts()
        s1 = self.press(end, 0.3)
        self.looper.input_inject_value = self.QUIET
        return counts, s1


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

    def testPulseWhereATakeEnds(self):
        self.looper.set_port(test_engine.Quantize, 1.0)
        for command in ("RECORD", "OVERDUB", "MUTE"):
            with self.subTest(command=command):
                counts, s1 = self.threshold_take(command)
                self.assertPulseWhereItEnds(counts, s1, f"a threshold take ended by {command}")
            self.clear()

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
