---
id: 7
title: Processing a 64 min recording took about 2 hours
status: done
labels: [bug]
created: 2026-12-14
---

## Summary

After a 1 h 4 min recording (2026-12-14), `crop auto` + resize to 640 ran for
about 1 h 50 min without finishing. Processing the same recording again later
(preset `m1`, alone in the queue) was just as slow. Short recordings (10 s) were
done in about 1 s. The recording itself was fine.

## Cause

The recording has a variable frame rate, and its reported frame rate is its
time base:

| | 10 s recording | 64 min recording |
| --- | --- | --- |
| codec | AV1 1920x1080 | AV1 1920x1080 |
| `r_frame_rate` | `120/1` | `90000/1` |
| `avg_frame_rate` | about 120 | about 120 |
| frames | 1170 | 461000 |

ffmpeg writes MP4 at a constant frame rate taken from `r_frame_rate` unless
told otherwise, so for the long recording it repeated frames up to
90000 per second: 3841 s x 90000 = about 345 million frames instead of
461 000. Seen while it ran (`nvidia-smi`): one NVENC session encoding
640x360 at about 4000 fps, the encoder at 98 %, the decoder at 0 %. At that
speed the job would take about a day. The short recordings report
`120/1`, so they were not affected.

Checked by encoding 0.5 s of the long recording with the same options:

| options | time | frames written | `r_frame_rate` of the output |
| --- | --- | --- | --- |
| as before | 13.6 s | 44 820 | `90000/1` |
| `-fps_mode passthrough` | 0.4 s | 56 | variable (about 120) |

Not the cause: AV1 decoding, the below-normal priority, or the legacy method
(the GPU method was used). The double processing of #5 doubled the time on
top of this.

## Tasks

- [x] Find the cause (above)
- [x] Keep the frame timestamps: `-fps_mode passthrough` in both the GPU and
      the legacy command
- [x] Test that both commands have it
- [x] README: ffmpeg 5.1 or later (`-fps_mode`), and why the timestamps are kept
- [x] Process the 64 min recording again and time it (2026-12-14, GUI
      "Process videos", GPU method): about 4 min 40 s; NVDEC 99 %, NVENC about
      40 %. The output has the same 461 000 frames and the same length
      (3841.7 s) as the recording, and the audio is intact.

## Follow-ups

- Log progress for long jobs so a stuck or slow job is visible.

## Notes

- Ending the GPU ffmpeg by hand counts as a failed GPU run, so the `auto`
  method starts the legacy command on the same file (seen on 2026-12-14: a
  legacy ffmpeg started right after the GPU one was ended, with the same
  frame repetition). A job stopped on purpose should not fall back; and
  there is no way to cancel a job from the GUI. Follow-up issue.
