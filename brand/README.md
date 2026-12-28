# The Pannier brand

<img src="icon.svg" alt="The Pannier icon" width="96">

**Pannier.** Pack once. Clip onto any AI.

A pannier is the bag that hangs at the side of a bicycle. You pack it at home, clip it onto whichever bike you ride today, and take it off
again when you arrive. Here the AI tool is the bike and your context is the bag: it is packed on your computer, it hangs beside the
chat, and it stays yours when you change to another tool. Until December 2026 the product was called TokenLess; ADR-037 says why it
changed and which technical names stay.

- **For** people who work with several AI tools and coding agents, and are tired of explaining the same project again.
- **What is different:** the context belongs to the user and not to a tool, quotes keep their source and page, and nothing leaves the computer
  until the user hands it over.
- **Character:** practical, calm and exact, like good outdoor equipment. It says what it does, and also what it cannot do.

## Words

- Say what happens: "Insert into Chat", "Inserted. Review it in Claude and send it yourself."
- The things keep plain names: context pack, library, search, workspace. The bag is a picture and not a vocabulary: nobody "loads a pannier".
- No promise without a measurement, and no claim about a platform that nobody has tested.

## The mark

A rack with a bag that hangs from it. Together they are a **P**, and the P begins the wordmark. The bag has one corner cut
away, as real panniers have, so that the heel of the rider does not touch it. The letters are drawn for the wordmark. No font is used.

## The design system

`tokens.css` holds colours, shapes, type and motion. `controls.css` holds buttons, fields and choices. The desktop application and the side panel
use both, and the website uses the tokens. **Two rules carry the design:**

1. **Spruce is the frame, and yellow is what you carry.** Yellow marks only what is chosen, quoted, marked or handed over, and the place
   where you are. It is never decoration. Reflector red says that something needs attention, always with words beside it.
2. **Things hang.** Menus, tabs, dialogs and bags hang from a bar, with their large cut-away corner at the lower right.

| | Light | Dark | Use |
|---|---|---|---|
| Spruce `--frame` | `#0e3b36` | `#0e3b36` | The bar of every application, the rack |
| Bag `--bag` | `#ffbe1a` | `#ffbe1a` | What you carry |
| Sheet `--ground` | `#f8faf9` | `#112622` | The ground of the content |
| Ink `--ink` | `#0d2420` | `#eaf3f0` | Text |
| Reflector `--reflector` | `#b5341c` | `#ff9b84` | Warnings, errors, deletion |

**Type.** [Anek Latin](https://github.com/EkType/Anek) for the words of the application: a sturdy grotesque with a variable width, under the SIL Open Font License 1.1
(`fonts/OFL.txt`). The text of documents stays in the serif face of the system, so that a quote never looks like a word of the
application. Code uses the monospaced face of the system.

**Motion.** Something that opens swings in from its bar, once and in less than half a second. What moves shows where a thing comes from or goes to.
Nothing moves for people who ask for less motion.

## Files

`scripts/build_brand.py` draws the logo and the icons, and copies the design system into the desktop application, whose package can only hold
files of its own folder. Edit the script, `tokens.css` or `controls.css`, never a copy, and run:

```bash
.venv/bin/python scripts/build_brand.py
```

| File | Use |
|---|---|
| `tokens.css`, `controls.css`, `fonts/` | The design system |
| `logo-on-light.svg`, `logo-on-dark.svg` | The logo |
| `mark-on-light.svg`, `mark-on-dark.svg` | The mark alone |
| `pannier.svg` | For interfaces: the symbols `#mark` and `#logo`. The rack takes the colour of the text around it |
| `icon.svg`, `icon-16.png` to `icon-512.png` | The mark on a spruce tile. 16 and 32 px have drawings of their own |
| `icon-application.png` | 1024 px with a free border, for the window of the desktop application |
| `favicon.ico` | 16, 32 and 48 px, for browser tabs and Windows |

The builds of the extension and the website read this folder. `tests/unit/test_brand.py` and `tests/unit/test_ui_colours.py` check that the copies
are current, that the marks are sharp, that both themes have the same tokens, that text reaches a contrast of 4.5:1 and the border of a field 3:1,
and that no interface has a colour of its own.

## Rules

- The rack is spruce on light grounds and mist (`#eaf3f0`) on dark ones. The bag is always yellow.
- Free space around the logo: at least a quarter of its height. Not smaller than 16 px.
- Do not turn it, outline it, recolour it, close the gap between rack and bag, or type the wordmark in a font.

## Not checked

- **Trademarks.** Nobody has searched the registers. On 2026-12-28, no package called `pannier` was found on PyPI, and only small projects with that name on GitHub.
  Companies in other fields may use the name. Have it checked before a public launch: question 10 in `docs/DECISIONS.md`.
- **Icons on Windows and Linux.** The window gets `favicon.ico` on Windows, without a picture of 256 px, and the PNG of 1024 px on Linux. Nobody has looked
  at them there.
