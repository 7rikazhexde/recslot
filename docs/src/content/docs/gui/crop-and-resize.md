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
  picture to draw a rectangle and [adjust it](#adjust-the-rectangle), or type W/H/X/Y in the video's
  own pixels. A 4x magnifier follows the cursor or the edge that you move, the slider and buttons move through the video (5 s or one frame),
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

## Adjust the rectangle

Once there is a rectangle, it can be corrected without drawing it again:

| Action | Result |
| --- | --- |
| Drag an edge | Only that edge moves |
| Drag a corner | The two edges at it move |
| Drag inside the rectangle | The whole rectangle moves and keeps its size |
| Drag outside the rectangle | A new rectangle is drawn |
| Arrow keys | What you clicked or dragged last, an edge, a corner or the whole rectangle, moves by 1 px |

- The mouse pointer shows what a drag will do, and the edges that the arrow keys move are yellow.
- Hold Ctrl (⌘ on macOS) to only adjust: a drag outside the rectangle then moves the nearest edge
  or corner instead of drawing a new one.
- A click does not change the rectangle.
- A rectangle as large as the video cannot be moved, so a drag inside it draws a new one.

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
top left. Here the video area is saved as the preset "player" (`1248:702:16:64`), and the video is cropped to
it, then resized to a width of 640. On a Retina display, a recording is twice as wide and high as the window.

#### Why the corners are black

The four corners of a recorded window are black. This is how macOS works, not a fault of recslot:

- A recording is a rectangle.
- Windows on macOS have rounded corners.
- There is nothing to record in the gaps outside the corners, so they are black.

Cropping keeps everything inside the frame. A black corner inside it is still there in the processed video.

- **The video reaches the edge of the window** (such as in a video player): draw the frame a little inside,
  so that no black corner is in it. Save that area as a preset, and crop with it.
- **The video does not touch the corners of the window** (such as a video in a web page): the frame can
  follow the edges of the video.

The sample here reaches the bottom of its window, so the frame is 16 px inside on the left and right, and
18 px at the bottom.

#### Choose the area and process

"Select area" shows the preset's rectangle in red:

![The crop area dialog on macOS. The red frame is a little inside the video, without the black corners.](../../../assets/screenshots/mac-crop-select-en.png)

In the video below, the drag runs a little inside the video, the magnifier checks that the black corner is
outside the frame, and the area is saved as the preset "player".

<video controls muted playsinline preload="none" poster="/recslot/videos/mac-select-area-en.jpg" width="1440" height="858" src="/recslot/videos/mac-select-area-en.mp4"></video>

The next video runs from pressing "Process videos" until the list says "done". It uses a video of about
two and a half minutes, so that the progress can be seen.

<video controls muted playsinline preload="none" poster="/recslot/videos/mac-process-videos-en.jpg" width="1000" height="850" src="/recslot/videos/mac-process-videos-en.mp4"></video>

macOS only moves an odd edge of the rectangle inward by 1 px, to an even one. All edges are even here, so
the output is 640×360.
