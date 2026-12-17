---
title: The GUI log
---

The GUI log can be selected across lines with the mouse, and "Copy all" copies what is shown.
"Clear" empties the log view. On a narrow window both buttons, and "Select area", show only
their icons; hover over one to see what it does.

![The log after processing one video. The output path in the last line is a link.](../../../assets/screenshots/gui-en.png)

At startup (and after saving the settings) the log lists the settings in effect as `CONFIG` lines:
the config file, hotkeys, margin, recording folder, crop presets, resize width and the masked
Discord target. The drop-down next to "Log" filters what is shown:

| Filter | Shows |
| --- | --- |
| Warnings and errors | Warnings and errors only |
| Normal (default) | The run, processing and settings (`CONFIG`) lines |
| Detailed (with GUI actions) | Also GUI operations as `UI` lines: checkboxes, drop-downs, fields (when left after a change), buttons |

Hidden lines are kept, so switching the filter shows them again.

The output paths in `CROP done`, `VIDEO done` and `MOVE` lines are links: a click opens the folder
in Explorer with the file selected (`explorer /select,`). The video itself is never opened. If the
file is gone, its folder is opened instead.
