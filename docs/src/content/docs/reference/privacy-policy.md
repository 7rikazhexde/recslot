---
title: Privacy Policy
---

Last updated: December 24, 2026

## The recslot application

recslot never sends your recorded videos off your PC. It has no analytics.
It connects to the internet only in the cases below.

<div class="dark:sl-hidden">

![On your PC: the recorded videos, which are never sent, recording, crop and resize, and the settings and logs. Outside: GitHub for the update check and a part of the GUI, and Discord for notifications and /status only if you set them up.](../../../assets/diagrams/connections-en-light.svg)

</div>

<div class="light:sl-hidden">

![On your PC: the recorded videos, which are never sent, recording, crop and resize, and the settings and logs. Outside: GitHub for the update check and a part of the GUI, and Discord for notifications and /status only if you set them up.](../../../assets/diagrams/connections-en-dark.svg)

</div>

| | When | What is sent |
| --- | --- | --- |
| GitHub | The GUI opens ([update check](/recslot/gui/overview/#updates)) | A request for the latest release page. No data about you or your recordings |
| GitHub | The first start of a GUI installed with uv or pip. Not with the Windows installer, which has this part | A request for the client of [Flet](https://flet.dev), which shows the window |
| Discord | Only if you set up [notifications](/recslot/settings/notifications/) | The messages, to your own webhook. They include the file names of the videos |
| Discord | Only if you set up [/status](/recslot/settings/discord-status/), while the GUI is open | The connection as your own bot, and the answers to `/status`. They include no file names |

- **CLI**: connects to nothing unless you set up notifications.
- **Webhook URL and bot token**: used only to connect to Discord.
- **IP address**: GitHub and Discord see it, as with any connection.
- **Other software**: what NVIDIA App and other programs send is up to them, not to recslot.
- **How this is checked**: a [test](https://github.com/7rikazhexde/recslot/blob/main/tests/test_connections.py)
  fails if another part of recslot's code starts to use the network. The source code is public.

## This site

This site counts which pages are read with Google Analytics 4, only if you press **Accept** in the banner.

- **Purpose**: to improve the documentation
- **Data**: the pages you open, scrolling, clicks on links to other sites, the kind of device and browser, and an
  approximate location
- **Recipient**: Google. See [how Google uses this data](https://policies.google.com/technologies/partner-sites).
- **Cookies**: `_ga` and `_ga_*` after you accept, and `recslot_consent`, which remembers your choice
- **Advertising**: not used

If you press **Reject**, nothing is sent to Google. To change your choice, use **Cookie settings** at the bottom
of every page. Rejecting removes the cookies of Google Analytics.

## Contact

Ask questions about this policy in one of these places.

- **GitHub**: [Issues](https://github.com/7rikazhexde/recslot/issues)
- **X**: [7z(7rikaz) / @tw_7rikazhexde](https://x.com/tw_7rikazhexde)

Issues and posts are public, so do not write personal information, webhook URLs or bot tokens there.
