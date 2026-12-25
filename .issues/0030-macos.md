---
id: 30
title: Support macOS
status: open
labels: [enhancement]
created: 2026-12-21
---

## Summary

recslot runs on Windows only. On a Mac the recorder, the encoder and several parts of the
window differ. The target is a MacBook Air with an M5 chip.

## Decided (2026-12-23)

- **Recorder**: ScreenCaptureKit, called from Python with pyobjc. Not QuickTime Player:
  its New Screen Recording can open the toolbar of the Screenshot app, which would have to
  be clicked by a script, and it records the sound of the Mac only from macOS 27.
- **Supported Macs**: Apple silicon with macOS 15 or later. `SCRecordingOutput`, which
  writes the file itself, starts there.
- **ffmpeg**: only for crop and resize, with VideoToolbox instead of NVENC. For recording
  it has no `gfxcapture` on a Mac: `avfoundation` takes whole displays, and the sound of
  the Mac needs a virtual device.
- **Mouse pointer**: not recorded. The trial leaves it out unless `--cursor` is given.
- **Pictures a second**: 60 unless chosen otherwise. 30 looked fine too, and recordings on
  the Mac will be shorter than 8 hours.
- **Limitation**: do not resize the window while recording. It is not prevented, only
  documented.
- **The only recorder on a Mac**: `screencapturekit`, shown as ScreenCaptureKit. NVIDIA App and
  ffmpeg are not offered there, and naming one in `config.toml` or with `--recorder` is an
  error. The default folder is `~/Movies/recslot`.
- **Installation**: uv or pip first. An app needs a paid Apple developer account to be
  signed and notarized.
- **Windows stays as it is**: parts for one system are kept apart, and the Windows tests
  must pass after every step. One exception, wanted by the user: the window is chosen from a
  list in the same way on both systems (see "Choosing the window").

## Branches

- Work on macOS stays on `feature-issue-30-macos-trial` (a draft pull request). `main`
  holds the Windows version, which is released from there.
- Nothing is merged into `main` before it was checked on the Mac and the user agreed.
- Changes of `main` are merged into this branch from time to time, not the other way.

## Trial

`scripts/macos/sck_trial.py` is not part of recslot. It needs [uv](https://docs.astral.sh/uv/)
and a clone of this repository on the Mac.

Show whether recording is allowed, and ask for the permission:

```sh
uv run scripts/macos/sck_trial.py permission
```

List the displays and windows:

```sh
uv run scripts/macos/sck_trial.py list
```

Record the display for 10 seconds to `~/Movies/recslot-trial`:

```sh
uv run scripts/macos/sck_trial.py record --display 1 --seconds 10
```

Record one window, with the number from the list:

```sh
uv run scripts/macos/sck_trial.py record --window NUMBER --seconds 10
```

Run once on GitHub's macOS 26 runner (Apple silicon, 2026-12-23), where recording is
allowed already: a display with sound (12 s, MP4), a display without sound (4 s, MOV) and
a window with sound (5 s, MP4) were saved with the right length. Nobody looked at the
pictures or listened to the sound.

Checked on the MacBook Air (M5) by the user, 2026-12-23:

- A display with sound: 10.00 s saved, 2940 x 1912, 3.2 MB, started within 0.2 s.
- **Sound while the Mac is muted**: recorded, with Apple Music playing and the speakers
  as the output. A virtual device such as BlackHole is not needed.
- **The permission** belongs to the program that starts the script (Terminal), not to
  Python.
- **A window with sound** (Safari with YouTube, 20 s, muted): only the picture and the sound
  of Safari. Music, playing at the same time, was not recorded, and neither was its window
  when it covered Safari. The mouse pointer was, over the covered window too.
- **A window closed while recording**: macOS stops the stream with
  `SCStreamErrorNoCaptureSource` (-3815) and the file is saved up to there (46.00 s).
  recslot should report this as an early end, not as a failure.
- **A window minimized while recording**: the recording goes on, and the file hardly grows
  meanwhile (6 MB in 10 s instead of 35 MB). The user saw a short flash.
- **Size**: about 28 Mbit/s for a playing video at 1470 x 1716 and up to 60 pictures a
  second, so about 100 GB for 8 hours.
- **A window resized while recording**: a grey area shows for a moment, until the page fills
  the new size.
- **Picture and sound**: nothing else stood out to the user, with 30 and with 60 pictures a
  second.

To check on the Mac:

- [x] The permission: which app macOS asks for
- [x] A display with sound: picture and sound
- [x] A window with sound: only the sound of that app
- [ ] Two windows of the same app: whose sound is recorded
- [x] A window that is covered while recording
- [ ] The mouse pointer is not in the picture
- [x] A window that is closed while recording
- [x] A window that is resized or minimized while recording
- [x] The picture with 30 pictures a second
- [ ] A protected video: black, or refused
- [ ] Ctrl+C: the file can be played
- [ ] An hour or more: size, sound in step at the end, sleep prevented
- [ ] The monthly question about the permission: does it stop a recording that is planned

## Steps

Each step is checked on the Mac before the next one starts.

- [x] Find out what can be automated, and with which permissions
- [x] Write the trial, and check the basics with it on the Mac
- [x] 1. **recslot starts on a Mac**: `recslot --help`, `recslot status` and the tests that do
      not need Windows run. Tests that do are skipped there with a reason.
      Confirmed by the user on 2026-12-23; see [Results of step 1](#results-of-step-1).
- [x] 2. **Recorder**: a `DirectRecorder` with ScreenCaptureKit, from the trial.
      The user went on to step 3 on 2026-12-23; what was not tried is listed in
      [Step 2](#step-2).
- [x] 3. **CLI**: `recslot windows`, and `recslot run` with a display or a window, a start
      and an end; `recslot stop`; `Ctrl+C`; no sleep while it waits and records.
      The user went on to step 4 on 2026-12-23; see [Step 3](#step-3)
- [x] 4. **GUI**: opens with `recslot-gui`; the recorder, display, window and sound are
      chosen there; nothing about NVIDIA App or hotkeys is shown on a Mac.
      The user went on to step 5 on 2026-12-23; what was not tried is listed in
      [Check in the GUI](#check-in-the-gui)
- [x] 5. **Crop and resize** with VideoToolbox; see [Step 5](#step-5)
- [x] 6. Choice: mute the Mac while recording, and put the sound back afterwards (also
      after an error); see [Step 6](#step-6)
- [x] 7. CI on a macOS runner, and documentation (en/ja). The job is not required for a merge

### Results of step 1

On the MacBook Air (macOS 27.2.1), 2026-12-23. Nothing was recorded.

- `recslot --help` and `recslot status` ran without a change.
- 4 of 1549 tests failed, all because sending hotkeys needs Windows. Three of them record
  with the hotkey of NVIDIA App and are skipped now. The fourth did not need the hotkey and
  runs with `--dry-run`.
- **The GUI did not open**: it reads the webhook URL and the bot token from the Windows
  registry. No test showed it, as they replace that part. Now nothing is found on a Mac, and
  saving one there is refused with a message. The main window and the settings were seen in
  dark mode.

Left for later steps:

- [x] Step 3: `recslot windows` printed two empty lists. Seen by the user, 2026-12-23
- [x] Step 4: `recslot status` and the GUI said "sound of the PC", also on a Mac
- [x] Step 4: the webhook URL and the bot token are kept in the login keychain on a Mac, as the
      user decided on 2026-12-23 (`keychain.py`). The settings save and remove them; the window
      and the commands read them. The environment variables win, also empty ones, and the
      keychain wins over config.toml. recslot calls `security` of macOS, as Python is signed by
      nobody and macOS would ask again after its updates; so other programs of the same user
      can read them with `security` too. Tried by Claude with a made up URL: saved, found by a
      new window, removed. The user saved a real URL and
      `recslot notify test` sent with it, 2026-12-23: it arrived. The bot
      connected with the saved token; an answer to `/status` was not reported. Neither value is
      in the repository, its history, the pull request or the logs of CI, 2026-12-23. An
      unexpected error while sending could show the URL in the log, on Windows too: masked now
- [x] Step 4: the language. It came from `LANG`, which may be missing, so the texts could be
      English on a Mac set to Japanese. It is the first of the preferred languages of macOS that
      recslot has now, whatever `LANG` says. `recslot-gui` takes `--lang`, on Windows too. Seen
      by Claude, 2026-12-23: Japanese without `LANG`, English with `--lang en`
- [x] Step 4: texts that name Windows. A message can have other words for a Mac, under `mac.` in
      the locale files. The settings hide the hotkeys and the folder of NVIDIA App, which a Mac
      does not use, and the log does not name them
- [x] Step 4: the dialogs to choose a folder or a video were English and could not make a
      folder, as they belong to the Flet app. macOS draws them in a language that the app
      asking for them knows, and only a real app counts: `osascript` and Python were English
      (seen by the user). recslot makes a small app once (`osacompile`, `codesign`) and keeps
      it in `~/Library/Caches/recslot`. Seen in Japanese and English; a chosen folder comes
      back. Choosing a video is not yet tried
- [x] Step 4: paths are shown with `$HOME` instead of `%USERPROFILE%` on a Mac, as the user
      wants. Both, and `~`, are understood when typed
- [x] Step 4: a click on a path in the GUI started Explorer, which a Mac does not have. It shows
      the file in the Finder now (`open -R`). Done by Claude with the button of a recording and
      the link in the log, 2026-12-23: the file was selected
- [x] Step 3: the help named `%APPDATA%` for the settings file; see [Step 3](#step-3)
- [x] Step 4: the window belonged to an app called Flet and showed the icon of Flet (seen by the
      user). See [Step 4](#step-4); the user went on after being asked to look at it, 2026-12-23

### Step 2

- `sck.py` holds the calls to macOS, `sckrecord.py` the decisions, which are tested on every
  system with a fake screen.
- The state file has a new field `recorder`, so that `recslot status` names the recorder.
- macOS writes straight into the final MP4. If recslot is killed, the file is probably lost,
  as its index is written last. ffmpeg on Windows does not have this problem.
- macOS does not tell a minimized window from one on another desktop (Space). Such a window
  is recorded if it gives a picture. The warning while recording names both.
- The GUI offers only ScreenCaptureKit on a Mac and hides the fields for hotkeys. Its lists of
  displays and windows came with [step 4](#step-4).

To check by recording in Terminal:

- [x] The main display (10 s): the user says that it was recorded well, 2026-12-23. The mouse
      pointer was not mentioned
- [x] A window. The first try recorded Terminal: its title shows the command, and so the title
      that was looked for. Chosen from a list since then (see below): Safari was
      recorded for 15 s, and the user says that it worked, 2026-12-23. The user did not say
      whether another window was laid over it, or whether the pointer is missing
- [x] `recslot stop`: a recording planned for 5 minutes was stopped after 12 s and saved; the
      user takes it as a success, 2026-12-23
- [x] `Ctrl+C`: stopped after 11 s and saved; ffmpeg reads the file to its end, 2026-12-23
- [x] The window is closed: the recording ended after 16 s, was reported as an early end and
      saved; ffmpeg reads the file to its end, 2026-12-23
- [x] A window on another desktop: refused before the start with the reason, and no file is
      left, 2026-12-23. macOS gave no picture for the check; whether a recording itself would
      work there is not known
- [ ] A window that is moved to another desktop while it is recorded: does the picture go on,
      and is the warning ("minimized") wrong there?
- [x] A protected video: the demo of Shaka Player in Safari, inside its page, was recorded, and
      the user says that everything can be seen, 2026-12-23. So macOS does not always make such
      a video black. Which video of the demo it was, and so whether it was protected, is not
      known. A picture that is all black was not tried on the Mac; the user accepts that it is
      refused as designed

### Choosing the window

Wanted by the user on 2026-12-23, for ScreenCaptureKit and for ffmpeg on Windows (issue 29).

| Command | What recslot does |
| --- | --- |
| `--window` | Shows a list of all windows to choose from |
| `--window TITLE`, one window has it | Takes that window without asking |
| `--window TITLE`, several have it | The list has only these |
| `--window TITLE`, none has it yet | Looks for it again when the recording starts |
| Several match and nobody can choose (a script) | The only one on the screen, else an error |
| Esc in the list | Records nothing |

- The list fills the terminal and scrolls (`picker.py`), as the user wanted: arrows, Page Up and
  Down, Home and End, Enter, Esc. The frame is 100 columns wide, or as wide as a narrower
  terminal. Each column begins at a fixed place, which the terminal is told, as terminals do
  not agree on the width of emoji and some signs. Long names and titles end with `...`. `*`
  marks a window that is minimized or on another desktop.
- Where the list cannot be shown (output into a file, `TERM=dumb`), a number is asked for.
- A browser gives the title of the tab that is open, and only that tab is recorded; its other
  tabs can be heard, as sound is per program. The user looked for a video in a tab behind and
  found only the title of the open one. A note below the list says so, and the open list
  follows the windows once a second: opening the tab changes the title. A line keeps its place,
  also when its new title no longer has the words that were typed. New windows come last.
- A window whose whole title was given wins over those that only contain it.
- The program that started recslot (the terminal) is left out when a part of a title is given,
  but is in the list of all windows.
- The chosen window is remembered by its handle, so its title may change while recslot waits.
  If it was closed, the words that were typed find it again.
- The lines `CHECK` and `START` in the log name the program and the size, not the title.
- `recslot windows` prints the same list on both systems, with numbers.
- **Changed on Windows**: several matches took the window in front before; now it asks, or
  fails in a script. The GUI is not changed.
- In the code: `windowchoice.py` (matching, question, table), `processes.py` (what started
  recslot; `gui/taskbar.py` uses it too), `captureerror.py` (moved out of `ffrecord.py`).

To check:

- [x] On the Mac: the list, a number, a recording of the chosen window (2026-12-23)
- [x] On the Mac: the list in Terminal, with Japanese, emoji and long titles: the columns and
      the frame line up (a picture from the user, 2026-12-23)
- [x] On the Mac: a title in the open list changes when another tab is opened (seen by the
      user, 2026-12-23)
- [ ] On the Mac: scrolling when the list is longer than the terminal, and the mouse wheel
- [x] On a Windows PC with ffmpeg: the same, with scrolling and the mouse wheel, and that the
      terminal is left out, in Windows Terminal (PowerShell) and in the older console (command
      prompt). Done by the user, 2026-12-24
- [x] On Windows: `--window TITLE` with input from `NUL` and several matches was taken as cancelled
      (exit code 3), not as an error: `choose_window` asked `sys.stdin.isatty()`, which is true for
      `NUL`. A known issue of 0.9.0. Fixed in 0.10.0: `choose_window` asks `ConsolePrompter`, which
      knows `NUL`. Tried by Claude on a Windows PC, 2026-12-24: two matches on the screen end with
      the error; with one of them minimized, the other is recorded
- [ ] On Windows, not tried before 0.9.0: `recslot stop` while waiting, a recording with NVIDIA
      App, and the GUI

### Step 3

- **No sleep**: `power.py` runs `caffeinate -d -i` of macOS from the reservation until the
  recording is saved. It ends with recslot, even if that is killed, and `Ctrl+C` does not reach
  it. Seen in `pmset -g assertions` while a dry run waited, and gone after it. A closed lid
  still puts a MacBook to sleep; to be written in the documentation (step 7).
- **Help**: a Mac has its own texts (`cli.help_mac`) and does not show `--hotkey`,
  `--stop-hotkey`, `--yes` and `stop --force`, which only NVIDIA App needs. They are still
  accepted, as with ffmpeg on Windows. The texts on crop and resize follow in step 5.
- The settings are in `~/.config/recslot/config.toml`, the state in `~/.local/state`.
- `--start` and `--end`: a dry run began and ended at the given seconds.

To check by recording in Terminal:

- [x] A reservation with `--start` and `--end` a few minutes ahead: began and ended in time
      (19:17:00 to 19:18:00), 2026-12-23
- [x] The display stays on while recslot waits longer than the time set for it: 12 minutes with
      10 set, seen by the user, 2026-12-23. The sleep of the Mac itself was not tried alone, as
      another program held it off too
- [x] `recslot windows`: displays and windows are listed, 2026-12-23
- [x] `recslot run --help`: a long Japanese text ran over the right edge and went on at the very
      left, as argparse counts a Japanese character as one column. `helptext.py` breaks lines by
      their real width now, on Windows too, and `-h` is explained in Japanese. The new output, sent by the user, is right, 2026-12-23

### Step 4

- **What to record**: the form lists the displays and windows of the Mac, with the same calls
  as `recslot windows`, once a second. recslot leaves out its own window.
- A window that is minimized or on another desktop can be chosen, unlike on Windows: a window
  in full screen has a desktop of its own, so it is never on the screen together with the form.
  A note asks to have it on the screen when the recording starts.
- Without the permission the form says what to allow, and macOS is made to ask only once.
- The sound of everything is called "the whole Mac". The hint on the list of windows says that
  only the open tab of a browser is recorded, on Windows too.
- Seen in the real window in dark mode: the display, the 11 windows, the note and how it goes.

- **Name and icon**: `macapp.py` copies the Flet app to `~/Library/Caches/recslot`, gives the
  copy recslot's name and icon, signs it again and lets Flet open it (`FLET_VIEW_PATH`). The
  original is not changed. If it fails, the window is that of Flet as before. macOS reports the
  app as recslot with the new icon, 2026-12-23. Old copies stay after an update of Flet.

To check by the user in the GUI:

- [x] Record a window chosen from the list. Done by Claude at the user's request, 2026-12-23:
      Safari for 10 s; the file is 10.06 s long and ffmpeg reads it to its end
- [x] A window in full screen: chosen with the note, then shown before the recording started.
      Done by Claude with TextEdit, 2026-12-23: 10 s, read to the end. The desktop was changed
      meanwhile and the recording went on, with a warning
- [x] Record a display from the GUI. Done by Claude, 2 s, 2026-12-23

The first two files were silent, as nothing was playing, and nobody looked at the pictures.

Found by this, and changed:

- **Lost answers**: `recslot windows` failed with "no answer within 60 s" while the GUI was
  open. While a Python program that has used ScreenCaptureKit is still open, even an idle one,
  others often get no answer, and a recording may never begin (macOS 27.2; alone, none of 289
  calls was lost). Probably macOS takes programs with the same executable for one; that is a
  guess. Changed:
  - The lists come from `CGWindowListCopyWindowInfo` and `CGGetActiveDisplayList`, which gave
    the same windows and lost nothing.
  - ScreenCaptureKit is used only in a helper process (`sckhelper.py`) that ends with the
    recording, so the GUI never keeps it busy. A helper that hangs is replaced once. If recslot
    is killed, the helper should end the recording and complete the file; tested with a made up
    screen only.
  - If macOS does not answer the check before the start, recslot records without it and logs a
    warning.
  - Checked: three recordings of 2 s beside a program that had recorded and stayed open.
- **The warning while recording** said "minimized" for a window on another desktop. It names
  both on a Mac now.
- With a Japanese input method on, digits typed in the form are wide ("１０"), and were refused.
  They are read like plain ones now, in the command too and on Windows, as the user decided on
  2026-12-23. A recording started from the GUI with "５ｓ" worked, and
  "１０ｓ" typed with the Japanese input method was no error.

### Step 5

- **Usual method**: VideoToolbox decodes and encodes, the CPU crops and resizes in between,
  and the audio is copied. ffmpeg's `crop` leaves frames on the GPU uncropped, so they
  cannot stay there. Decoding on the CPU was faster (2.7 s instead of 4.5 s for 10 s of
  2940x1912 at 60 pictures a second) but took 13.7 s of CPU time instead of 1.8 s.
- **If that fails**, or with `--method legacy`: the CPU does everything, with libx264.
- **Quality**: `--crf` keeps its scale. By VMAF, 18, 23 and 28 of libx264 are close to 65, 55
  and 45 of VideoToolbox, on two made-up videos.
- **Size**: the H.264 encoder stops at a width of 4096; wider results become H.265.
- `--nvenc-preset` is not in the help on a Mac. The commands on Windows are unchanged.

Checked by Claude on 2026-12-23 with made-up videos and the real commands: a fixed area with
odd edges, resizing in the same pass, `auto`, the CPU alone, a video 5120 wide, uneven frame
times (the same in the result), sound and color tags; and in the queue that the GUI uses,
progress and cancelling. Then in the GUI, started by a script instead of the mouse: processing
a video, and a reservation of 12 s with a crop preset and a width, processed after the
recording. Two real recordings kept the time of every frame, after `-enc_time_base demux` was
added: without it ffmpeg moved the frames by up to 9 ms. The commands on Windows do not have
it.

Checked in the GUI on 2026-12-23, as the user asked, with a copy of a real recording of a browser
window (10 s, 1148×1716): "Auto detect" found the video exactly, the area was saved as a preset and
the recording was cropped to 1148×646. Nothing else is in the picture and no corner is black. All
348 frames have the same times as before, the sound is copied bit for bit and starts at the same
time, and the picture is hardly different from the original side by side (SSIM 0.971, VMAF 87 at
the default quality). Not done: listening to it, and resizing this recording.

`/status` on Discord, reported by the user on 2026-12-23: with recslot open on a Mac and on
Windows, only Windows answers. Discord lets one bot connect twice. With made-up ids the Mac
builds its answer; if another recslot was first, Discord refuses the second one (code 40060).
That this is the cause is not confirmed yet. During the reservation above, the report that
`/status` sends said in turn: waiting, recording (with the size of the file), saving,
processing, and nothing reserved with the last result. Nothing was sent to Discord.

### Step 6

- **The choice**: "Mute the Mac while recording" in the GUI, `--mute` / `--no-mute`, and
  `mute = true` in `[recorder]`. Off by default, and refused as an option on Windows.
- **How**: a process of its own (`macmute.py`) mutes the output device through CoreAudio once
  the recording has begun, and waits. When its pipe closes it puts the sound back, so that
  also happens if recslot is killed. A device without a mute switch gets the volume 0.
- **What it leaves alone**: a Mac that was muted before stays muted; sound turned on by hand
  while recording stays on. A device that is plugged in meanwhile is muted too.
- **If it cannot mute**, or the sound may not be back, the log has a warning and the recording
  goes on.

Checked by Claude on 2026-12-23 on the Mac, without recording: a normal end, a killed recslot,
SIGTERM, a Mac that was silent already, and the sound turned on by hand. Checked by the user on
the same day: 15 s of the whole display with `--mute`, while Apple Music and a video in Safari
played; the recording has the sound of both. Not checked: headphones, a display with speakers,
and the choice in the window.

### Step 7

- **CI**: the tests run on `macos-latest` too, with Python 3.14 only, as runners with macOS can
  be long in coming (decided by the user on 2026-12-23). The first run passed: 1770 tests.
  From the evening of 2026-12-23 no runner came, and the runs were cancelled after 15 minutes. The
  user decided on 2026-12-24 to merge with the tests run on their Mac, and that the job on macOS is
  not required: `test-macos` is not part of `ci-ok`. After the merge the tests on GitHub's macOS
  passed on `main` (`6a75902`), the code of version 0.9.0. Look at that job before a release.
  From 2026-12-24 the job runs on `macos-26-intel`: GitHub is short of Apple silicon. In a trial
  that day the Intel labels got a runner within a minute 9 times out of 9, `macos-latest` and
  `macos-15` 2 times out of 5, one of them after 12 minutes. `continue-on-error` does not help:
  the run still fails when no runner comes. Nothing is tested on Apple silicon by GitHub
  meanwhile.
- There is no installer for a Mac: it is installed with uv, from version 0.9.0.

- **Documentation by feature**: the user did not want the Mac added as a page of its own. That
  page is gone. Every page says once what is the same, and where a requirement or a feature
  differs, what holds "On Windows" and "On macOS", in both languages and both READMEs
  (decided 2026-12-23).
- **Versions**: the window showed "Windows" and the version of the kernel on a Mac, found by the
  user on 2026-12-23. It names macOS with its own version now.
- **Pictures and videos**: the pages show macOS beside Windows, in both languages: the window
  while it records, a window chosen in the form, the log, the settings, the versions, the crop
  area, and videos of a reservation (really recorded), of choosing the area and of processing.
  The files are called `mac-*`. They show made-up data and a sample video only.

**Black corners** (decided by the user on 2026-12-23): a recorded window has black corners, because
a recording is a rectangle and windows on macOS have rounded corners. This is how macOS works and
not a fault, so recslot does not change it. The options of ScreenCaptureKit that were tried only
change the color outside the corners. Cropping keeps what is in the frame, so with a video that
reaches the edge of its window (seen with ffplay) the lower corners stay black. On a Mac, the crop
area dialog says why, and to draw the frame a little inside, save it as a preset and crop with it.
The documentation says the same, and its example uses `1248:702:16:64`. A video inside a web page
does not touch the corners (seen with a `<video>` tag in WebKit), and a window in full screen has
none.

Taking them showed four faults, which are fixed:

- **A recording that ends unnoticed**: when two programs of the same executable record, macOS
  (27.2) finishes the files of both when one of them stops. It gives no error, so recslot went on
  waiting while nothing was recorded. It now ends the reservation as "ended early" and keeps the
  file. Seen with two recordings from Python; whether another app can cause it is not known.
- **The crop area dialog** was taller than the screen of a MacBook, so the name of the preset was
  cut. The size of the screen was only known on Windows.
- **Paths**: an error and the notice about a saved preset showed the home folder with the user
  name. They show the variable now, on Windows too.
- **`$HOME` in the form**: a folder to move to, or a video to process, may now be typed with
  `$HOME` on a Mac, as the window shows it.

Seen by the user on 2026-12-23: the text over the field for the sound. Left for later, as the
user decided: how processed videos look, and `/status` with recslot closed on Windows.

## Handover to a session on the Mac

From 2026-12-23 this branch is worked on from the Mac only, so that two sessions never
change the same files. The Windows PC keeps `main`. This file is the only handover:
the notes and settings of the Windows PC are not in the repository.

### Rules

- Talk to the user in Japanese. Code, comments, commits, issues and pull requests are in
  English.
- Commits start with a gitmoji (see `git log`) and are pushed to this branch. The pull
  request stays a draft. Never merge, release or publish.
- Do not say that something works before it was seen on the Mac. Say what is unchecked.
- Windows must behave as before. The Windows tests run in CI for every push.
- Never commit recordings, pictures of the screen, window titles, tokens, the settings file
  or the user name in a path. Install the hooks, which check for that.
- Do not open the user's recordings. Record only with their agreement, as the display shows
  everything on it.
- The program that starts recslot needs the permission for screen recording. Terminal has
  it. The Claude app would need its own, so ask the user to run recordings in Terminal.
- Write results and decisions here, and tick the steps.

### Set up

Install the environment with everything the GUI needs:

```sh
uv sync --all-extras
```

Install the hooks:

```sh
uv run prek install
```

Run the tests:

```sh
uv run pytest -q
```

Open the GUI:

```sh
uv run recslot-gui
```

### Where things are

| File in `src/recslot` | On a Mac |
| --- | --- |
| `runner.py`: `DirectRecorder` | The interface for the new recorder. No change expected |
| `ffrecord.py`: `FfmpegRecorder`, `CaptureOptions`, `CaptureError` | The Windows recorder, the model for the new one. Stays for Windows |
| `cli.py`: where `FfmpegRecorder` is made (`direct = ...`) | Choose the recorder by system |
| `config.py`: `RECORDERS` | `nvidia` and `ffmpeg` are for Windows. A Mac has one recorder; its name is to be decided |
| `config.py`, `state.py`: folders | Without `APPDATA` they use `~/.config` and `~/.local/state`. Decide whether to use `~/Library` |
| `config.py`: the folder for recordings | `~/Videos/recslot`; on a Mac `~/Movies/recslot` |
| `screens.py` | Lists windows and displays; needs a version for the Mac |
| `power.py` | Keeps the PC awake; `caffeinate` on a Mac, as in the trial |
| `state.py`: `is_process_alive` | Has a branch for other systems; check it |
| `capture.py`, `detect.py`, `holders.py`, `sender.py`, `foreground.py` | Only for hotkeys and NVIDIA App. Not needed |
| `loopback.py`, `childjob.py` | Not needed: ScreenCaptureKit records the sound and has no child process |
| `prompt.py` | Reads keys from the console; check it |
| `crop.py` | NVENC and cuvid; `h264_videotoolbox` on a Mac |
| `gui/taskbar.py`, `gui/window.py` | Windows only, and skipped elsewhere; check the window |
| `gui/recorder_view.py`, `gui/session.py`, `gui/app.py` | The choices of the recorder |

pyobjc becomes a dependency with the marker `sys_platform == 'darwin'`. Import it only
where it is used, so that Windows and the tests never need it.

### What the trial showed about the API

- Wait for `recordingOutputDidFinishRecording_` before using the file: its index is written
  last.
- Keep a reference to the delegate, as macOS does not.
- Sizes are in points. Multiply by `pointPixelScale` and round to even numbers.
- A window filter needs `NSApplication.sharedApplication()` in a program without a window.
- -3815 means that the window is gone: save, and report an early end. Other errors are
  failures.

### Check in the GUI

- [x] It opens, in light and dark mode, and all texts fit (Japanese and English). By Claude: the
      form and the settings; the name of the automatic language was cut in English, shortened
- [x] The list of windows follows windows that open and close. By Claude. A window that was opened
      again must be chosen again; the message says so now
- [x] Reserve, wait, record and stop, with a display and with a window. By Claude
- [x] Stop by hand; close the window that is recorded; close recslot while recording. By Claude:
      the file was saved each time and ffmpeg read it to its end; no process was left
- [ ] Errors can be read and closed: no permission, no window, no space. By Claude: a closed
      window, and a folder that cannot be made. Not tried: no permission, a full disk
- [x] The Mac does not sleep while recslot waits or records. macOS lists the block while it
      records from the GUI, and not after it; the user saw it wait 12 minutes in a terminal
- [x] Settings are kept after a restart. By Claude, with an event to notify
- [ ] Recording for an hour

The checks by Claude on 2026-12-23 used a config file and a folder of their own, and no Discord.
macOS puts a button for sharing over the buttons of a window while it is recorded. It is in the
picture too; the documentation says so. The field for the sound says that every source is recorded, as
the user asked.
