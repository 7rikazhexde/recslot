---
id: 27
title: Send a Discord notification again after a network failure
status: done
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

- [x] Retry on network errors only
- [x] Tests
- [x] Documentation (en/ja)

## Resolution

A network error (OSError, which includes timeouts) is retried after 2 and 5
seconds. HTTP answers are not, except one wait after 429 as before. The runner
waits up to 30 seconds (was 10) for queued notifications at the end. A request
that timed out after Discord received it may arrive twice.
