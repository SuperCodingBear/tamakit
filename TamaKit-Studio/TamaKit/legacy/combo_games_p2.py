"""P2 all-in-one (two eggs: P2-A-JPtoEN, P2-B-JPtoEN): game menu like the P1 all-in-one with
GUESS (the P1 stock game, copied word for word to 0x0B24-0x0BE4 with its few outside calls re-pointed),
HI-LO (the P2 stock game, untouched at 0x0606), CARDS (with P2's own baby), SLOTS.
usage: python3 combo_games_p2.py out.bin [listing]"""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import combo_p2 as BP
import combo_games as CG
import game_slots as GS
import asm6200 as AS
from game_cards2 import load, repack, P_SCORE, P_OFFS
from game_cards_p2 import big_tile, ARROW_L
from link6200 import link
I, L = CG.I, CG.L
D = BP.D
P1EN = D + 'Tamagotchi-P1-EN.bin'
CARD_SRC = CG.CARD_SRC
NO, BACK, EXIT = 0x0600, 0x0604, 0x0517
HUNGER, WCLAMP, HEARTS = 0x0CE2, 0x06C5, 0x0E52
GUESS, HILO = 0x0B24, 0x0606
CHUNKS = {'C9': (0x098F, 0x09FF), 'CA': (0x0A06, 0x0ABC), 'CB0': (0x0B04, 0x0B1D), 'CC': (0x0C04, 0x0C75),
          'CD': (0x0D04, 0x0D79), 'C6': (0x06DE, 0x06FF), 'C1': (0x01F7, 0x01FF),
          'T2': (0x02FD, 0x02FF), 'T3': (0x03FE, 0x03FF), 'T4': (0x04FE, 0x04FF), 'T5': (0x05FE, 0x05FF),
          'TD': (0x0DFD, 0x0DFF), 'TE': (0x0EFD, 0x0EFF), 'CBf': (0x0BFC, 0x0BFF), 'CCf': (0x0CFA, 0x0CFF), 'CB2': (0x0B20, 0x0B21)}
SLACK = 10
ENTRY_C = None              # filled at build time (bank-1 entries for the card and slot tile pages)

def setup(lay, ent_s, ent_c):
    CG.NO, CG.BACK, CG.EXIT, CG.HUNGER, CG.WCLAMP, CG.HEARTS = NO, BACK, EXIT, HUNGER, WCLAMP, HEARTS
    CG.SOUNDSTART, CG.KEYSOUND = 0x01C5, 0x02CD
    CG.GAMES = [GUESS, HILO, 'Card', 'Slots']
    CG.SLOT_ROW0 = lay['slot'][1]; CG.ENTRY_S = ent_s
    CG.GLYPH0 = 0x40 + 2 * lay['glyph'][1]
    CG.CP = BP                                   # VAR for the egg select
    global ENTRY_C; ENTRY_C = ent_c

def cards(lay):
    """Card Match (same engine as the P1 all-in-one, without the hi-lo mode). Tiles in bank 1 (page lay['card']):
    row r0+s: shape s bottom (A=0,4), top (A=8,C); row r0+4: back top / bottom; row r0+5: baby left / right."""
    LC, RC, ARW, BABYPOS = 0x04, 0x2C, 0x18, 0x98
    cpg, r0, rb, rby = lay['card']
    main = [
        L('Card'), I('CALZ', 0xB3), I('JPNZ', BACK),
        L('cAgain'), I('CALZ', 0xFB), I('JPNZ', NO), I('CALL', 'Disc'), I('JPNZ', NO),
        I('CALZ', 0xEF), I('LDX', 0x82), I('LDPXI', 5), I('LDPXI', 0), I('LDPXI', 0),
        I('CALL', 'Table'), I('CALL', 'Intro'), I('LDX', 0x0D), I('CALZ', 0x3C),
        I('LDI', 'B', 0xC), I('CALL', 0x0500),
        L('Input'), I('CALL', 'Table'),
        I('CALZ', 0xEF), I('LDX', 0x57), I('LDI', 'MX', 0xF),
        L('cWait'), I('LDI', 'A', 0xF), I('LDXP', 'A'), I('LDX', 0x21), I('LD', 'A', 'MX'), I('CALL', 'Baby'), I('CALZ', 0x56),
        I('CALZ', 0x21), I('FAN', 'B', 1), I('JPNZ', 'Quit'),
        I('LDX', 0x57), I('CPI', 'MX', 0), I('JPZ', EXIT),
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
        I('LDX', 0x83), I('ADDI', 'MX', 1), I('LDY', 0x83), I('CALL', 'WinY'), I('JP', 'Next'),
        L('Miss'), I('LDY', 0x9E), I('CALL', 'LoseY'),
        L('Next'), I('CALZ', 0xEF), I('LDX', 0x82), I('ADDI', 'MX', 0xF), I('JPNZ', 'Input'),
        I('LDX', 0x83), I('LD', 'A', 'MX'), I('LDI', 'B', 5), I('SUB', 'B', 'A'),
        I('CALL', 'Score'), I('LDY', 0xE5), I('CALL', 'Show'), I('LDX', 0x52), I('CALZ', 0x3C),
        I('CALZ', 0xEF), I('LDX', 0x83), I('CPI', 'MX', 3), I('JPC', 'Lost'),
        I('LDX', 0x41), I('CALL', HUNGER), I('LDY', 0x83), I('CALL', 'WinY'), I('JP', 'cWt'),
        L('Lost'), I('LDY', 0x9E), I('CALL', 'LoseY'),
        L('cWt'), I('CALL', 'Weight'),
        I('LDX', 0x29), I('FAN', 'MX', 1), I('JPNZ', 'Quit'),
        I('CALL', 0x0F00), I('JPZ', 'GMenu'), I('JP', EXIT),
    ]
    draw = [
        L('Table'), I('CALZ', 0x40), I('LDX', LC), I('CALL', 'Back'), I('LDX', RC), I('CALL', 'Back'),
        I('CALZ', 0xEF), I('LDX', 0x84), I('CPI', 'MX', 0), I('CALZ', 0xF5), I('LDX', ARW + 2),    # arrow, P2 copy raised 1 px
        I('JPNZ', 'tR'), I('CALL', 'ArrL'), I('JP', 'Baby'), L('tR'), I('CALL', 'ArrR'),
        L('Baby'), I('FAN', 'A', 8), I('CALZ', 0xF5), I('LDX', BABYPOS), I('LDI', 'B', rby), I('LDI', 'A', 0), I('JPZ', 'Pair'),
        I('LDI', 'A', 8), I('JP', 'Pair'),
        L('Look'), I('CALL', 'Baby'), I('CALZ', 0x56), I('LDX', 0x20), I('CALZ', 0x3C), I('RET'),
        L('Back'), I('LDI', 'B', rb), I('LDI', 'A', 0), I('CALL', 'Pair'), I('LDI', 'A', 8), I('JP', 'Bot'),
        L('Face'), I('ANDI', 'A', 3), I('LD', 'B', 'A'), I('CALZ', 0xF5), I('ADDI', 'B', r0), I('LDI', 'A', 8), I('CALL', 'Pair'), I('LDI', 'A', 0),   # XP = 1 (VRAM)
        L('Bot'), I('RSTC'), I('ADCXH', 7),
        L('Pair'), I('CALL', 'RFC'), I('ADDI', 'A', 4),
        L('RFC'), I('WORD', 0xFCA), I('WORD', 0xF57), I('PSET', ENTRY_C >> 8), I('JP', ENTRY_C & 0xFF),
    ]
    arrows = [L('ArrL')] + [I('LBPX', c) for c in ARROW_L[:5]] + [I('RETD', ARROW_L[5])] + \
             [L('ArrR')] + [I('LBPX', c) for c in ARROW_L[::-1][:5]] + [I('RETD', ARROW_L[::-1][5])]
    face = [L('FaceOf'), I('LD', 'A', 'MX'), I('LDX', 0x80), I('LDXL', 'A'), I('LD', 'A', 'MX'), I('RET')]
    score = [L('Score'), I('LDX', 0x90), I('CALL', 0x0CF2), I('LDX', 0x98), I('LD', 'MX', 'A'), I('LDX', 0x9C), I('LD', 'MX', 'B'), I('RET')]
    return main, draw, arrows, face, [L('Offs')] + P_OFFS, score

def egg_b_patches():
    """the four bank-0 words that differ between P2-A and P2-B (A value, B value)"""
    isb = [L('IsB'), I('PUSH', 'A'), I('LDM', 'A', BP.VAR), I('CPI', 'A', 0), I('POP', 'A'), I('RET')]
    poop = [L('vPoop'), I('LBPX', 0xFF), I('CALL', 'IsB'), I('JPNZ', 'vp1'), I('LBPX', 0x0F), I('RET'), L('vp1'), I('LBPX', 0x32), I('RET')]
    ms1 = [L('vMs1'), I('CALL', 'IsB'), I('JPNZ', 'vm1'), I('LBPX', 0x3E), I('RET'), L('vm1'), I('LBPX', 0x17), I('RET')]
    ms2 = [L('vMs2'), I('CALL', 'IsB'), I('JPNZ', 'vm2'), I('RETD', 0x32), L('vm2'), I('RETD', 0xFF)]
    sc = [L('vSc'), I('CALL', 'IsB'), I('JPNZ', 'vs1'), I('LBPX', 0x0F), I('RET'), L('vs1'), I('LBPX', 0x32), I('RET')]
    return isb, poop, ms1, ms2, sc


