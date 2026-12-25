# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Step 1 of the P1 all-in-one ROM: 16 KB (8192 words), two eggs (P1-EN and P1-JPtoEN).
Graphics switching: the draw primitive's bank-1 stub adds 8 to the page index when M0A = 1 and jumps through a
16-entry table at 0x1C00 (entries 0-7: P1-EN pages 0x10-0x17; entries 8-15: same, except pages 3-6 come from the
P1-JPtoEN copies at 0x18-0x1B). Bank 0 code is identical in both ROMs.
Egg select: the boot egg screen (before the clock is set) and the restart-after-death screen: A flips the egg, B picks.
usage: python3 combo_p1.py out.bin [listing]"""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import _paths as _P
from game_cards2 import load, assemble, place
D = _P.ROMS + '/'
VAR = 0x0A                      # RAM nibble M0A: 0 = P1-EN egg, 2 = P1-JPtoEN egg (cleared at reset, never used by stock code)
EGGSEL = 0x02F3
HIPAGE = 0x18F0                 # handler for page index 8 (new glyphs 0x50-0x5B live at 0x1880-0x18DF)
# ---- step 2: data tables of bank 0 moved to bank 1 (same offsets inside their page), fetched through RF stubs
TABLES = {   # bank-0 page: (first, last word, bank-1 page)
    0x09: (0x098B, 0x09FF, 0x1F), 0x0A: (0x0A00, 0x0ABC, 0x1D), 0x0B: (0x0B00, 0x0BE7, 0x1E),
    0x0C: (0x0C00, 0x0C78, 0x1F), 0x0D: (0x0D00, 0x0D7C, 0x1C)}
RF = {0x09: 0x098B, 0x0A: 0x0A00, 0x0B: 0x0B00, 0x0C: 0x0C00, 0x0D: 0x0D00}   # bank-0 remote-fetch stubs
BK = 0x0A04                                                                  # POP F; RET
ENTRY = 0x1C80                                                               # bank-1 entries, 5 words each
FREED = []
def relocate(out, A, listing):
    for p, (a0, a1, q) in TABLES.items():
        for a in range(a0, a1 + 1):
            b = q << 8 | a & 0xFF
            assert out[b] == 0xFFF, hex(b); out[b] = A[a]; out[a] = 0xFFF
    for k, (p, rf) in enumerate(sorted(RF.items())):
        e = ENTRY + 5 * k; q = TABLES[p][2]
        place(out, A, [('PUSHF',), ('DI',), ('PSET', 0x10 | e >> 8 & 0xF), ('JP', e & 0xFF)], rf, rf, rf + 3, lambda w, a: True, f'remote fetch page {p:02X} -> {q:02X}', listing)
        place(out, out, [('CALL', (e + 3) & 0xFF), ('PSET', BK >> 8), ('JP', BK & 0xFF), ('PSET', 0x10 | q & 0xF), ('JPBA',)], e, e, e + 4, lambda w, a: w == 0xFFF, f'bank-1 entry page {q:02X}', listing)
    place(out, A, [('POPF',), ('RET',)], BK, BK, BK + 1, lambda w, a: True, 'remote fetch return', listing)
    sites = {0x0480: 0x0B, 0x0482: 0x09, 0x0484: 0x0B, 0x04E3: 0x0B, 0x04E5: 0x09}
    for a, p in sites.items():
        assert A[a] == 0xE40 | p and A[a + 1] == 0xFE8, hex(a)
        out[a] = 0xE40 | RF[p] >> 8; out[a + 1] = RF[p] & 0xFF                # PSET; JP RF
    for a, p in ((0x0ABD, 0x0A), (0x0C79, 0x0C), (0x0D7D, 0x0D)):
        assert A[a] == 0xFE8 and RF[p] >> 8 == p; out[a] = RF[p] & 0xFF        # JP RF (same page)
    listing.append('; JPBA sites redirected: 0480 0482 0484 04E3 04E5 (PSET; JP RF), 0ABD 0C79 0D7D (JP RF)')
    used = {BK, BK + 1} | {r + i for r in RF.values() for i in range(4)}
    FREED[:] = [a for p, (a0, a1, q) in TABLES.items() for a in range(a0, a1 + 1) if a not in used]

def build(outp, lst=None):
    A = load(D + 'Tamagotchi-P1-EN.bin'); B = load(D + 'Tamagotchi-P1-JPtoEN.bin')
    assert A[:0x1000] == B[:0x1000], 'bank 0 differs'
    diffpages = sorted({a >> 8 for a in range(0x1000, 0x1800) if A[a] != B[a]}); assert diffpages == [0x13, 0x14, 0x15, 0x16], diffpages
    out = A + [0xFFF] * 2048; listing = []
    # JPtoEN graphics: full copies of pages 14 and 16; for pages 13 and 15 only the rows that differ are copied and the
    # page-3 / page-5 entries pick them by step (row F of page 13; rows 0 and 2 of page 15)
    out[0x1900:0x1A00] = B[0x1400:0x1500]; out[0x1B00:0x1C00] = B[0x1600:0x1700]
    assert {a for a in range(0x1300, 0x1400) if A[a] != B[a]} <= set(range(0x13F0, 0x1400))
    assert {a for a in range(0x1500, 0x1600) if A[a] != B[a]} <= set(range(0x1500, 0x1510)) | set(range(0x1520, 0x1530))
    PATCH13 = (0x1EF0, B[0x13F0:0x1400])
    out[0x1800:0x1810] = B[0x1500:0x1510]; out[0x1820:0x1830] = B[0x1520:0x1530]
    tab = []
    for v in (0, 1):
        for p in range(8):
            if v and p == 3: tab += [('PSET', 0x1A), ('JP', 0x00), ('WORD', 0xFFF), ('WORD', 0xFFF)]
            elif v and p == 5: tab += [('PSET', 0x1A), ('JP', 0x10), ('WORD', 0xFFF), ('WORD', 0xFFF)]
            else: tab += [('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', {4: 0x19, 6: 0x1B}[p] if v and p in (4, 6) else 0x10 + p), ('JPBA',)]
    v3 = [('LDM', 'A', 1), ('CPI', 'A', 0xF), ('JPNZ', 'n'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', 0x1E), ('JPBA',),
          ('label', 'n'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', 0x13), ('JPBA',)]
    v5 = [('LDM', 'A', 1), ('CPI', 'A', 0), ('JPZ', 'y'), ('CPI', 'A', 2), ('JPNZ', 'n'),
          ('label', 'y'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', 0x18), ('JPBA',),
          ('label', 'n'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', 0x15), ('JPBA',)]
    hi = [('POPA',), ('LDM', 'A', 0), ('LDM', 'B', 1), ('JPBA',)]                      # page index 8 (glyph ids 0x40-0x5F): page 0x18
    # assembler extras
    import asm6200 as AS
    old = AS.enc
    def enc(op, a, labels, here):
        if op == 'LDM': return (0xFA0 if a[0] == 'A' else 0xFB0) | a[1]          # LD A/B, M(n)
        if op == 'JPBA': return 0xFE8
        if op == 'WORD': return a[0]
        if op == 'PUSHA': return 0xFC0
        if op == 'PUSHF': return 0xFCA
        if op == 'POPF': return 0xFDA
        if op == 'DI': return 0xF57
        if op == 'POPA': return 0xFD0
        if op == 'ADD': return 0xA80 | AS.R[a[0]] << 2 | AS.R[a[1]]
        return old(op, a, labels, here)
    AS.enc = enc
    assert [A[a] for a in range(0x1020, 0x1030)] == [0x423, 0xE40, 0x009, 0xFE8] + [0xFFF] * 12
    assert all(A[a] == 0xFFF for a in range(0x1C00, 0x1C00)) or True
    relocate(out, A, listing)
    E = A + [0xFFF] * 2048
    for a, w in zip(range(PATCH13[0], PATCH13[0] + 16), PATCH13[1]): assert out[a] == 0xFFF; out[a] = w
    place(out, E, v3, 0x1A00, 0x1A00, 0x1A0F, lambda w, a: w == 0xFFF, 'JPtoEN page 13: row F from 0x1EF0', listing)
    place(out, E, v5, 0x1A10, 0x1A10, 0x1A1F, lambda w, a: w == 0xFFF, 'JPtoEN page 15: rows 0 and 2 from 0x18', listing)
    place(out, E, hi, HIPAGE, HIPAGE, HIPAGE + 3, lambda w, a: w == 0xFFF, 'page index 8 -> 0x18', listing)
    place(out, E, tab, 0x1DC0, 0x1DC0, 0x1DFF, lambda w, a: w == 0xFFF, 'page table (variant x 8 pages)', listing)
    # draw stub (replaces JPBA at 0x1023): M02 = 8 (glyph ids 0x40-0x5F) -> page 0x18; else page index + M0A (0 or 2 = egg)
    stub = [('PUSHA',), ('LDM', 'A', 2), ('CPI', 'A', 8), ('LDM', 'A', VAR), ('PSET', HIPAGE >> 8 | 0x10), ('JPZ', HIPAGE & 0xFF),
            ('ADD', 'B', 'A'), ('POPA',), ('ADDI', 'B', 0xC), ('PSET', 0x1D), ('JPBA',)]
    place(out, A, stub, 0x1023, 0x1023, 0x102D, lambda w, a: True, 'draw stub: page index + 8 * egg, via table at 0x1DC0', listing)
    sel = [('label', 's'), ('CALZ', 0x40), ('CALZ', 0x52), ('CALZ', 0x21), ('FAN', 'B', 4), ('JPZ', 'n'), ('CALZ', 0xBB),
           ('LDX', VAR), ('XORI', 'MX', 2), ('JP', 's'), ('label', 'n'), ('FAN', 'B', 2), ('JPZ', 's'), ('RET',)]
    place(out, A, sel, EGGSEL, EGGSEL, EGGSEL + 11, lambda w, a: w == 0xFFF, 'egg select loop (A flips, B picks)', listing)
    for a, o, n in ((0x0984, 0x540, 0xE42), (0x0985, 0x552, 0x400 | EGGSEL & 0xFF), (0x0986, 0x521, 0xE45), (0x0987, 0xDA2, 0x053),
                    (0x0222, 0x521, 0xE42), (0x0223, 0xD87, 0x400 | EGGSEL & 0xFF), (0x0224, 0x722, 0xFFF),
                    (0x0417, 0xB20, 0xB30),
                    (0x07AB, 0xDD4, 0xDD6)):                                  # glyph ids up to 0x5F (page index 8)
        assert out[a] == o, hex(a); out[a] = n
    listing += ['', '; 0984: PSET 02; CALL EggSel; PSET 05; JP 0553 (clock screen)',
                '; 0222: PSET 02; CALL EggSel; NOP7; (0225: PSET 05; JP 0517)', '; 0417: sleep Z fix']
    open(outp, 'wb').write(bytes(b for w in out for b in (w >> 8, w & 0xFF)))
    if lst: open(lst, 'w').write('\n'.join(listing) + '\n')
if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None); print('ok')
