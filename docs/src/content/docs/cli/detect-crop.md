---
title: Find the crop area (recslot detect-crop)
---

```powershell
recslot detect-crop video.mp4                     # show the rectangle and write a preview
recslot detect-crop video.mp4 --save-preset game  # also save it as a crop preset
```

It finds the part of the screen that changes, assuming **one video window on an otherwise still
screen**. The methods are tried in order, and the first result that looks like one video window
is used:

| Method | What it looks at |
| --- | --- |
| `frames` | Three frames at 25 %, 50 % and 75 % of the video: the pixels that differ in all three pairs. Fast |
| `interval` | Frames 0.5 s apart at eight points across the video (or `--start`/`--end`): the pixels that changed in any of them |
| `motion` | ffmpeg's `cropdetect=mode=mvedges` (motion vectors; codecs whose decoder exports them) |

A result is rejected when almost nothing changed, when it covers nearly the whole frame (something
else moves too), when it is very small, or when less than half of it changed (only part of the
video moved). The output lists each method with the reason, and the result as `crop=W:H:X:Y`.

| Option | Meaning |
| --- | --- |
| `--method` | use only this method (repeat for several) |
| `--start` / `--end` | the interval, in seconds, for `interval` and `motion` |
| `--preview PNG` / `--no-preview` | where to write a frame with the rectangle drawn in red (default `name_detect.png` next to the video) / do not write it |
| `--save-masks` | also write what each method saw as changed (white) as `name_mask_METHOD.png` |
| `--save-preset NAME` | save the result in `[crop.presets]` of `config.toml` |

The analysis runs in ffmpeg, in the background at below-normal priority. `auto` cannot be used as
a preset name.
