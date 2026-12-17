---
title: Configuration file
---

`%APPDATA%\recslot\config.toml` (optional). Command-line options take precedence.

```toml
hotkey = "alt+f9"
stop_hotkey = "alt+f9"
watch_dir = "%USERPROFILE%\\Videos"   # used only if the NVIDIA App setting cannot be read
lead = 10
margin = "1s"         # or a number of seconds, e.g. 1.5
language = "ja"       # display language: "ja" or "en"
```

`watch_dir` may contain environment variables such as `%USERPROFILE%`.

In everything recslot prints (the console, `--log-file`, the GUI log and Discord notifications),
the home folder is shown as `%USERPROFILE%` (like `~` on Linux), so a pasted log does not reveal
the Windows user name: `C:\Users\<name>\Videos` appears as `%USERPROFILE%\Videos`.

Supported hotkeys: modifiers `ctrl`, `alt`, `shift`, `win` combined with `f1`-`f24`, `a`-`z` or
`0`-`9`, joined with `+` (case-insensitive), e.g. `ctrl+shift+f9`.

## Display language

The GUI, the Discord notifications and the command-line messages are shown in Japanese (`ja`)
or English (`en`). Both languages are installed; the language is chosen each time recslot
starts, in this order:

1. `--lang ja` or `--lang en` on the command line (`recslot --lang en gui`)
2. The `RECSLOT_LANG` environment variable
3. `language` in `config.toml` (also in the GUI settings screen)
4. The Windows display language: `ja` if it is Japanese, otherwise `en`

A language changed in the GUI settings applies when the GUI is opened again.
Error messages from checking values (config.toml, times, hotkeys, crop values) follow the
language too. Log lines (`CONFIG`, `VIDEO`, `CROP`, ...) stay in English in both languages, so
that logs read the same everywhere.

## Editing the settings in the GUI

The gear button (Settings) at the top of the GUI opens a settings screen. It shows the values in
`config.toml` (if the file exists) and saves your changes to it. Empty fields mean "use the
default". Before saving, every value is checked; the previous file is kept as `config.toml.bak`.
The file is rewritten, so comments in it are not kept.

The same screen can set or remove the `RECSLOT_DISCORD_WEBHOOK_URL` user environment variable.
The URL field hides what you type, and the URL is never shown: only a masked form such as
`https://discord.com/api/webhooks/****/****`. A `webhook_url` already in `config.toml` is kept
as it is.

## Which files the recording check counts

When recslot estimates whether a recording is in progress before the start, it counts only NVIDIA
App recordings by default (see [Important notes](/recslot/reference/notes/)). For another recorder,
change this in the `[detect]` table.

```toml
[detect]
name_pattern = ""
processes = ["obs64.exe"]
```

- **`name_pattern`**: a regular expression for the form of the recording's file name (without the
  extension). An empty string takes any name. Left out, the NVIDIA App form is used (the date and
  time in `Desktop 2026.12.17 - 22.11.46.01`).
- **`processes`**: the programs that keep a recording open while they write it, case-insensitive.
  An empty list skips this check. Left out, `nvcontainer.exe` (NVIDIA App) is used.

The example above is meant for OBS Studio (`obs64.exe`), whose file names differ from NVIDIA App's;
it has not been tried with OBS Studio. With another recorder, also set the hotkey (`hotkey`) and
the recording folder (`watch_dir`) to match it.

## Files recslot makes

These are the files recslot makes, and whether they can be deleted. Within the conditions in the
table, recslot keeps working whichever you delete; it makes the state file and the stop request
again when it needs them.

| File | Where | What it is, and whether to delete it |
| --- | --- | --- |
| Configuration | `%APPDATA%\recslot\config.toml` | Written by you or by the GUI settings screen. Without it, the defaults apply |
| Settings backup | `%APPDATA%\recslot\config.toml.bak` | The settings before the GUI last saved them. Delete it at any time |
| State file | `%LOCALAPPDATA%\recslot\state.json` | Exists only while `recslot run` runs, and is removed when it ends. Delete it if it is left while no `run` runs |
| Stop request | `%LOCALAPPDATA%\recslot\stop.request` | Made by `recslot stop`, read and removed by `run`. Delete it if it is left while no `run` runs |
| Log file | where `--log-file` says | Appended to on each run. recslot never reads it back, so delete it whenever no `run` runs |
| Processed videos | next to the original, or as set | Outputs such as `name_crop.mp4`. The original is kept (see [Crop and resize videos](/recslot/cli/crop-and-resize/)) |
| Preview images | next to the analysed video | `name_detect.png` and the like from `recslot detect-crop`. Delete them once checked |

The GUI log lives only in the window and is never saved to a file. To keep it, use "Copy all"
(see [The GUI log](/recslot/gui/log/)).
