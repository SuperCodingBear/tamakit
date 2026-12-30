"""Allocator: put code blocks into free runs of the ROM.

Each block must sit inside one page (its local branches are page-relative). A branch to another page costs one extra
word (the linker adds a PSET), so a block's size depends on where it and its targets end up:
  - a branch to a block already placed costs a PSET only if that block is on another page
  - a branch to a stock address costs a PSET only if that address is on another page
  - a branch to a block not placed yet uses a guess of that block's page: on the first pass "same page" (optimistic),
    then the pages the previous pass gave; the pass is accepted only when, with the final pages, every run's blocks
    really fit (otherwise it repeats with the new pages as the guess); when the pages do not settle, one more pass
    counts a PSET for every branch to a block not placed yet (a little room is wasted, but it always checks out)
Blocks are placed one at a time, most constrained and largest first, each into the run it fits most tightly
(best fit). If that fails, other orders are tried (deterministic shuffles). The result is a list of chunks;
the linker then lays each chunk's blocks out back to back at their real sizes (a chunk never leaves its page, so the
PSET decisions, and with them the sizes, cannot grow).
"""
import random
from .link import BR, far_plan

FAR = ('JPFAR', 'CALLFAR')


class AllocError(Exception):
    """no room for a block. key: 'module/Block'; need: its words; lo, hi: where it may go; free, runs, largest: the
    free words there, in how many pieces, and the biggest piece"""
    def __init__(self, msg, **info):
        super().__init__(msg); self.info = info


def _labels(prog): return {ln[1] for ln in prog if ln[0] == 'label'}


def cost(b, page, where, guess=None):
    """words block b needs on `page`, given the pages of labels placed so far (`where`: label -> page) and a guess
    for the others (None = count a PSET for every such branch); branches to one target share a stub as the linker
    does (link.far_plan)"""
    n = sum(2 if ln[0] in FAR else 1 for ln in b.prog if ln[0] != 'label')
    def page_of(t):
        if isinstance(t, str): return where.get(t, guess.get(t, page) if guess is not None else -1)
        return t >> 8 if t > 0xFF else None
    return n + far_plan(b.prog, page, page_of)[0]


def improve(placed, runs, size, known=None, rounds=6):
    """after a placement that checks out: move single blocks to another run, or swap two blocks, whenever that lowers
    the words used (with every page known, no guesses) and every run still holds its blocks. Only blocks whose
    allowed range covers the whole run are moved. Deterministic; never makes anything bigger."""
    run_of = {}; order = []
    for r, v in placed.items():
        for b, s, n in v: run_of[b] = r; order.append(b)
    order.sort(key=lambda b: b.key)
    labs = {b: _labels(b.prog) for b in order}
    where = dict(known or {})
    for b in order:
        for l in labs[b]: where[l] = run_of[b][0] >> 8
    users = {b: [] for b in order}                       # blocks that branch to b's labels
    owner = {l: b for b in order for l in labs[b]}
    for b in order:
        for ln in b.prog:
            if ln[0] in BR and isinstance(ln[1], str) and ln[1] in owner and owner[ln[1]] is not b and b not in users[owner[ln[1]]]:
                users[owner[ln[1]]].append(b)
    ok_runs = {}
    for b in order:
        lo, hi = b.bounds(size); ok_runs[b] = [r for r in runs if lo <= r[0] and r[1] <= hi]
    # Repeated swaps visit the same page combinations. Only the source
    # page and the pages of its named branch targets affect block length.
    refs = {b: sorted({op[1] for op in b.prog if op[0] in BR and isinstance(op[1], str)}) for b in order}
    memo = {}
    def measured(b):
        page = run_of[b][0] >> 8
        key = b, page, tuple(where.get(t) for t in refs[b])
        if key not in memo:
            memo[key] = cost(b, page, where)
        return memo[key]
    cst = {b: measured(b) for b in order}
    load = {r: 0 for r in runs}
    for b in order: load[run_of[b]] += cst[b]
    room = lambda r: r[1] - r[0] + 1
    def trial(moves):                                   # moves: {block: new run}; returns (delta, new costs) or None
        old = {b: run_of[b] for b in moves}
        for b, r in moves.items():
            run_of[b] = r
            for l in labs[b]: where[l] = r[0] >> 8
        hit = set(moves)
        for b in moves: hit.update(users[b])
        new = {b: measured(b) for b in hit}
        ld = dict()
        for b in hit:
            ld[old.get(b, run_of[b])] = ld.get(old.get(b, run_of[b]), load[old.get(b, run_of[b])]) - cst[b]
        for b in hit:
            ld[run_of[b]] = ld.get(run_of[b], load[run_of[b]]) + new[b]
        delta = sum(new[b] - cst[b] for b in hit)
        for b, r in old.items():                        # undo
            run_of[b] = r
            for l in labs[b]: where[l] = r[0] >> 8
        if any(v > room(r) for r, v in ld.items()): return None
        return delta, new, ld
    def apply(moves, res):
        delta, new, ld = res
        for b, r in moves.items():
            run_of[b] = r
            for l in labs[b]: where[l] = r[0] >> 8
        cst.update(new); load.update(ld)
    for _ in range(rounds):
        better = False
        for b in order:
            if run_of[b] not in ok_runs[b]: continue
            best = None
            for r in ok_runs[b]:
                if r == run_of[b]: continue
                res = trial({b: r})
                if res and res[0] < 0 and (best is None or res[0] < best[1][0]): best = ({b: r}, res)
            if best is None:                             # swap with a block in another run
                for o in order:
                    if o is b or run_of[o] == run_of[b] or run_of[o] not in ok_runs[b] or run_of[b] not in ok_runs[o]: continue
                    mv = {b: run_of[o], o: run_of[b]}; res = trial(mv)
                    if res and res[0] < 0 and (best is None or res[0] < best[1][0]): best = (mv, res)
            if best: apply(*best); better = True
        if not better: break
    out = {}
    for b in order:
        out.setdefault(run_of[b], []).append(b)
    return out


def allocate(blocks, runs, size, tries=300, known=None, refine=True, first_seed=0):
    """blocks: objects with .key, .prog, .bounds(size), .within, .bank; runs: [(start, end)] free, each in one page.
    returns {chunk name: ((lo, hi), [block, ...])}"""
    def attempt(order, guess):
        cur = {r: r[0] for r in runs}                       # next free address in each run
        where, placed = dict(known or {}), {}
        for b in order:
            lo, hi = b.bounds(size); best = None
            for r in runs:
                s, end = max(cur[r], lo), min(r[1], hi)
                if s > end: continue
                n = cost(b, s >> 8, where, guess)
                left = end - s + 1 - n
                if left >= 0 and (best is None or (n, left, s) < best[0]): best = ((n, left, s), r, n)
            if best is None: return None, b
            (_, _, s), r, n = best
            placed.setdefault(r, []).append((b, s, n)); cur[r] = s + n
            for l in _labels(b.prog): where[l] = s >> 8
        return placed, None
    def done(placed):
        if refine:
            return {f'auto@{r[0]:04X}': ((r[0], r[1]), v) for r, v in sorted(improve(placed, runs, size, known).items())}
        return {f'auto@{r[0]:04X}': ((r[0], r[1]), [b for b, s, n in sorted(v, key=lambda x: x[1])]) for r, v in placed.items()}
    base = sorted(blocks, key=lambda b: (b.within is None, b.bank is None, -len(b.prog), b.key))
    last = None
    for seed in range(first_seed, first_seed + tries):
        order = list(base)
        if seed:
            rnd = random.Random(seed); rnd.shuffle(order)
            order.sort(key=lambda b: (b.within is None, b.bank is None, -(len(b.prog) // 15)))
        guess = {}
        for _ in range(8):
            placed, fail = attempt(order, guess)
            if placed is None: last = fail; break
            pages = dict(known or {}); pages.update({l: s >> 8 for v in placed.values() for b, s, n in v for l in _labels(b.prog)})
            if all(sum(cost(b, r[0] >> 8, pages) for b, s, n in v) <= r[1] - r[0] + 1 for r, v in placed.items()):
                return done(placed)
            guess = pages
        else:                                           # the pages never settled: place again counting a PSET for every
            placed, fail = attempt(order, None)         # branch to a block not placed yet (never too small: it always checks out)
            if placed is not None:
                pages = dict(known or {}); pages.update({l: s >> 8 for v in placed.values() for b, s, n in v for l in _labels(b.prog)})
                if all(sum(cost(b, r[0] >> 8, pages) for b, s, n in v) <= r[1] - r[0] + 1 for r, v in placed.items()):
                    return done(placed)
            if placed is None: last = last or fail
            else: last = last or max(placed.items(), key=lambda kv: sum(cost(b, kv[0][0] >> 8, pages) for b, s, n in kv[1]) - (kv[0][1] - kv[0][0]))[1][-1][0]
    lo, hi = last.bounds(size)
    inr = [(s, e) for s, e in runs if s >= lo and e <= hi]
    # what every block that can only go in this area needs, against what it has (the usual reason)
    words = lambda b: sum(2 if ln[0] in FAR else 1 for ln in b.prog if ln[0] != 'label')
    there = [b for b in blocks if b.bounds(size)[0] >= lo and b.bounds(size)[1] <= hi]
    total, room = sum(words(b) for b in there), sum(e - s + 1 for s, e in inr)
    info = dict(key=last.key, need=sum(2 if ln[0] in FAR else 1 for ln in last.prog if ln[0] != 'label'),
                lo=lo, hi=hi, free=sum(e - s + 1 for s, e in inr), runs=len(inr), largest=max((e - s + 1 for s, e in inr), default=0))
    if total > room:
        raise AllocError(f'0x{lo:04X}-0x{hi:04X} is full: the code that can only go there needs {total} words (before page changes), and {room} are free '
                         f'({total - room} too many; {last.key} was one that did not fit)'
                         + ('. Bank 0 is nearly full in the stock ROMs. On 16 KB builds these free bank-0 room: bank1_tables (about 600 words), '
                            'no_lcd_test (61-70), overlays_bank1 (77), sounds with "page": "bank1" (128); or leave out a game.' if hi < 0x1000 else
                            '. Leave something out (a game, a scene, a screen in the game menu), or use fewer pictures.'), **dict(info, total=total))
    raise AllocError(f'{last.key}: could not place it in 0x{lo:04X}-0x{hi:04X} after {tries} orderings '
                     f'(free there: {sum(e - s + 1 for s, e in runs if s >= lo and e <= hi)} words in {sum(1 for s, e in runs if s >= lo and e <= hi)} runs)'
                     + ('. Bank 0 is nearly full in the stock ROMs. On 16 KB builds these free bank-0 room: bank1_tables (about 600 words), '
                       'no_lcd_test (61-70), overlays_bank1 (77), sounds with "page": "bank1" (128); or leave out a game (CARDS / HI-LO is the biggest).' if hi < 0x1000 else ''), **info)
