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

The state file and stop request are kept in `%LOCALAPPDATA%\recslot\`.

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
