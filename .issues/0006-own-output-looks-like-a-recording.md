---
id: 6
title: A crop output being written inside watch_dir looks like a running recording
status: done
labels: [bug]
created: 2026-12-14
---

## Summary

The check before the start hotkey (`detect_recording`) treats any growing
video in the recording folder as a running recording. A crop/resize output
that recslot itself is writing there (next to the recording, or in an
`--output` folder inside the recording folder) is such a file. A reservation
started while the previous recording is still being processed therefore
warns "A recording may already be in progress" and, unless confirmed, is
cancelled.

Seen on 2026-12-14: an ffmpeg left from an earlier run (its GUI had been
closed) was still writing `<output>\rec_crop_resize.mp4` inside the
recording folder; the next GUI run got `DETECT recording_likely` and the
confirmation dialog. After ending that ffmpeg, the run started normally.

## Tasks

- [x] Leave recslot's own outputs out of `detect_recording` (and the
      after-stop check): names ending in `_crop`, `_resize` or `_crop_resize`
      (with the `_2`, `_3`, ... of `unique_path`), and the `cropped` /
      `resized` folders (`detect.is_recslot_output`)
- [x] The same in the mover, so an output started meanwhile is never taken
      for a new recording
- [x] Not needed: leaving out the whole `--output` folder in the check. Only
      finished recordings are moved there; its growing files are outputs.
- [x] Tests
- [x] README: the check ignores recslot's own outputs
- [x] Check a run started while an earlier recording is being processed
      (2026-12-14: `DETECT not_detected` while a 64 min recording was being
      processed; no confirmation dialog)

## Notes

- Name-based skipping also covers an ffmpeg left running by a closed GUI,
  which the running process cannot know about.
- Related follow-up: closing the GUI with "Close now" does not stop the
  ffmpeg it started (#11).
