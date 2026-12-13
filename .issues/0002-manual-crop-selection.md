---
id: 2
title: Select the crop area by hand in the GUI
status: done
labels: [feature]
created: 2026-12-13
---

## Summary

A GUI screen to choose the crop rectangle by hand, for when automatic
detection (#1) does not give the wanted area. It replaces running
`video_crop_tool.py` (OpenCV + tkinter, in the video-tools repository) and is
built in Flet so that it matches the rest of the GUI (option B).

## Tasks

- [x] Show a frame of the chosen video (extracted with ffmpeg)
- [x] Move through the video: slider, 5 s and one-frame steps
- [x] Drag to select the rectangle; show `crop=W:H:X:Y`
- [x] Fine adjustment: a 4x magnifier at the cursor and W/H/X/Y fields
- [x] Start from the automatic detection (#1) with a button
- [x] Save the result as a crop preset and select it
- [x] Open it from the crop section of the main window ("範囲を選ぶ")
- [x] Tests for the non-Flet logic, README
- [x] Check it in the GUI

## Notes

Coordinates are kept in the video's own pixels, whatever the display size.
