---
title: Recording folder
---

How the recording folder is chosen depends on the recorder. The log shows which folder is used and where it
came from.

| | Windows: NVIDIA App | Windows: ffmpeg | macOS | Linux |
| --- | --- | --- | --- | --- |
| Set in | NVIDIA App | recslot | recslot | recslot |
| At first | The gallery location | `%USERPROFILE%\Videos\recslot` | `$HOME/Movies/recslot` | `$HOME/Videos/recslot` (the name of `Videos` follows the language of Ubuntu) |

## Change the folder

### NVIDIA App on Windows

recslot cannot change where NVIDIA App saves. To save somewhere else, change the gallery location
in NVIDIA App (open it with Alt+Z), or move each recording with `--output`.

recslot looks for NVIDIA App's folder in this order:

1. `--watch-dir` (CLI only)
2. The NVIDIA App gallery location (Settings > Files and disk space > Gallery location),
   read automatically from the registry
3. `watch_dir` in the configuration file (when the NVIDIA App setting cannot be read)

`--watch-dir` only says where the recorder saves. When it does not hold the NVIDIA App gallery location, the
log warns that recordings will not be found there.

### ffmpeg on Windows, macOS and Linux

The folder is chosen in this order:

1. The recording folder field in the GUI, or `--watch-dir` in the CLI
2. `folder` in `[recorder]` of the configuration file (see [Recorder](/recslot/settings/config-file/#recorder))
3. The folder used at first

The folder is made if it does not exist.

On Linux, the folder used at first is in the videos folder that Ubuntu has set. This shows where that is:

```sh
xdg-user-dir VIDEOS
```

## Open the folder from the GUI

The GUI shows the folder as a link. It opens in Explorer on Windows, in the Finder on macOS, and in the file
manager on Linux.

## Move recordings to another folder

`--output DIR` moves the recording made by this run to `DIR` once it has been written. Existing files
in `DIR` are not overwritten (`name (1).mp4` and so on is used instead). `DIR` may be a folder
inside the recording folder. If it is the folder the recorder saves in, the recording stays there.
Each recording is moved and processed once.

## How NVIDIA App's folder is watched (Windows)

With NVIDIA App, recslot watches the recording folder. It uses it to detect a recording that is
already in progress, to check that recording really stopped, and as the source for `--output`.
With ffmpeg on Windows, and on macOS and Linux, recslot records by itself and does not watch the folder.

The NVIDIA App writes a recording into a subfolder of the gallery location (for example
`Desktop`) while it is being recorded, so a running recording can be detected there. See
[Important notes](/recslot/reference/notes/#estimating-whether-a-recording-is-in-progress)
for what counts as a recording.

After the stop hotkey, recslot checks the folder again. If a video file is still growing, it warns
that the recorder may be out of sync (for example, a recording that was already running was
toggled off by the start hotkey and the stop hotkey started a new one). In that case, make sure a
recording is running, then send the stop hotkey once:

```powershell
recslot stop --force
```
