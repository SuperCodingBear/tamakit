"""Slot machine minigame for Tamagotchi P1 (Japanese original), replacing the stock left/right game.
Three reels in card-style windows, already spinning when the screen slides in. B stops the next reel (left to
right); each reel coasts 1-2 more symbols after the press. A unused. C (no backing out) or 15 s idle: the remaining reels stop by themselves without clicks, the result plays, then a silent exit.
One spin per play: no match = angry; pair = +1 happy heart (two skulls: -1 heart, angry); three of a kind = +2; 777 = all hearts full
(evolution fanfare); three skulls = all happy hearts emptied (death beeps), then the game ends and the pet calls for attention. Weight -1 per play, stock replay flow.
Reel strip (same on every reel, index = RAM value): 0 seven, 1 cake, 2 skull, 3 BAR, 4 heart.
Graphics: 10 glyphs (window top / bottom for each symbol), looked up through RETD entries in the never-read state
0xB-0xF slots of the character table (page 0A rows 0-4: column B = top glyph id, column C = bottom glyph id).
usage: python3 game_slots.py P1J.orig.bin|P2J.orig.bin out.bin [listing] [p2]"""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import game_cards_en                       # extra encodings (JPBA, ORI, ...)
import game_cards2 as G
from game_cards2 import assemble, load, repack, place
A = G.asm6200; _enc = A.enc
def enc4(op, a, labels, here):
    R = A.R
    if op == 'LDYL': return 0xE98 | R[a[0]]
    if op == 'CPYL': return 0xA70 | (a[0] & 0xF)
    if op == 'LDPY': return 0xEF0 | R[a[0]] << 2 | R[a[1]]
    return _enc(op, a, labels, here)
A.enc = enc4
assert enc4('LDPY', ('B', 'MY'), {}, 0) == 0xEF7 and enc4('LDPY', ('A', 'MY'), {}, 0) == 0xEF3

PROFILES = {
 'P1': dict(ORG=0x0624, END=0x06E4, NO=0x061E, BACK=0x0622, EXIT=0x06FE, HUNGER=0x0CE5, WCLAMP=0x06E5, BODY=0x0CF5, SUB=None),
 'P2': dict(ORG=0x0606, END=0x06C4, NO=0x0600, BACK=0x0604, EXIT=None, HUNGER=0x0CE2, WCLAMP=0x06C5, BODY=0x0CF2, SUB=0x06DE),
}
PR = PROFILES['P1']
ORG, END = 0x0624, 0x06E4
NO, BACK_TO_MENU, EXIT = 0x061E, 0x0622, 0x06FE
WSTUB, WEIGHT, HEARTS = 0x02FC, 0x0BFC, 0x0E52
SEVEN, SKULL = 0, 2
NSYM = 5                                     # symbols on each reel strip
STEP_TICKS = 1                               # reel step: about 0.3 s, the fastest a full redraw allows


SYMBOLS = {   # 6 x 8, shown in the window at screen rows 4-11; strip order 7, cake, skull, BAR, heart
 0: ['######', '######', '....##', '...##.', '..###.', '..##..', '.###..', '.##...'],   # 7
 1: ['...#..', '...#..', '.####.', '#....#', '######', '#....#', '######', '......'],   # cake
 2: ['.####.', '######', '#.##.#', '#.##.#', '######', '.####.', '.#..#.', '......'],   # skull
 3: ['######', '######', '......', '######', '######', '......', '######', '######'],   # BAR
 4: ['......', '##..##', '######', '######', '######', '.####.', '..##..', '......'],   # heart
}
P_BODY = [('LBPX', 0x00), ('LBPX', 0xFF), ('LBPX', 0x81), ('ADCXH', 1), ('LBPX', 0x81), ('ADCXH', 1), ('LBPX', 0x81),
          ('ADCXH', 1), ('LBPX', 0x81), ('LBPX', 0xFF), ('RETD', 0x00)]                          # 0x0CF5: one screen half of the frame
P_INIT = {   # page 0B state 0xB-0xF slots: reel start positions from the clock and the 36 Hz counter, each 0-5
 0x0B0B: [('LDX', 0x10), ('LD', 'A', 'MX'), ('CALL', 0x1B), ('LDX', 0x80), ('JP', 0x2B)],        # reel 1: seconds units mod 5
 0x0B1B: [('label', 'm'), ('CPI', 'A', 5), ('JPC', 0x1F), ('ADDI', 'A', 0xB), ('JP', 'm'), ('RET',)],   # A mod 5
 0x0B2B: [('LDPX', 'MX', 'A'), ('LDX', 0x5A), ('LD', 'A', 'MX'), ('CALL', 0x1B), ('JP', 0x3B)],  # reel 2: 36 Hz counter mod 5
 0x0B3B: [('LDX', 0x81), ('LDPX', 'MX', 'A'), ('LDX', 0x11), ('LD', 'A', 'MX'), ('JP', 0x4B)],   # reel 3: seconds tens...
 0x0B4B: [('CALL', 0x1B), ('LDX', 0x82), ('LDPX', 'MX', 'A'), ('JP', 0x5B)],                     # ...mod 5
 0x0B5B: [('LDPXI', 0), ('LDPXI', 0), ('RET',)],                                                 # 0 reels stopped, no coast
}
TOP_IDS = [0x3C, 0x3D, 0x3E, 0x3F, 0x35, 0x36]
BOT_IDS = [0x37, 0x38, 0x0E, 0x17, 0x28, 0x30]
def window(sym):     # row 0 / row 15 carry the outer box line; screen rows 2-13 the reel window
    rows = ['.######.', '#......#'] + ['#' + r + '#' for r in sym] + ['#......#', '.######.']
    return ['########', '........'] + rows[:6], rows[6:] + ['........', '########']

