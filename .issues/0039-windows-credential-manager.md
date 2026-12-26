---
id: 39
title: Keep the Discord secrets out of the environment variables on Windows
status: in-progress
labels: [security]
created: 2026-12-26
---

## Summary

On Windows, the GUI saved the webhook URL and the bot token in the user's environment variables. Every
program gets a copy of them, and any list of the variables shows them.

## Decision

- **Windows**: a generic credential in the Credential Manager, kept on this computer only. No new
  dependency. A program of the same user can still read it by its name.
- **Values left by an earlier version**: still used. The GUI says so, and moves or deletes them when the
  user chooses to. Saving a new value removes the old one.
- **All systems**: a saved secret is no longer put in the environment of recslot, which ffmpeg and other
  programs it starts would get.
- An environment variable that is set still wins, and Linux keeps using it.

## Tasks

- [x] Save, read and remove with the Credential Manager
- [x] Move or delete the values left in the environment variables
- [x] Tests, one of them with the real Windows in CI
- [x] Documentation (en/ja)
- [x] Try it on a Windows PC
- [ ] New pictures of the settings screen on Windows
