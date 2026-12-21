---
id: 25
title: Answer /status from Discord
status: done
labels: [enhancement]
created: 2026-12-20
---

## Summary

During a long recording the user wants to check its state from a phone whenever
needed. The webhook only sends, so it cannot answer a question.

## Decision

- A Discord bot that runs inside recslot and answers `/status`. It connects from
  the PC to Discord, so no server and no open port are needed.
- Read only. Recording and video processing are started and stopped by the user
  in the GUI, never from Discord. A stop request may be considered later and is
  not part of this issue.
- The answer has the state of the reservation, whether the file grows, its size,
  the start, the planned end, the time left, the video processing and the free
  disk space. It names no file and no folder.
- Only the Discord user set in the settings gets an answer, visible to that user
  only (ephemeral).
- Discord wants a first response within 3 seconds and the check takes longer, so
  the bot defers the response and edits it afterwards.
- The bot token is a secret: kept like the webhook URL, never shown or logged.
- The `websockets` package, only in the GUI extra. The bot runs while the GUI is
  open; `recslot run` alone has no bot, as two would answer with one token.
- It asks for no events, always logs in anew instead of resuming, and waits 5 to
  300 seconds between logins, because Discord allows 1000 a day.
- Optional and off until a token is set. A failing bot must never disturb a
  recording.
- Considered instead: editing one webhook message every minute. It needs no
  bot, but the user prefers to ask when needed.

Depends on #24 for judging whether the recording goes on.

## Tasks

- [x] Choose the library or a small client of our own
- [x] Settings for the token and the user ID
- [x] `/status`
- [x] Reconnect after a lost connection or sleep
- [x] Tests
- [x] Documentation of the setup (en/ja)
- [x] Keep the token and the user ID out of the window: only a stand-in shows that one is saved
- [x] A commit check for secrets and personal data (`scripts/check_secrets.py`, also in CI)
- [x] Try it with the real Discord (connected, `/status` answered when idle)
- [x] Try `/status` during a recording (2026-12-21)
- [x] Release it (0.6.0)
