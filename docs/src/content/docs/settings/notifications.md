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

| | On Windows | On macOS | On Linux |
| --- | --- | --- | --- |
| 1 | The environment variable `RECSLOT_DISCORD_WEBHOOK_URL` | The environment variable `RECSLOT_DISCORD_WEBHOOK_URL` | The environment variable `RECSLOT_DISCORD_WEBHOOK_URL` |
| 2 | The Credential Manager, under the name `recslot:RECSLOT_DISCORD_WEBHOOK_URL` | The keychain, under the name `recslot` | `webhook_url` under `[notify.discord]` in the configuration file |
| 3 | `webhook_url` under `[notify.discord]` in the configuration file | `webhook_url` under `[notify.discord]` in the configuration file | None |

On Windows and macOS, paste it into "New webhook URL" in the GUI settings and save (see
[Configuration file](/recslot/settings/config-file/#editing-the-settings-in-the-gui)).

- **On Windows**: it is saved in the Credential Manager.
- **On macOS**: it is saved in the keychain.
- **On Linux**: write it in a [file for environment variables](#write-it-in-a-file-for-environment-variables-linux).

Windows encrypts what is in the Credential Manager, and recslot saves it for this computer only. Unlike
an environment variable, it is not handed to every program you start. A program that runs under your
account can still read it by its name.

### Move values left in environment variables (Windows)

Up to recslot 0.10.0, the webhook URL and the bot token were saved in user environment variables. A
value left there still works, but every program you start gets it. To move it:

1. Open the GUI settings and choose "Move to the Credential Manager" under "Values left in environment
   variables".
2. Press **Save**. The value is moved, and removed from the environment variables.
3. Restart the computer, because programs that are open keep the old environment variables.

If someone else may know the value, make a new one in Discord instead and save it in the settings. This
also removes the old one from the environment variables.

### Write it in a file for environment variables (Linux)

When you log in, the desktop of Ubuntu reads environment variables from the `.conf` files in
`$HOME/.config/environment.d/` (see
[environment.d](https://manpages.ubuntu.com/manpages/resolute/en/man5/environment.d.5.html)). recslot can use them,
also when you open it from a terminal.

1. Make a file that only you can read.

   ```sh
   mkdir -p ~/.config/environment.d
   touch ~/.config/environment.d/recslot.conf
   chmod 600 ~/.config/environment.d/recslot.conf
   ```

2. Open the file in a text editor.

   ```sh
   nano ~/.config/environment.d/recslot.conf
   ```

3. Write this line and save the file. Use `<id>` and `<token>` from the webhook you made in Discord.

   ```ini
   RECSLOT_DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/<id>/<token>
   ```

4. Log out, and log in again.

A URL written in a command stays in the history of the terminal. Write it in the file as described here.

### How the URL is shown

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
| `start` | Right after the recording starts: start time, planned stop, length, margin |
| `complete` | After stopping (and moving the file): stop time, recorded length, result, moved file |
| `warn` | Reservation cancelled because a recording seemed to be running, recording stopped early, no recording file found, recorder out of sync, the recorded window not on the screen, a part of the picture black (also posted with `start` or `complete`), file not moved |
| `error` | An unexpected error, or a hotkey that could not be sent |

With NVIDIA App on Windows, a hotkey that could not be sent is reported even when `error` is not chosen: a failed start when
`start` is chosen, a failed stop when `complete` is chosen (see
[When the hotkey cannot be sent](/recslot/reference/notes/#when-the-hotkey-cannot-be-sent)).

In the same way, a recording that stopped early is reported when `complete` is chosen, and, with NVIDIA App
on Windows, a missing recording file when `start` is chosen (see
[When a recording stops early](/recslot/reference/notes/#when-a-recording-stops-early)).

A warning that the [disk may be too small](/recslot/reference/notes/#free-disk-space) is posted with `warn`.
While recording, it is posted also when only `start` or `complete` is chosen.

## Try it

Send a test message to check the settings:

```sh
recslot notify test
```

`recslot status` shows the masked target on its `Notifications:` line:

```sh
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
