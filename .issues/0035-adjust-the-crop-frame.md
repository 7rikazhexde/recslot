---
id: 35
title: Adjust the crop frame after drawing it
status: open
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

- [ ] Work out what a drag starts on (edge, corner, inside, outside) and the new frame, in
      `recslot.cropselect`, with tests
- [ ] Use it in the dialog (`recslot.gui.cropselect_view`), with a mouse pointer that shows what a
      drag will do
- [ ] Ctrl or ⌘ held: only adjust
- [ ] Arrow keys, but not while the cursor is in a text field
- [ ] Texts in both languages, documentation, pictures and videos
- [ ] Try it on Windows and on a Mac

## Notes

- `CropSelectDialog._on_pan_start` keeps a starting point and `_on_pan_update` makes a new frame
  from it.
- Flet 1.1.4 has a `KeyboardListener` with `on_key_down` and `on_key_up`. Not tried yet: whether it
  notices a held key while the mouse drags, and whether a drag starts on a Mac while ⌘ is held.
- How close to an edge counts as on it should be measured on the screen, not in the video: a large
  video is shown much smaller.
- A frame may not leave the video, and an edge may not pass the opposite one.
