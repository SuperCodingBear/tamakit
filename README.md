# TamaKit

Make your own Tamagotchi P1 / P2 mods: redraw the pets, change how they grow and how they are cared for, add secret
characters, eggs to choose from, scenes, clocks and new games. Every build is checked in an emulator, and you can
play it in the app.

TamaKit is made by **Skrunkly**. It is free software under the GNU GPL v3 or later (LICENSE, CREDITS.md).

## What you need

- **Your own dumps of the original toys.** TamaKit uses only Bandai's own ROMs: the Japanese P1, the Japanese P2
  and the retail English P1 (byte-swapped, 16 KB-padded and packed copies of these are recognised too). It ships
  no ROM content of any kind; translations and modified ROMs are not loaded.
- Python 3.10 or newer, standard library only. On Windows, `TamaKit.exe` offers to fetch Python on first start.

Builds are ROM files for emulators such as TamaTool. The toys themselves run from a mask ROM that cannot be
rewritten.

## In your browser

**Try it now: https://supercodingbear.github.io/tamakit/**

TamaKit also runs as a web page, with nothing to install: `python3 tools/make_web.py . site` makes the site, ready for
GitHub Pages (docs/WEB.md). Your ROM files stay in your browser. Tried in Chrome only so far.

## Start

```
python3 -m tamakit app        # the app, full screen (add --window for a window)
python3 -m tamakit gui        # the app in your browser
```

Put your dumps in `roms/` first. On Windows, unzip `TamaKit-windows.zip` and double-click `TamaKit.exe`
(docs/WINDOWS.md).

## Inside

- A beginner path (pick a Tamagotchi, a character, draw it, change how it behaves, secrets, extras, build) and
  Advanced editors for tables, sound, scenes, games, menus, the evolution tree and modules.
- **Share as a mod**: one `.tkmod` file, with no ROM content, that others open with their own ROM (docs/MODS.md).
- **Other pets (first step)**: play other Bandai pets on the same chip family (Angel, Umino, Mothra, Digital
  Monster) and redraw the pictures they show on screen (docs/OTHER_PETS.md).
- **Help**: recipes for the common things, and a short tour.

Start with docs/USER_GUIDE.md. For the code, docs/DEVELOPER.md.

## Known limits

- **Emulators only.** Builds are ROM files for TamaTool and other emulators. The toys run from a mask ROM, burnt at
  the factory, which cannot be rewritten.
- **Tamagotchi P1 and P2.** Other Bandai pets on the same chip family (Angel, Umino, Mothra, Digital Monster) are a
  first step: you can play them and redraw the pictures they show on screen, but not change their evolutions, care
  or games yet.
- **Translate** lists the text screens the emulator reaches by itself (food, lights, game, status). The game decides
  where each tile goes, so a word can fill its screen's cells but not more. Each ROM has three spare tiles (3C, 3D,
  3E) for extra letters. The first three status pages are placed by the game's code: their tiles can be redrawn,
  not moved.
- **Animation mockups** (Tables → Animation steps) are drawn from the game's tables; Build & preview plays the real
  ROM.
- **Windows:** fetching Python on first start (when none is installed) has not yet been tried on Windows itself. If
  it fails, install Python 3.10+ from python.org.
- **Room.** The original 12 KB size leaves little space. The app shows what is left, and "Make it fit" lists the
  ways out that build.

## Tests

With your dumps in `roms/`: `python3 tests/quick.py` (a few minutes) or `python3 tests/run_all.py` (the full run).
Every build is also checked by the app itself: a static check of the code and a run in the emulator.
