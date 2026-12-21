---
id: 29
title: Choose the recorder (NVIDIA App, ffmpeg, ...) on Windows
status: open
labels: [enhancement]
created: 2026-12-21
---

## Summary

recslot works with NVIDIA App only. The GUI field for the recording folder was
removed in 0.7.0: typing a folder there did not change where NVIDIA App saves,
so the run waited for a recording that never came. Other recorders (ffmpeg,
others with a hotkey) would need that folder again, and each recorder differs in
how it starts, stops and where it saves.

## Proposal

- A drop-down chooses the recorder. NVIDIA App stays the default.
- The recording folder field comes back only for a recorder other than NVIDIA
  App. The order of choice stays: the field (or `--watch-dir`), NVIDIA App's
  setting, then `watch_dir` in `config.toml`.
- The GPU and the encoder are detected on their own, apart from the recorder,
  so the choices do not multiply.
- Scope: Windows, with and without an NVIDIA GPU. macOS (QuickTime) is a
  separate issue.

## What depends on the recorder

| Item | Now | To decide |
| --- | --- | --- |
| Start and stop | NVIDIA App's hotkey (Alt+F9) sent with SendInput | ffmpeg: recslot starts and stops the process itself |
| Recording folder | Read from NVIDIA App's setting | Read or typed, per recorder |
| Recording in progress | A file that keeps growing in the folder | ffmpeg: the process recslot started |
| Crop and resize | ffmpeg, with NVENC when there is an NVIDIA GPU | Encoders and defaults without a GPU, and with AMD or Intel GPUs |
| Installer | Setup.exe for Windows | Unchanged on Windows |

## Tasks

- [ ] Decide the recorders and how each starts, stops and saves
- [ ] Encoder detection without an NVIDIA GPU
- [ ] GUI drop-down and the folder field shown only when needed
- [ ] CLI option and `config.toml` key for the recorder
- [ ] Tests
- [ ] Documentation (en/ja)
