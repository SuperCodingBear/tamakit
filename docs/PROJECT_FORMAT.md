# Projects, modules and the compiler (M2)

> The public TamaKit loads Bandai's own dumps only: Japanese P1, Japanese P2 and the retail English P1 (docs/EDITIONS.md). Other ROM ids below are code layouts the kit knows.

A **project** says which base ROM(s) to start from and which **modules** (features) to add. The **compiler** runs
the modules, places their code, links it, checks that nothing overlaps, and writes the result.

```
python3 -m tamakit build projects/P1_AllInOne.json          # -> build/projects/
python3 -m tamakit build PROJECT.json --no-lock              # ignore the placement lock: the allocator places everything
python3 -m tamakit build PROJECT.json --lock                 # write the placement used back into the project
python3 -m tamakit apply OUT.patch.json BASE.bin OUT.bin     # apply a patch (checks the base and the result by SHA-256)
python3 -m tamakit modules                                   # list modules
```

Each build writes, next to each other:

| File | What it is |
|---|---|
| `NAME.bin` | the ROM (12 KB for `real12`, 16 KB for `emulator16`) |
| `NAME.report.json` | size check (`fits_real_hardware`: fits the original size, 12 KB, or not; the name is kept for old reports), free words left per bank, every module's words, patches, releases and RAM, chunk usage, amended words, symbol table |
| `NAME.patch.json` | every changed word as `[address, old words, new words]`, with the base's and the output's SHA-256 |
| `NAME_patch.py` | the same patch as a standalone Python 3 script (no tamakit needed): `python3 NAME_patch.py BASE.bin OUT.bin` |
| `NAME.lst` | listing of all placed code |
| `NAME.diagnostics.json` | validator findings (no ROM content); see docs/VALIDATOR.md |

## Project file (`tamakit-project/1`, JSON)

```json
{
 "format": "tamakit-project/1",
 "name": "Tamagotchi P1 all-in-one",
 "output": "TamagotchiP1_AllInOne",
 "target": "emulator16",
 "inputs": {"base": "P1-EN", "egg_b": "P1-JPtoEN"},
 "modules": [{"use": "overlay_repack"}, {"use": "slots", "params": {"quiet_timeout": true}}],
 "placement": {"chunks": {"CB": {"range": ["0x0B04", "0x0BE7"], "blocks": ["slots/main", "helpers/Weight"]}}}
}
```

- `target`: `real12` (6,144 words, what the real chip holds) or `emulator16` (8,192 words, emulator only). Every
  report says whether the result fits the original size (12 KB).
- `inputs`: base ROMs by id (`P1J`, `P2J`, `P1-EN`, `P1-JPtoEN`, `P2-EN`, `P2-A-JPtoEN`, `P2-B-JPtoEN`). The compiler
  finds them in `roms/` (or `--roms DIR`) by SHA-256, so file names do not matter. `base` is required; modules may
  ask for others (`egg_b`, `p1`).
- `modules`: applied in this order. `params` override the module's defaults; unknown names are refused.
- `chart` (optional, the app's growth chart; ignored by the compiler): `{"secret": [character ids], "hide": true,
  "hide_names": true}`.
- `placement` (optional): a lock. Each chunk is a free range and the blocks laid out in it, in order. Blocks not in
  the lock are placed by the allocator. The shipped all-in-ones carry locks, so they rebuild byte for byte.

## Modules (`tamakit/modules/*.py`)

A module is a subclass of `Module` with `title`, `description`, `families` / `bases` it supports, `params`
(defaults), `requires`, `exports` (labels other modules may branch to), `amends` (modules whose placed words it may
change), and `plan(b, params)`. Through the builder `b` a module can:

| Call | Effect |
|---|---|
| `b.expect(a, words)` | stop unless the ROM holds exactly these words (wrong base, or another module got there first) |
| `b.write(a, words, why, expect=...)` | patch words now (ints), or program lines resolved after linking (`JPFAR` / `CALLFAR` = PSET + JP/CALL) |
| `b.write_later(a, n, fn, why, expect=...)` | claim n words now; `fn(labels)` gives their values after linking |
| `b.release(lo, hi, why)` | give words back as free space (filled with NOP7) |
| `b.block(name, program, bank=, within=, at=)` | code or data to be placed; labels are local unless exported |
| `b.place_now(program, lo, hi, why)` | place a small block immediately (when other code needs its address while being generated) |
| `b.hold(lo, hi, for_module, why)` | keep free words for a later module; unused ones are free again at the end |
| `b.ram(nibbles, why)` | record RAM use; two modules claiming one nibble is an error |
| `b.after_link(fn)`, `b.label(name)`, `b.shared` | work with final addresses; pass facts (layouts) to later modules |

## Ledger and safety rules

Every ROM word is `stock`, `free`, `held` (for one module) or `owned` (by one module). The compiler refuses a build
when two modules write the same word (unless the second lists the first in `amends` and checks the old value),
when a patch's expected words are not there, when a block would run off its end, when a locked chunk overlaps used
words, when code cannot be placed, or when a changed word is not accounted for. `tests/test_compiler.py` checks
each of these refusals.

## Allocator

Free space = the base's unused NOP7 runs (`tamakit/data/free_space.json`, from the research models), words modules
release, and everything above the base in 16 KB builds. A block must sit in one page; a branch to another page
costs a PSET word. Blocks are placed most-constrained and largest first, each in the run it fits most tightly;
sizes use exact pages where known and a guess elsewhere, and the plan is only accepted once the final pages confirm
every run fits (otherwise it repeats with the new pages, then tries other orders). Pages of fixed-address and
locked blocks are known exactly (a branch to them costs no guess).

Two things keep the page-change words down (both only for blocks the allocator places; locked and fixed-address
blocks keep one PSET per branch, so their layout never changes):
- **Cheapest spot first:** a block goes where it costs the fewest words (next to what it calls), and the tightest
  fit only breaks ties.
- **Refinement:** once a plan checks out, single blocks are moved, or two swapped, whenever that lowers the total
  with every page known and every run still holding its blocks. Deterministic; never adds a word.
- **Shared far stubs:** when a block ends with a jump or a return and branches to one target on another page 3 or
  more times, those branches go to one `PSET page; JP target` stub after the block's end (2 words instead of one
  PSET each). A CALL through the stub still returns after the CALL. The allocator counts this the same way the
  linker does (`link.far_plan`).

On the games pack these cut the words added for page changes by about half (P1J four games: 296 -> 150), which is
30-50 more free bank-0 words. Both all-in-ones also build and
pass every test with the allocator alone (`--no-lock`); the P2 one leaves 33 bank-0 words (16 before the smarter linking, 18 with the
hand-tuned lock).

## Modules available (M2)

| Module | Family | What it does |
|---|---|---|
| sleepz_fix | P1, P2 | sleeping Z drawn at the same place with lights off and on |
| baby_sunfix | P1, P2 | baby's happy sun / angry puffs lowered like its other overlays |
| overlay_repack | P1, P2 | drops two unused overlays, frees 0x0E52-0x0E59 (for the intro hearts) |
| bank1_tables | P1 | moves bank-0 data tables to bank 1 (16 KB), frees ~600 bank-0 words |
| two_eggs | P1 (P1-EN + P1-JPtoEN) | both English P1 releases in one ROM, egg select at start and after death |
| p2_two_eggs | P2 (P2-A + P2-B) | both English P2 releases, table move, egg-B row search, egg select |
| helpers | P1, P2 | routines shared by the added games (reactions, intro, RFS bank-1 call, ...) |
| game_menu | P1, P2 | GUESS / HI-LO / CARDS / SLOTS menu, back to it after every game; `names`, `games` (`stock`, `HL`, `Card`, `Slots` or `MG_<name>`) |
| cards_hilo | P1 | CARDS and HI-LO (one engine) |
| cards_p2 | P2 | CARDS with P2's baby |
| slots | P1, P2 | SLOTS (C while spinning = quiet give-up) |
| guess_p1 | P2 | P1's GUESS game on P2, look speed and baby position fixed |
| p2_baby_eat_fix | P2 | baby eats / refuses 1 px to the right |
| poop_sickness | P1, P2 | eating with poop around: chance of sickness = poops / 32 |
| tables | P1, P2 | write edited data tables, small graphics from images, typed text (docs/TABLES.md, docs/GRAPHICS.md) |
| sprites | P1, P2 | character sprites from images (docs/GRAPHICS.md) |
| rules | P1, P2 | rules at hook points (tick, event, evolved, fed_meal, fed_snack), compiled to code (docs/RULES.md) |
| sounds | P1, P2 | jingles as data, assigned to events; `page: bank1` moves sound data to bank 1 and frees 128 bank-0 words (docs/SOUND.md) |
| menus | P1, P2 | main-menu icon actions and list menus as data (docs/MENUS.md) |
| minigame | P1, P2 | a minigame program compiled into the ROM, `{"program": "games/x.json"}`, once per game; needs game_menu or menus `games_return` (docs/MINIGAMES.md) |

Modules reuse the program text of the legacy builders (`tamakit/modules/_legacy.py`), so the code that went into
tested ROMs is not retyped. The standalone Slots and Card Match ROMs (which replace the stock game in place) are
still built by their legacy builders.
