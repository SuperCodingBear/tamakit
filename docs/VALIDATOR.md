# Validator and diagnostics (M3)

Every `python3 -m tamakit build` runs the **static checks**; a build with errors writes only its diagnostics
(no ROM) unless `--force` is given. `python3 -m tamakit check PROJECT.json` also plays the build in the emulator
(**run checks**). Both write `NAME.diagnostics.json`: rule ids, addresses, module names and plain-language
messages, with no ROM content, so it can be shared when asking for help.

## Static checks

They use the compiler's ledger, which knows for every word whether it is stock, free, or written by a module, and
whether that module wrote code or data. Stock words use the base's classification from its research model.

| Rule | Severity | Meaning |
|---|---|---|
| E-INSTR | error | module code contains one of the 62 words that are not instructions |
| E-EMPTY | error | a branch lands in empty space (also stock code still branching into words a module released) |
| E-OUTSIDE | error | a branch leaves the ROM |
| E-DATA | error | a branch lands on module data that is not a picture or table (LBPX / RETD) |
| E-RUNOFF | error | module code carries on past its last word into empty space |
| E-BANK0CALL | error | bank-1 module code branches into bank 0 other than through the POP F; RET stub (the return would land in the wrong bank) |
| E-BANK1ENTRY | error | bank-0 code enters bank-1 module code without PUSH F; DI just before |
| W-MIDBLOCK | warning | a branch lands inside another placed block, not on one of its labels |
| W-DEADCODE | warning | module code branches to stock code the original never runs |
| W-CALZ1 | warning | CALZ in bank-1 code (it reaches bank-1 page 0, not the bank-0 helpers) |
| I-UNCHECKED | note | words written as a mix of code and data (none in the current projects) |

A module can acknowledge one finding at one address with a reason (`acknowledge = {(rule, address): reason}`); it
is then reported as a note. The only one today: GUESS on P2 calls P1's round routine at 0x0900, which the P2 ROM
still contains but never uses itself.

Not checked statically: computed jumps (JPBA) and RAM use beyond the declared nibbles. The run checks cover the
computed jumps that the play session reaches.

## Run checks

| Rule | Meaning |
|---|---|
| R-EXEC-EMPTY | while playing, the CPU executed a word that is empty space in this build |
| R-OUTSIDE | the program counter left the ROM, or the emulator stopped early |
| R-HANG | no screen update (PresentFrame) for over 30 s: stuck in a loop (stock ROMs never exceed about 7 s) |
| R-BADSTATE | character or state value out of range (a module may raise the limit with `max_state`) |
| R-GAME | (game_menu) a game picked from the menu and played with B did not reach its end / did not play 5 rounds |
| R-SLOTS | (slots) forced reel results did not pay out as designed, on each egg |
| R-HOOK | (poop_sickness) the meal hook was not reached, or the meal stopped counting |

The play session: boot, hatch, a meal and a snack, the game icon, lights off and on, medicine, the toilet, status
and discipline, on every egg of the build. `--quick` runs only the play session.

## Calibration and tests

- No findings on any of the 7 unchanged bases, even with stock-to-stock branches checked; an unchanged base plays clean.
- No errors or warnings on any project (both all-in-ones, locked and auto-placed; all 7 Sleep Z fixes).
- `tests/test_validator.py`: 9 deliberately broken builds (one per rule), each rejected with its rule and message,
  plus 2 run-time failures the static checks cannot see (a computed jump into empty space, an endless loop).
- The emulator's older guard messages (`BADGFX`, `TRAP` on any NOP7) are not used: they assumed stock addresses and
  raised false alarms on two-egg builds. The run checks compare execution with the build's own ledger instead.
