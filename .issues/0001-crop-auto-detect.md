---
id: 1
title: Detect the crop area automatically
status: in-progress
labels: [feature]
created: 2026-12-13
---

## Summary

Find the crop rectangle of a recording by itself: the area of the screen
where pixels change (a video playing in one window), as opposed to the static
desktop around it. It is checked first as an analysis script, then offered in
the GUI and before cropping.

The analysis runs in ffmpeg (frame selection, frame differences, threshold,
erosion); recslot only reads the resulting mask, so the core stays
standard-library only.

## Methods, in order

0. A crop preset, when one is chosen, is always used as it is.
1. **Three frames**: frames at 25 %, 50 % and 75 % of the recording; the area
   that differs in all three pairs (a window that opened once on the desktop
   differs in only two of them).
2. **Interval**: if (1) cannot decide, differences of nearby frames sampled
   across an interval (the whole recording by default), combined.
3. **Motion vectors**: if (2) cannot decide either, ffmpeg's
   `cropdetect=mode=mvedges` (codecs that export motion vectors only).

A result is rejected when almost nothing changed, when it covers nearly the
whole frame (something else moves too), or when it is too small.

## Tasks

- [x] `recslot/cropdetect.py`: methods 1-3 and the checks
- [x] `recslot detect-crop <video>`: print the result, the method used and
      why; write a preview image with the rectangle; `--save-preset NAME`;
      `--save-masks` to see what each method saw
- [x] Try it on a sample recording and tune the checks
- [x] `--crop auto` for `recslot run` and `recslot crop`
- [x] GUI: "自動解析" in the preset drop-down
- [x] Tests, README (including the disclaimer below)
- [ ] Check `--crop auto` and "自動解析" in the GUI on real recordings

## Notes

Tuning on the 60 s sample (2026-12-13):

- `frames` with the union of the three differences covered 99 % of the
  frame: the desktop around the video changed between frames 15 s apart
  (a window background, panels, the taskbar). It now intersects them.
- Intersected, only a moving person inside the video was left (25 % of a
  4 % area), so a result is also rejected when less than half of its area
  changed. `interval` then finds 917:516:42:311 (80 % of the area changed).
- `motion` covered 99 % of the frame on this sample.

Disclaimer: detection assumes one video window on an otherwise still
screen. It may not find the area you want; use a preset or the manual
selection (#2) then.
