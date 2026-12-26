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
| Saved to at first | NVIDIA App's gallery location | `%USERPROFILE%\Videos\recslot` | `$HOME/Movies/recslot` | `$HOME/Videos/recslot` (the name of `Videos` follows the language of Ubuntu) |
| Needs | NVIDIA App and an NVIDIA GPU | ffmpeg 8.1 or later with `gfxcapture`, and an NVIDIA GPU | [Permission to record the screen](/recslot/getting-started/installation/#permission-to-record-the-screen) | [ffmpeg](/recslot/getting-started/installation/#ffmpeg), and [GStreamer](/recslot/getting-started/installation/#gstreamer) on Wayland |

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
   On Linux with Wayland you do not choose it here (see [On Linux with Wayland](#on-linux-with-wayland)).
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

### On Linux with Wayland

On Wayland, a program cannot read the list of the other windows. So the form of recslot has no list, and you choose
in a dialog of Ubuntu after you make the reservation.

![The form on Ubuntu with Window chosen under What to record. It says that a dialog opens with the reservation.](../../../assets/screenshots/linux-window-en.png)

1. Choose **Screen** or **Window** under **What to record**.
2. Set the times and press **Start reservation**.
3. Choose the screen or the window to record in the dialog.
4. Press **Share**. The dialog closes, and recslot waits for the start time.

![The Share Screen dialog of Ubuntu. The window "recslot sample" is chosen in the list.](../../../assets/screenshots/linux-choose-window-en.png)

| | Screen | Window |
| --- | --- | --- |
| The dialog opens | For the first reservation. With **Remember this selection** on, not again | Each time |
| To choose another one | Press **Choose another screen** in the form | Choose it for the next reservation |

- **Choose within 3 minutes**: if you do not, the reservation ends without a recording.
- **The mark in the top bar**: while recslot waits and records, an orange button at the top right shows that the
  screen is shared. Pressing it stops the sharing. During a recording, the recording then ends, and what was recorded
  is saved.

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

### On Linux with Wayland (CLI)

The list of `recslot windows`, a title after `--window`, and `--display` cannot be used. You choose what to record in
the dialog of Ubuntu that opens after the reservation.

This records a window for 30 minutes.

```sh
recslot run --now --duration 30m --window
```

This records a whole screen for 30 minutes. From the second time on, it records the remembered screen.

```sh
recslot run --now --duration 30m
```

This asks for the screen again instead of using the remembered one.

```sh
recslot run --now --duration 30m --choose-screen
```

### In the configuration file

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
| Permission | Not needed | Recording the screen is not allowed | Nothing was chosen in the dialog, or the screen was locked before the choice (Wayland) |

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
| Minimized (Windows, macOS) | Goes on, but the picture may stand still until the window is restored. A warning is shown |
| Closed | Ends, and what was recorded is saved |

On macOS, moving the window to another desktop shows the same warning as minimizing it.

On Linux, these are different:

| The window is | Wayland | X11 |
| --- | --- | --- |
| Made larger | The part outside the first size is not recorded | The part outside the first size is not recorded |
| Made smaller | The recording goes on. The empty part is black | The recording ends, and what was recorded is saved |
| Minimized | The recording goes on. No warning is shown | The recording ends, and what was recorded is saved |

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
- **Black corners (Linux with Wayland)**: in a recording of a window, the outside of the rounded corners of the title
  bar is black. To remove it together with the title bar, [crop](/recslot/gui/crop-and-resize/#on-linux) the recording.
- **Locked screen (Linux with Wayland)**: when the screen is locked, Ubuntu stops sharing it, so the recording ends and
  what was recorded is saved. Do not lock the screen until the recording has ended. During a recording, the screen
  does not lock by itself when the PC is left alone.

## Files during a recording

- **ffmpeg on Windows and Linux**: while recording, the folder holds a `.recslot-video` file (the picture) and a
  `.recslot-sound` file (the sound). When the recording stops, recslot joins them into one MP4 and deletes
  them. If recslot is ended by force during a recording, both stay in the folder.
- **macOS**: the recording is written straight into one MP4. If recslot is ended by force during a
  recording, that MP4 may not play.
