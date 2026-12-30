# Using TamaKit Studio

[Open Studio](https://supercodingbear.github.io/tamakit/) or [download the offline edition](https://github.com/SuperCodingBear/tamakit/releases/latest). Choose **Workshop** to start without a ROM.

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

See [sharing](MODS.md), [Digital Monster](OTHER_PETS.md), [P1/P2 eggs](TWINS.md) and [storage](WEB.md).
