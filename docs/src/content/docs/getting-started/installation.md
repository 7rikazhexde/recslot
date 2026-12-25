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

From version 0.9.0, the [GitHub CLI](https://cli.github.com/) can also check that the installer was
built by recslot's workflow on GitHub.

```powershell
gh attestation verify recslot-Setup-X.Y.Z.exe --repo 7rikazhexde/recslot
```

You can also install it with uv, with the same command as on macOS and Linux below.

### On macOS and Linux

There is no installer, so use [uv](https://docs.astral.sh/uv/). This installs both the GUI and the CLI.

```sh
uv tool install "recslot[gui]"
```

This opens the GUI.

```sh
recslot-gui
```

Before the first recording, see [Permission to record the screen](#permission-to-record-the-screen). On Linux, also
install [ffmpeg and GStreamer](#on-linux-1).

## CLI

This is the same on Windows, macOS and Linux. If you installed the GUI with uv, you already have the CLI.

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

### On Linux

It depends on the desktop. This shows which one you have: `wayland` (the standard on Ubuntu) or `x11`.

```sh
echo $XDG_SESSION_TYPE
```

- **Wayland**: when you make a reservation, a dialog of the system asks which screen or window to share. Choose
  it and press **Share**. For a whole screen, recslot uses the same one next time without asking, if you leave
  **Remember this selection** on in the dialog.
- **X11**: no permission is needed.

:::caution[The remembered screen]
To record without asking, recslot keeps a key from the system in the file
`$HOME/.local/state/recslot/screen-token`. Only your user can read it, and recslot never shows it in a log. To
delete it, press **Choose another screen** in the GUI.
:::

## ffmpeg

Both the GUI and the CLI use `ffmpeg` and `ffprobe` for the following.

| What for | On Windows | On macOS | On Linux |
| --- | --- | --- | --- |
| Crop and resize | 5.1 or later (with NVENC and CUDA) | ffmpeg from Homebrew | ffmpeg of Ubuntu |
| Recording | Only to record with ffmpeg: 8.1 or later (with NVENC and `gfxcapture`) | Not needed | ffmpeg of Ubuntu, and GStreamer on Wayland |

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

### On Linux

This installs ffmpeg and what recording on Wayland needs. With X11, `ffmpeg` alone is enough.

```sh
sudo apt install ffmpeg gstreamer1.0-tools gstreamer1.0-pipewire \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good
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
