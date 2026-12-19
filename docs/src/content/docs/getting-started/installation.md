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

[uv](https://docs.astral.sh/uv/) works too. This installs both the GUI and the CLI, and `recslot-gui` opens the GUI.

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

This installs the CLI from its [PyPI package](https://pypi.org/project/recslot/) with [uv](https://docs.astral.sh/uv/) (recommended).

```powershell
uv tool install recslot
```

This installs the same [PyPI package](https://pypi.org/project/recslot/) with pip instead.

```powershell
pip install recslot
```

### Update the CLI

This updates a recslot installed with uv to the latest version.

```powershell
uv tool upgrade recslot
```

This updates a recslot installed with pip to the latest version.

```powershell
pip install -U recslot
```

### Uninstall the CLI

This removes a recslot installed with uv.

```powershell
uv tool uninstall recslot
```

This removes a recslot installed with pip.

```powershell
pip uninstall recslot
```

## ffmpeg

Both the GUI and the CLI use `ffmpeg` (5.1 or later) and `ffprobe` to crop and resize. Install a build with
NVENC and CUDA support from the [ffmpeg download page](https://ffmpeg.org/download.html), and add its `bin`
folder to `PATH`.

This checks that `ffmpeg` can encode on the GPU. It shows `h264_nvenc` if `ffmpeg` is ready.

```powershell
ffmpeg -hide_banner -encoders | Select-String h264_nvenc
```
