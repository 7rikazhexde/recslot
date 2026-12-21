---
id: 31
title: A run can fail while the state file is being read
status: done
labels: [bug]
created: 2026-12-21
---

## Summary

On Windows, `os.replace` fails with PermissionError while another process has
the destination open. A run writes `state.json` when its status changes (waiting,
recording, stopping), and `recslot status`, `recslot stop` and the GUI read it.
If a read happened at that moment, the run failed. Three end-to-end tests that
read the state file every 50 ms failed now and then on CI for this reason
(`test_stop_while_recording_sends_stop`, `test_second_run_is_rejected`,
`test_stop_while_waiting_cancels`). A small script that replaces a file while
another process reads it failed about half of the time.

## Tasks

- [x] Try the replace again while the file is busy
- [x] Tests, including a reader thread that holds the file open

## Resolution

The state file is replaced through `replace_file`, which tries again every
10 ms for up to 2 seconds after a PermissionError, and raises it after that.
Readers keep the file open for only a few milliseconds.
