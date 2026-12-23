---
title: Choose the recorder
---

Recordings are made with NVIDIA App or with ffmpeg. NVIDIA App is used unless you choose ffmpeg.
A Mac has a recorder of its own: see [Using a Mac](/recslot/getting-started/macos/).

| | NVIDIA App | ffmpeg |
| --- | --- | --- |
| What is recorded | As set in NVIDIA App | A whole display, or one window |
| Sound | As set in NVIDIA App | The whole PC for a display, that program only for a window |
| Start and stop | Sends the recording hotkey | recslot runs ffmpeg itself |
| Saved to | NVIDIA App's gallery location | A folder you set in recslot |
| Needs | NVIDIA App and an NVIDIA GPU | ffmpeg 8.1 or later with `gfxcapture`, and an NVIDIA GPU |

See [Installation](/recslot/getting-started/installation/#ffmpeg) for how to install ffmpeg. Crop and
resize work the same on recordings from either one.

## Use ffmpeg in the GUI

1. Choose **ffmpeg** in **Recorder**.
2. Choose **Screen** or **Window** under **What to record**.
3. Choose the display or the window from the list.
4. Set the times and press **Start reservation**.

- **List of windows**: follows windows being opened and closed. A minimized window cannot be chosen.
- **Sound**: **None** records no sound.
- **Recording folder**: `%USERPROFILE%\Videos\recslot` at first.
- **Hotkeys**: not used, so their fields are not shown.

## Use ffmpeg in the CLI

This lists the windows and displays that can be recorded.

```powershell
recslot windows
```

This records a window with "VLC" in its title for 30 minutes, with the sound of that program.

```powershell
recslot run --now --duration 30m --window "VLC"
```

This records the whole main display from 21:00 to 22:30.

```powershell
recslot run --start 21:00 --end 22:30 --recorder ffmpeg
```

This records display 2 for 30 minutes without sound.

```powershell
recslot run --now --duration 30m --display 2 --no-sound
```

To use ffmpeg every time, set it in the [configuration file](/recslot/settings/config-file/#recorder).

## When it cannot record

About 10 seconds before the start (at once with **Now**), recslot looks at the picture. In these cases
it does not record and leaves no file. The GUI and the log show why, and so does Discord if it is
set up.

- The chosen window is closed or minimized
- The picture is all black for 3 seconds

Videos and programs that forbid recording show up as black.

:::caution[A recording starts when only the video inside a browser is black]
The buttons and text around it are visible, so the picture is not all black. With a crop preset chosen
for after the recording, recslot looks at that area only. A picture that turns black after the start
does not end the recording either.
:::

## When the window changes during a recording

| The window is | The recording |
| --- | --- |
| Covered by another window | Goes on |
| Resized | The video keeps its size, and the window is scaled to fit |
| Minimized | The picture stands still until the window is restored, and the sound goes on. A warning is shown |
| Closed | Ends, and what was recorded is saved |

## Limitations

- **Sound of one window**: with two or more windows of the same program open, the sound of the chosen window
  alone cannot be recorded. The picture is of the chosen window only, but the sound is that of the whole
  program. With a browser, for example, the other windows and tabs of that browser are heard too. Mute the
  other one, or open it in a different browser.

## Files during a recording

While recording, the folder holds a `.recslot-video` file (the picture) and a `.recslot-sound` file (the
sound). When the recording stops, recslot joins them into one MP4 and deletes them. If recslot is ended
by force during a recording, both stay in the folder.
