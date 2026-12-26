---
title: Configuration file
---

The configuration file is optional. It is here:

- **On Windows**: `%APPDATA%\recslot\config.toml`
- **On macOS and Linux**: `$HOME/.config/recslot/config.toml`

CLI options take precedence. Installing recslot does not
create it: the first **Save** in the GUI settings does.

## Common settings

```toml
lead = 10
margin = "1s"         # or a number of seconds, e.g. 1.5
language = "ja"       # display language: "ja" or "en"
```

For the other tables see [Recorder](#recorder),
[Crop and resize](/recslot/cli/crop-and-resize/#presets-and-the-resize-width) and
[Discord notifications](/recslot/settings/notifications/#what-is-posted).

## Settings for NVIDIA App (Windows)

```toml
hotkey = "alt+f9"
stop_hotkey = "alt+f9"
# used only if the NVIDIA App setting cannot be read
watch_dir = "%USERPROFILE%\\Videos"
```

Supported hotkeys: modifiers `ctrl`, `alt`, `shift`, `win` combined with `f1`-`f24`, `a`-`z` or
`0`-`9`, joined with `+` (case-insensitive), e.g. `ctrl+shift+f9`.

## How folders are written and shown

A folder may contain environment variables. Everything recslot prints (the console, `--log-file`, the GUI log
and Discord notifications) shows the home folder as a variable too, so a pasted log does not reveal your user
name.

| | On Windows | On macOS and Linux |
| --- | --- | --- |
| Home folder | `%USERPROFILE%` | `$HOME` |
| Example | `%USERPROFILE%\Videos` | `$HOME/Movies` (macOS), `$HOME/Videos` (Linux) |

## Display language

The GUI, the Discord notifications and the CLI messages are shown in Japanese (`ja`)
or English (`en`). Both languages are installed; the language is chosen each time recslot
starts, in this order:

1. `--lang ja` or `--lang en` as a CLI option (`recslot --lang en gui`,
   `recslot-gui --lang en`)
2. The `RECSLOT_LANG` environment variable
3. `language` in `config.toml` (also in the GUI settings screen)
4. The language of the system
   - **On Windows**: `ja` if the display language is Japanese, otherwise `en`
   - **On macOS**: the first of the preferred languages in "Language & Region" that recslot has
   - **On Linux**: `ja` if the language of the system is Japanese, otherwise `en`

A language changed in the GUI settings applies when the GUI is opened again.
Error messages from checking values (config.toml, times, hotkeys, crop values) follow the
language too. Log lines (`CONFIG`, `VIDEO`, `CROP`, ...) stay in English in both languages, so
that logs read the same everywhere.

## Editing the settings in the GUI

The gear button (Settings) at the top of the GUI opens a settings screen. It shows the values in
`config.toml` (if the file exists) and saves your changes to it. Empty fields mean "use the
default". Before saving, every value is checked; the previous file is kept as `config.toml.bak`.
The file is rewritten, so comments in it are not kept.
The file name at the top is a link that shows the file in Explorer on Windows, in the Finder on macOS, or its folder on Linux, and says when there is no file yet.

**On Windows**:

![The settings screen: Display, Recording, Discord notifications, /status on Discord, and Crop and resize, from top to bottom.](../../../assets/screenshots/settings-en.png)

**On macOS**:

![The settings screen on macOS. Recording has only the countdown and the margin, and the webhook URL is in the keychain.](../../../assets/screenshots/mac-settings-en.png)

**On Linux**:

![The settings on Ubuntu. There are no fields for the webhook URL and the bot token; it says to set environment variables.](../../../assets/screenshots/linux-settings-en.png)

These examples set the margin, the events to notify, the resize width and the preset "player":
the video area picked in the [crop and resize example](/recslot/gui/crop-and-resize/). The
screen is taller than the window, so the lower sections (such as Crop and resize) appear when
you scroll; the scrollbar on the right is always shown, so that you can see there is more. The
pictures of Windows and macOS each join two scrolled views to show the whole screen, without the
scrollbar. For the picture of Linux, the window was made taller.

### Display

- **Display language**: the language of the GUI, notifications and messages (`language`).
  "Automatic" follows the language of the system (see [Display language](#display-language)).

### Recording

- **Countdown (s)**: how many seconds before the start the countdown is shown (`lead`). Empty
  means 10.
- **Margin**: start recording this much earlier and stop this much later (`margin`), such as `1s` or `1.5`.
  Empty means 0.

On Windows there are also these fields, for NVIDIA App:

- **Start hotkey**: the hotkey that starts recording (`hotkey`). Empty means `alt+f9`.
- **Stop hotkey**: the hotkey that stops recording (`stop_hotkey`). Empty means the start hotkey.
- **Recording folder**: where NVIDIA App saves recordings (`watch_dir`). Empty means it is read
  from the NVIDIA App settings (see [Recording folder](/recslot/settings/recording-folder/)).

### Discord notifications

The webhook URL is saved in the Credential Manager on Windows, and in the
keychain on macOS. On Linux there is no field for it: write it in the
[file for environment variables](/recslot/settings/notifications/#write-it-in-a-file-for-environment-variables-linux).

- **Credential Manager** (Windows), **Keychain** (macOS) or **Environment variable** (Linux): the current webhook URL, masked. If `config.toml` also has a
  `webhook_url`, that line is shown too.
- **Values left in environment variables** (Windows): whether to move or delete a webhook URL or bot token
  that an earlier version saved in the user environment variables. It is shown only when there is one (see
  [Move values left in environment variables](/recslot/settings/notifications/#move-values-left-in-environment-variables-windows)).
- **New webhook URL** (Windows, macOS): fill it in only to change the URL. What you type is hidden.
- **Delete the saved webhook URL** (Windows, macOS): tick it and press **Save** to delete the saved URL and stop the
  notifications. It is shown only when a URL is saved.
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
- **Bot token** (Windows, macOS): fill it in only to change the token. A saved one shows as `XXXX`. Saving writes it to the
  Credential Manager on Windows, and to the keychain on macOS. On Linux, set it
  in the environment variable `RECSLOT_DISCORD_BOT_TOKEN`.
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

| Key | What it sets | On Windows | On macOS | On Linux |
| --- | --- | --- | --- | --- |
| `name` | The recorder | `"nvidia"` (default) or `"ffmpeg"` | Only `"screencapturekit"`; can be left out | Only `"ffmpeg"`; can be left out |
| `folder` | Where recslot saves what it records | Default `%USERPROFILE%\Videos\recslot`. Not used with NVIDIA App | Default `$HOME/Movies/recslot` | Default `$HOME/Videos/recslot` (the name of `Videos` follows the language of Ubuntu) |
| `sound` | Whether the sound is recorded | Default `true`. Not used with NVIDIA App | Default `true` | Default `true` |
| `mute` | Whether the speakers are silent while recording | No effect | Default `false` | No effect |

### On Windows

This records with ffmpeg and saves to `D:\recordings`.

```toml
[recorder]
name = "ffmpeg"
folder = "D:\\recordings"
sound = true
```

### On macOS

This saves to `$HOME/recordings` and mutes the Mac while recording.

```toml
[recorder]
folder = "$HOME/recordings"
sound = true
mute = true
```

### On Linux

This saves to `$HOME/recordings`, without sound.

```toml
[recorder]
folder = "$HOME/recordings"
sound = false
```

## Which files the recording check counts

This is only for recorders used with a hotkey, such as NVIDIA App on Windows. It is not used on macOS and Linux.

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

The example above is for OBS Studio (`obs64.exe`), whose file names differ from NVIDIA App's.
OBS Studio is not officially supported. With another recorder, also set the hotkey (`hotkey`) and
the recording folder (`watch_dir`) to match it.

## Files recslot makes

The files recslot makes, grouped by whether you can delete them:

### Delete at any time

- **`config.toml.bak`**, beside the configuration file: a backup of the settings before the GUI last saved them
- **Processed videos**: `name_crop.mp4` and the like (the originals are kept)
- **Preview images**: `name_detect.png` and the like, from `recslot detect-crop`
- **`last-video.txt`**, in the same folder as `state.json` below: where the last finished video is, for
  `recslot show`
- **The `links` folder** (Windows and macOS): files that the links in the output, such as that of
  `recslot run`, use to select a video. The newest 50 are kept. Links made before stop working without them
  - **On Windows**: `%LOCALAPPDATA%\recslot\links`
  - **On macOS**: `$HOME/Library/Caches/recslot/links`

### Delete when no scheduled recording is running

- **Log file**: the file given with `--log-file`
- **`state.json`** and **`stop.request`**: the state of a reservation. `recslot run` normally removes
  them itself
  - **On Windows**: `%LOCALAPPDATA%\recslot`
  - **On macOS and Linux**: `$HOME/.local/state/recslot`
- **`$HOME/.local/state/recslot/screen-token`** (Linux with Wayland): the key to the screen you chose. Without it,
  the system asks again which screen to record
- **`$HOME/Library/Caches/recslot`** (macOS): the app of the GUI's window. Close the GUI before deleting it.
  It is made again when needed

### Deleting it resets the settings

- **`config.toml`**: the configuration file; the top of this page says where it is

The GUI log lives only in the window and is never saved to a file. To keep it, use "Copy all"
(see [The GUI log](/recslot/gui/log/)).
