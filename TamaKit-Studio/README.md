# TamaKit Studio 2.15.1

First public release · Offline ROM editor for Tamagotchi P1, P2 and Digital Monster V1–V4

Draw characters, edit care and growth, add minigames and test your changes in the built-in emulator. You need your own matching original ROM to edit a pet. **No ROMs are included.** You can open Workshop and make an original design without one.

## Quick start

1. Extract the entire ZIP into a fresh folder. Install Python 3.10 or later if needed.
2. In the extracted `TamaKit-Studio` folder, run `py Start-TamaKit.py` on Windows or `python3 Start-TamaKit.py` on macOS or Linux. Keep that terminal open while you work. If the browser does not open, visit `http://127.0.0.1:18842/` in a modern browser.
3. Choose **Add ROMs** and select one or more files. Pick a pet in the library. For a first experiment, open **Growth Lab**, choose that edition and load the sample project.
4. Use **Save** to keep a local project. Use **Build & play** to test a separate copy. Keep your original ROM and built files private.
5. Close Studio and press Ctrl+C in the terminal when you are finished. Reopen with the same launcher and browser profile. Clearing site storage can erase local files and projects.

## Supported originals

| Pet | Edition | Studio ID | Standard file size |
| --- | --- | --- | --- |
| Tamagotchi P1 | Japanese | P1J | 12,288 bytes |
| Tamagotchi P1 | English retail | P1-EN-retail | 12,288 bytes |
| Tamagotchi P2 | Japanese | P2J | 12,288 bytes |
| Digital Monster | Version 1 | DIGI-V1 | 16,384 bytes |
| Digital Monster | Version 2 | DIGI-V2 | 16,384 bytes |
| Digital Monster | Version 3 | DIGI-V3 | 16,384 bytes |
| Digital Monster | Version 4 | DIGI-V4 | 16,384 bytes |

Studio verifies the file contents by SHA-256. Renaming a file does not change the result. For P1 and P2, Studio also checks swapped bytes, packed 12-bit words and blank padding. Translations, alternate revisions, modified images and other pets are unsupported. The small files in `References` identify presets. Each requires the corresponding original.

P1 and P2 include a Friends preset with two eggs and five games, plus separate Five, Seven and Eight arcade presets. Digital Monster uses the Trio preset. The original activities remain available. Builds are for emulators and use up to 16 KiB. The original toys cannot be rewritten.

### Optional native backend

For longer local tests, install Make and GCC and run `python3 Start-Native.py --roms /path/to/roms --workspace /path/to/private/workspace`. Put files directly in the ROM folder. The native and browser editions have separate storage. Both launchers accept `--no-open`. If port 18842 is occupied, run the browser launcher with `--port 18843`. Use the same port on later visits to reach your saved projects.

## Find your way around Studio

- **ROM library** shows the editions available on this device. Search by name, edition or filename. In the browser choose **Add ROMs**. In the native edition use **ROM folder** to check the location, then **Rescan folder**. You can start with one matching file.
- **Open project** resumes saved work. Enter a project name in the top bar and choose **Save**. The history button shows previous saves. Keep using the same local workspace or browser profile.
- **Editor** appears after selecting a ROM. On smaller screens use the menu at the top left. P1 and P2 offer guided tools and an advanced mode. Each vintage pet shows its own available tools in the same sidebar.
- **Artwork** lets you draw on a grid, preview the LCD and reuse tiles. For an original creation you plan to share, start in **Workshop** instead. Edits to local game graphics belong in your private project.
- **Games & extras** on P1/P2 and **Care and games** on Digital Monster show available games. Check ROM space or the packing options as you edit. In **Build & play** create a private copy for testing. A separate arcade preset starts from the original edition and omits your edits.
- **Growth Lab** offers ready-made recipes and growth checks. **Help & guides** opens local guidance. **Settings** includes appearance and support summaries.

## What can leave a private workspace

| Item | Handling |
| --- | --- |
| Workshop creation | Share only after checking that you own all artwork and game rules. The .tkcreate file carries a single design. |
| New preset reference | Contains only a format, model, input SHA-256 and built-in preset name. The recipient rebuilds with the matching local input. |
| New support ZIP | Contains one summary with the version, browser flag and a fixed status category. No automatic upload. |
| Everything else | Keep private. This includes ROMs, builds, local projects, backups, caches, screenshots, machine saves, logs, older modules and old reports. These can contain game data. |

Use **Share preset** after building an unchanged supported P1/P2 project. On other models the reference button in Growth Lab identifies its named preset regardless of edits in the editor. Custom projects stay local. Save them privately. **Save pet locally** stores a machine snapshot in the native workspace or the local browser database. Use **Load pet** on the same build to resume or import a trusted older .tkpet. A new save no longer produces a portable file. Preset references do not transfer custom artwork, rules, names, packing choices or saved progress. Only open trusted older files locally. Do not assume files made before this release meet these rules.

## Workshop

Open **Workshop** without loading a ROM. Choose **Character**, **Artwork** or **Minigame**. Start with a blank grid or the editable SYNC rules. Opening a creation or switching types replaces the draft. Closing the panel keeps the draft until the page reloads. Download a copy before leaving.

1. Draw original pixels, or edit the rules. Review every pose and any game sprites. Use only work you created and have permission to share. Leave out traced or redrawn game characters, logos, game text and borrowed routines.
2. Confirm your rights and choose **Download creation**. Give the other person just that .tkcreate file. Nothing is uploaded automatically. Treat messages and attachments from unknown authors with care.
3. The recipient selects **Workshop → Open creation** and reviews it before choosing **Apply to project**. Open a local edition first to enable that button. Check the room meter, play the build and keep the output private.

**Character** carries a name of up to five characters and one to four poses. P1/P2 fills the local pose list by cycling these drawings. A new slot takes its initial behavior from adult 7. Connect it to a growth path in Evolution. An existing slot retains its behavior. When editing egg variants, select the desired egg locally first. **Artwork** replaces one selected pose. Linked halves can update other poses in that project.

On Digital Monster, either drawing type applies the displayed pose to a custom form. Start with an 8 × 8 design for the standard mask. Larger designs require enough space for the expanded artwork.

**Minigame** uses the bounded scene language. In SYNC, the two markers slide in opposite directions. Press A to step left and B when they align. Each successful lock scores and moves the pin. A miss resets the streak. Try to reach nine. C exits. Change the title and rules to make your own. The Workshop accepts up to four counters, eight draw commands and 64 actions. Only used 8 × 8 sprites can be overridden. Each recipient’s compiler supplies the engine and drawing routines. A Digital Monster install can replace an existing custom arcade after confirmation. The stock activities remain local.

### What the check does

A .tkcreate is a single canonical ASCII JSON document up to 8 KiB. The reader rejects extra fields, duplicate keys, alternate encodings and trailing data. It accepts a strictly defined drawing or scene and regenerates it for comparison. Export renames counters and has no field for comments, paths, saves, ROM words, raw code, settings tables, evolution records or attachments. It has no access to the open project. The Workshop does not extract designs from a mixed project or convert old mods automatically. For existing original scenes, paste the scene object without its about field and check all artwork.

The offline filter checks 8 × 8 details against an exclusion list of fingerprints. The package stores digests without pixels or coordinates. Reflections, rotations, inverted colors and single-pixel changes are checked. Sparse marks and other transformations may go undetected. Independent work can match by chance. Review authorship and permission before sharing.

## How the kit works

Source is in TamaKit. The browser runs the same compiler from site/kit.zip. The kit uses model names, addresses, sizes, fingerprints and observations of game behavior for compatibility. It reads stock art, sound, records, evolution data and any required original instructions from the user's input as needed. Relocation and local builds can copy those data into the private output. The package includes editor code, custom game and artwork recipes, test metadata and third-party runtimes. See CREDITS.md, LICENSE and site/THIRD_PARTY.md.

The launchers listen on loopback. Keep the site local. An inventory limits the files served by the browser launcher. The native editor and browser workspace can access private local data. Never distribute a working directory or publish a running instance.

## Verify or rebuild the archive privately

The following commands use a POSIX shell in the TamaKit source folder. Set the two paths to a directory with all seven exact inputs as .bin files and to the original ZIP. Tests work on temporary copies. An optional second output directory for verify_local.py retains private ROMs.

```sh
export PYTHONPATH=.:tests
export TAMAKIT_ROMS=/path/to/private/inputs
export ARCHIVE=/path/to/TamaKit-Studio-2.15.1.zip
make -C emu
python3 -m tools.release_check "$TAMAKIT_ROMS" "$ARCHIVE"
python3 tests/contamination.py "$TAMAKIT_ROMS"
python3 tests/sharing.py "$TAMAKIT_ROMS"
python3 tests/public.py "$TAMAKIT_ROMS"
python3 tests/creations.py "$TAMAKIT_ROMS"
python3 tests/boundary.py "$TAMAKIT_ROMS"
TAMAKIT_AUDIT=1 python3 tests/verify_local.py "$TAMAKIT_ROMS"
python3 tests/isolated.py "$TAMAKIT_ROMS"
python3 -m tools.inventory "$ARCHIVE"
python3 -m tools.repack "$TAMAKIT_ROMS" /path/to/new-copy.zip
```

Browser tests use Node, Playwright and Chromium on a disposable local profile. Run tests/browser.cjs and tests/branches.cjs with the browser launcher's local URL as their argument. Run tests/workshop.cjs against either launcher. Run tests/share_ui.cjs and tests/studio.cjs against a disposable native workspace with all seven inputs. Growth Lab distinguishes recorded decisions from controlled probes.

The checks verify package integrity and screen for known matches. They cannot establish authorship or detect every possible transformation.

## Credits

TamaKit by Skrunkly uses tamalib by Jean-Christophe Rona. TamaKit is licensed under GPL-3.0-or-later. See LICENSE, CREDITS.md and site/THIRD_PARTY.md for the included software and its terms. This independent project is unaffiliated with Bandai. Product names identify compatibility.
