---
id: 28
title: Warn when the output folder is where the recorder saves
status: done
labels: [bug]
created: 2026-12-21
---

## Summary

The output folder (`--output`) was set to `%USERPROFILE%\Videos\Desktop`, the
folder where NVIDIA App saves desktop recordings, inside the recording folder.
recslot leaves the output folder out of its search, so that moved videos are
not moved again. The new recording was therefore not found: the log said
"no new recording found; nothing moved", although `/status` had shown the file
growing. The recording stayed where NVIDIA App saved it.

## Proposal

- Before the reservation starts, warn when the output folder is the folder (or
  a parent of the folder) where the recorder saves, and say what will happen.
- After the stop, tell this case apart from "no recording was made".
- Look at how the recorder chooses its subfolder (Desktop, the name of a game).

## Tasks

- [x] Find the folder the recorder writes to
- [x] Warning in the GUI and the CLI
- [x] Tests
- [x] Documentation (en/ja)

## Resolution

No warning was needed: the output folder is no longer left out of the search.
Videos already in it are in the snapshot taken at the start, and each moved file
is added to it, so nothing is moved twice (issue 5 stays fixed). A recording
saved in the output folder stays where it is, and the log says
"already in the output folder; left in place". This also covers a subfolder the
recorder names after a game, so the recorder's folder need not be known.
