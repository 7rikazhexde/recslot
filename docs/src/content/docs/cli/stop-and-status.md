---
title: Stop and show the state
---

## `recslot stop`: stop a run

To stop a running `recslot run`, run this in another terminal:

```powershell
recslot stop
```

- If `run` is **waiting**, the reservation is cancelled without sending a key.
- If `run` is recording, `run` sends the stop hotkey and then exits. If the recording has already
  stopped, no key is sent.
- If `run` is recording with ffmpeg, no key is sent: `run` stops ffmpeg and saves the recording.
- `stop` waits up to 5 seconds for `run` to exit and reports the result.

Ctrl+C in the terminal running `run` does the same: before the recording starts nothing is sent,
and during a recording the stop hotkey is sent once so the recording is not left running.

### Stop a recording started by hand

`--force` sends the stop hotkey (from the configuration file, otherwise `alt+f9`) once, when no
`run` is running. Use it for a recording started outside recslot, or when the recorder's state
got out of step.

```powershell
recslot stop --force
```

:::caution[Do not use `--force` when nothing is recording]
The hotkey is a toggle: sent while nothing records, it starts a recording. Make sure a recording
is running first.
:::

If the stop hotkey cannot be sent because an administrator application is in front, nothing is
sent, nothing is retried, and the command exits with code 1 (see
[When the hotkey cannot be sent](/recslot/reference/notes/#when-the-hotkey-cannot-be-sent)).

## `recslot status`: show the state

Show whether a `run` is active and what it is doing:

```powershell
recslot status
```

It shows the state (`waiting`, `recording`, `stopping`), the recorder, the planned start and stop times, the
remaining time and the PID. If the recording folder is known, it also shows the recording state
estimated from growing files (`recording_likely`, `not_detected`); see
[Important notes](/recslot/reference/notes/) for how that works. When the reservation is recording
but no file grows, it also says that the recording may have stopped.

With ffmpeg, it also shows whether a window or the whole screen is recorded, and the sound. The title of the
window is not shown.

To check another folder, give it with `--watch-dir`. This checks whether a recording is in progress in the
`Videos` folder:

```powershell
recslot status --watch-dir "$env:USERPROFILE\Videos"
```

:::note
Only one `recslot run` can run at a time.
:::
