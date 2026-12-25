---
title: Troubleshooting
---

Find the cause and the fix by the message or by what happens. For anything else, see the
[important notes](/recslot/reference/notes/) and [Reporting a bug](/recslot/reference/bug-report/).

| What happens | Where |
| --- | --- |
| [A command is not found](#a-command-is-not-found) | Linux, WSL2 |
| [The GUI does not open](#the-gui-does-not-open) | WSL2 |
| [Japanese text shows as boxes](#japanese-text-shows-as-boxes) | WSL2 |
| [The dialog for choosing files does not open](#the-dialog-for-choosing-files-does-not-open) | WSL2 |
| [The link of a video does not open its folder](#the-link-of-a-video-does-not-open-its-folder) | Linux, WSL2 |
| [The GPU is not used](#the-gpu-is-not-used) | Linux, WSL2 |
| [ffmpeg is too old](#ffmpeg-is-too-old) | Linux, WSL2 |
| [Recording on Wayland does not work](#recording-on-wayland-does-not-work) | Linux |
| [A recording ends too early](#a-recording-ends-too-early) | Linux |
| [Files cannot be found on WSL2](#files-cannot-be-found-on-wsl2) | WSL2 |

## A command is not found

```text
recslot-gui: command not found
```

pipx and uv put their commands in `$HOME/.local/bin`. `uv` and `recslot-gui` are not found if that folder is not on
`PATH`.

This adds it to `PATH`. Then close the terminal and open it again.

```sh
pipx ensurepath
```

- See also: [Install pipx](https://pipx.pypa.io/latest/how-to/install-pipx/),
  [Installing uv](https://docs.astral.sh/uv/getting-started/installation/)

## The GUI does not open

The terminal where you ran `recslot-gui` shows one of these:

```text
error while loading shared libraries: libsecret-1.so.0: cannot open shared object file
```

```text
Couldn't open libGLESv2.so.2: libGLESv2.so.2: cannot open shared object file
```

A library that the GUI needs is missing. Ubuntu on WSL2 does not have them at first. This installs them:

```sh
sudo apt install libsecret-1-0 libgles2
```

- See also: [libsecret-1-0](https://packages.ubuntu.com/resolute/libsecret-1-0),
  [libgles2](https://packages.ubuntu.com/resolute/libgles2)

## Japanese text shows as boxes

There is no Japanese font. Install one, and open the GUI again.

```sh
sudo apt install fonts-noto-cjk
```

This opens the GUI in English instead:

```sh
recslot-gui --lang en
```

- See also: [fonts-noto-cjk](https://packages.ubuntu.com/resolute/fonts-noto-cjk),
  [Display language](/recslot/settings/config-file/#display-language)

## The dialog for choosing files does not open

```text
The dialog for choosing files and folders cannot be opened.
```

These dialogs come from a part of the desktop, the XDG Desktop Portal. Ubuntu on WSL2 does not have it at first. This
installs it:

```sh
sudo apt install xdg-desktop-portal-gtk
```

You can also type the path into the field instead, such as `$HOME/video.mp4` in **Videos to process (file or
folder)**.

- See also: [XDG Desktop Portal](https://flatpak.github.io/xdg-desktop-portal/),
  [xdg-desktop-portal-gtk](https://packages.ubuntu.com/resolute/xdg-desktop-portal-gtk)

## The link of a video does not open its folder

### On an Ubuntu desktop

```text
Could not open the file manager: xdg-open is missing.
```

The command that opens folders, `xdg-open`, is missing. This installs it:

```sh
sudo apt install xdg-utils
```

- See also: [xdg-utils](https://packages.ubuntu.com/resolute/xdg-utils)

### On WSL2

```text
Could not open the file manager: Explorer of Windows cannot be started.
```

On WSL2, folders open in Explorer of Windows. This does not work when WSL is not allowed to start programs of Windows.

1. Open `/etc/wsl.conf` in Ubuntu. If `enabled` is `false` under `[interop]`, set it to `true`.

   ```ini
   [interop]
   enabled = true
   ```

2. Run this in PowerShell on Windows, and open Ubuntu again. It ends everything that runs in WSL.

   ```powershell
   wsl --shutdown
   ```

- See also: [Advanced settings of WSL](https://learn.microsoft.com/en-us/windows/wsl/wsl-config),
  [Working across file systems](https://learn.microsoft.com/en-us/windows/wsl/filesystems)

## The GPU is not used

```text
[gpu] failed
falling back to the legacy method
```

The GPU could not be used, and the CPU did the work. The video is fine. On a PC without an NVIDIA GPU, this always
shows.

If you have an NVIDIA GPU, check these in order:

1. Whether the driver sees the GPU. It does if this shows the name of the GPU.

   ```sh
   nvidia-smi
   ```

2. Whether ffmpeg can encode on the GPU.

   ```sh
   ffmpeg -hide_banner -loglevel error \
     -f lavfi -i testsrc2=s=1280x720:d=1 \
     -c:v h264_nvenc -f null - && echo "GPU: OK"
   ```

- **On an Ubuntu desktop**: if step 1 does not show the GPU, install the driver from NVIDIA as described in the
  [guide from Ubuntu](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/).
- **On WSL2**: update the driver from NVIDIA on Windows. Do not install one inside Ubuntu (see the
  [guide from NVIDIA](https://docs.nvidia.com/cuda/wsl-user-guide/index.html)).

## ffmpeg is too old

Crop and resize need ffmpeg 5.1 or later. This shows the version:

```sh
ffmpeg -version
```

| Ubuntu | ffmpeg package | recslot |
| --- | --- | --- |
| 26.04 LTS | [8.0](https://packages.ubuntu.com/resolute/ffmpeg) | Works |
| 24.04 LTS | [6.1](https://packages.ubuntu.com/noble/ffmpeg) | Works |
| 22.04 LTS | [4.4](https://packages.ubuntu.com/jammy/ffmpeg) | Does not work |

If you have Ubuntu 22.04, use a newer one. On WSL2, you can install 26.04 next to the Ubuntu you have (see the
[guide from Ubuntu](https://ubuntu.com/wsl/docs/latest/howto/install-ubuntu-wsl2/)).

```powershell
wsl --install Ubuntu-26.04
```

## Recording on Wayland does not work

| Message | Cause | Fix |
| --- | --- | --- |
| "GStreamer was not found", "A part of GStreamer is missing" | The parts that receive the picture are missing | Install [GStreamer](/recslot/getting-started/installation/#gstreamer) |
| "Nothing was chosen in the dialog of the system" | The dialog was closed, or nothing was chosen within 3 minutes | Make the reservation again, choose a screen or a window, and press **Share** |
| "The desktop does not let programs record the screen" | The desktop cannot show the dialog for choosing the screen | Use the standard desktop of Ubuntu |

WSL2 has no desktop to record, so recording does not work there, whatever you install.

## A recording ends too early

On Wayland, a recording ends in these cases, and what was recorded is saved:

- The screen was locked.
- The orange button in the top bar, which shows that the screen is shared, was pressed.
- The recorded window was closed.

On X11, it ends when the recorded window is closed, minimized or made smaller.

To go on recording, make a new reservation.

## Files cannot be found on WSL2

If you have two or more Ubuntu systems installed, each has a home folder of its own. All of them show as
`/home/<user name>`, so it is hard to notice that you are in another one.

This lists the installed systems, in PowerShell on Windows:

```powershell
wsl -l -v
```

This opens one of them by its name:

```powershell
wsl -d Ubuntu-26.04
```

In Explorer of Windows, **Linux** in the list on the left has a folder for each of them. You can also enter `\\wsl$` in
the address bar.

- See also: [guide from Ubuntu](https://ubuntu.com/wsl/docs/latest/howto/install-ubuntu-wsl2/),
  [Working across file systems](https://learn.microsoft.com/en-us/windows/wsl/filesystems)
