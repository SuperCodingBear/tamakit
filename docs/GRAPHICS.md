# P1 and P2 graphics

Use **Characters** to draw a replacement. Open [Workshop](MODS.md) to create an original pose independently. The following notes describe the sprite module and its image parameters.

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


In the `tables` module:
- `glyph_images`: `[{"image": "font.png", "row": 5, "scale": 4, "ids": ["28", "29", ...]}]` imports 8 x 8 pictures.
- `text_lines`: `{"0x0BE8": ["FOOD", "TREAT"]}` draws words (the menu font, A-Z, 0-9, space - ! ? .) into the
  graphics the string owns: each row of the string uses its own non-blank graphics; a line that is too long is
  refused with the room available; a graphic another string or an overlay also uses is refused (retail English P1
  draw words across graphics, e.g. MEAL spans three).
- `charmap` + texts written as letters: for fonts with one letter per graphic: `{"A": "2A", ...}`, then
  `"texts": {"strings": {"0x0BE8": "MEAL"}}` (space = blank FF).
