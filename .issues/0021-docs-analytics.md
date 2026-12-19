---
id: 21
title: Measure how the documentation is used
status: done
labels: [documentation]
created: 2026-12-19
---

## Summary

There is no way to tell which pages of the documentation are read, or whether
readers follow the links to PyPI and the releases.

## Decision

- Google Analytics 4, on the documentation site only. The application gets no
  analytics.
- Nothing is requested from Google before the reader accepts. The banner has
  Accept and Reject with the same weight, and the footer of every page has a
  link to change the choice.
- `vanilla-cookieconsent` (MIT) for the banner: widely used and maintained, and
  no package made for Starlight was found.
- The cookies are limited to `/recslot/`, because the host is shared with the
  sites of other projects. Google signals and ad personalization are off.
- Only the published host is measured, not local previews or forks.

## Tasks

- [x] The banner in both languages and both themes, and GA4 behind it
- [x] The privacy page, which also says what the application connects to
- [x] Check accepting, rejecting and withdrawing in a browser
- [x] See the first page view in GA4 after publishing: recorded from Chrome after
      accepting. Brave blocks analytics by itself, so its readers are not counted
