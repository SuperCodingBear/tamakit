# Custom adults on P1 and P2

Use [Friends](TWINS.md) for two sets of four custom designs. Slots C, D, E and F correspond to decimal IDs 12–15. The egg determines which artwork the game uses. The active character ID still fits in four bits.

The [roster module](../TamaKit-Studio/TamaKit/tamakit/modules/roster.py) plans around occupied words and reuses settings space. Use the room meter after changing drawings, games or paths. The largest free run matters when code has to stay on one page. A build with many small gaps can still run out of usable room.

## Findings (P1J / P2J, confirmed by scanning every read of M5D)
- The character is a 4-bit nibble (M5D): 0-15 possible. No code treats character ranges specially; only "== 1"
  (baby) tests (0x00F8, 0x0338, 0x08DF), evolution writes (0x036B, 0x03DA), the per-state lookups (0x046A
  char_state via the single JPBA 0x0ABD; 0x0470 behaviour via the page-0B entry 0x0484), the pose lists (0x092A /
  0x093B: index in pages 0C / 0D read through the singles 0x0C79 / 0x0D7D on P1, 0x0C76 / 0x0D7A on P2), settings
  (0x0DD6 P1 / 0x0DD3 P2: page 15 offset 0x58 + character).
- Settings index 0x1558-0x1563 is a jump table (JP within page 15) to 13-word blocks (LBPX ... RETD executed as
  code); block 0 (egg + baby) starts at 0x1564 = where entry 12 would be. Page 15 has 2 free words (0x15FE-0x15FF).
- Pose lists: one JPBA used twice: B:A = character gives (RETD) the list's offset; B:A = offset + pose gives the
  code. The stock tables end below offset 0x80 (P1 top 0x78, bottom 0x7C; P2 0x75 / 0x79).
- Behaviour rows 12-13 of page 0B (moved copy in 1E) hold the animation index and steps (0x0BC0-0x0BE7), read at
  0x0480 and 0x04E3 with B = C.
- Tiles: art uses slots 03-4F (page indexes 0-4 of the generic fetch, index = M02 & 7). Index 5 (page 15) is NOT
  free: every coverage scenario fetches through it (settings blocks run through the same fetch; 257,070 uses of
  the entry at 0x1014-0x1017 in the original coverage runs). Indexes 6-7 are the small graphics.

For growth conditions and rule limits see [tables](TABLES.md).
