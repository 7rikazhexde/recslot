---
id: 15
title: Ask for the version and the steps in a GitHub bug report form
status: done
labels: [docs]
created: 2026-12-18
---

## Summary

A bug report needs the version of recslot and how it was installed. The Python
and Flet versions were tried in "About recslot" and removed, because their
purpose was not clear there. Ask for what is needed in a GitHub issue form
instead, with required fields, so that a report takes a little thought.

## Tasks

- [x] `.github/ISSUE_TEMPLATE/bug_report.yml`, with required fields:
  - [x] Version, copied from "About recslot" or `recslot --version`
  - [x] How it was installed: the install script, uv or pip by hand, the
        Windows installer, a clone
  - [x] What happened, what was expected, and the steps
  - [x] Checkboxes: read the important notes in the docs, searched the existing
        issues
- [x] Optional field for the log ("Copy all" in the GUI), with a reminder to
      remove private file names
- [x] `.github/ISSUE_TEMPLATE/config.yml`: no blank issues, and a link to the docs

## Notes

- No "Report a problem" button in the GUI: one click from the app invites
  reports without a look at the docs. "About recslot" links to the repository.
- Python and Flet versions are not asked for at first; they can be requested in
  the issue when they matter.
- GitHub Discussions stays off for now. It would be the place for feature
  requests and questions; until then the form takes bug reports only.
