---
title: Configuration file
---

`%APPDATA%\recslot\config.toml` (optional). CLI options take precedence. Installing recslot does not
create it: the first **Save** in the GUI settings does.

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

The GUI, the Discord notifications and the CLI messages are shown in Japanese (`ja`)
or English (`en`). Both languages are installed; the language is chosen each time recslot
starts, in this order:

1. `--lang ja` or `--lang en` as a CLI option (`recslot --lang en gui`,
   `recslot-gui --lang en`)
2. The `RECSLOT_LANG` environment variable
3. `language` in `config.toml` (also in the GUI settings screen)
4. The Windows display language: `ja` if it is Japanese, otherwise `en`. On a Mac, the first of
   the preferred languages in "Language & Region" that recslot has

A language changed in the GUI settings applies when the GUI is opened again.
Error messages from checking values (config.toml, times, hotkeys, crop values) follow the
language too. Log lines (`CONFIG`, `VIDEO`, `CROP`, ...) stay in English in both languages, so
that logs read the same everywhere.

## Editing the settings in the GUI

The gear button (Settings) at the top of the GUI opens a settings screen. It shows the values in
`config.toml` (if the file exists) and saves your changes to it. Empty fields mean "use the
default". Before saving, every value is checked; the previous file is kept as `config.toml.bak`.
The file is rewritten, so comments in it are not kept.
The file name at the top is a link that shows the file in Explorer, and says when there is no file yet.

![The settings screen: Display, Recording, Discord notifications, /status on Discord, and Crop and resize, from top to bottom.](../../../assets/screenshots/settings-en.png)

This example sets the margin, the events to notify, the resize width and the preset "player":
the VLC video area picked in the [crop and resize example](/recslot/gui/crop-and-resize/). The
screen is taller than the window, so the lower sections (such as Crop and resize) appear when
you scroll; the scrollbar on the right is always shown, so that you can see there is more. The
picture joins two scrolled views to show the whole screen, without the scrollbar.

### Display

- **Display language**: the language of the GUI, notifications and messages (`language`).
  "Automatic" follows the Windows display language (see [Display language](#display-language)).

### Recording

- **Start hotkey**: the hotkey that starts recording (`hotkey`). Empty means `alt+f9`.
- **Stop hotkey**: the hotkey that stops recording (`stop_hotkey`). Empty means the start hotkey.
- **Recording folder**: where the recorder saves recordings (`watch_dir`). Empty means it is read
  from the NVIDIA App settings (see [Recording folder](/recslot/settings/recording-folder/)).
- **Countdown (s)**: how many seconds before the start the countdown is shown (`lead`). Empty
  means 10.
- **Margin**: send the start hotkey this much earlier and the stop hotkey this much later
  (`margin`), such as `1s` or `1.5`. Empty means 0.

### Discord notifications

- **Environment variable**: the current webhook URL, masked. If `config.toml` also has a
  `webhook_url`, that line is shown too.
- **New webhook URL**: fill it in only to change the URL. Saving writes it to the
  `RECSLOT_DISCORD_WEBHOOK_URL` user environment variable. What you type is hidden.
- **Delete the saved webhook URL**: tick it and press **Save** to delete the variable and stop the
  notifications. It is shown only when the variable exists.
- **Display name**: the name shown in Discord (`username`). Empty means `recslot notify bot`.
- **Mention (optional)**: a mention put at the start of each notification (`mention`), such as
  `<@user ID>`.
- **Events to notify**: the events that send a notification (`events`). See
  [Discord notifications](/recslot/settings/notifications/#what-is-posted) for each event.

The webhook URL itself is never shown on this screen: only a masked form such as
`https://discord.com/api/webhooks/****/****`. A `webhook_url` already in `config.toml` is kept
as it is.

### /status on Discord

- **State**: whether the bot is connected to Discord.
- **Bot token**: fill it in only to change the token. A saved one shows as `XXXX`. Saving writes it to the
  `RECSLOT_DISCORD_BOT_TOKEN` user environment variable.
- **Discord user ID**: the ID of your own Discord account, which sends `/status` (`user_id` in
  `[discord_bot]`). Fill it in only to change it. It always shows as `XXXX`.
- **Delete the saved bot token and user ID**: tick it and press **Save** to delete both and turn the bot
  off. It is shown only when one of them is saved.

A saved token or ID is never loaded into this screen, so it cannot be copied from it.

See [/status on Discord](/recslot/settings/discord-status/) for the setup.

### Crop and resize

- **Resize width (px)**: the default width for resize (`width` in `[resize]`). Empty means no
  resize.
- **Name** and **Area W:H:X:Y**: crop presets (`[crop.presets]`). An area is in the original
  video's coordinates: width, height, left X and top Y joined by `:`. The bin button deletes a
  row, and "Add preset" adds one.

You can also pick an area while watching the video, in the
[crop area dialog](/recslot/gui/crop-and-resize/), and save it as a preset.

## Recorder

The `[recorder]` table sets the recorder to use. In the GUI, these are the values the form starts with.
This records with ffmpeg and saves to `D:\recordings`.

```toml
[recorder]
name = "ffmpeg"
folder = "D:\\recordings"
sound = true
```

- **`name`**: `"nvidia"` or `"ffmpeg"`. Default `"nvidia"`.
- **`folder`**: where recordings made with ffmpeg are saved. Default `%USERPROFILE%\Videos\recslot`.
- **`sound`**: whether ffmpeg records the sound. Default `true`.
- **`mute`**: whether a Mac is silent while it records. Default `false`, and without effect on Windows.

On a Mac, `name` is always `"screencapturekit"` and can be left out, and `folder` is `$HOME/Movies/recslot`
by default.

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

The files recslot makes, grouped by whether you can delete them:

### Delete at any time

- **`%APPDATA%\recslot\config.toml.bak`**: a backup of the settings before the GUI last saved them
- **Processed videos**: `name_crop.mp4` and the like (the originals are kept)
- **Preview images**: `name_detect.png` and the like, from `recslot detect-crop`

### Delete when no scheduled recording is running

- **Log file**: the file given with `--log-file`
- **`%LOCALAPPDATA%\recslot\state.json`** and **`stop.request`**: `recslot run` normally removes
  them itself

### Deleting it resets the settings

- **`%APPDATA%\recslot\config.toml`**: the configuration file

The GUI log lives only in the window and is never saved to a file. To keep it, use "Copy all"
(see [The GUI log](/recslot/gui/log/)).
