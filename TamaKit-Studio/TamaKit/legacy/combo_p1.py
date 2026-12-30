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

