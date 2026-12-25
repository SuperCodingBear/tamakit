# Data tables (M4)

> The public TamaKit loads Bandai's own dumps only: Japanese P1, Japanese P2 and the retail English P1 (docs/EDITIONS.md). Other ROM ids below are code layouts the kit knows.

    python3 -m tamakit tables list                    # the tables
    python3 -m tamakit tables dump P1J evolution > evolution.json     # editable JSON of one table of a base

Edit the JSON and give it to the `tables` module in a project (put it before `bank1_tables` / the two-egg modules):

```json
{"use": "tables", "params": {"evolution": { ...the edited JSON... }}}
```

Only words that change are written, each checked against the base first; the validator checks the result like any
other build. Decode -> encode gives back every word of every table on all 7 bases (`tests/test_tables.py`), and
the tables never overlap. Edits verified in the emulator: `tests/test_table_edits.py`.

| Table | Where | Editable form | Room |
|---|---|---|---|
| settings | index 0x1558 (12 words), 13-word blocks in page 15 | per character: wake / bed hour, hunger / happy interval (min), sickness countdown, medicine nibble, weight min / max, evolution or lifespan (min), discipline ticks / start, P1 game odds and suspense, three bites | one block per stock block; `same_as` shares one (P1: the egg and the baby; Bill and Mametchi; P2-B: 9 = 7, 10 = 6) |
| evolution | jump list after the JPBA near 0x0DC6, tables in page 0D | per branch (M50): entries in order, first match wins: min care mistakes, min discipline mistakes, next branch (F = final), character | the stock 42 words (21 rules, all used); more rules or branches: rewritten (below) |
| char_state | 0x0A00 + 16 x char + state | byte per character / state: low nibble pose slot A, high nibble pose slot B | fixed cells |
| behaviour | 0x0B00 + 16 x char + state | byte: high nibble movement script, low nibble animation pattern | fixed cells |
| poses_top / poses_bottom | pages 0C / 0D | per character: list of tile codes ((code & 7F) + 3 = tile at 0x1000 + 16 x tile, bit 7 mirror, 7F blank) | the lists must fill the page area exactly |
| movement | index 0x098B, steps 0x099B-0x09FF | steps: hold frames, draw flags, x (VRAM offset; even = absolute); a step with `then` jumps; entries -> step numbers | 101 words |
| animation | index 0x0BC0, steps 0x0BCA-0x0BE7 | steps: hold, flags (bit 1 pose B, bit 3 mirror); `then` jumps | 30 words |
| overlays | index 0x0E00, steps 0x0E0E-0x0E59 | steps: glyph byte (bits 0-5 small graphic, 6-7 extra hold, FF none), screen position; `then` jumps | 76 words (the overlay_repack module changes this area) |
| sounds | 0x0E7D-0x0EFC | notes: duration (ticks of 27 ms, minus 1), tone (low nibble pitch 0-7 or 8+ rest, high nibble envelope); `then` jumps; entries = the code's LD Y words, so sequences may move | 128 words |
| glyphs | 0x1600 + 8 x id, ids 00-3F | 8 x 8 pictures ('#' = dot) | fixed (P2-EN / P2-B: 62 glyphs) |
| texts | inline after LD X #90 / #98, and 0x0BE8 / 0x0BF0 / 0x0BF8 | glyph ids, FF = blank; a shorter string is padded with FF | each string keeps its length |

Safety rules: a record marked `same_as` must not carry values of its own (they would be ignored, so the encoder
refuses it); anything that does not fit is refused with the room available.

Not yet supported: table edits with `p2_two_eggs` (it rebuilds both eggs from the inputs), glyph edits with `two_eggs`
(the second egg has its own glyph page). Text is edited as glyph ids; letters as characters come with M5 (graphics).

## Module art as data

| Module | Parameter | Default |
|---|---|---|
| game_menu | `names`: 4 names, up to 5 characters (A-Z, 0-9, space - ! ? .) | GUESS, HI-LO, CARDS, SLOTS |
| cards_hilo, cards_p2 | `shapes`: 4 pictures, `back`: 1 picture, 10 rows of 6 | as shipped |
| slots | `symbols`: 5 pictures of 8 rows of 6 (strip order 7, cake, skull, BAR, heart) | as shipped |

## Evolution: more rules, more branches (21 Dec)
The game's table holds 21 rules in 42 words of page 0D, and the stock game uses all of them. When an edited table needs more, the tables module rewrites the game's own 54 words there (the rules, the reader EvoLookup and its jump list), at their fixed addresses:
- **The reader** (LDX 90; B:A = branch + the jump list's low byte; JPBA), then a jump list with one entry per branch.
- **Branches in page 0D:** as many as fit beside the reader and list, smallest first. A branch is the game's own LBPX … RETD words; RETD returns to the caller.
- **Every other branch goes to whichever bank has room.** It is entered by 4 words left in page 0D (PUSHF; DI; PSET; JP). Its last RETD becomes LBPX, and it leaves through the door 0x0A04 (POPF; RET).
- **The call site** (PSET 0D; CALL EvoLookup, found by its words: P1 0x0356) now calls the rewritten reader.
- **What is left of the 54 words** is released as free room.

Limits:
- 6 rules per branch: the rules are copied to RAM 0x90-0xA7 for the scan, and the RAM after it is used (spare_ram.json).
- Branches 0-14.
- The last rule of a branch must be 0 / 0, because the game's scan has no end marker.
- A rule hidden by one above it is refused, by name.

Room: a plain 12 KB P1J has almost no free words (27 in bank 0, 24 in bank 1), so 2 more rules need room from elsewhere: no_lcd_test (about 65 words), or the 16 KB size.

Checked in the emulator on P1J and P2J (tests/test_evolution_room.py, 24 checks), 12 KB with no_lcd_test and 16 KB with bank1_tables (page 0D's moved range ends at 0x0D7C, before the table). A new branch 7 after the good-discipline teen leads to 6 or 8 by care mistakes.
