# P1 and P2 minigames

Choose **Games & extras** to pick an arcade. Keep GUESS on P1 or HI-LO on P2. The Eight preset adds SLOTS, 21, BEAM, BOLT, FISH, STACK and RUSH. Use **Compare without** to see how much room a game costs in your project.

For a shareable game start in [Workshop](MODS.md) and edit SYNC. The following notes cover the lower-level P1/P2 module format. [Game examples](../TamaKit-Studio/TamaKit/games/) contain complete recipes.

A minigame is a small JSON program. tamakit compiles it into the ROM and adds it to the game menu.

```json
{"name": "react", "title": "REACT", "about": "...",
 "vars": ["rounds", "wins", "d", "early", "hit"],
 "pictures": {"heart": {"rows": [".##.##..", "########", "...", "........"]}},
 "start": [["start_checks"], ["intro"], ["set", "rounds", 5], ["while", [">", "rounds", 0], [ ... ]],
           ["score", "wins", 5], ["weight_down"], ["end"]]}
```

In a project:

```json
{"use": "game_menu", "params": {"games": ["stock", "HL", "Card", "MG_react"], "names": ["GUESS", "HI-LO", "CARDS", "REACT"]}},
{"use": "minigame", "params": {"program": "../../games/examples/react.json"}}
```

In this example `games` holds 4 entries: `"stock"` (the base ROM's own game), a hand-written game's label (`HL`, `Card`, `Slots`)
or `MG_<name>` for a compiled one. Use one `minigame` module per program. Without game_menu, a list menu can
be the place games return to (menus `games_return`, docs/MENUS.md).

## The language



- **Variables:** up to 15 nibbles (0-15) in the game RAM area 0x80-0x8E. Built in are `happy`, `hunger`, `event`,
  `seconds`, `discipline` and `idle`, plus `odds`, `suspense_win` and `suspense_lose`. The last three are the
  character's GUESS settings and are P1 only.
- **Statements:** `start_checks`, `intro`, `set` / `add` / `sub` (value, variable or `["random", n]`), `clear`,
  `present`, `wait`, `glyph`, `digit`, `picture`, `picture_n`, `text`.
  - `pet`: show / draw / overlays / look_left / look_right / state N. `draw` and `look_*` do not present: add
    glyphs, then `overlays` shows the frame (as the stock GUESS draws its arrow over the turned pet).
  - `intro`, or `["intro", [statements]]`: see *Openings* below.
  - `do`: run one of the program's `routines` (`"routines": {"name": [statements]}`), for drawing needed twice.
  - `sound`, `beep`, `react` (win / lose with a jingle), `reward`, `penalty`, `weight_down`, `score`.
  - `read_keys`, `idle_reset`.
  - Flow: `if`, `loop`, `while`, `repeat`, `break`.
  - Endings: `end`, `quit`, `exit`, `no`.
- **Conditions:** `==`, `!=`, `<`, `<=`, `>`, `>=`, `key` A/B/C, `idle_over`, `round_win` (the stock GUESS decision),
  `odd`, `asleep`, `event_due`, `not`, `and`, `or`.
- **Added in M8 (for menus, usable by games):** `goto` (leave for a label or a stock address, optionally with A set),
  `"ram": {"name": "0x073"}` (named RAM nibbles), `"kind": "menu"` (no start checks needed).
- **Pictures:**
  - `rows` of `#` and `.`: 8 or 16 rows, width a multiple of 4 (4-32).
  - Or a character's pose from the ROM: `pose_of`, `pose`, `mirror`, with `crop` and `band` to keep a part.

The checker refuses a program that:
- never ends;
- skips `start_checks`;
- has a loop that neither shows a frame nor waits (otherwise the pet's clock and the keys would stop);
- has a picture of the wrong size;
- uses an unknown statement or variable, or a value outside 0-15.


## Openings

The stock games draw their first game screen, then show the hearts screen, then wipe from the hearts into the game.
A port must do the same, or the wipe uncovers whatever was on the screen before, such as the pet's happy / angry
animation:
- **Screen drawn before `intro`:** as GUESS (pet), HI-LO (number and baby) and CARDS (table).
- **Screen drawn inside the intro:** as SLOTS (frame and reels). Use `["intro", [statements]]`: hearts screen, then
  the statements, then the wipe.

After the wipe, the intro sets the wipe's scroll offset (M2A-2B) back to 0, as the hand-written SLOTS does. Without
that, the screen is drawn 2 columns off; the SLOTS port showed it, found 20 Dec.

## How it compiles

- **Game code** goes in bank 0. It calls the game's own routines: drawing, keys, sound, pet animation, reactions,
  hearts, the score screen. Code in bank 1 cannot call bank 0 and return, because the return lands in the wrong
  bank.
- **Pictures** go in bank 1, cut into 4 x 8 pieces of 4 words each.
  - Up to 4 pieces side by side sit in one 16-word row of a page. One call draws them: a 10-word piece runner in
    the pieces' page.
  - Each picture has a drawing routine in bank 1, entered through a 4-word door in bank 0.
  - `picture_n` chooses its picture in bank 1.
- **Shared code** (72 words, once per ROM, placed by the first `minigame` module):
  - `MGStart`: the start checks. When the pet cannot play, it drops the game's return address with three
    `INC SP` and leaves.
  - `MGIntro` (= `MGHearts` + `MGWipe`), `MGScore`, `MGEnd`.
  - `MGRnd` / `MGSeed`: random numbers. The seed sits in one spare-RAM nibble and is mixed with the 36 Hz counter,
    so two draws in a row differ.
- **Optimizer:**
  - jump fixes: a skip over a jump becomes one inverted jump; jumps to the next line, jumps to jumps, unused
    labels and unreachable code go;
  - a data-flow pass drops every XP / X load whose value is already known on every path.

  The four reference games shrink by 9-13%.
- **XP:** the stock XP=0 helper `CALZ EF` loses A. The compiler uses `CALZ F2` (loses B) when A must be kept, and
  `CALZ EF` when B must be kept. Both are on the P1/P2 layouts.
- **`round_win`** calls the stock decision routine with the character's odds. It first stirs the 36 Hz counter with
  the seed: otherwise the result follows the game's own timing, which repeats every round.


## The games pack (21 Dec)

`games/pack/` (made by tools/make_game_pack.py): JUMP (jump the cactus with B; faster at 10 and 20; 30 wins), DICE
(stop your spinning die with B, then the pet rolls; higher wins), QUICK (a quick draw: B after the "!", before the
pet; early is a foul), STOP (stop the marker in the box; faster each round), PICK (find the heart under one of three
cups: A moves, B picks). Each about a minute, +1 happy heart for a win, -1 weight per game, C quits. Projects:
projects/games_pack/ (four to a menu). Fits: P1J four games with the room modules (no_lcd_test, overlays_bank1);
P2J four games likewise. Four picture-heavy games and the games-played count together do not fit on P2 (three do).
Pictures that are the same pixels share their pieces, and a game whose pictures do not fit as groups is placed piece
by piece. Checked by tests/test_game_pack.py.

## SLOTS, smaller (24 Dec)
`games/slots.json` (SLOTS in the minigame language) now keeps the "how far the reel coasts" choice, used for B and for the idle stop, in one routine (`kick`). It takes 241 bank-0 words: 250 before this change, 276 before the optimizer. The hand-written module takes about 260 (222 + 38). Its pictures and their drawing are in bank 1.
- **Same game:** tests/test_minigames.py plays it with forced payouts, checks the reel speed against the hand-written one, and checks that the frame is the original pixel for pixel.
- **Why not much smaller:** the rest is the reel and payout logic itself, not repeated code.
