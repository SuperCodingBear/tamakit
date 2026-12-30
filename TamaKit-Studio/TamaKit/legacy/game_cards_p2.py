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
from game_cards2 import assemble, load, repack, place, P_OFFS

ORG, END, SUB, SUBEND = 0x0606, 0x06C4, 0x06DE, 0x06FF
NO, BACK_TO_MENU, WCLAMP = 0x0600, 0x0604, 0x06C5
OFFS, SCORE, HEARTS, HUNGER = 0x0900, 0x0CF2, 0x0E52, 0x0CE2
LC, RC, ARW, BABYPOS = 0x04, 0x2C, 0x18, 0x98
BABY_R = 0x01F7
ARROW_L = [0x08, 0x1C, 0x3E, 0x7F, 0x1C, 0x1C]   # stock left arrow (glyph 26) columns 1-6, moved up one row



def halves(cols): return [[('LBPX', c) for c in cols[:3]] + [('RETD', cols[3])], [('LBPX', c) for c in cols[4:7]] + [('RETD', cols[7])]]
def big_tile(W, code):
    t = (code & 0x7F) + 3; a = 0x1000 + 16 * t; return [W[a + k] & 0xFF for k in range(16)]

