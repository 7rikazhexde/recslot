---
id: 33
title: Notice a protected video that is black in only a part of the picture
status: open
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

## To decide

- How to tell a protected video from a black background or a dark scene. The place of the
  video in the window is not known to recslot.
- Whether the user should be able to choose the area to look at without a crop preset.

## Tasks

- [ ] Decide how to judge, and try it with real protected videos and with dark programs
- [ ] Look again during the recording
- [ ] Warning, tests and documentation
