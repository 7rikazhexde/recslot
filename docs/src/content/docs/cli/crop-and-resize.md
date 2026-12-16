---
title: Crop and resize videos
---

```powershell
recslot crop video.mp4 -c 912:509:44:314          # crop only
recslot crop video.mp4 -c ip -w 640               # crop and resize in one pass
recslot crop video.mp4 -c auto                    # detect the rectangle, then crop
recslot resize "C:\Videos\today" -w 640           # resize only
```

These work on any video, recorded by recslot or not: a single file, or every mp4/mov directly
inside a folder. They use ffmpeg on an NVIDIA GPU; `ffmpeg` (5.1 or later) and `ffprobe` with
NVENC/CUDA support must be on `PATH`.
The output keeps each frame's timestamp (`-fps_mode passthrough`): recordings have a variable frame
rate, and turning a long one into a constant rate could repeat frames up to 90000 times a second.

| Option | Meaning |
| --- | --- |
| `-c`, `--crop` | (`crop` only) `W:H:X:Y` (or `crop=W:H:X:Y`), a preset name from `[crop.presets]`, or `auto` (detected in each video; see [Find the crop area](/recslot/cli/detect-crop/)) |
| `-w`, `--resize-width` | resize to this width, keeping the aspect ratio. With `crop`, optional (no resize without it); with `resize`, the default is `width` in `[resize]` |
| `-o`, `--output` | output file, or output folder for a folder input |
| `--crf` / `--nvenc-preset` | NVENC quality (default 23) / preset (default `p4`) |
| `--method` | `auto` (default), `gpu` or `legacy`; see below |
| `-y`, `--overwrite` | overwrite existing outputs |

Without `-o`, `crop` writes a file next to the input as `name_crop.mp4` (`name_crop_resize.mp4`
with `-w`) and a folder's videos to
`<folder>\cropped\`; `resize` writes to `resized\name_resize.mp4` in the input's folder (for a
folder input, `<folder>\resized\`). Existing files are not overwritten: `_2`, `_3`, ... is
appended instead.

By default (`auto`) decoding, cropping, resizing and encoding all run on the GPU: the NVDEC
decoder (`h264_cuvid`, `hevc_cuvid`, `av1_cuvid`, ...) crops and resizes, NVENC encodes, and the
audio is copied. NVDEC rounds the crop's left and top edges down to a multiple of 4, so recslot
moves them inward to a multiple of 4 itself (at most 3 px) and the right and bottom edges to an
even position (at most 1 px); the result never leaves the rectangle you chose.
If ffprobe cannot read the input, the codec has no GPU decoder, or the GPU run fails, the legacy
method is used: GPU decode, CPU crop/scale, NVENC, AAC 128k audio.

On a 60-second 1080p 120 fps AV1 recording the GPU method took 4.6 s against 14.5 s for the
legacy method.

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

`recslot run --crop ip`, `--resize-width 640`, or both, process each new recording once the run
has finished:

- The output is written next to the recording as `name_crop.mp4` (crop), `name_crop_resize.mp4`
  (crop and resize) or to `resized\name_resize.mp4` beside it (resize only), after the move if
  `--output` is given.
  The original is kept.
- Processing runs in the background at below-normal priority, one file at a time. The run itself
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
  Ending `ffmpeg.exe` yourself (Task Manager) counts as a cancel too: the job is not retried with
  the legacy method.
- With no presets registered, `--crop PRESET` is ignored with a log line; the recording (and a
  resize, if asked for) still runs. An unknown preset name, when presets exist, is an error before
  anything starts.
- `--crop auto` detects the rectangle in each recording first. If none is found, that recording is
  not processed and a warning is logged and notified. The completion notification names the
  rectangle it used and the method that found it, as "Area: crop=917:516:42:311 (interval)" (also
  for "Process videos" with "Auto detect").
- It needs the recording folder (`watch_dir`), like `--output`.
