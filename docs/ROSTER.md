# Roster: characters 12 and 13 (module `roster`, done 20 Dec)

> The public TamaKit loads Bandai's own dumps only: Japanese P1, Japanese P2 and the retail English P1 (docs/EDITIONS.md). Other ROM ids below are code layouts the kit knows.

User decisions: 2 new characters (12 = C and 13 = D), so the roster and the full game menu fit together in 16 KB;
P1 and P2 together; reached through the evolution table (some like the stock secret character, some as alternate
adults); everything editable later (names, poses, settings, per-state rows, evolution).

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
  the entry at 0x1014-0x1017 on all four bases). Indexes 6-7 are the small graphics.
- Evolution: M50 = branch, M42 = care mistakes, M51 = discipline mistakes (compare loop 0x0354-0x0368, P1J). The
  jump list holds exactly 7 branches and the entries fill all 42 words: a new branch or a longer branch is refused
  in plain words; new characters take the place of stock entries.
- Pet states never exceed A (ROM_NOTES), so cells B-F of the per-state rows are never read; copies write 00 there
  (stock row 11 has other data in its B-F cells).

## What the module does (16 KB, after bank1_tables or p2_two_eggs; last in the project)
- Plans around everything already placed: keeps the tightest fit for blocks other modules still have to place,
  frees rows held for modules that are not in the project (two eggs keeps rows for the games), puts each small
  piece in the tightest gap.
- Settings: block 0 moves to the second half behind a trampoline at 0x15FE (PSET; JP); entries 0 and 1 jump there;
  the freed 0x1564-0x1570 hold entries 12-13 and their trampolines to the new characters' blocks. With P2 two
  eggs, egg B reads its own copy of page 15 row 6 (P2-B's entries 9-10 differ): the same six words go there too,
  so egg B keeps its own settings for 0-11 and shares 12-13.
- Poses by state (single 0x0ABD) and moves by state (site 0x0484), B:A = 16 x character + state: a bank-0 test
  sends characters 12-13 to an entry that adds each character's row address (16 cells anywhere); everything else
  goes where it went before (bank1_tables' or two eggs' remote fetch, egg-B rows included). The animation table
  and two eggs' page table (1DC0) stay where they are.
- Pose lists: one JPBA used twice: B:A = character gives (RETD) the list's offset; B:A = offset + pose gives the
  code. A bank-0 test sends B:A = 0C / 0D and 80 and up (the stock tables end below 80) to a small table of
  12-13's lists, placed anywhere (the entry adds the difference with ADDI A / ADCI B; the door restores the flags).
- Art: while the pet is character 12 or 13, a router at 0x1023 reads the tile page indexes the new tiles need
  (0-4, the roomiest first) from pages of their own: LDM A,0; LDM B,1; PSET page; JPBA. A slot there keeps its
  stock tile when a new frame shares it; the rest take new tiles. Every other fetch runs the draw stub as earlier
  modules left it (stock JPBA, the game menu's letter route, two eggs' page table), moved behind the router.
  With two eggs only tiles both eggs draw the same are shared.
- The tables module refuses evolution into 12 / 13 unless the roster defines them; with p2_two_eggs it allows
  evolution edits only (bank 0, the same in both eggs).

## One secret per egg (two eggs)
`"per_egg": {"B": {"C": "D"}}`: where the evolution table gives C, egg B gets D. The swap runs after the stock
evolution choice and before the character loads (the `evolved` site the rules module uses; chained, so rules
there keep working, rules before roster). The evolution table has no spare room, so one entry serves both eggs.
Characters that share cells or settings share their rows / blocks. In the app: on a new character's page,
"in egg B: <the other new character> instead".

## Room (second half, words left)
- One egg, all games + C + D with all-new art: P1 460, P2 361.
- Which pieces go where: tiles, settings and the router in the second half; per-state rows, pose lists and their
  readers in bank 0 when a simulation shows every block still to be placed there would still fit (else the
  second half too).
- Two eggs, two secrets (STAR, plus NOVA sharing STAR's lower halves: 15 new tiles): P1 with one game (SLOTS):
  fits, 167 left; P1 with all games: does not; P2 two eggs: does not (15 tiles, room for 14 even without games).
- Two eggs: the P1 all-in-one (all games) has 377 before the roster: one character with about 10 new tiles fits
  (STAR: 71 left); a two-egg P2 ROM has 346 without games (STAR fits; STAR + PUFF is 3 tiles short) and 17 with
  all games (refused, with the counts).

## Not yet
- More than 2 new characters (the 4-bit number allows 16; the room does not).
- Per-egg art for the new characters (both eggs share them).

## Tests (tests/test_roster.py, in run_all)
Refusals; two eggs (P1 all-in-one, P2 two eggs): both eggs grow into C with its art and settings, stock
characters unaffected, egg B's own settings kept; all games + C + D on all 7 bases (validator, play checks); growing into C and D on P1J, P2J, P1-EN,
P2-EN with only the new art on screen; settings proven by RAM; stock characters draw as often as without the
roster; frames from an image; the demo projects' evolution paths (STAR, PUFF, the stock secret still there); the
app flow in headless Chrome with its ROM checked in the emulator.
