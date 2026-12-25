# TamaKit → a full VPET suite: the plan

## Status (24 Dec 2026, end of the day)

| Item | Status |
|---|---|
| Tables: no jump, pages of 4, "same as" | done |
| Jingle tracker (grid, lengths, keyboard, transport, volume, clear, .wav) | done |
| Watch a secret happen; perfect care and care actions in debug | done |
| Hearts answered / ignored; discipline calls answered; adults' timed secrets | done |
| Scenes: layered designer, drag, order, solid / see-through, animation, tile budget, cost | done (docs/SCENES.md) |
| "In front of the pet or behind it" on its own page | done (Scenes page; also still in Behaviour) |
| Main-screen backgrounds by time of day and special day | done |
| Calendar, special days, set-the-date screen, date secrets | done |
| Menus: own text, branches, care menu, pictograms (3 small graphics a line) | done earlier (docs/MENUS.md) |
| Foods of your own (meals / snacks with their own effects) | done |
| Emulator icon sets (load, edit, save; used by the live screen) | done |
| Care meters of your own (Giga Pets-style needs), status screen, meter secrets | done (docs/CARE.md) |
| Game builder with roles; ready-made games to add | done: runner and fall shapes, one or two pieces in flight, roles, order by drag and drop (tests/test_game_builder.py 10, tests/test_game_shapes.py 15; docs/GAME_BUILDER.md) |
| Animation guide (what each byte does, worked example) | done (docs/ANIMATION.md) |
| A scene in place of the egg; egg screens that change when a secret is possible | done (backgrounds with "egg" / "hint_for"; tests/test_egg_scene.py) |
| Whole-screen scenes from small repeating tiles (cheap, like the night shading) | done (tile painter; engine shares pieces and skips repeated loads and blanks) |
| Poses / moves that switch by time of day | done (module daytime; docs/ANIMATION.md; tests/test_daytime.py) |
| Clock screen designer (positions, 12 / 24 h) | done: 12 / 24 h (P1); the time moved -2..+2 columns and to the top or bottom half, the seconds bar hidden or drawn with own marks, a scene behind the face (P1 and P2; tests/test_clock.py 16, docs/SCENES.md). Finer vertical steps than half a screen are not possible: the game draws the time in 8-dot bands |
| Tree builder (many eggs, branches on any condition, space advice) | done: Evolution tree page, eggs module (2-4 eggs, own babies), ways on any condition, space panel (docs/EVOLUTION_TREE.md); secret paths shown too, in the order the game tries them |
| SLOTS rewritten smaller | done as far as it goes: the language port is 241 bank-0 words against about 260 hand-written, same payouts (docs/MINIGAMES.md) |

Requested 24 Dec 2026. Done first (same day): the jingle tracker, table pages and sharing, debug care actions,
**Watch it happen** for secrets, hearts answered / ignored, the minutes-in-stage trigger for adults, the 12 / 16 KB
wording, the animation guide (docs/ANIMATION.md). The rest is below, grouped into systems, with what each needs
from the ROM first. As always: inspect before building, nothing counted as working until the emulator shows it.

## 1. Scenes: a screen designer (the base for most of the rest)
- **Editor:** a page that shows the 32 × 16 screen and its 8 icons as the emulator draws them.
  - Layers: background, characters, small graphics, text; drag to place and drag to reorder.
  - Front / behind becomes a layer order (the "In front of the pet, or behind it?" window moves here).
  - Any image can be mapped to any slot: pose, small graphic, menu picture, scene tile.
- **Tile budget per project:** how many small (8 × 8), medium (16 × 16, pet halves) and large (32 × 16, full screen) pictures to set aside, with the cost of each shown before building.
  - Large pictures are new. A full screen is 512 dots, about 64-70 words as a bank-1 table, plus a small blitter routine that copies it to the screen memory.
- **Scenes the ROM gets:** before hatching (an Umino-style ocean scene instead of the egg), the egg itself, the clock, the death screen, events (§5), and new screens reached from menus.
- **To find out first:** where the egg and hatch screens are drawn; how the screen memory is laid out for a whole-screen copy; how many frames a full-screen animation can afford.

## 2. Menus, icons and food pictures
- **Menus:** your own text, sub-menus (branches of options), several meals and snacks each with its own effect (hearts, weight, happiness), several games (done), and a care menu that gathers lights and the status pages.
  - The menus module already has lists; branches and effects are new.
- **Food as pictures:** meals and snacks shown as 8 × 8 pictograms instead of their names (the rare meal already swaps a picture; this does it for the menu).
- **Emulator icon sets:** an editor for the menu icon pictures emulators show beside the screen (TamaTool-style icon sheets), drawn to match your menus and exported as a PNG for the emulator.
  - The kit will not ship an icon sheet. You load your own, as with ROMs.
- **To find out first:** the food menu's drawing and choice code (where a meal's effect is applied).

## 3. Animations by time of day
- Morning / afternoon / evening / night sets of Poses by state and Moves by state, swapped by the clock.
- Done with a rules-engine switch on the clock (M15/M14) that points the table read at another copy.
- **To find out first:** the read sites of the two tables (one patch each, so the choice costs a few words).

## 4. Clock screen
- Position the time digits, add or remove animations, and choose 12 h or 24 h.
- **To find out first:** the clock draw routine and the digit glyphs. English P1 already shows AM / PM, so both forms exist in the dumps.

## 5. A calendar and special days
- The P1 / P2 keep only the time and the pet's age in days, not a date.
- The kit would add a day and month in spare RAM, moved on at midnight, plus a "set the date" screen in the clock setting.
- Events (Christmas, your birthday, any day you add) then pick a scene or an animation for that day.
- Costs: a few RAM nibbles, the set screen (one of the larger pieces), one rule per event.

## 6. Trees of your own
- **An evolution builder:** as many eggs and branches as fit, each branch taken on any condition the secret engine knows (care, hearts answered, discipline calls, food, games, codes, time …). Example: a baby that is cared for so well it only calls when sick or asleep (no hearts ignored) goes down its own branch.
- **Uses what is there now:** the evolution table (it can already grow and move), the secret engine and secret paths. A whole tree is compiled into those.
- **When it runs out of room:** it says by how much, and suggests cuts or another layout that costs less. For example: share settings rows (now possible), merge branches that differ by one rule, move rules to bank 1.
- **Egg and start screens that change** when a secret becomes possible: a rule sets a flag, and the scene for the egg / start reads it (subtle: one changed tile; strong: another scene).
- The two-egg example ROMs stay as examples; the builder replaces them.

## 7. Care systems
- **Modules to choose from:** Giga Pets-style needs (hunger, fun, hygiene, energy, each with its own fall rate), sleep need, cleanliness, a mood meter, exercise, toys, praise, illness types with their own cures. Anything else can be invented with rules.
- **How:** new meters in spare RAM, shown on the status pages and as scenes; actions from the menus (§2); effects and fall rates as parameters; all readable by the secret engine.

## 8. Games
- **More ready-made games:** as modules to tick: catch, dodge, memory, rhythm, maze, fishing (fits an ocean scene), plus the five already made.
- **A game builder:** pick pieces (the pet, obstacles, things to collect, goals) and give each a role.
  - Roles: jump over it, catch it, avoid it, collect N to win, touch X and you lose.
  - It compiles to the minigame language the kit already has, which is checked the same way as the made games.
- **SLOTS, smaller:** the same reels, odds and payouts, in less code. Measure the stock routine first, then rewrite it with the shared game code (MG_common), and check its payouts against the original in the emulator.

## Order proposed
1. Scenes (§1), since the egg, clock, events, menus and games all draw through it.
2. Menus and icons (§2).
3. The tree builder (§6).
4. Then the rest, in any order.

## Added 24 Dec (after the roadmap was finished)
| Item | Status |
|---|---|
| Quick test command | done: tests/quick.py |
| Make it fit | done: GUI.md "Make it fit"; more stock data out of bank 0 is not possible (about 30 words left; the rest is code) |
| Save / load a running pet | done: GUI.md "Save pet / Load pet" |
| Secret paths inside the secrets engine | done: SECRETS.md "Paths" |
| 24-hour clock on P2 | done: SCENES.md |
| Egg pictures on two-edition egg screens | done for two_eggs; p2_two_eggs has no room (EVOLUTION_TREE.md) |
| Pattern (memory) game shape; Watch it happen runs whole paths; Beginner Extras step | done: GAME_BUILDER.md, SECRETS.md, GUI.md |

## Added 25 Dec
| Item | Status |
|---|---|
| Windows without a Python install | done, **not tried on Windows**: the launcher downloads Python 3.12.8 (embeddable, python.org) into `python\` on first run if none is found (docs/WINDOWS.md). No Windows here to test it |
| Share mods (.tkmod) | done: docs/MODS.md. No ROM content: changed poses as dots; art and word checks (incl. character tiles) |
| Other pets on the same chip family, first step | done: docs/OTHER_PETS.md. Play, pictures confirmed on screen, same-size redraw checked on screen. ROM2 is very likely Mothra, not Morino |
| Recipes and a first-run tour | done: GUI.md "Help" |
| The whole app on the web (GitHub Pages) | done: docs/WEB.md. Every page test passes against the site in headless Chrome; **not tried** in Firefox, Safari, on phones or on a real GitHub Pages host |

### Next for other pets (proposed, not started)
1. Map one pet's character table, Umino first (the closest to the P1/P2 in how it plays), so whole characters can be
   redrawn.
2. Its text: the labels, through the kana pictures already found.
3. Its evolution and care tables, the way the P1/P2 maps were made: emulator coverage, RAM watching, and patch tests
   before anything counts.

