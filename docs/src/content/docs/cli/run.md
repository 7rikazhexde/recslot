---
title: Schedule a recording (recslot run)
---

```powershell
recslot run --start 21:00 --end 22:30
recslot run --start 21:00 --duration 90m
recslot run --now --duration 1h30m
recslot run --start 23:30 --end 01:00          # the end is taken as the next day
recslot run --start 21:00 --duration 30m --hotkey ctrl+shift+f9
recslot run --start 21:00 --duration 30m --dry-run
```

| Option | Description |
| --- | --- |
| `--start HH:MM[:SS]` | Start time (local time). Mutually exclusive with `--now` |
| `--now` | Start recording immediately |
| `--end HH:MM[:SS]` | Stop time. Mutually exclusive with `--duration` |
| `--duration` | Recording length: `90m`, `1h30m`, `45s`, `2h` |
| `--hotkey` | Hotkey used for start and stop (default `alt+f9`) |
| `--stop-hotkey` | A different hotkey for stopping (default: same as `--hotkey`) |
| `--watch-dir PATH` | The folder the recorder saves to (see [Recording folder](/recslot/settings/recording-folder/)) |
| `--output DIR` | After recording, move the new recording file from the recorder's folder to `DIR` |
| `--yes` | Continue without asking even if a recording seems to be in progress |
| `--dry-run` | Do not send keys; only log when they would be sent |
| `--lead` | Seconds before the start at which the countdown appears (default 10) |
| `--margin DURATION` | Send the start hotkey this much earlier and the stop hotkey this much later: seconds (`2`, `1.5`) or a duration (`2s`); default `0` |
| `--log-file PATH` | Also append the log to a file |
| `--no-notify` | Do not send Discord notifications for this run |
| `--crop PRESET` | After recording, crop the new recordings with a preset from `[crop.presets]` (see [Crop and resize videos](/recslot/cli/crop-and-resize/)), or `auto` to detect the rectangle in each recording (see [Find the crop area](/recslot/cli/detect-crop/)). With no presets registered, a preset name is ignored |
| `--resize-width PIXELS` | After recording, resize the new recordings to this width, keeping the aspect ratio. Works alone or together with `--crop` (one pass) |

Time rules:

- A `--start` time in the past is an error. A start time up to 60 seconds in the past starts immediately.
- An `--end` time at or before the start time is taken as the next day.
- The recording length must be greater than zero and at most 24 hours.
- With `--duration`, the length is measured from the moment the start hotkey is actually sent,
  so waiting for a confirmation does not shorten the recording. With `--end`, the stop time is fixed.
- `--margin` widens the recording on both sides. Recorders need a moment to react to the hotkey
  (a recording measured on a test machine was about 0.25 s shorter than requested), so a margin
  such as `1s` makes sure the requested time range is fully covered. With `--now` the start cannot
  be moved earlier, so only the end is extended.

The log looks like this:

```text
[2026-12-11 21:00:00] START hotkey sent (alt+f9)
[2026-12-11 22:30:00] STOP hotkey sent (alt+f9)
```

While waiting, a countdown is shown, and while recording, the remaining time is shown on one line.
Windows is kept from sleeping (and the display from turning off) for the whole run.

Exit codes: `0` finished (or stopped by `recslot stop` while recording), `1` error,
`2` invalid arguments, `3` cancelled before recording (no hotkey sent), `130` Ctrl+C.
