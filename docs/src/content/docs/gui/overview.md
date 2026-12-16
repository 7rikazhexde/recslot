---
title: Using the GUI
---

recslot also has a window where the options of `recslot run` are set in a form. The GUI is
optional: it needs the `gui` extra ([Flet](https://flet.dev)), and the command line works without
it. Open it with `recslot-gui` (or `recslot gui`); see [Installation](/recslot/getting-started/installation/).

![The recslot window: the form on the left, the countdown and the log on the right.](../../../assets/screenshots/gui-en.png)

- The form has the same options as `recslot run`; empty fields fall back to `config.toml` and the
  defaults. The recording folder read from NVIDIA App is shown with where it came from.
- The panel on the right counts down to the start, then to the stop, and shows the log.
- **Stop** stops the reservation or the recording (the same as `recslot stop`). A run started
  from the GUI can also be checked and stopped with `recslot status` and `recslot stop`.
- If a recording seems to be in progress already, a dialog asks whether to continue.
- Closing the window during a recording sends the stop hotkey before the window closes.
- The window is in Japanese or English (see [Display language](/recslot/settings/config-file/#display-language));
  `recslot --lang en gui`, or `recslot-gui` with `RECSLOT_LANG=en`, opens it in English.
