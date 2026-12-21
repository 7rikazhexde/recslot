---
id: 28
title: Warn when the output folder is where the recorder saves
status: open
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

- [ ] Find the folder the recorder writes to
- [ ] Warning in the GUI and the CLI
- [ ] Tests
- [ ] Documentation (en/ja)
