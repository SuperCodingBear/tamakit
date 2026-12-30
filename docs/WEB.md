# Browser editor

[Open Studio](https://supercodingbear.github.io/tamakit/) in a modern browser. Wait for the library to open, then use **Add ROMs**. The editor checks each file locally. You can also open **Workshop** without a file.

## Returning to a saved project

Use the same browser profile and site address, then choose **Open project**. The hosted site and the offline download have separate storage. The offline editor also treats different ports as different workspaces. Keep backups before clearing browser data. A private window can lose your edits when you close it.

If an older tab still shows a previous version, save the project and reload the page. To resume a trusted older pet save, rebuild its exact ROM, press **Play**, then **Load pet → Open older .tkpet file**. A different build cannot load that save.

## Running locally

Follow the [quick start](USER_GUIDE.md). The Python launcher serves the bundled site on loopback. The browser runs the compiler from `site/kit.zip` using Pyodide and runs the emulator in WebAssembly. Keep the entire directory together.
