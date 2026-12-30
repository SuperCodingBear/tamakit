# Changelog

## [TamaKit Studio 2.15.2](https://github.com/SuperCodingBear/tamakit/releases/tag/2.15.2)

- The browser and offline editors now use the same seven-edition list throughout the library, character tools, arcade controls and Growth Lab.
- Updated the [guides](docs/README.md) for Studio, including egg selection, Digital Monster training, project storage and sharing.
- The [current source](TamaKit-Studio/) on the main branch matches the downloadable package.
- Verified that all seven Growth Lab builds still produce the same files as 2.15.1.

## [TamaKit Studio 2.15.1](https://github.com/SuperCodingBear/tamakit/releases/tag/2.15.1)

- **One library for seven editions.** Search by model, edition or filename. The sidebar shows the editors for the pet you choose and folds away on smaller screens.
- **P1 and P2 arcades.** Keep GUESS on P1 or HI-LO on P2. Add SLOTS, 21, BEAM, BOLT, FISH, STACK and RUSH for up to eight games in 16 KiB. Choose a smaller selection to leave space for characters.
- **Two eggs, eight custom designs.** The Friends preset gives each egg four custom adults and keeps five games. Edit poses and growth paths separately for each egg.
- **Digital Monster V1–V4.** Edit evolution, care, artwork and games. The Trio preset adds BEAM, BOLT and DRIFT. On the Training icon, press C for the arcade or B to train. Battles remain available.
- **Growth Lab.** Open an editable preset, inspect recorded care outcomes and compare them with controlled evolution tests. P1/P2 builds warn when ordinary care can’t reach a branch.
- **Space planning.** Inspect the ROM map, compare packing options and use **Compare without** to measure the space saved by dropping a game from the current selection.
- **Workshop.** Create a character, pose or minigame without opening a ROM. Share one original design as a `.tkcreate` file.

### Upgrading from 1.x

The [hosted editor](https://supercodingbear.github.io/tamakit/) now runs 2.15.1. Use the same browser profile to reopen supported projects. The offline download has separate storage.

Sharing has changed. New `.tkmod` files identify built-in presets. They don’t carry custom edits. Use Workshop for original creations and keep full projects, built ROMs and pet saves private. Older mods may require the version that created them.

This release supports Japanese and retail English P1, Japanese P2 and Digital Monster V1–V4.

## 1.1.1 — sound in the browser (26 December 2026)

- The web version's sound now matches the game: every beep is played at its own time and for its own length (before,
  short beeps could be dropped or run together). Checked note by note against the desktop emulator.

## 1.1 — the app in your browser (25 December 2026)

- **TamaKit on the web:** the whole app as a static site (GitHub Pages or any web host), nothing to install. Add your
  ROM files on the first page; they stay in that browser. Builds, checks, live play and pets work as on the desktop,
  and builds match the desktop versions byte for byte.
- The live player's menu icons: Font Awesome Free icons (CC BY 4.0) when a pet has no icon set of its own.

## 1.0 — first public release (25 December 2026)

**Make a mod**
- Beginner path: pick a Tamagotchi, pick a character, draw it, change how it behaves, add secret characters and
  extras, then build. Advanced editors cover the game's tables, sound (a jingle tracker), scenes, games (with a game
  builder), menus, the evolution tree and modules.
- **Secret characters**, from conditions such as games played, meals at midnight, care, button codes and earlier
  generations. "Watch it happen" runs the emulator until a secret fires.
- **Extras:** two to four eggs to choose from, each with its own look; a 12- or 24-hour clock, its position and bar;
  ready-made games.
- **Translate:** the text screens, found in the emulator and drawn from their 8 x 8 tiles. Redraw them, drop pictures
  onto them, use fresh tiles for longer words, or point cells at the blank tile.
- **Default animations:** every character in every state, as the game has it or as your project does.

**Build, play, share**
- Builds are checked automatically: a static check of the code and a run in the emulator. Play runs a build in the
  app, and a running pet can be saved and loaded.
- **Make it fit** builds every way out of a project that is too big and lists the ones that work.
- **Share as a mod:** one .tkmod file with no ROM content. Others open it with their own ROM.

**Other**
- **Early picture editor.** Version 1.0 could play Digital Monster and check redrawn pictures on screen.
- Help: recipes for the common things, and a first-run tour.
- Loads only Bandai's own dumps: Japanese P1, Japanese P2 and the retail English P1.
- Windows package; the app fetches Python on first start if none is installed.
