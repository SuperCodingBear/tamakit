# Sharing mods (.tkmod)

A `.tkmod` file is one project you can give to someone else. It holds **no ROM content**. Whoever opens it needs
their own dump of the same Tamagotchi (the file says which one, by base id). Builds stay for emulators: the real toy
is a mask ROM and cannot be rewritten.

## Making one

Build the project, then on the Build step press **Share as a mod…**. Give it a title, and optionally your name and a
few lines about it. The project must build before it can be shared.

## What is in the file

| Field | What it holds |
|---|---|
| `format` | `tamakit-mod/1` |
| `title`, `author`, `description`, `made`, `kit` | what you typed, the date, the kit version |
| `needs.base` (and `needs.egg_b` for two-egg builds) | the ROM it was made for, by id |
| `size` | 12 KB (original size) or 16 KB |
| `project` | the project file, with stock poses taken out (below) |

**Poses.** For each redrawn character, a pose that is still the ROM's own is stored as `null`. A pose you changed is
stored only as the dots you changed: `{"toggle": [[x, y], …]}`. The opener's ROM fills both back in. Without the ROM,
those dots mean nothing, the same way a patch file does.

**Checks before a mod is made** (`tamakit/mod.py`, `make`):
- no picture in the project may hold the ROM's own art: its 8 x 8 drawings at any column, or its 16 x 8 character
  halves at any column, mirrored too, in 8-row bands;
- no list of numbers may hold six or more words in a row from the ROM.

If either check finds something, the mod is refused, with where it was found. All 56 shipped projects pass.

## Opening one

In **Open**, press **Open a mod file (.tkmod)…**. A card shows the title, author, description and the changed poses
(drawn from your ROM). Choose **Open this mod** to load it as your project; Undo brings back the one you had. If your
computer lacks the ROM it needs, the card says which one.

## Confirmed / not confirmed

- Confirmed here: a mod with an edited pose and four egg pictures round-trips to the identical project and builds
  (tests/test_mod.py, tests/ui/mod_flow.js).
- A picture with a stock pose pasted in is refused.
- Not checked: hand-edited mod files beyond the format check. A broken one fails like any bad project, at build time.
