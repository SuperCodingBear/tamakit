# Projects and compilation

Save an editable project with **Save**. Keep it private. A project needs its matching original when reopened. For a shareable file, use [Workshop or preset references](MODS.md).

P1 and P2 use `tamakit-project/1`. A project names its base in `inputs.base`, chooses a target and supplies an ordered list of modules. The three public base IDs are `P1J`, `P1-EN-retail` and `P2J`. The 12 KiB layout holds 6,144 words. The larger emulator target holds 8,192. A module's parameters override its defaults. Missing dependencies, unknown modules and overlapping allocations can stop the build.

Digital Monster uses `tamakit-vintage-project/1`. Its inputs identify the original by SHA-256. Studio saves edits and reconstructs the survey and room calculation on open.

The following notes cover the [P1/P2 compiler](../TamaKit-Studio/TamaKit/tamakit/compiler.py).

## Modules (`tamakit/modules/*.py`)

A module is a subclass of `Module` with `title`, `description`, `families` / `bases` it supports, `params`
(defaults), `requires`, `exports` (labels other modules may branch to), `amends` (modules whose placed words it may
change), and `plan(b, params)`. Through the builder `b` a module can:

| Call | Effect |
|---|---|
| `b.expect(a, words)` | stop unless the ROM holds exactly these words (wrong base, or another module got there first) |
| `b.write(a, words, why, expect=...)` | patch words now (ints), or program lines resolved after linking (`JPFAR` / `CALLFAR` = PSET + JP/CALL) |
| `b.write_later(a, n, fn, why, expect=...)` | claim n words now; `fn(labels)` gives their values after linking |
| `b.release(lo, hi, why)` | give words back as free space (filled with NOP7) |
| `b.block(name, program, bank=, within=, at=)` | code or data to be placed; labels are local unless exported |
| `b.place_now(program, lo, hi, why)` | place a small block immediately (when other code needs its address while being generated) |
| `b.hold(lo, hi, for_module, why)` | keep free words for a later module; unused ones are free again at the end |
| `b.ram(nibbles, why)` | record RAM use; two modules claiming one nibble is an error |
| `b.after_link(fn)`, `b.label(name)`, `b.shared` | work with final addresses; pass facts (layouts) to later modules |

## Ledger and safety rules

Every ROM word is `stock`, `free`, `held` (for one module) or `owned` (by one module). The compiler refuses a build
when two modules write the same word (unless the second lists the first in `amends` and checks the old value),
when a patch's expected words are not there, when a block would run off its end, when a locked chunk overlaps used
words, when code cannot be placed, or when a changed word is not accounted for.

## Allocator

Free space = the base's unused NOP7 runs (`tamakit/data/free_space.json`, from the research models), words modules
release, and everything above the base in 16 KB builds. A block must sit in one page; a branch to another page
costs a PSET word. Blocks are placed most-constrained and largest first, each in the run it fits most tightly;
sizes use exact pages where known and a guess elsewhere, and the plan is only accepted once the final pages confirm
every run fits (otherwise it repeats with the new pages, then tries other orders). Pages of fixed-address and
locked blocks are known exactly (a branch to them costs no guess).

Two things keep the page-change words down (both only for blocks the allocator places; locked and fixed-address
blocks keep one PSET per branch, so their layout never changes):
- **Cheapest spot first:** a block goes where it costs the fewest words (next to what it calls), and the tightest
  fit only breaks ties.
- **Refinement:** once a plan checks out, single blocks are moved, or two swapped, whenever that lowers the total
  with every page known and every run still holding its blocks. Deterministic; never adds a word.
- **Shared far stubs:** when a block ends with a jump or a return and branches to one target on another page 3 or
  more times, those branches go to one `PSET page; JP target` stub after the block's end (2 words instead of one
  PSET each). A CALL through the stub still returns after the CALL. The allocator counts this the same way the
  linker does (`link.far_plan`).
