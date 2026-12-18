---
id: 18
title: Show an example video at the top of the README
status: open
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

## Tasks

- [ ] Retake the videos with the new window first (#16)
- [ ] Choose the video and the way to embed it
- [ ] Add it to `README.md` and `README.ja.md`, each in its language
- [ ] Check it on GitHub (light and dark) and on PyPI

## Notes

- Show only the recslot and player windows, never the desktop.
