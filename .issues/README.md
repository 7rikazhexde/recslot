# Issues

Local issue tracker for recslot: one Markdown file per issue, named
`NNNN-short-title.md`.

Each file starts with front matter:

```yaml
---
id: 1
title: Short noun or verb phrase
status: open        # open | in-progress | done | deferred
labels: [feature]   # feature, bug, docs, refactor, ...
created: 2026-12-13
---
```

The body has a summary, the tasks as a checklist, and notes. Close an issue by
setting `status: done` and ticking its tasks; keep the file as the record.

| ID | Title | Status |
| --- | --- | --- |
| [1](0001-crop-auto-detect.md) | Detect the crop area automatically | in-progress |
| [2](0002-manual-crop-selection.md) | Select the crop area by hand in the GUI | open |
| [3](0003-crop-tools-notifications.md) | Discord notifications for crop detection and selection | deferred |
