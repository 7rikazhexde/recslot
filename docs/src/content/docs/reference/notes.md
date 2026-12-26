---
title: Important notes
---

Which of these notes matter depends on the recorder.

| Note | Windows: NVIDIA App | Windows: ffmpeg | macOS | Linux |
| --- | --- | --- | --- | --- |
| [Sleep during a recording](#sleep-during-a-recording) | Yes | Yes | Yes | Yes |
| [Free disk space](#free-disk-space) | Yes | Yes | Yes | Yes |
| [When a recording stops early](#when-a-recording-stops-early) | Yes | Yes | Yes | Yes |
| [Automatic crop detection](#automatic-crop-detection) | Yes | Yes | Yes | Yes |
| [How the hotkey works](#how-the-hotkey-works) | Yes | No | No | No |
| [When the hotkey cannot be sent](#when-the-hotkey-cannot-be-sent) | Yes | No | No | No |
| [Estimating whether a recording is in progress](#estimating-whether-a-recording-is-in-progress) | Yes | No | No | No |

For the limits of ffmpeg on Windows, of macOS and of Linux, see also
[Choose the recorder](/recslot/getting-started/recorders/#limitations).

## Sleep during a recording

While recslot waits and records, it keeps the computer and its display awake.

- **On Windows**: keep the PC running until the recording has ended.
- **On macOS**: closing the lid still puts a laptop to sleep. If you lock the screen, it may not be recorded.
- **On Linux**: on Wayland, locking the screen ends the recording, and what was recorded is saved. Keep the PC running
  and do not lock it until the recording has ended.

:::caution[Keep the terminal running]
If you close the terminal window running `recslot run` during a recording, the recording is not stopped
properly.
:::

## Free disk space

recslot compares the free space in the recording folder with what the recording needs. If it may not be
enough, a warning is shown in the GUI and the log. The reservation and the recording go on either way.

| When | How the size is estimated |
| --- | --- |
| When you reserve | About 12.6 GB an hour. The real size depends on the picture and on the settings of the recorder |
| While recording (from 1 minute after the start, about every 30 seconds) | From the size of the recording so far |

- **ffmpeg on Windows needs twice the space**: when the recording stops, recslot joins the picture and the
  sound into a new MP4 and deletes them only afterwards. The estimate includes this.
- **1 GB is kept free**: the warning comes when less than this would be left.
- **Not included**: crop and resize after the recording, and the folder that finished recordings are moved to
  if it is on another drive.
- **Discord**: the warning while recording is posted once for each recording (see
  [Discord notifications](/recslot/settings/notifications/)).

When the warning comes while recording, delete files you do not need, or stop the recording earlier.

## How the hotkey works

This is about NVIDIA App on Windows.

:::caution[The hotkey is a toggle]
recslot cannot read NVIDIA App's actual state. If a recording is already running when the start
hotkey is sent, that recording is *stopped* instead.
:::

- Enable the hotkey and the recording feature in NVIDIA App. recslot only presses keys.
- Keys are sent with `SendInput` using scan codes, because some overlay applications ignore events
  that carry only a virtual-key code.

:::caution[The hotkey also reaches the foreground window]
If the active application reacts to the same key combination (for example `Alt+F9`), it may do
something unintended.
:::

## When the hotkey cannot be sent

This is about NVIDIA App on Windows.

While an application running as administrator (Task Manager, a terminal run as administrator,
...) is in the foreground, Windows does not deliver key input from recslot, unless recslot itself
runs as administrator.

:::caution[Keep administrator applications out of the foreground at the start and stop times]
If the hotkey cannot be sent, the recording does not start, or a running recording does not stop.
:::

Right before sending, recslot checks whether the foreground window runs with higher privileges
than recslot. If it does, no key is sent at all. If the privileges cannot be read, recslot tries
to send and treats a refusal from Windows the same way. Keys already pressed (such as `Alt`) are
released so that they are not left held down.

When the hotkey cannot be sent, recslot stops right there and does not send it again: there is no
telling when it could be sent, and a key that arrives late could leave the recorder in the
opposite state from the one expected. What happens next:

| Hotkey not sent | What recslot does | What you do |
| --- | --- | --- |
| Start | Cancels the reservation. Nothing was recorded | Move the administrator application out of the foreground and reserve again |
| Stop | Ends with the recording still running. Recordings are not moved, cropped or resized | Stop the recording in the recorder |

Either way `recslot run` exits with code 1 and logs an `ERROR` line:

```text
[2026-12-17 22:30:00] ERROR stop hotkey not sent: Taskmgr.exe is in front and runs with higher privileges (as administrator), so Windows does not deliver key input; the recording is still running: stop it in the recorder (alt+f9), or run `recslot stop --force` once no administrator window is in front. Recordings are not moved or processed.
```

With Discord notifications set up, a notification is sent even if `error` is not chosen: a start
that failed is sent when `start` is chosen, a stop that failed when `complete` is chosen (see
[Discord notifications](/recslot/settings/notifications/)). The GUI shows it as an error on the
screen and in the log.

To send the stop hotkey from recslot again, move the administrator application out of the
foreground, then run this once:

```powershell
recslot stop --force
```

:::caution[When part of the hotkey went out]
If Windows refused the key input after the main key (`F9` in `Alt+F9`) was sent, the recorder may
have received the hotkey. The log and the notification then say that part of the hotkey went out.
Check whether the recorder is recording before running `recslot stop --force`: sent while nothing
records, the stop hotkey starts a recording.
:::

## When a recording stops early

The reservation ends at once. To go on recording, make a new reservation. What was recorded is moved and
processed as the reservation says. The log, the GUI and a Discord notification tell you, and `recslot run`
exits with code 4.

### ffmpeg on Windows, macOS and Linux

The recording stops, for example, when the recorded window is closed. On Linux with Wayland, it also stops when the
screen is locked or the sharing of the screen is stopped. recslot records by itself, so it knows at once.

### NVIDIA App on Windows

While recording, recslot looks at the recording's file about every 30 seconds. When the recorder has
closed the file and it no longer grows, twice in a row, the recording has stopped. The same check is
made right before the stop hotkey.

When the recording has stopped, the stop hotkey is not sent: it is a toggle and would start a new recording.
Stopping the recording by hand in NVIDIA App has the same effect.

If no new file appears after the start hotkey, recslot tells you that the recording may not have
started. The reservation goes on and the stop hotkey is sent, because the recording may be running
with only the recording folder set wrongly.

:::note[Security software can stop a recording]
When a recording stopped early, check the history of your security software for a detection at that
time.
:::

:::note[When recslot cannot tell]
If the recording folder is unknown, or Windows does not say which programs have the file open, an
early stop goes unnoticed, and the stop hotkey is sent at the planned time.
:::

## Estimating whether a recording is in progress

This is about NVIDIA App on Windows. With ffmpeg on Windows, and on macOS and Linux, recslot records by itself and
estimates nothing.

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

## License

recslot is released under the [MIT License](https://github.com/7rikazhexde/recslot/blob/main/LICENSE). It comes without any warranty, and the author is not
liable for damage that results from using it.

The Windows installer also contains other software, such as Python and Flet. For their licenses, see
`THIRD-PARTY-NOTICES.txt` in the `licenses` folder of the installation.
