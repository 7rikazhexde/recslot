---
title: /status on Discord
---

Send `/status` on Discord to see the state of recording and video processing, for example from a phone
during a long recording.

- **When**: while the GUI is open. It also covers a reservation made with `recslot run`
- **What it does**: shows the state. It cannot start or stop a recording or any processing
- **Who gets an answer**: only the user you set. Nobody else sees the answer
- **Cost**: none

## What it shows

| Item | Content |
| --- | --- |
| Reservation | None, waiting to record, recording, or saving the recording |
| Recorder | NVIDIA App or ffmpeg on Windows, ScreenCaptureKit on macOS, ffmpeg on Linux. Except with NVIDIA App, also whether a window or the whole screen is recorded, and the sound. The title of the window is not included |
| Times | Start, planned stop, time left |
| Recording file | Whether it is still being written, and its size |
| Video processing | How many are running and waiting, progress and about how long is left |
| Free space | On the drive with the recording folder |
| Last result | How the last reservation ended, when there is none now |

It names no file and no folder. The recording file is watched for a few seconds, so the answer takes a moment.

## Set it up

Make a Discord bot of your own and give recslot its token.

### Make the bot

1. Create an application in the [Discord Developer Portal](https://discord.com/developers/applications).
2. Under **Installation**, turn on **Guild Install** with the scopes `applications.commands` and `bot`.
   It needs no permissions.
3. Open the install link on the same page and add the bot to your server.
4. Under **Bot**, press **Reset Token** and copy the token.

Leave **Interactions Endpoint URL** under **General Information** empty. With an address there, Discord sends
`/status` to it and not to recslot.

:::caution[The bot token is a secret]
Anyone who has it controls the bot. Do not paste it into a chat or keep it in a project folder. If it may have
leaked, reset it in the Developer Portal; the old one then stops working.
:::

### Copy your user ID

1. In Discord's user settings, turn on **Developer Mode** under **Advanced**.
2. Right-click your name and choose **Copy User ID**.

### Enter both in recslot

1. Press the gear button in the GUI and scroll down to "/status on Discord".
2. Paste them into "Bot token" and "Discord user ID", then press "Save".
   On Linux, first write the line `RECSLOT_DISCORD_BOT_TOKEN=<token>` in the
   [file for environment variables](/recslot/settings/notifications/#write-it-in-a-file-for-environment-variables-linux)
   and log in again. Here, save only the "Discord user ID".
3. Open the settings again and check that the state is "connected".

Where the token is saved depends on the system.

- **On Windows**: the Credential Manager, under the name `recslot:RECSLOT_DISCORD_BOT_TOKEN`
- **On macOS**: the keychain, under the name `recslot`
- **On Linux**: the environment variable `RECSLOT_DISCORD_BOT_TOKEN`. The GUI does not save it

The token and the user ID always show as `XXXX` and are never logged. The user ID is saved under `[discord_bot]` in `config.toml`:

```toml
[discord_bot]
user_id = "123456789012345678"
```

## Use it

Send this command in the server with the bot, or in a direct message to it:

```text
/status
```

## Use it on two or more computers

When two computers use the same bot at the same time, only one of them answers `/status`. Make a bot for each
computer, for example for a Windows PC and a Mac.

## When it does not work

| What you see | What to check |
| --- | --- |
| "The application did not respond" | Is recslot open? Is the PC asleep? |
| The state stays "connecting" | Is the PC online? Without a network it tries every 30 seconds at most. Press Save in the settings to try at once |
| `/status` is not suggested | Is the state in the settings "connected"? Reopening Discord can help |
| "cannot connect" | Is the token right? After a reset, enter the new one |
| "the bot token is not set" or "the Discord user ID is not set" | Set both. To stop using the bot, delete both with the checkbox |
| "This bot answers only the user in its settings." | Is the user ID in the settings yours? |

recslot connects again by itself after a lost connection. A problem with the bot never stops a reservation or a
recording.
