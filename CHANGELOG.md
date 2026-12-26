# [v0.11.0](https://github.com/7rikazhexde/recslot/compare/v0.10.0...v0.11.0) (2026-12-26)

## 🌟 Highlights

### ⚠️ Do this after the update (Windows, with Discord notifications)

Earlier versions saved the webhook URL and the bot token in the user environment variables, where every program you start gets a copy. recslot now keeps them in the Credential Manager. The old values still work, but stay in the environment variables until you do this:

1. In the settings of the GUI, choose "Move to the Credential Manager" under "Values left in environment variables", and press **Save**.
2. Restart the computer.

If someone else may know a value, make a new one in Discord and save that in the settings instead.

### ✨ New

- **Linux (Ubuntu 24.04 and later):** the window, the CLI, recording, cropping and resizing. Recording uses ffmpeg, with Wayland and with X11.
- **WSL2:** cropping and resizing. Recording is not supported there.
- **Links in the terminal:** click the path of a finished video to see it selected in its folder (Windows Terminal, and Terminal of macOS with the address on the line below the path). Other terminals open the folder. The video is never played.
- **`recslot show`:** does the same for the last finished video.

### 🔒 Security

- **Discord secrets on Windows:** saved in the Credential Manager, for this computer only.
- **Windows and macOS:** recslot no longer passes a saved secret on to ffmpeg and the other programs it starts.

The [documentation](https://7rikazhexde.github.io/recslot/) has the steps for Ubuntu, Discord and the terminal.

## ✨ New Features

- ✨ [`13c29cc`](https://github.com/7rikazhexde/recslot/commit/13c29cc02914e708c3874d2e7cbe7503db4ac25b) Record on Linux, with X11 and with Wayland (#40)
- ✨ [`2fcbc0b`](https://github.com/7rikazhexde/recslot/commit/2fcbc0ba27610bd7ad2eeff2a147dbb8c3455024) Show a finished video in its folder from the terminal (#42)

## 🔒 Security and Privacy

- 🔒 [`a53f6bf`](https://github.com/7rikazhexde/recslot/commit/a53f6bf75930549e054f00c90d40346478ea3567) ️ Keep the Discord secrets out of the environment variables on Windows (#43)

## 📝 Documentation

- 📝 [`ec5e02d`](https://github.com/7rikazhexde/recslot/commit/ec5e02d05d096486293bb72df2684efb7b7d6b90) Record the 0.10.0 release and remove the old upload script (#39)

## ✅ Tests

- ✅ [`22603c8`](https://github.com/7rikazhexde/recslot/commit/22603c802e12f69865db95a4affb73121123038b) Let no test depend on how fast the computer is (#41)

# [v0.10.0](https://github.com/7rikazhexde/recslot/compare/v0.9.0...v0.10.0) (2026-12-25)

## 🌟 Highlights

### 🐛 Fixed

- **Recordings that were too short (ffmpeg on Windows):** when the picture stood still at the end and the window changed just after the stop, the still part at the end could be missing from the saved file. This also affects 0.9.0.
- **`--window TITLE` with input from `NUL`:** when several windows match, recslot now ends with an error instead of treating it as cancelled. This was the known issue of 0.9.0.

### ✨ New

- **Crop frame:** after drawing the frame, move it, drag its edges and corners, or use the arrow keys.
- **Black part of the picture:** recslot warns when a part of the picture is black, as a protected video in a browser is. The recording goes on.
- **Free disk space:** recslot warns when the disk looks too small for the recording, when reserving and while recording.

Both warnings appear in the log and the GUI, and on Discord if notifications are set up. They are estimates, so nothing is stopped.

## ✨ New Features

- ✨ [`ced2cac`](https://github.com/7rikazhexde/recslot/commit/ced2cace6fd12a1ef9148d174ebb187fba07f583) Warn when the disk is too small for the recording (#37)
- ✨ [`edd190a`](https://github.com/7rikazhexde/recslot/commit/edd190aafb8b1debc6d9c98e25824a4297ae588c) Adjust the crop frame, and warn when a part of the picture is black (#36)

## 🐛 Bug Fixes

- 🐛 [`930cee5`](https://github.com/7rikazhexde/recslot/commit/930cee5ddec48f77e9fe432f3f993ad5621538b7) End with an error when several windows match and the input is NUL

## 📝 Documentation

- 📝 [`f7e38a8`](https://github.com/7rikazhexde/recslot/commit/f7e38a86bb542edd6336d3ab8d63b70e112577ac) Name 0.9.0 in the docs and describe its changed behavior
- 📝 [`454b32a`](https://github.com/7rikazhexde/recslot/commit/454b32ad66cda3ce9ddcded1101dce726302b9f5) Show what stays on the PC and where recslot connects
- 📝 [`55c4837`](https://github.com/7rikazhexde/recslot/commit/55c483755f47cb23e6f78b2f8a8a74b8897bdb59) Name inside and outside in the title of the connections diagram
- 📝 [`65920b3`](https://github.com/7rikazhexde/recslot/commit/65920b35f2eeb05243dd530871ac611fd34f019e) Name the page Privacy Policy, with a contact and a date
- 📝 [`7fd654b`](https://github.com/7rikazhexde/recslot/commit/7fd654bff78ce711ca60a11a4203a8aa0f93421a) Move the policy to privacy-policy and add the X account
- 📝 [`1bb9401`](https://github.com/7rikazhexde/recslot/commit/1bb940145231662078f7cc0356c87ecd4a64a221) Take questions about the policy as direct messages on X
- 📝 [`0c6ff42`](https://github.com/7rikazhexde/recslot/commit/0c6ff423acfe6964f706463b473a1330bdf225f6) Take inquiries about the project as direct messages on X
- 📝 [`c4eef60`](https://github.com/7rikazhexde/recslot/commit/c4eef605a4b684a01273b3b92d9d0e235623dd1e) Ask for a direct message in the contact section
- 📝 [`1cc1d87`](https://github.com/7rikazhexde/recslot/commit/1cc1d87ecad5908bffc4fb8e0d2ccf8b1465e553) Link the Privacy Policy in the README
- 📝 [`07d9943`](https://github.com/7rikazhexde/recslot/commit/07d9943041680042fdb243e75c58568def92d003) Describe the policy in the README with the title of its diagram
- 📝 [`f56a189`](https://github.com/7rikazhexde/recslot/commit/f56a189cc8cbf81b9bd40c406dd488ea7fcd5825) Record that the fix for input from NUL works on Windows
- 📝 [`00fb981`](https://github.com/7rikazhexde/recslot/commit/00fb981bf6f0b94503149f7465eb6f814e86272d) Say why the macOS tests in CI run on an Intel Mac
- 📝 [`2b9a062`](https://github.com/7rikazhexde/recslot/commit/2b9a06208c9e2059db3011a0dd4c99fcce68d437) Plan the support for Linux

## ✅ Tests

- ✅ [`3be981c`](https://github.com/7rikazhexde/recslot/commit/3be981cc006c0b8e868d19a3de963e687389cf35) Wait for the recording before the tests stop it

## 👷 CI

- 👷 [`7d31acf`](https://github.com/7rikazhexde/recslot/commit/7d31acf9e7afe73b7d0384e4530f73128c3eda67) Publish to PyPI from GitHub Actions without a stored token
- 👷 [`91b2609`](https://github.com/7rikazhexde/recslot/commit/91b260962ebb4eb16e617241763d50b64fb73fbd) Test on an Intel Mac, as GitHub is short of Apple silicon

# [v0.9.0](https://github.com/7rikazhexde/recslot/compare/v0.8.0...v0.9.0) (2026-12-23)

## ⚠️ Changed behavior on Windows

`--window TITLE` no longer takes the window in front when several windows match.

- In a terminal, recslot shows a list of the matching windows to choose from.
- Where no list can be shown, such as in a script, the only match on the screen is recorded. If several are on the screen, recslot ends with an error.
- **Known issue:** with input from `NUL` (`< NUL`), several matches are treated as cancelled (exit code 3), and nothing is recorded.

In scripts, give a title that matches only one window.

## ✨ New Features

- ✨ [`dcae2a5`](https://github.com/7rikazhexde/recslot/commit/dcae2a57da5eceabd515f35d60b5b275bdb4739f) Record a Mac with ScreenCaptureKit
- ✨ [`f95c9cb`](https://github.com/7rikazhexde/recslot/commit/f95c9cbdffb9912352cd20d50bafaf4f2f8da8db) Choose the window to record from a list
- ✨ [`3a11f7f`](https://github.com/7rikazhexde/recslot/commit/3a11f7fde279346ea28440c3502a7f5bedf8be1c) Choose the window in a list that scrolls
- ✨ [`4a6a9ba`](https://github.com/7rikazhexde/recslot/commit/4a6a9ba745005fdd304060f80edd176667309dba) Let the open list follow the windows
- ✨ [`c8d33dc`](https://github.com/7rikazhexde/recslot/commit/c8d33dc3964ab4c7d94ced441177c406abd7fba4) Keep a Mac awake and give it its own help
- ✨ [`e6af770`](https://github.com/7rikazhexde/recslot/commit/e6af770c43ac4e7a256204ed67e31bcb8dbd4217) List the displays and windows of a Mac in the GUI
- ✨ [`f36bffb`](https://github.com/7rikazhexde/recslot/commit/f36bffb4ef3891efe610df13cbc28ff9ced761d8) Give the window its own name and icon on a Mac
- ✨ [`3b9fc77`](https://github.com/7rikazhexde/recslot/commit/3b9fc77f74957e0d6fa5288cffdad8aedd7aaf9b) Show recordings in the Finder on a Mac
- ✨ [`85585ec`](https://github.com/7rikazhexde/recslot/commit/85585ecf33ff73c39041b7cd427e4ec0dbb1466a) Use words for a Mac, and read full-width times
- ✨ [`0698f81`](https://github.com/7rikazhexde/recslot/commit/0698f8161ff713519105cf16bca87558601d0251) Follow the language of macOS, and take --lang in recslot-gui
- ✨ [`f8e44a6`](https://github.com/7rikazhexde/recslot/commit/f8e44a6a5ca009ad0544607827023875c955efcf) Keep the webhook URL and the bot token in the keychain on a Mac
- ✨ [`aa1a212`](https://github.com/7rikazhexde/recslot/commit/aa1a2124704363a24d3d8736d3df861d364722e8) Say that the sound of a Mac holds every source
- ✨ [`35eb515`](https://github.com/7rikazhexde/recslot/commit/35eb515bcabe41c21fa6419fd2c90f8cddd18229) Crop and resize with VideoToolbox on a Mac
- ✨ [`69ff4ce`](https://github.com/7rikazhexde/recslot/commit/69ff4ceb15970f4b115911a56df31e64dd8e24a0) Mute a Mac while recording, as a choice
- ✨ [`c5d7812`](https://github.com/7rikazhexde/recslot/commit/c5d78129bda0100f83994ec404daa291ff2dcda4) Explain the black corners in the crop area dialog on a Mac

## 🐛 Bug Fixes

- 🐛 [`81ae437`](https://github.com/7rikazhexde/recslot/commit/81ae437db9278434176c74d915578f6c82d035a4) Open the GUI and pass the tests on a Mac
- 🐛 [`0f4b4d7`](https://github.com/7rikazhexde/recslot/commit/0f4b4d7368e5f1c4da4c553aef50906ba2ef35fd) Choose folders and videos with the dialogs of macOS
- 🐛 [`0a4b5e4`](https://github.com/7rikazhexde/recslot/commit/0a4b5e41f366fec905fad08db107ec67fb4b0998) Show the dialogs of macOS in the language of recslot
- 🐛 [`d456959`](https://github.com/7rikazhexde/recslot/commit/d456959f5feec920622aee59bbee6c3a857f71ab) Ask for folders with a small app that knows Japanese
- 🐛 [`36601a8`](https://github.com/7rikazhexde/recslot/commit/36601a8be922c85b5be04cdcd6f10728a9d23f04) Do not record the terminal that shows the command
- 🐛 [`05ea592`](https://github.com/7rikazhexde/recslot/commit/05ea5927db34e58336797f85420ca3956d4fb58b) Try again to delete a state file that is busy
- 🐛 [`490f9a7`](https://github.com/7rikazhexde/recslot/commit/490f9a70a05ee54e61f7f61fc37b39f76d579bff) Break the lines of the Japanese help by their real width
- 🐛 [`ee7a559`](https://github.com/7rikazhexde/recslot/commit/ee7a55994a0424ed53cacad1a8b6210328366f98) Record in a process of its own on a Mac
- 🐛 [`4010002`](https://github.com/7rikazhexde/recslot/commit/40100023015f85f659ea1cbd0fcd075a2ab9d444) Keep the exact time of each frame when a Mac crops and resizes
- 🐛 [`e34a326`](https://github.com/7rikazhexde/recslot/commit/e34a326ae8df9b8c85e95dca0bbf17e00b396115) Name the real system and its version in Versions on a Mac
- 🐛 [`d8ed482`](https://github.com/7rikazhexde/recslot/commit/d8ed482b4bdafbfe0f7d51e3680664b940b69158) Notice a recording that macOS ends, and hide the home folder in messages

## 🔒 Security and Privacy

- 🔒 [`dcb6c3a`](https://github.com/7rikazhexde/recslot/commit/dcb6c3a29ed244b01580fd342d69903b93a86503) Override css-select and domutils in the docs site
- 🔒 [`cab8a95`](https://github.com/7rikazhexde/recslot/commit/cab8a95d7dd0f20eaf349d43444ae0338011b753) ️ Mask the webhook URL in every error of a notification

## 💄 UI and Style

- 💄 [`066bbfe`](https://github.com/7rikazhexde/recslot/commit/066bbfede0beaa96eec62664ca2348046d1c5fbe) Show the macOS dialogs as wide as the Windows ones in the docs

## 📝 Documentation

- 📝 [`267761d`](https://github.com/7rikazhexde/recslot/commit/267761d970fd9ea9c3641b5f66171ab44cbf3717) Keep the work on macOS on its own branch
- 📝 [`7f535b9`](https://github.com/7rikazhexde/recslot/commit/7f535b94b0bb0f10e648ae2659250e6eb55e0fb0) Record the first results on a real Mac
- 📝 [`42cae9a`](https://github.com/7rikazhexde/recslot/commit/42cae9a518e0d1d918c83124f735442767770a09) Record what happens when a window is closed or minimized on a Mac
- 📝 [`a3f90bd`](https://github.com/7rikazhexde/recslot/commit/a3f90bd3751063623d3daf75904acec5dbb397bf) Settle the frame rate and the limitation on resizing on a Mac
- 📝 [`29dbe58`](https://github.com/7rikazhexde/recslot/commit/29dbe58e42d162b3cc9460bfba9a6c298fd6f026) Hand the work on macOS over to a session on the Mac
- 📝 [`00d4fab`](https://github.com/7rikazhexde/recslot/commit/00d4fabd9b2a85978266487cb059de69c88b6e98) Describe how the window to record is chosen
- 📝 [`b584187`](https://github.com/7rikazhexde/recslot/commit/b584187bf993bccf68f098079b38f173509775b1) Record that a window chosen from the list was recorded
- 📝 [`9a3e795`](https://github.com/7rikazhexde/recslot/commit/9a3e7952a8c10ddbfdd12b08cd232f079f557015) Record that the list lines up in Terminal
- 📝 [`2e2240d`](https://github.com/7rikazhexde/recslot/commit/2e2240de4287857025b5bfb71d6ba805215dff48) Record that recslot stop ends a recording on a Mac
- 📝 [`f90662c`](https://github.com/7rikazhexde/recslot/commit/f90662ca9a17e23e687b3f457d16b6a6e0def9a9) Record that Ctrl+C ends a recording on a Mac
- 📝 [`cb609ce`](https://github.com/7rikazhexde/recslot/commit/cb609ce71d6e36200f2d1756e7d9a1b5ab7f1d27) Record what a closed window does on a Mac
- 📝 [`b1bcab1`](https://github.com/7rikazhexde/recslot/commit/b1bcab175c6b0baa6530c2ae1517df4192d39437) Record what a window on another desktop does on a Mac
- 📝 [`7f6c6d7`](https://github.com/7rikazhexde/recslot/commit/7f6c6d7b26a605ad181d44aea59be4e3d402e15a) Record that the open list follows the tabs on a Mac
- 📝 [`ae955cd`](https://github.com/7rikazhexde/recslot/commit/ae955cd24f7d509a9efb9478b0c7dd56c728cb55) Record the notification sent from a Mac
- 📝 [`eed15b8`](https://github.com/7rikazhexde/recslot/commit/eed15b87a9e139a738715c51676cb43e68d057e5) Record that the bot connects from a Mac
- 📝 [`98d9dc0`](https://github.com/7rikazhexde/recslot/commit/98d9dc0ce806436f0a5cf65e567777b84201eec0) Document the use on a Mac and test on macOS in CI
- 📝 [`686d840`](https://github.com/7rikazhexde/recslot/commit/686d840cd22641270e175905b3435f53ffc1a5f0) Record the muted recording and the first CI run on macOS
- 📝 [`9595327`](https://github.com/7rikazhexde/recslot/commit/9595327bfc5e1cda96dd0160081884dcdf98ac82) Describe Windows and macOS side by side in every page
- 📝 [`64bb5af`](https://github.com/7rikazhexde/recslot/commit/64bb5af296959c50d4ca33a245a146d54a82b770) Show macOS in pictures and videos beside Windows
- 📝 [`2e722ed`](https://github.com/7rikazhexde/recslot/commit/2e722eda7104b2ebcec07792b1f0f39e44b6dd4e) Describe why recorded windows have black corners on macOS
- 📝 [`54782d1`](https://github.com/7rikazhexde/recslot/commit/54782d1a5675ed8d1176d3b0eac6cd545a1d9252) Plan how to adjust the crop frame after drawing it
- 📝 [`ce72a39`](https://github.com/7rikazhexde/recslot/commit/ce72a39fa9e4af9029d0c040f88b432edad2989b) Name macOS in the badge and the package description
- 📝 [`ff99856`](https://github.com/7rikazhexde/recslot/commit/ff99856357798d388d7a443bf03723d2535f5041) Record the check of cropping a real recording on a Mac

## 👷 CI

- 👷 [`a4896dd`](https://github.com/7rikazhexde/recslot/commit/a4896dd0369ef146c32df9b78ab26b663fb0a3dc) Publish a release only when its files are attached and attested
- 👷 [`e04704c`](https://github.com/7rikazhexde/recslot/commit/e04704c082bc1a7115f73d8c7d23a4a90bff9e21) Test on macOS with Python 3.14 only
- 👷 [`6a75902`](https://github.com/7rikazhexde/recslot/commit/6a759027103d1f9072a438404790b0a9c6c3d819) Do not require the tests on macOS for a merge

# [v0.8.0](https://github.com/7rikazhexde/recslot/compare/v0.7.1...v0.8.0) (2026-12-22)

## ✨ New Features

- ✨ [`f5b7287`](https://github.com/7rikazhexde/recslot/commit/f5b72876583456a5388e16fb26a3c72c3fd486ac) Record a window or a display with ffmpeg
- ✨ [`f648ad3`](https://github.com/7rikazhexde/recslot/commit/f648ad34d46ab5a6cbddff7aa5f5bce861fd21b7) Show the recorder in the status
- ✨ [`bcb7217`](https://github.com/7rikazhexde/recslot/commit/bcb7217b18d41319d383042857994fd8e41843b5) Let the error in the window be closed
- ✨ [`be0f72c`](https://github.com/7rikazhexde/recslot/commit/be0f72c915b331a5e93687d1dd936e79a9c65ce5) Say in the form that sound is per program

## 🐛 Bug Fixes

- 🐛 [`979163a`](https://github.com/7rikazhexde/recslot/commit/979163ae11f161ad7e9ae1d297dba4af460b76fe) Keep the reason for a past start time current

## 🎨 Code Structure and Format

- 🎨 [`afe6109`](https://github.com/7rikazhexde/recslot/commit/afe6109d26be7897b77dcd2f00455eef47dd2055) Show the note on sound when the pointer is on its field

## 📝 Documentation

- 📝 [`29af315`](https://github.com/7rikazhexde/recslot/commit/29af31577494609933989b4458258ba38bbf9f3e) Show 0.7.1 in the About and Versions pictures
- 📝 [`bd07b1d`](https://github.com/7rikazhexde/recslot/commit/bd07b1d66d6eeba46d39b5b0f67d950b1e1dd6e1) Say that a start time up to 60 seconds ago still records
- 📝 [`45dafbd`](https://github.com/7rikazhexde/recslot/commit/45dafbd1eb8632cc3b99aa9f4239541f863ea6ab) Show how start and end times are read, with a diagram
- 📝 [`ba3093d`](https://github.com/7rikazhexde/recslot/commit/ba3093df575a2050f695df515325a955b0a7e7cf) Draw the start and end time rules in one style
- 📝 [`83c8192`](https://github.com/7rikazhexde/recslot/commit/83c8192718ef17e5e12cd41dfa4f416717096fd3) Show every start and stop combination in the time diagram
- 📝 [`5a35434`](https://github.com/7rikazhexde/recslot/commit/5a354347c22859b2db4cc6b9c66e87c432b99fd2) Record the remaining window checks of issue 16
- 📝 [`c7ecd0c`](https://github.com/7rikazhexde/recslot/commit/c7ecd0c2b91c7b9af314bcf95629563a748f0533) Settle the scope of the recorder choice in issue 29
- 📝 [`3c71d53`](https://github.com/7rikazhexde/recslot/commit/3c71d53b02edc63c82d5ddc61c44375b6c908525) Describe recording with ffmpeg
- 📝 [`eb44ad7`](https://github.com/7rikazhexde/recslot/commit/eb44ad7749e1e090ba2bb1652c337bd92a9f68b6) Say that sound is recorded per program
- 📝 [`e5d3f4a`](https://github.com/7rikazhexde/recslot/commit/e5d3f4aae5605aa0ef1fc2e142f6341aecfc1156) List the sound of one window as a limitation
- 📝 [`032d545`](https://github.com/7rikazhexde/recslot/commit/032d54561530e79e1c7ec4a0c1b824a336e1ca71) Add issue 33 on videos that are black in a part of the picture

## ⬆️ Dependency Upgrades

- ⬆️ [`5dec5b3`](https://github.com/7rikazhexde/recslot/commit/5dec5b31c3d1cad7d86d47a006f8d2550ed0fcef) Bump actions/upload-pages-artifact
- ⬆️ [`0665964`](https://github.com/7rikazhexde/recslot/commit/0665964d14454875e53a3564de4546939f870a06) Bump ruff from 0.17.7 to 0.17.8 in the dependencies group

# [v0.7.1](https://github.com/7rikazhexde/recslot/compare/v0.7.0...v0.7.1) (2026-12-21)

## 🐛 Bug Fixes

- 🐛 [`45076bf`](https://github.com/7rikazhexde/recslot/commit/45076bfc07df388722f1379e87832f9304b08066) Keep a run going when the state file is being read

## 📝 Documentation

- 📝 [`3c6a2d6`](https://github.com/7rikazhexde/recslot/commit/3c6a2d69c423c7508f8b6748bc8e9ea7aefc0932) Show 0.7.0 in the docs pictures and videos, and plan more recorders

## ✅ Tests

- ✅ [`24e762c`](https://github.com/7rikazhexde/recslot/commit/24e762ce267ba9483161387c50b49eb19b7e4aca) Describe every test file and test

# [v0.7.0](https://github.com/7rikazhexde/recslot/compare/v0.6.1...v0.7.0) (2026-12-21)

## ✨ New Features

- ✨ [`928b2bc`](https://github.com/7rikazhexde/recslot/commit/928b2bc3cf21685b85695079e883c0609362c2e1) Take the recording folder from NVIDIA App, and show it as a link

# [v0.6.1](https://github.com/7rikazhexde/recslot/compare/v0.6.0...v0.6.1) (2026-12-21)

## 🐛 Bug Fixes

- 🐛 [`5d3e54c`](https://github.com/7rikazhexde/recslot/commit/5d3e54c6b39d384e4ffc90b24671fb2cc42d1601) Send notifications again after network errors, and find recordings in the output folder

## 📝 Documentation

- 📝 [`ecc6609`](https://github.com/7rikazhexde/recslot/commit/ecc660934ee248940ad1292f98dc6aa42498cc91) Show 0.6.0 in the docs pictures and videos
- 📝 [`7fe2dce`](https://github.com/7rikazhexde/recslot/commit/7fe2dce83f06a37568a222ea6adc928e0a78e890) Close issues 23 to 26, released in 0.5.2 and 0.6.0

## 👷 CI

- 👷 [`dde2677`](https://github.com/7rikazhexde/recslot/commit/dde26773c46dc6aecc54a308e95bf4200c8cad2d) Tell uv to copy on the runners
- 👷 [`f5171f2`](https://github.com/7rikazhexde/recslot/commit/f5171f23f1b6efa8c23f9d0a65750f4a846b5bcc) Push the release with a token of the release App
- 👷 [`874b4a3`](https://github.com/7rikazhexde/recslot/commit/874b4a3dc606be2fc8610a001fffdd2456966e64) Make the release token from the App's client ID

# [v0.6.0](https://github.com/7rikazhexde/recslot/compare/v0.5.2...v0.6.0) (2026-12-21)

## ✨ New Features

- ✨ [`88767ad`](https://github.com/7rikazhexde/recslot/commit/88767ad2dd94fc48afaa56897129bb48a4fd32f2) Copy file names in the list and say when a video is gone
- ✨ [`8517aa2`](https://github.com/7rikazhexde/recslot/commit/8517aa2be841c373367daf67635b7af5c878ff8d) Answer /status on Discord with the state of recording

## 📝 Documentation

- 📝 [`40febe2`](https://github.com/7rikazhexde/recslot/commit/40febe248a4246301d142e1b5f3080e4830c5d02) Register issues 27 and 28 found while trying /status

## 👷 CI

- 👷 [`bfd7639`](https://github.com/7rikazhexde/recslot/commit/bfd76396bd21c4fb788f8dc2d702a74605daf7d8) Install the GUI extra for the tests of the installer workflow
- 👷 [`11e124b`](https://github.com/7rikazhexde/recslot/commit/11e124b2b151d1c661ed77e60da6219b87b59928) Stop commits that would publish secrets or personal data

# [v0.5.2](https://github.com/7rikazhexde/recslot/compare/v0.5.1...v0.5.2) (2026-12-20)

## 🐛 Bug Fixes

- 🐛 [`4c2e6bf`](https://github.com/7rikazhexde/recslot/commit/4c2e6bfb1fb865ac410409e5d25207082e84ca8e) Show the saved file names and the whole crop selection screen
- 🐛 [`4f94a80`](https://github.com/7rikazhexde/recslot/commit/4f94a8057aba8d2f7d5230a6b77e1c78a5aab7c0) Notice a recording that stops before its planned end

## 📝 Documentation

- 📝 [`d6fc878`](https://github.com/7rikazhexde/recslot/commit/d6fc878e7dcb76220b709f0627887fd4c2f720d8) Show the 0.5.1 form in the docs pictures and videos

# [v0.5.1](https://github.com/7rikazhexde/recslot/compare/v0.5.0...v0.5.1) (2026-12-19)

## 🐛 Bug Fixes

- 🐛 [`09e929c`](https://github.com/7rikazhexde/recslot/commit/09e929c63621aacb20161692c80df0df52adb508) Keep the start and stop choices in place in the GUI form
- 🐛 [`66b0bfe`](https://github.com/7rikazhexde/recslot/commit/66b0bfe1da075e1021f41b86179091b0024e0cf7) Say in the GUI when a recording stops on the next day
- 🐛 [`918fea0`](https://github.com/7rikazhexde/recslot/commit/918fea0f1f07f7e41916083799914a9a6f1b0682) Mark an end time on the next day while it is typed
- 🐛 [`591e0e1`](https://github.com/7rikazhexde/recslot/commit/591e0e14e7bd02b611077ba946c378161e237bbe) Point out short recordings and an end time on the next day

## 🚑 Critical Hotfixes

- 🚑 [`ec08888`](https://github.com/7rikazhexde/recslot/commit/ec08888dc6d76b57399dc67fa20f39d32bad44f8) Judge the times typed in the GUI form as times

## 📝 Documentation

- 📝 [`d8a7d22`](https://github.com/7rikazhexde/recslot/commit/d8a7d22962766abd58bb2e4be3b019df8d156cad) Show version 0.5.0 and the × button in the docs pictures
- 📝 [`ede97c9`](https://github.com/7rikazhexde/recslot/commit/ede97c977ec2cdd509e5be2e6b7278120bf7ec13) Show the × button in the reservation and README videos

# [v0.5.0](https://github.com/7rikazhexde/recslot/compare/v0.4.1...v0.5.0) (2026-12-19)

## ✨ New Features

- ✨ [`ab94023`](https://github.com/7rikazhexde/recslot/commit/ab940239a4cfa94874fd1a2a0027a1c93d2c0e58) Cancel the processing of a single video from the list

## 📝 Documentation

- 📝 [`1da3474`](https://github.com/7rikazhexde/recslot/commit/1da347412482fbd6791b0e02a60ee18333fb4e53) Show version 0.4.1 in the docs pictures
- 📝 [`81eea7b`](https://github.com/7rikazhexde/recslot/commit/81eea7b1a16c91d6b1d80304f01c4eed926428f5) Close the update notice issue
- 📝 [`8976622`](https://github.com/7rikazhexde/recslot/commit/897662217a94356d46c2c683b796139968a5082e) Add a quick start to the README and say what each command does
- 📝 [`30a7874`](https://github.com/7rikazhexde/recslot/commit/30a78744a93212b624c0094ce24ec83736d057d7) Use a GitHub alert for the caution in the README
- 📝 [`d64d712`](https://github.com/7rikazhexde/recslot/commit/d64d71226b86a33ca7aa346a5bd6cd9eb590e72d) Count the pages read in the docs, with the reader's consent
- 📝 [`3588775`](https://github.com/7rikazhexde/recslot/commit/35887758e83d4254a6ac6dd6448b0f4c61636cf4) Close the docs analytics issue

## 🔧 Configuration

- 🔧 [`37ed742`](https://github.com/7rikazhexde/recslot/commit/37ed74279f0a7bed4cc35c00c0f97728c69d60ad) Replace pre-commit with prek

## 👷 CI

- 👷 [`11a7b16`](https://github.com/7rikazhexde/recslot/commit/11a7b163eecc8e7fe8419365bfc04ce38f8cdb7d) Run markdownlint one process at a time in pre-commit

# [v0.4.1](https://github.com/7rikazhexde/recslot/compare/v0.4.0...v0.4.1) (2026-12-19)

## 💄 UI and Style

- 💄 [`53af36b`](https://github.com/7rikazhexde/recslot/commit/53af36b5f40f5c174367e77df80690c79dc35c9d) Break the Japanese "recslot is running" message between its sentences

## 🌐 Internationalization

- 🌐 [`26dc9bf`](https://github.com/7rikazhexde/recslot/commit/26dc9bf041f241c34637ddccb87b663ffb95f0bb) Show the license in Japanese in the Japanese installer
- 🌐 [`da9bc46`](https://github.com/7rikazhexde/recslot/commit/da9bc46b9531b6fb2a8b164627b4269babe4db36) Say what crop and resize do in the command list, not what they run on
- 🌐 [`8340a8b`](https://github.com/7rikazhexde/recslot/commit/8340a8be3743c09ba94c56191fd0811607444873) Say in the help and the docs that NVIDIA App makes the recording
- 🌐 [`90bf0d4`](https://github.com/7rikazhexde/recslot/commit/90bf0d4b09aa097469dfa2522ad2a2832decf34d) Start both license pages of the installer with a sentence about recslot
- 🌐 [`47ab679`](https://github.com/7rikazhexde/recslot/commit/47ab679dd89c156df6d9ca5b9d9fa4cc5d95a3fa) Say what recslot stop does before and during a recording

## 📝 Documentation

- 📝 [`ae13b04`](https://github.com/7rikazhexde/recslot/commit/ae13b04c22c5d170b3ea7a74937fcd96cfc43700) Show version 0.4.0 in the docs pictures and close the README video issue
- 📝 [`5db5dca`](https://github.com/7rikazhexde/recslot/commit/5db5dcae526ad8b6de9ee66fe8f216949860eeed) State the license in the same words in the READMEs and the docs

# [v0.4.0](https://github.com/7rikazhexde/recslot/compare/v0.3.0...v0.4.0) (2026-12-19)

## ✨ New Features

- ✨ [`4ed403c`](https://github.com/7rikazhexde/recslot/commit/4ed403c1dc1de90b567d69bd954854790c2bf50d) Show a link to the release page when a newer version is available

## 🐛 Bug Fixes

- 🐛 [`bc3bc73`](https://github.com/7rikazhexde/recslot/commit/bc3bc73daefa7722245324fdb4df6269e86fce61) Keep HTTPS requests from ending Python when antivirus sets SSLKEYLOGFILE

## 📝 Documentation

- 📝 [`5509306`](https://github.com/7rikazhexde/recslot/commit/5509306d61083cfe4c818eb99e9ed5d36c2377fd) Show version 0.3.0 in the docs pictures and close the list issue
- 📝 [`168092f`](https://github.com/7rikazhexde/recslot/commit/168092f642e0462c2796289b6ab6e4041b935c54) Show a short demo at the top of both READMEs
- 📝 [`3dfa9ac`](https://github.com/7rikazhexde/recslot/commit/3dfa9acd295a89daf5227da619765e2afd5379f2) Rewrite the setup docs and the README, and drop install.ps1
- 📝 [`44a2202`](https://github.com/7rikazhexde/recslot/commit/44a22026d0a457bdbd6f25ed5ff4ac326ba6a245) Describe installing the GUI with uv

# [v0.3.0](https://github.com/7rikazhexde/recslot/compare/v0.2.0...v0.3.0) (2026-12-19)

## ✨ New Features

- ✨ [`96f00a3`](https://github.com/7rikazhexde/recslot/commit/96f00a3f22e02d40a97babf725a0c0bde6e0bef2) Let the crop queue report its jobs and their progress
- ✨ [`3a38362`](https://github.com/7rikazhexde/recslot/commit/3a38362612fe5b5b9770ef4a05b40ffb2b75b2f6) Show the processing queue, and the log on demand
- ✨ [`67455ff`](https://github.com/7rikazhexde/recslot/commit/67455ffe61c8cd2222df95e7f7d3d3f565c2331b) List the file being recorded, and keep the list compact
- ✨ [`5efef42`](https://github.com/7rikazhexde/recslot/commit/5efef42bf8a7280e6e6d447bae5717fa5149e1ff) Tell saving and stopped recordings apart in the list

## 🐛 Bug Fixes

- 🐛 [`01c7424`](https://github.com/7rikazhexde/recslot/commit/01c74249bcc87fe72ee0fcf3ea90f0753d5fefee) Send the start key on time with a large recording folder
- 🐛 [`8ac4a34`](https://github.com/7rikazhexde/recslot/commit/8ac4a34f8edfc918e7bac631c98b6818ea48a052) Show a moved recording as recorded
- 🐛 [`e64c9f8`](https://github.com/7rikazhexde/recslot/commit/e64c9f80cfa2ce9c51be266c8265132bb73b96e9) Keep every recording in the list until it is cleared

## 💄 UI and Style

- 💄 [`d77c6d8`](https://github.com/7rikazhexde/recslot/commit/d77c6d81dd2649765cc8b3d6237f6845cd0e2aa5) Keep the running video visible on a short window
- 💄 [`412b0a2`](https://github.com/7rikazhexde/recslot/commit/412b0a2ec88b0d3d130cd7447e0ed36df849fc58) Keep the window wide enough for one-line labels
- 💄 [`52cea51`](https://github.com/7rikazhexde/recslot/commit/52cea5105b5da05d616d3093cffcba1d7a84be00) Show sizes and a file button on finished videos
- 💄 [`6556dd6`](https://github.com/7rikazhexde/recslot/commit/6556dd6cc6eaecfa9d21ab06fc54e26a4eb95d18) Stop the countdown once the recording is stopped

## 📝 Documentation

- 📝 [`ad59b9d`](https://github.com/7rikazhexde/recslot/commit/ad59b9d78f86a388e574fa6d2f846e6c895ae4e8) Make the dialog pictures' corners transparent
- 📝 [`a04519e`](https://github.com/7rikazhexde/recslot/commit/a04519e309dfdb82ca628d0af74a5cfabbd9299f) Close the Windows installer issue
- 📝 [`d5acbea`](https://github.com/7rikazhexde/recslot/commit/d5acbeadf0e767f3426c91f6c233526a758173c4) Describe the list of videos and the closed log
- 📝 [`a1cd993`](https://github.com/7rikazhexde/recslot/commit/a1cd99351127b05202e258173fd66943e497406c) Add an issue for a video in the README
- 📝 [`82ce3a0`](https://github.com/7rikazhexde/recslot/commit/82ce3a0b5253a738b3ac1ea8b87d9792ec93a431) Retake the GUI pictures and two videos with the new window
- 📝 [`eb6aebc`](https://github.com/7rikazhexde/recslot/commit/eb6aebc97024560e9203a4f83c7f13d9b54b96d9) Retake the reservation videos with the new window
- 📝 [`89aef62`](https://github.com/7rikazhexde/recslot/commit/89aef629cafc3e503b54ec552c108f4b6654514c) Record the manual checks of the new window
- 📝 [`384f632`](https://github.com/7rikazhexde/recslot/commit/384f63221566f4fdee617543554b5927fba5a4fa) Retake the pictures and videos with the final list

# [v0.2.0](https://github.com/7rikazhexde/recslot/compare/v0.1.1...v0.2.0) (2026-12-18)

## ✨ New Features

- ✨ [`65ff2ef`](https://github.com/7rikazhexde/recslot/commit/65ff2ef8178971960ca3b92e77cb0a31b31978b3) Count only NVIDIA App's own files as a recording in progress
- ✨ [`88e00c9`](https://github.com/7rikazhexde/recslot/commit/88e00c957120ef038b6411bdee389ea16d3247da) Install recslot with one PowerShell command
- ✨ [`519f5fa`](https://github.com/7rikazhexde/recslot/commit/519f5fa5c03863add5c547a853110338201e85be) Build a Windows installer on each release
- ✨ [`e6f9c1e`](https://github.com/7rikazhexde/recslot/commit/e6f9c1e9c2c0dbef1a16f0dcb309b2ed3498d342) Show the version and app information in the GUI
- ✨ [`859a51b`](https://github.com/7rikazhexde/recslot/commit/859a51b239463a84e04fac2abd499874cadedcc8) Show the tool versions with a copy button

## 🐛 Bug Fixes

- 🐛 [`540ee04`](https://github.com/7rikazhexde/recslot/commit/540ee04ec802709bfa014d084a2fb5b0accb5a64) Stop safely when Windows refuses the hotkey
- 🐛 [`dd7b8ee`](https://github.com/7rikazhexde/recslot/commit/dd7b8ee0aeaae3cb5ce7b4ac7c14f8c601b6a2d7) Fix the pyright type errors and show the right status icon
- 🐛 [`331ead6`](https://github.com/7rikazhexde/recslot/commit/331ead67b9ae12fabdf1f47f73ef483a8f50ae6e) Call the countdown setting by what it does

## 💄 UI and Style

- 💄 [`d5913e5`](https://github.com/7rikazhexde/recslot/commit/d5913e5272c4ac60498c06f80fc780b3ecced2b8) Always show the settings screen's scrollbar
- 💄 [`337aa16`](https://github.com/7rikazhexde/recslot/commit/337aa16d7530d4dc633c680b4b5bd013414a90c1) Fit the main window to its minimum size
- 💄 [`73453f3`](https://github.com/7rikazhexde/recslot/commit/73453f3972d578ff654aed2d92a20833a2a5ef4b) Link the README banner to the documentation
- 💄 [`4cb543a`](https://github.com/7rikazhexde/recslot/commit/4cb543a8939f052accc95e97285a5d84abf8f3ff) Say what the uninstaller removes

## ♻️ Refactoring

- ♻️ [`bdbe122`](https://github.com/7rikazhexde/recslot/commit/bdbe122de19689c63dc79fecb6621fd089aca556) Annotate prevent_sleep as a Generator

## 📝 Documentation

- 📝 [`bd8822a`](https://github.com/7rikazhexde/recslot/commit/bd8822ad6153248257bfa29b7273a3c4cade51a1) Show one command per example and say which files can be deleted
- 📝 [`55cefce`](https://github.com/7rikazhexde/recslot/commit/55cefceab18f5c69914f64c4b12d2a91692995a1) Group the files recslot makes by when they can be deleted
- 📝 [`12b4d41`](https://github.com/7rikazhexde/recslot/commit/12b4d4184fcafa29a87da28cc0900d179745282e) Show the settings screen and explain each of its fields
- 📝 [`203e181`](https://github.com/7rikazhexde/recslot/commit/203e1816688fd50529b6cc8825faa668a9d83b36) Add an issue for a GitHub bug report form
- 📝 [`72f6e19`](https://github.com/7rikazhexde/recslot/commit/72f6e194bb73fa165811175455df0ca9651d246a) Add a bug report form for GitHub issues
- 📝 [`bc2f409`](https://github.com/7rikazhexde/recslot/commit/bc2f409042a524d1e520071b9eeff7477d06f620) Add an issue for a processing queue and progress view
- 📝 [`90fd0d9`](https://github.com/7rikazhexde/recslot/commit/90fd0d90d7e0a5e7fccbc9ce2e1912d5d5930328) Record why long recordings are not split for processing
- 📝 [`172d4a7`](https://github.com/7rikazhexde/recslot/commit/172d4a7d76b2eac1965f270aa555efdc2498a146) Record the first run of the Windows installer
- 📝 [`b541a69`](https://github.com/7rikazhexde/recslot/commit/b541a69387d5964bda66766c8948a4b19a57674e) Retake the GUI pictures and two videos
- 📝 [`81d97f5`](https://github.com/7rikazhexde/recslot/commit/81d97f57f5e9232ec43d797d3601f80e49b1a4a3) Explain how to report a bug
- 📝 [`4b6f101`](https://github.com/7rikazhexde/recslot/commit/4b6f101fa7be0a81bb5028f9ec205c4491605c05) Retake the reservation videos

## 🔧 Configuration

- 🔧 [`09751a3`](https://github.com/7rikazhexde/recslot/commit/09751a313fdf0d197270f88312a271c7cac6ff73) Serve the install script from the latest release

## 🚚 Moves and Renames

- 🚚 [`9ae0421`](https://github.com/7rikazhexde/recslot/commit/9ae04212006dbef88917a87d7c3ca48e0d4fc898) Rename the nvidia module to capture

# [v0.1.1](https://github.com/7rikazhexde/recslot/compare/v0.1.0...v0.1.1) (2026-12-16)

## 🐛 Bug Fixes

- 🐛 [`ae69176`](https://github.com/7rikazhexde/recslot/commit/ae6917625c3aa0b5ea65ea5ef8429b33c2c63ce1) Fix the crop area in the VLC example
- 🐛 [`012928b`](https://github.com/7rikazhexde/recslot/commit/012928b697e59318097d0a5d7d61ed9b548625c0) Keep the shortcut icon after reinstalling recslot

## 🔒 Security and Privacy

- 🔒 [`a8d4343`](https://github.com/7rikazhexde/recslot/commit/a8d43436daa017ed8f7499e4d2e34a7c9f0d6116) Show the recording folder with %USERPROFILE% in the GUI
- 🔒 [`3d4a2ae`](https://github.com/7rikazhexde/recslot/commit/3d4a2aecad168a18982babb54f5dc35f1f4058b5) Override css-what to 8.1.0 in the docs site

## 💄 UI and Style

- 💄 [`1bba09c`](https://github.com/7rikazhexde/recslot/commit/1bba09c842f849421465cd4ed5622af2fd6aa7b0) Give the docs top page the menu and a next link
- 💄 [`5538cee`](https://github.com/7rikazhexde/recslot/commit/5538ceebd9a1b05bbba08808b985a6bb995db93d) Link each feature on the docs top page to its page
- 💄 [`b1fb979`](https://github.com/7rikazhexde/recslot/commit/b1fb9798b96445fa0edf3a4d266e023054a4f7c2) Keep the icons on the linked feature cards
- 💄 [`faa2486`](https://github.com/7rikazhexde/recslot/commit/faa24860dea06ba60a37bee9649bfd4c51b51ce3) Drop the arrow from the feature cards
- 💄 [`78e43d1`](https://github.com/7rikazhexde/recslot/commit/78e43d1f544c1839053b1f75cdd29c3d238a4dd6) Zoom images on click in the docs

## 🎨 Code Structure and Format

- 🎨 [`c91acab`](https://github.com/7rikazhexde/recslot/commit/c91acab60c7ae6a27015ef160732e755b72c0f0b) Show the app icon on its own in the README banner

## 📝 Documentation

- 📝 [`151d7dc`](https://github.com/7rikazhexde/recslot/commit/151d7dc80bfe4eb08a49248525aa4e170eefb33d) File issues for a one-command install and a Windows installer
- 📝 [`6930578`](https://github.com/7rikazhexde/recslot/commit/6930578ce095f546ed7f1cc622fd744e7e10df0d) Move the user guide into a Starlight site and shorten the READMEs
- 📝 [`83296e1`](https://github.com/7rikazhexde/recslot/commit/83296e1b512efc2502802dd0d9d14f88da182d7c) Add GUI screenshots to the docs
- 📝 [`766d756`](https://github.com/7rikazhexde/recslot/commit/766d7560759ca77096ea1039e907e7d97b6b4323) Add a Docs badge to the READMEs
- 📝 [`7ff2acd`](https://github.com/7rikazhexde/recslot/commit/7ff2acd1c068447053d57f450f65466d83f62b4c) Show the GUI in light and dark mode

## 🎥 Videos

- 🎥 [`cb39504`](https://github.com/7rikazhexde/recslot/commit/cb3950489d4b534fdbdbe18a138eeb8ffb0e82c3) Add a video of a real reservation to the GUI docs
- 🎥 [`0bfabbc`](https://github.com/7rikazhexde/recslot/commit/0bfabbc28e2596a78c7b09219d4f73ff4087eb84) Add a video of "Process videos" to the crop page
- 🎥 [`3003200`](https://github.com/7rikazhexde/recslot/commit/3003200082d2942b01fd665004fafa78eeae60c6) Add a video of "Select area" to the crop page

## 👷 CI

- 👷 [`714fdd6`](https://github.com/7rikazhexde/recslot/commit/714fdd6cbc3b310013b72b06e4f1df80fa7c5955) Release with semantic-release and gitmoji notes

## 💚 CI Fixes

- 💚 [`5d4feb4`](https://github.com/7rikazhexde/recslot/commit/5d4feb4cd7f85aa38cd8de2adeb34d78199f9903) Show the 👷 section in the release notes
