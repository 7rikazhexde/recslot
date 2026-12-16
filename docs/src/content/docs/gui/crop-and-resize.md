---
title: Crop and resize in the GUI
---

The "Crop and resize" group sets what is done:

- "Crop" with a preset, and/or "Resize" with a width (it starts from `width` in
  `[resize]`). The preset list ends with "Auto detect" (`auto`), which detects the rectangle in each
  video and needs no registered preset.
- "Select area" opens a frame of the video (the file in "Videos to process", or one you choose) to pick
  the rectangle by hand. It starts from the preset selected in the drop-down (cut to the video if
  it goes outside); with "Auto detect" or no preset selected, it starts with no rectangle. Drag on the
  frame, or type W/H/X/Y in the video's own pixels. A 4x
  magnifier follows the cursor, the slider and buttons move through the video (5 s or one frame),
  and "Auto detect" fills in the detected rectangle to start from. "Save as preset" saves it under
  `[crop.presets]` and selects it; saving over an existing name asks for a second press.
- These apply to the recordings of a reservation, after it ends.
- They also apply to "Process videos": choose a video file or a folder below the checkboxes and
  press it to process existing videos right away, independent of the reservation. Jobs go to the
  same background queue, so this can run while a reservation waits or records.
- With "Notify Discord" checked, "Process videos" also notifies Discord: when the videos are
  accepted (`start`), when each one is done (`complete`) and when one fails (`warn`).
- "Cancel processing", next to it, cancels the running job and every queued one, whether they
  came from "Process videos" or from a reservation.
