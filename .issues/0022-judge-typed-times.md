---
id: 22
title: Judge the times typed in the GUI form as times
status: done
labels: [bug, hotfix]
created: 2026-12-19
---

## Summary

Found in 0.5.0 while trying the form by hand:

- Text that is no time, such as `24:01` or `24:00900`, looked like a valid time
  of today until "Start reservation" was pressed. The same held for the start
  time and the duration.
- An end time before the start is taken as the next day, but the window did not
  say so. A mistyped end time could record for almost 24 hours unnoticed.
- The start selector changed its width with the choice, and the start time field
  pushed the form down until the last checkbox needed scrolling.
- A duration or margin with very many digits raised an `OverflowError` instead
  of showing an error.

No recording ever started with an invalid time: the start button refused it.

## Decision

- One set of rules (`schedule.py`) judges the text both while it is typed
  (`gui/timecheck.py`) and when the reservation starts.
- The result is shown in the label of the field: "(next day)", "(past)" or
  "(invalid)", the last two in red, with the reason in the tooltip. Nothing in
  the form moves.
- With "(past)" or "(invalid)" the reservation does not start.
- The beginning of a valid time (`8:0`) is no error while the cursor is in the
  field, and is one as soon as it leaves.
- `24:01` is an error, not 0:01 of the next day.
- Full-width digits and colons (`１：００`) are an error, in the window and in the
  command. Before, `１:００` with a plain colon was accepted. Changed on 2026-12-23 (issue 30):
  they are read like plain ones.
- An end time that has just passed is still taken as the next day.
- The next day is also pointed out below the start button, in blue and not as a
  warning: it may be what the user wants.
- A recording shorter than 10 seconds gets a warning below the start button, and
  can be started. The check before the start takes 3 seconds or more and 5 are
  allowed for it; 10 doubles that for slower PCs. It is not a measured value.
- When the end time passes after the start button but before the start key (a
  slow check or an answer to "already recording?"), the reservation is cancelled
  and no key is sent. Before, the stop key followed the start key at once.

## Tasks

- [x] One width for both selectors, with the fields beside them
- [x] Show the next day while typing and after the start
- [x] Judge the start time, the end time and the duration while typing
- [x] Refuse to start with a marked field, with tests
- [x] Errors instead of an `OverflowError`
- [x] Try it in the real window in both languages
- [x] Point out the next day below the start button
- [x] Warn about a recording shorter than 10 seconds
- [x] Cancel when the end time passes before the start key
- [x] Release it as a patch
- [x] Retake the docs pictures and videos that show the form
