---
title: Crop and resize videos
---

`recslot crop` keeps part of a video (crop), and `recslot resize` makes it narrower while keeping
the aspect ratio (resize). They work on any video, recorded by recslot or not: a single file, or
every mp4/mov directly inside a folder.

:::note[What you need]
All systems use `ffmpeg` and `ffprobe` ([how to set up](/recslot/getting-started/installation/#ffmpeg)).

- **On Windows**: an NVIDIA GPU, and ffmpeg 5.1 or later with NVENC and CUDA.
- **On macOS**: no NVIDIA GPU is needed, as the media engine of the Mac (VideoToolbox) is used.
- **On Linux**: an NVIDIA GPU is used if there is one, else the CPU.

:::

## Examples

### Crop to a rectangle

Give the area to keep with `-c` as `width:height:left:top`. This keeps the 912×509 area 44 pixels
from the left and 314 from the top of `video.mp4`, and writes `video_crop.mp4`.

```sh
recslot crop video.mp4 -c 912:509:44:314
```

### Crop and resize in one pass

`-c` also takes the name of a preset from the configuration file, and `-w` resizes to that width
after the crop. This keeps the preset `ip`'s area, resizes it to a width of 640, and writes
`video_crop_resize.mp4`.

```sh
recslot crop video.mp4 -c ip -w 640
```

See [Presets and the resize width](#presets-and-the-resize-width) for how to register a preset.

### Detect the rectangle, then crop

`-c auto` looks for the part of the video that changes, then crops to it. This does so for `video.mp4` and
writes `video_crop.mp4`.

```sh
recslot crop video.mp4 -c auto
```

:::caution
Detection assumes one video window on an otherwise still screen. It may not find the area you
want, so check the preview image of [`recslot detect-crop`](/recslot/cli/detect-crop/).
:::

### Resize every video in a folder

With a folder as the input, every mp4/mov directly inside it is processed. This resizes the
videos in a `today` folder to a width of 640 and writes them to the `resized` folder inside it.

- **On Windows**:

  ```powershell
  recslot resize "C:\Videos\today" -w 640
  ```

- **On macOS and Linux**:

  ```sh
  recslot resize "$HOME/recordings/today" -w 640
  ```

### Choose the output

`-o` names the output file, or the output folder for a folder input. This crops `video.mp4` to the preset
`ip` and writes it to `video-ip.mp4` in a `clips` folder.

- **On Windows**:

  ```powershell
  recslot crop video.mp4 -c ip -o D:\clips\video-ip.mp4
  ```

- **On macOS and Linux**:

  ```sh
  recslot crop video.mp4 -c ip -o "$HOME/clips/video-ip.mp4"
  ```

## Options

| Option | Meaning |
| --- | --- |
| `-c`, `--crop` | (`crop` only) `W:H:X:Y` (or `crop=W:H:X:Y`), a preset name from `[crop.presets]`, or `auto` (detected in each video; see [Find the crop area](/recslot/cli/detect-crop/)) |
| `-w`, `--resize-width` | resize to this width, keeping the aspect ratio. With `crop`, optional (no resize without it); with `resize`, the default is `width` in `[resize]` |
| `-o`, `--output` | output file, or output folder for a folder input |
| `--crf` | quality, lower is better (default 23) |
| `--nvenc-preset` | NVENC preset (default `p4`). Has an effect only when an NVIDIA GPU writes the video |
| `--method` | `auto` (default), `gpu` or `legacy`; see below |
| `-y`, `--overwrite` | overwrite existing outputs |

## Where the output goes

Without `-o`, `crop` writes a file next to the input as `name_crop.mp4` (`name_crop_resize.mp4`
with `-w`) and a folder's videos to `<folder>/cropped/`; `resize` writes to
`resized/name_resize.mp4` in the input's folder (for a folder input, `<folder>/resized/`).
Existing files are not overwritten: `_2`, `_3`, ... is appended instead. The original video is
kept.

In terminals that support links, the output path shown when processing starts
[opens its folder](/recslot/cli/run/#where-the-log-goes).

## Processing methods

These are the methods of `--method`. The default, `auto`, uses `gpu`, and `legacy` if that is not possible.

| | On Windows | On macOS | On Linux |
| --- | --- | --- | --- |
| `gpu` | The NVIDIA GPU does everything | VideoToolbox decodes and encodes, the CPU crops and resizes | The NVIDIA GPU does everything |
| `legacy` | The CPU crops and resizes, the GPU does the rest | The CPU does everything | The CPU does everything |

On all systems the output keeps each frame's timestamp (`-fps_mode passthrough`): recordings have a variable
frame rate, and turning a long one into a constant rate could repeat frames up to 90000 times a second.

### On Windows

With `gpu`, decoding, cropping, resizing and encoding all run on the GPU: the NVDEC
decoder (`h264_cuvid`, `hevc_cuvid`, `av1_cuvid`, ...) crops and resizes, NVENC encodes, and the
audio is copied. NVDEC rounds the crop's left and top edges down to a multiple of 4, so recslot
moves them inward to a multiple of 4 itself (at most 3 px) and the right and bottom edges to an
even position (at most 1 px); the result never leaves the rectangle you chose.
If ffprobe cannot read the input, the codec has no GPU decoder, or the GPU run fails, `legacy`
is used: GPU decode, CPU crop/scale, NVENC, AAC 128k audio.

On a 60-second 1080p 120 fps AV1 recording `gpu` took 4.6 s against 14.5 s for
`legacy`.

### On macOS

The audio is copied. An output wider than 4096 pixels is saved as H.265.

### On Linux

`gpu` uses an NVIDIA GPU in the same way as on Windows. Without one, `gpu` fails at once, and `legacy` does the work.
The log then says `falling back to the legacy method`. To check whether the GPU can be used, see
[Use the GPU](/recslot/getting-started/installation/#use-the-gpu).

## Presets and the resize width

Crop presets and the resize width can be kept in `config.toml`:

```toml
[crop.presets]
ip = "826:462:0:665"
pd = "1255:708:2:670"

[resize]
width = 640
```

Both can also be set in the GUI's settings screen (the "Crop and resize" section).
`width` under `[crop]` (where it used to be) is still read; saving the settings screen moves it to
`[resize]`.

## Process recordings after a run

`recslot run` with `--crop`, `--resize-width`, or both, processes each new recording once the run
has finished. This records for 30 minutes from 21:00, then crops the recording to the preset `ip`
and resizes it to a width of 640.

```sh
recslot run --start 21:00 --duration 30m --crop ip --resize-width 640
```

- The output is written next to the recording as `name_crop.mp4` (crop), `name_crop_resize.mp4`
  (crop and resize) or to `resized/name_resize.mp4` beside it (resize only), after the move if
  `--output` is given.
  The original is kept.
- Processing runs in the background, one file at a time, on Windows at below-normal priority. The run itself
  ends first, so the next reservation can start while a video is still being processed.
- The CLI waits for the processing before it exits; Ctrl+C cancels it. The GUI keeps processing in
  the background and asks before closing the window while a job is running: "Close now" cancels
  the jobs, "Close when done" waits for them.
- Every 30 seconds the log shows how far a job is, for example
  `CROP [gpu] progress 6:52 / 1:04:01 (10 %, 7.99x, about 7:09 left)`. A job still slower than
  real time after a minute gets one `slow:` warning line.
- When a job finishes, the log shows it and a "Crop completed" / "Resize completed" /
  "Crop and resize completed" notification is sent (a warning if it fails).
- Cancelling ends ffmpeg and removes the unfinished output; cancelled jobs are logged, not notified.
  On Windows, ending `ffmpeg.exe` yourself (Task Manager) counts as a cancel too: the job is not retried with
  the legacy method.
- With no presets registered, `--crop PRESET` is ignored with a log line; the recording (and a
  resize, if asked for) still runs. An unknown preset name, when presets exist, is an error before
  anything starts.
- `--crop auto` detects the rectangle in each recording first. If none is found, that recording is
  not processed and a warning is logged and notified. The completion notification names the
  rectangle it used and the method that found it, as "Area: crop=917:516:42:311 (interval)" (also
  for "Process videos" with "Auto detect").
- It needs the recording folder (`watch_dir`), like `--output`.
