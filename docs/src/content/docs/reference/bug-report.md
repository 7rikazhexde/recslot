---
title: Reporting a bug
---

If recslot does not work as expected, report it as an issue on GitHub. You need a GitHub account.

:::caution[Issues are public]
Before you send the report, remove or replace anything you do not want to show, such as video file
names, folder names and preset names. Never include the Discord webhook URL. The configuration file
(`config.toml`) may contain it, so do not paste that file as it is.
:::

## Steps

1. Read the [important notes](/recslot/reference/notes/) and [Troubleshooting](/recslot/reference/troubleshooting/) to
   see whether they explain what happened, or how to fix it.
2. Search the [existing issues](https://github.com/7rikazhexde/recslot/issues?q=is%3Aissue) for the
   same report.
3. Open the [bug report form](https://github.com/7rikazhexde/recslot/issues/new?template=bug_report.yml).
4. Fill it in as described in the next section, and submit it.

## What to write in the form

| Field | What to write |
| --- | --- |
| Versions (required) | The text copied from [Versions](#copy-the-versions) |
| How did you install it? (required) | The method you used, from the list |
| What happened? (required) | What recslot did, and what you expected |
| Steps to reproduce (required) | What you do until it happens, in order |
| Log (optional) | The lines of the [log](#copy-the-log) around the problem |

For example, "What happened?" and "Steps to reproduce" can look like this:

```text
What happened:
The recording did not start at 21:00. I expected it to start then.

Steps to reproduce:
1. Select "At a time", enter 21:00 as the start time and 10s as the duration
2. Press "Start reservation"
3. Wait until 21:00
```

## Copy the versions

1. Press the information button at the top right of the window.
2. Press **Versions**.
3. Press **Copy**, then paste into "Versions" in the form.

**On Windows**:

![The Versions window with the Copy and Close buttons.](../../../assets/screenshots/versions-en.png)

**On macOS**:

![Versions on macOS, with the version of macOS in the last line.](../../../assets/screenshots/mac-versions-en.png)

**On Linux**:

![Versions on Ubuntu, with the version of Ubuntu in the last line.](../../../assets/screenshots/linux-versions-en.png)

Only versions are copied, no folder names or settings.

If your version has no **Versions** button, or you only use the CLI, show the version of recslot
with this command and write the result:

```sh
recslot --version
```

Also write the name and version of your system. On Linux, also write whether the desktop is `wayland` or `x11`:

```sh
echo $XDG_SESSION_TYPE
```

## Copy the log

In the GUI, press "Show log", select "Detailed (with GUI actions)" in the drop-down on the left,
then press "Copy all". The log then also has the buttons you pressed, which makes it easier to follow what led
to the problem. The log is gone once the window is closed, so copy it before that.

With the CLI, copy what the terminal shows. If you ran recslot with `--log-file`, that file
has the same log.

The log shows your home folder as `%USERPROFILE%` on Windows and `$HOME` on macOS and Linux, and masks the webhook URL. Other folder names and
video file names stay as they are, so check them before you paste.
