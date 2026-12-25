# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Step 3 of the P1 all-in-one ROM: game picker with stage unlocks + Higher/Lower, Card Match (baby), Slots,
next to the stock left/right game. Builds on combo_p1 (16 KB, two eggs, data tables moved to bank 1).
Free bank-0 chunks after the table move: 098F-09FF, 0A06-0ABC, 0B04-0BE7, 0C04-0C78, 0D04-0D7C.
usage: python3 combo_games.py out.bin [listing]"""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import _paths as _P
import combo_p1 as CP
import game_slots as GS                      # encodings (LDYL, CPYL, LDPY), symbols, window()
import game_cards_en                         # JPBA, ORI encodings
import game_slots_en                         # ADCXL encoding
import asm6200 as AS
from game_cards2 import load, repack, P_SCORE, P_OFFS, P_HEARTS
from link6200 import link

NO, BACK, EXIT = 0x061E, 0x0622, 0x0517
HUNGER, WCLAMP, HEARTS = 0x0CE5, 0x06E5, 0x0E52
STOCK_GAME = 0x0624
SOUNDSTART, KEYSOUND = 0x01EC, 0x02C3
GAMES = [STOCK_GAME, 'HL', 'Card', 'Slots']   # menu order
HS_TICKS = 8                # hi-lo waiting noise: extra wait so it repeats at the stock game's pace (~0.36 s)
CARD_SRC = _P.DERIVED + '/TamagotchiP1J_CardMatch_v4_baby.bin'
CHUNKS = {'C9': (0x098F, 0x09FF), 'CA': (0x0A06, 0x0ABC), 'CB': (0x0B04, 0x0BE7), 'CC': (0x0C04, 0x0C78),
          'CD1': (0x0D04, 0x0D0F), 'CD2': (0x0D50, 0x0D7C)}
# graphics
CARD_PAGE = 0x0D            # card tiles: shape s bottom at row s+1 col 0; back top r1 c8, back bottom r2 c8, baby L r3 c8, baby R r4 c8
SLOT_ROW0 = 0xA             # bank-1 page 1C rows A-E: symbol s = [top-left, top-right, bottom-left, bottom-right]
ICON_LR = (0x1C, 0xF)       # bank-1 page 1C row F: left/right game icon (TL, TR, BL, BR)
ICON_HL = (0x1E, 0xE8)      # bank-1 page 1E 0xE8-0xF7: higher/lower icon
RFS_PAGE = 0x1C             # remote fetch for page 1C (new); page 1E uses the table stub of page 0B (RF[0x0B])
ENTRY_S = 0x1C99            # bank-1 entry for RF_S (4 words)

def I(*x): return x
def L(n): return ('label', n)

def shared():
    return {
     'Disc': [L('Disc'), I('LDI', 'A', 2), I('LDYP', 'A'), I('LDY', 0x09), I('CPI', 'MY', 0), I('RET')],
     'Intro': [L('Intro'), I('CALZ', 0xEF), I('LDX', 0x90), I('PSET', 0x0E), I('CALL', HEARTS & 0xFF), I('LDY', 0xD6),
               L('Show'), I('CALZ', 0xBC), I('CALZ', 0xDE), I('CALZ', 0x56), I('RET')],
     'React': [L('WinY'), I('CALZ', 0xBC), I('LDI', 'A', 7), I('LDY', 6), I('JP', 'React'),
               L('LoseY'), I('CALZ', 0xBC), I('LDI', 'A', 8), I('LDY', 3),
               L('React'), I('LDI', 'B', 5), I('PSET', 0x08), I('JP', 0xA9)],
     'Lose1': [L('Lose1'), I('LDX', 0x41), I('ADDI', 'MX', 0xC), I('JPC', 'l1r'), I('LDI', 'MX', 0), L('l1r'), I('RET')],
     'Weight': [L('Weight'), I('CALZ', 0xEF), I('LDX', 0x46), I('SETD'), I('ADDI', 'MX', 9), I('INCX'), I('ADCI', 'MX', 9), I('RSTD'), I('JP', WCLAMP)],
     'Quit': [L('Quit'), I('CALZ', 0xBB), I('JP', EXIT)],
     'RFS': [L('RFS'), I('WORD', 0xFCA), I('WORD', 0xF57), I('PSET', 0x10 | ENTRY_S >> 8 & 0xF), I('JP', ENTRY_S & 0xFF)],
     'EggSel': [L('EggSel'), I('CALZ', 0x40), I('CALL', 0x0486),                    # egg on screen, arrows either side
               I('LDX', 0x84), I('LDI', 'A', 6), I('LDI', 'B', 2), I('CALL', 'DG'), I('LDX', 0xAC), I('LDI', 'A', 7), I('LDI', 'B', 2), I('CALL', 'DG'),
               I('CALZ', 0x54), I('CALZ', 0x21), I('FAN', 'B', 4), I('JPZ', 'es1'), I('CALZ', 0xBB),
               I('LDX', CP.VAR), I('XORI', 'MX', 2), I('JP', 'EggSel'),
               L('es1'), I('FAN', 'B', 2), I('JPZ', 'EggSel'), I('RET')],
     'DG': [L('DG'), I('PUSH', 'A'), I('CALZ', 0xF5), I('POP', 'A'), I('PSET', 0x07), I('JP', 0xA5)],
    }

LABELS = ['GUESS', 'HI-LO', 'CARDS', 'SLOTS']       # menu names, drawn like MEAL / SNACK (glyph ids 0x50-0x5B)
GLYPH0 = 0x50
def game_menu():
    """Game menu in the style of the meal / snack menu: two names per page, A moves the arrow (the 3rd press
    scrolls to the second page), B plays, C goes back. The last choice is remembered in M0C."""
    g = GLYPH0
    return [
        L('GMenu'), I('CALZ', 0xB3), I('JPNZ', BACK),
        I('CALZ', 0xEF), I('LDI', 'A', 4), I('LDI', 'B', 0xA), I('CALL', SOUNDSTART),     # 4 choices, key repeat as the feed menu
        I('CALZ', 0xCE), I('LBPX', 0x40),
        I('LDM', 'A', 0x0C), I('LDX', 0x75), I('LD', 'MX', 'A'),
        L('gm1'), I('CALL', KEYSOUND), I('JPC', BACK), I('JPZ', 'gmgo'),
        I('CALZ', 0xEF), I('LDX', 0x75), I('LD', 'A', 'MX'), I('LDX', 0x90), I('CPI', 'A', 2), I('JPNC', 'gp2'),
        I('CALL', 'Txt0'), I('JP', 'gp3'),
        L('gp2'), I('CALL', 'Txt1'),
        L('gp3'), I('LDX', 0x75), I('FAN', 'MX', 1), I('LDX', 0x90), I('JPZ', 'gp4'), I('LDX', 0x98),
        L('gp4'), I('LBPX', 0x27),
        I('CALL', 0x0792), I('CALZ', 0x56), I('CALL', 0x0F00), I('JPZ', 'gm1'), I('JP', EXIT),
        L('gmgo'), I('CALZ', 0xEF), I('LDX', 0x75), I('LD', 'A', 'MX'), I('WORD', 0xF8C),      # LD M(0C), A
        I('CPI', 'A', 1), I('JPC', GAMES[0]), I('JPZ', GAMES[1]), I('CPI', 'A', 2), I('JPZ', GAMES[2]), I('JP', GAMES[3]),
        L('Txt0'), I('LBPX', 0xFF), I('LBPX', g), I('LBPX', g + 1), I('LBPX', g + 2), I('LBPX', 0xFF), I('LBPX', g + 3), I('LBPX', g + 4), I('RETD', g + 5),
        L('Txt1'), I('LBPX', 0xFF), I('LBPX', g + 6), I('LBPX', g + 7), I('LBPX', g + 8), I('LBPX', 0xFF), I('LBPX', g + 9), I('LBPX', g + 10), I('RETD', g + 11),
    ]

FONT = {   # 4 x 7 letters in the style of the MEAL / SNACK glyphs (rows 1-7 of the glyph)
 'G': ['.##.', '#..#', '#...', '#.##', '#..#', '#..#', '.###'], 'U': ['#..#', '#..#', '#..#', '#..#', '#..#', '#..#', '.##.'],
 'E': ['####', '#...', '#...', '###.', '#...', '#...', '####'], 'S': ['.##.', '#..#', '#...', '.##.', '...#', '#..#', '.##.'],
 'H': ['#..#', '#..#', '#..#', '####', '#..#', '#..#', '#..#'], 'I': ['###.', '.#..', '.#..', '.#..', '.#..', '.#..', '###.'],
 '-': ['....', '....', '....', '###.', '....', '....', '....'], 'L': ['#...', '#...', '#...', '#...', '#...', '#...', '####'],
 'O': ['.##.', '#..#', '#..#', '#..#', '#..#', '#..#', '.##.'], 'C': ['.##.', '#..#', '#...', '#...', '#...', '#..#', '.##.'],
 'A': ['.##.', '#..#', '#..#', '####', '#..#', '#..#', '#..#'], 'R': ['###.', '#..#', '#..#', '###.', '#.#.', '#..#', '#..#'],
 'D': ['###.', '#..#', '#..#', '#..#', '#..#', '#..#', '###.'], 'T': ['###.', '.#..', '.#..', '.#..', '.#..', '.#..', '.#..'],
}
def label_glyphs(word):   # 5 letters (4 px + 1 px gap) -> 24 columns -> 3 glyphs of 8 columns (glyph data = LBPX x7 + RETD)
    rows = ['.' * 24] + [''.join(FONT[ch][r] + '.' for ch in word)[:24] for r in range(7)]
    cols = [sum(1 << y for y in range(8) if rows[y][x] == '#') for x in range(24)]
    return [[('LBPX', c) for c in cols[8 * k: 8 * k + 7]] + [('RETD', cols[8 * k + 7])] for k in range(3)]

def cards():
    """Card Match and Higher/Lower share one engine (mode in M0B: 0 = cards, 1 = higher/lower).
    Higher/Lower: a digit 1-9 on the left card, the next one hidden under the right card; A = lower, B = higher."""
    LC, RC, ARW, BABYPOS = 0x04, 0x2C, 0x18, 0x98
    main = [
        L('Card'), I('CALZ', 0xEF), I('LDX', 0x0B), I('LDI', 'MX', 0), I('JP', 'cg'),
        L('HL'), I('CALZ', 0xEF), I('LDX', 0x0B), I('LDI', 'MX', 1),
        L('cg'), I('CALZ', 0xB3), I('JPNZ', BACK),
        L('cAgain'), I('CALZ', 0xFB), I('JPNZ', NO), I('CALL', 'Disc'), I('JPNZ', NO),
        I('CALZ', 0xEF), I('LDX', 0x82), I('LDPXI', 5), I('LDPXI', 0), I('LDPXI', 0),
        I('CALL', 'hlR'), I('LDX', 0x80), I('LD', 'MX', 'A'),
        I('CALL', 'Table'), I('CALL', 'Intro'), I('LDX', 0x0D), I('CALZ', 0x3C),
        I('LDI', 'B', 0xC), I('CALL', 0x0500),
        L('Input'), I('CALL', 'Table'),
        I('CALZ', 0xEF), I('LDX', 0x57), I('LDI', 'MX', 0xF),
        L('cWait'), I('LDI', 'A', 0xF), I('LDXP', 'A'), I('LDX', 0x21), I('LD', 'A', 'MX'), I('CALL', 'Baby'), I('CALZ', 0x56),
        I('CALZ', 0x21), I('FAN', 'B', 1), I('JPNZ', 'Quit'),
        I('LDX', 0x57), I('CPI', 'MX', 0), I('JPZ', EXIT),
        I('LDM', 'A', 0x0B), I('CPI', 'A', 0), I('JPNZ', 'hK'),
        I('FAN', 'B', 4), I('JPZ', 'NoA'),
        I('CALZ', 0xBB), I('LDX', 0x84), I('XORI', 'MX', 1), I('JP', 'Input'),
        L('NoA'), I('FAN', 'B', 2), I('JPZ', 'cWait'), I('CALZ', 0xBB),
        I('LDX', 0x5A), I('LD', 'A', 'MX'), I('LDX', 0x85), I('LD', 'MX', 'A'), I('ANDI', 'MX', 1),
        I('CALL', 'Offs'),
        I('LD', 'B', 'MX'), I('ADD', 'B', 'B'), I('LDX', 0x10), I('ADD', 'B', 'MX'),
        I('LDX', 0x80), I('LD', 'MX', 'B'), I('ADD', 'A', 'MX'), I('LDX', 0x81), I('LD', 'MX', 'A'),
        I('CALZ', 0x40),
        I('CALZ', 0xEF), I('LDX', 0x84), I('CALL', 'FaceOf'), I('LDX', LC), I('CALL', 'Face'),
        I('LDX', RC), I('CALL', 'Back'),
        I('LDI', 'A', 0), I('CALL', 'Look'),
        I('CALZ', 0xEF), I('LDX', 0x85), I('CALL', 'FaceOf'), I('LDX', RC), I('CALL', 'Face'),
        I('LDI', 'A', 8), I('CALL', 'Look'),
        I('CALZ', 0xEF), I('LDX', 0x84), I('LD', 'A', 'MX'), I('LDX', 0x85), I('CP', 'A', 'MX'), I('JPNZ', 'Miss'),
        L('Hit'), I('LDX', 0x83), I('ADDI', 'MX', 1), I('LDY', 0x83), I('CALL', 'WinY'), I('JP', 'Next'),
        L('Miss'), I('LDY', 0x9E), I('CALL', 'LoseY'),
        L('Next'), I('CALZ', 0xEF), I('LDX', 0x81), I('LD', 'A', 'MX'), I('LDX', 0x80), I('LD', 'MX', 'A'),
        I('LDX', 0x82), I('ADDI', 'MX', 0xF), I('JPNZ', 'Input'),
        I('LDX', 0x83), I('LD', 'A', 'MX'), I('LDI', 'B', 5), I('SUB', 'B', 'A'),
        I('CALL', 'Score'), I('LDY', 0xE5), I('CALL', 'Show'), I('LDX', 0x52), I('CALZ', 0x3C),
        I('CALZ', 0xEF), I('LDX', 0x83), I('CPI', 'MX', 3), I('JPC', 'Lost'),
        I('LDX', 0x41), I('CALL', HUNGER), I('LDY', 0x83), I('CALL', 'WinY'), I('JP', 'cWt'),
        L('Lost'), I('LDY', 0x9E), I('CALL', 'LoseY'),
        L('cWt'), I('CALL', 'Weight'),
        I('LDX', 0x29), I('FAN', 'MX', 1), I('JPNZ', 'Quit'),
        I('CALL', 0x0F00), I('JPZ', 'GMenu'), I('JP', EXIT),
    ]
    hl = [
        L('hK'), I('LD', 'A', 'B'), I('ANDI', 'A', 6), I('JPZ', 'hS'), I('LDX', 0x84), I('LD', 'MX', 'A'), I('CALZ', 0xBB),
        I('CALL', 'hlR'), I('LDX', 0x80), I('ADD', 'A', 'MX'), I('JPC', 'hw'),
        I('CPI', 'A', 0xA), I('JPC', 'h1'), L('hw'), I('ADDI', 'A', 7),
        L('h1'), I('LDX', 0x81), I('LD', 'MX', 'A'),
        I('LDX', 0x30), I('LDI', 'B', 0), I('CALL', 'DG'), I('LDI', 'A', 8), I('CALL', 'Look'),
        I('CALZ', 0xEF), I('LDX', 0x80), I('LD', 'A', 'MX'), I('LDX', 0x81), I('CP', 'A', 'MX'),
        I('LDX', 0x84), I('JPC', 'hH'), I('CPI', 'MX', 4), I('JP', 'hC'),
        L('hH'), I('CPI', 'MX', 2),
        L('hC'), I('JPZ', 'Hit'), I('JP', 'Miss'),
        L('hS'), I('LDY', 0x97), I('CALZ', 0xBC), I('LDX', HS_TICKS), I('CALZ', 0x3C), I('JP', 'cWait'),           # waiting noise, as in the stock game
        L('hlR'), I('CALZ', 0xEF), I('LDX', 0x5A), I('LD', 'A', 'MX'), I('ANDI', 'A', 7), I('ADDI', 'A', 1), I('RET'),
    ]
    draw = [
        L('Table'), I('CALZ', 0x40), I('LDM', 'A', 0x0B), I('CPI', 'A', 0), I('JPNZ', 'tH'),          # (keeps XP = 1)
        I('LDX', LC), I('CALL', 'Back'), I('LDX', RC), I('CALL', 'Back'),
        I('CALZ', 0xEF), I('LDX', 0x84), I('LD', 'A', 'MX'), I('ADDI', 'A', 6), I('LDI', 'B', 2), I('LDX', ARW), I('CALL', 'DG'),
        L('Baby'), I('FAN', 'A', 8), I('CALZ', 0xF5), I('LDX', BABYPOS), I('LDI', 'B', 3), I('JPZ', 'b1'), I('LDI', 'B', 4),
        L('b1'), I('LDI', 'A', 8), I('JP', 'Pair'),
        L('Look'), I('CALL', 'Baby'), I('CALZ', 0x56), I('LDX', 0x20), I('CALZ', 0x3C), I('RET'),
        L('Back'), I('LDI', 'B', 1), I('LDI', 'A', 8), I('CALL', 'Pair'), I('LDI', 'B', 2), I('LDI', 'A', 8), I('JP', 'Bot'),
        L('Face'), I('ANDI', 'A', 3), I('PUSH', 'A'), I('ORI', 'A', 0xC), I('LDI', 'B', 3), I('CALL', 'DG'), I('POP', 'B'),
        I('ADDI', 'B', 1), I('LDI', 'A', 0),
        L('Bot'), I('RSTC'), I('ADCXH', 7),
        L('Pair'), I('CALL', 'pt'), I('ADDI', 'A', 4), L('pt'), I('PSET', CARD_PAGE), I('JPBA'),
    ]
    tH = [L('tH'), I('CALZ', 0xEF), I('LDX', 0x80), I('LD', 'A', 'MX'), I('LDX', 0x00), I('LDI', 'B', 0), I('CALL', 'DG'),   # stock P2 positions: x = 0 / 24
          I('LDI', 'A', 0), I('JP', 'Baby')]
    face = [L('FaceOf'), I('LD', 'A', 'MX'), I('LDX', 0x80), I('LDXL', 'A'), I('LD', 'A', 'MX'), I('RET')]
    return main, hl, draw, tH, face, [L('Offs')] + P_OFFS, [L('Score')] + P_SCORE


def slots(quiet_timeout=False):
    SEVEN, SKULL, NSYM = 0, 2, 5
    return [
        L('Slots'), I('CALZ', 0xB3), I('JPNZ', BACK),
        L('sAgain'), I('CALZ', 0xFB), I('JPNZ', NO), I('CALL', 'Disc'), I('JPNZ', NO),
        I('CALZ', 0xEF), I('LDI', 'A', 0), I('LDYP', 'A'), I('LDY', 0x80), I('LDX', 0x10),
        L('i1'), I('LD', 'A', 'MX'), I('CPI', 'A', 5), I('JPC', 'i2'), I('ADDI', 'A', 0xB),
        L('i2'), I('LDPY', 'MY', 'A'), I('INCX'), I('CPYL', 2), I('JPNZ', 'i1'),
        I('LDX', 0x5A), I('LD', 'A', 'MX'), I('ANDI', 'A', 3), I('LDPY', 'MY', 'A'),
        I('LDX', 0x83), I('LDPXI', 0), I('LDPXI', 0),
        I('CALZ', 0x40), I('CALL', 'Intro'), I('LDX', 0x0D), I('CALZ', 0x3C),
        I('CALZ', 0xF5), I('RSTC'), I('LDX', 0x00), I('CALL', 'Body'), I('LDX', 0x80), I('CALL', 'Body'),
        I('CALL', 'sDraw'),
        I('LDI', 'B', 0xC), I('CALL', 0x0500),
        I('CALZ', 0xEF), I('LDX', 0x2A), I('LBPX', 0x00), I('CALZ', 0x56),
        I('CALZ', 0xEF), I('LDX', 0x57), I('LDI', 'MX', 0xF),
        L('Loop'), I('LDI', 'A', 0), I('LDYP', 'A'), I('LDY', 0x83), I('LD', 'A', 'MY'), I('CPI', 'A', 3), I('JPZ', 'Done'),
        I('LDYL', 'A'),
        L('adv'), I('CPYL', 3), I('JPZ', 'cst'), I('ADDI', 'MY', 1), I('CPI', 'MY', NSYM), I('JPNZ', 'a2'), I('LDI', 'MY', 0),
        L('a2'), I('INCY'), I('JP', 'adv'),
        L('cst'), I('LDX', 0x84), I('CPI', 'MX', 0), I('JPZ', 'go'), I('ADDI', 'MX', 0xF), I('JPNZ', 'go'), I('LDX', 0x83), I('ADDI', 'MX', 1),
        L('go'), I('CALL', 'sDraw'), I('CALZ', 0x56), I('LDX', 1), I('CALZ', 0x3C),
        I('CALZ', 0x21),                                                      # no C exit while spinning (no backing out)
    ] + ([                                                                   # reordered so the timed-out auto stops
        I('LDX', 0x57), I('FAN', 'B', 1), I('JPZ', 'nc'), I('LDI', 'MX', 0),  # make no beep; C = give up: acts as the
        L('nc'), I('LDX', 0x84), I('CPI', 'MX', 0), I('JPNZ', 'Loop'),      # idle timeout (all reels stop, silent exit)
        I('LDX', 0x57), I('CPI', 'MX', 0), I('JPZ', 'bp'),                   # idle 15 s: stops the next reel by itself
        I('FAN', 'B', 2), I('JPZ', 'Loop'),
        I('LDI', 'MX', 0xF), I('CALZ', 0xBB), L('bp'),                     # B press: idle timer (X = M57) back to 15 s
    ] if quiet_timeout else [
        I('LDX', 0x57), I('CPI', 'MX', 0), I('JPZ', 'bp'),                   # idle 15 s: stops the next reel by itself
        I('FAN', 'B', 2), I('JPZ', 'Loop'),
        L('bp'), I('LDX', 0x84), I('CPI', 'MX', 0), I('JPNZ', 'Loop'),
        I('CALZ', 0xBB),
    ]) + [
        I('LDX', 0x5A), I('LD', 'A', 'MX'), I('ANDI', 'A', 7), I('CPI', 'A', 7), I('JPNC', 'lg'),
        I('ANDI', 'A', 1), I('ADDI', 'A', 3),
        L('lg'), I('ADDI', 'A', 0xE), I('LDX', 0x84), I('LD', 'MX', 'A'),
    ] + ([I('JP', 'Loop')] if quiet_timeout else [
        I('LDX', 0x57), I('CPI', 'MX', 0), I('JPZ', 'Loop'), I('LDI', 'MX', 0xF), I('JP', 'Loop')]) + [   # timed out: stays 0, so
        L('Done'), I('LDX', 0x20), I('CALZ', 0x3C),                         # (XP stays 0)
        I('LDX', 0x57), I('LD', 'A', 'MX'), I('PUSH', 'A'),                  # 0 = finished by timeout / C (reactions reuse M57)
        I('LDX', 0x80), I('LD', 'A', 'MX'), I('LDY', 0x81), I('CP', 'A', 'MY'), I('JPZ', 'e01'),
        I('LDX', 0x82), I('CP', 'A', 'MX'), I('JPZ', 'Pair3'),
        I('LD', 'A', 'MY'), I('CP', 'A', 'MX'), I('JPZ', 'Pair3'),
        I('LDY', 0x9E), I('JP', 'dt'),
        L('e01'), I('LDX', 0x82), I('CP', 'A', 'MX'), I('JPNZ', 'Pair3'),
        I('CPI', 'A', SEVEN), I('JPZ', 'Jack'), I('CPI', 'A', SKULL), I('JPZ', 'Doom'),
        I('LDX', 0x41), I('CALL', HUNGER),
        L('Pair3'), I('CPI', 'A', SKULL), I('JPNZ', 'p2'),
        I('CALL', 'Lose1'), I('LDY', 0x9E), I('JP', 'dt'),
        L('p2'), I('LDY', 0x83), I('LDX', 0x41),
        L('w0'), I('CALL', HUNGER), I('CALL', 'WinY'), I('JP', 'sWt'),
        L('Jack'), I('LDX', 0x41), I('LDI', 'MX', 0xC), I('LDY', 0xAE), I('JP', 'w0'),
        L('Doom'), I('LDX', 0x41), I('LDI', 'MX', 0), I('LDX', 0x5C), I('LDI', 'MX', 2), I('LDY', 0xBF),
        L('dt'), I('CALL', 'LoseY'),
        L('sWt'), I('CALL', 'Weight'),
        I('POP', 'A'), I('CPI', 'A', 0), I('JPZ', EXIT),                      # spin finished by timeout / C: leave quietly
        I('LDX', 0x29), I('FAN', 'MX', 1), I('JPNZ', 'Quit'),
        I('CALL', 0x0F00), I('JPZ', 'GMenu'), I('JP', EXIT),
        L('sDraw'), I('CALZ', 0xF5), I('LDI', 'A', 0), I('LDYP', 'A'), I('LDY', 0x80), I('LDX', 0x06),
        L('d1'), I('LDPY', 'B', 'MY'), I('ADDI', 'B', SLOT_ROW0), I('LDI', 'A', 0), I('CALL', 'RFS'), I('LDI', 'A', 4), I('CALL', 'RFS'),
        I('RSTC'), I('ADCXH', 7), I('LDI', 'A', 8), I('CALL', 'RFS'), I('LDI', 'A', 0xC), I('CALL', 'RFS'),
        I('RSTC'), I('ADCXL', 2), I('ADCXH', 8), I('CPYL', 3), I('JPNZ', 'd1'), I('RET'),
    ], [L('Body')] + GS.P_BODY

def sunfix_block():
    return [L('SunFix')] + [('WORD', 0)] * 12          # filled in after linking (page-local jumps)

ICON_ART = {   # 8 x 16 pictures for the picker
 'LR': ['........', '........', '........', '...##...', '..####..', '.#.##.#.', '...##...', '...##...',
        '........', '..#..#..', '.##..##.', '########', '.##..##.', '..#..#..', '........', '........'],
 'HL': ['........', '...#....', '..###...', '.#####..', '...#....', '...#....', '........', '........',
        '........', '........', '....#...', '....#...', '..#####.', '...###..', '....#...', '........'],
}
def tile_halves(rows):    # 8 x 16 picture -> 4 halves (TL, TR, BL, BR), each 3 LBPX + RETD
    out = []
    for half in (rows[:8], rows[8:]):
        cols = [sum(1 << y for y in range(8) if half[y][x] == '#') for x in range(8)]
        out += [cols[:4], cols[4:]]
    return [[('LBPX', c) for c in h[:3]] + [('RETD', h[3])] for h in out]

def germ(out, labels, chunks):
    """Eating with poop on screen: chance of getting sick = poop count / 32 per meal or snack (sick timer set to 0;
    the stock event check then makes the pet sick). Hook: the shared end of the meal / snack code at 0x0749-0x0750
    calls a bank-1 routine through RFS (page 1C JPBA entry, interrupts off) and then carries on at 0x0752.
    chunks: {'E': entry in page 1C (2 words), 'K1'..'K5': free bank-1 runs}"""
    import link6200 as LK
    blocks = [
        ('E',  [L('g0'), I('JP', 'g')]),
        ('K1', [L('g'), I('LDI', 'A', 0), I('LDXP', 'A'), I('LDX', 0x48), I('FAN', 'MX', 8), I('JPNZ', 'd'),   # already sick: no
                I('LDX', 0x4D), I('LD', 'B', 'MX'), I('LDX', 0x5A), I('LD', 'A', 'MX'), I('JP', 'c')]),          # B = poops, A = 36 Hz counter
        ('K2', [L('c'), I('CP', 'A', 'B'), I('JPNC', 'd'), I('LDX', 0x10), I('FAN', 'MX', 1), I('JPNZ', 'd'), I('JP', 's')]),   # A < B and even second
        ('K4', [L('s'), I('LDI', 'A', 2), I('LDXP', 'A'), I('LDX', 0x0D), I('LBPX', 0x00), I('JP', 's2')]),     # sick timer 0x20D-0x20F = 0
        ('K5', [L('s2'), I('LDI', 'MX', 0), I('JP', 'd2')]),
        ('K3', [L('d'), I('LDI', 'A', 2), I('LDXP', 'A'),                                                        # the 6 stock words moved here:
                L('d2'), I('LDX', 0x48), I('FAN', 'MX', 1), I('JPZ', 'e'), I('INCY'), L('e'), I('RET')]),        # XP = 2, A = 2, Y+1 if M248.0
    ]
    words, lab, listing, used = LK.link(chunks, blocks)
    for a, w in words.items(): assert out[a] == 0xFFF, hex(a); out[a] = w
    g0 = lab['g0']; assert g0 >> 8 == 0x1C
    rfs = labels['RFS']
    import hashlib                      # the stock meal / snack end, checked by hash (no ROM words in the kit)
    assert hashlib.sha256(bytes(b for w in out[0x0749:0x0751] for b in (w >> 8, w & 0xFF))).hexdigest()[:16] == 'cdf4c65a0aa692b2', 'meal / snack end is not the stock code'
    out[0x0749:0x0751] = [0xE10 | g0 >> 4 & 0xF, 0xE00 | g0 & 0xF, 0xE40 | rfs >> 8, 0x400 | rfs & 0xFF, 0x052, 0xFFF, 0xFFF, 0xFFF]
    return listing

def build(outp, lst=None):
    tmp = outp + '.s2'
    CP.build(tmp)
    W0 = load(tmp)
    W, flo, fhi, _ = repack(W0, {1, 7}); assert (flo, fhi) == (HEARTS, 0x0E59)
    out = list(W)
    for a in range(HEARTS, 0x0E5A): assert out[a] == 0xFFF
    w, _, _ = AS.assemble(P_HEARTS, HEARTS)
    for i, x in enumerate(w): out[HEARTS + i] = x
    c_main, c_hl, c_draw, c_tH, c_face, c_offs, c_score = cards()
    s_main, s_body = slots(quiet_timeout=True)
    sh = shared()
    blocks = [('CB', s_main), ('CA', c_main), ('CC', c_hl), ('C9', game_menu()),
              ('CC', c_draw), ('CD1', c_face), ('CD2', c_tH + c_offs + c_score + s_body), ('CA', sunfix_block())]
    for k, ch in (('Weight', 'CB'), ('Lose1', 'CB'), ('Disc', 'CB'), ('DG', 'CB'), ('RFS', 'CB'),
                  ('React', 'CC'), ('Quit', 'CC'), ('Intro', 'C9'), ('EggSel', 'C9')):
        blocks.append((ch, sh[k]))
    words, labels, listing, used = link(CHUNKS, blocks)
    for a in range(0x0980, 0x0E00):
        if any(lo <= a <= hi for lo, hi in CHUNKS.values()): assert out[a] == 0xFFF, hex(a)
    for a, w in words.items(): out[a] = w
    sf = labels['SunFix']
    for i, w in enumerate(game_slots_en.sunfix(sf)): out[sf + i] = w
    assert out[0x08E2] == 0xEA4 and out[0x08E3] == 0xDC0
    out[0x08E2] = 0xE40 | sf >> 8; out[0x08E3] = sf & 0xFF
    assert out[0x06C4] == 0x626 and out[0x06FE] == 0xFFF and out[0x06FF] == 0xFFF   # stock GUESS: after a game -> menu
    out[0x06FE] = 0xE40 | labels['GMenu'] >> 8; out[0x06FF] = labels['GMenu'] & 0xFF; out[0x06C4] = 0x6FE
    es = labels['EggSel']                                                       # old egg-select loop at 0x02F3 -> jump to the new one
    out[CP.EGGSEL] = 0xE40 | es >> 8; out[CP.EGGSEL + 1] = es & 0xFF
    for a in range(CP.EGGSEL + 2, CP.EGGSEL + 12): out[a] = 0xFFF
    assert out[0x0706] == 0xE46 and out[0x0707] == 0x024                      # menu: game icon -> game menu
    out[0x0706] = 0xE40 | labels['GMenu'] >> 8; out[0x0707] = labels['GMenu'] & 0xFF
    # bank-1 RF entry for page 1C
    e = ENTRY_S
    for i, w in enumerate([0x400 | (e + 3) & 0xFF, 0xE40 | CP.BK >> 8, CP.BK & 0xFF, 0xFE8]):
        assert out[e + i] == 0xFFF; out[e + i] = w
    # graphics: slot halves (bank 1, page 1C rows A-E), icons, card tiles (page 0D), card tops (glyphs 3C-3F, both glyph pages)
    def put(addr, prog):
        w, _, _ = AS.assemble(prog, addr)
        for i, x in enumerate(w): assert out[addr + i] == 0xFFF, hex(addr + i); out[addr + i] = x
    for s in range(5):
        top, bot = GS.window(GS.SYMBOLS[s])
        for k, h in enumerate(tile_halves(top + bot)): put(0x1C00 | (SLOT_ROW0 + s) << 4 | 4 * k, h)
    for k, word in enumerate(LABELS):                                           # name glyphs 0x50-0x5B at 0x1880-0x18DF
        for j, gl in enumerate(label_glyphs(word)):
            put(0x1800 + 8 * ((GLYPH0 - 0x40) + 3 * k + j), gl)
    T = load(CARD_SRC)
    tcols = lambda gid: [T[0x1600 + 8 * gid + k] & 0xFF for k in range(8)]
    halves = lambda c: [[('LBPX', x) for x in c[:3]] + [('RETD', c[3])], [('LBPX', x) for x in c[4:7]] + [('RETD', c[7])]]
    card_tiles = {(s + 1, 0): 0x35 + s for s in range(4)}
    card_tiles.update({(1, 8): 0x17, (2, 8): 0x30, (3, 8): 0x0E, (4, 8): 0x28})
    for (r, c), gid in card_tiles.items():
        h = halves(tcols(gid)); put(CARD_PAGE << 8 | r << 4 | c, h[0]); put(CARD_PAGE << 8 | r << 4 | c + 4, h[1])
    for gpage in (0x1600,):                     # glyphs 3C-3F are in page 0x17, shared by both eggs
        for k in range(4):
            base = gpage + 8 * (0x3C + k)
            assert all(out[base + j] & 0xFF == 0 for j in range(8))
            for j in range(8): out[base + j] = (out[base + j] & 0xF00) | (T[0x1600 + 8 * (0x3C + k) + j] & 0xFF)
    germ(out, labels, {'E': (0x1CF0, 0x1CFF), 'K1': (0x1A20, 0x1A2F), 'K2': (0x1A30, 0x1A3F), 'K3': (0x1A40, 0x1A4F),
                       'K4': (0x1A50, 0x1A5F), 'K5': (0x1A60, 0x1A6F)})
    open(outp, 'wb').write(bytes(b for w in out for b in (w >> 8, w & 0xFF)))
    if lst: open(lst, 'w').write('\n'.join(listing) + '\n')
    return used, labels
if __name__ == '__main__':
    used, labels = build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    for ch, n in used.items(): print(ch, n, 'of', CHUNKS[ch][1] - CHUNKS[ch][0] + 1)
