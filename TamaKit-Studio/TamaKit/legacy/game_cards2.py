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


P_OFFS = [('LDX', 0x10), ('LDPX', 'A', 'MX'), ('ADD', 'A', 'MX'), ('label', 'm1'), ('ADDI', 'A', 0xD), ('JPC', 'm1'), ('RET',)]
P_SCORE = [('LDX', 0x90), ('LBPX', 0x18), ('LBPX', 0xFF), ('LBPX', 0x1D), ('LBPX', 0xFF),
           ('LDPX', 'MX', 'A'), ('LDPXI', 0), ('LBPX', 0x0F), ('LDPX', 'MX', 'B'), ('LDPXI', 0), ('RETD', 0xFF)]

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
