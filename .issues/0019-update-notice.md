---
id: 19
title: Show in the GUI when a newer version is available
status: in-progress
labels: [feature]
created: 2026-12-19
---

## Summary

The GUI does not tell when a newer version has been released, so users have to
look at the releases page themselves.

## Decision

- Check once, when the window opens, on a background thread.
- Show an "Update available" link, the leftmost of the buttons at the top right,
  only if there is a newer version. It opens the release page of that version.
- Nothing is downloaded or installed: the Setup.exe and the uv installation are
  updated in different ways.
- Follow the redirect of `releases/latest` instead of calling the GitHub API:
  no rate limit, and nothing about the user or the installed version is sent.
- Without a connection, show nothing.

## Related fix

Norton sets `SSLKEYLOGFILE` to a device. The Python that uv installs then ends
the process on the first HTTPS request ("no OPENSSL_Applink"). `recslot.tls`
makes a context without key logging, which the Discord notifications use too.

## Tasks

- [x] Check for a newer version, with tests
- [x] Show the link in both languages
- [x] Describe it in the docs
- [ ] See the link in an installed version when the release after it is out
