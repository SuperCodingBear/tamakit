# Scenes

> The public TamaKit loads Bandai's own dumps only: Japanese P1, Japanese P2 and the retail English P1 (docs/EDITIONS.md). Other ROM ids below are code layouts the kit knows.

A scene is a whole screen you design in layers: **Scenes** in the app (Advanced), module `scenes`.

## In the app
- **The screen** is drawn as the emulator shows it: 32 × 16 dots, with the eight menu icons above and below.
- **Moving and stacking:** drag a layer on the screen to move it. The layer list is front first: ▲ / ▼ change the order, ● hides a layer, ✕ removes it.
- **Adding layers:** small 8 × 8, medium 16 × 16, large 32 × 16, or a character's pose. Paste or drop a picture to put it in the selected layer.
- **Each layer** has x / y, a move per frame (it can wrap round the edges), "solid" (its light dots hide what is behind it), and the pictures it cycles through (+ picture).
- **The scene** has its frames (1-16), how long each shows (ticks of 27 ms), and "play once". "Show it from the game menu" adds it as a game menu entry.
- **Tile budget:** how many small, medium and large pictures the project's layers may use. The build refuses more, in words.
- **Cost:** shown before building, by the engine's own count (4 × 8 pieces, 4 words each, in a free page of the second area).

## How it is built
The ROM draws in two 8-row bands, so a picture cannot go on any row. The build therefore merges each frame into one whole-screen picture and shows the frames in turn with the minigame engine, until A, B or C is pressed.

Identical pieces are stored once. Expect up to 64 pieces for a busy 4-frame scene, which fills one page. Scenes need 16 KB with room in the second area: add `bank1_tables` on P1.

## Format
```json
{"use": "scenes", "params": {"budget": {"small": 8, "medium": 4, "large": 4}, "scenes": [
  {"name": "ocean", "frames": 4, "hold": 10, "layers": [
    {"name": "waves", "rows": ["..##....", "##..##.."], "x": 0, "y": 0, "move": [1, 0], "wrap": true},
    {"name": "fish", "frames": [[".#..##.."], ["##.####."]], "x": 10, "y": 6, "move": [3, 0], "wrap": true, "opaque": false}]}]}}
```
Each scene is exported as `MG_<name>`, which `game_menu` can list in its "games" list.

## Tested
- **tests/test_scenes.py:** how layers merge, the budget refusal, and a 4-frame ocean scene with JUMP on P1J. All 4 frames appear on the emulator screen exactly as merged, and B leaves.
- **tests/test_scenes_ui.py:** the page in headless Chrome, then the built ROM in the emulator.

## Main screen backgrounds (24 Dec)
`"backgrounds": [{"scene": "xmas", "special_day": "christmas"}, {"scene": "night", "hours": [20, 6]}, {"scene": "day", "hours": [6, 20]}]`
- **Where:** the pet drawing on the main screen (P1 / P2 0x0052, `PSET 04; CALL 86`) goes through a hook, which draws the chosen scene's next frame (about 4 a second) and then the pet. With `"pet": false`, the pet is not drawn.
- **Which scene:** a RAM nibble that rules set on every tick. The first background in the list that holds wins.
- **Needs:** rules after scenes, and the calendar before scenes for special days.
- **Tested:** tests/test_calendar.py. Day and night backgrounds behind the pet; on Christmas the Christmas one wins over the time of day.

## The calendar (module `calendar`)
- **The date:** month and day in spare RAM, set at power-on from `start` and moved on at midnight (23:00 then 0:00), with month ends. February has 29 days, since the toy keeps no year.
- **Special days** raise a flag that backgrounds and secrets (`special_day`, `date`) read.
- **The set-the-date screen** `MG_date` (A month, B day, C done) is built when the game menu lists it.
- **Tested:** tests/test_calendar.py (13 checks): start date, midnight, 31/12, 29/2 and 30/4, the set screen, and a secret on Christmas but not the day before.

## In place of the egg, and hints (24 Dec)
- **`{"scene": "sea", "egg": true}`:** while the pet is an egg, the egg screen shows the scene. By default the egg is not drawn; with `"pet": true` it is drawn on top. The egg screen draws through 0x0052 like the main screen. In the emulator's runs the clock is on screen until B is pressed, which is why the first traces missed it.
- **`{"scene": "gold", "egg": true, "hint_for": "<secret name>"}`:** this replaces the egg scene once that secret is on its way. "On its way" means its conditions that can already hold on the egg do: a code pressed on the egg, the previous pet, generations, which egg. Put it before the plain egg scene in the list.
- **Tested:** tests/test_egg_scene.py (7 checks). The sea replaces the egg, the baby is drawn as usual after hatching, the clock screen is unchanged, and the egg screen turns to the hint scene after the secret's code is pressed on the egg (not without it).

## Cheap screens: repeated tiles (24 Dec)
- **The tile painter:** the Scenes page has a tile set (dither, light, dark, stripes, bricks, waves, dots, solid, and your own). You stamp 8 × 8 tiles on the layer's grid, or fill the layer with one.
- **Why repeats are cheap:**
  - The engine stores each distinct 4 × 8 piece once.
  - It compiles pictures both ways (in groups of 4, or one piece at a time) and keeps the smaller.
  - A piece drawn again right after costs one word, since the register loads that would repeat are left out.
  - In scenes (drawn on a cleared screen), blank pieces are skipped instead of drawn.
  - All frames are shown from one loop (`picture_n`), so a frame costs only its drawing.
- **Measured:** a whole screen of one repeated pattern costs about 65 words. A 4-frame scene with a dithered half screen and a swimming fish costs 150: 4 pieces, 88 words drawing, 36 words code. Before these changes the same scene cost 220.

## The clock (module `clock`, 24 Dec)
`{"use": "clock", "params": {"hours": 24}}` (P1): the clock face shows 0-23 instead of 1-12 with AM / PM.
- **How:** the 12-hour conversion at 0x05B6 is replaced by a 25-word routine that writes the 24-hour digits into M8 / M9.
- **The AM / PM mark:** the blank graphic 3F is drawn in its place, because its draw also moves the drawing place on.
- **Tested:** tests/test_clock.py, on P1J and P1-EN, every hour 0-23 against the stock face's own digits. It still fits 12 KB with no_lcd_test.
- **In the app:** the Scenes page, "Clock".
- **A scene behind the clock** (`"clock": "<scene>"` in scenes; Scenes page, Clock): the clock screen is the right half of the 64-column screen buffer, shown scrolled. Its caller clears 0x40-0x7F and 0xC0-0xFF, then the face is drawn there. The scene's next frame is drawn at 0x40 at the face's start, and the face is drawn over it. The scene shows where the face leaves the screen empty, because the face redraws whole 4 × 8 blocks of its own area. Tested in tests/test_clock.py: the face is unchanged and the scene's dots show in the gaps.
- **Moving the time:** `"shift": -2..2` columns. The face's place is the byte loaded into M3A / M3B before each of its three calls, found by pattern on every base, 2 a column. The AM / PM mark and the digits move together.
- **The time in the bottom half:** `"row": "bottom"`. The time is drawn in the lower 8 rows and the AM / PM mark above it. The seconds bar moves to the top right so the two don't overlap. Only whole halves are possible (ROM_NOTES).
- **The seconds bar** (the five marks at the bottom right that fill over ten seconds): `"bar": "stock" | "hidden" | [empty, filled]`, each picture 8 rows of 3 dots. They are drawn 3 columns apart.
- **Which bases:** P1 and P2 for all of these, 24-hour time included: P2's clock face is the same code at the same place, and every hour 0-23 is checked on P2J and P2-EN. Nothing but the 24-hour face takes extra room.
- **Tested in tests/test_clock.py (16 checks):**
  - shift on P1J and P1-EN;
  - the bottom half on P1J, P1-EN, P2J and P2-EN, compared pixel for pixel with the stock face;
  - a hidden bar on P2J;
  - own marks on P1J: every place shows one of the two pictures.

## A picture for each egg (24 Dec)
An egg background can name the egg it is for: `{"scene": "moon", "egg": "B"}` (`true` = every egg). With the eggs module, the chosen egg's scene is drawn on the egg screen too. Details and tests: docs/EVOLUTION_TREE.md.
