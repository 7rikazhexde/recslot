---
id: 36
title: Warn when the disk is too small for the recording
status: open
labels: [feature]
created: 2026-12-25
---

## Summary

A reservation starts however little space is left. Only `/status` on Discord shows the free space. A
recording of 8 hours takes about 100 GB (measured on a Mac, issue 30), and with ffmpeg on Windows it
needs that twice, because the picture and the sound are copied into a new MP4 at the end.

## Decision

- **When reserving**: compare the free space in the recording folder with an estimate of 28 Mbit/s, the
  rate measured in issue 30, and warn in the log, the GUI and on Discord (`warn`).
- **While recording**: from a minute after the start, every 30 seconds, estimate the rest from the size of
  the recording so far. Warn once, on Discord also for those who chose only `start` or `complete`.
- With ffmpeg the copy at the end is included. 1 GB is kept as a reserve.
- It is only an estimate, so nothing is cancelled or stopped.
- Not included: crop and resize, and an output folder on another drive.

## Tasks

- [x] The estimate (`recslot.space`) and both warnings
- [x] Tests
- [x] Documentation (en/ja)
- [x] Try it on Windows with ffmpeg
- [ ] Try it on Windows while NVIDIA App records
- [ ] Compare the estimate with a recording of an hour or more on Windows

## Tried on Windows (2026-12-25)

With a made-up amount of free space:

- **Before the start**: 30 minutes need 6.9 GB with NVIDIA App (dry run) and 12.7 GB with ffmpeg.
- **While recording with ffmpeg**: one warning after 60 s, and the file was saved in full (120.0 s).

Size with ffmpeg, without sound, of made-up pages at about 60 pictures a second:

| Page | Rate | An hour |
| --- | --- | --- |
| 1784 x 972, all of it moving | 14.6 Mbit/s | 6.6 GB |
| 1264 x 752, moving shapes | 3.7 Mbit/s | 1.7 GB |

Both are below the estimate. It stays as it is until a real video is measured.
