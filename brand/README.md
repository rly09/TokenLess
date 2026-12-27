# TokenLess identity

<img src="icon.svg" alt="The TokenLess icon" width="96">

## The mark

A **T** and an **L** packed into a square of three by three cells. Eight cells are used and one is left out: the same content, in less
space. The gap between the two letters is one path that enters at the left and leaves through the open cell, as context that is carried on.

It is drawn on a grid of 8 units: lines are 2 units, gaps 1 unit. So it is sharp at 8, 16, 24, 32 … pixels. The letters of the wordmark are
drawn for it, with level cuts and the same right angles. No font is used.

## Files

All files are written by `scripts/build_brand.py`. Change the script, not the files, and run:

```bash
.venv/bin/python scripts/build_brand.py
```

| File | Use |
|---|---|
| `logo-on-light.svg`, `logo-on-dark.svg` | Primary logo, from 24 px high: README, documentation |
| `logo-compact-on-light.svg`, `logo-compact-on-dark.svg` | Below 24 px: smaller, relatively heavier letters |
| `mark-on-light.svg`, `mark-on-dark.svg` | The mark alone |
| `tokenless.svg` | For interfaces: the symbols `#mark` and `#logo` (compact), in the colour of the text around them |
| `icon.svg`, `icon-16.png` to `icon-512.png` | The mark on a tile, for light and dark grounds. 16 px has a drawing of its own |
| `icon-application.png` | 1024 px with a free border, for the window of the desktop application |
| `favicon.ico` | 16, 32 and 48 px, for browser tabs and Windows |

The desktop application needs three of them inside its package, so the script also writes them to its `ui` folder. The build of the
browser extension copies them from here.

## Rules

- Colours: `#141414` on light, `#ededed` on dark, and white on `#141414` for the icon. No others, no gradients, no shadows.
- Free space around the logo: at least a quarter of the height of the mark.
- Show the mark at multiples of 8 px, and not below 16 px.
- Do not turn it, outline it, round its corners, fill the open cell, or type the wordmark in a font.

## Not checked

The icon was seen in the window and Dock of macOS, and in Chrome and Brave on macOS. The formats fit the other systems, but nobody has
looked at the icon there:

- **Windows:** the window gets `favicon.ico`, with uncompressed 32-bit pictures of 16, 32 and 48 px. It has no 256 px picture, which an
  installer or a shortcut would need. There is neither yet.
- **Linux:** the window gets the PNG of 1024 px, through GTK or Qt. There is no desktop entry or icon theme.

Nobody has searched for similar registered trademarks yet, so nothing is known about conflicts: question 10 in `docs/DECISIONS.md`.
