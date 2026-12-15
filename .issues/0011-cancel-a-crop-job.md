---
id: 11
title: Cancel a crop/resize job, and stop it when the GUI is closed
status: done
labels: [feature]
created: 2026-12-14
---

## Summary

There is no way to cancel a running or queued crop/resize job from recslot.
The only way is to end `ffmpeg.exe` in Task Manager, which then starts the
legacy method (#10). Closing the GUI with "Close now" does not stop the
ffmpeg it started either: it keeps running as an orphan, and its output
inside the recording folder once made the next run think a recording was
running (#6, see also #5's notes).

## Tasks

- [x] GUI: "Cancel processing" next to "Process videos" cancels the running
      job and the queued ones (`CropQueue.cancel_all`); enabled while jobs
      are pending
- [x] End the ffmpeg process on cancel (ffmpeg starts no children); no
      legacy fallback
- [x] "Close now" cancels the jobs and waits for their ffmpeg before the
      window closes; the queue also cancels at interpreter exit (`atexit`)
- [x] CLI: Ctrl+C while waiting for the jobs cancels them
- [x] Log a cancelled job as cancelled; no notification
- [x] Delete the half-written output, and log it
- [x] Tests
- [x] Check the button and "Close now" in the GUI (2026-12-15: the button
      cancelled a 64 min job after 10 s and removed its output; after "Close
      now" no ffmpeg was left and no output remained)

## Result

Checked on 2026-12-15 with the 64 min recording of #7 and the real ffmpeg
(`CropQueue` from a script, two jobs queued):

- Progress after about 50 s: `[gpu] progress 6:52 / 1:04:01 (10 %, 7.99x,
  about 7:09 left)`.
- `cancel_all()` 14 s into the first job: `[gpu] cancelled after 13.8 s`,
  the unfinished output removed, the queued job reported as
  `cancelled ... (not started)`, no ffmpeg left.
- `Stop-Process` on the GPU ffmpeg after 70 s: `[gpu] ffmpeg was ended from
  outside after 70.6 s`, the output removed, no legacy run; the next queued
  job started normally.

## Notes

- ffmpeg runs with `subprocess.run` today; cancelling needs `Popen` and a
  handle the GUI can reach.
- Related: #9 (progress) makes it easier to decide to cancel.
