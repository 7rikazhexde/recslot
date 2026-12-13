---
id: 2
title: Select the crop area by hand in the GUI
status: open
labels: [feature]
created: 2026-12-13
---

## Summary

A GUI screen to choose the crop rectangle by hand, for when automatic
detection (#1) does not give the wanted area. It replaces running
`video_crop_tool.py` (OpenCV + tkinter, in the video-tools repository) and is
built in Flet so that it matches the rest of the GUI (option B).

## Tasks

- [ ] Show a frame of the chosen video (extracted with ffmpeg)
- [ ] Move through the video: slider, previous/next frame
- [ ] Drag to select the rectangle; show `crop=W:H:X:Y`
- [ ] Fine adjustment of the edges (a magnifier or numeric fields)
- [ ] Save the result as a crop preset, or use it for the current job
- [ ] Open it from the crop section of the main window
- [ ] Tests for the non-Flet logic, README

## Notes

Coordinates are kept in the video's own pixels, whatever the display size.
