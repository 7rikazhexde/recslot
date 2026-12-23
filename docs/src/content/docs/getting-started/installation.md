---
title: Installation
---

## GUI

### On Windows

Use the installer (recommended): run `recslot-Setup-X.Y.Z.exe` from the
[latest release](https://github.com/7rikazhexde/recslot/releases/latest), and open recslot from the Start
menu.

:::note
The installer is not signed. If Windows shows a warning, compare the file's SHA-256 with the `.sha256`
file of the release, then choose **More info** > **Run anyway**.
:::

From the version after 0.8.0, the [GitHub CLI](https://cli.github.com/) can also check that the installer was
built by recslot's workflow on GitHub.

```powershell
gh attestation verify recslot-Setup-X.Y.Z.exe --repo 7rikazhexde/recslot
```

You can also install it with uv, with the same command as on macOS below.

### On macOS

There is no installer, so use [uv](https://docs.astral.sh/uv/). This installs both the GUI and the CLI.

```sh
uv tool install "recslot[gui]"
```

This opens the GUI.

```sh
recslot-gui
```

Then [allow the recording](#permission-to-record-the-screen).

## CLI

This is the same on Windows and macOS. If you installed the GUI with uv, you already have the CLI.

This installs the [PyPI package](https://pypi.org/project/recslot/) with [uv](https://docs.astral.sh/uv/) (recommended).

```sh
uv tool install recslot
```

This installs the same package with pip instead.

```sh
pip install recslot
```

## Permission to record the screen

### On Windows

No permission is needed.

### On macOS

The first time, macOS asks whether the screen may be recorded. The permission belongs to the app that
starts recslot, such as Terminal.

1. Open **System Settings** > **Privacy & Security** > **Screen & System Audio Recording**.
2. Allow the app that starts recslot.
3. Quit that app, and open it again.

## ffmpeg

Both the GUI and the CLI use `ffmpeg` and `ffprobe` for the following.

| What for | On Windows | On macOS |
| --- | --- | --- |
| Crop and resize | 5.1 or later (with NVENC and CUDA) | ffmpeg from Homebrew |
| Recording | Only to record with ffmpeg: 8.1 or later (with NVENC and `gfxcapture`) | Not needed |

### On Windows

Get a build from the [ffmpeg download page](https://ffmpeg.org/download.html), and add its `bin` folder to
`PATH`. recslot is tested with the release full build 9.1 from
[gyan.dev](https://www.gyan.dev/ffmpeg/builds/).

This checks that `ffmpeg` can encode on the GPU. It shows `h264_nvenc` if it can.

```powershell
ffmpeg -hide_banner -encoders | Select-String h264_nvenc
```

To record with ffmpeg, also check that it can capture the screen. It shows `gfxcapture` if it can.

```powershell
ffmpeg -hide_banner -filters | Select-String gfxcapture
```

### On macOS

Install it with [Homebrew](https://brew.sh/). recslot is tested with ffmpeg 9.1.

```sh
brew install ffmpeg
```

## Update

### With the installer (Windows)

Close recslot and run the installer of the new version.

### With uv or pip

This updates a recslot installed with uv to the latest version.

```sh
uv tool upgrade recslot
```

This updates a recslot installed with pip to the latest version.

```sh
pip install -U recslot
```

## Uninstall

### With the installer (Windows)

Use **Installed apps** in the Windows settings.

### With uv or pip

This removes a recslot installed with uv.

```sh
uv tool uninstall recslot
```

This removes a recslot installed with pip.

```sh
pip uninstall recslot
```

The configuration file and other files stay (see
[Files recslot makes](/recslot/settings/config-file/#files-recslot-makes)).
