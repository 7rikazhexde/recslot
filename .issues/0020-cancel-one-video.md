---
id: 20
title: Cancel the processing of a single video
status: done
labels: [feature]
created: 2026-12-19
---

## Summary

"Cancel processing" cancels the running video and every waiting one. There is
no way to drop one video and keep the others (left out of #16).

## Decision

- Each running or waiting video in the list has an × button. Finished videos
  show the file button in the same place.
- As with "Cancel processing", there is no confirmation, the unfinished output
  is removed, and no Discord notification is sent.
- A waiting video shows as cancelled at once. The worker passes it when its
  turn comes, so results still arrive from one thread.
- "Cancel processing" stays as it is: it cancels all of them.

## Tasks

- [x] Cancel one job in the queue, with tests
- [x] The × button in the list, with tests
- [x] Try it in the real window with ffmpeg: a waiting video, then the running
      one; the third video was completed and no unfinished file was left
- [x] Describe it in the docs
- [x] Retake the pictures and videos that show the list without the button
      (`gui-*`, `process-videos-*`, `reserve-flow-*`, and the README's `demo-*`)
