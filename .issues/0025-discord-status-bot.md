---
id: 25
title: Answer /status from Discord
status: open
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
  the start, the planned end, the time left and the free disk space. It shows no
  folder path.
- Only the Discord user set in the settings gets an answer, visible to that user
  only (ephemeral).
- Discord wants a first response within 3 seconds and the check takes longer, so
  the bot defers the response and edits it afterwards.
- The bot token is a secret: kept like the webhook URL, never shown or logged.
- Optional and off until a token is set. A failing bot must never disturb a
  recording.
- Considered instead: editing one webhook message every minute. It needs no
  bot, but the user prefers to ask when needed.

Depends on #24 for judging whether the recording goes on.

## Tasks

- [ ] Choose the library or a small client of our own
- [ ] Settings for the token and the user ID
- [ ] `/status`
- [ ] Reconnect after a lost connection or sleep
- [ ] Tests
- [ ] Documentation of the setup (en/ja)
