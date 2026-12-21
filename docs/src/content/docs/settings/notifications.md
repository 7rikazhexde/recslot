---
title: Discord notifications
---

recslot can post to a Discord channel through an incoming webhook when a recording starts and
when it is finished (with the recorded length and the moved file).

To check the state whenever you need it, use [/status on Discord](/recslot/settings/discord-status/).

:::caution[The webhook URL is a secret]
Anyone who has it can post to the channel. Never put it in the project folder or commit it.
:::

## Set the webhook URL

recslot reads the URL from one of these places (the first one found wins):

1. The environment variable `RECSLOT_DISCORD_WEBHOOK_URL`
2. `webhook_url` under `[notify.discord]` in `%APPDATA%\recslot\config.toml`

To set the environment variable, run this in PowerShell, with `<id>` and `<token>` from the
webhook you made in Discord:

```powershell
[Environment]::SetEnvironmentVariable("RECSLOT_DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/<id>/<token>", "User")
```

It applies to terminals opened after that. The GUI settings screen can set the same variable (see
[Configuration file](/recslot/settings/config-file/#editing-the-settings-in-the-gui)).

Wherever recslot shows the URL (log, `recslot status`, GUI, error messages), it is masked like
`https://discord.com/api/webhooks/****/****`. Only `https://discord.com/api/webhooks/...` URLs
are accepted.

## What is posted

The name, the events and a mention can be changed under `[notify.discord]` in the configuration
file.

```toml
[notify.discord]
username = "recslot notify bot"
events = ["start", "complete"]
mention = ""
```

- **`username`**: the name shown in Discord.
- **`events`**: which events are posted; `"warn"` and `"error"` can be added.
- **`mention`**: a mention posted with each notification, such as `"<@your user id>"`.

| Event | When |
| --- | --- |
| `start` | Right after the start hotkey: start time, planned stop, length, margin |
| `complete` | After stopping (and moving the file): stop time, recorded length, result, moved file |
| `warn` | Reservation cancelled because a recording seemed to be running, recording stopped early, no recording file found, recorder out of sync, file not moved |
| `error` | An unexpected error, or a hotkey that could not be sent |

A hotkey that could not be sent is reported even when `error` is not chosen: a failed start when
`start` is chosen, a failed stop when `complete` is chosen (see
[When the hotkey cannot be sent](/recslot/reference/notes/#when-the-hotkey-cannot-be-sent)).

In the same way, a recording that stopped early is reported when `complete` is chosen, and a missing
recording file when `start` is chosen (see
[When a recording stops early](/recslot/reference/notes/#when-a-recording-stops-early)).

## Try it

Send a test message to check the settings:

```powershell
recslot notify test
```

`recslot status` shows the masked target on its `Notifications:` line:

```powershell
recslot status
```

In the GUI, use the "Notify Discord" checkbox; right-click it and choose "Send a test" to send a
test message after a confirmation.

## How it is sent

Notifications are sent in the background, in order, with a 5-second timeout. On a network error
(no connection, a timeout) a notification is sent again after 2 and 5 seconds, so at most three
times; an answer from Discord that refuses it (a wrong webhook) is not retried. A failed
notification is logged as a warning and never stops the recording. With `--dry-run` nothing is sent. Full paths are
not sent, only file names.
