---
title: Discord notifications
---

recslot can post to a Discord channel through an incoming webhook when a recording starts and
when it is finished (with the recorded length and the moved file).

**The webhook URL is a secret**: anyone who has it can post to the channel. Never put it in the
project folder or commit it. recslot reads it from one of these places (the first one found wins):

1. The environment variable `RECSLOT_DISCORD_WEBHOOK_URL`
2. `webhook_url` under `[notify.discord]` in `%APPDATA%\recslot\config.toml`

Wherever recslot shows the URL (log, `recslot status`, GUI, error messages), it is masked like
`https://discord.com/api/webhooks/****/****`. Only `https://discord.com/api/webhooks/...` URLs
are accepted.

```toml
[notify.discord]
webhook_url = "https://discord.com/api/webhooks/<id>/<token>"  # or use the environment variable
username = "recslot notify bot"       # name shown in Discord
events = ["start", "complete"]        # also "warn" and "error"
mention = ""                          # optional, e.g. "<@your user id>"
```

| Event | When |
| --- | --- |
| `start` | Right after the start hotkey: start time, planned stop, length, margin |
| `complete` | After stopping (and moving the file): stop time, recorded length, result, moved file |
| `warn` | Reservation cancelled because a recording seemed to be running, recorder out of sync, file not moved |
| `error` | An unexpected error |

```powershell
recslot notify test   # send a test message
recslot status        # shows the masked target ("Notifications: ...")
```

Notifications are sent in the background with a 5-second timeout; a failed notification is
logged as a warning and never stops the recording. With `--dry-run` nothing is sent. Full paths are
not sent, only file names. In the GUI, use the "Notify Discord" checkbox; right-click it and choose
"Send a test" to send a test message after a confirmation.
