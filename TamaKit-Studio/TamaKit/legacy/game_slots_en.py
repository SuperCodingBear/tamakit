"""Slot machine minigame for the English P1 / P2 builds (Tamagotchi-P1-EN, -P1-JPtoEN, -P2-EN, -P2-A-JPtoEN,
-P2-B-JPtoEN). Same game as the Japanese slot builds (game_slots.py, 5 symbols: 7, cake, skull, BAR, heart).
The English builds have no free glyph slots for the reel windows (the letters use them), so every window tile is split
into two 4-column halves (3 x LBPX + RETD) stored in the never-read state 0xB-0xF slots of the character tables
(pages 0x0A / 0x0B, rows 0-9) and drawn by jumping into them with JPBA:
    page 0B row s = top tile left half of symbol s, row s+5 = top right half
    page 0A row s = bottom tile left half,          row s+5 = bottom right half
The three spare slots (0A row A, 0B rows A, B) hold the discipline check, win reaction and the two-skull penalty.
Reel start positions are set inline (seconds units, seconds tens, 36 Hz counter).
usage: python3 game_slots_en.py ENGLISH_SleepZfix_or_stock.bin out.bin [listing] [p2] [nofix]
   (adds the sleep Z fix; adds the baby sun / puff fix unless 'nofix')"""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import game_slots as GS                     # extra encodings, symbols, frame helpers
import game_cards2 as G
from game_cards2 import assemble, load, repack, place
from game_cards_en import halves

PROFILES = {
 'P1': dict(ORG=0x0624, END=0x06E4, NO=0x061E, BACK=0x0622, HUNGER=0x0CE5, WCLAMP=0x06E5, BODY=0x0CF5,
            SUB=None, INTRO=0x02F3),
 'P2': dict(ORG=0x0606, END=0x06C4, NO=0x0600, BACK=0x0604, HUNGER=0x0CE2, WCLAMP=0x06C5, BODY=0x0CF2,
            SUB=0x06DE, INTRO=None),
}
HEARTS, WSTUB, WEIGHT = 0x0E52, 0x02FC, 0x0BFC
SEVEN, SKULL, NSYM = 0, 2, 5
DISC, WINY, LOSE1 = 0x0AAB, 0x0BAB, 0x0BBB
SUNFIX_HOOK = 0x08E2


def pair(page):   # A = 0xB, B = symbol: draw the halves at rows B and B+5 of page (step row*16+0xB); returns B+5
    t = f't{page:02X}'
    return [('CALL', t), ('ADDI', 'B', 5), ('label', t), ('PSET', page), ('JPBA',)]
_enc5 = GS.A.enc
def enc5(op, a, labels, here):
    if op == 'ADCXL': return 0xA10 | (a[0] & 0xF)
    return _enc5(op, a, labels, here)
GS.A.enc = enc5

def sunfix(org):   # baby sun / puffs at the adult position (same 12 words as apply_baby_overlay_fix.py)
    b = (org & 0xFF) + 8
    return [0x8A9, 0xDF2, 0x700 | b, 0x8A8, 0xDF2, 0x600 | b, 0xE48, 0x0F0, 0xEA4, 0xDC0, 0xE48, 0x0E4]

def tile_bytes(rows): return [sum(1 << y for y in range(8) if rows[y][x] == '#') for x in range(8)]


