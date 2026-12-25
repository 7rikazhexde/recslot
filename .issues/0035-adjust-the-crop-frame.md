---
id: 35
title: Adjust the crop frame after drawing it
status: in-progress
labels: [enhancement]
created: 2026-12-23
---

## Summary

In the crop area dialog, every drag over the picture draws a new frame, and the old one is lost.
To correct a frame by a few pixels, the user has to draw it again or type the numbers. It should be
possible to draw a frame once and then move its edges, as in OBS.

## Decided (2026-12-23)

| Action | Result |
| --- | --- |
| Drag an edge | Only that edge moves |
| Drag a corner | The two edges at it move |
| Drag inside the frame | The frame moves, its size stays |
| Drag outside the frame | A new frame, as today |
| Arrow keys | The chosen edge, or the whole frame, moves by 1 px |

- **No key is needed** to take an edge.
- **Ctrl on Windows, ⌘ on a Mac**: while it is held, a drag only adjusts and never draws a new
  frame. Not Ctrl on a Mac: Ctrl and a click are a right click there.
- **Magnifier**: it follows the edge that is being moved, so that a black corner can be left out by
  eye.
- **A click or a tiny drag** does not change the frame.
- Both systems get this, so it is a change of its own, apart from the work on macOS (issue 30).

## Tasks

- [x] Work out what a drag starts on (edge, corner, inside, outside) and the new frame, in
      `recslot.cropselect`, with tests
- [x] Use it in the dialog (`recslot.gui.cropselect_view`), with a mouse pointer that shows what a
      drag will do
- [x] Ctrl or ⌘ held: only adjust
- [x] Arrow keys, but not while the cursor is in a text field
- [x] Texts in both languages, documentation
- [ ] Pictures and videos: the help text above the picture is an older one there
- [ ] Try it on Windows and on a Mac

## Decided while building it (2026-12-24)

- An edge is taken within 8 px of the screen. In a small frame it is less, so that its middle can
  still be dragged.
- A drag shorter than 3 px of the screen is a click. It chooses what the arrow keys move.
- The chosen edges are amber; for the whole frame, all are red.
- With Ctrl or ⌘ held, a drag outside the frame takes the edge or corner on that side.
- A frame as large as the video cannot be moved, so a drag inside it draws a new one, as before.
  Otherwise there would be no place left to draw.

## Found out

- Flutter moves the focus with the arrow keys, so a `KeyboardListener` alone loses them to a text
  field after the first one. An unseen read-only text field inside it has the focus instead.
- A held key is noticed while the mouse drags. Tried by Claude in the real Flet window on Linux
  with a made-up video, 2026-12-24: every row of the table, Ctrl, held arrow keys, typing in the
  fields, and the slider.
- Tried by Claude on a Windows PC, 2026-12-25, with the same result. The help text fits at the
  smallest size of the window. Not tried: ⌘ on a Mac.

## Notes

- `CropSelectDialog._on_pan_start` keeps a starting point and `_on_pan_update` makes a new frame
  from it.
- Flet 1.1.4 has a `KeyboardListener` with `on_key_down` and `on_key_up`. Not tried yet: whether it
  notices a held key while the mouse drags, and whether a drag starts on a Mac while ⌘ is held.
- How close to an edge counts as on it should be measured on the screen, not in the video: a large
  video is shown much smaller.
- A frame may not leave the video, and an edge may not pass the opposite one.
