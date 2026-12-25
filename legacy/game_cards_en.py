# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Card Match v4 for the English P1 builds (Tamagotchi-P1-EN / Tamagotchi-P1-JPtoEN), baby or no-baby.
Same game as the P1J build. Graphics: the four card tops stay in glyph slots 0x3C-0x3F (still unused in the English
builds). Every other tile is split into two 4-column halves stored in the never-read slots of the character-state
tables (state 0xB-0xF entries, pages 0x0A and 0x0B; the pet state only takes values 0-0xA) and drawn by calling the
halves directly. Small helpers also live in those slots to make room for the extra drawing code.
usage: python3 game_cards_en.py ENGLISH.bin TILES_SOURCE.bin out.bin [listing] [nobaby]
TILES_SOURCE = a P1J Card Match ROM whose tiles to use (ids 3C-3F tops, 35-38 bottoms, 17/30 back, 0E/28 baby)."""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import _paths as _P
import game_cards2 as G
from game_cards2 import assemble, load, repack, place, P_OFFS, P_SCORE, P_WEIGHT, P_WSTUB, P_HEARTS
ORG, END, NO, BACK_TO_MENU, EXIT = G.ORG, G.END, G.NO, G.BACK_TO_MENU, G.EXIT
OFFS, SCORE, WEIGHT, WSTUB, HEARTS = G.OFFS, G.SCORE, G.WEIGHT, G.WSTUB, G.HEARTS
LC, RC, ARW, BABYPOS = G.LC, G.RC, G.ARW, G.BABYPOS
# helper slots, page 0A, rows 4-8 (step = row*16 + 0xB, 5 words each)
PAIRA, PAIRB, FACEOF, DISC, SHOW = 0x0A4B, 0x0A5B, 0x0A6B, 0x0A7B, 0x0A8B
def lo(a): return a & 0xFF

def program(baby):
    P = []
    L = lambda n: P.append(('label', n))
    I = lambda *x: P.append(x)
    L('Game'); I('CALZ', 0xB3); I('JPNZ', BACK_TO_MENU)
    L('Again'); I('CALZ', 0xFB); I('JPNZ', NO)
    I('PSET', 0x0A); I('CALL', lo(DISC)); I('JPNZ', NO)                 # discipline call pending -> No
    I('LDX', 0x82); I('LDPXI', 5); I('LDPXI', 0); I('LDPXI', 0)
    I('CALL', 'Table')
    I('CALZ', 0xEF); I('LDX', 0x90); I('PSET', 0x0E); I('CALL', HEARTS)
    I('LDY', 0xD6); I('PSET', 0x0A); I('CALL', lo(SHOW)); I('LDX', 0x0D); I('CALZ', 0x3C)
    I('LDI', 'B', 0xC); I('PSET', 0x05); I('CALL', 0x0500)
    L('Input'); I('CALL', 'Table')
    if not baby: I('CALZ', 0x56)
    I('CALZ', 0xEF); I('LDX', 0x57); I('LDI', 'MX', 0xF)
    L('Wait')
    if baby: I('LDI', 'A', 0xF); I('LDXP', 'A'); I('LDX', 0x21); I('LD', 'A', 'MX'); I('CALL', 'Baby'); I('CALZ', 0x56)
    I('CALZ', 0x21)
    I('FAN', 'B', 1); I('JPNZ', 'Quit')
    I('LDX', 0x57); I('CPI', 'MX', 0); I('JPZ', EXIT)
    I('FAN', 'B', 4); I('JPZ', 'NoA')
    I('CALZ', 0xBB); I('LDX', 0x84); I('XORI', 'MX', 1); I('JP', 'Input')
    L('NoA'); I('FAN', 'B', 2); I('JPZ', 'Wait'); I('CALZ', 0xBB)
    I('LDX', 0x5A); I('LD', 'A', 'MX'); I('LDX', 0x85); I('LD', 'MX', 'A'); I('ANDI', 'MX', 1)
    I('PSET', 0x09); I('CALL', OFFS)
    I('LD', 'B', 'MX'); I('ADD', 'B', 'B'); I('LDX', 0x10); I('ADD', 'B', 'MX')
    I('LDX', 0x80); I('LD', 'MX', 'B'); I('ADD', 'A', 'MX'); I('LDX', 0x81); I('LD', 'MX', 'A')
    I('CALZ', 0x40)
    I('CALZ', 0xEF); I('LDX', 0x84); I('PSET', 0x0A); I('CALL', lo(FACEOF)); I('LDX', LC); I('CALL', 'Face')
    I('LDX', RC); I('CALL', 'Back')
    if baby: I('LDI', 'A', 0); I('CALL', 'Look')
    else: I('CALZ', 0x56); I('LDX', 0x20); I('CALZ', 0x3C)
    I('CALZ', 0xEF); I('LDX', 0x85); I('PSET', 0x0A); I('CALL', lo(FACEOF)); I('LDX', RC); I('CALL', 'Face')
    if baby: I('LDI', 'A', 8); I('CALL', 'Look')
    else: I('CALZ', 0x56); I('LDX', 0x20); I('CALZ', 0x3C)
    I('CALZ', 0xEF); I('LDX', 0x84); I('LD', 'A', 'MX'); I('LDX', 0x85); I('CP', 'A', 'MX'); I('JPNZ', 'Miss')
    I('LDX', 0x83); I('ADDI', 'MX', 1); I('CALL', 'Win'); I('JP', 'Next')
    L('Miss'); I('CALL', 'Lose')
    L('Next'); I('LDX', 0x82); I('ADDI', 'MX', 0xF); I('JPNZ', 'Input')
    I('LDX', 0x83); I('LD', 'A', 'MX'); I('LDI', 'B', 5); I('SUB', 'B', 'A')
    I('PSET', 0x0C); I('CALL', SCORE); I('LDY', 0xE5); I('PSET', 0x0A); I('CALL', lo(SHOW)); I('LDX', 0x52); I('CALZ', 0x3C)
    I('CALZ', 0xEF); I('LDX', 0x83); I('CPI', 'MX', 3); I('JPC', 'Lost')
    I('LDX', 0x41); I('PSET', 0x0C); I('CALL', 0x0CE5); I('CALL', 'Win'); I('JP', 'Wt')
    L('Lost'); I('CALL', 'Lose')
    L('Wt'); I('PSET', 0x02); I('CALL', WSTUB); I('RSTD'); I('CALL', 0x06E5)
    I('LDX', 0x29); I('FAN', 'MX', 1); I('JPNZ', 'Quit')
    I('PSET', 0x0F); I('CALL', 0x0F00); I('JPZ', 'Again')
    L('Quit'); I('CALZ', 0xBB); I('JP', EXIT)
    L('Win'); I('LDY', 0x83); I('CALZ', 0xBC); I('LDI', 'A', 7); I('LDY', 6); I('JP', 'React')
    L('Lose'); I('LDY', 0x9E); I('CALZ', 0xBC); I('LDI', 'A', 8); I('LDY', 3)
    L('React'); I('LDI', 'B', 5); I('PSET', 0x08); I('JP', 0x08A9)
    L('Table'); I('CALZ', 0x40); I('LDX', LC); I('CALL', 'Back'); I('LDX', RC); I('CALL', 'Back')
    I('CALZ', 0xEF); I('LDX', 0x84); I('LD', 'A', 'MX'); I('ADDI', 'A', 6); I('LDI', 'B', 2); I('LDX', ARW)
    if baby:
        I('CALL', 'DG')
        L('Baby'); I('FAN', 'A', 8); I('CALZ', 0xF5); I('LDX', BABYPOS); I('LDI', 'B', 0); I('JPZ', 'b1'); I('LDI', 'B', 2)
        L('b1'); I('PSET', 0x0A); I('JP', lo(PAIRA))                  # baby halves: page 0A rows 0,1 (left) / 2,3 (right)
        L('Look'); I('CALL', 'Baby'); I('CALZ', 0x56); I('LDX', 0x20); I('CALZ', 0x3C); I('RET')
    else:
        I('JP', 'DG')
    L('Back'); I('LDI', 'B', 8); I('PSET', 0x0A); I('CALL', lo(PAIRB)); I('LDI', 'B', 0xA); I('JP', 'Bot')   # page 0B rows 8,9 / A,B
    L('Face'); I('ANDI', 'A', 3); I('PUSH', 'A'); I('ORI', 'A', 0xC); I('LDI', 'B', 3); I('CALL', 'DG'); I('POP', 'B'); I('ADD', 'B', 'B')
    L('Bot'); I('RSTC'); I('ADCXH', 7); I('PSET', 0x0A); I('JP', lo(PAIRB))   # bottom half: page 0B rows 2s, 2s+1
    L('DG'); I('PUSH', 'A'); I('CALZ', 0xF5); I('POP', 'A'); I('PSET', 0x07); I('JP', 0x07A5)
    return P

def pair(page):   # B = row: draw tile halves at rows B and B+1 (step row*16+0xB), XP=1, X = VRAM position
    return [('label', 'p'), ('LDI', 'A', 0xB), ('CALL', 'tr'), ('ADDI', 'B', 1), ('label', 'tr'), ('PSET', page), ('JPBA',)]
P_FACEOF = [('LD', 'A', 'MX'), ('LDX', 0x80), ('LDXL', 'A'), ('LD', 'A', 'MX'), ('RET',)]
P_DISC = [('LDI', 'A', 2), ('LDYP', 'A'), ('LDY', 0x09), ('CPI', 'MY', 0), ('RET',)]
P_SHOW = [('CALZ', 0xBC), ('CALZ', 0xDE), ('CALZ', 0x56), ('RET',)]

_enc = G.asm6200.enc
def enc3(op, a, labels, here):
    if op == 'JPBA': return 0xFE8
    if op == 'ORI': return 0xCC0 | G.asm6200.R[a[0]] << 4 | (a[1] & 0xF)
    return _enc(op, a, labels, here)
G.asm6200.enc = enc3
assert enc3('ORI', ('A', 0xC), {}, 0) == 0xCCC

def tile_cols(W, gid): return [W[0x1600 + 8 * gid + k] & 0xFF for k in range(8)]
def halves(cols): return [[('LBPX', c) for c in cols[:3]] + [('RETD', cols[3])], [('LBPX', c) for c in cols[4:7]] + [('RETD', cols[7])]]

def build(src, tiles_src, outp, lst=None, baby=True):
    W0 = load(src); T = load(tiles_src); J = load(_P.rom('P1J.orig.bin'))
    W, flo, fhi, _ = repack(W0, {1, 7}); assert (flo, fhi) == (HEARTS, 0x0E59)
    words, labels, listing = assemble(program(baby), ORG)
    n = len(words); assert ORG + n - 1 <= END, f'code too long: {n} words, room {END-ORG+1}'
    for a in list(range(0x0624, 0x06E5)) + [0x06FE, 0x06FF] + list(range(0x0900, 0x0906)) + list(range(0x0BFC, 0x0C00)) + \
             list(range(0x0CF5, 0x0D00)) + list(range(0x02FC, 0x0300)) + list(range(0x0E00, 0x0E5A)) + list(range(0x0E7D, 0x0F00)):
        assert W0[a] == J[a], f'{src}: 0x{a:04X} differs from P1J - not a build this patch knows'
    out = list(W)
    for i, w in enumerate(words): out[ORG + i] = w
    for a in range(ORG + n, END + 1): out[a] = 0xFFF
    out[0x06FE] = 0xE45; out[0x06FF] = 0x017
    place(out, W0, P_OFFS, OFFS, 0x0900, 0x0905, lambda w, a: True, 'shape offset', listing)
    place(out, W0, P_SCORE, SCORE, 0x0CF5, 0x0CFF, lambda w, a: True, 'score screen', listing)
    place(out, W0, P_WSTUB, WSTUB, 0x02FC, 0x02FF, lambda w, a: w == 0xFFF, 'weight stub', listing)
    place(out, W0, P_WEIGHT, WEIGHT, 0x0BFC, 0x0BFF, lambda w, a: w == 0xFFF, 'weight -1', listing)
    place(out, W, P_HEARTS, HEARTS, 0x0E52, 0x0E59, lambda w, a: w == 0xFFF, 'intro hearts', listing)
    for a in range(0x0E7D, 0x0F00): assert out[a] == W0[a]
    slot = lambda w, a: w >> 8 == 1 and (a & 0xF) >= 0xB        # RETD table entries for states B-F only
    chunks = {}                                                  # page, row -> program
    for s in range(4):
        h = halves(tile_cols(T, 0x35 + s)); chunks[(0x0B, 2 * s)] = h[0]; chunks[(0x0B, 2 * s + 1)] = h[1]
    for r, gid in ((8, 0x17), (0xA, 0x30)):
        h = halves(tile_cols(T, gid)); chunks[(0x0B, r)] = h[0]; chunks[(0x0B, r + 1)] = h[1]
    if baby:
        for r, gid in ((0, 0x0E), (2, 0x28)):
            h = halves(tile_cols(T, gid)); chunks[(0x0A, r)] = h[0]; chunks[(0x0A, r + 1)] = h[1]
        chunks[(0x0A, 4)] = pair(0x0A)
    chunks[(0x0A, 5)] = pair(0x0B); chunks[(0x0A, 6)] = P_FACEOF; chunks[(0x0A, 7)] = P_DISC; chunks[(0x0A, 8)] = P_SHOW
    for (pg, r), prog in sorted(chunks.items()):
        a = pg << 8 | r << 4 | 0xB
        place(out, W0, prog, a, a, a + 4, slot, f'slot page {pg:02X} row {r:X}', listing)
    for k in range(4):                                           # card tops: glyphs 3C-3F
        gid = 0x3C + k; base = 0x1600 + 8 * gid
        assert all(W0[base + j] & 0xFF == 0 for j in range(8)), 'glyph %02X not blank in this ROM' % gid
        for j in range(8): out[base + j] = (W0[base + j] & 0xF00) | (T[base + j] & 0xFF)
    open(outp, 'wb').write(bytes(b for w in out for b in (w >> 8, w & 0xFF)))
    if lst: open(lst, 'w').write('\n'.join(listing) + '\n')
    return n
if __name__ == '__main__':
    a = sys.argv[1:]; baby = 'nobaby' not in a; a = [x for x in a if x != 'nobaby']
    n = build(a[0], a[1], a[2], a[3] if len(a) > 3 else None, baby)
    print(f'{n} words, {END-ORG+1-n} left')
