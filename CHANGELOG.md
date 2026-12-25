# Changelog

## 1.1.1 — sound in the browser (26 December 2026)

- The web version's sound now matches the game: every beep is played at its own time and for its own length (before,
  short beeps could be dropped or run together). Checked note by note against the desktop emulator.

## 1.1 — the app in your browser (25 December 2026)

- **TamaKit on the web:** the whole app as a static site (GitHub Pages or any web host), nothing to install. Add your
  ROM files on the first page; they stay in that browser. Builds, checks, live play and pets work as on the desktop,
  and a ROM built in the browser is byte for byte the one the desktop builds. `python3 tools/make_web.py . site`
  makes the site (docs/WEB.md). Tried in Chrome only so far.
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
- **Other pets (first step):** play Angel, Umino, Mothra and Digital Monster dumps, and redraw the pictures they show,
  each redraw checked on screen.
- Help: recipes for the common things, and a first-run tour.
- Loads only Bandai's own dumps: Japanese P1, Japanese P2 and the retail English P1.
- Windows package; the app fetches Python on first start if none is installed.
