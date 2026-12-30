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
from game_cards2 import assemble, load, repack, place, P_OFFS, P_SCORE
ORG, END, NO, BACK_TO_MENU, EXIT = G.ORG, G.END, G.NO, G.BACK_TO_MENU, G.EXIT
OFFS, SCORE, WEIGHT, WSTUB, HEARTS = G.OFFS, G.SCORE, G.WEIGHT, G.WSTUB, G.HEARTS
LC, RC, ARW, BABYPOS = G.LC, G.RC, G.ARW, G.BABYPOS
# helper slots, page 0A, rows 4-8 (step = row*16 + 0xB, 5 words each)
PAIRA, PAIRB, FACEOF, DISC, SHOW = 0x0A4B, 0x0A5B, 0x0A6B, 0x0A7B, 0x0A8B
def lo(a): return a & 0xFF


def pair(page):   # B = row: draw tile halves at rows B and B+1 (step row*16+0xB), XP=1, X = VRAM position
    return [('label', 'p'), ('LDI', 'A', 0xB), ('CALL', 'tr'), ('ADDI', 'B', 1), ('label', 'tr'), ('PSET', page), ('JPBA',)]
P_FACEOF = [('LD', 'A', 'MX'), ('LDX', 0x80), ('LDXL', 'A'), ('LD', 'A', 'MX'), ('RET',)]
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

