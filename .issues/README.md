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
| [1](0001-crop-auto-detect.md) | Detect the crop area automatically | done |
| [2](0002-manual-crop-selection.md) | Select the crop area by hand in the GUI | done |
| [3](0003-crop-tools-notifications.md) | Discord notifications for crop detection and selection | done |
| [4](0004-i18n.md) | Show the GUI, notifications and messages in Japanese or English | done |
| [5](0005-move-into-watch-dir-processes-twice.md) | A recording moved into a folder inside watch_dir is moved and processed twice | done |
| [6](0006-own-output-looks-like-a-recording.md) | A crop output being written inside watch_dir looks like a running recording | done |
| [7](0007-slow-crop-of-a-long-recording.md) | Processing a 64 min recording took about 2 hours | done |
| [8](0008-cli-prompt-in-gui-dialog.md) | The GUI confirmation shows the CLI prompt "Continue? [y/N]" | done |
| [9](0009-progress-of-long-jobs.md) | Show the progress of long crop/resize jobs | done |
| [10](0010-stopped-ffmpeg-falls-back-to-legacy.md) | Ending the GPU ffmpeg by hand starts the legacy method on the same file | done |
| [11](0011-cancel-a-crop-job.md) | Cancel a crop/resize job, and stop it when the GUI is closed | done |
| [12](0012-translate-value-check-errors.md) | Translate the error messages of value checks | done |
| [13](0013-install-script.md) | Install recslot with one PowerShell command | done |
| [14](0014-windows-installer.md) | Build a Windows installer (Setup.exe) on each release | done |
| [15](0015-bug-report-form.md) | Ask for the version and the steps in a GitHub bug report form | done |
| [16](0016-queue-and-progress-view.md) | Show the processing queue and progress in the GUI, and the log on demand | done |
| [17](0017-faster-long-jobs.md) | Shorten the processing of long recordings | done |
| [18](0018-readme-video.md) | Show an example video at the top of the README | done |
| [19](0019-update-notice.md) | Show in the GUI when a newer version is available | done |
| [20](0020-cancel-one-video.md) | Cancel the processing of a single video | done |
| [21](0021-docs-analytics.md) | Measure how the documentation is used | done |
| [22](0022-judge-typed-times.md) | Judge the times typed in the GUI form as times | done |
| [23](0023-saved-names-and-crop-screen.md) | Show the saved file names and the whole crop selection screen | done |
| [24](0024-recording-stops-early.md) | Notice a recording that stops before its planned end | done |
| [25](0025-discord-status-bot.md) | Answer /status from Discord | done |
| [26](0026-hint-for-missing-files.md) | Say that a finished video was deleted or moved, and copy its name | done |
| [27](0027-retry-failed-notifications.md) | Send a Discord notification again after a network failure | done |
| [28](0028-output-folder-is-recording-folder.md) | Warn when the output folder is where the recorder saves | done |
| [29](0029-choose-the-recorder.md) | Choose the recorder (NVIDIA App, ffmpeg, ...) on Windows | open |
| [30](0030-macos.md) | Support macOS | open |
| [31](0031-state-file-busy.md) | A run can fail while the state file is being read | done |
| [32](0032-test-docstrings.md) | Describe every test file and test | done |
| [33](0033-video-black-in-a-window.md) | Notice a protected video that is black in only a part of the picture | in-progress |
| [34](0034-immutable-releases-and-attestations.md) | Make releases immutable and prove where the files come from | open |
| [35](0035-adjust-the-crop-frame.md) | Adjust the crop frame after drawing it | in-progress |
| [36](0036-free-disk-space.md) | Warn when the disk is too small for the recording | open |
| [37](0037-linux.md) | Support Linux (Ubuntu) | open |
| [38](0038-still-end-cut-short.md) | A recording that ends with a still picture can be too short | done |
| [39](0039-windows-credential-manager.md) | Keep the Discord secrets out of the environment variables on Windows | in-progress |
