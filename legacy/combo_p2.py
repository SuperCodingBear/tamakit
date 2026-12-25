# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""P2 all-in-one, base layer: 16 KB (8192 words), two eggs (P2-A-JPtoEN = M0A 0, P2-B-JPtoEN = M0A 2).
Same tricks as the P1 build (combo_p1.py):
 - data tables of bank 0 moved to bank 1 (same offsets inside their page), fetched through remote-fetch stubs;
   the P2-B rows of those tables that differ live in an alternate page and the bank-1 fetch entry picks them for egg B
 - draw primitive: bank-1 stub adds M0A to the page index (table at 0x1DC0); for egg B each graphics page that differs
   jumps to a small routine that sends the differing 16-word rows to their alternate page
 - glyph ids 0x40-0x5F (page index 8) -> page 0x18 (menu names)
usage: python3 combo_p2.py out.bin [listing]"""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import _paths as _P
import combo_p1 as CP                       # assembler extras (LDM, PUSHF, ...), place()
from game_cards2 import load, assemble, place
import asm6200 as AS
_old = AS.enc
def _enc(op, a, labels, here):
    if op == 'LDM': return (0xFA0 if a[0] == 'A' else 0xFB0) | a[1]
    if op == 'JPBA': return 0xFE8
    if op == 'WORD': return a[0]
    if op == 'PUSHA': return 0xFC0
    if op == 'POPA': return 0xFD0
    if op == 'PUSHF': return 0xFCA
    if op == 'POPF': return 0xFDA
    if op == 'DI': return 0xF57
    if op == 'ADD': return 0xA80 | AS.R[a[0]] << 2 | AS.R[a[1]]
    return _old(op, a, labels, here)
if getattr(AS.enc, '__name__', '') != '_enc': AS.enc = _enc
D = _P.ROMS + '/'
VAR = 0x0A
HIPAGE = 0x18F0
TABLES = {0x09: (0x098B, 0x09FF, 0x1F), 0x0A: (0x0A00, 0x0ABC, 0x1D), 0x0B: (0x0B00, 0x0BE7, 0x1E),
          0x0C: (0x0C00, 0x0C75, 0x1F), 0x0D: (0x0D00, 0x0D79, 0x1C)}
RF = {0x09: 0x098B, 0x0A: 0x0A00, 0x0B: 0x0B00, 0x0C: 0x0C00, 0x0D: 0x0D00}
BK = 0x0A04
SITES = {0x0480: 0x0B, 0x0482: 0x09, 0x0484: 0x0B, 0x04E3: 0x0B, 0x04E5: 0x09}
SINGLE = ((0x0ABD, 0x0A), (0x0C76, 0x0C), (0x0D7A, 0x0D))
# alternate pages for egg B rows (rows used elsewhere: 0x18 rows 8-D glyphs, row F handler; 0x1C rows A-F slot reels/icons)
ALT_FREE = {0x18: set(range(16)), 0x19: set(range(16)), 0x1A: set(range(16)), 0x1B: set(range(16)), 0x1C: set(range(0xA, 0x10))}

class Bank1:
    """tracks free words of bank 1 for code blocks"""
    def __init__(self, out): self.out = out
    def alloc(self, n, lo=0x1800, hi=0x2000):
        a = lo
        while a + n <= hi:
            if all(self.out[a + i] == 0xFFF for i in range(n)) and (a >> 8) == ((a + n - 1) >> 8): return a
            a += 1
        raise RuntimeError(f'no room for {n} words in bank 1')

def build(outp, lst=None, card_rows=None):
    A = load(D + 'Tamagotchi-P2-A-JPtoEN.bin'); B = load(D + 'Tamagotchi-P2-B-JPtoEN.bin')
    out = A + [0xFFF] * 2048; E = list(out); listing = []
    # ---- egg-B rows: graphics pages and (relocated) table pages
    grows = {}
    for a in range(0x1000, 0x1800):
        if A[a] != B[a]: grows.setdefault(a >> 8, set()).add(a >> 4 & 0xF)
    trows = {}
    for p, (a0, a1, q) in TABLES.items():
        for a in range(a0, a1 + 1):
            if A[a] != B[a]: trows.setdefault(q, set()).add(a >> 4 & 0xF)
    bank0_var = sorted(a for a in range(0x1000) if A[a] != B[a] and not any(x <= a <= y for x, y, _ in TABLES.values()))
    assert bank0_var == [0x0782, 0x0BF6, 0x0BFB, 0x0CF7], [hex(a) for a in bank0_var]
    free = {k: set(v) for k, v in ALT_FREE.items()}
    if card_rows: free[card_rows[0]] -= set(card_rows[1])
    place_map = {}                         # (src page) -> {row: (alt page, alt row)}
    copies = {}                            # graphics page -> (alt page, rows copied); rows reached by in-page JPs come too
    def closure(p, rows_):
        S = set(rows_); ch = True
        while ch:
            ch = False
            for r in list(S):
                for k in range(16):
                    w = B[(p << 8) | (r << 4) | k]
                    if w >> 8 == 0 and (w & 0xFF) >> 4 not in S: S.add((w & 0xFF) >> 4); ch = True
                last = B[(p << 8) | (r << 4) | 15]
                if not (last >> 8 in (0, 1) or last == 0xFDF) and r < 15 and r + 1 not in S: S.add(r + 1); ch = True
        return S
    clos = {p: closure(p, rows_) for p, rows_ in grows.items()}
    import itertools
    pages = sorted(clos, key=lambda p: -len(clos[p])); alts = [0x18, 0x19, 0x1A, 0x1B]
    def ok_after(fr):          # room for glyphs (6 contiguous + 1), card (4 contiguous + 2) in other pages, slots in 0x1C
        def contig(q, n):
            return [r0 for r0 in range(0, 17 - n) if set(range(r0, r0 + n)) <= fr[q]]
        for gq in alts:
            for g0 in contig(gq, 6):
                if len(fr[gq] - set(range(g0, g0 + 6))) < 1: continue
                for cq in alts:
                    f2 = set(fr[cq]) - (set(range(g0, g0 + 7)) if cq == gq else set())
                    for c0 in range(0, 13):
                        if set(range(c0, c0 + 4)) <= f2 and len(f2 - set(range(c0, c0 + 4))) >= 2: return (gq, g0, cq, c0)
        return None
    best = None
    for combo in itertools.product(alts, repeat=len(pages)):
        fr = {q: set(v) for q, v in free.items()}; good = True
        for p, q in zip(pages, combo):
            if not clos[p] <= fr[q]: good = False; break
            fr[q] -= clos[p]
        if good:
            r = ok_after(fr)
            if r: best = (combo, fr, r); break
    assert best, 'egg-B graphics rows do not pack'
    combo, free, (gq, g0, cq, c0) = best
    for p, q in zip(pages, combo):
        copies[p] = (q, clos[p]); place_map[p] = {r: (q, r) for r in grows[p]}
    def anyrow(avoid=()):
        for q in sorted(free):
            for r in sorted(free[q], reverse=True):
                if (q, r) in avoid: continue
                free[q].discard(r); return q, r
        raise RuntimeError('no free row')
    # keep the glyph and card rows out of the table-row search
    keep = {(gq, r) for r in range(g0, g0 + 7)} | {(cq, r) for r in range(c0, c0 + 4)}
    for q0, rows_ in trows.items(): place_map[q0] = {r: anyrow(keep) for r in sorted(rows_)}
    def src_of(p):    # where the B version of page p lives (bank 1 address of the page's B content)
        return B[p << 8:(p + 1) << 8] if p < 0x18 else None
    # ---- relocate tables (A content), then copy B rows
    for p, (a0, a1, q) in TABLES.items():
        for a in range(a0, a1 + 1):
            b = q << 8 | a & 0xFF; assert out[b] == 0xFFF; out[b] = A[a]; out[a] = 0xFFF
    for p, (q, rows_) in copies.items():
        for r in rows_:
            for i in range(16):
                assert out[q << 8 | r << 4 | i] == 0xFFF; out[q << 8 | r << 4 | i] = B[p << 8 | r << 4 | i]
    for p, m in place_map.items():
        if p < 0x18: continue
        for r, (q, r2) in m.items():
            if p >= 0x18:                           # table page q0 = p: B content comes from the bank-0 table
                src = next(k for k, v in TABLES.items() if v[2] == p and v[0] & 0xFF <= r << 4 | 0xF and r << 4 <= v[1] & 0xFF)
                words = B[src << 8 | r << 4: (src << 8 | r << 4) + 16]
            else: words = B[p << 8 | r << 4: (p << 8 | r << 4) + 16]
            for i, w in enumerate(words):
                assert out[q << 8 | r2 << 4 | i] == 0xFFF; out[q << 8 | r2 << 4 | i] = w
    listing.append('; egg B rows: ' + '; '.join(f'{p:02X}:' + ','.join(f'{r:X}->{q:02X}{r2:X}' for r, (q, r2) in sorted(m.items())) for p, m in sorted(place_map.items())))
    b1 = Bank1(out)
    # after the egg-B rows: menu-name glyphs (6 rows + 4-word handler in the same page), card tiles (6 rows),
    # slot reels (5 rows); all whole rows, reserved until the games layer fills them
    def rows(n, need_handler=False, prefer=()):
        for q in list(prefer) + sorted(free):
            for r0 in range(0, 17 - n):
                rs = set(range(r0, r0 + n))
                if rs <= free[q] and (not need_handler or (free[q] - rs)):
                    free[q] -= rs; return q, r0
        raise RuntimeError(f'no {n} free rows')
    slot = rows(5, prefer=(0x1C,))
    glyph = (gq, g0); free[gq] -= set(range(g0, g0 + 6))
    hrow = min(free[gq]); free[gq].discard(hrow); hipage = gq << 8 | hrow << 4
    free[cq] -= set(range(c0, c0 + 4)); rb, rby = sorted(free[cq])[:2]; free[cq] -= {rb, rby}
    card = (cq, c0, rb, rby)
    reserved = [q << 8 | (r0 << 4) + i for (q, r0), n in ((glyph, 6), ((cq, c0), 4), ((cq, rb), 1), ((cq, rby), 1), (slot, 5)) for i in range(16 * n)]
    reserved += list(range(0x1DC0, 0x1E00))                       # page table (written later)
    for a in reserved: assert out[a] == 0xFFF; out[a] = 0x000
    def put(prog, n_hint=None, lo=0x1800, hi=0x2000):
        w, _, _ = assemble(prog, 0x1800)            # size
        a = None
        for l2, h2 in ((0x1D00, 0x2000), (0x1800, 0x1B00), (lo, hi)):   # keep the card / slot pages for the games layer
            try: a = b1.alloc(len(w), l2, h2); break
            except RuntimeError: pass
        if a is None: raise RuntimeError(f'no room for {len(w)} words in bank 1')
        w, lab, l = assemble(prog, a)
        for i, x in enumerate(w): out[a + i] = x
        listing.extend(l); return a
    # ---- graphics dispatch for egg B
    ent = {}
    for p in range(8):
        pg = 0x10 + p
        if pg not in place_map: continue
        m = place_map[pg]; prog = [('LDM', 'A', 1)]
        for r, (q, r2) in m.items(): prog += [('CPI', 'A', r), ('JPZ', f'q{q:02X}' if r2 == r else f'm{r:X}')]
        prog += [('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', pg), ('JPBA',)]
        for q in {q for q, r2 in m.values()}:
            if any(r2 == r and qq == q for r, (qq, r2) in m.items()):
                prog += [('label', f'q{q:02X}'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', q), ('JPBA',)]
        js = set()
        for r, (q, r2) in m.items():
            if r2 != r: prog += [('label', f'm{r:X}'), ('LDM', 'A', 0), ('LDI', 'B', r2), ('CALL', f'j{q:02X}'), ('LDM', 'B', 1), ('RET',)]; js.add(q)
        for q in js: prog += [('label', f'j{q:02X}'), ('PSET', q), ('JPBA',)]
        ent[p] = put(prog)
    tab = []
    for v in (0, 1):
        for p in range(8):
            if v and p in ent: tab += [('PSET', ent[p] >> 8), ('JP', ent[p] & 0xFF), ('WORD', 0xFFF), ('WORD', 0xFFF)]
            else: tab += [('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', 0x10 + p), ('JPBA',)]
    for a in range(0x1DC0, 0x1E00): out[a] = 0xFFF
    place(out, E, tab, 0x1DC0, 0x1DC0, 0x1DFF, lambda w, a: True, 'page table (egg x 8 pages)', listing)
    place(out, E, [('POPA',), ('LDM', 'A', 0), ('LDM', 'B', 1), ('JPBA',)], hipage, hipage, hipage + 3, lambda w, a: w == 0xFFF, 'page index 8 -> 0x18', listing)
    stub = [('PUSHA',), ('LDM', 'A', 2), ('CPI', 'A', 8), ('LDM', 'A', VAR), ('PSET', hipage >> 8 | 0x10), ('JPZ', hipage & 0xFF),
            ('ADD', 'B', 'A'), ('POPA',), ('ADDI', 'B', 0xC), ('PSET', 0x1D), ('JPBA',)]
    assert [A[a] for a in range(0x1020, 0x1030)] == [0x423, 0xE40, 0x009, 0xFE8] + [0xFFF] * 12
    place(out, A, stub, 0x1023, 0x1023, 0x102D, lambda w, a: True, 'draw stub', listing)
    # ---- remote fetch for the moved tables (egg B rows chosen by row = B register)
    for p, rf in sorted(RF.items()):
        q = TABLES[p][2]; m = place_map.get(q, {})
        prog = [('PUSH', 'B'), ('CALL', 't'), ('POP', 'B'), ('PSET', BK >> 8), ('JP', BK & 0xFF), ('label', 't')] if m else \
               [('CALL', 't'), ('PSET', BK >> 8), ('JP', BK & 0xFF), ('label', 't')]
        if m:
            prog += [('PUSHA',), ('LDM', 'A', VAR), ('CPI', 'A', 0), ('POPA',), ('JPZ', 'n')]
            for r, (aq, r2) in m.items():
                tail = put([('LDI', 'B', r2), ('PSET', aq), ('JPBA',)])           # separate 3-word tail
                prog += [('CPI', 'B', r), ('PSET', tail >> 8), ('JPZ', tail & 0xFF)]
            prog += [('label', 'n'), ('PSET', q), ('JPBA',)]
        else: prog += [('PSET', q), ('JPBA',)]
        e = put(prog)
        place(out, A, [('PUSHF',), ('DI',), ('PSET', e >> 8), ('JP', e & 0xFF)], rf, rf, rf + 3, lambda w, a: True, f'remote fetch page {p:02X}', listing)
    place(out, A, [('POPF',), ('RET',)], BK, BK, BK + 1, lambda w, a: True, 'remote fetch return', listing)
    for a, p in SITES.items():
        assert A[a] == 0xE40 | p and A[a + 1] == 0xFE8, hex(a); out[a] = 0xE40 | RF[p] >> 8; out[a + 1] = RF[p] & 0xFF
    for a, p in SINGLE:
        assert A[a] == 0xFE8 and RF[p] >> 8 == p; out[a] = RF[p] & 0xFF
    for a in reserved:
        if not 0x1DC0 <= a < 0x1E00: out[a] = 0xFFF
    for a, o, n in ((0x0417, 0xB20, 0xB30), (0x07AB, 0xDD4, 0xDD6)):
        assert out[a] == o; out[a] = n
    open(outp, 'wb').write(bytes(b for w in out for b in (w >> 8, w & 0xFF)))
    if lst: open(lst, 'w').write('\n'.join(listing) + '\n')
    return out, place_map, dict(glyph=glyph, card=card, slot=slot)

if __name__ == '__main__':
    out, m, lay = build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    free = sum(1 for a in range(0x1800, 0x2000) if out[a] == 0xFFF)
    print(lay); print('ok; free bank-1 words:', free, ' (all bank 1:', sum(1 for a in range(0x1000, 0x2000) if out[a] == 0xFFF), ')')
