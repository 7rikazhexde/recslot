---
id: 24
title: Notice a recording that stops before its planned end
status: done
labels: [bug]
created: 2026-12-20
---

## Summary

Found in 0.5.1 with a long reservation. The recorder stopped after 1 hour 49
minutes, apparently because security software interfered with it.

- recslot went on showing `recording` and sent no notification.
- At the planned end it would have sent the stop hotkey. The hotkey toggles, so
  that would have started a new recording that nothing stops.
- The same happened when a reservation was stopped by hand after its recording
  had ended after one second: a second recording started.

## Decision

- While a reservation is recording, check about every 30 seconds whether the
  recorder has the file open. Closed and not growing twice in a row means that
  the recording has stopped.
- When the recording has stopped, show it in the GUI and the log, and send a
  Discord notification through the webhook.
- Check again right before the stop hotkey, for the planned end as well as a
  stop by hand. Send nothing when the recording has clearly stopped.
- When the state is unknown (no recording folder), send the hotkey as before.
- The reservation ends at once, and what was recorded is moved and processed.
- Do not start the recording again by itself. The user decides that in the GUI.
- When no file appears after the start hotkey, warn but go on as before: the
  recording folder may be set wrongly.

## Tasks

- [x] Watch the recording while a reservation is running
- [x] Show and notify that it stopped early
- [x] No stop hotkey for a recording that has already stopped
- [x] `recslot status` says it clearly
- [x] Tests
- [x] Documentation (en/ja)
- [x] Try it with a real recording
- [x] Release it as a patch (0.5.2, pictures retaken with 0.6.0)
