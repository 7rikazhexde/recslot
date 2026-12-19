---
title: Installation
---

## GUI

Use the installer (recommended): run `recslot-Setup-X.Y.Z.exe` from the
[latest release](https://github.com/7rikazhexde/recslot/releases/latest).

:::note
The installer is not signed. If Windows shows a warning, compare the file's SHA-256 with the `.sha256`
file of the release, then choose **More info** > **Run anyway**.
:::

It can also be installed with [uv](https://docs.astral.sh/uv/). This includes the CLI, and `recslot-gui` opens
the GUI.

```powershell
uv tool install "recslot[gui]"
```

### Update the GUI

Close recslot and run the installer of the new version. If you installed it with uv, see
[Update the CLI](#update-the-cli).

### Uninstall the GUI

Use **Installed apps** in the Windows settings. If you installed it with uv, see
[Uninstall the CLI](#uninstall-the-cli).

## CLI

Install with [uv](https://docs.astral.sh/uv/) (recommended).

```powershell
uv tool install recslot
```

Or with pip.

```powershell
pip install recslot
```

### Update the CLI

With uv:

```powershell
uv tool upgrade recslot
```

With pip:

```powershell
pip install -U recslot
```

### Uninstall the CLI

With uv:

```powershell
uv tool uninstall recslot
```

With pip:

```powershell
pip uninstall recslot
```

## ffmpeg

Both the GUI and the CLI use `ffmpeg` (5.1 or later) and `ffprobe` to crop and resize. Install a build with
NVENC and CUDA support from the [ffmpeg download page](https://ffmpeg.org/download.html), and add its `bin`
folder to `PATH`.

This shows `h264_nvenc` if `ffmpeg` is ready.

```powershell
ffmpeg -hide_banner -encoders | Select-String h264_nvenc
```
