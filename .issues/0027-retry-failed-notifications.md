---
id: 27
title: Send a Discord notification again after a network failure
status: open
labels: [enhancement]
created: 2026-12-21
---

## Summary

A notification is sent once. On a weak network (a phone's hotspot just after the
PC joined it) the start notification failed with a TLS handshake timeout after
5 seconds, and was never sent again. The recording itself was fine.

## Proposal

- On a network error (no connection, timeout), wait a few seconds and send it
  again, at most twice.
- Do not send again on an answer from Discord that refuses it (a wrong webhook,
  a bad request): it would fail again.
- Keep the order: the complete notification never comes before the start one.
- Never hold up the recording or the stop hotkey for it.

## Tasks

- [ ] Retry on network errors only
- [ ] Tests
- [ ] Documentation (en/ja)
