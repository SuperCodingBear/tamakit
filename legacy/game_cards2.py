# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Card-match minigame v4 for Tamagotchi P1 (Japanese original).
Changes from v3: no arrow under the cards; the stock menu arrow (small gfx 0x26 left / 0x27 right) sits between the cards
and flips with A. Cards are 8x12 and centred vertically (screen rows 2-13), shapes centred inside.
Variant BABY=1: the baby (Babytchi side tile) sits under the arrow and looks left/right while you choose, looks at your
card when it is revealed (left) and at the CPU card (right) when that flips. Each round ends with the pet's stock
reaction (happy + round-won jingle / angry + round-lost jingle), exactly like the stock game. Idle timeout exits silently.
usage: python3 game_cards2.py P1J.orig.bin out.bin [listing.txt] [nobaby]"""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import asm6200
from asm6200 import assemble
from dis import load
from overlay_repack import repack
_old = asm6200.enc
def enc2(op, a, labels, here):
    R = asm6200.R
    if op == 'ADD': return 0xA80 | R[a[0]] << 2 | R[a[1]]
    if op == 'SUB': return 0xAA0 | R[a[0]] << 2 | R[a[1]]
    if op == 'LDXL': return 0xE88 | R[a[0]]
    if op == 'RSTC': return 0xF5E
    if op == 'ADCXH': return 0xA00 | (a[0] & 0xF)
    return _old(op, a, labels, here)
asm6200.enc = enc2

ORG, END = 0x0624, 0x06E4
NO, BACK_TO_MENU, EXIT = 0x061E, 0x0622, 0x06FE
OFFS, SCORE, WEIGHT, WSTUB, HEARTS = 0x0900, 0x0CF5, 0x0BFC, 0x02FC, 0x0E52
LC, RC, ARW, BABYPOS = 0x04, 0x2C, 0x18, 0x98       # left card x=2, right card x=22, arrow x=12 (top half), baby x=12 (bottom half)

def program(baby):
    P = []
    L = lambda n: P.append(('label', n))
    I = lambda *x: P.append(x)
    L('Game'); I('CALZ', 0xB3); I('JPNZ', BACK_TO_MENU)
    L('Again'); I('CALZ', 0xFB); I('JPNZ', NO)
    I('LDI', 'A', 2); I('LDYP', 'A'); I('LDY', 0x09); I('CPI', 'MY', 0); I('JPNZ', NO)
    I('LDX', 0x82); I('LDPXI', 5); I('LDPXI', 0); I('LDPXI', 0)        # M82 rounds, M83 wins, M84 selected card
    I('CALL', 'Table')
    I('CALZ', 0xEF); I('LDX', 0x90); I('PSET', 0x0E); I('CALL', HEARTS)
    I('LDY', 0xD6); I('CALZ', 0xBC)
    I('CALZ', 0xDE); I('CALZ', 0x56); I('LDX', 0x0D); I('CALZ', 0x3C)
    I('LDI', 'B', 0xC); I('PSET', 0x05); I('CALL', 0x0500)        # hearts slide away, table slides in
    L('Input'); I('CALL', 'Table')                                   # redraw also resets the display base
    if not baby: I('CALZ', 0x56)
    I('CALZ', 0xEF); I('LDX', 0x57); I('LDI', 'MX', 0xF)
    L('Wait')
    if baby: I('LDI', 'A', 0xF); I('LDXP', 'A'); I('LDX', 0x21); I('LD', 'A', 'MX'); I('CALL', 'Baby'); I('CALZ', 0x56)   # look left/right: clock timer 0xF21 bit 3 (1 Hz) = 0.5 s each way
    I('CALZ', 0x21)
    I('FAN', 'B', 1); I('JPNZ', 'Quit')
    I('LDX', 0x57); I('CPI', 'MX', 0); I('JPZ', EXIT)              # idle timeout: leave silently
    I('FAN', 'B', 4); I('JPZ', 'NoA')
    I('CALZ', 0xBB); I('LDX', 0x84); I('XORI', 'MX', 1); I('JP', 'Input')
    L('NoA'); I('FAN', 'B', 2); I('JPZ', 'Wait'); I('CALZ', 0xBB)
    I('LDX', 0x5A); I('LD', 'A', 'MX'); I('LDX', 0x85); I('LD', 'MX', 'A'); I('ANDI', 'MX', 1)   # M85 CPU pick
    I('PSET', 0x09); I('CALL', OFFS)
    I('LD', 'B', 'MX'); I('ADD', 'B', 'B'); I('LDX', 0x10); I('ADD', 'B', 'MX')
    I('LDX', 0x80); I('LD', 'MX', 'B'); I('ADD', 'A', 'MX'); I('LDX', 0x81); I('LD', 'MX', 'A')   # M80/M81 shapes
    I('CALZ', 0x40)
    I('CALZ', 0xEF); I('LDX', 0x84); I('CALL', 'FaceOf'); I('LDX', LC); I('CALL', 'Card')
    I('LDX', RC); I('CALL', 'Back')
    if baby: I('LDI', 'A', 0); I('CALL', 'Look')                    # look at your card
    else: I('CALZ', 0x56); I('LDX', 0x20); I('CALZ', 0x3C)
    I('CALZ', 0xEF); I('LDX', 0x85); I('CALL', 'FaceOf'); I('LDX', RC); I('CALL', 'Card')
    if baby: I('LDI', 'A', 8); I('CALL', 'Look')                    # look at the CPU card
    else: I('CALZ', 0x56); I('LDX', 0x20); I('CALZ', 0x3C)
    I('CALZ', 0xEF); I('LDX', 0x84); I('LD', 'A', 'MX'); I('LDX', 0x85); I('CP', 'A', 'MX'); I('JPNZ', 'Miss')
    I('LDX', 0x83); I('ADDI', 'MX', 1); I('CALL', 'Win'); I('JP', 'Next')
    L('Miss'); I('CALL', 'Lose')
    L('Next'); I('LDX', 0x82); I('ADDI', 'MX', 0xF); I('JPNZ', 'Input')
    I('LDX', 0x83); I('LD', 'A', 'MX'); I('LDI', 'B', 5); I('SUB', 'B', 'A')
    I('PSET', 0x0C); I('CALL', SCORE); I('LDY', 0xE5); I('CALZ', 0xBC)
    I('CALZ', 0xDE); I('CALZ', 0x56); I('LDX', 0x52); I('CALZ', 0x3C)
    I('CALZ', 0xEF); I('LDX', 0x83); I('CPI', 'MX', 3); I('JPC', 'Lost')
    I('LDX', 0x41); I('PSET', 0x0C); I('CALL', 0x0CE5); I('CALL', 'Win'); I('JP', 'Wt')
    L('Lost'); I('CALL', 'Lose')
    L('Wt'); I('PSET', 0x02); I('CALL', WSTUB); I('RSTD'); I('CALL', 0x06E5)   # weight -1 (BCD), clamp
    I('LDX', 0x29); I('FAN', 'MX', 1); I('JPNZ', 'Quit')
    I('PSET', 0x0F); I('CALL', 0x0F00); I('JPZ', 'Again')
    L('Quit'); I('CALZ', 0xBB); I('JP', EXIT)
    L('Win'); I('LDY', 0x83); I('CALZ', 0xBC); I('LDI', 'A', 7); I('LDY', 6); I('JP', 'React')
    L('Lose'); I('LDY', 0x9E); I('CALZ', 0xBC); I('LDI', 'A', 8); I('LDY', 3)
    L('React'); I('LDI', 'B', 5); I('PSET', 0x08); I('JP', 0x08A9)
    L('Table'); I('CALZ', 0x40); I('LDX', LC); I('CALL', 'Back'); I('LDX', RC); I('CALL', 'Back')
    I('CALZ', 0xEF); I('LDX', 0x84); I('LD', 'A', 'MX'); I('ADDI', 'A', 6); I('LDI', 'B', 2); I('LDX', ARW)
    if baby:
        I('CALL', 'DG')                                            # baby (any facing; Wait animates it)
        L('Baby'); I('LDX', BABYPOS); I('FAN', 'A', 8); I('LDI', 'A', 0xE); I('LDI', 'B', 0); I('JPZ', 'DG')
        I('LDI', 'A', 8); I('LDI', 'B', 2); I('JP', 'DG')
    else:
        I('JP', 'DG')
    if baby: L('Look'); I('CALL', 'Baby'); I('CALZ', 0x56); I('LDX', 0x20); I('CALZ', 0x3C); I('RET')
    L('Back'); I('LDI', 'A', 7); I('LDI', 'B', 1)                    # 0x17 back top
    L('Card'); I('PUSH', 'A'); I('CALL', 'DG'); I('POP', 'A'); I('RSTC'); I('ADCXH', 7)   # X: pos+0x10 -> pos+0x80
    I('ADDI', 'A', 9); I('LDI', 'B', 3)                              # bottom = top - 7: 0x17->0x30, 0x3C+s->0x35+s
    L('DG'); I('PUSH', 'A'); I('CALZ', 0xF5); I('POP', 'A'); I('PSET', 0x07); I('JP', 0x07A5)   # XP=1 via stock helper (it uses A)
    L('FaceOf'); I('LD', 'A', 'MX'); I('LDX', 0x80); I('LDXL', 'A'); I('LD', 'A', 'MX'); I('ANDI', 'A', 3); I('ADDI', 'A', 0xC); I('LDI', 'B', 3); I('RET')
    return P

P_OFFS = [('LDX', 0x10), ('LDPX', 'A', 'MX'), ('ADD', 'A', 'MX'), ('label', 'm1'), ('ADDI', 'A', 0xD), ('JPC', 'm1'), ('RET',)]
P_SCORE = [('LDX', 0x90), ('LBPX', 0x18), ('LBPX', 0xFF), ('LBPX', 0x1D), ('LBPX', 0xFF),
           ('LDPX', 'MX', 'A'), ('LDPXI', 0), ('LBPX', 0x0F), ('LDPX', 'MX', 'B'), ('LDPXI', 0), ('RETD', 0xFF)]
P_WSTUB = [('LDX', 0x46), ('SETD',), ('PSET', 0x0B), ('JP', 0x0BFC)]
P_WEIGHT = [('ADDI', 'MX', 9), ('INCX',), ('ADCI', 'MX', 9), ('RET',)]
P_HEARTS = [('LBPX', b) for b in (0xFF, 0x1C, 0xFF, 0x1C, 0x1D, 0xFF, 0x1D)] + [('RETD', 0xFF)]

SHAPES = {0: ['####', '####', '####', '####'], 1: ['.##.', '#..#', '#..#', '.##.'],
          2: ['.##.', '.##.', '####', '####'], 3: ['#..#', '.##.', '.##.', '#..#']}
def card(inner):          # 12 rows: frame + 10 inner rows
    return ['.######.'] + ['#' + r + '#' for r in inner] + ['.######.']
def gfx(W0):
    G = {}
    for s, sh in SHAPES.items():
        c = card(['......'] * 3 + ['.' + r + '.' for r in sh] + ['......'] * 3)
        G[0x3C + s] = ['........'] * 2 + c[:6]
        G[0x35 + s] = c[6:] + ['........'] * 2
    c = card(['#.#.#.' if i % 2 == 0 else '.#.#.#' for i in range(10)])
    G[0x17] = ['........'] * 2 + c[:6]; G[0x30] = c[6:] + ['........'] * 2
    t = (0x05 & 0x7F) + 3; a = 0x1000 + 16 * t                      # Babytchi side tile (stock pose 0, faces left)
    cols = [W0[a + k] & 0xFF for k in range(4, 12)]
    rows = lambda cs: [''.join('#' if cs[x] >> y & 1 else '.' for x in range(8)) for y in range(8)]
    G[0x0E] = rows(cols); G[0x28] = rows(cols[::-1])
    return G

def place(out, W, prog, org, lo, hi, expect, name, listing):
    w, _, l = assemble(prog, org)
    assert org + len(w) - 1 <= hi, (name, len(w))
    for a in range(lo, hi + 1): assert expect(W[a], a), (name, hex(a), hex(W[a]))
    for i, x in enumerate(w): out[org + i] = x
    listing += ['', f'; {name}'] + l
def build(src, outp, lst=None, baby=True):
    W0 = load(src)
    W, flo, fhi, _ = repack(W0, {1, 7}); assert (flo, fhi) == (HEARTS, 0x0E59)
    words, labels, listing = assemble(program(baby), ORG)
    n = len(words); assert ORG + n - 1 <= END, f'code too long: {n} words, room {END-ORG+1}'
    out = list(W)
    for i, w in enumerate(words): out[ORG + i] = w
    for a in range(ORG + n, END + 1): out[a] = 0xFFF
    assert W0[0x06FE] == 0xFFF and W0[0x06FF] == 0xFFF
    out[0x06FE] = 0xE45; out[0x06FF] = 0x017
    place(out, W0, P_OFFS, OFFS, 0x0900, 0x0905, lambda w, a: True, 'shape offset', listing)
    place(out, W0, P_SCORE, SCORE, 0x0CF5, 0x0CFF, lambda w, a: True, 'score screen', listing)
    place(out, W0, P_WSTUB, WSTUB, 0x02FC, 0x02FF, lambda w, a: w == 0xFFF, 'weight stub (free words)', listing)
    place(out, W0, P_WEIGHT, WEIGHT, 0x0BFC, 0x0BFF, lambda w, a: w == 0xFFF, 'weight -1', listing)
    place(out, W, P_HEARTS, HEARTS, 0x0E52, 0x0E59, lambda w, a: w == 0xFFF, 'intro hearts', listing)
    for a in range(0x0E7D, 0x0F00): assert out[a] == W0[a]
    for gid, rows in gfx(W0).items():
        if not baby and gid in (0x0E, 0x28): continue
        base = 0x1600 + 8 * gid
        assert all((W0[base + k] & 0xF00) == (0x900 if k < 7 else 0x100) for k in range(8)), hex(gid)
        for x in range(8):
            out[base + x] = (0x900 if x < 7 else 0x100) | sum(1 << y for y in range(8) if rows[y][x] == '#')
    open(outp, 'wb').write(bytes(b for w in out for b in (w >> 8, w & 0xFF)))
    if lst: open(lst, 'w').write('\n'.join(listing) + '\n')
    return n, labels
if __name__ == '__main__':
    a = sys.argv[1:]
    baby = 'nobaby' not in a; a = [x for x in a if x != 'nobaby']
    n, labels = build(a[0], a[1], a[2] if len(a) > 2 else None, baby)
    print(f'{n} words, {END-ORG+1-n} left')
