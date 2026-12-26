---
title: Using the GUI
---

- **On Windows**: open recslot from the Start menu, or with the `recslot-gui` command if you installed it with
  uv or pip.
- **On macOS and Linux**: open it with the `recslot-gui` command in a terminal.

**On Windows**:

![The recslot window during a recording: the form on the left, the countdown and the list of videos on the right.](../../../assets/screenshots/gui-en.png)

**On macOS**:

![The recslot window on macOS during a recording. The form has fields for the recorder, what to record and the sound.](../../../assets/screenshots/mac-gui-en.png)

**On Linux**:

![The recslot window on Ubuntu during a recording. The form has fields for the recorder, what to record and the sound.](../../../assets/screenshots/linux-gui-en.png)

- The form has the same options as `recslot run`; empty fields fall back to `config.toml` and the
  defaults. Some fields depend on the recorder.
  - **NVIDIA App on Windows**: there are fields for the hotkeys. The
    [recording folder](/recslot/settings/recording-folder/) is read from NVIDIA App.
  - **ffmpeg on Windows, macOS and Linux**: there are fields for what to record, the sound and the folder (see
    [Choose what to record in the GUI](/recslot/getting-started/recorders/#choose-what-to-record-in-the-gui)).
    On macOS you can also mute the Mac while recording.
- Click the recording folder to open it in Explorer on Windows, in the Finder on macOS, or in the file
  manager on Linux.
- The right-hand side counts down to the start, then to the stop, and shows the
  [list of videos](#the-list-of-videos). "Show log" opens the [log](/recslot/gui/log/).
- Text that is no valid time or duration, such as `24:01`, turns the field red with "(invalid)" in its
  label. The reservation cannot start with it. Hover over the field to see the reason.
  Full-width digits and signs (`１：００`) are read like plain ones.
- When the recording would be shorter than 10 seconds, a warning below "Start reservation" says that it may
  not be captured accurately. The reservation can still be started.
- **Stop** stops the reservation or the recording (the same as `recslot stop`). A run started
  from the GUI can also be checked and stopped with `recslot status` and `recslot stop`.
- With NVIDIA App on Windows, if a recording seems to be in progress already, a dialog asks whether to continue.
- If a recording stops early, the reservation ends and the time it stopped is shown in red (see
  [When a recording stops early](/recslot/reference/notes/#when-a-recording-stops-early)).
- The × beside a reason shown in red removes it.
- Closing the window during a recording stops the recording before the window closes.
- The window is in Japanese or English (see [Display language](/recslot/settings/config-file/#display-language));
  `recslot --lang en gui`, or `recslot-gui --lang en`, opens it in English.

## Start and end times

The start (now or a start time) and the stop (a duration or an end time) combine in four ways.
The examples in the diagram use a margin of 0 seconds.

<div class="dark:sl-hidden">

![The four combinations of start and stop, with when the recording starts, its length and when it stops, for a reservation started at 10:00:20.](../../../assets/diagrams/time-rules-en-light.svg)

</div>

<div class="light:sl-hidden">

![The four combinations of start and stop, with when the recording starts, its length and when it stops, for a reservation started at 10:00:20.](../../../assets/diagrams/time-rules-en-dark.svg)

</div>

- **Start time**: a time that passed at most 60 seconds ago starts the recording at once. A time
  further in the past gets "(past)", and the reservation cannot start with it. Pressing "Start
  reservation" then shows the reason in red under the start row and under the button, with the
  current time in it updated every second.
- **Duration**: counts from when the recording starts. A late start does not change the length.
- **End time**: a time the same as or before the start is taken as the next day. The label of the
  field changes to "End time (next day)", and a blue note appears below "Start reservation". The
  reservation can still be started.

:::note[A start time with an end time can record for less]
In combination 4, the end time does not move when the recording starts later than the start time,
so the recording is shorter by the delay. For example, a reservation from 10:00 to 10:30 started at
10:00:20 records for 29 minutes 40 seconds. To keep the length, choose a duration for the stop.
:::

:::caution[An entry that records for almost 24 hours]
An end time the same as or a little before the start time records until the next day (11:00 to
10:30 is 23 hours 30 minutes). Check that the label does not say "End time (next day)" before
starting.
:::

## The list of videos

The "Videos" list shows, from top to bottom:

- **The video being recorded**: its file name and its growing size. After the stop it says
  "saving", then "recorded" and gets a file button. One that you stopped before its time says
  "stopped early".
- **The video being processed**: how far it has got and about how long is left. While the crop area
  is detected, or when the length of the video is unknown, the bar just keeps moving.
- **Waiting videos**: they are processed one at a time, in the order they were accepted.
- **Finished videos**: the name and size of the processed file, and a file button. A failed one shows the reason.

From the start, a video to process is listed under the name of the processed file, such as one ending in
`_crop_resize`.

The file button opens the folder with the file selected, in Explorer on Windows and in the Finder on macOS. On Linux it opens the folder. It does not play the video.

Click a file name to copy it. This works for every video in the list, also when its file is gone.

When you delete or move a finished video yourself, its file button disappears. Point at the name or
the state to see "The video was deleted or moved. Search for it by its file name." and the file name.

Recorded and finished videos stay, the latest first, until "Clear finished" removes them from the
list. No file is deleted.

## Light and dark mode

The window first opens in light or dark mode, following the setting of the system. The moon button at
the top right switches between light and dark mode. The choice is not saved, so the next time the
window opens it follows the system again.

![The recslot window in light mode.](../../../assets/screenshots/gui-light-en.png)

![The recslot window in dark mode.](../../../assets/screenshots/gui-dark-en.png)

## Updates

When the window opens, recslot asks GitHub whether there is a newer version. Only then,
**Update available** appears at the top right. It opens the release page of that version in the
browser.

![The Update available link, left of the buttons at the top right.](../../../assets/screenshots/update-en.png)

See [Installation](/recslot/getting-started/installation/#update) for how to update. Without
an internet connection nothing is shown, and recslot works as usual.

## Version and app information

The information button at the top right, left of the settings button, opens **About recslot**. It
shows the version of recslot and its license, and links to the documentation, the releases and the
GitHub repository.

![The About recslot screen with the version and the links.](../../../assets/screenshots/about-en.png)

**Versions** opens a window with the versions of recslot, Python, Flet, the `ffmpeg` on `PATH` and
the system. **Copy** copies all of them as text, to paste into a
[bug report](/recslot/reference/bug-report/).

**On Windows**:

![The Versions window with the Copy and Close buttons.](../../../assets/screenshots/versions-en.png)

**On macOS**:

![Versions on macOS, with the version of macOS in the last line.](../../../assets/screenshots/mac-versions-en.png)

**On Linux**:

![Versions on Ubuntu, with the version of Ubuntu in the last line.](../../../assets/screenshots/linux-versions-en.png)

## Example: from the reservation to the processed video

### On Windows

In this video, NVIDIA App really records a screen where VLC plays a sample video.

- **Reservation**: start in 24 seconds and record for 10 seconds, then move the recording to
  `C:\recslot-demo\out`.
- **Processing**: crop with the preset "desktop-vlc" (`896:504:18:212`, the VLC video area in the
  recording), then resize to a width of 640.
- **What happens**: the countdown runs out and the recording starts, then stops 10 seconds later.
  The recording is moved, cropped and resized, and the list says "done".

The box that shows up at the top right for a moment is NVIDIA App's notice that recording started
or stopped. The video shows only the VLC and recslot windows, cut out and placed side by side.

<video controls muted playsinline preload="none" poster="/recslot/videos/reserve-flow-en.jpg" width="1280" height="674" src="/recslot/videos/reserve-flow-en.mp4"></video>

### On macOS

In this video, ScreenCaptureKit really records a window that plays a sample video.

- **Reservation**: choose the window of the sample video as what to record. Start in 24 seconds and record
  for 10 seconds, then move the recording to `$HOME/Movies/clips`.
- **Processing**: crop with the preset "player" (`1248:702:16:64`, the video without the title bar and
  the black corners of the window), then resize to a width of 640.
- **What happens**: the countdown runs out and the recording starts, then stops at its time. The recording
  is moved, cropped and resized, and the list says "done".

While a window is recorded, macOS shows a button for screen sharing at its top left. The video shows only
the windows of the sample video and of recslot, placed side by side.

<video controls muted playsinline preload="none" poster="/recslot/videos/mac-reserve-flow-en.jpg" width="1280" height="666" src="/recslot/videos/mac-reserve-flow-en.mp4"></video>

### On Linux

In this video, recslot really records a window that plays a sample video, on Ubuntu 26.04 (Wayland).

- **Reservation**: choose **Window** as what to record, a start time, and a duration of 10 seconds. Press **Start
  reservation**, choose the window of the sample video in the dialog of Ubuntu, and press **Share**.
- **Processing**: crop with the preset "player" (`1280:720:0:74`, the video without the title bar), then resize to a
  width of 640.
- **What happens**: the countdown runs out and the recording starts, then stops at its time. The recording is cropped
  and resized, and the list says "done".

<video controls muted playsinline preload="none" poster="/recslot/videos/linux-reserve-flow-en.jpg" width="1280" height="670" src="/recslot/videos/linux-reserve-flow-en.mp4"></video>
