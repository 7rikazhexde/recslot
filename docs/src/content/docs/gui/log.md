---
title: The GUI log
---

The log is closed at first; "Show log" opens it. Lines that arrive while it is closed are kept, and
warnings and errors are then shown in a box below the buttons.

The GUI log can be selected across lines with the mouse, and "Copy all" copies what is shown.
"Clear" empties the log view.

**On Windows**:

![The log, opened after processing one video. The output path in the last line is a link.](../../../assets/screenshots/gui-log-en.png)

**On macOS**:

![The log on macOS, opened after processing one video. The form on the left is scrolled to its end.](../../../assets/screenshots/mac-log-en.png)

**On Linux**:

![The log on Ubuntu, opened after processing one video. It shows that the GPU could not be used and the CPU did the work.](../../../assets/screenshots/linux-log-en.png)

The picture of Linux above is from a PC without an NVIDIA GPU. After `[gpu] failed`, the CPU does the work, and the log
says `[legacy] done`. When the GPU does the work, it says `[gpu] done`.

At startup (and after saving the settings) the log lists the settings in effect as `CONFIG` lines:
the config file, hotkeys, margin, recording folder, crop presets, resize width and the masked
Discord target. The drop-down on the left sets how much is shown:

| Filter | Shows |
| --- | --- |
| Warnings and errors | Warnings and errors only |
| Normal (default) | The run, processing and settings (`CONFIG`) lines |
| Detailed (with GUI actions) | Also GUI operations as `UI` lines: checkboxes, drop-downs, fields (when left after a change), buttons |

The drop-down on the right limits the log to "Recording" or "Processing". Warnings and errors are
shown either way.

Hidden lines are kept, so switching the filter shows them again.

The output paths in `CROP done`, `VIDEO done` and `MOVE` lines are links: a click opens the folder
with the file selected, in Explorer on Windows and in the Finder on macOS. On Linux only the folder is opened. The video itself is never opened. If the
file is gone, its folder is opened instead.
