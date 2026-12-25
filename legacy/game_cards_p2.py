# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Card Match v4 for Tamagotchi P2 builds (P2J original, P2-EN, P2-A-JPtoEN, P2-B-JPtoEN), baby or no-baby.
Same game as the P1 builds, replacing P2's higher/lower game (0x0606-0x06C4) plus the free words 0x06DE-0x06FF.
Graphics: arrow = stock glyphs 0x26/0x27; every card tile is split into two 4-column halves stored in the never-read
state 0xB-0xF entries of the character tables (page 0A rows 0-7: card tops, rows 8-9: baby looking left;
page 0B rows 0-7: card bottoms, 8-9 back top, A-B back bottom); the baby looking right is a full tile at 0x01F7.
The baby is P2's own baby (its 'no' pose and its mirror image).
usage: python3 game_cards_p2.py P2.bin TILES_SOURCE_P1J_CARDMATCH.bin out.bin [listing] [nobaby]"""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import _paths as _P
import game_cards_en            # installs the extra encodings (JPBA, ORI, ADD, SUB, LDXL, RSTC, ADCXH)
import game_cards2 as G
from game_cards2 import assemble, load, repack, place, P_OFFS, P_HEARTS

ORG, END, SUB, SUBEND = 0x0606, 0x06C4, 0x06DE, 0x06FF
NO, BACK_TO_MENU, WCLAMP = 0x0600, 0x0604, 0x06C5
OFFS, SCORE, HEARTS, HUNGER = 0x0900, 0x0CF2, 0x0E52, 0x0CE2
LC, RC, ARW, BABYPOS = 0x04, 0x2C, 0x18, 0x98
BABY_R = 0x01F7
ARROW_L = [0x08, 0x1C, 0x3E, 0x7F, 0x1C, 0x1C]   # stock left arrow (glyph 26) columns 1-6, moved up one row

def sub_program():
    P = []; L = lambda n: P.append(('label', n)); I = lambda *x: P.append(x)
    L('Back'); I('LDI', 'B', 8); I('CALL', 'PairB'); I('LDI', 'B', 0xA); I('JP', 'Bot')
    L('Face'); I('ANDI', 'A', 3); I('ADD', 'A', 'A'); I('LD', 'B', 'A'); I('CALZ', 0xF5); I('PUSH', 'B'); I('CALL', 'PairA'); I('POP', 'B')
    L('Bot'); I('RSTC'); I('ADCXH', 7); I('JP', 'PairB')
    L('PairA'); I('LDI', 'A', 0xB); I('CALL', 'tA'); I('ADDI', 'B', 1); L('tA'); I('PSET', 0x0A); I('JPBA')
    L('PairB'); I('LDI', 'A', 0xB); I('CALL', 'tB'); I('ADDI', 'B', 1); L('tB'); I('PSET', 0x0B); I('JPBA')
    L('Exit'); I('PSET', 0x05); I('JP', 0x0517)
    L('Wt'); I('LDX', 0x46); I('SETD'); I('ADDI', 'MX', 9); I('INCX'); I('ADCI', 'MX', 9); I('RSTD'); I('JP', WCLAMP)
    return P

def program(baby, S):
    P = []; L = lambda n: P.append(('label', n)); I = lambda *x: P.append(x)
    EXIT = S['Exit']
    L('Game'); I('CALZ', 0xB3); I('JPNZ', BACK_TO_MENU)
    L('Again'); I('CALZ', 0xFB); I('JPNZ', NO)
    I('LDI', 'A', 2); I('LDYP', 'A'); I('LDY', 0x09); I('CPI', 'MY', 0); I('JPNZ', NO)
    I('LDX', 0x82); I('LDPXI', 5); I('LDPXI', 0); I('LDPXI', 0)
    I('CALL', 'Table')
    I('CALZ', 0xEF); I('LDX', 0x90); I('PSET', 0x0E); I('CALL', HEARTS)
    I('LDY', 0xD6); I('CALZ', 0xBC); I('CALZ', 0xDE); I('CALZ', 0x56); I('LDX', 0x0D); I('CALZ', 0x3C)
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
    I('CALZ', 0xEF); I('LDX', 0x84); I('CALL', 'FaceOf'); I('LDX', LC); I('CALL', S['Face'])
    I('LDX', RC); I('CALL', S['Back'])
    if baby: I('LDI', 'A', 0); I('CALL', 'Look')
    else: I('CALZ', 0x56); I('LDX', 0x20); I('CALZ', 0x3C)
    I('CALZ', 0xEF); I('LDX', 0x85); I('CALL', 'FaceOf'); I('LDX', RC); I('CALL', S['Face'])
    if baby: I('LDI', 'A', 8); I('CALL', 'Look')
    else: I('CALZ', 0x56); I('LDX', 0x20); I('CALZ', 0x3C)
    I('CALZ', 0xEF); I('LDX', 0x84); I('LD', 'A', 'MX'); I('LDX', 0x85); I('CP', 'A', 'MX'); I('JPNZ', 'Miss')
    I('LDX', 0x83); I('ADDI', 'MX', 1); I('CALL', 'Win'); I('JP', 'Next')
    L('Miss'); I('CALL', 'Lose')
    L('Next'); I('LDX', 0x82); I('ADDI', 'MX', 0xF); I('JPNZ', 'Input')
    I('LDX', 0x83); I('LD', 'A', 'MX'); I('LDI', 'B', 5); I('SUB', 'B', 'A')
    I('PSET', 0x0C); I('CALL', SCORE); I('LDY', 0xE5); I('CALZ', 0xBC); I('CALZ', 0xDE); I('CALZ', 0x56); I('LDX', 0x52); I('CALZ', 0x3C)
    I('CALZ', 0xEF); I('LDX', 0x83); I('CPI', 'MX', 3); I('JPC', 'Lost')
    I('LDX', 0x41); I('PSET', 0x0C); I('CALL', HUNGER); I('CALL', 'Win'); I('JP', 'Wt')
    L('Lost'); I('CALL', 'Lose')
    L('Wt'); I('CALZ', 0xEF); I('CALL', S['Wt'])
    I('LDX', 0x29); I('FAN', 'MX', 1); I('JPNZ', 'Quit')
    I('PSET', 0x0F); I('CALL', 0x0F00); I('JPZ', 'Again')
    L('Quit'); I('CALZ', 0xBB); I('JP', EXIT)
    L('Win'); I('LDY', 0x83); I('CALZ', 0xBC); I('LDI', 'A', 7); I('LDY', 6); I('JP', 'React')
    L('Lose'); I('LDY', 0x9E); I('CALZ', 0xBC); I('LDI', 'A', 8); I('LDY', 3)
    L('React'); I('LDI', 'B', 5); I('PSET', 0x08); I('JP', 0x08A9)
    L('Table'); I('CALZ', 0x40); I('LDX', LC); I('CALL', S['Back']); I('LDX', RC); I('CALL', S['Back'])
    I('CALZ', 0xEF); I('LDX', 0x84); I('CPI', 'MX', 0); I('CALZ', 0xF5); I('LDX', ARW + 2)   # arrow: P2 copy raised 1 px
    if baby:
        I('JPNZ', 'tR'); I('CALL', 'ArrL'); I('JP', 'Baby'); L('tR'); I('CALL', 'ArrR')
        L('Baby'); I('FAN', 'A', 8); I('CALZ', 0xF5); I('LDX', BABYPOS); I('JPNZ', 'bR')
        I('LDI', 'B', 8); I('JP', S['PairA'])
        L('bR'); I('PSET', BABY_R >> 8); I('JP', BABY_R & 0xFF)
        L('Look'); I('CALL', 'Baby'); I('CALZ', 0x56); I('LDX', 0x20); I('CALZ', 0x3C); I('RET')
    else:
        I('JPNZ', 'ArrR')
    L('ArrL'); [I('LBPX', c) for c in ARROW_L[:5]]; I('RETD', ARROW_L[5])     # 6 columns (outer blank ones skipped)
    L('ArrR'); [I('LBPX', c) for c in ARROW_L[::-1][:5]]; I('RETD', ARROW_L[::-1][5])
    L('FaceOf'); I('LD', 'A', 'MX'); I('LDX', 0x80); I('LDXL', 'A'); I('LD', 'A', 'MX'); I('RET')
    return P

def halves(cols): return [[('LBPX', c) for c in cols[:3]] + [('RETD', cols[3])], [('LBPX', c) for c in cols[4:7]] + [('RETD', cols[7])]]
def big_tile(W, code):
    t = (code & 0x7F) + 3; a = 0x1000 + 16 * t; return [W[a + k] & 0xFF for k in range(16)]

def build(src, tiles_src, outp, lst=None, baby=True, ref=_P.rom('P2J.orig.bin')):
    W0 = load(src); T = load(tiles_src); R = load(ref)
    W, flo, fhi, _ = repack(W0, {1, 7}); assert (flo, fhi) == (HEARTS, 0x0E59)
    sw, S, sl = assemble(sub_program(), SUB); assert SUB + len(sw) - 1 <= SUBEND, len(sw)
    words, labels, listing = assemble(program(baby, S), ORG)
    n = len(words); assert ORG + n - 1 <= END, f'code too long: {n} words, room {END-ORG+1}'
    checks = list(range(0x0600, 0x06FF + 1)) + list(range(0x0900, 0x0906)) + list(range(0x0CF2, 0x0D00)) + \
             list(range(0x0E00, 0x0E5A)) + list(range(0x0E7D, 0x0F00)) + list(range(0x01F7, 0x0200)) + list(range(0x0500, 0x0520))
    for a in checks:
        if a == 0x0CF7: continue                                  # score 'VS' glyph: differs in translations, read below
        assert W0[a] == R[a], f'{src}: 0x{a:04X} differs from P2J - not a build this patch knows'
    out = list(W)
    for i, w in enumerate(words): out[ORG + i] = w
    for a in range(ORG + n, END + 1): out[a] = 0xFFF
    for i, w in enumerate(sw): out[SUB + i] = w
    for a in range(SUB + len(sw), SUBEND + 1): out[a] = 0xFFF
    listing += ['', '; page 06 free words'] + sl
    face, heart, vs = W0[0x0CF2] & 0xFF, W0[0x0CF4] & 0xFF, W0[0x0CF7] & 0xFF
    score = [('LDX', 0x90), ('LBPX', face), ('LBPX', 0xFF), ('LBPX', heart), ('LBPX', 0xFF),
             ('LDPX', 'MX', 'A'), ('LDPXI', 0), ('LBPX', vs), ('LDPX', 'MX', 'B'), ('LDPXI', 0), ('RETD', 0xFF)]
    place(out, W0, P_OFFS, OFFS, 0x0900, 0x0905, lambda w, a: True, 'shape offset (P2: unused GameRound)', listing)
    place(out, W0, score, SCORE, 0x0CF2, 0x0CFF, lambda w, a: True, 'score screen (stock template, only the stock game used it)', listing)
    place(out, W, P_HEARTS, HEARTS, 0x0E52, 0x0E59, lambda w, a: w == 0xFFF, 'intro hearts', listing)
    for a in range(0x0E7D, 0x0F00): assert out[a] == W0[a]
    slot = lambda w, a: w >> 8 == 1 and (a & 0xF) >= 0xB
    tc = lambda gid: [T[0x1600 + 8 * gid + k] & 0xFF for k in range(8)]
    chunks = {}
    for s in range(4):
        for page, gid in ((0x0A, 0x3C + s), (0x0B, 0x35 + s)):
            h = halves(tc(gid)); chunks[(page, 2 * s)] = h[0]; chunks[(page, 2 * s + 1)] = h[1]
    for r, gid in ((8, 0x17), (0xA, 0x30)):
        h = halves(tc(gid)); chunks[(0x0B, r)] = h[0]; chunks[(0x0B, r + 1)] = h[1]
    if baby:
        cols = big_tile(W0, 0x00)[4:12]                          # P2 baby, 'no' pose (pose 0), looking left
        h = halves(cols); chunks[(0x0A, 8)] = h[0]; chunks[(0x0A, 9)] = h[1]
        right = cols[::-1]
        place(out, W0, [('LBPX', c) for c in right[:7]] + [('RETD', right[7])], BABY_R, 0x01F7, 0x01FF,
              lambda w, a: w == 0xFFF, 'baby looking right (free words)', listing)
    for (pg, r), prog in sorted(chunks.items()):
        a = pg << 8 | r << 4 | 0xB
        place(out, W0, prog, a, a, a + 4, slot, f'slot page {pg:02X} row {r:X}', listing)
    for g in (0x26, 0x27): assert [W0[0x1600 + 8 * g + k] for k in range(8)] == [R[0x1600 + 8 * g + k] for k in range(8)]
    open(outp, 'wb').write(bytes(b for w in out for b in (w >> 8, w & 0xFF)))
    if lst: open(lst, 'w').write('\n'.join(listing) + '\n')
    return n, len(sw)
if __name__ == '__main__':
    a = sys.argv[1:]; baby = 'nobaby' not in a; a = [x for x in a if x != 'nobaby']
    n, s = build(a[0], a[1], a[2], a[3] if len(a) > 3 else None, baby)
    print(f'{n} words in the game area ({END-ORG+1-n} left), {s} of 34 free words used')
