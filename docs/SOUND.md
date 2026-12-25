# Sound (M9)

> The public TamaKit loads Bandai's own dumps only: Japanese P1, Japanese P2 and the retail English P1 (docs/EDITIONS.md). Other ROM ids below are code layouts the kit knows.

The Tamagotchi has one buzzer with 8 pitches. A small sequencer in the timer interrupt (36.57 Hz) plays jingles
from data. tamakit makes those jingles data you write:

```json
{"use": "sounds", "params": {
  "page": "bank1",
  "jingles": {"fanfare": "C7:3 F7:3 G#7:3 C8:6 -:2 G#7:3 C8:12", "tada": "G#7:4 -:1 G#7:4 C8:16"},
  "events": {"evolve": "fanfare", "game_win": "stock"}}}
```

## Writing a jingle

A jingle is a line of notes: `NOTE:ticks`. A tick is 27.34 ms; 37 ticks are about a second.

| Note | C8 | G#7 | F7 | D7 | C7 | G#6 | F6 | D6 |
|---|---|---|---|---|---|---|---|---|
| Hz | 4096 | 3277 | 2731 | 2341 | 2048 | 1638 | 1365 | 1170 |

- **Rests:** `-` (or `rest`).
- **Other names:** `p0`-`p7` also work, and `Ab7` / `Ab6` for G#.
- **Length:** 1-256 ticks (4 when left out). Longer notes are split.
- **Loop point:** `|` marks where a repeated jingle starts again, e.g. the stock hatch is `C7:4 | F7:3 C7:4`.
  The default is the first note.

Before building, listen: `python3 -m tamakit sound play "C7:3 F7:3 G#7:6" fanfare.wav` writes a square-wave preview
of the buzzer. `sound wav PROJECT.json DIR` writes all of a project's jingles; `sound wav BASE_ID DIR` writes the
15 stock ones. `sound list BASE_ID` shows the stock jingles, their notes and where the game plays them.

## Events

| Event | Stock | Played when |
|---|---|---|
| key_click | 0x94 | every key press |
| power_on | 0x80 | power-on and a new egg |
| call | 0xA5 | attention, sleep and discipline calls (repeated: the game asks for 8 repeats) |
| evolve | 0xAE | evolution (3 repeats) |
| hatch | 0xD1 | the egg hatches (6 repeats) |
| death_1 ... death_4 | 0xBF, 0xC4, 0xC9, 0xCE | dying: four rising stages |
| game_start | 0xD6 | game opening (hearts screen) |
| game_wait | 0x97 | game: waiting for a key |
| game_score | 0xE5 | game score screen |
| game_win, game_lose | 0x83, 0x9E | game: a round won / lost |
| scold | 0xF0 | discipline |

An event given a new jingle plays it wherever the game plays that sound, including the added games (their code
uses the same sound numbers).
- **Fits the stock jingle's space:** it is written there.
- **Does not fit:** it goes elsewhere in the sound page. The stock place gets a 1-tick rest and a jump to it.
- **Repeated events** (call, evolve, hatch): their calls are pointed straight at the new jingle, which loops back
  to its loop point.

The engine has one rule worth knowing: when a repeated jingle's last repeat ends, its final note is not played.
The stock jingles are written with that in mind, and the emulator shows it.

## Where the jingles live: `page`

- **`"stock"`** (default, fits the original size, 12 KB): the stock sound area 0x0E7D-0x0EFC. It is full (one spare
  word), so a new jingle must fit the space of the stock jingle it replaces.
- **`"bank1"`** (16 KB builds): all sound data moves to a free bank-1 page, at the same offsets, so every stock
  jingle and every game's sound number stays valid. Then:
  - about 120 words are free for new jingles (99 left after the demo's five);
  - the 128-word stock sound area in bank 0 is free for code: P1J goes from 22 to 144 free bank-0 words, P2J to 192.

  The sequencer's fetch (PSET 0E; CALL 7C) becomes a call through a 4-word bank-0 door into the new page and back
  by POP F; RET, the same pattern as the moved data tables. That costs 6 bank-0 words and a few cycles a tick.

Games can play any jingle by name: `["sound", "tada"]`. `["sound", id, n]` plays a repeating jingle n + 1 times
(0 = once), as the game's own counted calls do.

## Sound test

`python3 tools/gen_soundtest.py PROJECT.json OUT.json` writes a game (minigame language) that plays every stock
jingle and then the project's own:
- A next, B play, C leave;
- the number shows which one.

The demo (`projects/sound/P1J_sound_demo.json`) puts it on the game icon: PLAY list, then SOUND. The base ROMs have
no sound test of their own; the one in the 2018 re-release is a different program.

## Exit check (tests/test_sound.py, 22 checks)

The emulator logs every buzzer change (pitch and on / off). `sound.heard()` turns that log back into notes and
ticks, which are compared with what was written.

| Check | Result |
|---|---|
| Format, all 7 bases | every stock jingle, rebuilt from its notes, gives the stock words back exactly (same loop points) |
| New jingles on their events | evolve plays fanfare, repeated as the stock call asks; the egg hatches to hatchling; stock GUESS rounds end with yay / aww |
| Sound test | all 20 entries play what the ROM holds; the 5 new ones sound exactly as written |
| Moving the data to bank 1 | the call, death and key sounds are identical to the unmoved ROM's |
| P2J (bank 1), P2-EN (in place, 12 KB) | a new evolve jingle plays as written |
| Original size (12 KB) | the in-place build (`P1J_sound_inplace.json`) fits 12 KB |
| Validator and play checks | pass on both projects |

A note can come out one tick long or short when code runs with interrupts off for a moment, e.g. drawing a picture
from bank 1 or a moved data table. The timer interrupt then waits, and the next tick catches up, so the lengths
never drift. The comparisons allow exactly that and nothing more.

## Limits

- **Envelope bits:** the high nibble of a tone is kept 0, as in every stock jingle; the hardware envelope is not
  used yet.
- **A replaced repeated event** played by its stock number from other code (not the stock call) uses up one repeat
  on the 1-tick stub.
- **`tables` module:** do not use its `sounds` table together with this module; they write the same words, and the
  build refuses the overlap.
