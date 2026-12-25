# tamakit user guide

> The public TamaKit loads Bandai's own dumps only: Japanese P1, Japanese P2 and the retail English P1 (docs/EDITIONS.md). Other ROM ids below are code layouts the kit knows.

tamakit makes modified Tamagotchi P1 / P2 ROMs from a **project**: a base ROM you own, plus a list of features
(modules) with their settings. It checks every build in an emulator before you use it. Nothing in the kit
changes your original ROM files.

## 1. Install

You need Python 3.10 or newer and a C compiler (gcc or clang) for the emulator.

    git clone … tamakit && cd tamakit
    make -C emu                       # builds build/emu/tamacov (the checking emulator) and build/emu/tamaref
    python3 -m tamakit app            # the app in its own window; or: python3 -m tamakit gui (in the browser)

On Windows use the Windows zip (`python3 tools/win/build_windows.py` makes it; double-click `TamaKit.exe`, see docs/WINDOWS.md) or double-click `TamaKit.bat`; on macOS `TamaKit.command`; on Linux `tamakit-app.sh`. A packaged app (no
Python needed) is made with `python3 tools/build_desktop.py` on the system it is for (see docs/GUI.md).

## 2. Your ROMs, editions and languages

The kit ships no Bandai ROMs. Put your own dumps in `roms/` (the packaged app uses `workspace/roms` next to it). The
kit recognises them by content, not by name:

| Base id | What it is |
| --- | --- |
| `P1J` | Tamagotchi P1, Bandai's original Japanese |
| `P1-EN-retail` | Tamagotchi P1, Bandai's retail English (1997) |
| `P2J` | Tamagotchi P2, Bandai's original Japanese |

TamaKit uses only these original Bandai dumps (byte-swapped, 16 KB-padded and packed copies of them are recognised
too); translations and modified ROMs are not loaded. In a project use `"base": "P1J"`; in the app, pick it in the
first step. Details: docs/EDITIONS.md.

`python3 -m tamakit identify FILE...` says which base a file is, whether it is one of the kit's own builds, and
whether it is the original size.

## 3. 12 KB or 16 KB

The toys run from a mask ROM, which cannot be rewritten: every build is for emulators. The size matters only for
how an emulator sees the file. A P1 / P2 ROM is 12 KB (6144 words); a 16 KB file has a whole extra area, and
emulators that go by file size may take it for a 16 KB model such as Angel, Morino or Umino. Every build says which
it is:

- **original size (12 KB)**: the size of a P1 / P2 ROM.
- **16 KB: uses words above 12 KB**: runs in TamaTool (the kit checks its screens against TamaTool's own emulator
  core, frame by frame) when it is loaded as a P1 / P2.

The project's `target` is `real12` (refuse anything over 12 KB) or `emulator16`. Most game features need
`emulator16` on P1 because the stock P1 code has almost no free room; the table in section 6 shows which.

## 4. The app

Beginner mode walks through seven steps: pick a ROM, pick a pet, draw over its poses, set care timings, secret characters, extras (eggs, clock, ready-made games), build. Advanced
mode has a tab per kind of data (sprites, tables, rules, minigames, menus, sounds, build). Every build is checked;
**Preview** plays the built ROM (hatch, feed, a game, status, evolution) so you can watch it before opening it in
TamaTool or another emulator. Projects are saved as JSON with automatic backups (the last 50). **Report a problem** makes a zip with
the project, hashes and messages, never ROM contents. Details: docs/GUI.md.

**Help** (top right) has **Recipes**: the common things, each with "Take me there" and, for eggs, the clock and
games, "Do it for me". It also shows the short tour again; the tour appears once, the first time the app opens.

**Sharing**: on the Build step, **Share as a mod…** makes one `.tkmod` file. Others open it with Open → "Open a mod
file". It holds no ROM content: they need their own copy of the same ROM (docs/MODS.md).

**Translate**: Advanced → **Translate** shows the text screens, found in the emulator, drawn from the 8 x 8 tiles
their words are made of. Redraw them dot by dot, drop a picture on a tile or a screen, or download the text sheet,
edit it and drop it back (docs/GUI.md).

**Other pets**: Open → **Other pets (first step)…** plays 16 KB dumps of other pets on the same chip family and
redraws the pictures they show on screen. Angel, Umino, Mothra and Digital Monster have been tried (docs/OTHER_PETS.md).

## 5. Command line

    python3 -m tamakit build PROJECT.json     # ROM + report + patch file (+ standalone patch script)
    python3 -m tamakit check PROJECT.json     # build and play it in the emulator; problems in plain words
    python3 -m tamakit modules                # the features, the families they support, base limits
    python3 -m tamakit tables dump P1J settings
    python3 -m tamakit sprites export P1J 5 out.png
    python3 -m tamakit minigame prompt "IDEA"     # a prompt for writing a minigame with an LLM
    python3 -m tamakit minigame check FILE.json
    python3 -m tamakit sound play "C7:3 F7:3 G#7:6" out.wav

A project file (docs/PROJECT_FORMAT.md):

    {"format": "tamakit-project/1", "name": "My P1", "target": "emulator16",
     "inputs": {"base": "P1-EN"},
     "modules": [{"use": "bank1_tables"}, {"use": "sleepz_fix"},
                 {"use": "tables", "params": {"edits": {"settings": {"...": "..."}}}}]}

Module order matters: no_lcd_test first if you use it (it frees room), then content (sprites, tables), then modules that move things (overlay_repack,
bank1_tables, sounds), then two_eggs / p2_two_eggs, then helpers and the games. `projects/P1_AllInOne.json` and
`projects/P2_AllInOne.json` are complete working examples.

## 6. What works on which base

From `tests/test_matrix.py`: every module built with only what it requires on every base, then checked in the
emulator. "12 KB" = the original size; "16 KB" = builds and passes on the emulator target (for "rules" and
"menus" this is with the example settings; small rules can fit 12 KB); "no" = refused with a reason; "–" = the module
does not offer that base (the kit refuses it in words).

| Module | P1J | English P1 (retail) | P2J |
| --- | --- | --- | --- |
| no_lcd_test (frees 61 words on English P1, 70 elsewhere) | 12 KB | 12 KB | 12 KB |
| sprites, tables, sounds, overlay_repack, sleepz_fix | 12 KB | 12 KB | 12 KB |
| baby_sunfix | 16 KB | 12 KB | 12 KB |
| rules, menus | 16 KB | 16 KB | 16 KB |
| bank1_tables (on P2 it also lays out rows for the games) | 16 KB | 16 KB | 16 KB |
| helpers, game_menu, slots, poop_sickness | 16 KB | 16 KB | 16 KB |
| cards_hilo | 16 KB | 16 KB | – |
| cards_p2, p2_baby_eat_fix | – | – | 16 KB |
| guess_p1 (+ an English P1 ROM) | – | – | 16 KB |
| minigame (the REACT example) | 16 KB | 16 KB | 16 KB |
| overlays_bank1 (frees 77 bank-0 words; after bank1_tables) | 16 KB | 16 KB | 16 KB |
| secret_path (with rules) | 16 KB | 16 KB | 16 KB |
| roster (characters 12-13; with two eggs too, room permitting) | 16 KB | 16 KB | 16 KB |

On P2, the game features need room laid out by `bank1_tables` (one egg; any P2 base) or `p2_two_eggs` (the
two-egg P2-A + P2-B build); not both. In a game menu, "stock" is the base's own game: GUESS on P1, HI-LO on P2. The
shipped P2 menu starts with GUESS, which is the `guess_p1` module (it needs a P1-EN ROM as input "p1"). With two eggs,
a compiled game's pictures may find no room next to the egg-B rows (REACT does not); with one egg they fit.

Exact results per cell, with every refusal's message, are in `build/matrix/matrix.json` after a run; the table
above is from 20 Dec 2026. The standalone Slots builds (`tools/build_all.py`) cover all 7 bases.

## 7. Recipes

In the app: Help → Recipes. By hand:

- **Faster or slower care**: `tables` → `settings` (hunger / happy intervals per character); or in the app's
  beginner step 4.
- **Your own pet art**: `python3 -m tamakit sprites export BASE N art.png`, draw over it, then the `sprites`
  module (docs/GRAPHICS.md).
- **A rule** such as "lights off at night costs no care mistake": the `rules` module (docs/RULES.md).
- **A new minigame**: write it in the JSON language (docs/MINIGAMES.md), `minigame check` it, add it with
  `minigame` + `game_menu` (`"games": ["stock", "stock", "stock", "MG_<name>"]`).
- **Menus**: the `menus` module (docs/MENUS.md). **Jingles**: the `sounds` module (docs/SOUND.md).
- **Secret characters** (step 5 in Beginner mode, or the Secrets tab): click a character in its slot to make a
  secret grow out of it, pick what it becomes, when, and its conditions from the tree. A rare meal, day/night
  evolutions, per-stage mistakes and snacks, lights left on, and earlier generations are all there. See
  docs/SECRETS.md; demos in projects/secrets/.
- **More bank-0 room** (when a build stops with "Bank 0 is nearly full"): add `no_lcd_test` (61-70 words),
  `overlays_bank1` (77) and `sounds` with `"page": "bank1"` (128); none changes what the player sees. In the app the
  failed build offers a "Free bank-0 room" button that adds all three. With them, P1J takes every game, a secret
  path and a new character (`projects/roster/P1J_perfect_baby_STAR.json`, 198 bank-0 words left).
- **A secret for perfect care**: the `secret_path` module (before `rules`): when a character is left with its care
  inside limits (care mistakes, discipline mistakes, snacks), the pet follows a set line, one character per
  evolution. Example: `projects/roster/P1J_perfect_baby_STAR.json` (no care mistakes and no snacks as a baby ->
  Marutchi -> Tamatchi -> Maskutchi -> STAR). The chart shows the path dashed.
- **A growth chart to share**: the app draws one from your evolution table (Beginner: under the characters;
  Advanced: Growth chart). Mark secrets, hide them as "?", and save it as a PNG.
- **Fewer games, more room**: the game menu lists the games whose modules are in the project (GUESS / HI-LO
  are the base's own and always there; CARDS, SLOTS, compiled games come with their modules), or a `games` list
  of 1-4. With one game the game icon starts it directly (no menu). Fewer games leave room for new characters.
- **New characters (13th and 14th)**: the `roster` module, 16 KB, after `bank1_tables` and the game modules.
  Each new character (C, D) starts as a copy of a stock one (`copy_of`): its poses, settings and moves; give
  `frames` (or an `image` laid out like `sprites export`), `settings`, `char_state`, `behaviour` to change them.
  With two eggs, both eggs share the new characters unless `per_egg` swaps one for egg B (one secret per egg); room is tight (the two-egg P1 all-in-one has room for one
  new character with about 10 new tiles; a two-egg P2 ROM has none left once it has all the games). It appears
  only where the evolution table sends the pet: in `tables` → `evolution`, change an entry's character
  to 12 or 13 (the table has no spare room, so a new character takes the place of a stock entry). In the app:
  "New character" on the character cards, then Advanced → Tables → Evolution. Example projects with two original
  characters (STAR, a second secret; PUFF, an alternate adult): `projects/roster/`. Details: docs/ROSTER.md.

## 8. When something goes wrong

Every refusal says what to change, in words: a module that needs another one, a base it does not support, or
"needs 16 KB". `check` findings name the module responsible. If a build passes the kit's checks but misbehaves on a
device, use **Report a problem** in the app (or zip the project and its `.diagnostics.json`) and describe what you
saw; device reports have found every visual fault so far that the emulator could not.
