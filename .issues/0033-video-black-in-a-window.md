---
id: 33
title: Notice a protected video that is black in only a part of the picture
status: in-progress
labels: [enhancement]
created: 2026-12-23
---

## Summary

With ffmpeg, recslot does not record when the whole picture is black. A protected
video inside a browser window is black only in its own area: the page around it is
visible, so the recording starts and is reported as finished, without the video.
Seen on 2026-12-23 with the Shaka Player demo (Widevine) in Brave: the video area was
black, the page and the sound were recorded. In full screen the same video was refused
as it should be.

This is a known limit for now and is written in the docs. A crop preset that names the
video area already makes recslot look at that area only.

## Proposal

- Look for a large black rectangle before the start. Warn (GUI, log, Discord) and record
  anyway: a black background or a dark first scene looks the same, so refusing would
  stop good recordings.
- Notice a picture that turns black after the start in the same way.

## Found out

- A trial is on the local branch `feature-issue-33-black-part` (`4693eb6`, not merged). It
  looks at a picture of 160x90 cells and reports a black rectangle of at least 10% of the
  picture and 20% of each side. Bars around a film or an upright video are left out.
- It told four test windows apart: plain, with a black part, with a dark background, and
  protected. It was not tried with a real protected video.
- A still window gives a running ffmpeg only one picture, and that one stays inside ffmpeg
  when the output is raw video. Taking one picture per ffmpeg run works.

## Decided (2026-12-25)

- The user wants a warning and a Discord notification; the recording goes on. A black
  background or a dark scene cannot be told apart, so a wrong warning is accepted.
- No other way to choose the area: a crop preset does that already.

## How it works now

- `blackpart.py` judges a grid of 160x90 cells: a black rectangle of at least 10% of the
  picture and 20% of each side. Bars along a side of the picture do not count.
- Before the start the part must be black in 3 pictures, a second apart. The next picture is
  only taken after a black one, so a usual start takes one more picture.
- While recording with ffmpeg, a thread of its own takes a picture every 30 s with a second
  ffmpeg. Two in a row must have the part.
- On a Mac recslot looks only before the start. The pictures come from the helper that also
  records, and a lost answer there could disturb the recording.
- One warning for each recording. Discord gets it also when only `start` or `complete` is
  chosen, as `warn` is off by default.
- Tried by Claude with ffmpeg on Linux and made-up pictures, 2026-12-25: a black area in a
  page, a page in `#0f0f0f`, bars of a film.
- Tried by Claude on a Windows PC with ffmpeg, 2026-12-25, on pages in a browser window:
  - One warning for a black part in a moving page, and for one that came 10 s after the start
    (61 s after the start). None for a bright and for a dark page.
  - A video protected with Widevine in Edge: black, with the warning. One with PlayReady turned
    black about 2 s after the start; the recording of 12 s was over before the next look.
  - The looks did not slow the recording: 59.4 pictures a second, at most 33 ms apart.
  - A still page gave no warning: ffmpeg sends its only picture and then does not end, and the
    picture was thrown away. The picture is taken as soon as it is complete now.

## Tasks

- [x] Decide how to judge
- [x] Look again during the recording (Windows)
- [x] Warning, tests and documentation
- [x] Try it with real protected videos and with a dark page
