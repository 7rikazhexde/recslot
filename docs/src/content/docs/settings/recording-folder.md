---
title: Recording folder
---

recslot watches the folder the recorder saves to. It uses it to detect a recording that is
already in progress, to check that recording really stopped, and as the source for `--output`.
The folder is chosen in this order:

1. `--watch-dir`
2. The NVIDIA App gallery location (Settings > Files and disk space > Gallery location),
   read automatically from the registry
3. `watch_dir` in the configuration file (when the NVIDIA App setting cannot be read)

The log shows which folder is used and where it came from.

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
