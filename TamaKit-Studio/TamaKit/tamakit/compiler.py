"""Compiler: project + base ROM(s) -> output ROM, placement report and hash-checked patch.

A build runs in four phases:
  1. plan     every module, in project order, declares its footprint through a Builder: patches of stock words
              (each checked against the words it expects to replace), words it releases, code/data blocks to place,
              RAM nibbles it uses, and callbacks to run after linking
  2. place    blocks go to the chunks named in the project's placement lock, or the allocator puts them in free
              space (first fit, largest first, one page per block, inside the module's bank / range constraints)
  3. link     all blocks are linked together (cross-page branches get a PSET); labels are module-local unless the
              module exports them
  4. finish   deferred writes (hooks that jump to placed code) and after-link callbacks run with the final labels
Every word written is recorded in the ledger, so two modules can never silently overwrite each other.
"""
import hashlib, json, os, importlib, pkgutil
import threading

_BUILD_LOCK = threading.RLock()
from . import isa, bases
from .ledger import Ledger, Conflict, EMPTY
from .link import link, LinkError, BR
from .alloc import allocate, AllocError

TARGETS = {'real12': bases.WORDS_HW, 'emulator16': bases.WORDS_EMU}
FAR = {'JPFAR': 0x000, 'CALLFAR': 0x400}        # 2-word pseudo ops: PSET page; JP/CALL low
FORMAT = 'tamakit-project/1'


class BuildError(Exception):
    pass


def _data(name):
    return json.load(open(os.path.join(os.path.dirname(__file__), 'data', name)))


class Sealed:
    """n stock words known only by a SHA-256 prefix: lets a module check a hook site without the kit carrying the
    ROM's words. Sealed(n, 'hex16')"""
    def __init__(self, n, digest): self.n, self.digest = n, digest
    def of(self, words): return len(words) == self.n and hashlib.sha256(bytes(b for w in words for b in (w >> 8, w & 0xFF))).hexdigest()[:len(self.digest)] == self.digest
    def __len__(self): return self.n


def free_space(base_id):
    return [(int(a, 16), int(b, 16)) for a, b in _data('free_space.json')[base_id]]


def prog_size(prog):
    return sum(2 if ln[0] in FAR else 1 for ln in prog if ln[0] != 'label')


DATA_OPS = ('LBPX', 'RETD')


def prog_kind(prog):
    """'data' for pure LBPX / RETD pictures and tables, else 'code'"""
    ops = [ln[0] for ln in prog if ln[0] != 'label']
    return 'data' if ops and all(o in DATA_OPS for o in ops) else 'code'


def ends_closed(prog):
    """a block must not fall off its end into whatever follows it"""
    last = [ln for ln in prog if ln[0] != 'label'][-1:]
    return bool(last) and (last[0][0] in ('JP', 'JPFAR', 'RET', 'RETS', 'RETD', 'JPBA', 'WORD', 'LBPX', 'NOP7')
                           or last[0][0] == 'JP')


# Bound the extra search even when space is exhausted. Seed zero is the
# normal allocator, including its full retry budget.
EXPORT_SEEDS = (1, 2, 3, 4, 5, 6)


class Block:
    def __init__(self, module, name, prog, bank, within, at):
        self.module, self.name, self.prog = module, name, prog
        self.bank, self.within, self.at = bank, within, at
        self.key = f'{module}/{name}'

    def estimate(self):
        """upper bound on the linked size: every branch out of the block may need a PSET"""
        own = {ln[1] for ln in self.prog if ln[0] == 'label'}
        far = sum(1 for ln in self.prog if ln[0] in BR and (isinstance(ln[1], str) and ln[1] not in own or isinstance(ln[1], int) and ln[1] > 0xFF))
        return prog_size(self.prog) + far

    def bounds(self, size):
        lo, hi = 0, size - 1
        if self.bank == 0: hi = min(hi, 0x0FFF)
        if self.bank == 1: lo = max(lo, 0x1000)
        if self.within: lo, hi = max(lo, self.within[0]), min(hi, self.within[1])
        return lo, hi


class Builder:
    """What a module sees while it plans. All addresses are ROM word addresses."""

    def __init__(self, c, module_id, params, amends=()):
        self.c, self.id, self.params, self.amends = c, module_id, params, tuple(amends)
        self.family = c.base_info['family']; self.base_id = c.base_info['id']; self.layout = c.layout
        self.shared = c.shared                 # facts modules pass on to later modules (layouts, addresses)

    # -- reading
    @property
    def out(self): return self.c.out

    def input(self, name='base'):
        if name not in self.c.inputs: raise BuildError(f'{self.id}: the project has no input called {name!r}')
        return self.c.inputs[name]

    def read(self, a, n=1): return self.c.out[a:a + n]

    def expect(self, a, words, what=''):
        if isinstance(words, Sealed):                        # the stock words by hash only (no ROM content in the kit)
            got = self.c.out[a:a + words.n]
            if words.of(got): return
            raise BuildError(f'{self.id}: {what or "code"} at 0x{a:04X} is not what this module expects (its {words.n} words do not match). '
                             f'The base ROM may be a different version, or another module changed it first.')
        got = self.c.out[a:a + len(words)]
        if got != list(words):
            raise BuildError(f'{self.id}: {what or "code"} mismatch at 0x{a:04X}. Check the base and module order.')

    def write(self, a, words, why, expect=None, kind=None):
        """write words now (ints), or program lines / a callable of the final labels after linking.
        Words placed by a module listed in this module's `amends` may be overwritten (give `expect`).
        kind: 'code' / 'data' / 'mixed' for the validator; default: program lines -> their kind, words patched over
        stock code -> code, other words -> data."""
        if expect is not None: self.expect(a, expect, why)
        if callable(words):
            n = None; fn = words
        elif words and not isinstance(words[0], int):
            n = prog_size(words); prog = words; fn = None
        else:
            for i, w in enumerate(words):
                k = kind or ('code' if self.c.base_class(a + i) in 'CJu' else 'data')
                self.c.ledger.claim(a + i, self.id, why, self.amends, k); self.c.out[a + i] = w & 0xFFF
            self.c.patches.append((self.id, a, len(words), why)); return
        if fn is not None:
            raise BuildError(f'{self.id}: give the size with write_later(addr, n, fn, why)')
        for i in range(n): self.c.ledger.claim(a + i, self.id, why, self.amends, kind or prog_kind(prog))
        self.c.deferred.append((self.id, a, n, prog, why)); self.c.patches.append((self.id, a, n, why))

    def write_later(self, a, n, fn, why, expect=None, kind='code'):
        """claim n words now; fn(labels) returns their values after linking (code unless kind says otherwise)"""
        if expect is not None: self.expect(a, expect, why)
        for i in range(n): self.c.ledger.claim(a + i, self.id, why, self.amends, kind)
        self.c.deferred.append((self.id, a, n, fn, why)); self.c.patches.append((self.id, a, n, why))

    def release(self, lo, hi, why, moved=False):
        for a in range(lo, hi + 1):
            self.c.ledger.release(a, self.id, why, moved); self.c.out[a] = EMPTY
        self.c.releases.append((self.id, lo, hi, why))

    def block(self, name, prog, bank=None, within=None, at=None):
        """a piece of code or data to place; labels are local to the module unless exported"""
        from . import rules as RU
        if self.c.game_end and self.id in RU.GAME_MODULES:      # games end through the game_played hook
            new = [('CALL', 'GameEnd') if tuple(ins) == ('CALL', 0x0F00) else ins for ins in prog]
            self.c.game_end_swaps[self.id] = self.c.game_end_swaps.get(self.id, 0) + sum(1 for x, y in zip(prog, new) if x is not y)
            prog = new
        if not ends_closed(prog) and at is None:
            raise BuildError(f'{self.id}/{name}: the block must end with JP, RET, RETD or JPBA (it would run into the next block)')
        self.c.blocks.append(Block(self.id, name, prog, bank, within, at))

    def hold(self, lo, hi, for_module, why):
        """reserve free words for a later module (only it may fill them); unfilled words are free again at the end"""
        for a in range(lo, hi + 1): self.c.ledger.hold(a, self.id, for_module, why)

    def place_now(self, prog, lo, hi, why):
        """place a small one-page program at the first free run in lo..hi immediately; returns (address, labels).
        For code whose address other code needs while it is being generated."""
        n = sum(1 for ln in prog if ln[0] != 'label')
        for s, e in self.c.ledger.free_runs(lo, hi):
            if e - s + 1 >= n: break
        else: raise BuildError(f'{self.id}: {why}: no free run of {n} words in 0x{lo:04X}-0x{hi:04X}')
        words, labels, _ = isa.assemble(prog, s)
        self.write(s, words, why, kind=prog_kind(prog))
        return s, labels

    def export(self, name):
        """make a label decided while planning visible to other modules"""
        if name in self.c.exports and self.c.exports[name] != self.id: raise BuildError(f'label {name} is exported by both {self.c.exports[name]} and {self.id}')
        self.c.exports[name] = self.id

    def after_link(self, fn):
        self.c.callbacks.append((self.id, fn))

    def ram(self, nibs, why, shared=False):
        for n in ([nibs] if isinstance(nibs, int) else nibs): self.c.ledger.claim_ram(n, self.id, why, shared)

    def note(self, text):
        self.c.notes.append((self.id, text))

    def label(self, name):
        if self.c.labels is None: raise BuildError(f'{self.id}: labels are only known after linking (use after_link)')
        return self.c.labels[self._ns(name)] if self._ns(name) in self.c.labels else self.c.labels[name]

    def _ns(self, name): return f'{self.id}.{name}'


class Compiler:
    def __init__(self, project, roms_dir, project_dir='.'):
        self.p = project; self.project_dir = project_dir
        if project.get('format') != FORMAT: raise BuildError(f'not a {FORMAT} file (format = {project.get("format")!r})')
        self.target = project.get('target', 'real12')
        if self.target not in TARGETS: raise BuildError(f'unknown target {self.target!r}; use one of {", ".join(TARGETS)}')
        self.size = TARGETS[self.target]
        self.inputs, self.input_info = {}, {}
        found = _scan_roms(roms_dir)
        from . import editions as ED
        for name, base_id in project['inputs'].items():
            if base_id in found: self.inputs[name], self.input_info[name] = found[base_id]; continue
            try: self.inputs[name], self.input_info[name] = ED.resolve(base_id, found)       # rebuilt or composed (M13)
            except ED.EditionError as e:
                if 'is not a ROM id' in str(e):
                    raise BuildError(f'input {name!r}: no {base_id} ROM in {roms_dir} (identified by SHA-256), and it is not an edition / language such as "P2-B/ja"') from None
                raise BuildError(f'input {name!r}: {base_id}: {e}') from None
        if 'base' not in self.inputs: raise BuildError('the project needs an input called "base"')
        from .provenance import Trace
        self.trace = Trace(self.inputs)
        self.inputs = self.trace.inputs
        self.base_info = self.input_info['base']
        b = self.inputs['base']
        self.out = list(b) + [EMPTY] * (self.size - len(b))
        self.layout = self.base_info.get('layout') or self.base_info['id']     # composed bases: the ROM whose code they share
        fs = free_space(self.layout)
        if self.layout != self.base_info['id']:                                 # keep only what is still free in this image
            fs = [(lo, hi) for lo, hi in fs if all(b[a] == 0xFFF for a in range(lo, hi + 1))]
        self.ledger = Ledger(self.size, len(b), fs)
        self.word_class = _data('word_class.json')[self.layout]
        self.blocks, self.deferred, self.callbacks, self.patches, self.releases, self.notes = [], [], [], [], [], []
        self.labels = None; self.listing = []; self.exports = {}; self.shared = {}
        from . import rules as _RU; self.game_end = _RU.game_end_wanted(project); self.game_end_swaps = {}

    def base_class(self, a):
        """class letter of word a in the base ROM (C J D d G F u), '-' above the base"""
        return self.word_class[a] if a < len(self.word_class) else '-'

    # ---------------------------------------------------------------- phases
    def build(self):
        # Some legacy generators use module globals during planning and linking.
        with _BUILD_LOCK:
            return self._build_locked()

    def _build_locked(self):
        from . import modules as M
        for entry in self.p['modules']:     # RAM a module must have whatever the order (ram_first), claimed before any plan,
            mod = M.get(entry['use'])        # so modules that pick spare RAM (rules, scenes, minigames) leave it alone
            for a, why in getattr(mod, 'ram_first', ()): self.ledger.claim_ram(a, entry['use'], why)
        for entry in self.p['modules']:
            mid = entry['use']; mod = M.get(mid)
            fam = self.base_info['family']
            if mod.families and fam not in mod.families: raise BuildError(f'{mid}: works on {"/".join(mod.families)} ROMs, not {fam}')
            if mod.bases and self.base_info['id'] not in mod.bases and self.layout not in mod.bases: raise BuildError(f'{mid}: works on {", ".join(mod.bases)} only, not {self.base_info["id"]}')
            params = dict(mod.params); params.update(entry.get('params', {}))
            unknown = set(entry.get('params', {})) - set(mod.params)
            if unknown: raise BuildError(f'{mid}: unknown parameter(s) {", ".join(sorted(unknown))}')
            for r in mod.requires:
                if r not in [e['use'] for e in self.p['modules']]: raise BuildError(f'{mid} needs module {r} in the project')
            for x in mod.exports:
                if x in self.exports and self.exports[x] != mid: raise BuildError(f'label {x} is exported by both {self.exports[x]} and {mid}')
                self.exports[x] = mid
            try: mod.plan(Builder(self, mid, params, mod.amends), params)
            except Conflict as e: raise BuildError(str(e)) from None
            except (ValueError, KeyError, TypeError) as e: raise BuildError(f'{mid}: {e}' if not str(e).startswith(mid) else str(e)) from None
        if self.game_end:                   # every game must end through GameEnd (the games-played hook): the rule for all games
            from . import rules as _RU
            lost = [m for m in [e['use'] for e in self.p['modules']] if m in _RU.GAME_MODULES and not self.game_end_swaps.get(m)]
            if lost: raise BuildError(f'{lost[0]}: this game does not end through GameEnd (CALL 0x0F00 at its end), so games played could not be counted')
        self._place_and_link()
        self._finish()
        self.origin = self.trace.seal(self.out,self.ledger.owner)
        return self

    def _namespace(self):
        """rename each module's labels to module.label (exports keep their name)"""
        defined = {}
        for b in self.blocks:
            for ln in b.prog:
                if ln[0] == 'label': defined.setdefault(b.module, set()).add(ln[1])
        def ren(mod, x):
            if isinstance(x, str) and x in defined.get(mod, ()) and self.exports.get(x) != mod: return f'{mod}.{x}'
            return x
        for b in self.blocks:
            b.prog = [(ln[0], ren(b.module, ln[1])) if ln[0] == 'label' else
                      ((ln[0], ren(b.module, ln[1])) + tuple(ln[2:]) if ln[0] in BR or ln[0] in FAR else ln) for ln in b.prog]
        self._ren = ren

    def _trim_game_helpers(self):
        # These three routines terminate before the next entry. Other helpers
        # have fall-through paths (MGIntro -> MGWipe) and must stay together.
        common = next((b for b in self.blocks if b.key in ('minigame/MG_common','fish_stack/MG_common')), None)
        if common is None:
            return 0
        refs = {ln[1] for b in self.blocks if b is not common for ln in b.prog
                if ln[0] in BR or ln[0] in FAR}
        if 'MGRnd' in refs:
            refs.add('MGSeed')
        removed = 0
        for name, end in [('MGScore','MGRnd'), ('MGRnd','MGSeed'), ('MGSeed','MGIntro')]:
            start = common.prog.index(('label', name))
            stop = common.prog.index(('label', end))
            body = common.prog[start:stop]
            if any(ln[0] == 'label' and ln[1] in refs for ln in body):
                continue
            removed += prog_size(body)
            del common.prog[start:stop]
        return removed

    def _place_and_link(self):
        self._namespace()
        trimmed = self._trim_game_helpers() if self.p.get('compact_games') else 0
        lock = self.p.get('placement', {}).get('chunks', {})
        chunks, order = {}, []
        locked = {}
        for ch, spec in lock.items():
            lo, hi = (int(x, 16) for x in spec['range'])
            chunks[ch] = (lo, hi)
            for k in spec['blocks']: locked[k] = ch
            order += [(ch, k) for k in spec['blocks']]
        byk = {b.key: b for b in self.blocks}
        missing = [k for k in locked if k not in byk]
        if missing: raise BuildError(f'placement lock names blocks no module makes: {", ".join(missing)}')
        for ch, (lo, hi) in chunks.items():
            for a in range(lo, hi + 1):
                if self.ledger.state[a] != 'free': raise BuildError(f'placement chunk {ch} (0x{lo:04X}-0x{hi:04X}) overlaps used word 0x{a:04X} ({self.ledger.owner[a] or self.ledger.state[a]})')
            for k in (k for c2, k in order if c2 == ch):
                b = byk[k]; blo, bhi = b.bounds(self.size)
                if not (blo <= lo and hi <= bhi): raise BuildError(f'{k}: locked to chunk {ch} outside its allowed range 0x{blo:04X}-0x{bhi:04X}')
            for a in range(lo, hi + 1): self.ledger.state[a] = 'placing'
        # fixed-address blocks
        for b in self.blocks:
            if b.at is not None and b.key not in locked:
                n = b.estimate(); ch = 'at:' + b.key
                for a in range(b.at, b.at + n):
                    if self.ledger.state[a] not in ('free',): raise BuildError(f'{b.key}: fixed address 0x{b.at:04X} overlaps used word 0x{a:04X}')
                    self.ledger.state[a] = 'placing'
                chunks[ch] = (b.at, b.at + n - 1); order.append((ch, b.key))
        # allocator for the rest
        rest = [b for b in self.blocks if b.key not in locked and b.at is None]
        runs = self.ledger.free_runs(0, self.size - 1)
        known = {ln[1]: chunks[ch][0] >> 8 for ch, k in order for ln in byk[k].prog if ln[0] == 'label'}

        # Legacy locks predate shared stubs. Only opt in for chunks whose
        # saved placement explicitly requests the original linking policy.
        shared = {ch for ch, spec in lock.items() if spec.get('shared_stubs') is True}

        def candidate(plan):
            layout, sequence, auto = dict(chunks), list(order), {}
            for ch, (span, blocks) in sorted(plan.items()):
                layout[ch] = span
                for b in blocks:
                    sequence.append((ch, b.key))
                    auto[b.key] = ch
            programs = [(ch, [('label', '@' + k)] + byk[k].prog) for ch, k in sequence]
            result = link(layout, programs, stubs_for=shared | set(auto.values()))
            words, _, _, used = result
            # Count static bank selects, not runtime cycles. Prefer a long
            # free run when both word count and bank selects are tied.
            switches = sum((w & 0xFE0) == 0xE40 and (w & 16) != (a >> 8 & 16)
                           for a, w in words.items())
            largest = max((hi - lo + 1 - used.get(f'auto@{lo:04X}', 0) for lo, hi in runs), default=0)
            return (sum(used.values()), switches, -largest), layout, sequence, auto, result

        try:
            plan = allocate(rest, runs, self.size, known=known) if rest else {}
        except AllocError as e:
            err = BuildError(f'placement: {e}'); err.info = dict(e.info, kind='placement'); raise err from None
        try:
            best = candidate(plan)
        except LinkError as e:
            import re
            m = re.search(r"unknown label '(\w+)'", str(e)); hint = ''
            if m and m.group(1) in ('Slots', 'HL', 'Card'):     # the game menu "as shipped" jumps to the shipped games
                need = {'Slots': 'slots', 'HL': 'cards_hilo', 'Card': 'cards_hilo' if self.base_info['family'] == 'P1' else 'cards_p2'}[m.group(1)]
                hint = (f' - game_menu with games "as shipped" needs the {need} module after it; add it, '
                        'or give game_menu a "games" list of the games this project has')
            raise BuildError(f'link: {e}{hint}') from None
        first = best[0]
        seen = {tuple(sorted(best[3].items()))}
        mode = self.p.get("packing_mode")
        standard = best
        if len(rest) > 1:
            # The deeper search retains all ordinary candidates, then tries
            # additional deterministic orders, with and without local swaps.
            extended=mode in ('deep','balanced')
            trials=[(seed,True) for seed in EXPORT_SEEDS]
            if extended:
                trials.extend((seed,refine) for seed in range(1,25) for refine in (True,False)
                              if not refine or seed not in EXPORT_SEEDS)
            for idx,(seed,refine) in enumerate(trials):
                try:
                    alt = allocate(rest, runs, self.size, known=known, tries=1, first_seed=seed, refine=refine)
                    signature = tuple(sorted((b.key, ch) for ch, (_, bs) in alt.items() for b in bs))
                    if signature in seen:
                        continue
                    trial = candidate(alt)
                except (AllocError, LinkError):
                    continue
                seen.add(signature)
                if idx < len(EXPORT_SEEDS) and trial[0] < standard[0]:
                    standard = trial
                if idx >= len(EXPORT_SEEDS) and mode == "balanced" and trial[0][1] > standard[0][1]:
                    continue
                if trial[0] < best[0]:
                    best = trial
        rank, chunks, order, self.allocated, (words, labels, listing, used) = best
        self.shared_chunks = shared | set(self.allocated.values())
        self.packing = dict(layouts=len(seen), first_words=first[0], linked_words=rank[0],
                            saved_words=first[0] - rank[0], bank_selects=rank[1], largest_run=-rank[2])
        if mode in ('deep','balanced'):
            self.packing.update(search=mode, standard_words=standard[0][0], standard_selects=standard[0][1],
                                first_selects=first[1], first_largest=-first[2])
        if self.p.get('compact_games'):
            self.packing.update(unused_helper_words=trimmed,
                                shared_images=self.shared.get('shared_images',0),
                                logic_words_moved=self.shared.get('logic_moved',0),
                                shared_return_words=self.shared.get('return_words_saved', 0))
        owner = {}
        for ch, k in order: owner.setdefault(ch, []).append(byk[k])
        for ch, (lo, hi) in chunks.items():
            for a in range(lo, hi + 1):
                if self.ledger.state[a] == 'placing': self.ledger.state[a] = 'free'
        # claim the words each block actually uses (each block starts at its hidden '@module/name' label)
        self.placed = {}; self.block_at = {}
        for ch, (lo, hi) in chunks.items():
            mods = owner[ch]; end = lo + used[ch]
            starts = [labels['@' + b.key] for b in mods] + [end]
            for i, b in enumerate(mods):
                self.block_at[b.key] = (starts[i], starts[i + 1] - starts[i])
                k = prog_kind(b.prog)
                for x in range(starts[i], starts[i + 1]):
                    self.ledger.claim(x, b.module, f'block {b.name}', kind=k); self.out[x] = words[x]
            self.placed[ch] = dict(range=[lo, hi], used=used[ch], blocks=[b.key for b in mods])
        self.labels = labels; self.listing = listing

    def _finish(self):
        L = self.labels
        for mid, a, n, what, why in self.deferred:
            if callable(what): ws = list(what(_Labels(L, mid, self._ren)))
            else: ws = _assemble_fixed([(ln[0], self._ren(mid, ln[1])) + tuple(ln[2:]) if ln[0] in BR or ln[0] in FAR else ln for ln in what], a, L)
            if len(ws) != n: raise BuildError(f'{mid}: {why}: produced {len(ws)} words, declared {n}')
            for i, w in enumerate(ws): self.out[a + i] = w & 0xFFF
        for mid, fn in self.callbacks:
            from . import modules as M
            b = Builder(self, mid, {}, M.get(mid).amends); fn(b, _Labels(L, mid, self._ren))
        self.unheld = self.ledger.unhold_all()
        # every word that differs from the base must be accounted for by the ledger
        base = self.inputs['base'] + [EMPTY] * (self.size - len(self.inputs['base']))
        stray = [a for a in range(self.size) if self.out[a] != base[a] and self.ledger.state[a] not in ('owned', 'free')]
        if stray: raise BuildError(f'internal: {len(stray)} changed words not in the ledger, first 0x{stray[0]:04X}')

    # ---------------------------------------------------------------- outputs
    def rom_bytes(self):
        return bytes(b for w in self.out for b in (w >> 8, w & 0xFF))

    def report(self):
        base = self.inputs['base']
        led = self.ledger
        per = {}
        for a in range(self.size):
            if led.state[a] == 'owned': per.setdefault(led.owner[a], []).append(a)
        def runs(addrs):
            r = []
            for a in addrs:
                if r and a == r[-1][1] + 1: r[-1][1] = a
                else: r.append([a, a])
            return [f'0x{x:04X}' + (f'-0x{y:04X}' if y != x else '') for x, y in r]
        free0 = sum(e - s + 1 for s, e in led.free_runs(0, 0x0FFF, False))
        free1 = sum(e - s + 1 for s, e in led.free_runs(0x1000, min(self.size, bases.WORDS_HW) - 1, False))
        free_hi = sum(e - s + 1 for s, e in led.free_runs(bases.WORDS_HW, self.size - 1, False)) if self.size > bases.WORDS_HW else 0
        from . import MADE_WITH
        return dict(
            made_with=MADE_WITH,
            project=self.p.get('name', ''), target=self.target,
            inputs={k: dict(id=v['id'], sha256=v['sha256']) for k, v in self.input_info.items()},
            output_sha256=hashlib.sha256(self.rom_bytes()).hexdigest(),
            size=bases.size_report(self.out),
            words_changed=sum(1 for a in range(self.size) if self.out[a] != (base[a] if a < len(base) else EMPTY)),
            packing=self.packing,
            free_words=dict(bank0=free0, bank1_below_12k=free1, above_12k=free_hi),
            modules=[dict(use=e['use'], params=e.get('params', {}),
                          words=len(per.get(e['use'], [])), at=runs(per.get(e['use'], [])),
                          patches=[dict(at=f'0x{a:04X}', words=n, why=w) for m, a, n, w in self.patches if m == e['use']],
                          released=[f'0x{lo:04X}-0x{hi:04X} ({w})' for m, lo, hi, w in self.releases if m == e['use']],
                          ram=sorted(f'0x{n:03X} {w}' for n, (m, w) in led.ram.items() if m == e['use']))
                     for e in self.p['modules']],
            amended=[f'0x{a:04X} ' + ', '.join(f'{o} -> {m}' for o, m in v) for a, v in sorted(led.amended.items())],
            chunks={k: dict(range=f'0x{v["range"][0]:04X}-0x{v["range"][1]:04X}', used=v['used'], blocks=v['blocks']) for k, v in self.placed.items()},
            notes=[f'{m}: {t}' for m, t in self.notes],
            symbols={k: f'0x{v:04X}' for k, v in sorted(self.labels.items(), key=lambda kv: kv[1]) if not k.startswith('@')})

    def placement_lock(self):
        """the placement this build used, in project-file form (pins every block where it is now)"""
        return dict(chunks={k: dict(range=[f'0x{v["range"][0]:04X}', f'0x{v["range"][0] + v["used"] - 1:04X}' if v['used'] else f'0x{v["range"][0]:04X}'], blocks=v['blocks'],
                                  **({'shared_stubs': True} if k in self.shared_chunks else {}))
                            for k, v in self.placed.items()})

class _Labels:
    """label lookup for one module: its own labels by short name, then exported / global labels"""
    def __init__(self, L, mid, ren): self.L, self.mid, self.ren = L, mid, ren
    def __getitem__(self, k):
        k2 = self.ren(self.mid, k)
        if k2 in self.L: return self.L[k2]
        if k in self.L: return self.L[k]
        raise BuildError(f'{self.mid}: unknown label {k}')


def _assemble_fixed(prog, org, labels):
    out = []; a = org
    for ln in prog:
        if ln[0] == 'label': continue
        if ln[0] in FAR:
            t = labels[ln[1]] if isinstance(ln[1], str) else ln[1]
            out += [0xE40 | t >> 8 & 0x1F, FAR[ln[0]] | t & 0xFF]; a += 2; continue
        if ln[0] in BR and isinstance(ln[1], str) and labels[ln[1]] >> 8 != a >> 8:
            raise BuildError(f'0x{a:04X}: {ln} jumps to another page; use JPFAR / CALLFAR')
        out.append(isa.encode(ln[0], tuple(ln[1:]), labels)); a += 1
    return out


def _scan_roms(d):
    found = {}; SKIPPED.clear()
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        p = os.path.join(d, f)
        if not os.path.isfile(p): continue
        try: data = open(p, 'rb').read()
        except OSError as e: SKIPPED.append((f, f'could not be read: {e.strerror or e}')); continue
        r = bases.recognise(data)
        if r:
            canon, sha, how = r
            info = dict(bases.BASES[sha], sha256=sha, file=p, **({} if how == 'as is' else {'stored_as': how}))
            found.setdefault(info['id'], (bases.words(canon), info))
        elif not f.startswith('.') and not f.lower().endswith(('.txt', '.md', '.json', '.ini', '.db')): SKIPPED.append((f, bases.why_not(data)))
    return found


SKIPPED = []      # (file, reason) for files in the last scanned roms folders that are not usable ROMs


def load_project(path):
    p = json.load(open(path))
    return p


class ValidationError(BuildError):
    def __init__(self, findings):
        from . import validate
        self.findings = findings; super().__init__('the validator found errors:\n' + validate.text(findings))


def build(project_path, roms_dir, out_dir=None, name=None, ignore_lock=False, force=False):
    """compile, validate, write outputs. A build with validator errors writes only NAME.diagnostics.json (unless force)."""
    from . import validate
    p = load_project(project_path)
    if ignore_lock: p.pop('placement', None)
    c = Compiler(p, roms_dir, os.path.dirname(os.path.abspath(project_path))).build()
    c.findings = validate.static(c)
    name = name or p.get('output', os.path.splitext(os.path.basename(project_path))[0])
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        json.dump(dict(project=p.get('name', ''), base=c.base_info['id'], counts=validate.summary(c.findings), findings=c.findings),
                  open(os.path.join(out_dir, name + '.diagnostics.json'), 'w'), indent=1)
    if validate.summary(c.findings)['error'] and not force: raise ValidationError(c.findings)
    if out_dir:
        from .provenance import record
        c.origin_summary = record(os.path.join(out_dir, name + '.bin'), c.rom_bytes(), c.origin)
        json.dump(c.report(), open(os.path.join(out_dir, name + '.report.json'), 'w'), indent=1)
    return c
