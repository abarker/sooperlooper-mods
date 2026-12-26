#! /usr/bin/env python3
"""
Regression tests for SELF_SOURCE_FILL_FIX (plugin.cc): an Overdub, Replace,
or Substitute on a multiplied loop longer than half of the loop memory,
before the loop has played to its end.

Background
----------
With Round off, the end of a Multiply leaves the rest of the last cycle to
be filled from the old loop as it plays.  A new layer needs as much room
as the loop.  When there is none, the layer goes into the loop itself,
which becomes its own source.  Stock 1.7.9 then followed that source from
loop to loop to find the oldest one with something left to fill, for ever:
the audio thread hung.  With the fix it stops there, and the rest of the
loop, whose source is gone, is silent.

Runs as testdef_multiply_memory_end.py does; see there.
"""

import os
import sys
import unittest

import testdef_multiply_memory_end as mem


def _scenario(name, chans, round_mode):
    c = mem.Child("SL_test_longmult", chans, round_mode)
    cycle = c.take(1.0)
    c.press("MULTIPLY")
    c.secs(3.4)
    c.press("MULTIPLY")
    before = c.state()
    c.secs(0.1)
    if name == "NOTHING":
        c.secs(6.0)
        layer = ""
    else:
        c.press(name)
        layer = c.state()
        c.secs(6.0)                 # the rest of the loop, and all of it again
        c.press(name)
    c.report(cycle=cycle, before=before, layer=layer)


class TestOverdubLongMultiply(mem.MemoryTestCase):

    script = os.path.abspath(__file__)

    def check(self, r, layer):
        self.assertEqual(r["before"], "Playing", "setup")
        self.assertEqual(r["layer"], layer)
        n = r["chans"][0]["length"]
        self.assertGreater(n, 1 << 17, "setup: not over half of the memory")
        self.assertEqual(n % r["cycle"], 0)
        self.check_channels(r, "Playing")
        self.assertTrue(r["position_moved"])

    def testOverdub(self):
        r = self.result("OVERDUB", round_mode=0)
        self.check(r, "Overdubbing")
        ch, cycle = r["chans"][0], r["cycle"]
        # The multiplied part is kept, the rest of the last cycle silent.
        self.assertGreater(ch["full"], ch["length"] - 2 * cycle)
        self.assertGreater(ch["silent"], cycle // 4)

    def testOverdub_Stereo(self):
        self.check(self.result("OVERDUB", chans=2, round_mode=0), "Overdubbing")

    def testReplace(self):
        self.check(self.result("REPLACE", round_mode=0), "Replacing")

    def testSubstitute(self):
        self.check(self.result("SUBSTITUTE", round_mode=0), "Substitute")

    def testNoOverdub_FilledFromTheOldLoop(self):
        """Control: left alone, the rest of the cycle is filled."""
        r = self.result("NOTHING", round_mode=0)
        self.check(r, "")
        self.assertLess(r["chans"][0]["silent"], r["cycle"])


if __name__ == "__main__":
    if len(sys.argv) >= 5 and sys.argv[1] == "--scenario":
        _scenario(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    else:
        unittest.main()
