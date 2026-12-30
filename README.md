# TamaKit Studio

Design a pet, change how it grows and build an arcade for it. TamaKit Studio is a free, open-source editor for the original Tamagotchi P1 and P2 and Digital Monster V1–V4. Edit locally and play your build in the included emulator.

**[Open TamaKit Studio 2.15.1 in your browser](https://supercodingbear.github.io/tamakit/)**

Choose **Add ROMs** to open your own supported original, or start drawing in **Workshop** without a ROM. The editor runs in your browser. Your ROMs and projects stay on your device.

**[Download Studio 2.15.1](https://raw.githubusercontent.com/SuperCodingBear/tamakit/1dc49fe7b4dc66ddbae579d2d60510264e3c3156/2.15.1/TamaKit-Studio-2.15.1.zip) · [Release notes](https://github.com/SuperCodingBear/tamakit/releases/tag/2.15.1) · [SHA-256](https://raw.githubusercontent.com/SuperCodingBear/tamakit/1dc49fe7b4dc66ddbae579d2d60510264e3c3156/2.15.1/TamaKit-Studio-2.15.1.zip.sha256)**

![Studio’s ROM library showing the seven supported editions](docs/studio/library.png)

## Run the offline download

1. Extract the entire ZIP. You’ll need [Python 3.10 or newer](https://www.python.org/downloads/).
2. Open a terminal in the extracted `TamaKit-Studio` folder. Run `py Start-TamaKit.py` on Windows or `python3 Start-TamaKit.py` on macOS or Linux.
3. Keep the terminal open. If the browser doesn’t open, visit `http://127.0.0.1:18842/`.
4. Choose **Add ROMs** and select your original dump, or open **Workshop** to start drawing without one.

The download runs offline. Files stay in the browser profile you use. Keep a backup of your originals. Builds run in emulators and can’t be written back to the original toys.

## Try a first project

| I want to… | Start here |
| --- | --- |
| Raise different adults from two eggs | Open **Growth Lab**, pick a P1 or P2 edition and choose **Open two eggs + 5 games**. |
| Make room for new characters | In **Games & extras**, choose **More room for characters** or compare the space saved by removing one game. |
| Keep training and add an arcade | In **Growth Lab**, select your Digital Monster and choose **Open 3 games + expanded art**. Press C on Training to play or B to train. |
| Share something I made | Open **Workshop**, draw a character or edit the SYNC minigame, then download your original creation as a `.tkcreate` file. |

Use **Save** to keep an editable project. Choose **Build & play** to try it. You can switch between guided and advanced editing on P1 and P2.

[Mobile layout](docs/studio/mobile.png) · [User guide and native setup](https://github.com/SuperCodingBear/tamakit/blob/2.15.1/TamaKit-Studio/README.md) · [Changelog](CHANGELOG.md)

## Supported originals

| Model | Original editions | Standard size |
| --- | --- | ---: |
| Tamagotchi P1 | Japanese and retail English | 12,288 bytes |
| Tamagotchi P2 | Japanese | 12,288 bytes |
| Digital Monster | V1, V2, V3 and V4 | 16,384 bytes |

Studio identifies each edition by its contents. Translations, modified builds and alternate revisions are unsupported. You only need the file for the pet you want to edit.

### Upgrading from 1.x

Open the hosted editor in the same browser profile and choose **Open project**. Keep your browser data and backups until you’ve checked your projects. Clearing site data can erase your work. The hosted editor and the downloaded version use separate storage.

To resume a pet from a trusted `.tkpet` file, rebuild the same game, press **Play**, then choose **Load pet → Open older .tkpet file**. The save needs an exact match. Some older projects and mods may require their original version.

Sharing has changed. New `.tkmod` files identify built-in presets. They don’t carry custom edits. Use Workshop for original creations and keep full projects, built ROMs and pet saves private.

Only projects for the seven supported editions can be opened in Studio.

## Source and credits

For Studio, use the [2.15.1 source tag](https://github.com/SuperCodingBear/tamakit/tree/2.15.1/TamaKit-Studio) or the download above. The root-level editor code and older guides on `main` are for 1.1.1.

Studio is made by **Skrunkly** and released under the [GNU GPL v3 or later](LICENSE). The emulator uses [tamalib](https://github.com/jcrona/tamalib) by Jean-Christophe Rona. See the [Studio source](https://github.com/SuperCodingBear/tamakit/tree/2.15.1/TamaKit-Studio), [credits](https://github.com/SuperCodingBear/tamakit/blob/2.15.1/TamaKit-Studio/CREDITS.md) and [third-party notices](https://github.com/SuperCodingBear/tamakit/blob/2.15.1/TamaKit-Studio/site/THIRD_PARTY.md).

> I’m Skrunkly, the creator of TamaKit. I’m not affiliated with Bandai. The TamaKit application contains no Bandai code and comes with no ROMs. Please support Bandai by buying their current Tamagotchi products.
