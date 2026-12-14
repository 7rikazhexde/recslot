---
id: 8
title: The GUI confirmation shows the CLI prompt "Continue? [y/N]"
status: done
labels: [bug, gui]
created: 2026-12-14
---

## Summary

When a recording may already be running, the GUI asks whether to continue.
The dialog body ends with "Continue? [y/N]": `Runner._initial_check` passes
the console prompt text to `Prompter.confirm`, and `RecslotApp._show_confirm`
shows `request.message` under its own (translated) question. The line was
there before #4 too, but it is English text in the Japanese dialog and
repeats the question the dialog already asks with its buttons.

## Tasks

- [x] Do not show the console prompt in the GUI dialog
      (`session.confirm_body`; the console keeps "Continue? [y/N]")
- [x] Test
- [x] Check the dialog text (2026-12-14, `confirm_body` from the command line:
      no "Continue? [y/N]")
