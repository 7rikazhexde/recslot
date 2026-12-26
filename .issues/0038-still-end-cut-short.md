---
id: 38
title: A recording that ends with a still picture can be too short
status: done
labels: [bug]
created: 2026-12-25
---

## Summary

A recording with ffmpeg on Windows lost its end when the picture stood still at the stop and the
window changed while ffmpeg was ending (up to 1.5 s). A recording of 2 min 30 s was saved with 19 s.
0.9.0 has this too; fixed in 0.10.0. Only the still part at the end is lost; the pictures before it
are kept.

## Tasks

- [x] Hold the last picture from before the stop, not the last one that came
- [x] Test it
- [x] Try it on Windows, without and with sound

## Notes

- Windows gives a picture only when something changed, so `FfmpegRecorder._join` lets the last one
  stay until the end. A picture that came after the stop was taken for the last one. It is cut off
  by `-t`, and nothing held the one before it.
- To see it: let a window stand still, stop the recording, and change the size of the window by
  2 px 0.4 s later.
- Tried by Claude on a Windows PC, 2026-12-25: recordings of 25 s were saved with 25.0 s, also when
  the window changed after the stop (6.1 s before the fix). With sound, both are 25.0 s long.
