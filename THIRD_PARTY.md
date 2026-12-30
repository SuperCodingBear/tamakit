# Third-party software in this site

Licence texts are in `licenses/`. TamaKit itself: LICENSE (GPL-3.0-or-later) and CREDITS.md.

- **Pyodide** (`pyodide/`, unchanged): Python for the browser, Mozilla Public License 2.0 (`licenses/pyodide-MPL-2.0.txt`). Source: https://github.com/pyodide/pyodide
- **browser_wasi_shim** (`wasi/`, unchanged): MIT or Apache-2.0 (`licenses/browser_wasi_shim-*`). https://github.com/bjorn3/browser_wasi_shim
- **tamalib** (inside `tamacov.wasm` and `live.wasm`): by Jean-Christophe Rona, GPL-2.0-or-later (`licenses/tamalib-LICENSE.txt`). Its source, and the source of both .wasm files, is in the TamaKit source this site was built from: the bundled TamaKit source directory (`emu/`, `tools/tamatool_ref/lib/`, `tools/tamatool_ref/live.c`).
- **wasi-libc** and the **musl** parts it includes (inside both .wasm files, from Zig): `licenses/wasi-libc-*`, `licenses/musl-COPYRIGHT.txt`.
- **Font Awesome Free** icons (`faicons.js`, the live player's care-menu icons): by Fonticons, Inc., CC BY 4.0. https://fontawesome.com
