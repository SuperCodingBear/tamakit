# P1 and P2 mapping notes

These notes describe the supported [originals](EDITIONS.md). Addresses are word offsets. Use the ROM map for the actual allocations in a project.

## Developer LCD test mode (confirmed, the P1/P2 layouts)
- Hold **A** while the device powers on. `ColdStart` (0x022A) reads input port K4 (`MF40 & 7` → M270); A held = 3
  → `LcdTest` (0x0256) instead of the game.
- Screens: all pixels on → (B) checkerboard 5A/A5 → (B) the inverse → (B) the game starts at the egg **without** the
  clock-setting screen.

## Unreachable debug code, P1J 0x027D–0x029B (inferred)
- Not referenced from anywhere and never executed in any coverage run.
- Reads the buttons on a blank screen: one button sets seconds to 59, another minutes and seconds to 59, the third
  seconds to 56; then beeps and returns to the main screen. Looks like a leftover clock-rollover test helper.
- Removed / rewritten in retail English P1. Left untouched in the Japanese bases.



## Emulator guard
- `TRAP` now means a runaway: executing an empty word (0xFFF) or an address outside the ROM. The old rule used
  fixed P1J address ranges and flagged normal graphics code in every build.


## Spare RAM (coverage census, confirmed for P1J, P2J, P1-EN-retail)
Nibbles written only by the RAM-clear routine and read only by the block-copy routine in every coverage scenario
(boot, care, sickness, discipline, every evolution path, death, menus, fuzzing). "Spare" means unused in those runs, not
proven unused on every code path: a module that claims one must still pass the regression suite.

| Base | Count | Ranges |
| --- | --- | --- |
| P1J | 143 | 00A–00F, 016–021, 044–045, 052–053, 056, 05B, 060–061, 071–072, 079–07A, 07F, 085–08F, 0AB, 0B0–0D5, 218–22F, 24A–26F |
| P2J | 139 | as P1J except 071–072 (P2 game) and 0B0–0D3 |
| P1-EN-retail | 143 | as P1J except 0AB–0D1 |

Already claimed by our builds: 00A (egg variant), 00B (card / HI-LO mode), 00C (game menu choice).


## Hatch time (confirmed, P1J and P2J)
- The cold start loads the egg countdown M7C = 5 (`LD MX,5` at P1J 0x1215, P2J 0x1213). It counts down once a minute
  (P1J 0x0C7B–0x0C81); at 0 the egg hatches and M7C becomes F (\"alive\"). First tick about 71 s after power-on, hatch
  at about 317 s. One nibble edits the hatch time (1–14 minutes).


## Death rules (confirmed by scenarios on P1 and P2)
Checked by the event routine (P1J 0x0F5B–0x0F75). Any one of them sets event 6 (die):
| Rule | Condition | Baby? | Scenario |
|---|---|---|---|
| Sick too often | times sick M49 ≥ 3 | yes | death_sick_three_times |
| Starved | hunger-zero counter 0x20A–C: M20C ≥ 2 and M20B ≥ D | no (skipped) | death_starved |
| Sick too long | while sick, counter 0x20D–F: M20F ≥ 1 and M20E ≥ 6 | no (skipped) | death_sick_too_long |
| Old age | M4F ≥ 5 | yes | death_old_age |
For a baby, the starve and long-sickness checks are skipped: the baby only dies by the sick-count or old-age rules (scenario baby_spared_starving_and_long_sickness).
No death when every value is one below its limit (scenario no_death_below_limits).
The order is fixed: the death checks come before evolution (event 5), poop (event 4) and the sickness roll.
Hypothesis, not yet traced: what M4F counts (the code compares it with 5 like a stage of life), and the exact meaning of the counter units.


## Power-on test modes: only the LCD test exists in the 1997 ROMs (confirmed on the P1/P2 layouts)
- The boot code (P1J 0x023B–0x023F) reads the buttons once and checks for exactly "A held, B and C released". Any
  other combination boots normally.

## Letter (glyph) drawing limits (confirmed, the P1/P2 layouts, 20 Dec)
- The letter routine at 0x07A3 takes a letter id; ids 0x40 and up are drawn blank (`CPI B,4; JPNC` at 0x07AB).
- Letter pictures are fetched through 0x0000: page index = M02 & 7, table 0x1000 + 4 x page (`LDM A,0; LDM B,1;
  PSET 0x10+page; JPBA`), entered by `CALL 0x23` at 0x1020. Page index 8 (letters 0x40-0x5F) therefore wraps to
  page 0x10 unless a stub at 0x1023 routes it (font.glyph_page8). In the stock ROMs 0x1024-0x102F are free.


## P1 character states

Every write to the state nibble M5E in the stock code, found by scanning every instruction and every pointer
(X / Y set from a constant and stepped by the writes that follow):
- direct: 0x062E / 0x0661 (5), 0x0763 (1, at reset, LBPX 0x10 at 0x5D), 0x0FFA (1, LBPX 0x11 at 0x5D);
- 0x0596 the everyday state: 3 asleep, 9 sick, else 1 (written at 0x05A2);
- the animator 0x08A8 / 0x08A9, entered with constants: 0x03D6 (A), 0x060B / 0x06D3 / 0x0AED (8), 0x0621 / 0x0754
  (6), 0x0D91 (7), 0x0FF5 (2).
So states are 0-A. The death sequence (event 6) with M4E "life over" set reads the character's state-4 cell at
0x03DE and plays its high digit (Marutchi: B) through 0x03ED, but that digit is an animation number, not a state:
in the emulator, all 12 characters dying, with and without M4E, never execute a state B-F cell.
Consequences: the char_state cells 0x0A00 + 16 x char + 0xB..0xF and the behaviour cells 0x0B00 + ... are never
read; 117 of them are data (57 + 60; 0x0ABD-0x0ABF are the lookup's own code), in runs of 5. Only the game
language's `pet state N` could set more (shipped games use 5); a build that reuses those cells must refuse N >= 0xB.

## Screens (24 Dec 2026, emulator traces on P1J; same call sites on P2J)
- **Pet drawing:** the routine DRAWCHAR at 0x0486 (P1 and P2) is called from 0x0052 (main screen, about 4 times a second once hatched), 0x050C (at hatching), 0x0632 / 0x066A (P1; 0x0614 / 0x0639 on P2) and 0x08BA (at hatching). The egg is character 0; the main screen draws it through 0x0052 too. This is the hook site for a scene shown instead of the egg.
- **The clock face** (P1J 0x05A6-0x05FF) copies the time M10-M13 into M04-M07 and draws the digits with 0x05F5 / 0x05F1 and the small-graphic routine 0x07A5 (graphics 0A / 0B by the seconds' bit). It is the hook for a clock designer.
- **The emulator's boot script** (tamakit/emu.py BOOT) ends on the clock screen, so the egg is not on screen in runs from power-on until it hatches (about 317 s).

## The clock face, more (24 Dec 2026, P1J and P1-EN-retail side by side)
- **Same routine in both:** 0x05A6-0x05E2 is the same in P1J and P1-EN-retail. Only the digit-drawing helpers at the end differ (P1J 0x05F5 / 0x05F1, P1-EN-retail 0x05F3 / 0x05EF: the digit graphic index × 4, then the generic fetch at 0x0000 with M0-M2 = offset and page).
- **The hour:** it is converted by 0x05E3 (called at 0x05B7 with X = 0x08), which writes the hour digits into M8 / M9.
- **AM / PM:** bit 3 of M9 picks graphic 0A or 0B, drawn at 0x05C4 (`PSET 07; CALL A5`). Both releases show AM / PM.
- **For a 24-hour clock:** replace the call at 0x05B6-0x05B7 with a BCD conversion of M14 / M15, and leave out the AM / PM draw.
- **For moving the time:** the screen position comes from RAM (0x05B8-0x05BB: `LDX 0x3A; LDPX A, MX; LDXH MX; LDXL A`), set by the three callers (next section).

## The clock face: placement and the seconds bar (24 Dec 2026, the P1/P2 layouts; this replaces the first "what does not work" notes)
- **The position byte does work.** Patching only the caller at 0x04F1 changed nothing, because the clock screen is drawn by the other two callers. All three must be patched: P1J 0x02A1, P1-EN-retail 0x0298, P2 0x02A2, then 0x04F1 and 0x0592 on all. They are found by pattern: `LBPX 0xC4` followed by `CALL 05A6`.
- **What the byte means:** 2 per column. Bit 7 picks the screen half where the time is drawn: C4 = top (the toy), 44 = bottom. The AM / PM mark and the seconds digits are drawn relative to it, the mark in the other half.
  - A nibble step (C5) breaks the picture: rows wrap inside the 8-dot band. So the time moves only by whole halves.
- **The scene behind the face:** see SCENES.md. The clock screen is the right half of the 64-column buffer (X 0x40 / 0xC0).
- **0x080D clears memory:** it blanks 2·A nibbles at X in page 1 (A = 0: 16 nibbles). 0x0AF0 is a delay (`LDI A,4; LDI B,4` = wait).
- **The "decoration" at the bottom right is the seconds bar.**
  - **What it shows:** five marks, 3 columns apart from column 17 of the bottom half (X = E2), that fill one a second and empty again over ten seconds.
  - **Where it is drawn:** by the clock screen right after the face (P1J 0x02A4-0x02B5, `LDX 0xE2` at 0x02AC; P1-EN-retail 0x02A3; P2 0x02AD), on the power-on clock screen and on the clock screen reached with B.
  - **The pictures:** page 5 picture 20 (0x1550, filled: a solid chevron) and 21 (0x1554, empty: an outline), each 4 words (`LBPX, LBPX, RETD, RETD`, one column each, bit 0 = top dot). Each mark's 4th column is covered by the next mark.
  - **The rest of page 5:** the clock's big digits 0-9 (0x1500, pictures 0-9) and small (seconds) digits 0-9 (0x1528, pictures 10-19). The per-character settings index starts at 0x1558.

## Bank-0 data left after the room-makers (24 Dec 2026, P1J and P2J, from data/word_class.json)
With no_lcd_test, bank1_tables, overlays_bank1 (P1) and the sound table in bank 1, the stock ROM keeps only about 30 non-code words in bank 0: two 8-word bit tables (0x07D8, 0x0800), a 3-word table at P2 0x0E0E, and single unreached words. The other ~3,000 owned words are the game's code; moving code to bank 1 would mean bank-switch wrappers for every routine moved, so it is not done. The dead clock debug code (P1J 0x027D-0x029B) is already freed by no_lcd_test.
