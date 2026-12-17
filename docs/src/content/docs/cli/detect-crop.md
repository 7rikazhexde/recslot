---
title: Find the crop area (recslot detect-crop)
---

`recslot detect-crop` finds the part of a recording's screen that changes, and shows it as a crop
rectangle (`crop=W:H:X:Y`).

:::caution[What detection assumes]
It assumes one video window on an otherwise still screen. It may not find the area you want, or
may find a different one. Check the preview image, and register a preset by hand when it does not
fit (see [Crop and resize in the GUI](/recslot/gui/crop-and-resize/)).
:::

## Examples

### Find the rectangle

This finds the rectangle in `video.mp4` and shows it. It also writes a preview with the rectangle
drawn in red to `video_detect.png` next to the video.

```powershell
recslot detect-crop video.mp4
```

### Save the result as a preset

`--save-preset` saves the rectangle in `[crop.presets]` of the configuration file. This saves it
as `game`.

```powershell
recslot detect-crop video.mp4 --save-preset game
```

The preset then works in `recslot crop video.mp4 -c game` and `recslot run --crop game`.

### Look at one part with one method

When the video moves only in part of the recording, give that part with `--start` and `--end`
(seconds). This looks at 60 s to 120 s with the `interval` method only.

```powershell
recslot detect-crop video.mp4 --method interval --start 60 --end 120
```

## Methods

The methods are tried in order, and the first result that looks like one video window is used:

| Method | What it looks at |
| --- | --- |
| `frames` | Three frames at 25 %, 50 % and 75 % of the video: the pixels that differ in all three pairs. Fast |
| `interval` | Frames 0.5 s apart at eight points across the video (or `--start`/`--end`): the pixels that changed in any of them |
| `motion` | ffmpeg's `cropdetect=mode=mvedges` (motion vectors; codecs whose decoder exports them) |

A result is rejected when almost nothing changed, when it covers nearly the whole frame (something
else moves too), when it is very small, or when less than half of it changed (only part of the
video moved). The output lists each method with the reason, and the result as `crop=W:H:X:Y`.

## Options

| Option | Meaning |
| --- | --- |
| `--method` | use only this method (repeat for several) |
| `--start` / `--end` | the interval, in seconds, for `interval` and `motion` |
| `--preview PNG` / `--no-preview` | where to write a frame with the rectangle drawn in red (default `name_detect.png` next to the video) / do not write it |
| `--save-masks` | also write what each method saw as changed (white) as `name_mask_METHOD.png` |
| `--save-preset NAME` | save the result in `[crop.presets]` of `config.toml` |

The analysis runs in ffmpeg, in the background at below-normal priority. `auto` cannot be used as
a preset name. The preview images (`name_detect.png`, `name_mask_METHOD.png`) can be deleted once
you have checked them.
