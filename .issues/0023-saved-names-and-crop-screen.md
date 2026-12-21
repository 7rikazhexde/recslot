---
id: 23
title: Show the saved file names and the whole crop selection screen
status: done
labels: [bug]
created: 2026-12-19
---

## Summary

Found in 0.5.1:

- The list of videos showed the name of the original for a processed video. A
  recording processed twice showed the same name three times, while the files
  were `name.mp4`, `name_crop_resize.mp4` and `name_crop_resize_2.mp4`.
- A video processed again while its first job was still waiting got the same
  output name, so the second result replaced the first.
- The crop selection screen needs a window about 1130 pixels wide, but the
  window can be as narrow as 960. The magnifier and the numbers were cut off.

## Decision

- The list takes the name from the path the file button opens. When there is
  little room, only the part before the ending (`_crop_resize_2.mp4`) is
  shortened. The tooltip has the full path.
- A name that an unfinished job is going to write counts as taken.
- The crop selection screen has a size fixed by the video. A smaller window is
  enlarged to fit it while it is open, as far as the screen allows, cannot be
  made smaller meanwhile, and gets its old size and place back afterwards.
- The whole frame is always shown: a large or tall video is scaled down to
  800 x 520. A small one is magnified twice at most, and the screen is smaller.
- Checked with 320x180, 1280x793, 1080x1920, 5120x1440, 4K and 8K videos.

## Tasks

- [x] Names of the saved files in the list
- [x] No two unfinished jobs with the same output
- [x] The whole crop selection screen in a small window
- [x] Tests
- [x] Release it as a patch (0.5.2, pictures retaken with 0.6.0)
