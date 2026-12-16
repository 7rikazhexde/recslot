---
title: Important notes
---

- **The hotkey is a toggle.** recslot cannot read the recorder's actual state. If a recording is
  already running when the start hotkey is sent, that recording is *stopped* instead.
- **Detecting a manually started recording needs the recording folder** (see [Recording folder](/recslot/settings/recording-folder/)). recslot
  looks at the newest video files (`.mp4`, `.mkv`, `.mov`, `.flv`, including subfolders) in that folder and checks whether
  their size grows over about 3 seconds. This is only an estimate: a recorder that writes to a
  different folder, or that buffers and writes rarely, is not detected, and other software writing
  video files there can cause a false positive. recslot's own crop/resize outputs (names ending in
  `_crop`, `_resize` or `_crop_resize`, and the `cropped` / `resized` folders) are ignored, so
  processing a previous recording does not look like a recording. The check runs right before the start time; if a
  recording seems to be in progress you are asked whether to continue (`--yes` skips the question;
  without a console the reservation is cancelled).
- **Enable the hotkey and the recording feature in your recorder.** recslot only presses keys.
- **The hotkey also reaches the foreground window.** If the active application reacts to the same
  key combination (for example `Alt+F9`), it may do something unintended. Also, Windows does not
  deliver simulated keys to applications running as administrator unless recslot itself is
  elevated.
- Keys are sent with `SendInput` using scan codes, because some overlay applications ignore events
  that carry only a virtual-key code.
- Keep the PC (and the terminal running `recslot run`) on. Closing the terminal window during a
  recording does not send the stop hotkey.

## Disclaimer

recslot is an unofficial tool. It is not affiliated with, endorsed by, or supported by NVIDIA.
NVIDIA and NVIDIA App are trademarks of NVIDIA Corporation; other product names and trademarks
belong to their owners.

Automatic crop detection (`detect-crop`, `auto`) assumes one video window on an otherwise still
screen. It may not find the area you want, or may find a different one; check the preview, and use
a crop preset when it does not fit.
