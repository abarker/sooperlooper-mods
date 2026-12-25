//------ albBegin ----------------------------------
// This whole file is part of the mods.
//
// How the channels of one loop get their sync input.  Looper::run_loops()
// and the test program (test_plugin/test_looper.cpp) both use these two
// functions, so that the tests run the wiring the engine runs.
//
// SAME_SYNC_INPUT (plugin.hpp) 1: every channel gets what channel 0 gets.
// 0: as stock, the others get channel 0's sync output instead.

#ifndef __sooperlooper_channel_sync__
#define __sooperlooper_channel_sync__

#include <string.h>
#include "ladspa.h"
#include "plugin.hpp"

namespace SooperLooper {

// Before the channels of a loop run: mark the channels that follow channel
// 0.  own_sync: the loop is its own sync source.
static inline void
set_channel_sync_flags (LADSPA_Handle * instances, unsigned int chan_count, bool own_sync)
{
	for (unsigned int i = 0; i < chan_count; ++i) {
		SooperLooperI * pLS = static_cast<SooperLooperI *>(instances[i]);
		pLS->bLateHitBypassed = own_sync && (i > 0);
#if SAME_SYNC_INPUT
		pLS->bFollowsChannel0 = (i > 0);
#else
		pLS->bFollowsChannel0 = own_sync && (i > 0);
#endif
	}
}

// Connect channel i's sync ports, just before it runs `frames` samples.
// Call it for channel 0 first, then run channel 0, then for the others.
//
//   in, out   channel 0's sync input and output; may be the same buffer
//   unused    where the others' sync output goes
//   source    keeps channel 0's input: `out` may overwrite it, and is often
//             the same buffer
//   scratch   the others' input and output where channel 0 has one buffer
//             for both, so that they too read back what they wrote
//
// source and scratch hold at least `frames` samples and belong to the loop.
static inline void
connect_channel_sync (const LADSPA_Descriptor * descriptor, LADSPA_Handle * instances,
		      unsigned int i, LADSPA_Data * in, LADSPA_Data * out,
		      LADSPA_Data * unused, LADSPA_Data * source,
		      LADSPA_Data * scratch, unsigned long frames)
{
	if (i == 0) {
#if SAME_SYNC_INPUT
		memcpy (source, in, frames * sizeof (LADSPA_Data));
#endif
		descriptor->connect_port (instances[i], SyncInputPort, in);
		descriptor->connect_port (instances[i], SyncOutputPort, out);
		return;
	}

#if SAME_SYNC_INPUT
	if (in == out) {
		memcpy (scratch, source, frames * sizeof (LADSPA_Data));
		descriptor->connect_port (instances[i], SyncInputPort, scratch);
		descriptor->connect_port (instances[i], SyncOutputPort, scratch);
	} else {
		descriptor->connect_port (instances[i], SyncInputPort, source);
		descriptor->connect_port (instances[i], SyncOutputPort, unused);
	}
	// Channel 0 has run these samples: where its take passed the threshold.
	static_cast<SooperLooperI *>(instances[i])->lThresholdStart =
		static_cast<SooperLooperI *>(instances[0])->lThresholdStart;
#else
	// all others get the first channel's sync-out as input
	descriptor->connect_port (instances[i], SyncInputPort, out);
	descriptor->connect_port (instances[i], SyncOutputPort, unused);
#endif
}

}

#endif
//------ albEnd ----------------------------------
