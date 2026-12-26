SooperLooper Late-Hit Recording Modification Summary
====================================================

This fork of SooperLooper 1.7.9 began with the idea to make beat-synchronized
looping more forgiving and more precise.  Synchronized operations that land a
moment late (after the beat) in stock SooperLooper wait a full cycle to start.
Most of these operations now count as on time if they fall in a preset
allowed-lateness window.  Along the way JACK MIDI was added, many stock bugs
were fixed, and new commands, tools, and settings were added.

This document describes each change and how it can be configured.  Details
about the implementations, such as where the changes are in the source, are in
the appendix and glossaries at the end.

.. contents:: Table of Contents
   :local:
   :depth: 3

What This Patch Adds at a Glance
---------------------------------

Everything this fork adds to SooperLooper 1.7.9, grouped by area.  Each
item links to its full description.

.. rubric:: Late-Hit Timing Corrections

- **Late Record start.** A Record press that lands just after a sync
  boundary starts the loop at that boundary, as if pressed on time, instead
  of waiting a whole cycle.  The audio played in the moment between the
  boundary and the press is kept.  See `Late Record Start`_.

- **Late Record stop.** A press to end a recording that lands just after a
  boundary ends the loop at that boundary, so the loop is not a cycle too
  long.  See `Late Record Stop`_.

- **Late Multiply end.** The same correction for ending a Multiply, at
  the boundary where the Multiply's current cycle began.  With
  Eighths/Cycle shorter than the loop's cycle there are boundaries inside
  a cycle too; a press just after one of those waits for the cycle's end,
  as it would without the correction.  It can be switched off at build
  time with the ``LATE_HIT_MULTIPLY_CORRECTION`` flag, if it ever causes
  problems.

- **Late Mute and Unmute.** With mute-quantize on, a Mute or Unmute press
  just after the boundary acts at that boundary instead of the next one.
  On by default, with its own 100 ms window.  See `New Feature: mute/unmute
  late-hit correction`_.

- **Pause from Mute fix.** With mute-quantize on, pressing Pause while Muted
  now ends up Paused, as it already does without quantize; stock 1.7.9 ends
  up Playing.  Controlled by the ``PAUSE_FROM_MUTE_FIX`` build flag (on).
  See `Pause from Mute Fix`_ in the appendix.

- **Restart timing fix.** A restart (``trigger``, or ``mute_trigger``
  from Mute) or a oneshot (``once``) now plays the loop in time.  Stock
  1.7.9 starts it late by the input plus output latency (31 ms at
  743/743), with sync on too, so the loop then sits that far behind the
  drums until the next restart.  Controlled by the
  ``RESTART_POSITION_FIX`` build flag (on).  See `Restart Position
  Fix`_ in the appendix.

- **Playback sync in time.**  With ``playback_sync`` on, a playing loop
  re-locks to the beat once a pass, so it never drifts.  Stock 1.7.9
  re-locks it late by the input plus output latency (31 ms at 743/743),
  the restart bug in another place; now it stays in time.  Controlled by
  the ``PLAYBACK_SYNC_OFFSET_FIX`` build flag (on).  See `Restart
  Position Fix`_ in the appendix.

- **Multiply end fix.** A multiplied loop no longer drops out just before
  its start on every pass: stock 1.7.9 leaves the last input plus output
  latency of the new loop (31 ms at 743/743) unrecorded.  The loop also
  plays in time after a late Multiply end, which this fork's correction
  had left late.  Controlled by the ``MULTIPLY_END_FIX`` build flag (on).
  See `Multiply End Fix`_ in the appendix.

- **Adjustable window.** How late a press can be and still count as on
  time is set in milliseconds, optionally also capped at a fraction of the
  Quantize unit, never more than half of it, and stored in the session
  file.  See `Record Late-Hit Window Size`_.

- **Longer input history.** The input that late starts and pre-rolls copy
  from is kept for at least 4 s (stock keeps 683 ms at 48 kHz), and
  ``--input-history=<seconds>`` changes it, with a warning when the settings
  need more than it holds.  See `Record Late-Hit Window Size`_.

- **Robust in stereo and across sync-source changes.** The channels of a
  multi-channel loop stay in step when a correction fires, and changing the
  sync source cannot leave stale timing from the old source behind.  See
  `Late-Hit Correction Robustness`_ in the appendix.

.. rubric:: New Commands and Safety Features

- **New command** ``cancel_record_mute``.  Cancels a recording that has
  started, or one still waiting for the beat, and brings back the previous
  take; does nothing otherwise.  It is meant for a switch that fires
  ``record`` the moment it is pressed and sends this command when held or
  double-tapped, so one switch can record, play, and -- on a hold -- stop,
  leaving the loop muted, with no added latency on the record itself;
  doing nothing in other states is what makes that safe.  See `New Command:
  cancel_record_mute`_.

- **New command** ``cancel_overdub_undo``.  A general undo button bound
  on top of an overdub switch: its hold or double tap undoes as if the
  ``overdub`` the press already fired had not happened -- usually taking
  back the last overdub, but undoing whatever was done last.  Never
  removes a loop's first take.  See `New Command: cancel_overdub_undo`_.

- **Record failsafe.**  If a recording that cut off a playing loop is left
  running longer than ``record_failsafe_seconds``, it is canceled
  automatically and the previous take comes back, muted.  It catches a
  record pressed to stop a loop without the long press that would cancel
  the new recording, and any other accidental record trigger over a
  playing loop.  Off by default.  It never touches a first recording into
  an empty loop, or one started from Mute or Pause.  See
  `New Feature: record failsafe`_.

- **Eight settings, one place.** ``late_hit_window_ms``,
  ``late_hit_max_quant_unit_fraction``, ``record_failsafe_seconds``,
  ``mute_late_hit_ms``, ``rel_sync_preroll_ms``, ``sync_preroll_ms``,
  ``free_preroll_ms`` and ``auto_realign`` are all saved in the session file's
  ``<Globals>`` line, and can be read and set live over OSC.  See `Record
  Late-Hit Window Size`_, `Realigning the Drums`_ and `OSC Control`_.

.. rubric:: Tools

- ``slbigstate``: **a large-text loop state display.**  A separate
  program, installed alongside ``sooperlooper`` and ``slgui``, that shows
  each loop's state in large, colored text, readable from across a room.
  See `New Tool: slbigstate`_.

- ``sllatency``: **a latency calibration tool.**  Measures the audio round
  trip with a click and checks JACK's and SooperLooper's latency settings,
  including the path SooperLooper is heard through.  See `New Tool:
  sllatency`_.

.. rubric:: JACK MIDI and JACK Sync

- **JACK MIDI input port** (``sooperlooper:midi_in``).  SooperLooper can
  take MIDI commands directly from JACK, with no ALSA bridge or
  ``a2jmidid``, acting on each at its exact sample within the audio
  buffer.  OSC and ALSA MIDI work as before.  See `JACK MIDI Ports`_.

- **JACK MIDI output port** (``sooperlooper:midi_out``).  Sends 24-ppqn MIDI
  clock, and MIDI Start/Stop on JACK transport start and stop, for driving
  external hardware.  See `JACK MIDI Ports`_.

- **Sync that follows tempo changes** (``ALB_JACK_BEAT_TRACKING``, on by
  default).  With the sync source set to JACK, sync stays on the transport
  master's beat -- Hydrogen's, a DAW's, or any other master's -- when the
  tempo changes while the transport is rolling; stock drifts off by up to
  half a cycle until the next relocate.  See `JackSync Beat Tracking`_.

- **Eighths/Cycle changes that keep to the bar** (``ALB_CYCLE_CHANGE_REANCHOR``,
  **on** by default, not yet tried live).  When Eighths/Cycle changes
  while JACK or MIDI clock sync is running, the new cycles start at the
  old cycles' nearest boundary, instead of being counted from transport
  position 0 or the last MIDI Start.  See `Eighths/Cycle Changes While
  Running`_.

- **MIDI clock sync fixes.**  MIDI clock arriving on ``midi_in`` now sets
  the tempo; before this fix those events carried no usable timestamp and
  the tempo stayed at 0 (a bug this fork introduced).  And a stock bug is
  fixed (``ALB_MIDI_SYNC_CLEAR_FIX``, on by default): with MIDI clock sync,
  a boundary mark could linger in the sync signal for many buffers, so a
  synced recording sometimes started at once instead of waiting for the
  next boundary.  Clock on ``midi_in``, with its perfectly regular timing,
  hit this reliably; clock through ALSA only rarely.

- **MIDI clock bars on the downbeat, and a steady tempo after Start**
  (three stock bug fixes, on by default, tested but not yet used in
  performance).  The first clock after a MIDI Start is now the downbeat,
  as the MIDI spec has it, instead of the Start itself, so the bars fall
  on the master's bar lines instead of a tick early.  A bar mark that
  arrives at the same moment as the Start or another clock -- as happens
  after an xrun -- is no longer erased, so a waiting recording no longer
  starts a bar late.  And the tempo is right from the first beat after a
  Start, so "auto 8th" no longer doubles Eighths/Cycle there.  See `MIDI
  Clock Sync Fixes`_.

- **Internal sync no longer drops a boundary**
  (``INTERNAL_SYNC_BOUNDARY_PULSE_FIX`` in ``engine.cpp``, on by default).
  With the Internal sync source, stock 1.7.9 lost a cycle boundary that
  fell exactly on the first sample of an audio buffer: it was written one
  place past the end of the sync buffer, overrunning it, and the
  boundaries after it came one sample early.  A loop waiting for that
  boundary missed it: a synced recording started or ended a cycle late,
  and a Rel Sync recording came out a cycle long, or, if the boundary was
  lost before the record press, never stopped.  How often depends on the
  tempo and buffer size; in tests at 120 BPM with 1024-frame buffers, one Rel
  Sync take in eight went wrong.  Now the boundary arrives on the first
  sample of the next buffer, where it belongs.  JACK and MIDI clock sync
  were not affected.

- **Rel Sync knows where it is in the cycle** (``REL_SYNC_STALE_PHASE_FIX``,
  on by default).  In stock 1.7.9 a loop counts the samples since the last
  cycle boundary only while its Sync is on, and keeps counting across a
  sync source or Quantize change.  So after Sync is turned off and on
  again -- the checkbox, a sync settings change, or a tool that turns Sync
  off at every transport stop -- or after a source or Quantize change, the
  count is stale until the next boundary.  A Rel Sync recording started in
  that gap takes the stale count as its offset: the loop comes out the
  wrong length, or, if the count is over a cycle, the recording never
  stops.  Now a loop keeps track of the boundaries all the time, whatever
  its Sync setting, so a Record pressed right after Rel Sync comes on
  starts at the press with the right offset.  Where the position really
  is not known -- no boundary seen yet, just after a sync source or
  Quantize change, or no boundary for over two cycles (the transport
  stopped) -- Record waits for the next boundary and starts there, as
  plain Sync would.  Both channels of a stereo loop start together.

- **Late stop for any command that ends a recording**
  (``LATE_STOP_ANY_COMMAND``, new in this fork, on in this build).  Under
  plain Sync, the late stop used to apply only when Record ended the
  recording.  Now Overdub, and Mute or ``mute_trigger`` with mute quant
  on, get it too: pressed just after the boundary, they end the recording
  on it and go straight to overdubbing or muted, instead of recording
  another whole cycle.  See `Late Record Stop`_.

- **Rel Sync late-hit: early start, late stop** (``REL_SYNC_LATE_HIT``,
  new in this fork, on in this build).  A Rel Sync recording that starts
  at the press now starts earlier by the trigger latency (the pedal's
  delay) plus an optional extra, ``rel_sync_preroll_ms``, so the first notes
  played on the press are in the loop, and it ends that much earlier
  too, so it is still a whole number of cycles.  And a command that ends
  the recording just after its end point -- up to the late-hit window --
  ends it there at once, instead of recording another whole cycle: Record,
  Overdub, or a quantized Mute or ``mute_trigger``.  See `Rel Sync
  Recordings`_.

- **Sync pre-roll** (``SYNC_PREROLL``, new in this fork, on in this
  build, inactive until ``sync_preroll_ms`` is set).  A plain Sync
  recording keeps the ``sync_preroll_ms`` just before the boundary it
  starts on, so a strum attack or pickup played just ahead of the one is
  in the loop, and it ends as much before its closing boundary, so it is
  still a whole number of cycles.  See `Sync Pre-Roll`_.

- **Trigger latency at every edge** (``TRIGGER_LATENCY_ALL_EDGES``, new
  in this fork, on by default).  Stock uses the trigger latency only
  where an overdub, Multiply, or Insert starts; a recording's start and
  stop, and the end of an overdub, landed as if the command delay were
  the input latency.  Now every edge uses it, so with a measured value
  every recording starts and ends on its presses; an unsynced Trigger
  plays from the press; and the late-hit and mute windows count from the
  press.  Set the trigger latency equal to the input latency unless it
  has been measured (setup guide, "Trigger latency"): one period, what
  autoset sets when it reads input latency 0, puts every edge several
  milliseconds after its press.

- **Free pre-roll** (``FREE_PREROLL``, new in this fork, on in this
  build, inactive until ``free_preroll_ms`` is set, and only with
  ``TRIGGER_LATENCY_ALL_EDGES`` on).  A recording
  with Sync off keeps the ``free_preroll_ms`` just before the Record
  press, and ends as much before the stop press, so its length is still
  the interval between the presses.  See `Free Pre-Roll`_.

- **No crash when a pending stop outlasts the loop memory**
  (``TRIG_STOP_MEMORY_FIX``, on by default).  A recording waiting for its
  stop keeps recording; in stock 1.7.9, if the loop memory runs out first,
  the engine crashes.  That happens with a stop that never comes (Sync on
  with no pulses) or a long take whose next boundary falls after the end
  of memory.  Now the take ends at the end of memory and plays, as a
  recording that simply runs out of memory already does; a command queued
  to follow the stop (an overdub, say) is dropped.

- **No stray boundary after a Rel Sync recording**
  (``SIGNED_SYNC_POS_FIX``, on by default).  With Sync off, a loop marks
  its own cycle boundaries, which quantized commands and loops synced to
  it follow.  For a Rel Sync loop whose sync position came out negative
  (in stock, depending on where in the cycle Record was pressed; with
  this fork's early start, a press just after a boundary), stock 1.7.9
  could also mark one
  extra boundary near the loop's start, depending on the cycle length.
  The check is now done in signed arithmetic; nothing changes for plain
  Sync.

- **Rel Sync loops restart in time** (``REL_SYNC_POS_FIX``, on by
  default).  With a tempo set (always, with JACK transport or MIDI
  clock), stock 1.7.9 placed a Rel Sync loop's sync grid wrongly when
  Record was pressed after the first quarter of a cycle: half a cycle
  off, or far off for a press in the second quarter.  A synced Trigger
  or ``mute_trigger`` restart of that loop then played about half a cycle
  out of time with the beat, and with Sync off its own boundaries were
  off the bar lines.  Now the grid is taken from the nearer boundary: a
  restart puts the loop's first boundary after its start on the beat.

- **Synced restarts exact to the sample** (``SYNC_COUNT_OFF_BY_ONE_FIX``,
  on by default).  With a tempo set, a Trigger or ``mute_trigger``
  pressed less than an eighth note after a beat starts the loop at once,
  allowing for how late the press was; stock 1.7.9 allowed one sample
  too little, so the loop came back one sample late.  A Rel Sync loop's
  grid was one sample late too, so its restarts on the beat came back one
  sample early.  Inaudible, and it never added up (each restart starts
  afresh), but now exact.

- **A slightly late Once plays in time** (``ONESHOT_SLACK_FIX``, on by
  default).  With Sync on and a tempo set, a Once (one-shot) pressed
  less than an eighth note after a beat starts at once.  Stock 1.7.9
  started it from the very top there, so the whole pass played as far
  behind the beat as the press was late (up to an eighth note).  Now it
  starts that far into the loop, as Trigger does: in time with the beat,
  with its first moment skipped.

- **A Once plays the whole loop** (``ONESHOT_ONE_PASS_FIX``, on by
  default).  Stock 1.7.9 ended a Once (one-shot) at the end of the loop's
  memory, not after one pass, so a Rel Sync loop whose take started
  partway through a cycle played only part of itself.  This fork's
  in-time restart made it worse: some of those loops played nothing at
  all.  Now a Once plays the loop once from its first beat and stops
  where the pass ends.

- **Trigger after Replace or Substitute keeps the loop**
  (``TRIGGER_FEED_FADE_FIX``, on by default).  In stock 1.7.9, ending a
  Replace or Substitute with Trigger, or with a Once that waited for the
  beat, played the loop once and then erased it: silence after that.
  Now the loop plays on, as it does when the layer is ended any other way.

- **An overdub at the top of the loop keeps its start**
  (``OVERDUB_WRAP_FILL_FIX``, on by default).  In stock 1.7.9, an
  Overdub, Replace or Substitute started within input plus output
  latency of the loop's start (31 ms at 743/743) lost its first few
  milliseconds: the old layer was copied back over them.  Now the whole
  layer is kept.

- **Overdubs in time when the trigger latency is larger than the input
  latency** (``TL_OVER_IL_LAYER_FIX``, on by default).  In stock 1.7.9,
  an Overdub, Replace, Substitute, Multiply or Insert landed that
  difference late, for the whole layer: one period late with a common
  autoset setup (input latency 0, trigger latency one period).  Now it
  lands in time, and it begins and ends with what was played at the
  presses.

- **No gap before a Multiply when input and output latencies differ**
  (``MULTIPLY_FRONTFILL_FIX``, on by default).  In stock 1.7.9, with the
  input latency larger than the output latency, the old loop went silent
  for the difference just before the multiplied part; with it smaller,
  the old loop was copied over the first samples of the multiply.  Equal
  latencies were not affected.

- **A rounded Multiply of more than one cycle keeps all of its
  recording** (``ROUNDED_MULTIPLY_FILL_FIX``, on by default).  In stock
  1.7.9, with Round on, the second press copied the old loop over input
  plus output latency of the new recording (31 ms at 743/743), one or
  more cycles back.

- **A Multiply that uses up the loop memory ends there**
  (``MULTIPLY_MEMORY_END_FIX``, on by default).  In stock 1.7.9, with
  Round on, it hung the audio thread, and all sound stopped.  Now it ends
  as it does with Round off: the loop plays, whole cycles long, and is
  silent from where the memory ran out.

- **An Overdub on a very long multiplied loop no longer hangs**
  (``SELF_SOURCE_FILL_FIX``, on by default).  In stock 1.7.9, on a loop
  longer than half of the loop memory, made by a Multiply with Round off,
  an Overdub, Replace, or Substitute pressed before the loop had played
  to its end hung the audio thread.  Now it starts, and the part of the
  last cycle that had not been filled yet stays silent.

- **An Insert keeps the old loop whole** (``INSERT_GAP_FILL_FIX``, on by
  default).  In stock 1.7.9, with Quantize off, input plus output latency
  of the old loop (31 ms at 743/743), just before where the insert
  started, was lost: silence where the old loop resumes after the
  inserted part, rounded or not.  Quantized Inserts are unchanged.

- **A layer's fade-out follows its end when the trigger latency is
  larger than the input latency** (part of ``TL_OVER_IL_LAYER_FIX``).
  With the layer written where it was heard, its fade-out was still
  written at the usual place, the difference later: the layer ended
  with a click, and its fade-out came as a separate bump after a
  stretch of the old loop.  Every layer type: Overdub, Replace,
  Substitute, Multiply, Insert.  Now the fade-out follows the layer's
  last sample.

- **Clean layer starts when the trigger latency is smaller than the
  input latency** (``TL_UNDER_IL_LAYER_FIX``, on by default).  In stock
  1.7.9, a layer started by its command waits the difference before it
  records, and two things ran on through that wait as if it had
  recorded.  A Replace or Substitute began with a step: the old loop
  dropped at once by the wait over the fade length (29% with
  ``trigger_latency`` 685, ``input_latency`` 743, fade 200).  A Multiply
  or Insert left the samples of the wait just before the press silent
  (58 at 685/743), with a click on each side.  Now both start with a
  plain fade.  Quantized layers were not affected.

- **A Record over a playing loop fades it out** (``RECORD_OVER_PLAY_FADE``,
  on by default).  In stock 1.7.9, Record pressed while a loop played
  (or recorded a layer) cut the loop off within a sample: a click
  wherever the loop was not near silence, and with Sync on, silence
  until the beat.  Now the loop plays on while the take waits (for the
  beat, a threshold, or the trigger latency's wait) and fades out over
  the fade length as the take starts.  A muted loop stays silent.  With
  a threshold set, the loop plays until the input crosses it.

- **Overdub before the first take has started leaves the take alone**
  (``NO_LOOP_PULSE_FIX``, on by default).  In stock 1.7.9, with Sync on
  and no loop yet, Overdub pressed while the first take waited for the
  beat started the right channel of a stereo loop at once, and the left
  one on the beat: two lengths, drifting apart.  Replace and Substitute
  could do the same.  With Sync off, Overdub and Replace also started
  other loops that waited for this one, and Multiply, Insert, and those
  three the right channel of a take that waited for the trigger
  threshold.  Now a command with no loop to work on starts nothing.

- **Autoset's trigger latency follows the input latency**
  (``AUTOSET_TL_FROM_INPUT``, on by default).  In stock 1.7.9, autoset
  sets the trigger latency to one period whatever input latency it
  reads; with trigger latency at every edge, a larger input latency
  then puts every edge that much after its press.  Now autoset sets the
  input latency it reads, or one period if that is larger.  Where
  autoset reads input latency 0 (loops connected individually), it
  still sets one period.  Hand-set values are not affected.

- **Autoset sees latency reported by other programs**
  (``JACK_LATENCY_RANGE_FIX``, on by default).  Stock 1.7.9 reads port
  latency with a JACK call deprecated since about 2011, which does not
  see latency that a program between the interface and SooperLooper
  reports (a plugin host, a DAW): through one, autoset read input
  latency 0.  Now it uses JACK's latency ranges (the largest value), as
  DAWs do.  Wired straight to the interface the values are the same as
  before.  A JACK too old to have the range call builds with the old
  one.

- **``-S`` selects the JACK server** (``JACK_SERVER_NAME_FIX``, on by
  default).  In stock 1.7.9, ``-S`` / ``--jack-server-name`` was
  ignored, and the engine joined the server named by
  ``JACK_DEFAULT_SERVER``, or the default one.  Now it joins the named
  server.

- **Builds need ``jack_client_open()``.**  Stock 1.7.9 fell back to the
  deprecated ``jack_client_new()`` when ``configure`` did not find it;
  that path is removed, and ``configure`` stops with a message instead.
  Every JACK from about 2006 on, and every jack2, has it.

- **Default loop memory 120 seconds** (was 40).  The engine's ``-t``
  default and slgui's loop time for new loops.  It is rounded up to a
  power of two of samples, about 175 seconds at 48 kHz, 32 MB per
  channel.  Running out of loop memory should never happen in normal use;
  40 seconds could, with a long phrase at a slow tempo or a multiplied
  loop.  Loops in a saved session keep their own value, and slgui keeps
  a loop time already saved in its preferences.

- **Low loop memory warning.**  When a recording (or a multiply or
  insert) takes a loop past three quarters of its loop memory, the engine
  prints a warning on its terminal, starting with the time of day, and
  slgui shows "memory low" in red in the loop's time panel, where
  "waiting for sync" appears, until the loop stops growing.  If a recording reaches the end of memory, the engine
  prints that the recording was cut there.  A later recording that gets
  that far warns again.

.. rubric:: Realtime-Safety Fixes

- **Fewer xruns on transport locates** (``ALB_RT_SAFE_COND_SIGNAL``).
  Three thread wake-up calls that could stall the audio thread are removed
  from it; the main loop wakes on its own timer instead.

- **No tempo updates while locating** (``ALB_TEMPO_ONLY_WHEN_ROLLING``).
  SooperLooper takes the JACK transport tempo only while the transport is
  rolling, avoiding a burst of tempo changes, which are not realtime-safe,
  during a locate.


.. tip:: **Compiling on Ubuntu 24.04**

   The patched source is the ``master`` branch of
   https://github.com/abarker/sooperlooper-mods, so a plain clone gets it;
   stock SooperLooper 1.7.9 is the tag ``stock-1.7.9``.  A convenience
   script ``ubuntu_compile.bash`` at the top level of the repository automates
   the build.

   For a first build, set all three flags near the top of the script
   (``install_deps``, ``run_autogen``, ``run_config``) to ``true`` and run
   it::

       bash ubuntu_compile.bash

   On subsequent recompiles all three can be ``false``.  The script prompts
   before running
   ``sudo make install``.

   If a rebuilt program crashes on startup or misbehaves after a source
   change, clean and rebuild.  To clean only the SooperLooper programs
   (engine and GUI), the part this fork changes, run ``make -C src clean``.
   To clean everything, including the bundled libraries in ``libs/``, run
   ``make clean``.

.. tip:: **Platform**

   Built and tested only on Ubuntu 24.04, using the script above.  It
   should compile wherever stock SooperLooper 1.7.9 does.

   It also builds with liblo 0.32 (Arch Linux, and likely newer
   distributions), which stock 1.7.9 does not; not yet run on a system
   with 0.32 installed.

   Windows builds under Cygwin; ``windows/README.md`` has the steps and
   a build script, which has built and run this fork on Windows 10.
   MIDI control on Windows works through the fork's JACK MIDI port
   (tested without a MIDI device; a real device not yet tried).

   Stock's standalone macOS build has one reported startup hang on
   Catalina, unrelated to this patch, with a workaround:
   https://github.com/essej/sooperlooper/issues/32.

.. tip:: **Quick Start**

   The late-hit correction works as soon as the fork is built, with no
   session file changes.  Without the late-hit keys in the session file it
   uses the built-in defaults: a 100 ms window, never more than half the
   Quantize unit (an eighth with Quantize 8th, a cycle with Quantize
   Cycle).  Setting ``late_hit_max_quant_unit_fraction`` to, say, 0.25 caps
   it further, at a quarter of the unit, so the window shrinks with the unit
   at fast tempos.

   To change the values:

   1. **Run SooperLooper** with your usual setup and save a session file via
      *File → Save Session*, then exit.

   2. **Edit the session file** in a text editor. Find the ``<Globals>`` element
      and add the two late-hit keys at the end of its attribute list, before the
      closing ``/>``::

          late_hit_max_quant_unit_fraction="0.25" late_hit_window_ms="100"

      A complete ``<Globals>`` element from a real session file looks like
      this (your other values will differ).  It also has
      ``record_failsafe_seconds`` and ``mute_late_hit_ms``, two further
      settings described later, which you do not need to add here::

          <Globals tempo="125" eighth_per_cycle="2" common_dry="0" common_wet="1"
           input_gain="1" sync_source="-1" auto_disable_latency="1"
           jack_timebase_master="0" output_midi_clock="0" use_midi_start="0"
           use_midi_stop="0" send_midi_start_on_trigger="0" smart_eighths="0"
           late_hit_window_ms="100" late_hit_max_quant_unit_fraction="0.25"
           record_failsafe_seconds="120.0" mute_late_hit_ms="100"/>

   3. **Restart SooperLooper** with the session file::

          sooperlooper --load-session yourfile.slsess

   These settings and the others can also be read and changed while SooperLooper runs,
   over OSC, instead of editing the session file -- see `OSC Control`_.


The Late-Hit Sync Problem
---------------------------

With sync on, SooperLooper already handles an *early* press: it waits for
the next sync boundary and acts there.  It does nothing for a *late* one.  A
Record or Stop press that lands just after a boundary is taken as belonging
to the next boundary, a whole cycle away: the loop starts a cycle late, or
ends up a cycle too long.  In live playing, where a press is often a hair
behind the beat, this is a steady source of timing errors.

What the Patch Does
-------------------

A Record or Stop press that lands within a short window after a sync
boundary is treated as if it had arrived exactly at that boundary.  This
needs sync to be active, which means two things together:

- the loop's **Sync** checkbox is on, so its operations wait for
  boundaries at all; and
- a **sync source** is selected and producing pulses.  With no pulses
  there is no boundary to measure lateness from, and the correction never
  fires, whatever the checkbox says.

With a JACK or Internal source this also means Quantize set to Cycle or
8th: with Quantize Off or Loop those sources produce no boundaries.  Under
Rel Sync, where a recording deliberately starts and ends away from the
boundary, a different correction applies; see `Rel Sync Recordings`_.
The window is 100 ms by default; see
`Record Late-Hit Window Size`_.

Late Record Start
~~~~~~~~~~~~~~~~~

Normally a late Record press waits for the next boundary, and the loop
starts a whole cycle late.  With the patch, the loop starts at the
boundary just passed.  The audio played between that boundary and the
press is not lost: SooperLooper keeps a continuous history of its input,
and copies that stretch into the start of the loop, so recording carries on
seamlessly from there.  The result is a loop that starts exactly on the
boundary, as if the button had been pressed on time.

Late Record Stop
~~~~~~~~~~~~~~~~

Normally a late press to end a recording waits for the next boundary, and
the loop comes out a whole cycle too long.  With the patch, the loop is
trimmed to end at the boundary just passed, and playback starts at once
from where it would be had the press been on time, so the loop is in time
from the start.

This works for every command that ends a recording and waits for the
boundary to do it: Record, Overdub, and Mute or ``mute_trigger`` with mute
quant on.  A recording ended late by ``mute_trigger`` ends on the boundary
and is muted at once; when unmuted later it plays in time.
(With mute quant off, Mute ends the recording at once wherever it is
pressed, so there is nothing to correct.)

That is why, with the corrections in place, an accurate stop matters more
than an accurate start.  The beginning of the loop's *first* repeat -- the
moment between the boundary and the late press -- has already gone by and
is not heard; later repeats play in full.  In a DAW recording, a first
repeat cut short this way can be repaired by copying one of the full
repeats over it.

Both Late
~~~~~~~~~

The two corrections are independent and combine correctly: a late start
with an on-time stop, an on-time start with a late stop, or both late,
all work the same way.

On-Time Presses, and Sync Off
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When a press is on time, when sync is off, or when no sync pulse has
arrived recently enough, the patch changes nothing: SooperLooper behaves
exactly as the unpatched version.

How the start and stop corrections work inside the engine is in
`Late-Hit Record Start and Stop: Implementation`_ in the appendix.

Sync Pre-Roll
~~~~~~~~~~~~~

A plain Sync recording starts exactly on the boundary, so anything played
just before it -- a strum whose attack comes a little ahead of the one, a
pickup into the first bar -- is not in the loop.  With
``sync_preroll_ms`` set, the recording starts that much before the
boundary instead, taking the audio from SooperLooper's continuous input
history, and ends the same amount before its closing boundary, so it is
still a whole number of cycles.  The pre-roll plays just before each
boundary on every pass, as it was played the first time.

* On the first time round after the stop, playback joins the loop that
  far in: that stretch was just played live.
* What was played in the last ``sync_preroll_ms`` before the closing
  boundary is replaced by the loop's own pre-roll.  Usually that is the
  pickup into the next round, which is what should repeat.
* Both starts get it: a Record that waits for the boundary, and a late
  Record start just after it.  Every end allows for it: on the boundary,
  and the late stop by Record or by any other command.
* A recording that does not start on a boundary (Quantize Off or Loop
  with Sync on) has no pre-roll; nor does one whose pre-roll, plus how
  late a late start came, is more than the input history holds (at least
  4 s by default; see `Record Late-Hit Window Size`_).
* Default 0: no pre-roll.  Negative values are refused: a loop starting
  after the one is a different mechanism (in effect Rel Sync with a fixed
  offset), not provided.
* From the code, not tried: a loop saved to a file and loaded again
  loses its pre-roll offset and plays as if it started on the boundary,
  ``sync_preroll_ms`` early.

Set ``sync_preroll_ms`` like the other settings: in the session file's
``<Globals>`` line, or over OSC with ``/set`` (see `OSC Control`_).

Free Pre-Roll
~~~~~~~~~~~~~

A recording with Sync off starts at the press, so an attack struck with
the press, or a pickup just before it, falls on the loop's seam or is
lost.  With ``free_preroll_ms`` set, the recording starts that much
before the press, from the input history, and ends the same amount
before the stop press, so its length is still the interval between the
presses.  It works like the Sync pre-roll, for recordings that do not
start on a boundary:

* The loop sounds the same while it plays round.  What moves is the
  seam: it falls ``free_preroll_ms`` before the start press, so the
  attack plays intact.
* What was played in the last ``free_preroll_ms`` before the stop press
  is replaced by the loop's own pre-roll at the wrap; with continuous
  playing that is the same music.
* The first pass after the stop is in phase, and the loop's first beat
  is where the start press was: a Trigger, a oneshot, or
  ``mute_trigger`` plays that point at its press, and a Trigger or other
  command that ends the recording keeps the phase.
* Every end of the recording allows for it: Record again, and any other
  command that ends it.
* Only with no threshold (``rec_thresh`` 0).  A pre-roll the input
  history does not hold is dropped.  Default 0: no pre-roll.  20 to 40
  ms is a range to try; whether it sounds better is a matter of taste.
  Negative values are refused.
* Needs ``TRIGGER_LATENCY_ALL_EDGES`` on: the pre-roll counts as extra
  command latency at the recording's two edges, which that option
  places from the presses.  Both options are on in this build.

Set ``free_preroll_ms`` like the other settings: in the session file's
``<Globals>`` line, or over OSC with ``/set`` (see `OSC Control`_).

Rel Sync Recordings
-------------------

With Rel Sync on and the loop's Sync box checked, Record starts at the
press, and the recording ends when the same distance after a boundary
comes round again, so the loop is a whole number of cycles that starts off
the beat.  Two fixes in this fork (``REL_SYNC_STALE_PHASE_FIX`` and
``TRIG_STOP_MEMORY_FIX``, see `What This Patch Adds at a Glance`_) cover
the cases where the engine does not yet know that distance, or never
reaches it.

**Early start.**  The Record command reaches SooperLooper a little after
the pedal is pressed: the trigger latency, which is measured once and set
in the loop's latency settings.  So a recording that starts at the press
starts that much earlier, taking the missing audio from SooperLooper's
continuous input history, and the first notes played on the press are in
the loop.  For a press made right on the first note, a further
``rel_sync_preroll_ms`` (default 0) starts it earlier still; it adds to the
trigger latency, so leave the trigger latency out of it.  The recording
ends the same amount earlier, so it is still a whole number of cycles.
On the first time round, playback joins the loop that far in: you have
just played that stretch live.  A recording that waits for a boundary
(see below) starts on the boundary, not earlier.

**Late stop.**  A command that ends the recording up to the late-hit
window (``late_hit_window_ms``, 100 ms by default) after its end point
ends it at that point at once, instead of recording another whole cycle,
and goes on to what the command asks for.  That covers Record (to play),
Overdub, and Mute or ``mute_trigger`` with mute quant on.  As with the
plain Sync late stop, the first moments of the first repeat have already
gone by and are not heard.  A stop pressed in the window right after the
start does not end a loop of no cycles: it waits for the first full
cycle.  With mute quant off, Mute ends the recording at once wherever it
is pressed, as in stock, so the loop is not a whole number of cycles.

Set ``rel_sync_preroll_ms`` like the other settings: in the session file's
``<Globals>`` line, or over OSC with ``/set`` (see `OSC Control`_).

What happens, by situation:

.. list-table::
   :header-rows: 1
   :widths: 34 40 26

   * - Situation
     - What happens
     - Way out
   * - Record and stop pressed with boundaries arriving steadily
     - The recording starts at the press and ends at the same point after
       a later boundary: whole cycles, off the beat as played.
     - --
   * - The recording is ended (Record, Overdub, or a quantized Mute or
       ``mute_trigger``) a little after that point, within the late-hit
       window
     - The recording ends at that point at once: whole cycles.
     - --
   * - It is ended later than the window after that point
     - The point has passed, so the recording carries on to the same
       point a cycle later: the loop is a cycle longer than meant.
     - Undo, and record again.  The ``cancel_record_mute`` command does
       nothing once the stop is pressed.
   * - Record pressed just after Rel Sync comes on (turned on, the
       loop's Sync box checked, Sync turned back on, or switched from
       plain Sync) while boundaries keep arriving
     - Record starts at the press, as with steady boundaries.  The loop
       keeps track of where it is in the cycle even while its Sync is off.
     - --
   * - Record pressed when the position is not known: the loop has not
       seen a boundary yet, the sync source or Quantize has just changed
       (adding or removing a loop re-applies the source), or no boundary
       has come for over two cycles (the transport stopped)
     - Record waits for the next boundary and starts there, as plain Sync
       would; the loop comes out whole cycles.
     - --
   * - The same, with no boundaries arriving at all (transport stopped,
       or Quantize Off or Loop with a JACK or Internal source)
     - Record waits and records nothing until boundaries arrive.
       Pressing Record again does not cancel it.
     - Undo or ``cancel_record_mute``.
   * - The end point is never reached: the boundaries stop during the
       recording, or less than two cycles before Record was pressed (the
       transport stopped)
     - Record starts at the press as usual, but the stop waits forever.
       The recording runs until the loop memory is full (120 seconds by
       default, about 175 at 48 kHz), then ends there and plays.  The loop is however long
       that is, not whole cycles.  A command queued to follow the stop,
       such as an overdub, is dropped.
     - Undo, soon.  While the stop is still waiting it gives back the
       loop as it was before the record.  After the end of memory the
       recording has written over the earlier loop, and Undo leaves the
       loop empty.  The ``cancel_record_mute`` command works only until the
       stop is pressed.

Commands for a Switch's Long or Double Press
--------------------------------------------

Many footswitches and MIDI controllers can send a different message for a
quick tap, a long hold, and a double tap -- set up in the device itself,
or in software between it and SooperLooper.  Normally such a switch has to
wait before sending anything: a tap is only known to be a tap once the
hold time has passed, or once no second tap has followed.  That wait
delays the tap's command, and for ``record`` or ``overdub``, where timing
is the point, the delay can cost more than the extra gesture is worth.

The way around it is *eager firing*: the switch sends its main command the
moment it is pressed, every time, and then sends a second message if the
press turns out to be a hold or a double tap.  The main command gets no
added delay.  The catch is that by the time the hold or double tap is
recognized, the main command has already acted.  The two commands below
are made to be that second message: each first reverses what its
switch's main command has just done, according to what that was, then
does its own job, and does nothing where there is nothing to reverse.
Each belongs on the switch whose command it follows: ``cancel_record_mute``
after ``record``, ``cancel_overdub_undo`` after ``overdub``.

For this to work, the switch must send its main command on the press, not
on the release, and only once per gesture -- not again on the second tap
of a double tap.  The setup guide
(``sooperlooper_and_ardour_setup_guide.rst``, section 1.2) shows one way
to set this up, with a MIDI remapping program between the pedal and
SooperLooper.

New Command: ``cancel_record_mute``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Cancels a recording that has started, or one still waiting for the beat,
and brings back the previous take.  It mutes the loop only if something was
actually recorded; otherwise the previous take simply keeps playing.  In
every other situation it does nothing, which is what makes it safe to put
on the same footswitch as ``record``.

The intended use is one switch that records, plays and stops.  Press to
record, press again to play, and hold to stop.  The hold's press fires a new
``record`` at once, as every press on the switch does; the long press then
fires ``cancel_record_mute``, which cancels that new recording and leaves
the loop you made muted.  Unmuting resumes it where it is in its cycle;
``mute_trigger`` restarts it from the top.

It is fired by an optional second gesture that always follows the eager
``record``: a long hold (the pedal is already down), or a quick double tap
whose second tap is mapped to ``cancel_record_mute`` instead of another
``record``.  The command does not care which; it only needs an eager
``record`` to have landed.  The first press always fires at once: waiting
to see whether a second gesture follows would cost the timing accuracy the
late-hit correction exists to protect.

A separate button bound to ``mute_trigger`` does the same job for a
playing loop.  The hold saves that second pedal, and is an extension of the
gesture already in progress rather than one more control to reach for under
performance pressure.

It acts only on a recording whose ``record`` press interrupted a playing
loop (playing or one-shot).  A recording started from mute, pause or an
empty loop is left alone and carries on.  From there a hold has nothing to
stop, so it can only be a slow press, and canceling would throw away the
take you meant to start.  In practice the record switch can be held as
long as you like, except when starting a recording over a playing loop,
where a hold means stop.

What happens, by what the loop is doing when the command arrives:

.. list-table::
   :header-rows: 1
   :widths: 30 38 32

   * - The loop is ...
     - What happens
     - What you hear
   * - recording, started from mute, pause or an empty loop, or waiting
       for the beat to start such a recording
     - Nothing.  The recording carries on.
     - The new take, as normal.
   * - recording, started over a playing loop
     - The recording is discarded and the previous take restored.
     - Silence: the loop is muted.  Unmute to hear the previous take.
   * - waiting for the beat to start a recording over a playing loop
     - The queued recording is canceled.
     - The previous take keeps playing, uninterrupted: the hold does not
       stop it.
   * - waiting for the beat to end a recording
     - Nothing.  The take is kept.
     - The new take plays from the beat.
   * - playing, muted, empty, or anything else
     - Nothing.
     - No change.

A ``redo`` after a cancel does nothing.  The canceled recording cannot
be redone, and neither can anything undone before it: starting that
recording already cleared redo, as starting any new recording does.  (A
cancel of a recording still waiting for the beat started nothing, so redo
still works as before it.)

The hold usually lands after the recording has started, so the loop stops.
It can land while the record is still waiting for the beat -- mostly when
record was pressed early in a long cycle -- and then the loop keeps playing.
The third row is the accident the design has to tolerate: pressing to end a
recording and lingering on the pedal must not destroy the take.  How the
command tells these cases apart, and what it changes internally, is in
`cancel_record_mute Implementation`_ in the appendix.

New Command: ``cancel_overdub_undo``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A general undo button, bound on top of the overdub switch.  A tap records
an overdub as usual; a hold undoes the loop's last change -- usually the
last overdub, if it was bad or has worn out, but equally a multiply, a
replace, or whatever was done last.  Read that way, the cases below follow
naturally: the hold is an ordinary undo, with the switch's own press taken
out of the way first.

That last step is what the command adds.  Every press of the switch fires
``overdub`` at once, so overdubs start with no added delay; a long press (or
double press) then fires ``cancel_overdub_undo``, which undoes as if that
overdub press had not happened.  Plain ``undo`` in that position would act
on whatever the press had just done -- usually undoing only the new, empty
overdub the press started.

What happens, by what the overdub press just before it did:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - The overdub press ...
     - What happens
   * - started an overdub on a playing loop
     - That new overdub is thrown away, then an ordinary undo takes back
       the loop's last change before it -- usually the previous overdub,
       but whatever was done last, such as a multiply or a replace.  If
       that would reach the loop's first take, only the new overdub is
       thrown away.
   * - started an overdub on a muted loop
     - The same, and the loop goes back to muted.
   * - was waiting for the beat to start an overdub
     - The waiting overdub is canceled, and the loop's last change
       undone, as above.
   * - stopped the overdub in progress (at once, or waiting for the beat)
     - That overdub is undone.
   * - ended a recording into an overdub
     - The overdub is dropped; the recording is kept and plays.
   * - found the loop multiplying, inserting, replacing, substituting,
       in delay, paused, empty, or waiting to start a recording
     - Nothing.  If the press itself started an overdub from there, that
       overdub keeps going.
   * - (no overdub press came just before: the command arrived on its
       own, or another command came in between)
     - Nothing.

It never removes a loop's first take -- the oldest layer in its undo
history -- only what was added on top of it.  This is for safety in
performance, not a technical limit: a hold on the overdub switch that
lasts a moment too long should never wipe out the whole loop.  (Plain
``undo`` would empty a loop that has only ever had one take.)  To silence
the loop instead, mute it.  A ``redo`` brings back an
overdub it undid, but never the new one the press had started.  Waiting
for the beat only happens with SooperLooper's "overdub quantized" option
on.

Unlike the record switch, the overdub switch must always be tapped.  The
hold is a real undo wherever it acts, so a press that is only slow still
undoes something: a slow start on a playing loop throws away the new
overdub and undoes the layer under it (never the first take), so a part
drops out; a slow stop
undoes the overdub just played.  Neither is a glitch -- there is no
click, and the loop keeps its place and its sync -- but the loss is
audible.  A ``redo`` brings the undone layer back.  This is the price of
a general undo on the same switch: tap to record an overdub, hold to
remove it.  If slow presses become a problem, a longer long-press time
on the overdub switch alone is the simplest fix.

A long press is the safer gesture for it.  Two quick taps on an overdub
switch are sometimes meant as two taps -- to overdub a short phrase and
stop -- and with this command on the double tap, they would undo
instead.  Bind it to the switch's long (or double) press output in
SooperLooper's MIDI bindings, like any command.  How it works inside the
engine is in `cancel_overdub_undo Implementation`_ in the appendix.

New Feature: record failsafe
-----------------------------------

If a recording is left running longer than ``record_failsafe_seconds``,
SooperLooper cancels it exactly as ``cancel_record_mute`` would: the take is
discarded, the previous take comes back, and the loop ends muted.

It is meant for this case: you press ``record`` to stop a playing loop,
intending the long press (or double tap) that fires ``cancel_record_mute``,
but forget it.  A new recording then starts over the loop and keeps
running -- recording has no automatic end -- with the playing take replaced
by whatever is being recorded.  The failsafe equally catches any other
accidental record trigger over a playing loop, such as a bumped pedal.

**It only fires for a recording that cut off a playing loop** -- one started
while the loop was playing and audible.  It never fires for a first
recording into an empty loop, or for one started from Mute or Pause: with
nothing playing, a record press cannot have been meant to stop playback, so
it is taken as a deliberate new take and runs as long as it likes, as
before.

**Trade-off:** if you really did mean to start a new take right after
ending a loop's playback, that take can now last at most
``record_failsafe_seconds``, like any other recording started over a
playing loop.  SooperLooper cannot tell "meant to record" from "meant to
stop instead" when the press lands, only from what happens afterwards.

**Off by default.**  Because it can discard a whole take with no press at
all, it is opt-in, unlike the late-hit corrections.  To turn it on, set
``record_failsafe_seconds`` to a positive number of seconds, in the session
file's ``<Globals>`` line or live over OSC (see `OSC Control`_).  Zero or
a negative value turns it off.  Choose a value comfortably longer than your
longest real take.

How it is implemented is in `Record Failsafe Implementation`_ in the
appendix.

New Feature: mute/unmute late-hit correction
-----------------------------------------------

With mute-quantize on, a Mute or Unmute press normally waits for the next
sync boundary -- up to a whole cycle muted when you meant to be playing, or
playing when you meant to be muted.  With this correction, a press that
lands just after a boundary acts as if it had arrived exactly at that
boundary, in both directions.  It applies to ``mute``, ``mute_on`` and
``mute_off``, and to ``mute_trigger`` pressed while playing, which is a
Mute.  Pressed while muted, ``mute_trigger`` is a restart (Trigger) rather
than an unmute; with a tempo set, a synced restart pressed less than an
eighth after a boundary already starts at once, as far into the loop as
the press was late (stock behavior).  Nothing in the loop is recorded or trimmed; only *when* the
mute takes effect changes, so the loop stays exactly in time.

**Its own window.**  The setting is ``mute_late_hit_ms``, in
milliseconds, default 100, like the Record window.  It is a separate
setting so the mute correction can be tuned or turned off on its own.  It
has no fraction setting: a mute changes no audio, so a late one only needs
the few milliseconds a press tends to be late, at any tempo.  Like the
Record window, it is capped at half the Quantize unit to avoid ambiguity
(see `Record Late-Hit Window Size`_).

To change or disable it, set ``mute_late_hit_ms`` (``0`` for off, otherwise
the window in milliseconds) in the session file's ``<Globals>`` line or
live over OSC (see `OSC Control`_).

How it is implemented is in `Mute/Unmute Late-Hit Implementation`_ in the
appendix.

Record Late-Hit Window Size
----------------------------

This section is about the Record window (``late_hit_window_ms`` and
``late_hit_max_quant_unit_fraction``).  The mute/unmute window,
``mute_late_hit_ms``, is a separate, single millisecond value; see
`New Feature: mute/unmute late-hit correction`_.

The window has three limits, and the smallest one applies.  Each is measured
against the **Quantize unit**: the spacing of the boundaries the Quantize
setting gives, one eighth with Quantize 8th, one cycle (Eighths/Cycle eighths)
with Quantize Cycle.

**Millisecond cap.**  The setting is ``late_hit_window_ms``, default
100 ms: how late a press can be and still count as on time.

**Fraction cap.**  The setting is ``late_hit_max_quant_unit_fraction``: the
window is at most that fraction of the Quantize unit at the current tempo,
so it scales with tempo.  For example, 0.25 allows at most a quarter of an
eighth with Quantize 8th, or a quarter of a cycle with Quantize Cycle.  At
slow tempos the millisecond cap usually governs; the fraction cap takes over
at fast tempos or with short units.  The default, 100.0, leaves only the
half-unit cap below.

**Half-unit cap.**  Whatever the settings, the window is never more than
half the Quantize unit: the nearer boundary wins.  A press in the first half
of the unit after a boundary can count as late for that boundary; a press in
the second half is always early for the next one, and waits for it.  A
fraction above 0.5 acts as 0.5.  Without this cap, a press in a window past
the middle of the unit could be either late for the boundary before it or
early for the next.  Until the Quantize unit is known (no tempo set, and no
two sync pulses seen yet), only the millisecond cap applies.

Both are stored under those names in the session file's ``<Globals>`` line,
the same line that holds ``tempo`` and ``eighth_per_cycle``.  Edit the file
and restart SooperLooper, or change them live over OSC (see `OSC
Control`_).  A session file without them uses the built-in defaults.

**Input history.**  A late start copies the audio it missed from the input
history SooperLooper keeps, so the window is also limited to that history.
The sync pre-roll and the Rel Sync early start come from the same history.
By default it holds at least 4 s, rounded up to a power of two of samples:
262144 samples, 5.5 s, at 48 kHz, which costs 1 MB per channel (4 bytes per
sample).  The engine's option ``--input-history=<seconds>`` changes it; it is
never less than 32768 samples.  The GUI, slgui, takes the same option and
passes it to the engine when it starts the engine itself; an engine started
some other way needs the option on its own command line.  SooperLooper prints a warning
when the window and pre-roll set are longer than the history holds, and
again whenever a late press or a pre-roll is skipped for that reason.

To let the fraction alone set the window, make ``late_hit_window_ms`` longer
than any window the fraction will give at your tempos, such as 2000 (2 s),
and set ``late_hit_max_quant_unit_fraction`` to the fraction you want.

OSC Control
~~~~~~~~~~~

All eight settings -- ``late_hit_window_ms``,
``late_hit_max_quant_unit_fraction``, ``record_failsafe_seconds``,
``mute_late_hit_ms``, ``rel_sync_preroll_ms``, ``sync_preroll_ms``,
``free_preroll_ms`` and ``auto_realign`` (0 off, any other value on) -- can be read and changed
while SooperLooper runs,
with the same global OSC ``/set`` and ``/get`` messages used for ``tempo``,
``eighth_per_cycle`` and the other ``<Globals>`` values:

.. code-block::

    /set  s:param  f:value                     -- no reply
    /get  s:param  s:return_url  s:return_path  -- replies to return_path
                                                    with  i:-2  s:param  f:value

For example, to read and then set the record failsafe from a client at
``osc.udp://127.0.0.1:9999/`` listening on ``/reply``::

    /get "record_failsafe_seconds" "osc.udp://127.0.0.1:9999/" "/reply"
    /set "record_failsafe_seconds" 45.0

A negative value sent with ``/set`` is ignored, leaving the setting as it
was.  ``realign_transport`` is set the same way but is an action, not a
setting: any value requests one realign (see `Realigning the Drums`_).
``/get auto_realign`` returns 2 while automatic realigns are stopped after
a long hold.

These settings do not appear in ``slgui``, and ``/register_auto_update``
cannot watch them for changes, because they are plain settings rather than
SooperLooper controls (see `Why Not a LADSPA Port`_ in the appendix).
Plain ``/set`` and ``/get`` work normally.

JACK MIDI and JACK Sync
-----------------------

JACK MIDI Ports
~~~~~~~~~~~~~~~

SooperLooper gets two JACK MIDI ports:

- ``sooperlooper:midi_in`` lets SooperLooper take MIDI commands directly
  from JACK MIDI controllers and programs, with no ALSA MIDI connection or
  ``a2jmidid`` needed.  Commands are bound in ``slgui`` as usual, and OSC
  and ALSA MIDI still work as before.
- ``sooperlooper:midi_out`` sends 24-ppqn MIDI clock whenever a tempo is
  known, each tick placed to the sample, and MIDI Start and Stop when the
  JACK transport starts and stops -- for driving external hardware without
  ``a2jmidid``.

**Commands act at their exact sample.**  A JACK MIDI command carries its
position within the current audio buffer.  SooperLooper splits the buffer
there, running the audio up to that point first, so the command takes
effect at that exact sample.  Commands over OSC or ALSA MIDI carry no
position: SooperLooper stamps each with the time it arrives and places it
at the same point in the next buffer, so it takes effect about one buffer
later, plus any delay in getting there.  Measured over OSC at 256 frames,
a command took effect 312 to 319 samples after it was sent.  JACK MIDI
commands are timed more precisely.

**MIDI clock.**  Clock sent to ``midi_in`` is counted and sets the tempo,
as clock through ALSA does.  (Until a fix in this fork, clock on
``midi_in`` never set the tempo: those events carried no timestamp.)  Bars
are counted from the first clock after a MIDI Start; see `MIDI Clock Sync
Fixes`_.

How this is done inside the engine, including how it interacts with
SooperLooper's trigger latency setting, is in `JACK MIDI Input:
Implementation`_ in the appendix.

JackSync Beat Tracking
~~~~~~~~~~~~~~~~~~~~~~

With the sync source set to JACK, stock SooperLooper places its sync pulses
on a fixed grid counted from JACK frame 0. A transport master that keeps
its beat continuous when the tempo changes while the transport is rolling
-- as Hydrogen does, and a DAW playing through a tempo change -- drifts off
that grid, by up to half a cycle, and stays off until the next relocate,
such as stopping and restarting the transport. Loops then start and stop
off the beat, which shows up as a loop landing an eighth note away from
where it should.

This fork counts beats as the music plays, at whatever tempo JACK reports at
each moment, so the pulses stay on the master's beat through any number of
tempo changes; on a relocate it lines up again with where the master puts its
beat.  One case still goes off: Hydrogen skipping a processing cycle (see
`Known Issues and Future Work`_).  At a steady tempo it gives the same pulses
as stock.  It also stops SooperLooper reading some of JACK's transport
information from uninitialized memory, a stock bug.

On by default (``ALB_JACK_BEAT_TRACKING``), and used through full live
sessions with frequent tempo changes.  How it works is in `JackSync Beat
Tracking: Implementation`_ in the appendix.

Realigning the Drums
~~~~~~~~~~~~~~~~~~~~

When the drums have drifted off the loops -- Hydrogen dropping its tempo
offset after skipping a cycle -- the global setting ``realign_transport``
puts them back without moving the loops: send ``/set realign_transport 1``
over OSC (the remapper can send it from a pedal gesture).  SooperLooper
relocates the JACK transport to the frame where frame x tempo equals its
own beat count when the transport rolls on, and Hydrogen, which recomputes
its position from the frame on a relocate, lands on that beat.
SooperLooper's count and its pulses do not move, so loops already playing
stay in time.

Realign is a workaround on SooperLooper's side rather than a fix.  With
Hydrogen 1.2 as timebase master in pattern mode, there is no published
bar/beat position for SooperLooper to follow, so it assumes frame x tempo;
and after tempo changes made while rolling, a cycle Hydrogen misses can
move its drums onto that grid.  Both would be better addressed in Hydrogen
itself.  Until then, realign puts the drums back.

It also runs once by itself when SooperLooper starts and finds the
transport already rolling (restarted during a song, or started with the
drums playing): a fresh start counts from frame x tempo, while Hydrogen may
carry an offset from tempo changes made while rolling.  A start with the
transport stopped does nothing.

What you hear: the drums move by the correction at once, so one hit may
sound twice or not at all, and Hydrogen plays no new notes for one JACK
period while the transport settles (sounds already ringing carry on).
With nothing to correct, the drums carry on unchanged.  A request while
the transport is stopped is ignored.

**Automatic realign.**  With ``/set auto_realign 1`` (off by default;
saved with the session), SooperLooper realigns by itself 0.5 s after the
tempo last changed while rolling, so a run of tempo steps, such as a
tempo-list change, gives one realign.  A tempo change made while rolling
is what lets a later xrun or a cycle Hydrogen misses put the drums off the
loops, or SooperLooper's bar lines off the drums, until the next realign
or restart from bar 1.  The realign right after the change removes that,
so such an error causes only its own momentary glitch.  What you hear at a
tempo change: only the tempo change.  The drums move by a fraction of a
millisecond (about one period's worth of the tempo change), and a hit due
in the one held period may come that period late.

**A tempo change while a realign lands.**  A realign lands three JACK
periods after SooperLooper asks for it, and Hydrogen places itself there
at the tempo it has then.  If the tempo changes in between, as when the
next step of a held tempo pedal arrives just as the realign goes out,
Hydrogen lands up to a beat away from where SooperLooper aimed, and the
drums and SooperLooper's bar lines would jump together, off loops already
playing (in 3/4 the bar line also moves by whole beats).  SooperLooper
therefore checks the tempo of every period from the request through the
landing.  If it changed, SooperLooper keeps its own count, so its bar
lines and the loops stay put, and realigns again as soon as the tempo has
been steady for one period.  What you hear in that case: the drums may be
off for two or three periods (11 to 16 ms at 256 frames) before they land
back, so one hit may sound twice or not at all.  After three such retries
in a row it gives up on that realign: its bar lines then follow the
drums, and its console warns that loops already playing may be off them.
A restart from bar 1 clears the offset for new takes.  The next tempo
change realigns as usual.

**Not with a slow-sync client.**  Realign relies on JACK holding the
transport for exactly one period on a relocate.  A slow-sync client -- a
JACK program that makes the transport wait for it before rolling; most
programs are not -- holds it longer, and every realign then leaves the
drums and SooperLooper's bar lines that much behind loops already playing.
If such a client has to run, turn ``auto_realign`` off.  SooperLooper
measures the hold at every realign: a longer one prints a warning on its
console saying so, and pauses automatic realigns (``/get auto_realign``
returns 2) until the setting is set again.  A restart from bar 1 clears
the offset for new takes; a manual realign does not, since it is held as
long.  JACK does not say which client it is.

**Ardour following JACK transport is one.**  With JACK chosen as Ardour's
transport master (its Transport Masters window), Ardour holds the
transport at every start and relocate until it has located and finished
its latency pre-roll, so do not use that together with ``auto_realign``
or rely on realign with it.  Ardour not following JACK transport answers
at once and does not hold it.  One exception: Ardour running with no
session loaded holds every start until JACK's sync timeout.

**Test it before a performance,** with the whole rig running as it will
be: roll the transport, change the tempo while rolling a few times (the
tempo list will do), and check that SooperLooper's console shows no
realign warning.

It assumes a timebase master that relocates to frame x tempo, as Hydrogen
does in both modes; a DAW playing a tempo map relocates to its map's
position instead, and the result would be off by the map's tempo changes.
JACK holds the transport for one period on a relocate, which is allowed
for; a slow-sync client holds it longer, and each extra period leaves the
drums and pulses one period behind the loops.  Tested on a dummy JACK
server with Hydrogen 1.2.7 (drums back within 0.001 beat, pulses
continuous to within a frame; with ``auto_realign``, a Hydrogen missed
cycle after a tempo change moved nothing, where without it the drums
ended 0.4 beat off); not yet tried live.  The check for a tempo change
while a realign lands was tested the same way with Hydrogen 1.2.4 in
pattern mode, switching between 2/4, 3/4, and 4/4 patterns: through
tempo ramps the drums stayed within 0.001 beat of SooperLooper's pulses
and the bar line stayed on SooperLooper's count, where without the check
two of nine realigns moved the pulses by 0.46 and 0.75 beat and the bar
line by one and two beats.  Hydrogen 1.2.4 places itself at the tempo the
transport reported in the period before the landing (measured), which is
the tempo SooperLooper follows when it stops retrying.

Eighths/Cycle Changes While Running
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

With JACK or MIDI clock as the sync source, SooperLooper counts its
cycles from transport position 0 (JACK) or from the last MIDI Start or
Continue.  When Eighths/Cycle changes in the middle of a song -- say from
8 to 6 for a section in 3/4 -- the new three-beat cycles are still counted
from there, so they line up with the new bars only if the section happens
to start a multiple of three beats in.  Internal sync, by contrast, starts
the new cycles from the last boundary.

With ``ALB_CYCLE_CHANGE_REANCHOR`` defined in ``engine.hpp``, the new
cycles start at the old cycles' boundary nearest the change -- the bar
line, if the old cycle was a bar.  A change sent a little before the bar
line it is meant for still lands on it, since the nearest boundary is
used, not the last one.  A Quantize change alone does not move the grid,
and a relocate or a MIDI Start counts from the start again, as before.
JACK needs ``ALB_JACK_BEAT_TRACKING`` (the default).

**On by default.**  It is tested -- unit tests, and probes with JACK and
with a scripted MIDI clock -- but not yet tried live.  Without it, the
workaround is to relocate the transport to its start with the change.

MIDI Clock Sync Fixes
~~~~~~~~~~~~~~~~~~~~~

With the sync source set to MIDI clock, SooperLooper counts the master's
clocks (24 to a quarter note) from the last MIDI Start, and each cycle is
Eighths/Cycle x 12 of them.  Three stock bugs in that counting are fixed.
None of them touches JACK or Internal sync.

**Bars on the downbeat** (``ALB_MIDI_CLOCK_DOWNBEAT_FIX``).  In the MIDI
spec, the first clock after a Start is the downbeat, song position 0.
Stock SooperLooper marks a cycle boundary at the Start itself and counts
that first clock as clock 1, so every later boundary falls on the clock
before the master's bar line: 20.8 ms early at 120 BPM.  The first cycle
after a Start is a clock short, and with ``use_midi_start`` the loops
restart at the Start, a clock away from the boundaries they were recorded
on.  Now the first clock after a Start is clock 0: it carries the first
boundary and the ``use_midi_start`` restart, and only clocks mark
boundaries.  A master that sends its first clock a little after the Start
now gets its bars from that clock, not from the Start.

**A boundary at the same moment as another event is kept**
(``ALB_MIDI_SYNC_SAME_FRAME_FIX``).  A clock at the same position in the
audio buffer as the event before it -- a clock sent together with its
Start, or clocks bunched into one buffer after an xrun -- made the
boundary just marked there disappear.  A recording waiting for that
boundary started a cycle late: in tests, a recording armed before the
Start came out one bar long instead of two, and started a bar late.

**The tempo is right after a Start** (``ALB_MIDI_TEMPO_START_FIX``).  The
tempo is averaged over four beats, and stock started that average at
zero, so the tempo read 30, 60, 90, and then 120 BPM over the first beats.
It also measured the first beat after a Stop from a zeroed time stamp, and
the first beat after a Start from the beat before it, and counted Start
and Stop messages as beats.  With "auto 8th" (``smart_eighths``, on by
default), which doubles Eighths/Cycle whenever the tempo is under 60, the
low readings doubled it -- in tests from 8 to 32 after a Start -- and it
stayed doubled.  Now only clocks are timed, the first beat after a Start
or Stop only sets the reference, and the first tempo measured fills the
whole average.

**Tested, not yet used in performance.**  All three are on by default.
They were tested with a scripted MIDI clock on a dummy JACK server --
recordings armed before a Start, a Stop and restart in mid-song with
``use_midi_start``, "auto 8th" on, and clocks bunched as after an xrun --
but have not been played live.

New Tool: ``slbigstate``
--------------------------

A separate program that shows one or more loops' current state (Record,
Playing, Overdub, Mute, ...) in large, high-contrast text on a background
color for each state -- readable from across a room during a performance,
where ``slgui``'s own state indicators are too small.  It is its own
window, not part of ``slgui``.

.. image:: images/slbigstate_record.png
   :width: 400px
   :alt: The slbigstate window showing a loop in the Record state: the word Record in large white text on a red background

It is built and installed with ``sooperlooper`` and ``slgui`` by the same
``configure``/``make``/``make install``, into the same directory (e.g.
``/usr/local/bin``).  The source is in ``src/big_state_display/``.

Usage::

    slbigstate [options]

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Option
     - Meaning
   * - ``-H``, ``--host``
     - Engine host to connect to (default ``127.0.0.1``).
   * - ``-P``, ``--port``
     - Engine OSC port to connect to (default ``9951``).
   * - ``-l``, ``--loop``
     - Show exactly one loop, the original single-window mode. Mutually
       exclusive with ``-L``/``--loops``.
   * - ``-L``, ``--loops``
     - Comma/range list of loops to stack in one window, e.g.
       ``0,2-4``, in the order given. If neither ``-l`` nor ``-L`` is
       given, all of the engine's loops are shown, auto-detected --
       see *Multiple loops* below.
   * - ``-X``, ``--screen-location``
     - Window position, format ``<xpos>:<ypos>``.
   * - ``-Z``, ``--size``
     - Per-row window size, format ``<width>x<height>`` -- the size one
       loop's row takes; the whole window's height is this times the
       number of loops shown.
   * - ``-T``, ``--stay-on-top``
     - Keep the window above other applications.
   * - ``-M``, ``--margin``
     - Pixels reserved on every side of the label when fitting the
       font (default 20). Turn this down for text that sits closer to
       each row's edges, or up for more breathing room.

The window title includes which loop(s) are shown -- "SooperLooper
State - Loop 0" for a single loop, "SooperLooper State - Loops 0,2,3"
for a stack -- since more than one instance can be running at once.

**Text size adjusts to fit.**  The text grows or shrinks to fill the
window with the labels showing right now, and is recalculated whenever the
window is resized or a state changes.  All rows of a stack share one size,
so they never disagree.  Sizing for the labels actually on screen, rather
than the longest possible one ("Substitute"), lets a short label like "Off"
fill the space; the trade-off is that the text size can change when a
state changes to a longer or shorter word.

**Multiple loops: one window, stacked.**  With no ``-l`` or ``-L``,
``slbigstate`` shows every loop SooperLooper has, one row per loop,
stacked in loop order, each row the size a single-loop window would be.
With one loop, that is simply a single-loop window.  A thin black line
separates the rows, so two loops in the same state don't read as one
block.  To show a chosen set in a chosen order, use ``-L``: ``slbigstate
-L 2,0-1`` shows loop 2, then loops 0 and 1.  To show exactly one loop and
skip the automatic loop count, use ``-l N``.  ``-l`` and ``-L`` cannot be
combined.

**Following SooperLooper.**  It talks to SooperLooper over OSC, as a
separate client, and works the same whether SooperLooper was started by
``slgui`` or runs on its own.  For each loop shown it asks SooperLooper to
send that loop's state whenever it changes, and renews the request every
20 seconds, so the display recovers by itself if SooperLooper restarts.

Without ``-l`` or ``-L`` it also keeps the number of rows in step with
SooperLooper's loop count, rebuilding within a few seconds when a loop is
added or removed, or when SooperLooper restarts with a different number of
loops.  At startup it first asks how many loops there are.  If
SooperLooper is not answering yet -- for example because ``slbigstate`` was
started first -- it shows loop 0, says so, and switches to the real loop
count once SooperLooper answers.

With ``-l`` or ``-L`` the rows are fixed: a count change elsewhere leaves
them alone, and a row whose loop is removed stays at its last state.

How it does this is in `slbigstate: Implementation`_ in the appendix.

**Remembering its window position.**  It keeps its own file,
``~/.sooperlooper/slbigstate_config.xml``, next to ``slgui``'s
``gui_config.xml`` but separate from it, so the two programs never
overwrite each other's settings.  A stack of two or more loops uses a
second file, ``~/.sooperlooper/slbigstate_stack_config.xml``, so a stack
and a single-loop window each remember their own position.  Showing
exactly one loop, however chosen, always uses the single-loop file.


New Tool: ``sllatency``
-------------------------

A command-line tool that measures latency with a click, the way
``jack_iodelay`` does, and goes on to check SooperLooper's own latency
compensation.  It plays a short click out of JACK, records it as it comes
back through a mic or a cable, and times the return to the sample.  From
that it reports:

- whether JACK's latency settings match the measured round trip, and if
  not, the values to set;
- where a loop recorded in SooperLooper lands relative to what was played,
  as heard -- through whatever buses and plugins SooperLooper's output goes
  through before the speakers or headphones;
- the SooperLooper input and output latency that would make loops land on
  time, which it offers to apply and to save in the session file.

It is installed with ``sooperlooper`` and ``slgui`` by the same ``make
install``, into the same directory, as ``sllatency``.  It is a Python 3
script and needs ``numpy`` and the Python ``jack`` module (Ubuntu packages
``python3-numpy`` and ``python3-jack-client``; or ``pip install numpy
JACK-Client``).  Choosing the session file in a file picker also needs
tkinter (Ubuntu package ``python3-tk``; included with Python on Windows and
macOS); without it the file name is typed instead.  With ``colorama``
installed (``python3-colorama``), results and the questions to answer are
shown in color on a terminal (not when ``NO_COLOR`` is set).  The source is
``tools/sllatency.py``.

**Running it.**  Start JACK and SooperLooper with the usual session, and
the DAW if SooperLooper is monitored through one.  Leave loop 1 empty or
muted.  Then run ``sllatency`` and follow the prompts:

1. It lists the physical outputs and what feeds each, and asks which to
   play the click on.  The suggested ones (marked ``*``) are the outputs
   SooperLooper's loop 1 is heard through: connected directly, or through
   a DAW bus named in Ardour's style (``BUS/audio_in N`` to
   ``BUS/audio_out N``).  If that cannot be traced -- for example with
   ``--no-sl``, with loop 1 unconnected, or with a DAW that names its
   ports differently -- nothing is suggested, and you type the numbers.
2. Put the headphones fed by those outputs on or right next to the mic
   loop 1 records from -- balancing them on the mic works -- or hold the
   mic right against a speaker, or connect a cable from an output to that
   input.  With a speaker, keep the mic within a few centimeters: sound
   takes about 3 ms per meter, and that would be counted as latency.  With
   a cable into a mic input, turn the input gain down first.  Keep it quiet
   by the mic: turn down or switch off amps and anything else that hums or
   buzzes.  The tool listens only around the click's own pitch and ignores
   returns too early to be real, so noise makes it report that the clicks
   did not come back clearly rather than give a wrong figure, but steady
   noise can still hide a quiet click.
3. Press Enter.  If loop 1 records from more than one input (a stereo
   loop), a few clicks first find which input hears them best; that one is
   used as the mic input.
4. The measurement takes about 25 seconds: clicks for the round trip,
   recorded meanwhile in a temporary SooperLooper loop, then a few clicks
   played into the ports loop 1's output feeds, to measure the path
   SooperLooper is heard through.  Don't touch the pedals or record in the
   DAW meanwhile.  The temporary loop is removed afterwards, and the tempo,
   sync and other settings it changed are restored.

**The JACK result.**  A table shows JACK's reported capture and playback
latency, each split into buffering (set by the period size and number of
periods) and JACK's extra input and output latency (set in QJackctl's
Setup, Advanced tab, or with ``jack_control``, or jackd's ``-I`` and
``-O``), beside the measured round trip.  Within the tolerance (1 ms by
default) there is nothing to change.  Otherwise it gives the new extra
latencies to enter -- values to enter, not amounts to add -- with the
correction shared evenly between input and output, and where to set them.
The current extra latencies can be read only when JACK runs through
jackdbus; otherwise it gives the total change.

**The SooperLooper result.**  It reports how far the recorded loop lands
from the live click at SooperLooper's output, the delay measured after
SooperLooper (next to what JACK reports for that path, which a DAW can get
wrong), and the sum of the two: where loops land as heard.  A table then
compares, in samples:

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Row
     - Meaning
   * - ``current (manual):``
     - The loop's latency settings now (``autoset`` instead of ``manual``
       when SooperLooper's automatic latency is on).
   * - ``SooperLooper's autoset would use:``
     - What SooperLooper's automatic setting would choose: the latency JACK
       reports for its ports, following SooperLooper's own rule for which
       ports it reads (the main ports when a loop uses them).
   * - ``measured best:``
     - The total that makes loops land on time as heard, split in JACK's
       proportions (its reported input and output latency along the loop's
       path) with the correction shared evenly.

Only the total decides where loops play.  Input latency on its own decides
where each recording starts, so a wrong split moves the recording's edges
by the error.  A loopback measures only the total; the overdub test in the
setup guide checks the split directly.

**Applying and saving.**  It then asks whether to apply the measured-best
values to every loop in the running SooperLooper, and whether to save them
in the session file SooperLooper loads at startup.  Saving changes only the
``input_latency`` and ``output_latency`` values in that file (and sets
``auto_latency`` to ``no`` so they are used); everything else in the file
stays as it was.

Before asking, it says how the file is backed up.  On yes, a file picker
opens to choose the session file -- the one SooperLooper loads at startup
(the file given to ``slgui`` or ``sooperlooper`` with ``-L``).  It starts
at the file chosen last time, which is remembered in
``~/.sooperlooper/sllatency.conf`` only for this purpose.  Canceling
saves nothing.  When no picker can be shown -- no tkinter, or no display,
as over SSH -- the file name is typed instead, with the one chosen last
time as the default.  ``--session-file`` skips the choice.

A backup is made first, next to the file, named after it with the date and
time added: ``my_session.slsess.bak-YYYYMMDD-HHMMSS``.  If the session file
is a symlink, the file it points to is changed and backed up.  The changed
file keeps the old one's permissions, and is written in full before it
replaces the old one, so an interruption never leaves it half written.
Copy the backup back to undo.

**Without SooperLooper.**  ``--no-sl`` measures only the round trip and
JACK's settings -- for calibrating JACK for any program, such as a DAW.  It
does the same if SooperLooper is not running.  With ``--out`` and ``--in``
set to a JACK program's input and output instead of hardware ports, it
measures the delay through that program (for example a DAW bus and its
plugins), with no mic.  To the program that is a feedback loop, which some
programs react to -- Ardour lights its "No Align" warning and reports more
latency afterwards -- so restart the program before relying on it again.

**Quick values.**  ``--reported`` plays nothing and records nothing: it
suggests SooperLooper values from the latencies JACK (and a DAW) report --
a starting point, not a measurement.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Option
     - Meaning
   * - ``--out PORT``
     - JACK port to play the click to (repeatable).  Default: ask.
   * - ``--in PORT``
     - JACK port the click comes back on.  Default: the capture port
       feeding loop 1 (the one that hears the click best, if several), else
       the first physical capture port.
   * - ``--bpm N``
     - Click tempo (default 120).
   * - ``--level X``
     - Click level, 0-1 (default 0.3, about -10 dB below full scale).
   * - ``--max-latency MS``
     - Largest round trip searched (default 250 ms).
   * - ``--tolerance MS``
     - Difference treated as nothing to fix (default 1 ms).
   * - ``--sl-host``, ``--sl-port``, ``--sl-client``
     - Where SooperLooper is: OSC host and port (default ``127.0.0.1``,
       ``9951``) and JACK client name (default ``sooperlooper``).
   * - ``--session-file FILE``
     - The session file SooperLooper loads at startup, to save new values
       in.  Remembered for later runs.
   * - ``--reported``
     - Quick values from JACK's reports; no clicks.
   * - ``--no-monitor-check``
     - Skip measuring the path SooperLooper is heard through; use the
       latency JACK reports for it.
   * - ``--no-sl``
     - Measure the round trip only; leave SooperLooper alone.
   * - ``--yes``
     - No questions: use the suggested outputs (give ``--out`` when there
       are none, or it stops); apply or save only with ``--apply`` /
       ``--save``.
   * - ``--apply``, ``--save``
     - With ``--yes``: apply the measured-best values; with ``--save`` and
       ``--session-file`` too, also save them in that session file.

**Limits.**  It measures loop 1 and applies the result to every loop, so
it assumes all loops are recorded and monitored the same way.  Its target,
loops landing where they were played as heard, also assumes you hear your
own playing without delay (zero-latency monitoring); with software
monitoring, see section 2.6 of the setup guide.  The click
must come back on the same audio interface it was played from; two
separately clocked devices drift against each other.  It tests a
quantized recording; the timing of a live pedal press is ``--trigger``'s
job (below).

**Trigger latency (``--trigger``).**  Measures how late a pedal's command
reaches SooperLooper after the press: the right ``trigger_latency``.  Set
the input and output latency first (the run above): the result goes with
the ``input_latency`` setting, and must be measured again after it
changes.  Put a mic close to the pedal (a few centimeters away, not
touching it), on the same interface as the performance, and run
``sllatency --trigger --in PORT`` (the mic's capture port; without
``--in`` it asks).  Then press one button the usual way, about once a
second, 20 times (``--presses``).  Holding each press a moment is fine:
only the first press's message counts, so a long-press action is not
taken for a press.

The tool sends nothing.  It listens, beside SooperLooper, to every MIDI
port connected to SooperLooper's ``midi_in`` (or ``--midi PORT``), so it
sees each command at the frame SooperLooper acts on, through whatever is
in between, such as a remapper.  For each press it finds the switch's
click in the mic: the last strong sound before the command, since the
switch closes at the end of its travel (the finger or foot striking the
switch earlier can be louder).  It times the click where the level last
rises through half its peak, so a softer sound just before it is not
taken for it, and reports

    trigger_latency = input_latency + (command frame - click frame)

per press, then the median and spread.  With that value SooperLooper
starts and ends a recording where the click arrived, for the current
``input_latency`` setting, even if that setting is a little off.  It
offers to apply the value to every loop (autoset off) and to save it in
the session file, as the round-trip run does.

The presses really act: what they do depends on SooperLooper's bindings
and a remapper's current bank, so choose a harmless command (Mute on an
empty loop).  Choose a button whose command goes out on the press: a press
whose command comes more than 40 ms after its click (one waiting for a
double press or long press) is flagged and left out.  If the click is too
faint, it says so and suggests moving the mic closer, or clapping by the
mic at the moment of pressing (less exact).  ``--il N`` gives the mic's
input latency when the mic is on another interface.

**Platforms.**  Tested on Linux with jackd (started by QJackctl).  It is
written to run anywhere JACK, Python 3 and the ``jack`` module do, but is
untested elsewhere:

- *Linux with PipeWire's JACK:* the measurements should work.  PipeWire
  has no extra input/output latency options, so the advice to change them
  does not apply there; adjust the device's latency in PipeWire's own
  settings instead.
- *macOS:* should work, with JACK installed.  The advice gives only the
  total change, since JACK's current extra latencies can be read only
  through jackdbus, which is Linux-only.
- *Windows:* installed by the Cygwin build (``windows/README.md``), but
  not copied by its ``package.sh``.  It should work where JACK and the
  ``jack`` module do, with the same limitation as on macOS.

The file picker needs a graphical desktop; elsewhere the file name is
typed.

Compile-Time Flags
------------------

All flags are collected here for reference.  Each is also documented at its
definition site.  Flags in ``plugin.cc`` are purely local to that translation
unit.  Two flags are defined in headers rather than the ``.cpp``/``.cc``
files they primarily affect: ``ALB_JACK_BBT_TRACKING`` in
``audio_driver.hpp``, because it controls struct layout visible to
multiple translation units,
and ``ALB_SYNC_PULSE_LOG`` in ``engine.hpp``, for the same reason (it adds
a member to ``Engine``). ``ALB_TEMPO_ONLY_WHEN_ROLLING``,
``ALB_RT_SAFE_COND_SIGNAL``, ``ALB_MIDI_SYNC_CLEAR_FIX``,
``ALB_MIDI_CLOCK_DOWNBEAT_FIX``, ``ALB_MIDI_SYNC_SAME_FRAME_FIX``, and
``ALB_MIDI_TEMPO_START_FIX`` are local to ``engine.cpp``.

.. list-table::
   :header-rows: 1
   :widths: 35 20 15 30

   * - Flag
     - File
     - Default
     - Effect
   * - ``LATE_HIT_WINDOW_MS``
     - ``plugin.cc``
     - ``100.0f``
     - Compile-time initial value for ``g_late_hit_window_ms`` (ms cap).
       Overridden at runtime by the session file or OSC ``/set``.  Do not
       use directly in logic; read ``g_late_hit_window_ms`` instead.
   * - ``LATE_HIT_MAX_QUANT_UNIT_FRACTION``
     - ``plugin.cc``
     - ``100.0f``
     - Compile-time initial value for ``g_late_hit_max_quant_unit_fraction``
       (fraction cap).  100.0 acts as 0.5, the half-unit cap that always
       applies.  Overridden at runtime by the session file or OSC ``/set``.
   * - ``RECORD_FAILSAFE_SECONDS_DEFAULT``
     - ``plugin.cc``
     - ``0.0f``
     - Compile-time initial value for ``g_record_failsafe_seconds``.  ``0``
       means the failsafe ships **off**; a record left running in
       ``STATE_RECORD`` past this many seconds auto-fires
       ``cancel_record_mute``'s branch (see `New Feature: record failsafe`_
       above).  Overridden at runtime by the session file or OSC ``/set``.
   * - ``LATE_HIT_MULTIPLY_CORRECTION``
     - ``plugin.cc``
     - ``1``
     - When 1, the late-hit correction is applied to Multiply end
       (``multStopInWindow`` path).  Set to 0 to disable Multiply-end
       correction only, leaving Record start/stop correction active.
   * - ``MUTE_LATE_HIT_MS_DEFAULT``
     - ``plugin.cc``
     - ``100.0f``
     - Compile-time initial value for ``g_mute_late_hit_ms``.  On by
       default, matching ``LATE_HIT_WINDOW_MS`` exactly (see `New
       Feature: mute/unmute late-hit correction`_ above for why this
       defaults on rather than off, unlike record failsafe).  ``0``
       disables the correction entirely.  Overridden at runtime by the
       session file or OSC ``/set``.
   * - ``PAUSE_FROM_MUTE_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: quantized
       Pause from Muted correctly resolves to Paused instead of
       Playing (see `Pause from Mute Fix`_
       in the appendix, below).  Set to 0 to revert to exact stock (buggy)
       behavior.  Unlike the other flags/globals here, this is a bug
       fix with an escape hatch, not a tunable parameter -- no
       session-file or OSC equivalent.
   * - ``SYNC_MODE_LATE_HIT_RESET_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), switching a loop's Sync back on resets the
       late-hit correction's pulse tracking, as a sync source change
       already does (see `Late-Hit Correction Robustness`_).  Fixes a bug
       in this fork's own late-hit code.  Set to 0 to remove the reset.
   * - ``REL_SYNC_STALE_PHASE_FIX``
     - ``plugin.hpp``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: each loop keeps
       track of the sync boundaries whatever its Sync setting, so a Rel
       Sync record uses the right offset; where the position is not known
       (no boundary yet, a source or Quantize change, none for over two
       cycles) it waits for the next boundary.  Stock takes a stale offset
       (a loop of the wrong length, or one that never stops).  Defined in
       ``plugin.hpp`` because ``looper.cpp`` uses it too.  Set to 0 for
       stock.
   * - ``LATE_STOP_ANY_COMMAND``
     - ``plugin.cc``
     - ``1``
     - New behavior, on in this build for trial: under plain Sync, a
       command other than Record that ends a recording (Overdub, a
       quantized Mute or ``mute_trigger``) within the late-hit window
       after a boundary ends it on that boundary, as the Record late stop
       does.  Set to 0 for the previous behavior (another whole cycle).
   * - ``REL_SYNC_LATE_HIT``
     - ``plugin.hpp``
     - ``1``
     - New behavior, on in this build for trial: a Rel Sync recording
       that starts at the press starts trigger latency +
       ``rel_sync_preroll_ms`` earlier and ends as much earlier, and a
       command ending the recording within the late-hit window after the
       end point ends it there (see `Rel Sync Recordings`_).  Needs
       ``REL_SYNC_STALE_PHASE_FIX``.  Set to 0 for the previous
       behavior.
   * - ``REL_SYNC_PREROLL_MS_DEFAULT``
     - ``plugin.cc``
     - ``0.0f``
     - Compile-time initial value for ``g_rel_sync_preroll_ms``, the extra
       early start added to the trigger latency.  Overridden at runtime
       by the session file or OSC ``/set``.
   * - ``SYNC_PREROLL``
     - ``plugin.hpp``
     - ``1``
     - New behavior, on in this build for trial, inactive while
       ``sync_preroll_ms`` is 0: a plain Sync recording that starts on a
       boundary starts ``sync_preroll_ms`` before it and ends as much
       before its closing boundary (see `Sync Pre-Roll`_).  Set to 0 for
       the previous behavior.
   * - ``SYNC_PREROLL_MS_DEFAULT``
     - ``plugin.cc``
     - ``0.0f``
     - Compile-time initial value for ``g_sync_preroll_ms``.  Overridden
       at runtime by the session file or OSC ``/set``.
   * - ``TRIGGER_LATENCY_ALL_EDGES``
     - ``plugin.hpp``
     - ``1``
     - When 1 (default), ``trigger_latency`` is used at every recording
       edge, not only where stock uses it: a recording's start and stop
       and the end of every take or layer land at the press, an
       unsynced restart starts ``trigger_latency`` + output latency into
       the loop, and the late-hit, mute, and slack windows count from the
       press (see ``latency_and_trigger_latency.rst``).  Set to 0 for
       stock's edges.
   * - ``FREE_PREROLL``
     - ``plugin.hpp``
     - ``1``
     - New behavior, on in this build, inactive while
       ``free_preroll_ms`` is 0; needs ``TRIGGER_LATENCY_ALL_EDGES``.  A
       recording with Sync off starts ``free_preroll_ms`` before the
       press and ends as much before the stop press, with the loop's
       first beat at the start press (see `Free Pre-Roll`_).  Set to 0
       for the previous behavior.
   * - ``FREE_PREROLL_MS_DEFAULT``
     - ``plugin.cc``
     - ``0.0f``
     - Compile-time initial value for ``g_free_preroll_ms``.  Overridden
       at runtime by the session file or OSC ``/set``.
   * - ``TRIG_STOP_MEMORY_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a recording
       whose stop is still pending when the loop memory runs out ends there
       and plays, instead of crashing the engine.  Set to 0 for stock.
   * - ``SIGNED_SYNC_POS_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: the loop's own
       Cycle and Loop boundaries (its sync output with Sync off) are
       tested in signed arithmetic, so a negative sync position (Rel
       Sync) no longer gives an extra boundary near the loop's start.
       Set to 0 for stock.
   * - ``REL_SYNC_POS_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a Rel Sync
       recording's sync position (where a synced restart starts the loop)
       is taken from the nearer boundary in signed arithmetic, instead of
       half a cycle off (or wrapped) for a start after the first quarter
       of a cycle with a tempo set.  Set to 0 for stock.
   * - ``SYNC_COUNT_OFF_BY_ONE_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 off-by-one fix is active: the
       samples-since-boundary count, one less than the distance where it
       is read, gets one added for a Trigger acting at once in the slack
       window and for a Rel Sync recording's sync position.  Needs
       ``REL_SYNC_POS_FIX``.  Set to 0 for stock.
   * - ``ONESHOT_SLACK_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a Once pressed
       in the slack window (less than an eighth after a beat, tempo set)
       starts as far into the loop as the press was late, as Trigger
       does, instead of from the top, so the pass is in time.  Set to 0
       for stock.
   * - ``INTERNAL_SYNC_BOUNDARY_PULSE_FIX``
     - ``engine.cpp``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: an Internal sync
       boundary that falls on the first sample of an audio buffer is
       delivered there, instead of being written past the end of the sync
       buffer and lost.  Set to 0 for stock.
   * - ``RESTART_POSITION_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a trigger into
       play or a oneshot starts input + output latency into the loop, as
       playback after a record does, so it is heard in time (see `Restart
       Position Fix`_ in the appendix).  Set to 0 to revert to stock
       behavior.  A bug fix with an escape hatch, not a tunable: no
       session-file or OSC equivalent.  Unrelated to the
       ``trigger_latency`` setting.
   * - ``PLAYBACK_SYNC_OFFSET_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: with
       ``playback_sync`` on, the once-a-pass re-lock puts the loop input +
       output latency past its sync point, where normal play has it, so a
       re-locked loop is heard in time (see `Restart Position Fix`_ in the
       appendix).  Set to 0 to revert to stock behavior.  No effect with
       ``playback_sync`` off (the default).
   * - ``SAME_SYNC_INPUT``
     - ``plugin.hpp``
     - ``1``
     - When 1 (default), every channel of a loop gets the same sync input.
       Stock 1.7.9 gives the sync source to the first channel only, and
       the first channel's sync output to the others (see `Late-Hit
       Correction Robustness`_).  Set to 0 for the stock wiring.
   * - ``ONESHOT_ONE_PASS_FIX``
     - ``plugin.hpp``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a oneshot plays
       one loop length from its start (less what a slack-window start
       skips), not until the end of the loop's buffer, so it is a whole
       pass wherever the loop's sync position lies.  Set to 0 for stock.
   * - ``TRIGGER_FEED_FADE_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a Trigger, or a
       oneshot that waited for the pulse, fades the loop's feedback back
       in, so ending a Replace or Substitute with one no longer erases the
       loop after a pass.  Set to 0 for stock.
   * - ``OVERDUB_WRAP_FILL_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: an Overdub,
       Replace or Substitute started less than output + input latency
       into the loop keeps its first samples, which are written near the
       loop's end, instead of having the previous layer copied over them.
       Forward play only.  Set to 0 for stock.
   * - ``TL_OVER_IL_LAYER_FIX``
     - ``plugin.hpp``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: with
       ``trigger_latency`` larger than ``input_latency``, an Overdub,
       Replace, Substitute, Multiply or Insert started by its command is
       written ``trigger_latency - input_latency`` further back, where it
       was heard, instead of that much late, and so is its fade-out.  Set
       to 0 for stock.
   * - ``TL_UNDER_IL_LAYER_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: with
       ``trigger_latency`` smaller than ``input_latency``, a layer started
       by its command fades the old loop from its first recorded sample,
       not from the command (Replace, Substitute), and a Multiply or
       Insert with Quantize off copies the old loop up to that sample,
       leaving no silence before the press.  Set to 0 for stock.
   * - ``RECORD_OVER_PLAY_FADE``
     - ``plugin.hpp``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: Record pressed
       while a loop is heard keeps the loop playing until the take
       starts, then fades it out over ``fade_samples``, instead of
       cutting it off at the press.  Set to 0 for stock.
   * - ``NO_LOOP_PULSE_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: Overdub,
       Multiply, Insert, Replace, and Substitute send their pulse to the
       loop's other channels, and to loops synced to this one, only when
       there is a loop to work on.  Set to 0 for stock.
   * - ``AUTOSET_TL_FROM_INPUT``
     - ``looper.cpp``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: with autoset
       on, the trigger latency is the input latency autoset reads, or one
       period if that is larger, instead of always one period.  Set to 0
       for stock.
   * - ``JACK_LATENCY_RANGE_FIX``
     - ``jack_audio_driver.cpp``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: autoset reads
       port latency with ``jack_port_get_latency_range()`` (capture range
       for inputs, playback range for outputs, the max) instead of the
       deprecated ``jack_port_get_total_latency()``, which misses latency
       reported by clients in between.  Used only when ``configure``
       finds the range call.  Set to 0 for stock.
   * - ``JACK_SERVER_NAME_FIX``
     - ``jack_audio_driver.cpp``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: ``-S`` selects
       the JACK server (``JackServerName`` passed to
       ``jack_client_open()``).  Set to 0 for stock, which ignores ``-S``.
   * - ``MULTIPLY_END_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a Multiply end
       finishes when recording, not playback, reaches the loop's end, so
       the new loop is recorded to its end, and playback carries on in
       time (see `Multiply End Fix`_ in the appendix).
       It also corrects this fork's late Multiply end, which played late.
       Set to 0 to revert to stock behavior, and to the old late Multiply
       end.  A bug fix with an escape hatch, not a tunable: no
       session-file or OSC equivalent.
   * - ``MULTIPLY_FRONTFILL_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a Multiply's
       copy of the old loop ends where the multiply's recording begins,
       with no gap and no overlap when ``input_latency`` and
       ``output_latency`` differ.  Set to 0 for stock.
   * - ``ROUNDED_MULTIPLY_FILL_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a rounded
       Multiply end starts no leftover fill, which copied the old loop
       over recorded samples one or more cycles back in a Multiply longer
       than one cycle.  Set to 0 for stock.
   * - ``MULTIPLY_MEMORY_END_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a Multiply that
       uses up the loop memory ends at once with Round on too, instead of
       hanging the audio thread.  Set to 0 for stock.
   * - ``SELF_SOURCE_FILL_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: a loop that
       became its own source, because there was no room for a new layer,
       is filled with silence where it was still unfilled, instead of
       hanging the audio thread.  Set to 0 for stock.
   * - ``INSERT_GAP_FILL_FIX``
     - ``plugin.cc``
     - ``1``
     - When 1 (default), a stock 1.7.9 bug fix is active: when an Insert
       with Quantize off finishes, the ``input_latency`` +
       ``output_latency`` samples before the point where the old loop
       resumes, never recorded, are filled from the old loop.  Set to 0
       for stock.
   * - ``SYNCWDEBUG``
     - ``plugin.cc``
     - *(commented out)*
     - Master switch for ALL debug output.  When defined: a sentinel
       (``sl_loaded.txt``) is written at binary-load time; a debug log
       (``sl_debug.log``) is created and ``SL_LOG`` startup banners are
       written to it; ``SYNCWDBG()`` / ``SL_LOG_RT()`` per-press messages are
       written with an ``fflush()`` after every call.  Both files land in
       ``$HOME/.sooperlooper/logs/`` (created if it does not already exist --
       SooperLooper's own per-user directory, same one ``ALB_SYNC_PULSE_LOG``
       below uses), falling back to ``/tmp`` if ``$HOME`` is unset or that
       directory can't be created; the debug log falls back further to
       ``stderr`` as a last resort.  When **not** defined (default): no files
       are created at all; ``SL_LOG`` and ``SL_LOG_RT`` expand to nothing;
       ``SYNCWDBG(...)`` expands to nothing; the only unconditional output is
       the ``fprintf(stderr, ...)`` banner in ``engine.cpp`` after session load.
       Must be commented out in any production / performance build.  When
       enabled, the ``fflush()`` in ``SL_LOG_RT`` causes an immediate kernel
       ``write()`` on every button press, which is not RT-safe and will cause
       xruns.
   * - ``ALB_RT_SAFE_COND_SIGNAL``
     - ``engine.cpp``
     - defined
     - **When defined (default):** three ``pthread_cond_signal()`` calls in
       ``generate_sync()`` are suppressed; the main event loop wakes via its
       existing ``timedwait`` timeout instead.  Reduces xruns on transport
       locate events.  **When not defined:** stock behavior — signals fire
       from the RT callback.
   * - ``ALB_MIDI_SYNC_CLEAR_FIX``
     - ``engine.cpp``
     - defined
     - **When defined (default):** with MIDI clock sync, the sync signal is
       cleared up to every clock event, so an old boundary mark cannot
       linger and make a waiting recording start at once.  A stock bug
       fix.  **When not defined:** stock behavior -- cleared only up to
       boundary ticks.
   * - ``ALB_MIDI_CLOCK_DOWNBEAT_FIX``
     - ``engine.cpp``
     - defined
     - **When defined (default):** with MIDI clock sync, the first clock
       after a Start is clock 0 and carries the first boundary and the
       ``use_midi_start`` restart; only clocks mark boundaries.  A stock bug
       fix.  **When not defined:** stock behavior -- a boundary at the
       Start, and the boundaries after it a clock early.
   * - ``ALB_MIDI_SYNC_SAME_FRAME_FIX``
     - ``engine.cpp``
     - defined
     - **When defined (default):** with MIDI clock sync, an event at the
       same buffer position as the one before it no longer erases a
       boundary marked there.  A stock bug fix.  **When not defined:**
       stock behavior.
   * - ``ALB_MIDI_TEMPO_START_FIX``
     - ``engine.cpp``
     - defined
     - **When defined (default):** with MIDI clock sync, only clocks are
       timed, the first beat after a Start or Stop only sets the reference,
       and the first tempo measured fills the four-beat average.  A stock
       bug fix.  **When not defined:** stock behavior -- the tempo starts
       low after a Start, and "auto 8th" can double Eighths/Cycle.
   * - ``ALB_TEMPO_ONLY_WHEN_ROLLING``
     - ``engine.cpp``
     - defined
     - **When defined (default):** tempo is updated from JACK Transport only
       while rolling; during locate transitions the existing ``_tempo`` is
       preserved until rolling resumes, preventing non-RT-safe ``set_tempo()``
       calls from firing on every buffer during a locate.  **When not defined:**
       stock behavior — tempo updated on every cycle regardless of state.
   * - ``ALB_JACK_BEAT_TRACKING``
     - ``engine.hpp``
     - defined
     - **When defined (default):** JackSync pulses follow a beat count
       carried through tempo changes, and ``TransportInfo`` is
       value-initialized (see `JackSync Beat Tracking`_).  **When not
       defined:** stock JackSync pulse placement.
   * - ``ALB_JACK_BBT_TRACKING``
     - ``audio_driver.hpp``
     - not defined
     - **Not defined by default,** because with the masters checked so
       far it does more harm than good.  Hydrogen and Ardour publish their
       position in whole ticks without ``tick_double``.  Following that
       rounding puts the pulses a few samples off the beat (2-3 samples at
       Ardour's 1920 ticks per beat, more at Hydrogen's 48), so every
       synced take is that many samples too long or short and drifts
       against the drums.  Without following, the takes are as exact as
       on stock.  Stock Hydrogen in pattern mode publishes no moving
       position, so it is not followed either way.
       **When defined:** the beat count also follows the
       timebase master's own bar/beat/tick position, where the master
       publishes a changing one (a DAW, Hydrogen in song mode, or a patched
       Hydrogen in pattern mode), using JACK's ``tick_double`` when the
       master sets it (then exact).  A relocate, including the one after the engine
       misses cycles itself, and following after an engine restart, snap
       to the master's position.  A master whose position does not change
       (stock Hydrogen in pattern mode) is ignored: no change from not
       defined.  Stock Hydrogen in song mode publishes a wrong position
       after tempo changes made while rolling, which is then followed.
       Tested on a dummy JACK server with a patched Hydrogen 1.2.7; not
       yet tried live.  Adds the bar/beat/tick fields to
       ``TransportInfo``, and the master's position to the pulse log.
       **Needs** ``ALB_JACK_BEAT_TRACKING`` **defined too;** the build
       stops with an error otherwise.  **When not defined:** no effect.
   * - ``ALB_CYCLE_CHANGE_REANCHOR``
     - ``engine.hpp``
     - defined
     - **When defined (default):** when Eighths/Cycle changes while JACK or MIDI
       clock sync is running, the new cycles start at the old grid's
       nearest boundary (a bar line, if the old cycle was a bar), as they
       already do with Internal sync.  A Quantize change alone does not
       move them; a relocate or MIDI Start counts from the start again.
       Tested, not yet tried live.  **Needs** ``ALB_JACK_BEAT_TRACKING``.
       **When not defined:** new cycles count from transport
       position 0 (JACK) or the last MIDI Start, as in stock.
   * - ``ALB_SYNC_PULSE_LOG``
     - ``engine.hpp``
     - *(commented out)*
     - A diagnostic log for investigating JackSync timing problems, in the
       same spirit as ``SYNCWDEBUG`` above -- a maintainer's debugging aid,
       not something a general build should enable by default.  **When
       defined:** logs one line per JackSync cycle-boundary pulse (frame,
       tempo, and bar/beat fields when available), plus a line for each
       transport relocate, tempo change, loops' sync-counter reset, and
       realign (request with its reason -- manual, auto or start -- and
       its landing with the cycles JACK held the transport), and one at
       each engine start.  Every line ends with ``time=``, the local
       wall-clock time the record was made to the millisecond, so the log
       lines up with others (xruns, Hydrogen's).  The file is
       ``$HOME/.sooperlooper/logs/sl_sync_pulse.log``
       (created if needed, falling back to ``/tmp`` only if ``$HOME`` is
       unset).  RT side only pushes a POD through a lock-free
       ``RingBuffer``, same pattern as ``_sync_queue``; the actual file
       write happens on the non-RT ``mainloop()`` thread, never the RT
       callback -- so unlike ``SYNCWDEBUG`` this carries no real RT-safety
       cost even when enabled, but it still defaults off, since the
       reason to keep it off is who it's for, not what it costs.
       **When not defined (default):** none of this struct/queue/file
       exists; nothing is compiled in.

Appendix: Minor Fixes and Implementation Details
--------------------------------------------------

Smaller corrections, design notes, and implementation-level detail that
don't carry the same weight as the main narrative above -- collected here
so they don't crowd the sections a first-time reader actually needs.

Where the Changes Are in the Source
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

| **Base version:** SooperLooper 1.7.9
| **Modified files:** ``src/plugin.cc``, ``src/plugin.hpp``, ``src/engine.cpp``,
| ``src/engine.hpp``, ``src/looper.cpp``, ``src/looper.hpp``, ``src/audio_driver.hpp``,
| ``src/jack_audio_driver.hpp``, ``src/jack_audio_driver.cpp``, ``src/event.hpp``,
| ``src/command_map.cpp``, ``src/event.cpp``, ``src/control_osc.cpp``,
| ``src/control_osc.hpp``, ``src/slconsole.cpp``, ``src/sooperlooper.cpp``,
| several files in ``src/gui/``, and some test files in ``src/test_plugin``.
| **New files** (not modifications, so not listed above) are documented in
| their own sections: ``src/big_state_display/`` in `New Tool: slbigstate`_,
| ``src/beat_tracker.hpp`` and its tests in ``src/test_beat_tracker/`` in
| `JackSync Beat Tracking`_, ``tools/sllatency.py`` in `New Tool: sllatency`_,
| the build scripts (``ubuntu_compile.bash``, ``windows/``) in
| `What This Patch Adds at a Glance`_, new test files in `Test Suite`_.
| **Version:** ``1.7.9-mods.N``, set by ``BETA=-mods.N`` in ``configure.ac``
| (stock leaves ``BETA`` empty).  Configure puts it into ``version.h``'s
| ``sooperlooper_version``, so it shows in slgui's title, About box and
| splash, the engine's startup banner and ``-V``, the engine's OSC ping
| reply, and session files.  For each release, bump ``N``, rebuild (make
| reruns configure), and tag the commit ``v1.7.9-mods.N``.  The GUI, slgui,
| shows the version it was built with, not the engine's: they differ if the
| engine on ``PATH`` is from another build.
| **All new code sections** are bracketed with ``albBegin`` / ``albEnd`` markers,
| ``//------ albBegin`` / ``//------ albEnd``.  Search for ``albBegin`` to
| locate every changed block.

Late-Hit Record Start and Stop: Implementation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

"Sync active" means both conditions together: the Sync checkbox controls
whether operations wait for boundaries at all (``fSyncMode`` 1; Rel Sync
is 2, and the corrections are off there); the sync
source selection determines what signal arrives on the sync input and
therefore when ``lGlobalSamplesSinceSync`` resets.  With no source, *T*
(the samples since the last boundary) grows without bound and the window
never fires regardless of the checkbox.

**Late start.**  The press would normally go to ``STATE_TRIG_START`` and
wait for the next boundary.  Instead:

1. The loop buffer is created immediately via ``pushNewLoopChunk()``.
2. The audio since the boundary is copied ("backfilled") from the
   continuous input ring buffer into the start of the loop buffer: *T* + 1
   samples, starting with the boundary sample itself, which an on-time
   start records first (the counter *T* reads one less; see the
   glossary).  The record fade-in goes on these first samples, at the
   loop's start, as in an on-time start.
3. The record position ``dCurrPos`` is set to *T* + 1, so live recording
   continues from there, seamlessly after the backfilled audio, with the
   fade-in carried on where the backfill left it.
4. The engine enters ``STATE_RECORD`` directly rather than
   ``STATE_TRIG_START``.

**Late stop.**  The press would normally go to ``STATE_TRIG_STOP`` and wait
for the next boundary, producing a loop that is *T* samples too long and
whose tail drifts on every repeat.  Instead:

1. The loop length is trimmed by *T* + 1 samples, back to just before the
   boundary sample, where an on-time stop ends it:
   ``lLoopLength = dCurrPos − (T + 1)``.
2. The seam crossfade is made as an on-time stop makes it: the input that
   followed the boundary, already in the buffer just past the new end, is
   faded out into the loop's start, and playback carries the fade on from
   there.
3. The play position ``dCurrPos`` is set to ``lLoopLength + lOutputLatency +
   lInputLatency + T + 1`` -- the same formula as the normal
   ``STATE_TRIG_STOP`` path, plus *T* + 1 to compensate for having entered
   ``STATE_PLAY`` that many samples late in real time.
4. The engine enters ``STATE_PLAY`` directly.

After the first natural wrap, ``dCurrPos`` lands at ``lOutputLatency +
lInputLatency`` -- identical to a normal on-time loop.  No rewind or special
first-play handling is needed.

**Gating.**  All new code paths are gated by ``withinWindow`` /
``stopWithinWindow`` / ``multStopInWindow``.  These flags are false when the
press is on time, when sync is off or Rel Sync (``fSyncMode`` 0 or 2), or
when no sync pulse has arrived recently (*T* exceeds the window), and the engine then
behaves identically to the unpatched version.  Quantize mode is not a
condition.

Record Failsafe Implementation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Not a new command: a second, automatic way to reach the same
``CANCEL_RECORD_MUTE`` branch, so it inherits that command's guard table and
fade-residue fix unchanged.

Which recordings qualify: ``bRecordEnteredFromActivePlay``
(a field on ``SooperLooperI``) is set once, at the moment ``RECORD`` is
pressed, to ``(state == STATE_PLAY || state == STATE_ONESHOT)`` -- true only
when an actively playing, audible loop existed and was unmuted at that instant.

Implementation: a sample counter, ``lRecordFailsafeSamples`` (a field on
``SooperLooperI``), accumulates ``SampleCount`` once per buffer while
``state == STATE_RECORD`` **and** ``bRecordEnteredFromActivePlay`` is true,
and resets to 0 the instant state is anything else -- so it measures
unbroken time in that one state, only for a take that qualifies, and never
leaks across separate takes. A flag, ``bRecordFailsafeFired``, is true when
that counter exceeds ``g_record_failsafe_seconds * fSampleRate`` and is ORed into
the existing ``lMultiCtrl == MULTI_CANCEL_RECORD_MUTE`` branch condition in
``plugin.cc`` -- zero new state-transition logic. Deliberately **not**
gated on ``STATE_TRIG_STOP``: that state is a brief, self-resolving wait
for the next quantize boundary (at most one loop cycle), unlike
``STATE_RECORD``, which has no automatic exit at all.

The default is ``RECORD_FAILSAFE_SECONDS_DEFAULT`` = ``0.0f`` (off); any
value at or below zero disables it, matching the late-hit window's own
"0 disables" convention.

Same non-LADSPA-port mechanism as ``g_late_hit_window_ms``, for the same
reasons (see `Why Not a LADSPA Port`_ below): a plain ``extern`` global,
saved/loaded as the ``record_failsafe_seconds`` property in the
``<Globals>`` node by ``engine.cpp``'s ``save_session``/``load_session``.

Files: ``plugin.hpp`` (``lRecordFailsafeSamples`` and
``bRecordEnteredFromActivePlay`` fields), ``plugin.cc``
(``RECORD_FAILSAFE_SECONDS_DEFAULT`` / ``g_record_failsafe_seconds``
globals, the ``bRecordEnteredFromActivePlay`` set statement at the top of
``MULTI_RECORD``, the counter-update statements, the
``|| bRecordFailsafeFired`` addition), ``engine.cpp`` (``extern``
declaration, XML load/save, OSC get/set, startup banner). No new
``Event::command_t``, no ``command_map.cpp`` entry, and no pedal/MIDI
mapping -- purely internal to the engine, invisible to any external MIDI
mapping and the ``.slb`` bindings.

Mute/Unmute Late-Hit Implementation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

It covers the ``MUTE``, ``MUTE_ON`` and ``MUTE_OFF`` commands.

Unlike Record's correction, neither direction reconstructs buffer
content: ``dCurrPos`` keeps advancing every buffer while muted (the
loop's content is already sitting at the correct phase throughout), so
this is a pure branch-selection decision -- immediate vs. wait -- not a
backfill/trim operation.

Same non-LADSPA-port mechanism as the other settings globals (see `Why
Not a LADSPA Port`_ below): a plain ``extern`` global, saved/loaded as the
``mute_late_hit_ms`` property in the ``<Globals>`` node by
``engine.cpp``'s ``save_session``/``load_session``.

Files: ``plugin.cc`` (``MUTE_LATE_HIT_MS_DEFAULT``/``g_mute_late_hit_ms``
globals, the shared window check at the top of the ``MULTI_MUTE``/
``MULTI_PAUSE`` case, one added disjunct in the unmute branch and one in
the entering-mute branch), ``engine.cpp`` (``extern`` declaration, XML
load/save, OSC get/set). No new ``Event::command_t``, no
``command_map.cpp`` entry, and no pedal/MIDI remapping.

Record Late-Hit Window: Implementation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The limits are evaluated each buffer by ``effectiveLateHitWindow()`` in
``plugin.cc``, which returns the smallest in samples:
``min(g_late_hit_window_ms, min(g_late_hit_max_quant_unit_fraction, 0.5) × unit_samples)``,
where ``unit_samples`` is the Quantize unit (``lLastSyncPeriodSamples``).  The
mute/unmute window applies the same half-unit cap to ``g_mute_late_hit_ms``.  The ms cap is
additionally clamped to ``lInputBufSize − 1`` (the input history),
ensuring the window never exceeds the depth of the input
ring buffer regardless of what ``late_hit_window_ms`` is set to.  The history
is sized in ``instantiate()`` from ``g_input_history_seconds`` (default
4 s; ``--input-history``, ``sooperlooper.cpp``), rounded up to a power of two
and never below 32768.  When a late Record start or stop, a pre-roll or a
Rel Sync early start is refused for lack of history, ``noteHistoryShort()``
counts it on the instance; ``Looper::take_history_shortfall()`` reads the
count in the engine's main loop, which prints the warning outside the audio
thread.  If a key
is absent from the session file, the compile-time defaults
``LATE_HIT_WINDOW_MS`` (100 ms) and ``LATE_HIT_MAX_QUANT_UNIT_FRACTION``
(100.0) are used.

JACK MIDI Input: Implementation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The ``midi_out`` port is registered in ``engine.cpp``; it generates the
clock with a phase accumulator for sample-accurate tick placement, and
sends MIDI Start (``0xFA``) and Stop (``0xFC``).

JACK MIDI events carry an exact sample offset within the current buffer
(``jack_ev.time``). The engine uses this offset to split the processing buffer at the
event boundary, running audio up to the event position before applying the command. This
is the standard JACK buffer-splitting technique for sample-accurate event handling.

Trigger latency applies to these commands as to any other.  Placing a
command at its exact sample removes the scatter of where in the buffer it
fell, not its delay: it still reaches SooperLooper after the press, by one
period of JACK MIDI buffering plus the MIDI hardware's own delay, and that
delay is what the setting describes.  (An earlier version of this fork set
``TriggerLatency`` to 0 for JACK MIDI commands at a nonzero offset, on the
reasoning that such a command was already placed at the press.  A pedal
measured with a mic on its switch showed the command 685 samples after the
press at 256 frames, so that was removed.)  Stock reads ``TriggerLatency`` only
where overdub, multiply and insert (and replace and substitute, through
overdub) start taking input (``lFramesUntilInput = input_latency −
trigger_latency``); this fork also reads it where a Rel Sync record that
starts at the press takes its early start (see `Rel Sync Recordings`_),
and by default at every other recording edge, unsynced restart, and
window (``TRIGGER_LATENCY_ALL_EDGES``).  The setup guide's
"Trigger latency" section says what value to use.

**MIDI clock on the JACK MIDI input.**  Clock, Start and Stop messages on
``midi_in`` go through the same path as commands, into SooperLooper's MIDI
clock handling in ``generate_sync()``.  That code measures the tempo from
event timestamps, which ALSA provides and the JACK MIDI path does not.
Events created with a buffer offset now carry a timestamp of 0 (stock left
it uninitialized, ``event.cpp``), and ``generate_sync()`` times such events
from a 64-bit frame count, ``(_total_frames + offset) / sample_rate`` --
seconds, like ALSA's host-time stamps; only differences between them are
used.  ALSA events are unchanged.

The same branch (``ALB_MIDI_SYNC_CLEAR_FIX``) now clears the sync buffer up
to every clock event.  Stock cleared it only up to boundary ticks, so a
boundary mark written early in one buffer could survive into later ones
and read as a pulse in every buffer.

The three `MIDI Clock Sync Fixes`_ are in the same branch.  For the
downbeat, a Start sets ``_midi_downbeat_pending``, and the next clock
clears it instead of incrementing ``_midi_ticks``, so it is clock 0; the
``use_midi_start`` trigger moved from the Start to that clock, and the
boundary test runs only for clock events.  For the same-position case, the
count of buffer samples to clear before an event, ``doframes``, was
``fragpos - usedframes``, unsigned: for an event at or before
``usedframes`` it wrapped, ``usedframes`` moved back, and the clear at the
end of the buffer erased the boundary just marked.  Now ``doframes`` is 0
there, and a boundary marked behind ``usedframes`` does not move it.  For
the tempo, Start and Stop zero ``_prev_beatstamp`` and set
``_midi_tempo_seed``; a quarter-note clock with a zero stamp only sets it,
and the next measurement calls ``reset_avg_tempo()`` with its tempo instead
of ``avg_tempo()``.

JackSync Beat Tracking: Implementation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When ``ALB_JACK_BEAT_TRACKING`` is defined in ``engine.hpp`` (the default;
field-tested over a full live session with frequent tempo changes),
``generate_sync()`` places JackSync pulses, and
the GUI's beat indicator, from a running beat count instead of
``fmod(framepos, _tempo_frames)``:

* each rolling cycle it advances by ``nframes × bpm / (60 × SR)``, using the
  tempo JACK reports for that cycle, so a tempo change alters the rate but not
  the position;
* while stopped it does not advance, and a stop/start that resumes at the
  same frame continues where it left off;
* on a relocate it re-anchors to ``framepos × bpm / (60 × SR)``, which is where
  a master that recomputes its position from the frame puts its beat.

At constant tempo since the last relocate it gives the same pulses as the
stock formula, to within one sample.

It also changes how ``TransportInfo`` is read: the struct is
value-initialized (stock reads some fields uninitialized), the
tempo is taken from JACK only when the master publishes one, and the
backwards-locate reset of the loops' relative-sync counters uses the
tracker's record of the previous frame.

With ``ALB_CYCLE_CHANGE_REANCHOR`` (on by default), the cycle grid has an
origin, in beats, that is 0 unless Eighths/Cycle has changed the cycle
length since the last relocate: ``generate_sync()`` then calls
``reanchor_cycle()`` with the old step, which moves the origin to the old
grid's boundary nearest the cycle's start, and passes the origin to
``boundaries()`` for the cycle grid only (the beat indicator still counts
from 0).  A relocate resets it.  The MIDI clock branch does the same in
ticks, with the origin reset on Start/Continue.

The arithmetic lives in ``src/beat_tracker.hpp``; ``src/test_beat_tracker``
has its unit tests and a JACK integration test.  Running ``make check``
there builds and runs the unit tests twice, the second time with
``ALB_CYCLE_CHANGE_REANCHOR`` defined, which adds its tests.

slbigstate: Implementation
~~~~~~~~~~~~~~~~~~~~~~~~~~

**How it talks to the engine:** plain OSC, the same generic mechanism
``tempo``/``smart_eighths``/etc. already use elsewhere in this patch.
For each loop shown, it sends one ``/sl/<loop>/register_auto_update``
request for that loop's ``state`` control; the engine then pushes an
update whenever that value actually changes (not on a fixed schedule),
and each loop's registration is refreshed defensively every 20 seconds
so the display recovers on its own if the engine restarts *with the
same loop count* -- N loops means N independent registrations sharing
one process and one window, not N separate processes.

**If the loop count actually changes** -- a loop added or removed live
from within a running engine (SooperLooper's own ``/loop_add``/
``/loop_del``, e.g. from ``slgui`` itself), *or* the engine coming back
from a restart with a different count already set from its own
startup -- the *auto-detect* stack window (no ``-l``/``-L`` given, the
default) notices and rebuilds itself within a few seconds, tearing
down and rebuilding its rows to match, in either direction, without
needing to be restarted itself. Covers both cases because it uses two
mechanisms together: the engine's own config-changed push (immediate,
for a live add/remove on an engine it is already watching) plus a
periodic active re-check (catches a *new* engine instance that already
had a different count from the moment it started, which a passive push
alone cannot -- nothing "changes" for it to push if the count was
already different before anyone was watching). An explicit ``-l``/
``-L`` window deliberately does not do any of this -- you asked for a
specific loop or set, so a count change elsewhere leaves it alone; if a
loop *you explicitly chose* is itself removed, that row just freezes at
its last known state, same as a plain engine restart with the same
loop count but different content.
When no ``-l``/``-L`` is given, one extra,
one-shot exchange happens first, before any window opens: a plain
``/ping`` to ask the engine how many loops it currently has (the same
reply -- host, version, loop count -- ``slgui`` itself already reads
for its own reconnect handling), so the display knows how many rows to
build; a 2-second timeout with no reply falls back to showing loop 0
alone rather than failing to start. No connection to ``libslcore.a`` or
any of this patch's engine-side code either way -- it is an
independent client of the engine's existing OSC interface, and works
identically against a GUI-managed engine (started by ``slgui``) or a
standalone headless ``sooperlooper``.

When the first ``/ping`` gets no answer within 2 seconds, the auto-detect
window starts with loop 0 and prints a note to that effect; its periodic
re-check then picks up the real count once the engine answers.

Late-Hit Correction Robustness
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

All channels of a loop get the same sync input (``SAME_SYNC_INPUT``), so
the same code does the same thing in each of them.  Stock 1.7.9 gives the
sync source to the first channel only, and the first channel's sync output
to the others.  That is enough to start and stop on a pulse, but the output
isn't the source: with Sync off it carries the loop's own boundaries, and
the mark a take sends as it starts replaces the source's pulse there.  In
versions of this fork before the change, the other channels could therefore
play apart from the first:

- Record pressed again just after a take started: the late-hit correction
  acted on the first channel only.
- Playback sync with Sync off: the others ran input + output latency ahead.
- Sync turned off while a restart waited for the beat: the first channel
  started on the beat, the others at their own loop start.

The channels of a loop that is its own sync source (Sync To Loop 1 on
loop 1, the engine's default) all act on the command itself, as with Sync
off.  In stock 1.7.9 only the first does; the others wait for the pulse it
sends.  That can't work with edges placed on the press
(``TRIGGER_LATENCY_ALL_EDGES`` and `Free Pre-Roll`_): the pulse doesn't say
how long ago the take started, so the right channel recorded the pass after
it, and restarts were up to the latencies' difference apart.

Only the start of a take that waits for the trigger threshold, with Sync
off, depends on a channel's own input.  There the first channel's input
decides, and the others start on the same sample (``bFollowsChannel0`` and
``lThresholdStart`` in ``plugin.hpp``).

Regression tests: ``testdef_same_sync_input.py`` and
``testdef_own_sync_stereo.py``.  The wiring is in ``channel_sync.hpp``,
which the test program uses too.

A take also sends its pulse on its first sample wherever in the loop it
starts, so that loops synced to this one start with it.  Stock sends it at
loop position 0, which a take that starts early is already past.  For the
same reason a take sends one on the sample where it ends, so that a loop
waiting for that end does not record a pass more: the state that follows
sends its own only at loop position 0, and it can begin past that.  (A take
that Reverse or Scratch ends with nothing to wait for sends none, as in
stock.)

Changing the sync source resets the correction's
tracked state (``Looper::reset_late_hit_state()`` clears
``bSyncPulseReceived``, ``lGlobalSamplesSinceSync``, and
``lLastSyncPeriodSamples``), so stale period data from the old source
can't affect the first presses on the new one.  Switching a loop's Sync
off and on again resets the same fields (``SYNC_MODE_LATE_HIT_RESET_FIX``):
while Sync is off the time-since-pulse count stops, and without the reset
a press soon after Sync comes back on could be corrected from that stale
count.

``cancel_record_mute`` Implementation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The situations in the user-facing table map to engine states:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Situation
     - Engine state
   * - recording
     - ``STATE_RECORD``
   * - waiting for the beat to start a recording
     - ``STATE_TRIG_START``
   * - waiting for the beat to end a recording
     - ``STATE_TRIG_STOP``
   * - anything else
     - any other state

.. important::

   The two pending states must be distinguished, and the guard must key on
   ``STATE_TRIG_START`` rather than ``waitingForSync`` -- that flag is also
   set for deferred *mute* and *play* transitions.  A ``state ==
   STATE_RECORD`` guard alone silently does nothing in the quantized case
   the feature exists for; a loose "anything record-ish" guard destroys a
   take in the case it is supposed to tolerate.

Internally the command discards the take just captured and restores the
previous loop, muted.  That is implementation, not intent: the performer
is not undoing a mistake but choosing silence over play, on the same pedal,
in one motion.

It lives in the engine because whatever maps the pedal's MIDI cannot see
SooperLooper's state: it cannot tell a committed record from one still
pending on a boundary, or whether the loop was already muted, so a
retraction done there is unreliable.  The engine has ``state``,
``waitingForSync``, ``wasMuted`` and ``headLoopChunk``, and acts in a
single realtime dispatch.

A state-based remap in ``plugin.cc`` (the same idiom as ``MULTI_MUTE_ON``),
rewriting ``lMultiCtrl`` rather than adding a dispatch case:

- ``STATE_RECORD`` -> set ``wasMuted``, set the four mute fade deltas, remap
  to ``MULTI_UNDO``.  The existing undo body then lands in ``STATE_MUTE``.
- ``STATE_TRIG_START`` -> cancel in place (clear ``waitingForSync`` /
  ``nextState``, restore state from ``headLoopChunk``) and set
  ``lMultiCtrl = -1``.  It must **not** remap to ``MULTI_UNDO``: no chunk is
  pushed on the pending path (``pushNewLoopChunk`` lives in the late-hit
  branch only), so the undo would pop the existing take.
- anything else -> ``lMultiCtrl = -1``.

The fade deltas mirror ``transitionToNext``'s ``STATE_MUTE`` case, including
the ``*Src*`` pair.  Setting only the non-Src pair leaves stale source-loop
gains that corrupt a later ``MULTIPLY`` (``beginMultiply`` sets no fade
deltas of its own; ``beginOverdub`` does, which is why overdub is immune).

Files: ``event.hpp`` (enum appended before ``LAST_COMMAND``),
``command_map.cpp`` (one line -- OSC and ``.slb`` bindings follow
automatically), ``plugin.cc`` (``#define``, drift ``static_assert``\ s, the
remap branch).

.. warning::

   The enum **must** be appended at the end.  Elsewhere, ``plugin.cc``
   hardcodes ``MULTI_UNDO``..``MULTI_PAUSE_OFF`` as integer literals 0-23 mirroring the
   first 24 ``Event::command_t`` values; inserting inside that range shifts
   the enum but not the literals, silently remapping commands **with no
   compile error**.  Six ``static_assert``\ s now guard this.


``cancel_overdub_undo`` Implementation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The command is a remap in ``run()``, next to ``cancel_record_mute``'s.
Each command dispatch records whether it is an overdub press, and the
state it found the loop in (``lLastOverdubFrom``; any other command resets
it), so ``cancel_overdub_undo`` knows what the press just before it did.
From there:

- *A stop* (it found the loop overdubbing): a stop still waiting for the
  beat is canceled and the command becomes an ordinary ``undo``, which
  discards the running overdub; a stop that happened at once becomes an
  ordinary ``undo`` of the layer just committed.
- *A start from playing*: the new overdub layer is discarded at once
  (``discardEagerOverdubLayer()``), then an ordinary ``undo`` removes the
  layer below it, if that is not the first take.  A start still waiting
  for the beat is canceled, then the same ``undo``.
- *A start from muted*: as above, but the undo is done directly and the
  loop fades back to muted, because ``undo``'s own muted branch only holds
  the play level, which the overdub had raised.
- *A record ended into an overdub*: the overdub layer is discarded and the
  loop plays the take; if the change was still waiting for the beat, the
  record simply ends there as usual.

Discarding the new layer is instant rather than crossfaded.  It is not
heard: the overdub writes behind the play position, by the latency, so at
the play position the discarded layer and the one below it hold the same
audio.  Input writing stops at once, so the layer below -- which may later
be undone and redone -- takes none of it; and the discarded layer is
unlinked from the undo history, so ``redo`` cannot bring it back.  Tests:
``testdef_cancel_overdub_undo.py``, one per case above, each checking the
loop's audio, including after ``redo``.

Pause from Mute Fix
~~~~~~~~~~~~~~~~~~~

**A stock SooperLooper 1.7.9 bug, not introduced by this fork.**

**The bug.**  With mute-quantize on and sync active, Pause pressed while a
loop is Muted waits for the next sync boundary, as mute-quantize always
does.  At the boundary the loop ended up Playing, not Paused.  Acting at
once (mute-quantize or sync off), the same press goes to Paused, and Mute
pressed while Paused goes back to Muted; the deferred version handled only
the second of these.

**The fix.**  The missing case is added, so a deferred Pause from Muted
resolves to Paused.  The flag that records whether the loop was muted
before it changed state is also set correctly for it, so an Undo fired
while paused resumes Muted rather than Playing.  About four lines: the
first in the ``MULTI_MUTE`` / ``MULTI_PAUSE`` case's wait for sync, the
second in ``transitionToNext()``'s ``STATE_PAUSED`` case.

**Guarded by a compile-time flag.**  ``PAUSE_FROM_MUTE_FIX``
(``plugin.cc``, default ``1``).  Set it to ``0`` and rebuild to revert to
stock behavior.  Regression tests: ``testdef_pause_from_mute.py``.

Restart Position Fix
~~~~~~~~~~~~~~~~~~~~

**A stock SooperLooper 1.7.9 bug, not introduced by this fork** -- stock
1.7.9 and this fork behaved identically before the fix, measured on a
dummy JACK server.

**The bug.**  SooperLooper compensates for latency by running a loop
input + output latency (IL + OL) ahead in its buffer: after a record,
playback starts IL + OL into the loop, so what you hear lines up with
what you played.  A trigger into play -- ``trigger``, or ``mute_trigger``
from Mute, the usual way to bring a muted loop back in from the top --
started at the top of the buffer instead, with nothing added.  The loop
then played IL + OL late (1486 samples, 31 ms, at 743/743) until the
next restart.  With sync on, the restart waits for the boundary and then
starts at the top, so the loop sat 31 ms behind the drums.  The lateness
doesn't build up over several restarts, since each one sets the position
outright.

**The fix.**  Every trigger into play -- immediate, in the
relative-sync slack window just after a boundary, or after waiting for
one -- goes through one case in ``transitionToNext()``
(``STATE_TRIGGER_PLAY``).  After that case sets the start position, it now
adds IL + OL, scaled by the playback rate (so reverse subtracts), unless
the previous state was Record or TrigStop: from those, ``MULTI_TRIGGER``
already adds the offset itself, and adding it there too would double it.
A oneshot (``once``, which plays the loop once from the top and then
mutes) had the same bug and gets the same offset in its own two places:
the immediate ``MULTI_ONESHOT`` branch, which sets the position itself,
and the ``STATE_ONESHOT`` case for a synced one.  It still stops at the
end of the loop.  About twenty lines in all.

**What you hear.**  A restart skips the first IL + OL samples of the
loop's buffer.  With sync on, that is material from before the beat: a
downbeat played to the drums you hear is recorded later than that.
Without sync, about the first 15 ms of the loop's opening is cut.  It is
the same trade SooperLooper already makes after a record.

**Playback sync, the same bug in another place.**  With ``playback_sync``
on, a playing loop re-locks to a sync pulse once a pass, so it cannot
drift from the beat.  Stock sets the loop's position at the re-lock to
its sync point with no offset, so from the first re-lock on the loop
plays the input plus output latency behind the beat (measured 1486
samples at 743/743 on stock and on this fork before the fix, steady, with
no drift).  The re-lock's window was also measured around the sync point,
so with IL + OL more than half a cycle it fired at another pulse.
``PLAYBACK_SYNC_OFFSET_FIX`` (``plugin.cc``, default ``1``) puts the
target IL + OL past the sync point, scaled by the rate as above, and
measures the window around it.  Measured with it on (dummy server, 170
BPM, a 4-beat and an 8-beat loop for a minute): both loops within one
sample of the beat throughout, no drift.  Each re-lock moves the loop by
at most the sample of length rounding one pass builds up, with no
crossfade: on a steady sine, the largest step was 1.18 times the sine's
own (a click starts at about 2.5).  Regression tests:
``testdef_playback_sync_offset.py``.

A loop does not re-lock to its own pulses.  That matters where it runs
with Sync off and reads back what it sends: when it is its own sync
source (Sync To Loop 1 on Loop 1, the engine's default), and with any
source at a rate other than 1, or with stretch or pitch shift.  Before
this was excluded, such a loop lost IL + OL on every pass (1486 samples
at 743/743), or came back one trigger latency late after a take.
Regression tests: the same file, and ``testdef_own_sync_stereo.py``.

**Guarded by a compile-time flag.**  ``RESTART_POSITION_FIX``
(``plugin.cc``, default ``1``).  Set it to ``0`` and rebuild to revert to
stock behavior.  Regression tests: ``testdef_restart_position.py`` (seven
of its eleven tests fail with the flag at 0; the other four guard a
trigger or oneshot that ends a record, a oneshot still ending Muted, and
zero latency).

Late-Hit Take Length and Fades Fix
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**A bug in this fork's late-hit code, fixed.**  A late Record start or
stop now gives the same loop an on-time press would: the same length, to
the sample, and the same fades.  Before the fix:

- **One sample off.**  A late start made the loop one sample short, a
  late stop one sample long.  The sync counter reads one less than the
  samples since the boundary sample, which an on-time start records
  first and an on-time stop ends just before; the late-hit code backfilled
  and trimmed by the counter alone.  A loop one sample off drifts a sample
  per repeat against the beat, about 3 ms over a five-minute song of short
  loops.
- **Late start: a fade from silence inside the loop.**  The backfilled
  audio went in without the record fade-in, and the fade-in started where
  live recording took over, at the press: a fade from silence about 4 ms
  long (the fade length), as far into the loop as the press was late, on
  every pass.
- **Late stop: no crossfade at the seam.**  An on-time stop crossfades the
  seam: during the first moments of playback the input that follows the
  boundary is faded out into the loop's start.  After a late stop that
  fade-out started at full level as far into the loop as the press was
  late, laid over the take for about 4 ms, and the loop's start came in
  from silence instead.

**The fix**, in the two late-hit branches of ``MULTI_RECORD``
(``plugin.cc``): backfill and trim *T* + 1 samples instead of *T*; put the
record fade-in on the backfilled samples and carry it on into live
recording; and after a late stop, fade the input that followed the
boundary into the loop's start (it is already in the buffer, just past the
trimmed end), with playback carrying that fade on.  A late start is also
refused if the backfill could reach samples the current block has already
overwritten in the input ring, which only an unusually wide window could
cause.

**Not switchable**: it is a fix to this fork's own code.  Regression
tests: ``TestLateHitExact`` in ``testdef_late_hit.py``, three of whose four
tests fail on the old code.  The harness gained an option for
single-sample sync pulses (``sync_inject_single``) for them.

Multiply End Fix
~~~~~~~~~~~~~~~~

**A stock SooperLooper 1.7.9 bug, with a form of it in this fork's late
Multiply end** -- stock 1.7.9 and this fork with the fix switched off
behaved identically for the stock part, measured on a dummy JACK server.

**The bug.**  While multiplying, SooperLooper records input plus output
latency (IL + OL) behind the play position, as it does after a record (see
`Restart Position Fix`_).  A Multiply end that finishes at the end of
the new loop -- with Round on, or when the end waits for a sync boundary
-- finished when the play position got there, with recording still IL +
OL short of it.  So:

- the last IL + OL samples of the new loop (31 ms at 743/743) were never
  recorded, and the loop dropped out there on every pass, just before its
  start;
- the finish came after that sample's play position had moved on, and the
  next state played the same sample again from the loop's start, so the
  multiplied loop played one sample early;
- this fork's late Multiply end cuts the loop back to the boundary just
  passed, but restarted it from the top as well, so the loop played late by
  IL + OL plus the press's lateness: 81 ms for a press 50 ms late, at
  743/743.

An Undo carries the play position over to the loop underneath, so after
one the original take kept that timing too, early or late, until the next
restart.

**The fix.**  A Multiply end that finishes at the loop's end now keeps
multiplying, without adding a cycle, until recording reaches the end too.
Then it finishes with the play position carried on past the end, instead
of restarted, and the next state starts on the next sample.  A Multiply
started part way into the loop leaves the start of the new loop to be
filled from the original as playback passes it; playback now skips that
stretch, so the finish fills it.  A late Multiply end finishes at once,
since recording is already past the boundary, and the input that followed
the boundary is faded into the loop's start, as after a late Record stop
(see `Late-Hit Take Length and Fades Fix`_).  The finish is one small
function, ``finishRoundedMultiply()``, used by both.

**What you hear.**  No dropout at the end of a multiplied loop, and the
loop plays in time after an on-time or late Multiply end, as does the
take after an Undo.  Loop lengths are unchanged.

**Tested** on a dummy JACK server against the build with the fix switched
off: a Multiply started on the take's boundary or part way in; Round on
and off; ended by Multiply or by Overdub, on time and late; both channels
of a stereo loop; and Undo and Redo afterwards.  Not yet covered: reverse
playback, internal sync, and a Multiply ended by Record, Insert, Replace
or Substitute.

**Guarded by a compile-time flag.**  ``MULTIPLY_END_FIX`` (``plugin.cc``,
default ``1``).  Set it to ``0`` and rebuild to revert to stock behavior,
and to the old late Multiply end.  Regression tests:
``testdef_multiply_end.py`` (three of its four tests fail with the flag at
0; the fourth guards an end by Overdub).  They cover on-time ends, and a
fifth (``TestLateEndMidCycle``) a late end just after a boundary inside a
cycle, which must wait for the cycle's end.  The late end at a cycle's
start is covered by ``TestSyncPrerollMultiply`` in
``testdef_sync_preroll.py`` (with pre-roll on) and by the dummy-server
probes.

Why Not a LADSPA Port
~~~~~~~~~~~~~~~~~~~~~

Every other engine parameter travels through the LADSPA port system: ``looper.cpp``
allocates a float, calls ``connect_port()``, and ``plugin.cc`` reads it via a pointer on
``SooperLooperI``. That is the correct mechanism for a value that needs full GUI exposure
(a slider in ``slgui``) or push-on-change OSC updates.

The seven settings globals -- ``g_late_hit_window_ms``,
``g_late_hit_max_quant_unit_fraction``, ``g_record_failsafe_seconds``,
``g_mute_late_hit_ms``, ``g_sync_preroll_ms``, ``g_free_preroll_ms`` and
``g_rel_sync_preroll_ms`` -- are intentionally **not** LADSPA ports. Each is a plain
file-scope global in ``plugin.cc``, declared ``extern`` in ``engine.cpp``, written during
session load from the ``<Globals>`` node, and also reachable through the engine's generic
``/set``/``/get`` dispatch (see `OSC Control`_ earlier in this document). This still avoids
the LADSPA port descriptor table and ``slgui`` wiring. The trade-off is that it only works
in the standalone build where both translation units share an address space. When
``plugin.cc`` is loaded as a true LADSPA plugin inside a DAW, ``engine.cpp`` is absent and
the value stays at the compile-time default for the session, which is acceptable
behavior. If any of the six is ever promoted to a GUI control, the correct migration
path is to add a proper LADSPA port and remove the global.

For OSC this is a smaller step than full exposure: no ``command_map.cpp``
``add_global_control`` registration was added for any of the six, so none
appear in ``slgui``, and ``/register_auto_update`` -- which keys a
listener's registration off ``CommandMap::to_control_t()`` -- will not
target them by name.  A negative value sent to ``/set`` is ignored by the
same ``value >= 0.0f`` guard ``load_session`` applies to the session-file
keys, needed because a negative float would otherwise reach an
``(unsigned long)`` cast in ``plugin.cc``'s threshold checks.

Live-Performance Audit
~~~~~~~~~~~~~~~~~~~~~~~

A companion document, ``live_performance_review.rst``, is a
live-performance-suitability code audit of the modifications, graded by
severity, live-performance impact, and confidence, with every item's
resolution status tracked explicitly.  It was written before most of its
own findings were addressed, so it now reads as a closed-out historical
record rather than a live list of concerns -- every CRITICAL item is
either implemented or deliberately deferred with stated rationale.  It is
kept, and referenced here, because source-code comments in
``looper.cpp`` and ``plugin.cc`` cite its findings by issue number
(``C1`` fix, ``C2`` fix and so on).


Glossaries
----------

Some terminology and code variables related to the patch.

General Terminology
~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1

   * - Term
     - Description
   * - Quantize unit
     - The spacing of the boundaries the Quantize setting gives: one eighth with
       Quantize 8th, one cycle (Eighths/Cycle eighths) with Quantize Cycle.  The
       late-hit windows are limited to half of it, and the fraction setting is a
       fraction of it.
   * - sync boundary
     - The moment when the looper's sync source crosses a beat or cycle boundary.
       Sync boundaries arrive as a short pulse on the looper's internal sync bus
       (``pfSyncInput[n] > 1.5``).
   * - sync mode (per channel)
     - Controls how a channel responds to a button press. Mode 0 (sync checkbox
       off) means "act immediately on the press." Mode 1 (sync checkbox on) means
       "wait for the next sync boundary before acting." Mode 2 (Rel Sync) starts a
       record at the press and ends it a whole number of cycles later.  The
       late-hit Record start and stop and the Multiply end correction only
       activate in mode 1; Rel Sync has its own late stop (see `Rel Sync
       Recordings`_).
   * - sync source
     - The signal that generates sync boundaries. Can be JACK Transport, MIDI
       clock, an internal tempo generator, or another loop channel. With no source
       selected, no sync pulses arrive and the late-hit correction never fires.
   * - late-hit window
     - The maximum elapsed time between a sync boundary and a button press for the
       press to qualify as "late" rather than simply off-beat. Bounded by an
       absolute millisecond cap, a fraction of the Quantize unit at the current
       tempo, and half the Quantize unit; whichever is smallest applies.
   * - T
     - The sync counter at the start of the block where the button press was
       detected: the samples since the most recent sync boundary, not counting the
       boundary sample itself (the counter resets after that sample's own
       increment).  The correction undoes the displacement from the boundary
       sample on: T + 1 samples are backfilled on a late start, or trimmed on a
       late stop.
   * - backfill
     - The process of copying the most recent T + 1 samples from the continuous input
       ring buffer into the beginning of the newly created loop buffer, so that the
       loop contains audio from the sync boundary rather than from the press time.
   * - internal sync mode
     - A configuration where the looper uses its own loop playback as the sync
       source rather than an external clock. In SooperLooper's GUI this corresponds
       to selecting Loop 1 as the sync source, on loop 1. The loop's own
       commands act at once, on every channel, so there is no late-hit
       correction. See `Late-Hit Correction Robustness`_.

Constants and Globals (``plugin.cc``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Variables marked **[NEW]** were added by this patch. All others are pre-existing
SooperLooper variables whose roles are clarified here because the patch depends on them.

.. list-table::
   :header-rows: 1

   * - Name
     - Status
     - Type
     - Description
   * - ``LATE_HIT_WINDOW_MS``
     - **[NEW]**
     - ``#define float``
     - Compile-time default for the late-hit window in milliseconds. Remains defined so it
       can initialize ``g_late_hit_window_ms`` and appear in startup banners. Do not use
       directly in runtime logic — use ``g_late_hit_window_ms``.
   * - ``LATE_HIT_MAX_QUANT_UNIT_FRACTION``
     - **[NEW]**
     - ``#define float``
     - Compile-time default for the Quantize-unit fraction cap (default 100.0,
       which acts as 0.5, the half-unit cap).  Initializes
       ``g_late_hit_max_quant_unit_fraction``.
   * - ``g_late_hit_window_ms``
     - **[NEW]**
     - ``float`` (file-scope global)
     - Runtime window size in milliseconds. Initialized from ``LATE_HIT_WINDOW_MS``.
       Overwritten by ``engine.cpp`` during session load if ``late_hit_window_ms`` is
       present in the ``<Globals>`` node of the session file. Read at buffer-processing
       time via ``effectiveLateHitWindow()``. See the comment block in ``plugin.cc`` for
       the full rationale on why this is a global rather than a LADSPA port.
   * - ``g_late_hit_max_quant_unit_fraction``
     - **[NEW]**
     - ``float`` (file-scope global)
     - Fraction of the Quantize unit that defines the upper limit of the late-hit
       window. The window function, ``effectiveLateHitWindow()``, multiplies it,
       capped at 0.5, by
       ``lLastSyncPeriodSamples`` (the Quantize unit in samples). At 0.25 the
       window is capped at 25 % of the unit at any tempo.  The compile-time
       default is 100.0, which acts as 0.5.
   * - ``effectiveLateHitWindow()``
     - **[NEW]**
     - ``static inline`` function
     - Computes the window in samples as ``min(ms_cap, fraction_cap)``, where
       ``ms_cap = g_late_hit_window_ms × 0.001 × fSampleRate`` (clamped to
       ``lInputBufSize − 1``) and ``fraction_cap = min(g_late_hit_max_quant_unit_fraction,
       0.5) × lLastSyncPeriodSamples``. Returns the ms cap alone if
       ``lLastSyncPeriodSamples`` is at its uninitialized sentinel (``ULONG_MAX``).
   * - ``sl_dbg_file``
     - **[NEW]**
     - ``static FILE*``
     - Handle for the debug log file (``$HOME/.sooperlooper/logs/sl_debug.log``,
       falling back to ``/tmp/sl_debug.log``, then ``stderr``). Opened lazily
       by ``sl_dbg_open()``.  Only declared and used when ``SYNCWDEBUG`` is
       defined; absent entirely in production builds.
   * - ``SL_LOG(...)``
     - **[NEW]**
     - macro
     - When ``SYNCWDEBUG`` is defined: calls ``sl_dbg_open()`` if needed, then writes to
       ``sl_dbg_file`` with an immediate ``fflush``.  Use for non-RT messages (startup
       banners, session load).  When ``SYNCWDEBUG`` is not defined: expands to nothing —
       no file is created and no output is produced.
   * - ``SL_LOG_RT(...)``
     - **[NEW]**
     - macro
     - When ``SYNCWDEBUG`` is defined: writes to ``sl_dbg_file`` (if open) and calls
       ``fflush()`` after every write.  Used inside ``SYNCWDBG()`` in the RT callback.
       Not RT-safe: ``fprintf`` acquires a stdio lock and ``fflush`` issues a kernel
       ``write()``; causes xruns when enabled.  The ``fflush`` ensures log data survives
       a crash but is the primary xrun risk.  When ``SYNCWDEBUG`` is not defined:
       expands to nothing.
   * - ``SYNCWDEBUG``
     - **[NEW]**
     - ``#define`` (flag)
     - Master switch for ALL debug output in ``plugin.cc``.  When defined, enables
       the ``sl_loaded.txt`` sentinel, ``sl_debug.log``, startup banners, and
       per-press diagnostics, all under ``$HOME/.sooperlooper/logs/`` (falling
       back to ``/tmp``).  When not defined (default): all ``SL_LOG`` /
       ``SL_LOG_RT`` / ``SYNCWDBG`` calls expand to nothing; no files are
       written.  Commented out by default; must remain disabled in any
       performance build.
   * - ``SYNCWDBG(x)``
     - **[NEW]**
     - macro
     - Expands to ``x`` when ``SYNCWDEBUG`` is defined; expands to nothing otherwise.
       Wraps ``SL_LOG_RT()`` calls in the hot path that are only wanted during debugging.
   * - ``sl_load_probe``
     - **[NEW]**
     - ``static struct SL_LoadProbe``
     - C++ static initializer that fires when the binary is loaded (before ``main``).
       When ``SYNCWDEBUG`` is defined, writes a ``sl_loaded.txt`` sentinel
       (under ``$HOME/.sooperlooper/logs/``, falling back to ``/tmp``)
       confirming the experimental build is running.  When ``SYNCWDEBUG`` is
       not defined the constructor body is empty and no files are written.


Fields on ``SooperLooperI`` (``plugin.hpp``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``SooperLooperI`` is the per-instance state struct for the LADSPA plugin. One instance
exists per loop channel.

.. list-table::
   :header-rows: 1

   * - Name
     - Status
     - Type
     - Description
   * - ``lGlobalSamplesSinceSync``
     - **[NEW]**
     - ``unsigned long long``
     - Sample counter that increments every sample in **all** engine states while
       the loop's Sync is on, and resets to zero on each sync pulse
       (``pfSyncInput[n] > 1.5``).  Valid at button-press time regardless of which
       state the engine is in. Contrast with the pre-existing ``lSamplesSinceSync``,
       which only increments during ``STATE_RECORD`` and ``STATE_PLAY`` and is
       therefore useless at button-press time from ``STATE_OFF``.  While Sync is off
       it stops; switching Sync back on resets it (see `Late-Hit Correction
       Robustness`_).
   * - ``bSyncPulseReceived``
     - **[NEW]**
     - ``bool``
     - Set to ``true`` when the first sync pulse arrives after instantiation, after a
       sync-source change, or after Sync is switched back on. Guards against the
       startup case where ``lGlobalSamplesSinceSync`` is counting "time since engine
       start" rather than "time since last pulse." All three window conditions include
       ``&& pLS->bSyncPulseReceived``. Reset to ``false`` by ``reset_late_hit_state()``
       on a sync-source change, and when Sync is switched back on.
   * - ``lLastSyncPeriodSamples``
     - **[NEW]**
     - ``unsigned long``
     - The Quantize unit in samples (one eighth with Quantize 8th, one cycle with
       Quantize Cycle), used by ``effectiveLateHitWindow()`` and the mute window
       for the fraction and half-unit caps.  When a tempo is set it is computed
       from ``fTempo`` every buffer.  It is not simply measured between pulses because
       the sync bus also carries loop-coordination pulses (2.0, above the 1.5
       threshold) in quick bursts at state changes such as the end of a recording
       or an undo, which made the measured period tiny and shut the window.  With
       no tempo it is measured between pulses, ignoring any interval shorter than
       a 32nd note at 300 BPM. Initialized to
       ``ULONG_MAX`` (sentinel meaning "no period known yet"); reset to ``ULONG_MAX``
       by ``reset_late_hit_state()`` on a sync-source change, and when Sync is
       switched back on.
   * - ``bLateHitBypassed``
     - **[NEW]**
     - ``bool``
     - Set ``true`` on slave channels (index > 0) of a loop that is its own sync
       source, every buffer, before the loops run. It kept the late-hit correction
       off there. Those channels now run with Sync off, where no correction acts,
       so it no longer changes anything.
   * - ``lSamplesSinceSync``
     - pre-existing
     - ``unsigned long``
     - Per-instance sync phase counter. Increments only during ``STATE_RECORD`` and
       ``STATE_PLAY``. **Not used** by the late-hit code for the reason above.
   * - ``lInputBufWritePos``
     - pre-existing
     - ``unsigned long``
     - Write cursor into ``pfInputLatencyBuf``. Points to the **start** of the current
       LADSPA buffer block and is not advanced until the end of ``runSooperLooper()``. The
       backfill calculation relies on this: ``lInputBufWritePos − (T + 1)`` is the read
       position for the samples since the last sync boundary, the boundary sample first.
   * - ``lInputBufSize``
     - pre-existing
     - ``unsigned long``
     - Length of ``pfInputLatencyBuf`` in samples (stock 32768; here at least 4 s
       by default, or ``--input-history``; always a power of two). Used as the modulus
       for the wrap-around read in the backfill, and as the hard upper bound on the
       effective window in ``effectiveLateHitWindow()``.
   * - ``lInputBufMask``
     - pre-existing
     - ``unsigned long``
     - ``lInputBufSize − 1``. Used with bitwise AND to wrap indices into
       ``pfInputLatencyBuf``.
   * - ``lBufferSizeMask``
     - pre-existing
     - ``unsigned long``
     - ``lBufferSize − 1`` (power-of-two). Used with bitwise AND to wrap write indices
       into ``pSampleBuf`` during the backfill.


Fields on ``LoopChunk`` (``plugin.hpp``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``LoopChunk`` represents one recorded loop. Multiple ``LoopChunk``\\ s can be stacked on a
single channel for overdub layers.

.. list-table::
   :header-rows: 1

   * - Name
     - Status
     - Type
     - Description
   * - ``dCurrPos``
     - pre-existing
     - ``double``
     - Current read/write position within the loop buffer, in samples. In the late-stop
       path this is advanced by *T* + 1 beyond the normal ``STATE_TRIG_STOP`` value to
       compensate for entering ``STATE_PLAY`` *T* + 1 samples late in real time.
   * - ``lLoopLength``
     - pre-existing
     - ``unsigned long``
     - Length of the recorded loop in samples. In the late-stop path this is set to
       ``dCurrPos − (T + 1)`` (trimming the overrun audio) before entering ``STATE_PLAY``.
   * - ``lLoopStart``
     - pre-existing
     - ``unsigned long``
     - Absolute start offset of this loop in ``pSampleBuf``. The backfill writes to
       ``pSampleBuf[(lLoopStart + i) & lBufferSizeMask]`` for ``i`` in ``[0 .. T]``
       (*T* + 1 samples).


Buffer Variables (local to ``runSooperLooper()``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1

   * - Name
     - Status
     - Type
     - Description
   * - ``lGlobalSyncAtButtonPress``
     - **[NEW]**
     - ``unsigned long long`` (local)
     - Snapshot of ``pLS->lGlobalSamplesSinceSync`` taken **before** scanning the current
       buffer for sync pulses. This is the value used for all window tests. The snapshot
       is necessary because a sync pulse arriving mid-buffer should not retroactively
       change the phase reading for a button press that logically arrived at the buffer
       start.
   * - ``shiftSamples``
     - **[NEW]**
     - ``unsigned long`` (local)
     - Result of ``effectiveLateHitWindow(pLS, eighthPerCycle)``: the effective window in
       samples, bounded by both the ms cap and the fraction cap. Computed fresh at each
       button-press test.
   * - ``T``
     - **[NEW]**
     - ``unsigned long`` (local)
     - Alias for ``lGlobalSyncAtButtonPress`` within each late-hit block. Represents the
       number of samples that have elapsed since the last sync boundary, not counting the
       boundary sample.  The trim/backfill size is *T* + 1: backfilled on a late start,
       trimmed on a late stop.
   * - ``withinWindow``
     - **[NEW]**
     - ``bool`` (local)
     - Late-start gate: true when ``T > 0 && T ≤ shiftSamples && T + 1 + SampleCount ≤
       lInputBufSize && fSyncMode == 1 && bSyncPulseReceived && !bLateHitBypassed``.
       The third term keeps the backfill clear of the part of the input ring this
       block has already overwritten.  Quantize mode is not a condition; the
       correction fires for any external sync source.
   * - ``stopWithinWindow``
     - **[NEW]**
     - ``bool`` (local)
     - Late-stop gate: ``T > 0 && T ≤ shiftSamples && fSyncMode == 1 &&
       bSyncPulseReceived && loop ≠ NULL && !bLateHitBypassed``.
   * - ``trimmedLength``
     - **[NEW]**
     - ``unsigned long`` (local)
     - Computed loop length after trim: ``(unsigned long)dCurrPos − (T + 1)``. Protected by a
       guard requiring at least ``xfadeSamples`` of remaining content; if the guard fails,
       the code falls back to ``STATE_TRIG_STOP``.
   * - ``readPos``
     - **[NEW]**
     - ``unsigned long`` (local)
     - Start offset into ``pfInputLatencyBuf`` for the backfill read:
       ``lInputBufWritePos − (T + 1)``. The ``lInputLatency`` term that appears in the normal
       recording path is absent here: ``pfInputLatencyBuf`` stores samples written at
       physical time, and matching the sample that normal recording would have captured
       from the sync boundary works out to ``lInputBufWritePos − (T + 1)`` with no
       additional offset.  With a sync pre-roll it reads that much further back.
       Wrap-around handled for all valid values of T up to ``lInputBufSize − 1``.
   * - ``multStopInWindow``
     - **[NEW]**
     - ``bool`` (local)
     - Multiply-end gate: ``T > 0 && T ≤ shiftSamples && fSyncMode == 1 &&
       bSyncPulseReceived && lCycles ≥ 2 && boundaryIsCycleStart && !bLateHitBypassed``.
       The ``lCycles ≥ 2`` guard prevents decrementing to a zero-length loop;
       ``boundaryIsCycleStart`` requires the boundary just passed to be where the
       current cycle began, not a beat inside it (see `Known Issues and Future Work`_).
       Only active when ``LATE_HIT_MULTIPLY_CORRECTION`` is 1.
   * - ``pfInputLatencyBuf``
     - pre-existing
     - ``LADSPA_Data*``
     - The continuous input ring buffer (``lInputBufSize`` samples) written every block from ``pfInput``.
       The source for the backfill audio.
   * - ``pfSyncInput``
     - pre-existing
     - ``LADSPA_Data*``
     - Per-sample sync signal buffer. A value ``> 1.5`` in any sample position is a sync
       pulse. Scanned every block to maintain ``lGlobalSamplesSinceSync``.
   * - ``xfadeSamples``
     - pre-existing
     - ``int`` (local)
     - The loop's fade length in samples, read from the ``FadeSamples`` control each
       block.  Used for the record fades and the seam crossfade, and as the lower
       bound in the trim guard: a late stop that would leave no more than this falls
       back to ``STATE_TRIG_STOP``.



Session File Keys (``engine.cpp``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Each setting global is a floating-point property in the ``<Globals>`` node of
the ``.slsess`` session file, the same node as ``tempo`` and
``eighth_per_cycle``, under the setting's own name.  ``Engine::save_session()``
writes it and ``Engine::load_session()`` reads it; a negative value is
ignored, and a key that is absent (older session files) leaves the
compile-time default.  A value edited in the file takes effect when the
session is next loaded; OSC ``/set`` changes it at once (see `OSC Control`_).

.. list-table::
   :header-rows: 1

   * - Key
     - Default
   * - ``late_hit_window_ms``
     - 100
   * - ``late_hit_max_quant_unit_fraction``
     - 100.0 (acts as 0.5, the half-unit cap)
   * - ``record_failsafe_seconds``
     - 0 (off)
   * - ``mute_late_hit_ms``
     - 100
   * - ``sync_preroll_ms``
     - 0 (off)
   * - ``free_preroll_ms``
     - 0 (off)
   * - ``rel_sync_preroll_ms``
     - 0

The older key ``late_hit_max_8th_fraction`` had different units (a fraction
of one eighth note rather than one full cycle); it is not read, so a session
file that has only it gets the default fraction.

Known Issues and Future Work
----------------------------

-  **Smart eighths and MIDI clock (stock behavior).**  The "auto 8th"
   option, on by default, doubles Eighths/Cycle whenever the tempo is
   below 60.  In stock, the tempo measured from MIDI clock starts low for
   a few beats after every Start, so Eighths/Cycle could double there and
   stay doubled; ``ALB_MIDI_TEMPO_START_FIX`` fixes that (see `MIDI Clock
   Sync Fixes`_).  A master really playing under 60 BPM still doubles it,
   as designed; turn "auto 8th" off for that.

-  **MIDI Continue counts as a Start (stock behavior).**  A Continue
   resets the clock count to zero, so the bars are counted from wherever
   the master continued, and with ``use_midi_start`` the loops restart
   from the top, although a master continuing from where it stopped
   keeps its bars where they were.  Song Position Pointer, which a master
   sends to say where it will continue from, is ignored.

-  **Loops drift off Hydrogen after it skips a processing cycle.**  After
   a tempo change while the transport rolls, Hydrogen's beat no longer
   sits on the plain "time since start x tempo" grid, and beat tracking
   follows it there.  If Hydrogen (1.2.x, as JACK timebase master) then
   skips a cycle, it drops back to the plain grid without a JACK
   relocate, while SooperLooper stays where it was.  New loops then
   start and stop off the drums, by up to half a beat, until the next
   relocate.  A skip happens when Hydrogen's audio thread can't get its
   engine lock in time -- logged in ``hydrogen.log`` as "missed buffer";
   tempo messages, tap tempo and pattern changes all take that lock --
   or under heavy load.  **Workaround:** stop and restart the drums with
   Hydrogen's ``PLAY/STOP_TOGGLE``, which relocates to the start; loops
   recorded after that land on the beat.  Loops already recorded off
   stay off, so re-record them.  Pause doesn't relocate, and a tempo
   change doesn't realign, so neither helps.  A fix is designed but not
   built.

-  **Playback sync not yet tried live, or with tempo changes.**  Its
   lateness is fixed (see `Restart Position Fix`_), and it has been
   measured in time on a dummy server, but not yet on a real rig.  A loop
   keeps its length when the tempo changes, so after a tempo change made
   while loops play, the re-lock can move a loop by up to half a cycle
   once a pass, with no crossfade.  Expected from the code, the same on
   stock; not yet measured.

-  **Only tested on Ubuntu 24.04:** no other environments yet tested.

-  **Only tested in basic looping setups:** only basic looping and overdubs have
   been tested live.  Multi-loop setups are not yet tested (but should revert
   to stock behavior for syncing to a loop).  Live testing has used the JACK
   sync source; MIDI clock and Rel Sync are covered by the regression tests.

-  **Internal sync mode:** a loop that is its own sync source has no late-hit
   correction: its commands act at once.

-  **Multiply end:** the late-hit correction is tested on a dummy JACK server,
   together with the ``MULTIPLY_END_FIX`` fix (see `Multiply End
   Fix`_) (disable with ``LATE_HIT_MULTIPLY_CORRECTION 0`` if
   regressions appear).  On the rig, with sync boundaries every beat and a
   4-beat loop cycle, it fired after any beat: a press just after a beat
   inside a cycle took back a cycle that had not just been added, so the
   Multiply was canceled (stock gave the full length).  Now only the
   boundary where the current cycle began counts: the play position runs
   input + output latency ahead of the sync grid, so that cycle is
   T + 1 + IL + OL samples old at the press, and a boundary inside the
   cycle is at least one sync period off.

-  **Multiply start:** deferred. The frontfill machinery in ``beginMultiply()`` makes the
   position adjustment more involved; low priority since Multiply start snaps to the
   current loop's cycle boundary which is a natural and musically acceptable snap point.

-  **Insert end:** not needed — with Quantize on, Insert end waits for the next
   cycle boundary on its own (a forward wait, not a missed boundary).

-  **Insert start:** deferred for the same reason as Multiply start.


Test Suite
----------

The regression tests live in ``src/test_plugin/``.  Its ``README.rst`` covers
building and running them and describes each test file.
