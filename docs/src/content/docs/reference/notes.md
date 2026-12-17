---
title: Important notes
---

## How the hotkey works

:::caution[The hotkey is a toggle]
recslot cannot read the recorder's actual state. If a recording is already running when the start
hotkey is sent, that recording is *stopped* instead.
:::

- Enable the hotkey and the recording feature in your recorder. recslot only presses keys.
- Keys are sent with `SendInput` using scan codes, because some overlay applications ignore events
  that carry only a virtual-key code.

:::caution[The hotkey also reaches the foreground window]
If the active application reacts to the same key combination (for example `Alt+F9`), it may do
something unintended. Also, Windows does not deliver simulated keys while an application running
as administrator is in the foreground, unless recslot itself is elevated. Keep administrator
applications out of the foreground at the start and stop times.
:::

:::caution[Keep the PC and the terminal running]
Closing the terminal window running `recslot run` during a recording does not send the stop
hotkey.
:::

## Estimating whether a recording is in progress

Right before the start time, recslot estimates whether a recording is already in progress. If one
seems to be, you are asked whether to continue; `--yes` skips the question, and without a console
the reservation is cancelled.

The estimate needs the recording folder (see [Recording folder](/recslot/settings/recording-folder/)).
recslot looks at the newest video files (`.mp4`, `.mkv`, `.mov`, `.flv`, including subfolders) in
that folder and checks whether their size grows over about 3 seconds. A growing file counts as a
recording only when both of these hold:

- **Its name**: it has the form of an NVIDIA App recording, with the date and time, as in
  `Desktop 2026.12.17 - 22.11.46.01.mp4`.
- **The program writing it**: NVIDIA App's program (`nvcontainer.exe`) has the file open. recslot
  finds the programs that have it open with the Windows Restart Manager.

So another program writing videos into the same folder is not taken for a recording. A file left
out this way is logged with the program that writes it:

```text
[2026-12-17 22:20:05] DETECT ignored Desktop 2026.12.17 - 23.00.00.01.mp4: it grows, but python.exe writes it, not the recorder
```

If the programs that have a file open cannot be found out, the file still counts as a recording,
so that a failed lookup never hides a recording that the start hotkey would then stop.

recslot's own crop/resize outputs (names ending in `_crop`, `_resize` or `_crop_resize`, and the
`cropped` / `resized` folders) are left out too, so processing a previous recording does not look
like a recording.

:::note[When the estimate is wrong]
This is only an estimate: a recorder that writes to a different folder, or that buffers and
writes rarely, is not detected. For a recorder other than NVIDIA App, change the name form and the
program names in `[detect]` of the configuration file (see
[Which files the recording check counts](/recslot/settings/config-file/#which-files-the-recording-check-counts)).
:::

## Automatic crop detection

Automatic crop detection (`detect-crop`, `auto`) assumes one video window on an otherwise still
screen. It may not find the area you want, or may find a different one; check the preview, and use
a crop preset when it does not fit.

## Disclaimer

recslot is an unofficial tool. It is not affiliated with, endorsed by, or supported by NVIDIA.
NVIDIA and NVIDIA App are trademarks of NVIDIA Corporation; other product names and trademarks
belong to their owners.
