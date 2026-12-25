# Graphics import (M5)

> The public TamaKit loads Bandai's own dumps only: Japanese P1, Japanese P2 and the retail English P1 (docs/EDITIONS.md). Other ROM ids below are code layouts the kit knows.

## Character sprites

    python3 -m tamakit sprites list P1J                 # each character: poses, the states that show them, tiles
    python3 -m tamakit sprites export P1J 5 mimi.png --scale 4      # one row per character, 16 x 16 frames, 1 px gaps
    python3 -m tamakit sprites preview mimi.png 9 check.png --scale 4   # what an image will import as

Draw over the exported sheet (any paint program; 2 colours), then in the project:

```json
{"use": "sprites", "params": {"characters": {"5": {"image": "mimi.png", "scale": 4}}}}
```

Layout settings: `row`, `scale` (pixel size), `spacing` (gap between frames, 1 by default, in LCD pixels),
`margin`, `threshold` (0-255, only to convert a grey image), `invert`, `flip` (frame numbers to mirror).
Put `sprites` before `tables` / `bank1_tables`.

How it fits in the ROM: a frame is a top and a bottom tile (16 x 8 each). Character tiles live in slots 03-4F
(P1: 72 slots, 71 in use; P2: 69). Imported frames may use the tiles only the replaced characters use plus
unused slots. Identical halves share a tile, a mirror image shares one through the mirror bit, blank halves
need none, and unchanged halves keep their stock tile. Replacing several characters at once pools their tiles.

Never silent: an image with more than 2 shades, a size that does not fit the layout (nothing is cropped or
stretched), blocks that are not solid at the given scale, a frame count different from the character's pose
count, or more tiles than are free: each is refused with what was expected.

## Small graphics and text

    python3 -m tamakit tables glyphsheet P1-EN font.png     # the 64 small graphics, 8 per row, 1 px gaps

In the `tables` module:
- `glyph_images`: `[{"image": "font.png", "row": 5, "scale": 4, "ids": ["28", "29", ...]}]` imports 8 x 8 pictures.
- `text_lines`: `{"0x0BE8": ["FOOD", "TREAT"]}` draws words (the menu font, A-Z, 0-9, space - ! ? .) into the
  graphics the string owns: each row of the string uses its own non-blank graphics; a line that is too long is
  refused with the room available; a graphic another string or an overlay also uses is refused (the English ROMs
  draw words across graphics, e.g. MEAL spans three).
- `charmap` + texts written as letters: for fonts with one letter per graphic: `{"A": "2A", ...}`, then
  `"texts": {"strings": {"0x0BE8": "MEAL"}}` (space = blank FF).

Not yet: sprites / small graphics with the two-egg modules (the second egg has its own graphics pages).

## Checked by tests/test_sprites.py

- Export -> import of all 12 characters gives back the same ROM (P1J, P2J); the glyph sheet likewise (P1J, P1-EN).
- New baby art: every pose decodes back exactly, a mirror pair shares one tile, and in the emulator every stable
  screen showing the baby shows one of the imported frames (or its mirror image), never anything else.
- Words typed for the food screen show on it; every refusal above produces its message.
