---
id: 17
title: Shorten the processing of long recordings
status: done
labels: [performance]
created: 2026-12-18
---

## Summary

Cropping and resizing a long recording takes minutes: about 4 min 40 s for
64 min (#7). The idea was to split the video, process the parts in parallel and
join them. Measured first: on a GPU with one decoder this does not help, because
the decoder is already fully used by a single job.

## Measurements

RTX 4070 SUPER, ffmpeg 7.0.2, 2026-12-18. Synthetic 1920x1080 video at 120 fps
(test pattern with noise), crop 896x504, resize to 640, without audio. One run
each, except the first row of the first table (two).

Splitting a 240 s video (AV1, 40 Mbps), without the time to join the parts:

| Method | Time | NVDEC | NVENC |
| --- | --- | --- | --- |
| One GPU job, as now | 30.5 - 31.6 s | 93 - 100 % | 22 - 24 % |
| 2 parts in parallel | 30.8 s | 100 % | 24 % |
| 3 parts in parallel | 31.1 s | 100 % | 24 % |
| 4 parts in parallel | 31.2 s | 100 % | 23 % |
| 80 % on the GPU, 20 % decoded on the CPU | 35.9 s | 70 % | 21 % |
| 70 % on the GPU, 30 % decoded on the CPU | 51.3 s | 41 % | 16 % |

In the last two rows the CPU part finished last. It decoded about 160 fps, the
GPU about 930 fps, so the best share for the CPU would be about 15 %: some 26 s,
or 15 % less time (calculated, not measured), with the CPU fully busy.

What the decoder has to read (120 s of video, one GPU job):

| Source | Time |
| --- | --- |
| AV1, 120 fps, 40 Mbps (as above) | 15.8 s |
| AV1, 60 fps, 40 Mbps | 9.9 s |
| AV1, 120 fps, 15 Mbps | 8.4 s |
| HEVC, 120 fps, 40 Mbps | 10.2 s |
| H.264, 120 fps, 40 Mbps | 15.7 s |

## Conclusions

- The time depends on the frames and the bit rate to decode, not on the encoder.
  A faster NVENC preset would not help either.
- The largest gain is in the recording settings of NVIDIA App: a lower frame
  rate cut the time by 37 % here, a lower bit rate by 47 %, without any new code.
- Splitting may pay off on GPUs with two or more NVDEC units, and for the legacy
  method, which crops on the CPU. Neither was measured.

## Decision

Closed on 2026-12-18 without a code change: splitting and parallel processing do
not shorten the time. The GPU and CPU split is not worth its 15 % at best: it
keeps the CPU fully busy and adds joints where frames or audio can go wrong.

- [x] Measure splitting into 2, 3 and 4 parallel parts
- [x] Measure sharing the decoding between the GPU and the CPU
- [x] Measure the effect of the frame rate, bit rate and codec of the recording
- [x] Decide: keep one GPU job per video

## Notes

- Several videos in the queue run one at a time. Running them in parallel would
  not shorten the total either, for the same reason.
- Not measured: a real NVIDIA App recording (the real 64 min one ran at about
  1650 fps, also with NVDEC at 99 %), and GPUs with several NVDEC units. Look at
  this again if such a GPU is used. A split would then need exact cuts, the
  timestamps of #7, the audio processed once, and progress and cancel for all
  parts.
