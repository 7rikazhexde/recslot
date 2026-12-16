---
title: 動作環境
---

- Windows 10 / 11
- Python 3.12 以上
- [uv](https://docs.astral.sh/uv/)
- [NVIDIA App](https://www.nvidia.com/ja-jp/software/nvidia-app/)（録画のホットキーを有効にしておく。NVIDIA GPU が必要）
  recslot はこのホットキーを送り、NVIDIA App のギャラリーの場所から録画ファイルを見つけます（[録画の保存先](/recslot/ja/settings/recording-folder/)を参照）。
- crop処理と resize処理を使う場合のみ：NVENC と CUDA に対応した `ffmpeg`（5.1 以降）と `ffprobe`（`PATH` に通しておく）
