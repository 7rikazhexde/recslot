---
title: Choose the recorder
---

- **On Windows**: choose NVIDIA App or ffmpeg. NVIDIA App is used unless you choose ffmpeg.
- **On macOS**: recslot records with ScreenCaptureKit, a part of macOS. There is nothing to choose.
- **On Linux**: recslot records with ffmpeg. There is nothing to choose.

| | Windows: NVIDIA App | Windows: ffmpeg | macOS: ScreenCaptureKit | Linux: ffmpeg |
| --- | --- | --- | --- | --- |
| What is recorded | As set in NVIDIA App | A whole display, or one window | A whole display, or one window | A whole display, or one window |
| Sound | As set in NVIDIA App | The whole PC for a display, that program only for a window | The whole Mac for a display, that app only for a window | Always the whole PC |
| Start and stop | Sends the recording hotkey | recslot does it itself | recslot does it itself | recslot does it itself |
| Saved to at first | NVIDIA App's gallery location | `%USERPROFILE%\Videos\recslot` | `$HOME/Movies/recslot` | `recslot` in your videos folder, such as `$HOME/Videos/recslot` |
| Needs | NVIDIA App and an NVIDIA GPU | ffmpeg 8.1 or later with `gfxcapture`, and an NVIDIA GPU | [Permission to record the screen](/recslot/getting-started/installation/#permission-to-record-the-screen) | [ffmpeg, and GStreamer on Wayland](/recslot/getting-started/installation/#ffmpeg) |

Crop and resize work on recordings from any of them.

Recording with ffmpeg needs Windows 10 version 1903 or later. Microsoft promises the way recslot records
the sound only from build 20348, which means Windows 11 on a PC. If Windows does not give the sound,
recslot records without it and notifies you.

The rest of this page is about ffmpeg on Windows, macOS and Linux. For NVIDIA App, see
[Recording folder](/recslot/settings/recording-folder/) and [Important notes](/recslot/reference/notes/).

## Choose what to record in the GUI

1. On Windows, choose **ffmpeg** in **Recorder**.
2. Choose **Screen** or **Window** under **What to record**.
3. Choose the display or the window from the list.
   On Linux with Wayland there is no list: a dialog of the system asks in step 4.
4. Set the times and press **Start reservation**.

Here a window is chosen on macOS:

![The form with Window chosen under What to record, and the window of the sample video chosen in the list below.](../../../assets/screenshots/mac-window-en.png)

**None** under **Sound** records no sound.

The list of windows follows windows being opened and closed. Windows that are not on the screen are treated
like this:

- **On Windows**: a minimized window cannot be chosen.
- **On macOS**: a window that is minimized or on another desktop can be chosen. Have it on the screen when
  the recording starts.
- **On Linux with X11**: a minimized window cannot be chosen.

### The dialog on Linux with Wayland

On Wayland, programs cannot see which windows there are. So the system asks as soon as you make the
reservation, not when the recording starts. Choose within 3 minutes, or the reservation ends.

- **Screen**: recslot remembers the one you chose. Press **Choose another screen** to be asked again.
- **Window**: the dialog comes each time.

While the reservation waits and records, Ubuntu shows in the top bar that the screen is being shared. If you
stop the sharing there during a recording, the recording ends, and what was recorded is saved.

## Choose what to record in the CLI

This lists the windows and displays that can be recorded.

```sh
recslot windows
```

This records a window with "VLC" in its title for 30 minutes, with the sound of that program.

```sh
recslot run --now --duration 30m --window "VLC"
```

Without a title, you choose the window from a list.

```sh
recslot run --now --duration 30m --window
```

This records display 2 for 30 minutes without sound.

```sh
recslot run --now --duration 30m --display 2 --no-sound
```

To record the whole main display from 21:00 to 22:30:

- **On Windows**: add `--recorder ffmpeg`. Without it, NVIDIA App records.

  ```powershell
  recslot run --start 21:00 --end 22:30 --recorder ffmpeg
  ```

- **On macOS and Linux**: the whole main display is recorded unless you choose something else.

  ```sh
  recslot run --start 21:00 --end 22:30
  ```

On Linux with Wayland, `--window` with a title and `--display` cannot be used, and `recslot windows` lists
nothing. Use `--window` alone to choose a window in the dialog of the system, or neither for a screen. This asks
for the screen again instead of taking the one chosen last.

```sh
recslot run --now --duration 30m --choose-screen
```

To use the same choice every time, set it in the [configuration file](/recslot/settings/config-file/#recorder).

## Silence the speakers while recording

- **On Windows and Linux**: not available.
- **On macOS**: tick **Mute the Mac while recording** in the GUI, or add `--mute`. The speakers are silent,
  but the recording has the sound. It comes back when the recording ends, also if recslot is ended by force.

  ```sh
  recslot run --now --duration 30m --mute
  ```

## When it cannot record

About 10 seconds before the start (at once with **Now**), recslot looks at the picture. In these cases
it does not record and leaves no file. The GUI and the log show why, and so does Discord if it is
set up.

| | On Windows | On macOS | On Linux |
| --- | --- | --- | --- |
| Window | It is closed or minimized | It is closed, or gives no picture because it is not on the screen | It is closed, or minimized (X11) |
| Picture | All black for 3 seconds | All black for 3 seconds | All black for 3 seconds |
| Permission | Not needed | Recording the screen is not allowed | Nothing was chosen in the dialog (Wayland) |

Videos and programs that forbid recording can show up as black.

:::caution[Only a warning when just a part of the picture is black]
A protected video inside a browser is black, but the buttons and text around it are visible. The recording
starts, and recslot warns in the GUI, in the log and, if it is set up, on Discord.

- **What counts**: a black rectangle of at least 10% of the picture that stays black. Black bars around a
  film do not count.
- **On Windows**: recslot also looks about every 30 seconds while it records, and warns after about a
  minute. It warns once per recording.
- **On Linux with X11**: the same as on Windows.
- **On macOS, and on Linux with Wayland**: it looks only before the start.
- **It can be wrong**: a dark scene or a black background looks the same. The recording goes on in any case.
- **With a crop preset** chosen for after the recording, recslot looks at that area only.

:::

## When the window changes during a recording

| The window is | The recording |
| --- | --- |
| Covered by another window | Goes on |
| Resized | The video keeps the size it had at the start |
| Minimized | Goes on, but the picture may stand still until the window is restored. A warning is shown |
| Closed | Ends, and what was recorded is saved |

On macOS, moving the window to another desktop shows the same warning as minimizing it.

On Linux, two things are different:

- **X11**: the recording also ends when the window is minimized or made smaller. What was recorded is saved.
- **Wayland**: no warning is shown when the window is minimized, as the system does not tell.

## Limitations

- **Sound of one window**: with two or more windows of the same program open, the sound of the chosen window
  alone cannot be recorded. The picture is of the chosen window only, but the sound is that of the whole
  program. With a browser, for example, the other windows and tabs of that browser are heard too. Mute the
  other one, or open it in a different browser.
- **Sound on Linux**: a recording of a window has the sound of the whole PC too, not only that of the program.
- **Button for screen sharing (macOS)**: a recording of a window also shows the button that macOS puts at the
  top left of that window. To remove it together with the title bar, [crop](/recslot/gui/crop-and-resize/) the
  recording.
- **Black corners (macOS)**: the four corners of a recorded window are black, because a recording is a
  rectangle and windows on macOS have rounded corners. This is how macOS works. Leave them out with a
  [crop area a little inside](/recslot/gui/crop-and-resize/#why-the-corners-are-black).
- **Locked screen (macOS)**: a locked Mac may not be recorded. Do not lock it until the recording has ended.
- **Locked screen (Linux)**: a locked screen may not be recorded. Do not lock the screen until the recording has ended.

## Files during a recording

- **ffmpeg on Windows and Linux**: while recording, the folder holds a `.recslot-video` file (the picture) and a
  `.recslot-sound` file (the sound). When the recording stops, recslot joins them into one MP4 and deletes
  them. If recslot is ended by force during a recording, both stay in the folder.
- **macOS**: the recording is written straight into one MP4. If recslot is ended by force during a
  recording, that MP4 may not play.
