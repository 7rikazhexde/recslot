---
id: 10
title: Ending the GPU ffmpeg by hand starts the legacy method on the same file
status: done
labels: [bug]
created: 2026-12-14
---

## Summary

With the `auto` method, `CropRunner._run_methods` treats any failed GPU run
as a reason to fall back to the legacy method. Ending the GPU `ffmpeg.exe`
by hand (Task Manager or `Stop-Process`) is such a failure, so the same file
is processed again with the legacy command, and the job does not stop.

Seen on 2026-12-14 while investigating #7: after the GPU ffmpeg was ended,
a legacy ffmpeg started on the same recording and kept writing the same
output file. It had to be ended as well before the half-written output could
be deleted.

## Tasks

- [x] Tell a killed ffmpeg from a real GPU failure and do not fall back:
      exit code 1 or 0xFFFFFFFF with no error output of its own
      (`JobControl.finish`); a crash code or an error message still falls
      back
- [x] Log that the job was stopped, not that it failed; no warning
      notification
- [x] Remove the half-written output (an MP4 without its index cannot be
      played) and say so in the log
- [x] Tests
- [x] Not changed, on purpose: `recslot crop` in the foreground. Its ffmpeg
      writes to the console, so there is no captured output to tell an
      ended ffmpeg from a failed one. Ctrl+C there already stops both
      recslot and ffmpeg without a fallback.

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

- On Windows `Stop-Process` / "End task" ends ffmpeg with exit code 1, the
  same as many real errors; the stderr text may be the better signal.
- A cancel from recslot itself (#11) can mark the job as cancelled and avoid
  guessing.
