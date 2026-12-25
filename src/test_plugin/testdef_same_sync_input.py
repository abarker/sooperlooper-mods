#! /usr/bin/env python3
"""
Tests that every channel of a loop does the same (SAME_SYNC_INPUT, plugin.hpp).

The channels run the same code on the same commands.  Stock gives channel 0
the sync source, and the others channel 0's sync output.  That output is not
the source: with Sync off it carries the loop's own boundaries, and a take's
start mark (1) replaces the source's pulse (2) at that sample.  So a channel
that uses the pulses for more than starting and stopping on them can act
differently: the late-hit windows, playback sync, a restart that waits as
Sync goes off.  Now every channel gets the source, and only the start of a
take that waits for the trigger threshold is taken from channel 0.

The harness gives both channels the same input unless others_input_scale is
set, and counts the blocks after which they are not alike (split_blocks).
"""

import random
import unittest
import test_engine
from testdef_rel_sync_late_hit import RelSyncLateHitTestCase

LATENCY = 743
TRIGGER_LATENCY = 611


class SameSyncInputTestCase(RelSyncLateHitTestCase):

    CHANNELS = 2
    WINDOW = 200.0
    TEMPO = 60.0        # a cycle of two eighths: one second

    def setUp(self):
        super().setUp()
        # An exact tempo: playback sync and the restart slack need one.
        self.looper.sync_inject_period = 0
        self.cycle = int(self.sr * 60 / self.TEMPO)
        self.looper.set_port(test_engine.TempoInput, self.TEMPO)
        self.looper.set_port(test_engine.EighthPerCycleLoop, 2.0)
        self.restart_pulses(self.cycle // 3)
        test_engine.cvar.g_late_hit_window_ms = self.WINDOW
        self.looper.set_port(test_engine.InputLatency, float(LATENCY))
        self.looper.set_port(test_engine.OutputLatency, float(LATENCY))
        self.looper.set_port(test_engine.TriggerLatency, float(TRIGGER_LATENCY))
        self.looper.set_port(test_engine.Sync, 1.0)
        self.wait_cycles(1.5)
        self.looper.split_blocks = 0

    def tearDown(self):
        for port in (test_engine.InputLatency, test_engine.OutputLatency,
                     test_engine.TriggerLatency, test_engine.PlaybackSync,
                     test_engine.TriggerThreshold, test_engine.MuteQuantized,
                     test_engine.OverdubQuantized, test_engine.TempoInput):
            self.looper.set_port(port, 0.0)
        self.looper.others_input_scale = 1.0
        self.looper.own_sync = self.looper.own_sync_in_place = False
        super().tearDown()

    def set(self, port, value):
        """Set a port between two blocks, as the engine does."""
        self.looper.set_port_next_block(port, value)
        while self.looper.next_port >= 0:
            self.wait_buffers(1)

    def channel_states(self):
        return [self.looper.get_channel_state(c) for c in (0, 1)]

    def assertChannelsAlike(self, what):
        n = self.looper.split_blocks
        self.assertEqual(n, 0, f"{what}: the channels differed after {n} blocks"
                         f" (states now {self.channel_states()}, lengths"
                         f" {[self.looper.get_channel_loop_length(c) for c in (0, 1)]})")

    def press_in_cycle(self, command, phase):
        """Press `command` the next time the source is `phase` of a cycle
        past its pulse."""
        now = self.looper.sync_clock + 2 * self.buf
        return self.press_at(command, now + (int(phase * self.cycle) - now) % self.cycle)

    def two_cycle_take(self):
        """On the pulses, with Sync on."""
        self.press_in_cycle("RECORD", 0.7)
        self.wait_state("Recording")
        self.wait_cycles(1)
        self.press_in_cycle("RECORD", 0.7)
        self.wait_state("Playing")
        self.assertChannelsAlike("a take on the pulses")


class TestSameSyncInput(SameSyncInputTestCase):

    def testRecordAgainWhileWaitingToStop(self):
        # The take's start mark replaced the pulse in channel 0's output, so
        # the others counted from the pulse before it: channel 0 started
        # another take (late hit), the others a cycle later.
        self.press_in_cycle("RECORD", 0.7)
        self.wait_state("Recording")
        test_engine.cvar.g_late_hit_window_ms = 400.0
        stop = self.press_in_cycle("RECORD", 0.12)
        self.assertEqual(self.state(), "WaitStop")
        again = self.press_in_cycle("RECORD", 0.3)
        self.assertLess(again - stop, self.cycle // 2, "not in the same cycle")
        self.wait_cycles(1.5)
        self.assertChannelsAlike("Record, and Record twice more just after the start")

    def testPlaybackSyncWithSyncOff(self):
        # With Sync off channel 0's output carries the loop's own start,
        # and the others locked to that: IL + OL ahead of channel 0.
        self.two_cycle_take()
        self.set(test_engine.PlaybackSync, 1.0)
        self.wait_cycles(3)
        self.set(test_engine.Sync, 0.0)
        self.wait_cycles(3)
        self.assertChannelsAlike("playback sync, Sync turned off")
        self.looper.sync_inject_period = 0      # the transport stops
        self.wait_cycles(3)
        self.assertChannelsAlike("playback sync, Sync off, and no pulses")

    def testSyncOffWhileARestartWaits(self):
        # Channel 0 restarted on the source's next pulse, the others at
        # their own loop start.
        self.set(test_engine.MuteQuantized, 1.0)
        self.two_cycle_take()
        self.press_in_cycle("MUTE_ON", 0.7)
        self.wait_state("Muted")
        for phase in (0.55, 0.7, 0.85):
            self.press_in_cycle("MUTE_TRIGGER", phase)
            self.set(test_engine.Sync, 0.0)
            self.wait_cycles(3)
            self.assertChannelsAlike(f"Sync off after mute_trigger at {phase} of a cycle")
            self.set(test_engine.Sync, 1.0)
            self.press_in_cycle("MUTE_ON", 0.7)
            self.wait_cycles(1.5)

    def testThresholdStartWithSyncOff(self):
        # Only channel 0's input passes the threshold; the others follow.
        self.looper.input_ramp = False
        self.looper.input_inject_value = 0.1
        self.looper.others_input_scale = 0.5
        self.set(test_engine.Sync, 0.0)
        self.set(test_engine.TriggerThreshold, 0.5)
        self.wait_buffers(2)
        self.press_in_cycle("RECORD", 0.3)
        self.wait_cycles(1.2)       # pulses go by; nothing starts
        self.assertEqual(self.channel_states(), [test_engine.LooperStateWaitStart] * 2)
        self.looper.input_inject_value = 0.7
        self.wait_cycles(0.6)
        self.assertEqual(self.channel_states(), [test_engine.LooperStateRecording] * 2)
        self.press_in_cycle("RECORD", 0.6)
        self.wait_cycles(1)
        self.assertChannelsAlike("a take started by the threshold")


class RandomPressesMixin:
    """Seeded random commands and settings, in every way a loop can sync.
    Multiply is left out: it can hang the plugin (known, stock too)."""

    COMMANDS = ("RECORD",) * 5 + ("OVERDUB",) * 3 + ("MUTE",) * 2 + (
        "MUTE_TRIGGER", "MUTE_ON", "MUTE_OFF", "TRIGGER", "ONESHOT", "PAUSE",
        "UNDO", "REDO", "REVERSE", "REPLACE", "SUBSTITUTE", "UNDO_ALL")
    SYNCS = (1.0,)
    PLAYBACK_SYNC = (0.0, 1.0)
    TEMPO = 180.0
    PRESSES = 45
    SEEDS = (1, 2)

    def settings(self, rnd):
        self.set(test_engine.Sync, rnd.choice(self.SYNCS))
        self.set(test_engine.PlaybackSync, rnd.choice(self.PLAYBACK_SYNC))
        self.set(test_engine.MuteQuantized, rnd.choice((0.0, 1.0)))
        self.set(test_engine.OverdubQuantized, rnd.choice((0.0, 1.0)))

    def testRandomPresses(self):
        for seed in self.SEEDS:
            rnd = random.Random(seed)
            done = []
            for k in range(self.PRESSES):
                if k % 9 == 0:
                    self.settings(rnd)
                command = rnd.choice(self.COMMANDS)
                gap = rnd.choice((0.05, 0.1, 0.3, 0.6, 0.9))
                done.append((command, gap))
                self.press_at(command, self.looper.sync_clock + self.buf)
                self.wait_cycles(gap)
                self.assertChannelsAlike(f"seed {seed}, press {k}, the last ones {done[-6:]}")
            self.press_at("UNDO_ALL", self.looper.sync_clock)
            self.wait_cycles(1)


class TestRandomSyncOn(RandomPressesMixin, SameSyncInputTestCase):
    pass


class TestRandomSyncTurnedOnAndOff(RandomPressesMixin, SameSyncInputTestCase):
    SYNCS = (0.0, 1.0)


class TestRandomRelSync(RandomPressesMixin, SameSyncInputTestCase):
    SYNCS = (0.0, 2.0)


class TestRandomOwnSync(RandomPressesMixin, SameSyncInputTestCase):

    def setUp(self):
        super().setUp()
        self.looper.own_sync = True
        self.wait_buffers(2)


class TestRandomOwnSyncInPlace(RandomPressesMixin, SameSyncInputTestCase):
    """As the engine's default for loop 1."""

    def setUp(self):
        super().setUp()
        self.looper.own_sync = self.looper.own_sync_in_place = True
        self.wait_buffers(2)


class TestRandomThreshold(RandomPressesMixin, SameSyncInputTestCase):
    """Only channel 0's input passes the threshold."""
    SYNCS = (0.0, 1.0)

    def setUp(self):
        super().setUp()
        self.looper.input_ramp = False
        self.looper.input_inject_value = 0.7
        self.looper.others_input_scale = 0.5
        self.set(test_engine.TriggerThreshold, 0.5)
        self.wait_buffers(2)
        self.looper.split_blocks = 0


if __name__ == "__main__":
    unittest.main()
