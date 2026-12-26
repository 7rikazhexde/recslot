---
title: Stop and show the state
---

## `recslot stop`: stop a run

To stop a running `recslot run`, run this in another terminal:

```sh
recslot stop
```

- If `run` is waiting, the reservation is cancelled and nothing is recorded.
- If `run` is recording, `run` stops the recording and exits.
  - **NVIDIA App on Windows**: it sends the stop hotkey. If the recording has already stopped, no key is sent.
  - **ffmpeg on Windows, macOS and Linux**: recslot stops the recording and saves it.
- `stop` waits up to 5 seconds for `run` to exit and reports the result.

Ctrl+C in the terminal running `run` does the same.

### Stop a recording started by hand

#### On Windows

`--force` sends the stop hotkey of NVIDIA App (from the configuration file, otherwise `alt+f9`) once, when no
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

#### On macOS and Linux

recslot cannot stop a recording started outside it. Stop it in the app that started it.

## `recslot status`: show the state

Show whether a `run` is active and what it is doing:

```sh
recslot status
```

It shows the state (`waiting`, `recording`, `stopping`), the recorder, the planned start and stop times, the
remaining time and the PID. Depending on the recorder, it also shows:

- **NVIDIA App on Windows**: the recording state estimated from growing files (`recording_likely`,
  `not_detected`), if the recording folder is known. When the reservation is recording but no file grows, it
  also says that the recording may have stopped. See
  [Important notes](/recslot/reference/notes/#estimating-whether-a-recording-is-in-progress) for how that works.
- **ffmpeg on Windows, macOS and Linux**: whether a window or the whole screen is recorded, and the sound. The title
  of the window is not shown.

### Check another folder (Windows)

To look for an NVIDIA App recording in another folder, give it with `--watch-dir`. This checks whether a
recording is in progress in the `Videos` folder:

```powershell
recslot status --watch-dir "$env:USERPROFILE\Videos"
```

:::note
Only one `recslot run` can run at a time.
:::
