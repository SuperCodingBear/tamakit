# ROM notes (findings with evidence)

> The public TamaKit loads Bandai's own dumps only: Japanese P1, Japanese P2 and the retail English P1 (docs/EDITIONS.md). Other ROM ids below are code layouts the kit knows.

Confirmed = shown in the emulator; inferred = read from code only.

## Developer LCD test mode (confirmed, all 7 bases, all 30 products)
- Hold **A** while the device powers on. `ColdStart` (0x022A) reads input port K4 (`MF40 & 7` → M270); A held = 3
  → `LcdTest` (0x0256) instead of the game.
- Screens: all pixels on → (B) checkerboard 5A/A5 → (B) the inverse → (B) the game starts at the egg **without** the
  clock-setting screen.
- Regression: `tests/scenarios.py` scenario `lcd_test_mode` (frames). No product changes 0x0256–0x02BF.
- The English P1 builds (P1-EN, P1-JPtoEN) rewrote 0x0264–0x02FB (the code after the test); the test still works.

## Unreachable debug code, P1J 0x027D–0x029B (inferred)
- Not referenced from anywhere and never executed in any coverage run.
- Reads the buttons on a blank screen: one button sets seconds to 59, another minutes and seconds to 59, the third
  seconds to 56; then beeps and returns to the main screen. Looks like a leftover clock-rollover test helper.
- Removed / rewritten in the English P1 builds. Left untouched in the Japanese bases.
- Answered by the user (24 Dec 2026): this LCD test is the "hidden developer menu"; there is no other one.

## English bases vs Japanese originals (confirmed by word comparison)
| Base | Differs from | Words | Pages touched |
| --- | --- | --- | --- |
| P1-EN | P1J | 598 | 02 (code after the LCD test), 05, 08, 0B, 13–17 (graphics, font) |
| P1-JPtoEN | P1J | 520 | same code pages as P1-EN; fewer graphics |
| P2-A-JPtoEN | P2J | 293 | 08, 0B, 14, 16, 17 |
| P2-B-JPtoEN | P2J | 556 | also 07, 0A, 0C, 0D, 12, 13: a different P2 release (B) |
| P2-EN | P2J | 473 | same extra pages as P2-B: P2-EN is the B release |
- P2-EN and P2-B babies first poop after about 60 minutes (3,620 s) vs about 15 minutes on the others.

## Emulator guard
- `TRAP` now means a runaway: executing an empty word (0xFFF) or an address outside the ROM. The old rule used
  fixed P1J address ranges and flagged normal graphics code in every build.
- `BADGFX` still uses the stock page layout and over-reports on the all-in-ones (remapped glyph page); to be
  replaced by the validator's own model (M3). `GUARD_MAXSTATE=C` accepts the GUESS look state used by the P2 all-in-one.

## Spare RAM (coverage census, confirmed for P1J, P2J, P1-EN)
Nibbles written only by the RAM-clear routine and read only by the block-copy routine in every coverage scenario
(boot, care, sickness, discipline, every evolution path, death, menus, fuzzing). "Spare" means unused in those runs, not
proven unused on every code path: a module that claims one must still pass the regression suite.

| Base | Count | Ranges |
| --- | --- | --- |
| P1J | 143 | 00A–00F, 016–021, 044–045, 052–053, 056, 05B, 060–061, 071–072, 079–07A, 07F, 085–08F, 0AB, 0B0–0D5, 218–22F, 24A–26F |
| P2J | 139 | as P1J except 071–072 (P2 game) and 0B0–0D3 |
| P1-EN | 143 | as P1J except 0AB–0D1 |

Already claimed by our builds: 00A (egg variant), 00B (card / HI-LO mode), 00C (game menu choice).

## RAM across a death (confirmed, P1J and P1 all-in-one)
After a death, the A+C restart runs the cold start, which clears RAM pages 0–2: nothing survives into the next
generation. Multi-generation rules (M6) need the clear routine to skip a reserved block, plus a check value so that
random RAM after a battery change is not mistaken for saved data. Removing the battery always loses everything.

## Hatch time (confirmed, P1J and P2J)
- The cold start loads the egg countdown M7C = 5 (`LD MX,5` at P1J 0x1215, P2J 0x1213). It counts down once a minute
  (P1J 0x0C7B–0x0C81); at 0 the egg hatches and M7C becomes F (\"alive\"). First tick about 71 s after power-on, hatch
  at about 317 s. One nibble edits the hatch time (1–14 minutes).

## English P1 model (P1-EN, confirmed by the research pipeline)
- Every gameplay table (events, menu, evolution, settings, character × state, behaviour, poses, movement, animation,
  minigame constants) and every jingle is identical to P1J at the same addresses.
- Code moved only in page 02 (after the LCD test): LcdFill 0x0267→0x026B, MainLoopInit 0x029C→0x0293, MainLoop
  0x02A0→0x0297, KeySoundAndDebounce 0x02CC→0x02C3, and Mul3Add 0x05F5→0x05F3; the dead debug code is gone.
- 145 of 148 P1J labels transferred automatically; the 3 that did not are Japanese text strings (MEAL/SNACK, ON/OFF,
  HAPPY), replaced by English text.

## Death rules (confirmed by scenarios on the 7 bases and both all-in-ones)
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

## English base models: comparison with the Japanese originals (tools/compare_models.py)
All four remaining English bases were mapped with the research pipeline (build/research/<id>/map.json).
| Base | Compared with | Result |
|---|---|---|
| P1-JPtoEN | P1J | every table and jingle identical; same 5 routine moves as P1-EN (page 02, Mul3Add); 3 JP text labels replaced |
| P2-A-JPtoEN | P2J | every table and jingle identical; no routine moved; 3 JP text labels replaced |
| P2-EN | P2J | B release. Character-state, behaviour and pose tables differ (below); settings identical; no routine moved |
| P2-B-JPtoEN | P2J | B release with one more change: the settings table (below) |

B release table changes (both P2-EN and P2-B unless noted), recorded as data, meaning not yet traced:
- Pose table (top): char 2 code 9, char 3 codes 7 and 10 change 0F→32; char 8 codes 6 and 7 change to 7F.
- Character B (secret) rows: P2-EN changes char-state B.7 (44→21), behaviour B.7 (05→00) and 5 pose codes; P2-B changes
  char-state B.5 (44→00), B.7 (44→20), behaviour B.1 (90→70) and 3 pose codes. The two B builds treat the secret character differently.
- P2-B only: settings index 0x1561/0x1562 point characters 9 and A at the blocks of characters 7 and 6, so they share
  their settings; the freed blocks (0x15D0–0x15DF) hold other data. Effect: character 9 now wakes 11:00, sleeps 23:00, etc.
Editors must read these tables from each base's own model, never from P2J.

## Power-on test modes: only the LCD test exists in the 1997 ROMs (confirmed on all 7 bases)
- The boot code (P1J 0x023B–0x023F) reads the buttons once and checks for exactly "A held, B and C released". Any
  other combination boots normally.
- `tools/boot_combos.py` powers on every base with each of the 7 combinations held, then presses A/B/C. Only hold-A
  runs code a plain boot does not (the LCD test, P1J 0x0256–0x027C). The other combinations either run nothing new
  (C, A+C) or only confirm the clock-setting screen because B is held (B, A+B, B+C, A+B+C). No combination plays extra sounds.
- Code never reached in any run (corrected 19 Dec after a tracer fix, see below): the spare interrupt-vector slots, one
  word at 0x0300, the leftover 6-word P1 game routine at P2 0x0900, one settings-index word at 0x1558 on the English
  bases, and the clock debug code at 0x027D-0x029B (P1J; 0x027E-0x029C on all P2 bases; removed from the English P1s):
  it sets the clock to xx:59 or xx:56 and beeps. No sound test or button test exists anywhere.
- Tracer fix (legacy/trace_rom.py): words seeded from emulator coverage were traced without the PSET just before
  them, so `PSET 0C; CALL E2` at P2 0x0693 was read as a call to 0x06E2 and NOP7 filler was marked as code. All 7
  models were rebuilt: P2 bases now show 100 free words (was 65), including 0x06DE-0x06FF, and the dead debug code
  above now shows as unreached (the bug had made it look reached). The rom_map deliverable from before M0 has this error.
- The A+C sound test (17 sounds) and B+C screen/button test reported online belong to the 2018 "Tamagotchi Original"
  re-release, which runs different firmware. Hold A at reset on the 1997 units and in TamaTool for the LCD test.
- Dev kit consequence: "preserve the hidden test menu" = keep 0x0256–0x027C and the boot check at 0x023E intact
  (both all-in-ones do). A sound test would be a new feature (candidate for M9, the sound editor).

## Letter (glyph) drawing limits (confirmed, all 7 bases, 20 Dec)
- The letter routine at 0x07A3 takes a letter id; ids 0x40 and up are drawn blank (`CPI B,4; JPNC` at 0x07AB).
- Letter pictures are fetched through 0x0000: page index = M02 & 7, table 0x1000 + 4 x page (`LDM A,0; LDM B,1;
  PSET 0x10+page; JPBA`), entered by `CALL 0x23` at 0x1020. Page index 8 (letters 0x40-0x5F) therefore wraps to
  page 0x10 unless a stub at 0x1023 routes it (two_eggs, or font.glyph_page8). In the stock ROMs 0x1024-0x102F are free.

## Pet states on P1 never go above 0x0A (confirmed, P1J / P1-EN / P1-JPtoEN, 20 Dec)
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

## The clock face, more (24 Dec 2026, P1J and P1-EN side by side)
- **Same routine in both:** 0x05A6-0x05E2 is the same in P1J and P1-EN. Only the digit-drawing helpers at the end differ (P1J 0x05F5 / 0x05F1, P1-EN 0x05F3 / 0x05EF: the digit graphic index × 4, then the generic fetch at 0x0000 with M0-M2 = offset and page).
- **The hour:** it is converted by 0x05E3 (called at 0x05B7 with X = 0x08), which writes the hour digits into M8 / M9.
- **AM / PM:** bit 3 of M9 picks graphic 0A or 0B, drawn at 0x05C4 (`PSET 07; CALL A5`). Both releases show AM / PM.
- **For a 24-hour clock:** replace the call at 0x05B6-0x05B7 with a BCD conversion of M14 / M15, and leave out the AM / PM draw.
- **For moving the time:** the screen position comes from RAM (0x05B8-0x05BB: `LDX 0x3A; LDPX A, MX; LDXH MX; LDXL A`), set by the three callers (next section).

## The clock face: placement and the seconds bar (24 Dec 2026, all 7 bases; this replaces the first "what does not work" notes)
- **The position byte does work.** Patching only the caller at 0x04F1 changed nothing, because the clock screen is drawn by the other two callers. All three must be patched: P1J 0x02A1, P1-EN 0x0298, P2 0x02A2, then 0x04F1 and 0x0592 on all. They are found by pattern: `LBPX 0xC4` followed by `CALL 05A6`.
- **What the byte means:** 2 per column. Bit 7 picks the screen half where the time is drawn: C4 = top (the toy), 44 = bottom. The AM / PM mark and the seconds digits are drawn relative to it, the mark in the other half.
  - A nibble step (C5) breaks the picture: rows wrap inside the 8-dot band. So the time moves only by whole halves.
- **The scene behind the face:** see SCENES.md. The clock screen is the right half of the 64-column buffer (X 0x40 / 0xC0).
- **0x080D clears memory:** it blanks 2·A nibbles at X in page 1 (A = 0: 16 nibbles). 0x0AF0 is a delay (`LDI A,4; LDI B,4` = wait).
- **The "decoration" at the bottom right is the seconds bar.**
  - **What it shows:** five marks, 3 columns apart from column 17 of the bottom half (X = E2), that fill one a second and empty again over ten seconds.
  - **Where it is drawn:** by the clock screen right after the face (P1J 0x02A4-0x02B5, `LDX 0xE2` at 0x02AC; P1-EN 0x02A3; P2 0x02AD), on the power-on clock screen and on the clock screen reached with B.
  - **The pictures:** page 5 picture 20 (0x1550, filled: a solid chevron) and 21 (0x1554, empty: an outline), each 4 words (`LBPX, LBPX, RETD, RETD`, one column each, bit 0 = top dot). Each mark's 4th column is covered by the next mark.
  - **The rest of page 5:** the clock's big digits 0-9 (0x1500, pictures 0-9) and small (seconds) digits 0-9 (0x1528, pictures 10-19). The per-character settings index starts at 0x1558.

## Bank-0 data left after the room-makers (24 Dec 2026, P1J and P2J, from data/word_class.json)
With no_lcd_test, bank1_tables, overlays_bank1 (P1) and the sound table in bank 1, the stock ROM keeps only about 30 non-code words in bank 0: two 8-word bit tables (0x07D8, 0x0800), a 3-word table at P2 0x0E0E, and single unreached words. The other ~3,000 owned words are the game's code; moving code to bank 1 would mean bank-switch wrappers for every routine moved, so it is not done. The dead clock debug code (P1J 0x027D-0x029B) is already freed by no_lcd_test.
