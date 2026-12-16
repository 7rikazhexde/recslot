---
title: Requirements
---

- Windows 10 / 11
- Python 3.12 or later
- [uv](https://docs.astral.sh/uv/)
- [NVIDIA App](https://www.nvidia.com/en-us/software/nvidia-app/) with its recording hotkey
  enabled (so an NVIDIA GPU). recslot sends that hotkey and reads NVIDIA App's gallery location
  to find the recordings (see [Recording folder](/recslot/settings/recording-folder/)).
- For crop and resize only: `ffmpeg` (5.1 or later) and `ffprobe` with NVENC/CUDA support on
  `PATH`
