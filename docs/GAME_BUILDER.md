# Game builder

Games made from pieces and their roles, on the **Games** page ("Build a game from pieces"), compiled by
`tamakit/game_builder.py` to the minigame language. The engine's checker, the validator and the play checks then
treat them like any other game.

## How a built game plays
Pieces come from the right, one each round; **B** jumps (the pet stays in the air for 3 steps); **C** quits.
What a piece does when it reaches the pet is its role:

| Role | Where | Score | Hit |
|---|---|---|---|
| `jump` | on the ground | jump over it | it reaches you on the ground |
| `catch` | on the ground | stay down: you catch it | (jumping lets it pass) |
| `grab` | in the air | jump: you grab it | (it flies past) |
| `dodge` | in the air | stay down | it hits you in mid-jump |

The game ends after `rounds` (1-15) or at `hits` hits. With `win` points or more, it gives +1 happy heart. `speed` is
the ticks per step (lower is faster). Pieces come in 1 or 2 kinds, 8 × 8 each.

## Ready-made
ROCKS (jump over rocks), APPLES (catch apples, dodge birds), STARS (grab stars) and HAIL (dodge hail, jump over
rocks). Use "Add as it is" to put one in the game menu as it stands, or "Start from" to change it first.

## The order of the pieces
By default each round picks a piece at random. Drag a piece onto a round in "Rounds in order" (or click a round) to
fix the order: `"sequence": [0, 1, 0, 1, 0]`, one piece kind per round. Tested in the emulator: the rounds come in that order.

## Cost
Each kind of piece is drawn at 8 places, as STOP's marker is. That is 8 pictures of 32 × 8 a kind, plus a drawing routine for each, in the second area (about 450 words for 2 kinds). When the second area is full, the build says by how much.

## Tested
tests/test_game_builder.py, on P1J from the game menu in the emulator:
- **ROCKS without pressing:** lost (2 hits end it early).
- **ROCKS pressing B often:** won, with a happy heart.
- **APPLES without pressing:** won (5 of 5).
- **Both games:** pass the checker, the validator and the play checks.

## Not yet
- Several pieces on screen at once.
- Other game shapes than the runner (falling catch, mazes).


## Two pieces at once, and the fall shape (24 Dec)
- **`"together": 2`** (runner or fall): two pieces in each round, the second `"gap"` steps behind (2-6).
  - Each scores or hits on its own, so a game has rounds × 2 points to win, and `"sequence"` gives one kind for each piece in order.
  - In the app, the order shows "1a 1b 2a …".
- **`"shape": "fall"`:** pieces fall down one of three lanes (columns 0, 12, 24) in three steps: top band, between the bands, then at the player.
  - The player stands at the bottom; A moves left, B moves right, C quits.
  - Roles: `catch` (be in its lane when it lands: +1 point; else missed) and `dodge` (be out of its lane: +1 point; else +1 hit).
  - Each kind is drawn at 9 places (32 × 16 pictures; the blank parts are not drawn, so the pieces and the player don't wipe each other out).
  - A fall round is three steps, so `"speed"` is 6 unless given (3 for the runner).
- **Ready-made:** DROPS (fall: catch drops, dodge rocks) and DUO (two rocks at a time).
- **Sizes (P1J):** DUO 160 bank-0 words + 95 drawing words; a two-kind fall game about 184 + 298; a fall game with two pieces at once 219 + 152.
- **One piece at a time in a runner** compiles exactly as before.

**Checked: tests/test_game_shapes.py (15 checks, emulator)**
- **DUO:** without pressing, every rock hits, two a round, and both rocks are on screen at once. Pressing B clears rocks and scores.
- **DROPS:** A and B move the player between lanes. Staying in the middle lane catches exactly the drops that land there. Every drop is drawn exactly as designed at its lane and height.
- **HAIL** (fall, dodge, two at once): staying put is hit by exactly the hail in the middle lane, and the rest score.
- All three pass the validator and play checks.

## The pattern shape (memory, 24 Dec)
`"shape": "pattern"`: the pet shows a sequence of marks, one more each round. A's mark is on the left, B's in the middle, C's on the right, each with a beep. The player repeats the sequence with A, B and C.
- **End of the game:** a wrong key ends it, and so does no key for a while (the idle timer).
- **Settings:** `"rounds"` 2-6 (the longest sequence), `"win"` (rounds done for a happy heart), `"speed"` 4-40 (ticks a mark is shown), `"marks"` (three 8 × 8 pictures; ready-made ones otherwise).
- **Size (P1J):** 223 bank-0 words, 11 pieces and 76 drawing words. The marks sit across the two screen bands, so one piece at a time shares far more (`"prefer": "fewest_words"`).
- **In the app:** Shape → pattern, three marks to draw; ready-made SIMON.
- **Checked: tests/test_pattern_game.py (11 checks, P1J and P2J).** The test reads the sequence from RAM and presses the right key whenever the game waits.
  - Played right: all rounds done and a happy heart.
  - A wrong key in round 2: one round done, no heart.
  - Left alone: no points.
  - The first mark is drawn exactly as designed at its place.
