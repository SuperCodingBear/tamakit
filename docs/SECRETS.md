# Secret characters (the `secrets` module)

A secret is written as data: which character it is, what it grows out of, when it happens, and conditions that must
all hold. In the app: **Secret characters** (beginner step 5, or the Secrets tab), where every character sits in its
slot by stage and a secret is built in five steps, its conditions picked from a tree ("Tama should evolve based on
…" → what → when it counts → how many). The engine compiles the design into rules (docs/RULES.md); put `secrets`
before `rules` and `roster`. It needs the 16 KB target.

```json
{"use": "secrets", "params": {
  "rare_meal": {"from": [2], "hunger_call": {"pick": "random", "of": 3}, "minutes": 15,
                "conditions": [{"type": "care_mistakes", "during": "whole_life", "op": "<=", "value": 2}]},
  "secrets": [
    {"name": "Rare meal", "character": 12, "from": [2, 3, 4], "trigger": {"type": "time", "minutes_alive": 240},
     "conditions": [{"type": "rare_meal", "value": true}]},
    {"name": "Turnaround", "character": 13, "from": [3, 4], "conditions": [
       {"type": "care_mistakes", "during": "earlier_stages", "op": ">=", "value": 2},
       {"type": "care_mistakes", "during": "this_stage", "op": "==", "value": 0},
       {"type": "snacks", "during": "this_stage", "op": "==", "value": 0}]},
    {"name": "Night", "character": 11, "from": [3], "conditions": [{"type": "evolves_at", "value": "night"}]}]}}
```

## A secret

| Key | Meaning |
|---|---|
| `character` | the character it becomes (1-11, or 12-13 defined by the roster) |
| `from` | the character(s) it grows out of |
| `trigger` | absent / `{"type": "evolve"}`: at that character's normal evolution. `{"type": "time", "minutes_alive": N}`: as soon as the pet is N minutes old (since hatching), whatever its timer says. `{"type": "time", "minutes_in_stage": N}`: once it has been that character for N minutes (counted in clock minutes from its last evolution, so the first may be partial): the way to give an adult, which never evolves again, a secret |
| `conditions` | all must hold (none: every pet that gets there) |
| `branch` | 15 (default): final. 0-6: it evolves again by that branch of the evolution table (or by another secret that grows out of it) |

Secrets are checked in order; the first whose conditions hold wins, as in the evolution table. Otherwise the stock
choice stands.

## Conditions

| `type` | Fields | Counts |
|---|---|---|
| `care_mistakes`, `discipline_mistakes` | `during`, `op`, `value` (0-15) | `during`: `this_stage` (since the last evolution), `earlier_stages`, `whole_life` |
| `meals`, `snacks` | `during`, `op`, `value` (0-255) | meals and snacks eaten |
| `lights_on_nights` | `during`, `op`, `value` | nights the lights were still on when the pet woke |
| `evolves_at` | `value`: `day` / `night` | night: the evolution timer ran out while the pet slept (it evolves on waking) |
| `hour` | `from`, `to` (0-23) | the clock at that moment (may cross midnight) |
| `weight`, `age_days`, `times_sick` | `op`, `value` | the stock counters |
| `games` | `during`, `op`, `value` (0-255) | games played (every game: stock, added and compiled ones end through GameEnd) |
| `cures`, `cleanings`, `scoldings` | `during`, `op`, `value` | nursed back to health (medicine until well), poop cleaned up, scoldings that counted (the discipline meter went up) |
| `lights_off_nights` | `during`, `op`, `value` | nights the lights were off when it woke |
| `hunger_hearts`, `happy_hearts`, `discipline_meter` | `op`, `value` (0-4) | right then, in whole hearts (the game keeps 0, 4, 8, 12, 15) |
| `poop_on_screen` | `op`, `value` (0-4) | right then |
| `sick_now`, `sound_off` | `value`: true / false | right then |
| `egg` | `value`: "A" / "B" | the egg it hatched from (two-egg ROMs) |
| `prefers` | `value`: snacks_over_meals, meals_over_snacks, snacks_over_games, games_over_snacks, meals_over_games, games_over_meals; `during`: this_stage / whole_life | more of one than the other (counts up to 15 compared) |
| `button_code` | `code`: 2-8 of A, B, C; `during`: egg / this_stage / whole_life | the presses in that order (a wrong press starts again); "egg": while still an egg, and it lasts that life |
| `rare_meal` | `value`: true / false | it ate (or never ate) the rare meal |
| `previous_pet` | `character` | the previous pet's last character |
| `generations_reached` | `character`, `op`, `value` | earlier pets that reached that character |
| `streak` | `character`, `op`, `value` | earlier pets in a row that reached it (one that does not breaks the line) |

`op`: `<`, `<=`, `==`, `!=`, `>`, `>=`.

## The rare meal

It appears once per life, always on a hunger call: on call number `n` (`{"pick": "nth", "n": 2}`) or on one of the
first N calls picked at random when the egg hatches (`{"pick": "random", "of": 3}`, N = 1-4: it always comes). If its
`conditions` (and `from`) do not hold on that call, it comes on the next hunger call where they do. It lasts
`minutes`; the first meal eaten meanwhile is the rare meal, drawn with its own four pictures (`pictures`: whole, then
three bites, 8 x 8 each) in place of the meal's; then it is gone for good. A pet is hungry straight after it evolves,
so that moment counts as a hunger call.

## Limits (what the toy can hold)

- Up to 12 secrets; counts per stage up to 15 (meals and snacks 255); a timed secret up to 4095 minutes.
- Generation memory: 6 values (the previous pet, and counts for up to 5 characters) in RAM 0x278-0x27D, which the
  reset after a death does not clear (checked on all 7 bases). 0x27E-0x27F hold a check value (5, A): a new battery
  (or the first start) begins the memory afresh.
- The rare meal is not built for two-egg ROMs yet (each egg draws its own graphics).
- Games won: not a condition (each game rewards in its own way: happiness, hunger or neither).
- Button presses made while a screen ignores the keys merge into one, as the toy itself sees them.

## How it works (confirmed in the emulator, 20 Dec)

- Care and discipline mistakes (M42, M51) are never reset in a life. Per-stage counts are the engine's own: a tick
  rule follows each counter, and the first tick after an evolution closes the stage.
- The pet never evolves asleep: the scheduler (0x0F0E) skips everything while M4A bit 3 is set; a timer
  (0x210-0x212, minutes) that runs out at night makes it evolve the moment it wakes. A tick rule notes "timer ran
  out while asleep".
- Setting M5C = 5 makes the game evolve the pet at once (timed secrets; M50 is set to 0 first, as the stock choice
  reads the table by branch). The `evolved` rule then sets the secret.
- Hunger calls: M40 reaching 0. The tick hook does not run during the eating animation, so "show the rare food" set
  at `fed_meal` is cleared by the next tick: it covers exactly that animation.
- The rare food's pictures: graphics 0x10-0x13 (the meal) live at 0x1680-0x169F, fetched through the entry
  0x1018 (page index 6; same on all 7 bases). The module points that entry at a check (`LDM A,0xF`: the flag in
  RAM 0x00F, readable without X) that fetches from a copy of those 32 words in a free bank-1 page while the flag is set.

More facts (21 Dec, emulator): the key routine 0x0023 reads M27 = the buttons pressed since the last read (bit 2 = A,
bit 1 = B, bit 0 = C) and clears it, on all 7 bases (the `keys` hook); every game ends by calling the scheduler at
0x06C2 (P1), 0x06A4 (P2), 0x0BC2 (P1 GUESS on P2) or in the added games' code (the `game_played` hook, GameEnd); M48
is F when sick and needing two doses, B after one, 7 when well; one scolding raises M43 by 4; the sickness timer is
0x20D-0x20F; after feeding, the food menu stays open (the next press feeds again).

Checked by tests/test_secrets.py (49 + 31: scenarios A, B, C, lights, generations, bounds, on P1J and P2J) and
tests/test_secret_ui.py (23: the editor in headless Chrome, then its project in the emulator).
Demo projects: projects/secrets/ (tools/make_secret_demo.py).

## Care and discipline (quick secret)
The Secrets step has a one-line form: **From X it becomes Y with at most / exactly / at least N care mistakes (in this
stage or its whole life) and discipline at least / exactly / at most 0, 25, 50, 75 or 100% when it evolves.**
- **What it adds:** an ordinary secret with two conditions, `care_mistakes` and `discipline_meter`. Edit it like any other.
- **How discipline reads:** in quarters, as the toy's status page shows it. The meter keeps 0, 4, 8, 12, 15, so `value` 0-4 = 0-100%.
- **Tested in the emulator on P1J and P2J** (tests/test_secrets.py, scenario D):
  - 75% and no care mistakes as a teen → the secret;
  - 100% → the secret;
  - 50% → stock;
  - 75% plus one care mistake → stock.

## Same character, two branches (Tongaritchi 1 / 2)
In P2, Tongaritchi is on branch 2 (a child with fewer than 3 care and fewer than 3 discipline mistakes) and on branch 3 (3+ discipline mistakes). Hashitamatchi is on branches 4 and 5. In P1 the same goes for Tamatchi and Kuchitamatchi.
- **One look, two characters:** each evolves by different rules.
- **In the editor:** the board, step 2, the quick form and the sentences number them (Tongaritchi 1 / 2), with how each is reached on hover.
- **In the design:** an origin can name one of them: `"from": [{"character": 3, "branch": 3}]` (a plain number still means either).
- **How it is checked:** the engine keeps the branch the pet was on when its stage began (`var:wasbr`, copied with `var:was`) and compares it at the evolution. A time-triggered secret compares the current branch (M50).
- **Tested in the emulator** on P1J and P2J (scenario E): teen 4 on branch 5 gets the secret; teen 4 on branch 4 does not.
- **Fixed:** a saved secret could not be edited or removed. The editor read a default the design leaves out (`trigger`), threw, and the page stopped redrawing.

## Button codes are matched in the key interrupt (21 Dec)
**Bug:** found while checking: a code entered on the egg worked or not depending on the rhythm of the presses.
- At 1.5 s apart it worked; at 1.2 s or 2 s it did not.
- Cause: pressing B on the egg stops the game's key reads for about 2 seconds (no ticks either). The rules saw the keys only at those reads, through the latch M27 ("pressed since the last read").
- Two presses of one key in that time merge into one bit, and two different keys arrive together with no order.

**Fix:** the code is matched where the press is latched.
- **The site:** the timer interrupt ORs the keys that just went down into M27: P1 0x018E in bank 0, P2 0x1447 in bank 1. It is found by the hash of its 6 words (no ROM words in the kit).
- **The routine:** the two instructions there become a call to a small routine in the same bank (calls do not keep the bank). It does what they did, then for each code advances its position on a right press, starts again on a wrong one (or at 1 if it is the code's first key), and sets the code's "done" nibble on the last press.
- **RAM:** position and done sit at fixed page-0 RAM picked from the spare nibbles.
- **The rules** turn "done" into the condition at the next tick: "on the egg" only while it is still an egg.

**Tested** (tests/test_secrets.py): A B A C A B B on the egg, with presses 0.6, 0.8, 1.2, 1.5, 2 and 3 s apart, gives the secret every time on P1J and P2J; a wrong last press never does.

## Watch it happen (24 Dec)
Each secret in the Secrets step has **▶ Watch it happen**. It builds the project if needed, then plays a scripted run in
the emulator that meets the secret's conditions by itself, and says whether the secret appeared, with a replay and a
list of what the run did (tamakit/secret_run.py):
- **The stage it grows out of:** the run jumps there (branch and the table's mistakes, then evolve), as the debug "Become" button does. The clock is set to 10:00 so the pet is awake.
- **The conditions:** each one is turned into the RAM comparisons the engine checks, and a value that makes it true is written (twice, 30 s apart, since hearts drop with time). Care and discipline mistakes also set the engine's "seen" copies, so the write is not counted as new mistakes. Sickness is made by running the sickness timer out, as the game does: writing the sick flag alone kills the pet.
- **Button codes are really pressed:** on the egg, or after the jump.
- **Then:** evolve now, or for a timed secret, the minutes alive are set just short of the time.
- **What it shows:** the counters are written rather than each action done (3 meals = "meals this stage" set to 3). So it proves the conditions and the evolution are wired up right. The counting of each action is tested in tests/test_secrets.py.
- **Tested:** tests/test_secret_run.py, 13 kinds of condition on P1J and P2J, each with a control run on the same ROM without the condition writes, where the secret must not appear.

## Hearts lost and given back; discipline calls (24 Dec)
- **Hearts:** `{"type": "hearts_answered" | "hearts_ignored", "meter": "hunger" | "happy" | "any", "heart": 1-4 | "any", "during": "this_stage" | "whole_life", "op", "value"}`.
  - Answered: a heart dropped and care gave it back (a meal for hunger; a snack or a game for happy) before another went.
  - Ignored: a heart was lost while an earlier lost one was still not given back.
  - Heart 4 is the first to go (the meter drops 15 -> 12), heart 1 the last (4 -> 0).
  - It works at every stage, so a tree can follow how the pet was really cared for, not only the mistake counts.
- **How it is counted:** rules on the tick hook keep each meter's value from a tick ago and the heart lost and not yet given back (2 nibbles per meter), plus two-nibble counters only for the combinations a design uses.
- **Tested:** tests/test_hearts.py, in the emulator with real meals and snacks from the food menu, on P1J and P2J. Each case has a control: no care, no drop, or the wrong care.
- **Discipline** already works the same way: the meter only goes up when the pet is scolded during a discipline call, so `scoldings` ("Discipline calls answered" in the editor) counts answered calls, and `discipline_mistakes` ("calls not answered") counts the ignored ones. `discipline_meter` reads the meter in quarters.


## Eggs
`{"type": "egg", "value": "A"}`, with "B", "C" or "D": the egg it hatched from. The `eggs` module offers 2-4 eggs; two_eggs and p2_two_eggs offer A and B. See docs/EVOLUTION_TREE.md.

## Secrets and secret paths together
When a secret and a secret path (the secret_path module) both hold at the same evolution, the module that comes first in the project takes the pet. Emulator, P1J: with secret_path first the baby went down the path; with secrets first it became the secret. The Evolution tree page lists ways in this order.

## Paths: "then" steps (24 Dec)
A secret can send the pet down a set line: `"then": [{"character": 4}, {"character": 11}]`. Once the secret happens, each later evolution takes the pet to the next step, whatever the evolution table says. The last step is final unless it has a `branch`.
- **Any condition:** a path starts on any secret condition (hearts, food, games, codes, the calendar, time ...), not only the three the old secret_path module knew.
- **Order:** a pet already on a path follows it before any other secret or the table is looked at. Secrets and paths are now one list, in one order.
- **How:** each path keeps a step counter, `pa<i>`; a new egg clears it.
- **In the app:** the secrets editor's last step offers "It goes on down a set line", with + step. The Evolution tree follows the steps.
- **Older projects:** projects with the secret_path module still build unchanged. The Secrets page offers **Move them into this list**: they become secrets with steps and keep their place before or after the other secrets. The conversion is `secret_engine.from_secret_path`; the care and discipline limits read the same counters, M42 and M51.
- **Watch it happen:** on a path, the run forces each later evolution, one every 40 s, and reports the whole line it saw ("the pet went Marutchi → Kuchitamatchi → …").
- **Checked:** tests/test_secret_paths.py, 12 checks on P1J and P2J.
  - Babytchi → Marutchi → Kuchitamatchi → character 11 with no care mistakes, a line the table would not take; with one mistake the table decides.
  - The old module and the converted secret give identical lines.
  - A path on games played builds.
