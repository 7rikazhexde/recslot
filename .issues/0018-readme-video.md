---
id: 18
title: Show an example video at the top of the README
status: in-progress
labels: [docs]
created: 2026-12-19
---

## Summary

The README explains recslot in words only. A short video near the top would
show at a glance what it does: a reservation, the recording, and the cropped
result.

## To decide

- Which video: the reservation (`reserve-flow`, the whole flow, 46 s) or a
  shorter cut of it. Processing only (`process-videos`) is shorter, but does not
  show the recording
- How to embed it, in both READMEs:
  - An animated GIF or WebP in the repository: plays by itself, but the file is
    larger and the colors are poorer
  - A still picture that links to the video in the documentation: small, one
    click away
  - A video uploaded to GitHub: has a player, but the file lives outside the
    repository. Check how it looks on PyPI, which shows the same README

## Decision (proposed, to be confirmed)

An 18 s cut of `reserve-flow` as an animated WebP (960 px wide, 8 frames per
second, quality 90, about 0.8 MB) in `docs/assets/img`, linked to the GUI page.
Compared with the same cut as:

- GIF: 4.4 MB, and the red recording mark turned gray
- WebP at quality 60 or 80: 0.3 to 0.5 MB, but blocks show in the background

## Tasks

- [x] Retake the videos with the new window first (#16)
- [x] Choose the video and the way to embed it
- [x] Add it to `README.md` and `README.ja.md`, each in its language
- [ ] Check it on GitHub (light and dark) and on PyPI

## Notes

- Show only the recslot and player windows, never the desktop.
