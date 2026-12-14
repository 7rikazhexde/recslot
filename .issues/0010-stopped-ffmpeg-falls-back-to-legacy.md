---
id: 10
title: Ending the GPU ffmpeg by hand starts the legacy method on the same file
status: open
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

- [ ] Tell a killed ffmpeg from a real GPU failure (exit code, or no "error"
      in its output) and do not fall back in that case
- [ ] Log that the job was stopped, not that it failed
- [ ] Remove or keep the half-written output? (decide; at least name it in
      the log)
- [ ] Tests

## Notes

- On Windows `Stop-Process` / "End task" ends ffmpeg with exit code 1, the
  same as many real errors; the stderr text may be the better signal.
- A cancel from recslot itself (#11) can mark the job as cancelled and avoid
  guessing.
