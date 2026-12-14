---
id: 9
title: Show the progress of long crop/resize jobs
status: open
labels: [feature]
created: 2026-12-14
---

## Summary

A crop/resize job logs only when it is queued, started and done. For a long
recording the log is silent for minutes; before #7 was fixed, a job that
would have taken about a day looked the same as a normal one. Nothing showed
that it was stuck or far slower than expected.

## Tasks

- [ ] Read ffmpeg's progress (`-progress pipe:1` or `-stats_period`): the
      output time and the speed
- [ ] Log it at intervals (for example every 30 s or every 10 %) as
      `CROP progress 12:34 / 64:01 (19 %, 45x)`, in the CLI and the GUI
- [ ] Warn once when the speed stays far below what the method should
      manage (a sign of a problem like #7)
- [ ] Tests with a fake ffmpeg that prints progress
- [ ] README

## Notes

- The length comes from ffprobe, which the GPU method already runs.
- Keep the log short: a line per interval, not per ffmpeg status update.
