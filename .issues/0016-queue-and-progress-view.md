---
id: 16
title: Show the processing queue and progress in the GUI, and the log on demand
status: done
labels: [feature]
created: 2026-12-18
---

## Summary

The right-hand side of the GUI shows the recording state and one log. The log
is the only place that shows how far crop and resize have got, and it reads
like a developer's tool. It also mixes everything: recording while videos are
processed already works, but both write into the same log, so neither is easy
to follow.

Show the processing queue and its progress by default, and the log only when
the user opens it.

## Proposal

The right-hand side, from top to bottom:

1. Recording: the state and the remaining time, as now
2. Processing: the running video with a progress bar, percentage and time left,
   then the waiting videos, then the finished ones with their result
3. "Show log": closed at first; opens the log with its filter, copy and clear

For example, recording while two videos are processed:

```text
Recording                    00:24:10
21:00:00 - 21:30:00

Processing (1 running, 1 waiting)
  movie-a.mp4    [#####-----]  52 %  about 3:10 left
  movie-b.mp4    waiting
  movie-c.mp4    done          Open folder

> Show log
```

## Tasks

- [x] `CropQueue`: a snapshot of its jobs (file name, waiting / running / done /
      failed / cancelled, percentage, time left). Today it only exposes the
      number of pending jobs
- [x] `JobControl`: keep the latest progress for the GUI to read. ffmpeg reports
      it all the time, but it is only logged every 30 s
- [x] GUI: the processing list, updated by the existing 0.25 s tick. It covers
      both "Process videos" and the processing after a recording
- [x] GUI: an empty list says that nothing is being processed
- [x] Finished videos: a link to the folder, as the log has now; a failed one
      shows the reason in one line
- [x] GUI: the log behind "Show log", closed at first
- [x] While the log is closed, show warnings and errors outside it (for example
      a stop hotkey that was not sent): they must not go unnoticed
- [x] Open log: separate recording from processing, with a filter or two views
- [x] Try it at the smallest window size and in light and dark mode
- [x] Tests for the snapshot and the progress
- [x] GUI: the file being recorded, with its size, at the top of the list
- [x] GUI: at least 960 px wide, so that no label wraps and no button is cut off
- [x] Docs (both languages): the text of the GUI, log and bug report pages
- [x] Docs: retake the pictures (`gui-*`, `crop-select-*`, and a new one of the open
      log for the log page), both languages
- [x] Docs: retake the videos `process-videos-*` and `select-area-*`
- [x] Docs: retake the video `reserve-flow-*`, a real recording
- [x] With `--output`, the row of a moved recording stayed at "recording"
- [x] Finished rows: the size in brackets for a recording and a processed video,
      and a file button on both, also after `--output` moved the recording
- [x] Every recording stays in the list until it is cleared, not only the last one
- [x] The row says "saving" after the stop hotkey, and tells a recording that was
      stopped early, or could not be stopped, from a finished one
- [x] Docs: retake the pictures and videos that show finished rows (`gui-*`,
      `process-videos-*`, `reserve-flow-*`) once the look is settled

## Keep working (no regressions)

`gui/app.py` has no automated tests today; only the session and the taskbar
code do. So the safety net comes first, and the screen changes after it.

- [x] Before changing the screen: tests of the current behavior of
      `RecslotApp` with a fake page, for the items below
- [x] Change in small commits: the queue snapshot first (no visible change),
      then the processing list, then the closed log
- [x] The recording and crop logic (`runner.py`, the ffmpeg commands) is not
      changed; the new code only reads its state
- [x] After the change, each of these still works as before (tried in the real
      window where a box is ticked, otherwise covered by the window tests only):
  - [x] Reserve, count down, record, stop; the stop button; the confirmation
        when a recording may be running
  - [x] Record while videos are processed, and process after a recording
  - [x] Cancel processing: ffmpeg ends and the unfinished file is removed
  - [x] Closing the window while recording, and while processing ("Close now"
        and "Close when done")
  - [x] Log: every line is kept while it is closed; filter, copy all, clear, and
        the links to the output folder
  - [x] Log: selection over several lines with the mouse, copied with Ctrl+C with
        the line breaks (a drag that ended to the right of the text selected to the
        last line)
  - [x] Settings, select area, About, light and dark mode
  - [x] Discord notifications
- [x] Compare pictures of the window before and after, in both languages, at
      the default and the smallest size
- [x] A real recording with NVIDIA App during processing, before merging
- [x] The countdown no longer runs on to the planned stop time after "Stop"

## Decided

- The log always starts closed.
- Finished videos stay until "Clear finished" is pressed or the window closes.
- The list is as tall as its rows, up to about four; it does not fill the window.
- Canceling a single video is left for an issue of its own.

## Notes

- No progress is known while the crop area is detected automatically, or when
  ffprobe cannot read the length: show a moving bar without a percentage.
- The command line keeps its log output.
- Related: #9 (progress in the log), #11 (cancel).
