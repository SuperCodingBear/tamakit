# Other pets on the same chip family (first step)

**Where:** Open → **Other pets (first step)…**
**Code:** `tamakit/otherpets.py`. Tests: `tests/test_pets.py`, `tests/ui/pets_flow.js`.
The kit ships no dumps. Put your own 16,384-byte dump in the roms folder.

What you can do today:
- play a dump;
- redraw the pictures it shows on screen (same size, dot by dot);
- download the patched copy and its patch log.

What you can't do yet: evolutions, games and secrets. Those need a map of each pet's code, and the kit has none yet.
Every build is for emulators: the toys run from a mask ROM that can't be rewritten.

## The dumps looked at

All seven are 8,192 twelve-bit words, compared with the P1/P2's 6,144, and the kit's emulator runs each one.

| Kit id | What it is | How sure | Picture-shaped runs | Seen on screen (10 min) |
|---|---|---|---|---|
| UMINO | Tamagotchi Umino (ocean) | Confirmed: opens on an ocean scene | 235 | 19 |
| MOTHRA | Mothra Tamagotchi (file "ROM2") | Very likely (below) | 149 | 16 |
| ANGEL | Angel Tamagotchi | Confirmed: winged egg and gravestone opening | 233 | 13 |
| TAMAOTCH | file "Tamaotch" | Name from the file only; opens on a three-icon screen | 85 | 26 |
| DIGI-V1 / V2 / V3 | Digital Monster Ver. 1 / 2 / 3 | Confirmed (earlier work) | 150 / 148 / 133 | 13 / 13 / 12 |

**ROM2 is very likely Mothra, not Morino.** The evidence:
- **Opening:** two small figures dance in on either side of a patterned egg; the egg cracks and a larva hatches and
  crawls. This matches the Mothra Tamagotchi (the twin fairies and Mothra's egg).
- **Meters:** the earlier label work on this dump found a "justice" (seigi) meter.
- **Code:** Morino and Umino are sister releases, yet ROM2 shares no runs of 8 words with Umino. For comparison,
  Digimon V1-V3 share 33-48% with each other, and P1/P2 share 62%.

This rests on what the dump does and how its code compares; no label inside the dump names the pet.

Code overlap (share of 8-word runs) is ≤ 2% between any of these and the P1/P2, so none of the P1/P2 maps carry over.

## What counts as a picture

A **picture-shaped run** is 3 or more LBPX words (`0x9xx`, one 8-dot column each) followed by a RETD (`0x1xx`, the
last column). P1/P2 tiles have the same shape.

The shape alone is a **hypothesis**:
- LBPX only stores a byte, so a run can also be a data table.
- Confirmed in Umino: run 0x113D is executed, but editing it changes how the pet walks (from second 490 of the
  check run), not what is drawn.

So executing a run proves nothing. A run counts as **on screen** only when:
- its exact dots (6 or more) appear in an 8-row band of some screen during a 10-minute run;
- the run starts the egg and then presses A, C, B, B every 30 s from 150 s;
- matching may be mirrored or turned 180°, because the Digimon screens are upside down.

## Redrawing and the check

**An edit:**
- changes only the low byte (the dots) of the run's words; opcodes are kept and the width is fixed;
- is refused unless it starts at a found picture;
- is logged as `word XXXX byte YYYY: old -> new`, with the base's and the result's SHA-256.

**After building**, the original and the edited copy run side by side with the same presses. An edit is reported as
working only when its **new** picture appears on an edited screen that differs from the original's. Otherwise the app
says it was not seen, and that it is not confirmed.

**Confirmed in tests:**
- Umino 0x1600 (16 columns, the lower half of the opening creature), mirrored: shown at 9 s;
- Mothra 0x1D88 (14 columns), mirrored: shown at 2 s.

## Next steps (not done)

- Map each pet's character table, so its pictures can be named and edited as whole characters.
- Map each pet's text.
- After that, its evolution and care tables, the way the P1/P2 maps were built (docs/ROM_NOTES.md).
