# How a character moves and animates

Four tables decide what the pet does on the screen. All four are editable in **Tables**. Everything below comes from
the decoded tables of the Japanese P1 (P1J); the other bases use the same layout.

| Table | One entry is | It says |
|---|---|---|
| **Poses by state** (`char_state`) | 1 byte per character and state | which two of the character's drawings (poses 0-F) the state uses: low digit = pose A, high digit = pose B |
| **Moves by state** (`behaviour`) | 1 byte per character and state | high digit = which **movement script** moves it about, low digit = which **animation pattern** switches its poses |
| **Movement steps** (`movement`) | steps of 3 fields | `hold` (frames to stay), `flags` (what to draw), `x` (where), and optionally `then` (go to another step) |
| **Animation steps** (`animation`) | steps of 2 fields | `hold`, `flags` (2 = show pose B instead of A, 8 = mirrored), and optionally `then` |

States: 0 egg / none, 1 walk, 2 eat, 3 sleep, 4 poop, 5 play, 6 no, 7 happy, 8 angry, 9 sick, A dying.

## Reading the fields

- **Movement `x`:** an even value is a place, odd values are steps.
  - Even: where the pet's left edge goes, 2 per screen column (`10` = the middle, `08` one column left of it, `14` two right).
  - Odd: a move from where it is. `FB` (−5) and `FD` (−3) go left; `03`, `05` and `07` go right.
- **Movement `flags`:** 8 draws the top half, 4 the bottom half, 2 faces the other way. `12` (8 + 4) is the whole pet, `15` the whole pet facing the other way; bit 1 is set in the stock `15` and its use is not known yet.
- **`hold`:** how long the step stays before the next one, in the game's animation frames (0 = move straight on).
- **`then`:** after this step, go to that step number instead of the next. This is how a script loops.
- **Entries:** a script or pattern number points at its first step (movement 0 → step 0, 1 → step 1, 2 → step 10 …).

## A worked example: Mametchi walking (P1J)

Mametchi's **Moves by state** cell for state 1 (walk) is `05`: movement script **0**, animation pattern **5**.
Its **Poses by state** cell for walk is `11`: pose A = 1, pose B = 1.

- **Movement script 0** is step 0 only: `hold 15, flags 12, x 10, then 0`. The whole pet is drawn at the middle of the
  screen, and the step repeats forever: it stays in place.
- **Animation pattern 5** is steps 12 and 13: `hold 1, flags 0` (pose A, facing as drawn), then
  `hold 1, flags 15, then 12` (flags include 2 and 8: pose B, mirrored; bits 1 and 4 are set too, their use not yet known), then back to step 12. With A and B both being
  drawing 1, it flips the same drawing left and right every other frame.

A script that walks, movement script 2 (steps 10-15):

| step | hold | flags | x | then | what it does |
|---|---|---|---|---|---|
| 10 | 0 | 12 | `10` | | to the middle |
| 11 | 1 | 12 | `FB` | | a step to the left |
| 12 | 0 | 15 | `0C` | | turn round, stand at column 6 |
| 13 | 0 | 12 | `08` | | to column 4 |
| 14 | 2 | 15 | `07` | | turned, a step to the right |
| 15 | 0 | 12 | `14` | 10 | to column 10, then start again at step 10 |

So to make a character walk left and right, give its walk cell a movement script like 2 (high digit 2) and an
animation pattern that switches between its two walking drawings: for example `20` = script 2 and pattern 0
(steps 0-1: `hold 1, flags 0` pose A, then `hold 1, flags 3, then 0` pose B, and back). Pattern 1 (steps 2-3) is
different: its last step says `then 3`, so after pose A it stays on pose B. Then set its Poses by state walk cell to its two walking drawings,
for example `32` = pose A drawing 2, pose B drawing 3.

## Trying it

In **Tables → Moves by state**, click a cell to see the character play that state on the screen mockup above the table.
Movement and Animation steps have the same mockup. **Build & preview → Play it live** shows it in the emulator.

## By time of day (module `daytime`, 24 Dec)
Under **Tables → Poses by state / Moves by state**, "By time of day" holds sets of cells that replace the table's at some hours, or on a calendar special day:
```json
{"use": "daytime", "params": {"sets": [{"name": "night", "hours": [20, 6], "poses": {"5": {"1": "33"}}, "moves": {"5": {"1": "00"}}}]}}
```
- **How:** the game reads a character's cells in CHARSTATE (0x0465) when its state changes: `PSET 0A; CALL BD` for poses (0x046E), `LDX 0x00; CALL 84` for moves (0x0473). Both calls go through a hook. If the set in force (a RAM nibble the rules set by the clock) has a cell for this character and state, the hook writes that byte the way a table cell does (`LBPX`); otherwise it reads the table as before.
- **Cost:** a few words per cell. No second copy of the tables (that would cost about 180 bank-0 words each).
- **When it shows:** a change shows from the pet's next change of state (eating, sleeping, playing).
- **Tested:** tests/test_daytime.py. At 10:00 a child walks about with its stock cells; at 14:00, in a 13-17 set, the set's poses are read and its moves keep it standing in the middle.
