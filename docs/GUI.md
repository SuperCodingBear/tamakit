# The TamaKit app (M10)

> The public TamaKit loads Bandai's own dumps only: Japanese P1, Japanese P2 and the retail English P1 (docs/EDITIONS.md). Other ROM ids below are code layouts the kit knows.

One app, two ways to open it:

| | How | What you get |
|---|---|---|
| Browser | `python3 -m tamakit gui` | opens in your browser at http://127.0.0.1:8765/ |
| Desktop | `python3 -m tamakit app`, or double-click `TamaKit.bat` (Windows), `TamaKit.command` (macOS), `tamakit-app.sh` (Linux) | its own window; closing it stops the app |

The desktop window is:
- a native window when `pywebview` is installed (`pip install pywebview`);
- otherwise Chrome, Edge, Chromium or Brave in app mode (no tabs, no address bar);
- otherwise your default browser.

Everything runs on your computer. The app only answers this computer (127.0.0.1), and refuses requests from other
websites' pages.

**Workspace** (`~/TamaKit`, or `--workspace DIR`):
- `projects/`: your projects;
- `backups/`: older versions;
- `builds/`: every build;
- `reports/`: problem reports.

**ROMs** are read from the kit's `roms/` folder, or `~/TamaKit/roms` in the packaged app. They are never changed.

## Beginner mode

Five steps on the left:
1. **Pick a Tamagotchi:** one of your ROMs.
2. **Pick a character:** the 12 life stages, with their pictures. A dot marks the ones you changed.
   **New character** adds a 13th (then a 14th) life stage, starting as a copy of the one picked; it has a name,
   a "starts as a copy of" choice and a remove button on its drawing and behaviour pages, and switches the build
   to 16 KB with `bank1_tables`. It appears in the game where Advanced → Tables → Evolution sends the pet.
3. **Draw it:** a 16 × 16 pixel editor for each pose. Tools:
   - pencil, eraser, flip a dot;
   - mirror, invert, shift;
   - clear, back to the original, copy the pose before.

   A preview shows the pet on the 32 × 16 screen.
4. **Change how it behaves:** plain-language sliders for the character's own numbers:
   - how often it gets hungry or bored;
   - wake and bed times;
   - weights;
   - evolution time;
   - sickness;
   - GUESS odds.

   Each shows its original value. If the ROM shares a record between two characters (the egg and the baby on P1),
   the app says so.
5. **Build and try it:**
   - choose 12 KB (the original size) or 16 KB (more room);
   - Build: the result says which size it is;
   - Download the ROM, its patch file or the build report;
   - Run it: the emulator plays the new ROM.

   The screen preview has play / pause, speed, a frame slider, and a chart of hunger and happiness, second by
   second. Preset button scripts: hatch, feed, play a game, status pages, evolve now.

## Growth chart (Beginner: "See the growth chart" under the characters; Advanced: the Growth chart tab)
Drawn from the evolution table as the project has it, so it follows any design: loops, a secret path straight
from the baby, new characters 12-13, one secret per egg. Each box shows the character's everyday picture and name
and, under it, the mistakes that lead there (with several parents, each line names its parent; a character that
leads on differently from different places gets a numbered box per place). Two eggs: "A / B" and both pictures
where the eggs differ. Secrets: characters reached only beyond the adults are ticked by default; tick or untick any
in the Secrets list. "Hide secrets" shows ? and ??? for them (optionally their names too); "Save as PNG" downloads
the chart at full size, light colours whatever the theme. The settings are kept in the project file under
"chart" (the compiler ignores it). Checked by tests/test_chart.py (13 checks).

## Evolution tree (Advanced: the Evolution tree tab)
The eggs (2-4, each with its own baby), then for each egg the whole tree with every way in words, "+ Add a way" for a secret out of any character, and the space it all takes. See docs/EVOLUTION_TREE.md.

## Secret characters (Beginner step 5; Advanced: the Secrets tab)

- Stage board: Baby, Child, Teen, Adult, Secret columns from the project's own evolution table, each character in its
  slot with its picture and real name. Click a character to start a secret growing out of it (or, in the Secret
  column, one that becomes it).
- Five steps: who the secret is, what it grows out of, when (its normal evolution, or N minutes after hatching),
  "Tama should evolve based on …" (a tree: what -> when it counts -> how many; conditions show as plain chips), and
  after that (final, or evolve again by a branch).
- Each saved secret is one sentence from the server in the base's names; order matters (↑); a design that cannot be
  built says why in words; warnings show apart; limits are in their own box.
- Rare meal panel: who can get it, on which hunger call (or one of the first N at random), for how long, its own
  conditions (a picker of its own), and its four 8 x 8 pictures drawn by clicking.
- The growth chart draws each secret as a dashed arrow with its conditions in short.
- Checked by tests/test_secret_ui.py (23).

## Room, and problems in plain words (21 Dec)
After every change the app does a dry build (about 0.1 s, no emulator) and shows **Room** in the sidebar:
- **Areas:** the free words left in the main code area (bank 0), the second area (bank 1) and, on 16 KB, the extra area. "details" lists which part of the project uses how much.
- **Evolution:** the rules used against the 21 the game's own table holds.
- **Drawings:** tile slots left for redrawn characters, or how many tiles over.
- **Status:** ✓ Ready to build, or ✗ with the problem's title ("why?" opens it).
- **Characters:** each card has ✓ or ✗ (hover for the reason; e.g. a new character nothing leads to yet).

A failed build (tamakit/room.py `explain`) says three things:
- **What ran out or clashed:** e.g. "evolution branch 2 needs 14 words in one piece … the biggest is 12 words. It is 2 words short."
- **What you can do:** a list.
- **One-click fixes:** "Add it" (no_lcd_test, bank1_tables, overlays_bank1, with what each frees and costs) or "Use 16 KB".

The builder's own message stays under "the message from the builder". Also fixed: the app had shown no refusal from any check that answers `{ok: false, error}` (table, menu and sound checks): api() threw them away as failures.

## Evolution table editor (Tables → Evolution)
- **How it works**, in a box at the top.
- **A room line:** rules / room; past 21 the build gives the table more room (see TABLES.md).
- **Branch headings say who is on them:** "Branch 3: Tongaritchi 2 · reached from branch 1 with fewer than 3 care mistakes, 3+ discipline mistakes". A character on two branches is numbered (Tongaritchi 1 / 2, Hashitamatchi 1 / 2).
- **Every rule has ✓ or ✗** and when it is taken, in words: "taken with 3+ care mistakes, fewer than 3 discipline mistakes", or the problem: "can never be reached: a rule above it always matches first".
- **Limits:** "+ rule" stops at 6 per branch; "+ new branch" adds a branch (point a rule at it).
- **Secrets:** each branch lists the secrets that are checked before its rules.

## New characters in Tables
Characters 12-13 appear as rows in Settings, Poses by state and Moves by state, like the stock 12.
- Their rows start as a copy of the character they were made from.
- Edits go to the character itself (the roster module), not to the game's tables.

## Linked halves (Draw it → Top / Bottom half → "Use a half from a character…")
The picked half is **linked**: it stays the same as that character's half (redraw the source and it follows). The build therefore points both at one tile, as the toy's pose lists do, and the edited character's own tile for it is given back. A line under the drawing says "🔗 Bottom half: linked to …, pose N", with Unlink; drawing on a linked half makes it your own again. Stored in the project as `links` (the build only sees the equal halves).

## Play it live (Build step, after a build)

**▶ Play** in the top bar works from any step or tab (also Ctrl+P / ⌘P). It builds the project if anything has changed since the last build, opens the Build step, and starts the game; pressed while a game runs, it restarts it (rebuilding first if needed). The Play button in the panel does the same for the current build.

Play runs the new ROM in real time inside the app. It uses the same core as TamaTool: its unmodified tamalib,
driven by `tools/tamatool_ref/live.c` → `build/emu/tamalive`.
- **Screen and icons:** the 32 × 16 screen and the eight menu icons (lit ones in colour).
- **Buttons:** A, B and C on screen (mouse or touch, held as long as you hold them), or the keys A S D (also ← ↓ →; space = B).
- **Sound:** the buzzer, as a quiet square wave at the ROM's own pitch. There is a checkbox to turn it off.
- **Speed:** real time, 2 ×, 10 ×, a minute a second, or as fast as it goes.
- **Status line:** read from RAM once a second (the character's real name, hearts, age, weight, care mistakes, sick / asleep / poop, minutes of pet time).
- **One game at a time.** Play again restarts from power-on. The game stops when you press Stop, leave the page, or nobody has looked at it for a minute.
- **Server:** POST play/start {job} → {sid}; GET play/poll?sid&v&e (long-polls up to 0.25 s for a new screen; returns the frame, icons, buzzer events since e, RAM); POST play/keys {sid, mask: A=1 B=2 C=4}, play/speed, play/pause, play/stop.
- **Debug: jump ahead** (under the screen). These write the running game's RAM (`w ADDR VALUE` to tamalive; checked in the emulator on P1J and P2J):
  - Hatch now: 0x07C (the egg's minute countdown).
  - Evolve now: the evolution countdown 0x210-0x212.
  - Hungry / Unhappy: 0x040 / 0x041.
  - Get sick: the sickness countdown 0x20D-0x20F.
  - +1 care / +1 discipline mistake, and Clear mistakes: 0x042 / 0x051.
  - Wake up (the clock to a minute before this character's wake-up hour), Clock 7:00, Clock 21:00.
  - **Become** any character the evolution table makes: it sets the branch and the fewest mistakes that pick that rule, then evolves. Same-named characters are numbered as in the editor.
  - **Secret: go to its stage:** the character a secret grows out of; set up its conditions, then Evolve now.
  - Secrets are checked as usual at the evolution. A sleeping pet evolves on waking.
- **Not yet:** saving and loading a running pet (a state file), and mapping the keys to something else.
- **Test:** tests/test_live_ui.py, 8 checks: the top-bar Play builds and starts from the character step, Ctrl+P plays again without a rebuild, the clock screen shows, the clock is set with the buttons, a minute-a-second run hatches Babytchi, A lights the food icon, the D key cancels, and Stop ends the game.

## Graphics from anywhere, blank tiles, a tree from scratch, behind the pet (21 Dec)

- Paste (Ctrl+V) or drop a picture into any graphic editor: a pose (16 x 16, upper and lower halves together), a
  half (with Top/Bottom half chosen), a whole row of poses with 1-dot gaps ("Save as image" layout: every pose at
  once), a small graphic (8 x 8), a game picture (its size), the rare meal's pictures (one, or all four in a 35 x 8
  row). Any whole scale, or the same proportions at any size.
- "From scratch" (Pick a character): a new character with every pose blank, drawn one at a time; empty poses are
  marked; "Fill empty poses" copies the first drawn one into the rest, so the pet never vanishes meanwhile.
  "Blank tiles" does the same for a new character already made.
- Growth chart: "Start from a single line" rewrites the evolution table so every branch leads baby -> child ->
  teen -> adult; branch it one entry at a time in Tables -> Evolution.
- Change how it behaves: "In front of the pet, or behind it?" for each small graphic drawn beside the pet (poop, the
  sick skull, the sleep Z, food, snacks, the flush, reaction marks): the behind_pet module.
- Checked by tests/test_gfx_ui.py (12).

## Drawing, tables and mockups (20 Dec)
- Draw it: work on the whole pose, the top half or the bottom half (tools and drawing touch only that half);
  "Use a half from a character" lists every distinct half the characters use (mirror images once) to pool room;
  "Save as image" / "Load from image" (one row of poses, 1-dot gaps, any whole scale; what `sprites export` writes).
- Poses by state: every pose 48 x 48 with its letter and number.
- Moves by state, Movement / Animation / Overlay steps: a screen mockup above the table plays the scripts from the
  tables as the project has them (4 updates a second; click a moves-by-state cell to show it). It is a mockup: the
  game's everyday walk also turns the pet round and picks where it starts, so Build & preview shows the real thing.
- Small graphics: graphic 3F is hidden: the game parks it off screen when nothing should show (found from the
  overlay table on every base); the tables module refuses a change to it.
- Growth chart: death screens per egg (from the emulator), and secret paths (dashed).

## Advanced mode

| Tab | What it edits |
|---|---|
| Project | the module list: add (with the modules it requires), remove, reorder; each module's parameters as JSON, with its description and defaults |
| Characters | graphics and every settings field of any character |
| Tables | visual editors for every decoded table: **settings** (a grid of every character's numbers, out-of-range values refused), **evolution** (each branch's entries: mistakes, who it becomes with a picture, what follows; add / reorder / remove), **poses by state** and **moves by state** (character × state grids with the poses drawn), **movement / animation / overlay steps** (step lists with jumps; scripts point at steps), **texts** (click a slot, pick a graphic), **small graphics** (the 64 pictures, an 8 × 8 dot editor). Each change is test-encoded at once: "Fits: N words change" or the encoder's reason |
| Sound | your jingles: a note line plus a piano roll you click to draw (right-click erases); play buttons with the buzzer's square wave; which jingle each of the 15 events plays; where the jingles live |
| Games | a step editor for the minigame language: every statement and condition with its own controls (variables, numbers or random, pictures, sounds, keys), nested blocks for if / loop / while / repeat, move / copy / remove; variables, pictures (drawn, or a pet pose) and routines, with renames carried through the steps; a game-menu slot; Check (problems in plain words, or the size); the prompt builder for any AI chatbot |
| Menus | each main-menu icon's action; list menus: lines as letters, the ROM's own text or small graphics, each with an action (feed, lights, another list, a stock menu, a game); where the arrow starts; not while asleep; the pages drawn by the menu engine itself |
| (every tab) | a Visual / JSON switch: the JSON view edits the same data, for anything the controls do not cover |
| Build & preview | as in Beginner mode, plus the optional emulator play checks, every validator finding and the modules' notes |

## Themes

The **Theme** menu in the header: Auto (follows the computer's light / dark setting), Light, Grey (a soft dim
grey) and Dark. The choice is kept in the workspace (`prefs.json`), so the browser and the desktop window share it.
In every theme each text colour reaches the WCAG AA reading contrast (4.5:1) on its background; the test reads the
colours the page actually computes (tests/ui/themes_flow.js, in tests/test_editors.py). The light theme's grey
hint text and the white text on red buttons were raised to that level too (they were 4.3 and 4.0). The LCD screens
keep their green in every theme.

## Everywhere

- **Undo / Redo** (Ctrl+Z / Ctrl+Y): every change, up to 300 steps.
- **Save** (Ctrl+S): each save keeps the version it replaced (the last 50), and Backups restores one. Closing with
  unsaved changes asks first.
- **Open:** your projects and the kit's example projects.
- **Report a problem:** makes a zip with:
  - your project;
  - the last build's report, findings and patch;
  - the app version;
  - your ROMs' SHA-256 fingerprints.

  It holds no ROM contents (checked by the tests).

## Exit check (tests/test_gui.py, 30 checks)

**The JSON API:**
- ROMs, roster, tables and sounds;
- note parsing;
- save, backup and restore;
- examples;
- build, check and preview jobs;
- a build mistake in plain words;
- games and the prompt;
- the problem report without ROM contents;
- pages from other sites refused.

**The beginner flow, in the real page.** Headless Chrome drives it (tests/ui/beginner_flow.js, puppeteer-core):
1. Pick P1-EN, pick Babytchi.
2. Draw a box on every pose.
3. Set "Gets hungry every" to 1 minute; undo, redo.
4. Build: "Built and checked, original size (12 KB)".
5. Run it on the screen.
6. Save twice (a backup appears).
7. Open all 7 advanced tabs.

No script errors.

**The ROM that page built, played in the emulator:**
- the box is on the screen after hatching;
- fed, the baby gets hungry every 60 s; the original takes 180 s.

## Visual editors (M12, tests/test_editors.py, 18 checks)

The editors are driven in headless Chrome as a person would (tests/ui/editors_flow.js): typing into settings,
choosing from lists, clicking the dot grid, adding a step from the list and moving it, Check, a list menu with two
lines, undo / redo, then a build with the emulator checks. The ROM the page made is then checked in the emulator:
the tables hold the edits; the baby grows into Tamatchi (the evolution edit), never Marutchi; the game icon opens
the new list; MEAL feeds; PLAY runs the new game and its added step gives a happy heart. Also: an impossible value
is refused in words and not written; the game schema names exactly the language's statements and conditions.

Found by it and fixed: adding a game did not add the `helpers` module it needs (the app now adds required modules
whenever it adds one); a game played from a list had nowhere to return to (the menu editor now picks that list,
says so, and warns if it is ever missing).

## Packaging (one folder, no Python needed by its users)

The package carries both emulators: `tamacov` (checks, scripted runs) and `tamalive` (live play). tools/build_desktop.py builds them when they are missing (make, or gcc directly on Windows; live.c has a Windows input branch, not yet tried on Windows).

`python3 tools/build_desktop.py` builds `dist/TamaKit/` with PyInstaller for the system it runs on. It includes the
emulator, which it compiles with the local C compiler. Run it on each system you want a package for; a package
cannot be built for Windows or macOS from Linux.

Built and tried here on Linux: the packaged app ran a build with the hand-written games, the play checks and a
screen preview (105 MB folder). The Windows and macOS packages are not built or tried yet.

## Limits

- **Emulator needed for some features:** the screen preview and the play checks. When the kit runs from source,
  build the emulator once with `make -C emu` (needs a C compiler); the packaged app includes it. Building ROMs
  works without it.
- **Visual editors leave a few things to the JSON view:** separating characters that share settings
  (`same_as`), custom arrow starts for lists, picture crop / band for pet poses, and the pose lists themselves
  (poses_top / poses_bottom). Tables edited together with `p2_two_eggs` are refused by the build, as before.
- **Sprites:** the pixel editor changes existing poses. A character's number of poses stays the ROM's.

## Tracker, tables pages, debug care, watch a secret (24 Dec)
- **Sound:** each jingle is a tracker. Grid of ticks with a beat every 4 and a bar every 16; note lengths from 1 tick to 8 beats placed in one click; a keyboard of the buzzer's 8 notes (keys A-K, Space = rest, Backspace); Shift-click marks where a repeat starts; play, pause, stop, repeat; volume (for listening and the .wav only: the toy's buzzer has one loudness); Clear; save as .wav.
- **Tables:** an edit keeps the page where it was. Settings, Poses by state and Moves by state show 4 columns at a time (Settings: 4, 4, 4, 3). Each row has "same as …": in Settings the two characters share one copy in the ROM (it saves room); in Poses and Moves the row follows the other character's (project key `shared`).
- **Live debug:** ★ Perfect care (full hearts, 100% discipline, clean, well, no mistakes), Feed a meal, Give a snack, Win a game (these three also count for the secrets), Clean up, Medicine, Discipline +25%. The live driver now sends all of RAM (0x000-0x2FF).
- **Secrets:** ▶ Watch it happen (docs/SECRETS.md).

## Make it fit (24 Dec)
When a build stops with "Not enough room", **Find what makes it fit** tries each way out by building the project for real (tamakit/fit.py, a background job):
- each room-making module added (the hidden LCD test removed, the data tables, overlay table or sound table moved to the second area);
- the 16 KB size;
- each thing left out: a game (also taken off the game menu), the scenes, the secrets, the new characters, a feature module;
- when no single change is enough, every room-maker at once, alone and with one thing left out.

The options that build are listed first, with the words left free in each area; **Apply** takes that project. The ones that still don't fit are listed too, with why. Checked by tests/test_fit_ui.py.

Fixed on the way: the page threw away a failed build's plain-words explanation, so a build out of room showed the builder's raw message instead of the "Not enough room" panel.

## Save pet / Load pet (24 Dec)
While a game runs, **Save pet** downloads a `.tkpet` file of the running pet. It holds the whole machine, as TamaTool's own state save keeps it: registers, timers, interrupts, memory and the pet time (about 650 bytes of state). It also holds the SHA-256 of the ROM it ran on and the character and pet time, for the file name.
- **Load pet** puts it back into the running game, and the pet carries on from where it was saved.
- **Only into the same build:** a pet from another ROM is refused, in words.
- **How:** the live driver (tools/tamatool_ref/live.c) has two commands, `v FILE` and `l FILE`.
- **Checked:** tests/test_live_ui.py saves, plays on four minutes of pet time, loads, and the pet time is back at the save.

## Beginner mode: Extras (24 Dec)
The sixth beginner step, before "Build and try it", gathers the optional extras on one page:
- **Eggs:** the same panel as on the Evolution tree page (2-4 eggs, each egg's baby and looks).
- **Clock:** 12 / 24 hours, where the time sits, the seconds bar.
- **Ready-made games:** each added to the game menu with one click (ROCKS, APPLES, STARS, HAIL, DROPS, DUO, SIMON).

Checked by tests/test_extras_ui.py: two eggs, the 24-hour clock and SIMON added from the page, and the project builds and passes the checks.

## Windows without Python (25 Dec)
When TamaKit.exe finds no Python 3, it offers to fetch Python's official embeddable build (3.12.8, about 11 MB) from python.org into a `python` folder next to it.
- **What it does:** it downloads the zip, unpacks it with Windows' own PowerShell, and writes `python312._pth` so that Python imports the TamaKit folder.
- **Nothing installed:** nothing goes onto the computer; deleting the folder removes it. Next time, `python\pythonw.exe` is found first.
- **Needs nothing extra:** the kit uses only the standard library. PIL is optional and only for picture import and export from the command line.
- **Not run on Windows yet:** the launcher compiles (mingw), but this path has not been run on Windows: no Windows or Wine is available where the kit is built.

## Share as a mod (25 Dec)
Build step → **Share as a mod…** (title, author, about). Open → **Open a mod file (.tkmod)…** shows a card with the
changed poses drawn from this computer's ROM; **Open this mod** loads it (Undo brings back the previous project).
Server: `mod/export`, `mod/open`. Format and checks: docs/MODS.md. Test: tests/ui/mod_flow.js (6 checks).

## Other pets (25 Dec)
Open → **Other pets (first step)…**: the 16 KB dumps in the roms folder that are not P1/P2, by name and how sure the
identification is. Pick one: a 10-minute emulator run (cached) finds which pictures appear on screen. Click one to
redraw it (same size; Mirror, Invert, Back to the original). Build → the new pictures checked on screen, Download
ROM, Patch log, Play (no P1 debug or status there). Server: `pets`, `pets/survey`, `pets/build`. Details:
docs/OTHER_PETS.md. Test: tests/ui/pets_flow.js (8 checks; skipped without the Umino dump).

## Help: recipes and tour (25 Dec)
**Help** → **Recipes**: nine how-tos. "Take me there" opens the page and outlines the control; "Do it for me" (eggs,
24-hour clock, a game) presses the same buttons, so Undo takes it back. The tour (5 bubbles) shows once on the first
run (`localStorage` `tamakit.toured`), not in automated browsers, and again from Help or with `?tour=1`.
Test: tests/ui/help_flow.js (7 checks).

## Translate (25 Dec)
**Advanced → Translate**. The words on the screen (MEAL / SNACK, ON / OFF, the status pages, the game screen) are
8 x 8 tiles from the small-graphics table (`tables` module, `glyphs`).

**Finding the screens.** `tamakit/textscreens.py` plays every menu icon in the emulator, with B pressed through each
screen. It keeps each screen that has two or more tiles on the 8-dot grid whose dots match a tile exactly (cached per
ROM). A screen the tour does not reach is not listed; its tiles are still in Tables → Small graphics.

**The page.** Each screen is drawn from the current tiles, and the parts that are not text are dimmed. Ways to edit:
- click dots on the screen;
- drop or paste an 8 x 8 picture: it replaces the selected tile;
- drop a 32 x 16 picture: it gives each of the screen's tiles its dots;
- **Download the text sheet** (every screen, 4 across, 1-dot gaps, 4 x scale), edit it, and drop it back: every
  screen changes at once.

**Sharing and limits.**
- The tile row says which other screens use each tile; a change shows on all of them.
- Tiles the game uses to hide things (overlay parking) stay locked.
- A tile shown twice with different dots in a dropped picture: the first one wins, and the page says so.
- A word can only be as long as its tiles.

**More letters than a word had: fresh tiles.** Food, Lights, the game screen and one status page are drawn from a
text string (one tile id per cell, FF = the blank tile). Each cell of such a screen can be pointed at:
- **a fresh tile** ("Give this cell a fresh tile" on a blank cell, "Give this cell its own tile" on a shared one,
  which starts as a copy);
- **the blank tile** ("Make it blank");
- **any tile** ("Use another tile…": reuse a letter drawn elsewhere).

Fresh tiles are blank tiles that no string or overlay uses and that the game never draws. That is checked in the
emulator: each candidate is drawn with a pattern and the ROM is played through every menu and 20 minutes of presses;
any screen that changes rules it out. On P1J, the retail English P1 and P2J that leaves 3C, 3D and 3E. The retail
English P1's blank tile 13 is ruled out: the game draws it.

A string's blank cells are checked too: each is pointed at a visible tile and the screen replayed. A cell that still
shows nothing is drawn over by the game, such as the menu arrow's column on Food and Lights, and is not offered.

Dropping a 32 x 16 picture or the sheet with dots in a blank cell gives that cell a fresh tile on its own, once the
free tiles are known. Saved as the tables module's `texts` with its `glyphs`, in one Undo step.

Tests: `tests/test_textscreens.py` (21 checks, emulator) and `tests/ui/translate_flow.js` (13).

## Default animations (25 Dec)
Tables → **Animation steps** and **Moves by state** show a gallery under the mockup: every character (rows) in every
state (columns: walk, eat, sleep, poop, play, no, happy, angry, sick, dying). Each cell plays that character's move
and animation pattern with its poses for that state.
- **The game's default:** the ROM's own tables and art.
- **This project:** your tables and drawings, with a mark on each cell that differs from the default.
- **One character:** pick it to see its states bigger.

These are mockups from the tables at the game's pace (4 screen updates a second, on one shared clock); Build &
preview plays the real ROM. Test: tests/ui/gallery_flow.js (7 checks).
