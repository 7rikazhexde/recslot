---
title: Recording folder
---

:::note
This page is about recording with NVIDIA App. With ffmpeg, the folder is `--watch-dir`, then `folder` in
`[recorder]` of `config.toml`, then `%USERPROFILE%\Videos\recslot`.
:::

recslot watches the folder the recorder saves to. It uses it to detect a recording that is
already in progress, to check that recording really stopped, and as the source for `--output`.
The folder is chosen in this order:

1. `--watch-dir` (CLI only)
2. The NVIDIA App gallery location (Settings > Files and disk space > Gallery location),
   read automatically from the registry
3. `watch_dir` in the configuration file (when the NVIDIA App setting cannot be read)

The log shows which folder is used and where it came from.

recslot cannot change where NVIDIA App saves. To save somewhere else, change the gallery location
in NVIDIA App (open it with Alt+Z), or move each recording with `--output`.

- **GUI**: the folder is shown as a link that opens it in Explorer; hover over it for how to change
  it. With NVIDIA App chosen, the GUI has no field for the folder.
- **`--watch-dir`**: only says where the recorder saves. When it does not hold the NVIDIA App
  gallery location, the log warns that recordings will not be found there.

The NVIDIA App writes a recording into a subfolder of the gallery location (for example
`Desktop`) while it is being recorded, so a running recording can be detected there. See
[Important notes](/recslot/reference/notes/#estimating-whether-a-recording-is-in-progress)
for what counts as a recording.

`--output DIR` moves the recording made by this run (a video file that appeared after the start
hotkey) to `DIR` once the recorder has finished writing it. recslot cannot change where the
recorder saves files; moving afterwards is how a different destination is achieved. Existing files
in `DIR` are not overwritten (`name (1).mp4` and so on is used instead). `DIR` may be a folder
inside the recording folder (for example `Videos\kept`), or the folder the recorder saves in (for
example `Videos\Desktop`), where the recording stays. Each recording is moved and processed once.

After the stop hotkey, recslot checks the folder again. If a video file is still growing, it warns
that the recorder may be out of sync (for example, a recording that was already running was
toggled off by the start hotkey and the stop hotkey started a new one). In that case, make sure a
recording is running, then send the stop hotkey once:

```powershell
recslot stop --force
```
