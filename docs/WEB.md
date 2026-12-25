# TamaKit on the web

The whole app runs in the browser as a static site: no server, nothing uploaded. It can be hosted on GitHub Pages.
It is the same app as the desktop one (`tamakit/gui/static`), with one difference on the first page: **Add ROM
files…** takes your dumps instead of a ROM folder. They stay in that browser.

## How it works

| Part | In the browser |
|---|---|
| The page | The app's own files from `tamakit/gui/static`, unchanged. `bridge.js` loads them after the kit is ready. |
| The app's server | `sw.js` (a service worker) catches the page's `api/...` requests. `play/...` goes to the live player on the page; everything else goes to `worker.js`, where **Pyodide** runs `tamakit/gui/server.route()`, the same function the desktop's local server calls. Jobs (builds, checks, make it fit) run to the end inside the request, as the worker has no threads. |
| The kit (Python) | `tamakit/`, `legacy/`, `games/`, `projects/` and `emu/`, unchanged, from `kit.zip`. |
| The checking emulator | `emu/` compiled to WebAssembly with Zig (`tamacov.wasm`). `tamakit/emu.py` sees `sys.platform == 'emscripten'` and calls the page's `tamakitEmu(argv, env)` instead of starting a program (`emu-bridge.mjs`: in-memory files through a WASI shim). |
| Live play | `web/live.c` on TamaTool's tamalib, compiled to WebAssembly (`live.wasm`), run from the page 60 times a second. It answers the same `play/...` requests as the desktop's live player, including debug changes and Save pet / Load pet. A pet file moves between the desktop and the web both ways (same `.tkpet` layout). |
| Your files | The workspace (ROM files, projects, backups, settings) is in IndexedDB, in that browser only. Clearing the site's data removes it. |
| Menu icons | When a pet has no icon set of its own, the live player draws Font Awesome Free icons (CC BY 4.0), on the desktop too. |

All links into the app are relative (`api/...`), so the site works in a sub-folder, as GitHub Pages serves a project
site (`you.github.io/tamakit/`).

Build the site with `python3 tools/make_web.py SRC OUTDIR`. Use the public export as SRC for the public site. It needs
`pip install ziglang` and npm, which fetches Pyodide 314.0.8 and browser_wasi_shim. Licences are in THIRD_PARTY.md.

## Measured here (headless Chrome)

| | |
|---|---|
| Site | 15 MB on disk, about **7 MB** to download compressed on the first visit, then cached |
| Start (Python and the kit ready) | about **2 s** after the files are cached |
| A build with its emulator checks (P1J eggs with pictures) | 1.7 s |
| Emulator output | **byte-identical** to the native build |
| The ROM built in the page | **byte-identical** to the native build of the same project |

## Tests

- `tests/test_web.py` (9 checks): the site served from a sub-folder; ROM files added through the page (a modified one
  listed as not used, with the reason); a build with checks; the download; files kept over a reload; Remove; the
  ROM compared byte for byte with the native build.
- `tests/test_web_app.py` (about 250 checks: 245 on the public copy): the desktop's page tests (`tests/ui/*_flow.js`: beginner, live play, mods,
  translate, animations, help, extras, evolution tree, secrets, scenes, graphics, tracker, chart, editors, other pets,
  roster, tables, studio, make it fit), run against the site. `python3 tests/test_web_app.py live_flow` runs one.

Both are in `tests/run_all.py`, and both are skipped when Zig or npm is not here.

## Known limits

- **Tried in Chrome only** (headless, on Linux). Not tried yet: Firefox, Safari, phones, and a real GitHub Pages host
  (only a local static server serving the same files).
- It needs a service worker: HTTPS or `localhost`. Some private-browsing modes turn service workers off, and then the
  app cannot start.
- One tab at a time: two tabs share the workspace but each has its own copy of the kit, so the second tab's saves
  can overwrite the first's (expected from how it is built; not tested).
- The Quit button and the ROM folder are desktop-only and are not shown on the web.

## Publishing on GitHub Pages

1. `python3 tools/make_web.py . site`, in the public repo.
2. Put the contents of `site/` on a `gh-pages` branch, or in a `docs/` folder on `main`. The site includes a
   `.nojekyll` file, so GitHub serves every file as it is.
3. In the repo: **Settings → Pages**, source = that branch or folder.
