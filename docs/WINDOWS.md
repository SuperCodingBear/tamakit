# TamaKit on Windows: how to use

TamaKit turns a Tamagotchi P1 / P2 ROM you own into a modified ROM and checks every build in an emulator.
Your original ROMs are never changed; the kit ships no Bandai content.

## Install (once)

1. Install **Python 3.10 or newer** from https://www.python.org/downloads/ and tick **Add python.exe to PATH**.
2. Right-click `TamaKit-windows.zip` → **Extract All…** (do not run it from inside the zip).
3. Copy your ROM dumps (`.bin`, any name) into the `roms` folder.
4. Double-click **`TamaKit.exe`**. If Windows says "Windows protected your PC" (the exe is not signed):
   **More info** → **Run anyway**.

The app opens full screen (Edge or Chrome in app mode). **F11** switches to a window and back; **Quit** in the top bar
closes TamaKit (`py -3 -m tamakit app --window` starts in a window). Projects, builds and backups live in
`C:\Users\<you>\TamaKit`, so a newer zip can replace the program folder. Terminal alternative:
`py -3 -m tamakit app` (own window) or `py -3 -m tamakit gui` (your browser).

## Make a mod (Beginner mode)

1. **Pick a Tamagotchi**: edition and language.
2. **Pick a character**: or **New character** (copy of a stock pet, or blank tiles); **See the growth chart**.
3. **Draw it**: click pixels; paste images from the clipboard; drop a combined upper+lower image onto a sprite.
4. **Change how it behaves**: care timings; what is drawn behind the pet.
5. **Secret characters**: click a stage slot, pick what it becomes and its conditions.
6. **Build and try it**: 12 KB (the original size) or 16 KB (more room), then **Build**.

**Advanced** (top bar) shows every editor as a tab. **Save / Open / Backups / Undo / Redo** in the top bar.
Examples are in `projects\`.

## Play it

**▶ Play** in the top bar (or **Ctrl+P**), from any step: builds if anything changed, then runs the ROM live in
TamaTool's own core. Buttons: A / B / C on screen, or keys **A S D** (also ← ↓ →, Space = B). Speed up to
"as fast as it goes", sound on/off, a status line (name, hearts, age, weight, mistakes), **Stop**.
First start shows the clock: B, set it with A, confirm with C.

## Get the ROM out

After a build: **Download the ROM** (load it in TamaTool), **Patch file** (shareable, no Bandai content), **Build report**.

## Problems

| What you see | What to do |
| --- | --- |
| A ROM is not offered | Step 1 lists every file in the ROM folder it cannot use, and why. The kit takes only Bandai's own dumps (Japanese P1, Japanese P2, retail English P1), byte for byte; byte-swapped, 16 KB padded and packed 12-bit copies of them are recognised too. Press **Look again** after changing files. |
| "TamaKit needs Python 3" | Install Python 3.10+ with "Add python.exe to PATH", open TamaKit.exe again. |
| "TamaKit stopped with an error" | Read `tamakit-log.txt` next to TamaKit.exe; send it with a problem report. |
| "the live emulator is not built here" | `build\emu\tamalive.exe` is missing: unzip again, keeping the folders. |
| "Bank 0 is nearly full" | Press **Free bank-0 room**; else drop a game or switch to 16 KB. |
| Passes the checks but misbehaves | **Report a problem** (top bar): project, messages, hashes, never ROM contents. |

Limits: the `.exe` files are cross-compiled on Linux and not yet run on Windows; Python is needed (a self-contained
build: `py -3 -m pip install pyinstaller` then `py -3 tools\build_desktop.py` → `dist\TamaKit`); one live game at a
time, no save states yet; games pack + poop behind the pet do not fit together on P1J.
