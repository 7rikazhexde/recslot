---
id: 12
title: Translate the error messages of value checks
status: done
labels: [feature]
created: 2026-12-16
---

## Summary

Issue #4 translated the GUI, notifications and CLI messages, but the errors raised
while checking values stayed in English: config.toml, times and durations,
hotkeys, crop values and presets, the crop/resize inputs, the state file and
the Discord webhook URL. A Japanese user typing a wrong time got an English
error inside a Japanese message.

## Tasks

- [x] Move the messages into `[error.*]` of `ja.toml` / `en.toml`
      (config, crop, detect, hotkey, notify, schedule, sender, state, and
      the shared "ffmpeg/ffprobe not found" and "cannot read")
- [x] Tests that check an English message run with `lang("en")`; one test
      checks the Japanese messages, one the English
- [x] README (both languages): errors follow the language, log lines do not
- [x] Check from the CLI in both languages (2026-12-16: crop `1:2`, time
      `25:00`, duration `soon`, hotkey `alt+`)

## Notes

- Left in English: log lines (`gpu: ...`, `ffmpeg: ...`), errors that only a
  bug can cause (an unknown method, a value config.toml cannot hold), and
  what ffmpeg, Discord or the OS say inside a message.
