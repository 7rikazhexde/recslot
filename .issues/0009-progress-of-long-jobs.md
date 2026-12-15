---
id: 9
title: Show the progress of long crop/resize jobs
status: done
labels: [feature]
created: 2026-12-14
---

## Summary

A crop/resize job logs only when it is queued, started and done. For a long
recording the log is silent for minutes; before #7 was fixed, a job that
would have taken about a day looked the same as a normal one. Nothing showed
that it was stuck or far slower than expected.

## Tasks

- [x] Read ffmpeg's progress (`-nostats -progress pipe:1`): `out_time_us`
      and `speed`; the length comes from ffprobe (`format=duration`)
- [x] Log it every 30 s as
      `CROP [gpu] progress 6:52 / 1:04:01 (10 %, 7.99x, about 7:09 left)`,
      in `recslot run` and the GUI (background jobs only; `recslot crop`
      shows ffmpeg's own stats line)
- [x] Warn once when a job is still slower than real time after a minute
      (`[gpu] slow: ...`, a warn line in the GUI)
- [x] Tests with a fake ffmpeg that prints progress
- [x] README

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

- The length comes from ffprobe, which the GPU method already runs.
- Keep the log short: a line per interval, not per ffmpeg status update.
