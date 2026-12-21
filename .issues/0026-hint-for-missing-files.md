---
id: 26
title: Say that a finished video was deleted or moved, and copy its name
status: done
labels: [enhancement]
created: 2026-12-20
---

## Summary

When the user deletes or moves a recorded video, the list still says "Recorded"
and only its file button disappears, without a reason. A processed video keeps
the button, which then opens the folder without the file.

## Decision

- recslot cannot tell a deleted file from a moved one, nor where it went. Both
  lead to the same hint.
- In both kinds of rows the file button disappears. Pointing at the name or the
  state shows "The video was deleted or moved. Search for it by its file name.",
  as the notification checkbox shows its hint. On the name, the full file name
  follows, because a long name is shortened in the list.
- The state and the size stay: the recording and the processing did succeed.
- The button comes back when the file does.
- A click on a name copies the file name, to search for it. This works in every
  row of the list, whatever its state. A short message confirms it.

## Tasks

- [x] Hint for recorded and processed videos
- [x] Copy a file name with a click
- [x] Tests
- [x] Documentation (en/ja)
- [x] Release it (0.6.0)
