---
id: 11
title: Cancel a crop/resize job, and stop it when the GUI is closed
status: open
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

- [ ] GUI: a button to cancel the running job (and the queued ones)
- [ ] End the ffmpeg process tree on cancel; do not fall back to legacy
- [ ] "Close now" stops recslot's ffmpeg processes before exiting
- [ ] CLI: Ctrl+C stops the ffmpeg it started
- [ ] Log and notify a cancelled job as cancelled
- [ ] Decide what to do with the half-written output (delete it, or keep it
      and say so)
- [ ] Tests

## Notes

- ffmpeg runs with `subprocess.run` today; cancelling needs `Popen` and a
  handle the GUI can reach.
- Related: #9 (progress) makes it easier to decide to cancel.
