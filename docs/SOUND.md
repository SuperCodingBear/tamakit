# P1 and P2 sound

The Tamagotchi has one buzzer with 8 pitches. A small sequencer in the timer interrupt (36.57 Hz) plays jingles
from data.

Use the sound editor with your own original effects. The module represents pitches and durations as text.

## Writing a jingle

A jingle is a line of notes: `NOTE:ticks`. A tick is 27.34 ms; 37 ticks are about a second.

| Note | C8 | G#7 | F7 | D7 | C7 | G#6 | F6 | D6 |
|---|---|---|---|---|---|---|---|---|
| Hz | 4096 | 3277 | 2731 | 2341 | 2048 | 1638 | 1365 | 1170 |

- **Rests:** `-` (or `rest`).
- **Other names:** `p0`-`p7` also work, and `Ab7` / `Ab6` for G#.
- **Length:** 1-256 ticks (4 when left out). Longer notes are split.

The vertical bar marks the point where a repeated effect restarts. The default is the first note.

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

## Limits

- **Envelope bits:** the high nibble of a tone is kept 0, as in every stock jingle; the hardware envelope is not
  used yet.
- **A replaced repeated event** played by its stock number from other code (not the stock call) uses up one repeat
  on the 1-tick stub.
- **`tables` module:** do not use its `sounds` table together with this module; they write the same words, and the
  build refuses the overlap.
