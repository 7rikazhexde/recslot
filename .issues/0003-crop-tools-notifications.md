---
id: 3
title: Discord notifications for crop detection and selection
status: done
labels: [feature]
created: 2026-12-13
---

## Summary

Decide which results of automatic detection (#1) and manual selection (#2)
are sent to Discord.

## Decision (2026-12-13)

No new notification kinds. Notifications matter for work that runs while
nobody watches, and that work is already covered:

- `--crop auto` after a recording, and "動画処理を開始" with "自動解析":
  a video where no rectangle is found fails alone, which already sends the
  `warn` notification with the reason; success sends the usual
  completion notification.
- `recslot detect-crop` and the "範囲を選ぶ" dialog are used in front of the
  screen and show their result there; a notification would only repeat it.

One gap: the completion notification said only "プリセット: 自動解析", so
the rectangle that was actually used could not be checked from the
notification.

## Tasks

- [x] Carry the detected rectangle and method in the crop result
- [x] Add "範囲: crop=W:H:X:Y (method)" to the completion notification,
      after recordings and for "動画処理を開始"
- [x] Tests, README
- [x] Check the notification in Discord
