# tamakit developer guide

> The public TamaKit loads Bandai's own dumps only: Japanese P1, Japanese P2 and the retail English P1 (docs/EDITIONS.md). Other ROM ids below are code layouts the kit knows.

How the kit is put together, how to add to it, and how it is tested. ROM facts (memory map, routines, tables)
are in docs/ROM_NOTES.md and `tamakit/data/`.

## Architecture

    project.json ──► Compiler ──► modules' plan(b, params) ──► ledger + allocator + linker ──► ROM words
                                                                                     │
                     report / patch / diagnostics ◄── validate.static ◄──────────────┤
                                                      checks.run_all (emulator) ◄────┘

| Part | File | Role |
| --- | --- | --- |
| Base registry | `tamakit/bases.py` | identifies a ROM by hash; family (P1 / P2), size, whether it fits 12 KB |
| Instruction set | `tamakit/isa.py` | E0C6200 assembler / disassembler, checked against tamalib's opcode table |
| Compiler | `tamakit/compiler.py` | loads the project, runs modules in order, places blocks, links, writes outputs |
| Ledger | `tamakit/ledger.py` | the state and owner of every ROM word (stock, free, written by which module) |
| Allocator / linker | `tamakit/alloc.py`, `tamakit/link.py` | places relocatable blocks into free runs; resolves labels |
| Validator | `tamakit/validate.py` | static checks: bank rules, calls across banks, JPBA tables, dead code, overlaps |
| Run checks | `tamakit/checks.py` | plays the ROM in the emulator: hatch, care, every game to its end, payouts |
| Emulator wrapper | `tamakit/emu.py` | scripted presses, RAM / frame / sound capture, pokes, PC logs |
| Data | `tamakit/tables.py`, `sprites.py`, `rules.py`, `sound.py`, `menus.py`, `minigame*.py` | codecs and compilers for each kind of content |
| App | `tamakit/gui/` | local HTTP server + one-page front end (docs/GUI.md) |
| Legacy program text | `legacy/` via `tamakit/modules/_legacy.py` | the instruction lists that shipped ROMs were built from, reused rather than retyped |

### Rules the compiler enforces

- A module may only write words that are free, or that it `expect`s to hold given stock values.
- Banked code: bank-1 code never CALLs bank 0; it enters with `PUSHF; DI; PSET; JP` and leaves by `JP` to a
  `POPF; RET` door in bank 0. The validator flags violations.
- `real12` builds refuse any word above 0x17FF; `emulator16` builds report "EMULATOR ONLY".
- Placement is deterministic (a fixed search order and a placement lock per project), so a project builds to
  the same bytes every time; `tools/build_all.py` compares every product with `goldens/manifest.json`.

## Writing a module

Create `tamakit/modules/<id>.py`:

    from . import Module

    class MyFix(Module):
        title = 'My fix'
        description = 'What it changes, in one sentence.'
        families = ('P1',)            # optional: bases = ('P1-EN',) for specific bases only
        params = {'speed': 2}         # defaults; the project may override
        requires = ()                 # module ids that must come earlier in the project

        def plan(self, b, p):
            # ADDR / STOCK / NEW are illustrative: take real ones from docs/ROM_NOTES.md and check them per base
            b.expect(ADDR, [STOCK], 'the stock instruction we change')     # refuses if this base differs
            b.write(ADDR, [NEW | p['speed']], 'what the change does', kind='code')
            b.block('MyHook', [('label', 'h'), ('LDI', 'A', 3), ('RET',)], bank=0)   # placed by the allocator

Builder API (`b`): `input()`, `read(a, n)`, `expect(a, words, what)`, `write(a, words, why, expect=, kind=)`,
`write_later(...)` (after linking, with final addresses), `release(lo, hi, why)` (mark stock words free),
`block(name, prog, bank=, within=, at=)`, `place_now(prog, lo, hi, why)`, `hold(...)`, `export(name)`,
`label(name)`, `after_link(fn)`, `ram(nibs, why, shared=)`, `note(text)`; `b.family`, `b.base_id`, `b.shared`
(values passed between modules, e.g. `p2_layout`, `jingles`). Raise `ValueError` with a sentence the user can act
on; the compiler shows it as the refusal.

Then add example parameters to `example_params` in `tests/test_matrix.py` if the module needs any, and a run
check in `tamakit/checks.py` (`MODULE_CHECKS`) if it changes behaviour the generic play check would not notice.

## Emulators

- `build/emu/tamacov` (`emu/`): tamalib plus test instrumentation only (coverage, RAM snapshots, pokes, PC
  logs, buzzer log). `emu/cpu.c` differs from upstream by 13 instrumentation lines.
- `build/emu/tamaref` (`tools/tamatool_ref/`): the pristine tamalib commit TamaTool pins (daff022), loaded the way
  TamaTool's `program_load` reads a ROM file, with the same press-script format. It never touches emulated memory.
- `make -C emu` builds both. `tests/test_tamatool.py` runs every stock, product and demo ROM in both for 10
  minutes of scripted and seeded-random presses and requires identical screens at 4 frames a second.

## Tests

`python3 tests/quick.py` is the quick check, about 1.5 minutes on two cores: compiler, placement, validator, rules, evolution room, the app, the try-these projects built and played, egg pictures, goldens and the ROM content audit. Run it after every change.

`python3 tests/run_all.py` runs everything (about two hours on two cores; run it before a release):

| Test | What it proves |
| --- | --- |
| `tools/build_all.py` | every product rebuilds byte-identical to its golden |
| `tests/scenarios.py` | baseline gameplay on every base and product (hatch, care, evolution, death) |
| `test_isa.py`, `test_compiler.py`, `test_validator.py` | instruction set, compiler safety, validator catches broken builds |
| `test_tables.py`, `test_table_edits.py`, `test_sprites.py`, `test_rules.py` | data codecs, edits verified in the emulator |
| `test_minigames.py`, `test_menus.py`, `test_sound.py` | the languages behave like the hand-written originals |
| `test_gui.py` (+ `tests/ui/`) | the app's API and the beginner flow in headless Chrome |
| `test_matrix.py` | every module on every base: builds and passes, or is refused with a reason (no crashes) |
| `test_tamatool.py` | the kit's emulator and TamaTool's core agree frame by frame |

Device testing remains the final word for anything visual or timing-sensitive; record device reports in
.

## Legacy program text

`legacy/` holds the scripts that produced the shipped ROMs. Modules import them through `_legacy.get(name)` (which
swaps in `legacy/dis.py` only while importing, since it shadows Python's `dis`). Per-base constants that differ
from the P1-EN layout are given in `_legacy.py` (`P2_CG`, `P1J_CG`). Moving this text into the package is
deferred .

## Privacy

The kit ships no ROMs. Reports and diagnostics carry hashes, settings and messages, never ROM contents.
