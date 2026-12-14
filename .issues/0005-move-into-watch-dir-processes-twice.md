---
id: 5
title: A recording moved into a folder inside watch_dir is moved and processed twice
status: done
labels: [bug]
created: 2026-12-14
---

## Summary

With `--output` (GUI: the move-to folder) pointing to a folder inside the
recording folder (`watch_dir`), the recording is found again after it is
moved. It is "moved" a second time onto itself, and with crop/resize two jobs
are queued for the same file and the same output name. The video is processed
twice, so after-recording processing takes about twice as long, and the
second job overwrites the output of the first.

Seen in a GUI run (1 h 4 min recording, `crop auto`, resize to 640):

```text
MOVE <watch_dir>\Desktop\rec.mp4 -> <watch_dir>\<output>\rec.mp4
MOVE <watch_dir>\<output>\rec.mp4 -> <watch_dir>\<output>\rec.mp4
CROP queued rec.mp4 -> rec_crop_resize.mp4
CROP queued rec.mp4 -> rec_crop_resize.mp4
```

The original recording is not lost: the second move puts it back in the same
place.

## Cause

- `list_videos` (`mover.py`) lists `watch_dir` recursively (`rglob`), so the
  output folder inside it is listed too.
- `_handle_new_recordings` adds only the source path to `before` after a
  move, not the destination. The moved file then shows up as a new recording
  on the next poll.
- `_try_move` renames the source to `*.recslot-moving` before choosing the
  destination name, so `unique_destination` picks the same name again and the
  file is moved onto itself.
- Both moves end up in `Runner._moved`, so `_queue_crops` queues two jobs.
  `CropPlan.job_for` picks the output name when the job is queued, so both
  jobs get the same output name; ffmpeg runs with `-y` and the second overwrites
  the first.

## Tasks

- [x] Remember the destination of every move as handled (add it to `before`)
- [x] Do not list the output folder when it is inside `watch_dir`
      (`folder_inside`; never when `watch_dir` is inside the output folder)
- [x] Queue a source for crop/resize only once (guard in the runner)
- [x] Tests: output folder inside `watch_dir`, for both the move and the
      crop queue
- [x] README: note that the output folder may be inside the recording folder
- [x] Check a real run with the output folder inside the recording folder
      (2026-12-14: one MOVE, one CROP queued, done in 1.6 s)

## Notes

- To stop a run that is processing twice: close the GUI with "今すぐ閉じる"
  (Close now), then end the `ffmpeg.exe` that is still running (Task
  Manager). ffmpeg is a child process and keeps running after the GUI exits.
  Delete the half-written `_crop_resize.mp4` and process the moved recording
  again with `recslot crop` or "動画処理を開始".
- Closing the GUI does not stop ffmpeg; making a closed GUI stop its jobs
  could be a follow-up.
