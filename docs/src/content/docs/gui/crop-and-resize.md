---
title: Crop and resize in the GUI
---

The "Crop and resize" group sets what is done:

- "Crop" with a preset, and/or "Resize" with a width (it starts from `width` in
  `[resize]`). The preset list ends with "Auto detect" (`auto`), which detects the rectangle in each
  video and needs no registered preset.
- "Select area" opens a frame of the video (the file in "Videos to process", or one you choose) to pick
  the rectangle by hand. A window too small for this screen is enlarged while it is open, and gets its
  old size back afterwards. A large video is scaled down to show the whole frame. It starts from the preset selected in the drop-down (cut to the video if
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
- To cancel one video only, press its **×** in the list on the right. The others go on. If the video
  is being processed, its unfinished output is removed and the next video starts.

  ![The list with one running and two waiting videos, each with an × button at its right end.](../../../assets/screenshots/queue-en.png)

## Example: keep only the video of a player's window

### On Windows

A recording of VLC playing a video also shows its menu bar and controls. Here the video area is
saved as the preset "VLC" (`1280:720:0:21`), and the video is cropped to it, then resized to a
width of 640.

"Select area" shows the preset's rectangle in red:

![The crop area dialog. The video area of VLC is in a red frame.](../../../assets/screenshots/crop-select-en.png)

You can also drag over the frame to pick the area. In the video below, the drag runs from the
top-left to the bottom-right of the video area, the magnifier on the right checks the bottom-left
corner, and the area is saved as the preset "player". The dialog closes, and the main window's
preset becomes "player".

<video controls muted playsinline preload="none" poster="/recslot/videos/select-area-en.jpg" width="1424" height="922" src="/recslot/videos/select-area-en.mp4"></video>

"Process videos" saves the result next to the original, with `_crop_resize` added to its name.
The video below runs from pressing "Process videos" until the list says "done". It uses a video of
five minutes, so that the progress can be seen.

<video controls muted playsinline preload="none" poster="/recslot/videos/process-videos-en.jpg" width="984" height="922" src="/recslot/videos/process-videos-en.mp4"></video>

On the GPU the rectangle's top-left corner moves inward to a multiple of 4 and its bottom-right
corner to an even position (see [Processing methods](/recslot/cli/crop-and-resize/#processing-methods)), so the
output here is 640×358 rather than 640×360. The same frame before and after:

**Before** (1280×794):

![The frame before processing, with the menu bar on top and the controls at the bottom.](../../../assets/screenshots/crop-before.png)

**After** (640×358):

![The frame after processing: only the video is left.](../../../assets/screenshots/crop-after.png)

### On macOS

A recording of a window also shows its title bar and the button for screen sharing that macOS puts at its
top left. Here the video area is saved as the preset "player" (`1280:720:0:64`), and the video is cropped to
it, then resized to a width of 640. On a Retina display, a recording is twice as wide and high as the window.

"Select area" shows the preset's rectangle in red:

![The crop area dialog on macOS. The video without the title bar is in a red frame.](../../../assets/screenshots/mac-crop-select-en.png)

In the video below, the drag runs from the top-left to the bottom-right of the video area, the magnifier
checks the top-left corner, and the area is saved as the preset "player".

<video controls muted playsinline preload="none" poster="/recslot/videos/mac-select-area-en.jpg" width="1440" height="854" src="/recslot/videos/mac-select-area-en.mp4"></video>

The next video runs from pressing "Process videos" until the list says "done". It uses a video of about
two and a half minutes, so that the progress can be seen.

<video controls muted playsinline preload="none" poster="/recslot/videos/mac-process-videos-en.jpg" width="1000" height="850" src="/recslot/videos/mac-process-videos-en.mp4"></video>

macOS only moves an odd edge of the rectangle inward by 1 px, to an even one. All edges are even here, so
the output is 640×360.
