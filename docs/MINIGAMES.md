# Minigames (M7)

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

`games` holds 4 entries: `"stock"` (the base ROM's own game), a hand-written game's label (`HL`, `Card`, `Slots`)
or `MG_<name>` for a compiled one. Use one `minigame` module per program. Without game_menu, a list menu can
be the place games return to (menus `games_return`, docs/MENUS.md).

## The language

Run `python3 -m tamakit minigame reference` for the full list, generated from the compiler so it never drifts.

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

Run `python3 -m tamakit minigame check GAME.json [--base BASE_ID]` to get the problems in plain words, or the
compiled size.

## Writing one with an LLM

```
python3 -m tamakit minigame prompt "a reaction game: press B when a heart appears" > prompt.txt
```

The prompt is self-contained. It holds:
- the language reference;
- what each statement does on the device;
- the limits;
- HI-LO as a worked example;
- your idea.

Paste it into any LLM, save the JSON answer as `games/<name>.json`, then run `minigame check` and build. REACT
(`games/examples/react.json`, project `projects/minigames/P1_react_demo.json`) was written this way, from the
prompt. Now and then it shows an empty heart instead, which must not be pressed (your idea, 20 Dec). In the emulator:
- it plays 5 rounds, shows the score and returns to the menu;
- a press soon after a full heart wins the round; missing it, or pressing before any heart, loses;
- pressing on the empty heart loses; leaving it wins.

While you wait, the pet stays in the middle doing its play animation: stock state 5, redrawn every pass, as in
GUESS. It used to wander, because `pet show` uses the idle animation; changed at your request, 20 Dec. The game
shows the screen with `present` rather than `pet overlays`, so no status icon (such as a reaction's sun) appears
where the heart does.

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
  `CALZ EF` when B must be kept. Both are on all 7 bases.
- **`round_win`** calls the stock decision routine with the character's odds. It first stirs the 36 Hz counter with
  the seed: otherwise the result follows the game's own timing, which repeats every round.

## Reference ports (exit check of M7)

`games/guess.json`, `hilo.json`, `cards.json` and `slots.json` are GUESS, HI-LO, CARDS and SLOTS rewritten in the
language. `tools/gen_ref_games.py` writes them, taking the card and reel art from the shipped modules. Two P1 test
builds hold them: `projects/minigames/P1_mg_guess_hilo.json` and `P1_mg_cards_slots.json`.

Checked in tests/test_minigames.py against the shipped P1 all-in-one, from the game menu:

| Game | Port vs hand-written |
|---|---|
| GUESS | 5 rounds, score, back to the menu; mean time 25.1 s vs 25.0 s |
| HI-LO | same; 23.8 s vs 23.8 s |
| CARDS | same; 31.7 s vs 32.1 s |
| SLOTS | reels 0.155 s vs 0.150 s a step; all 7 forced results pay as designed, on both eggs |

Both test builds also pass the validator and the play checks. `tools/compare_screens.py` draws the two versions
frame by frame, side by side.

Fixed after testing on the device (20 Dec):
- **CARDS and SLOTS:** the pet's animation showed during the wipe. They now draw their first screen first (see
  *Openings*).
- **GUESS:** no arrow and no turn after the key. The stock turn routine needs A = 0, and the stock game draws the
  arrow over the turned pet before showing it.
- **SLOTS frame:** the middle reel's borders were too thick, and the screen was 2 columns off after the intro. The
  frame is now pixel for pixel the original's in every frame, checked.

Known differences:
- **HI-LO and CARDS:** the baby turns every second (the hand-written ones use a hardware timer bit) and the key
  loop runs a little slower: 0.38 s vs 0.36 s per pass in HI-LO, 0.17 s vs 0.13 s in CARDS.
- **GUESS:** wins depend on the same odds. In emulator runs the port won 64% of rounds and the stock game 42%; the
  odds alone give 56%. The stock game's results follow its fixed timing.
- **SLOTS:** the starting reels are random, where the hand-written one takes them from the clock.

## Space: the honest part

| Game | Hand-written | Compiled port (bank 0 + bank-1 code + pieces) |
|---|---|---|
| HI-LO + CARDS | 392 words | 190 + 360 = 550 (+40%) |
| SLOTS | 288 words | 443 (+54%) |

Each compiled game also needs its pieces' page and a 2-word exit. The first one brings the 72 shared words.

The P1 all-in-one has only 67 free bank-0 words, so the compiled games cannot all replace the hand-written ones in
that ROM. The two test builds hold two ported games each. A ROM with one or two compiled games next to the
hand-written ones fits; REACT replacing SLOTS leaves 21 bank-0 words free.

To make room later:
- move the page-0E data tables (about 200 words) to bank 1, as `bank1_tables` does for pages 09-0D;
- a denser piece layout.

## Files

- `tamakit/minigame.py`: language, checker, compiler, optimizer, shared code.
- `tamakit/minigame_prompt.py`: reference text, LLM prompt, `minigame check`.
- `tamakit/modules/minigame.py`: the project module.
- `tools/compare_games.py`: plays both versions many times.
- `tools/compare_screens.py`: draws them side by side.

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
