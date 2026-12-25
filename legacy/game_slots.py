# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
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
from game_cards2 import assemble, load, repack, place, P_WSTUB, P_WEIGHT, P_HEARTS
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

def program(S=None):
    NO, BACK_TO_MENU = PR['NO'], PR['BACK']; EXIT = PR['EXIT'] if PR['EXIT'] else S['Exit']
    P = []; L = lambda n: P.append(('label', n)); I = lambda *x: P.append(x)
    L('Game'); I('CALZ', 0xB3); I('JPNZ', BACK_TO_MENU)
    L('Again'); I('CALZ', 0xFB); I('JPNZ', NO)
    I('PSET', 0x0A); I('CALL', 0x8B); I('JPNZ', NO)                        # discipline call pending -> No
    I('PSET', 0x0B); I('CALL', 0x0B)                                        # random start positions, 0 stopped, no coast (page 0B slots)
    I('CALZ', 0x40)
    I('CALZ', 0xEF); I('LDX', 0x90); I('PSET', 0x0E); I('CALL', HEARTS)        # stock hearts intro
    I('LDY', 0xD6); I('CALZ', 0xBC); I('CALZ', 0xDE); I('CALZ', 0x56); I('LDX', 0x0D); I('CALZ', 0x3C)
    I('CALZ', 0xF5); I('RSTC'); I('LDX', 0x00); I('PSET', 0x0C); I('CALL', PR['BODY'] & 0xFF); I('LDX', 0x80); I('PSET', 0x0C); I('CALL', PR['BODY'] & 0xFF)   # box, gaps, payline, black edges
    I('CALL', 'Draw')
    I('LDI', 'B', 0xC); I('PSET', 0x05); I('CALL', 0x0500)                 # slide in
    I('CALZ', 0xEF); I('LDX', 0x2A); I('LBPX', 0x00); I('CALZ', 0x56)          # undo the slide's 2-column overshoot and show it at once
    I('CALZ', 0xEF)
    I('LDX', 0x57); I('LDI', 'MX', 0xF)
    # ---- spin loop: advance every reel that is not stopped, handle the coast, draw, wait one step
    L('Loop'); I('CALZ', 0xEF); I('LDI', 'A', 0); I('LDYP', 'A'); I('LDX', 0x83); I('LD', 'A', 'MX'); I('LDY', 0x80); I('LDYL', 'A')
    L('adv'); I('CPYL', 3); I('JPZ', 'cst'); I('ADDI', 'MY', 1); I('CPI', 'MY', NSYM); I('JPNZ', 'a2'); I('LDI', 'MY', 0)
    L('a2'); I('INCY'); I('JP', 'adv')
    L('cst'); I('LDX', 0x84); I('CPI', 'MX', 0); I('JPZ', 'go'); I('ADDI', 'MX', 0xF); I('JPNZ', 'go'); I('LDX', 0x83); I('ADDI', 'MX', 1)
    L('go'); I('CALL', 'Draw'); I('CALZ', 0x56); I('LDX', STEP_TICKS); I('CALZ', 0x3C)
    I('CALZ', 0xEF); I('LDX', 0x83); I('CPI', 'MX', 3); I('JPZ', 'Done')
    I('CALZ', 0x21)
    I('LDX', 0x57); I('FAN', 'B', 1); I('JPZ', 'nc'); I('LDI', 'MX', 0)    # C = give up: same as the 15 s idle timeout
    L('nc'); I('LDX', 0x84); I('CPI', 'MX', 0); I('JPNZ', 'Loop')           # this reel is already coasting
    I('LDX', 0x57); I('CPI', 'MX', 0); I('JPZ', 'bp')                      # timed out: stop the next reel, no click
    I('FAN', 'B', 2); I('JPZ', 'Loop')
    I('LDI', 'MX', 0xF)                                                     # B press: idle timer (X = M57) back to 15 s
    I('CALZ', 0xBB)                                                         # click
    L('bp')
    I('LDX', 0x5A); I('LD', 'A', 'MX'); I('ANDI', 'A', 7); I('CPI', 'A', 7); I('JPNC', 'lg')   # coast: 1-2 steps, 1 in 8 presses 5 steps
    I('ANDI', 'A', 1); I('ADDI', 'A', 3)
    L('lg'); I('ADDI', 'A', 0xE); I('LDX', 0x84); I('LD', 'MX', 'A')
    I('JP', 'Loop')
    # ---- result
    L('Done'); I('LDX', 0x20); I('CALZ', 0x3C)                              # (XP stays 0)
    I('LDX', 0x57); I('LD', 'A', 'MX'); I('PUSH', 'A')                       # 0 = finished by timeout / C (the reaction reuses M57)
    I('LDI', 'A', 0); I('LDYP', 'A'); I('LDX', 0x80); I('LD', 'A', 'MX'); I('LDY', 0x81); I('CP', 'A', 'MY'); I('JPZ', 'e01')
    I('LDX', 0x82); I('CP', 'A', 'MX'); I('JPZ', 'Pair')
    I('LD', 'A', 'MY'); I('CP', 'A', 'MX'); I('JPZ', 'Pair')
    I('LDY', 0x9E); I('JP', 'dt')                                           # no match: angry
    L('e01'); I('LDX', 0x82); I('CP', 'A', 'MX'); I('JPNZ', 'Pair')
    I('CPI', 'A', SEVEN); I('JPZ', 'Jack'); I('CPI', 'A', SKULL); I('JPZ', 'Doom')
    I('LDX', 0x41); I('PSET', 0x0C); I('CALL', PR['HUNGER'])                     # three of a kind: +1 heart, then the pair's +1
    L('Pair'); I('CPI', 'A', SKULL); I('JPNZ', 'p2')                         # two skulls: lose a heart
    I('PSET', 0x0A); I('CALL', 0xAB); I('LDY', 0x9E); I('JP', 'dt')
    L('p2'); I('LDY', 0x83); I('LDX', 0x41)
    L('w0'); I('PSET', 0x0C); I('CALL', PR['HUNGER']); I('PSET', 0x0A); I('CALL', 0x9B); I('JP', 'Wt')
    L('Jack'); I('LDX', 0x41); I('LDI', 'MX', 0xC); I('LDY', 0xAE); I('JP', 'w0')   # 777: full, fanfare
    L('Doom'); I('LDX', 0x41); I('LDI', 'MX', 0); I('LDX', 0x5C); I('LDI', 'MX', 2); I('LDY', 0xBF)   # three skulls: empty, raise attention call, game ends
    L('dt'); I('PSET', 0x09); I('CALL', 0x00)
    if PR['SUB']: L('Wt'); I('CALZ', 0xEF); I('CALL', S['WtSub'])
    else: L('Wt'); I('CALZ', 0xEF); I('PSET', 0x02); I('CALL', WSTUB); I('RSTD'); I('CALL', 0x06E5)
    I('POP', 'A'); I('CPI', 'A', 0); I('JPZ', EXIT)                         # spin finished by timeout / C: leave quietly
    I('LDX', 0x29); I('FAN', 'MX', 1); I('JPNZ', EXIT)                     # C during the reaction: leave (silent)
    I('PSET', 0x0F); I('CALL', 0x0F00); I('JPZ', 'Again'); I('JP', EXIT)  # event pending (e.g. the attention call): back to idle
    # ---- draw the three reels: glyph ids from the lookup slots into M90-M95 / M98-M9D, then draw at x = 4, 12, 20
    L('Draw'); I('CALZ', 0xEF); I('LDI', 'A', 0); I('LDYP', 'A')
    I('LDY', 0x80); I('LDX', 0x90); I('LDI', 'A', 0xB); I('PSET', 0x0A); I('CALL', 0x6B)
    I('LDY', 0x80); I('LDX', 0x98); I('LDI', 'A', 0xC); I('PSET', 0x0A); I('CALL', 0x6B)
    I('LDY', 0x90); I('CALZ', 0xF5); I('LDX', 0x06); I('CALL', 'Row')
    I('LDY', 0x98); I('LDX', 0x86)
    L('Row'); I('PSET', 0x07); I('CALL', 0xA3); I('INCX'); I('INCX'); I('PSET', 0x07); I('CALL', 0xA3); I('INCX'); I('INCX'); I('PSET', 0x07); I('JP', 0xA3)
    return P

SYMBOLS = {   # 6 x 8, shown in the window at screen rows 4-11; strip order 7, cake, skull, BAR, heart
 0: ['######', '######', '....##', '...##.', '..###.', '..##..', '.###..', '.##...'],   # 7
 1: ['...#..', '...#..', '.####.', '#....#', '######', '#....#', '######', '......'],   # cake
 2: ['.####.', '######', '#.##.#', '#.##.#', '######', '.####.', '.#..#.', '......'],   # skull
 3: ['######', '######', '......', '######', '######', '......', '######', '######'],   # BAR
 4: ['......', '##..##', '######', '######', '######', '.####.', '..##..', '......'],   # heart
}
P_REACT = [('CALZ', 0xBC), ('LDI', 'A', 8), ('LDY', 3), ('LDI', 'B', 5), ('PSET', 0x08), ('JP', 0x08A9)]   # 0x0900: lose tail, React at 0x0903
P_BODY = [('LBPX', 0x00), ('LBPX', 0xFF), ('LBPX', 0x81), ('ADCXH', 1), ('LBPX', 0x81), ('ADCXH', 1), ('LBPX', 0x81),
          ('ADCXH', 1), ('LBPX', 0x81), ('LBPX', 0xFF), ('RETD', 0x00)]                          # 0x0CF5: one screen half of the frame
P_PASS = [('label', 'p'), ('LDPY', 'B', 'MY'), ('CALL', 0x7B), ('CPYL', 3), ('JPNZ', 'p'), ('RET',)]   # 0x0A6B
P_TB = [('PSET', 0x0A), ('JPBA',)]
P_BODY2 = lambda: [('PSET', 0x0C), ('CALL', PR['BODY'] & 0xFF), ('LBPX', 0xFF), ('RETD', 0xFF)]   # 0x0B0B: frame half, then the hearts screen's first 2 columns black
P_INTRO = {   # chained through state 0xB-0xF slots of page 0B; top row of hearts +1 px, bottom row +2 px, seam columns clear
 0x0B1B: [('CALZ', 0xEF), ('LDX', 0x90), ('PSET', 0x0E), ('CALL', 0x52), ('JP', 0x2B)],          # hearts text into M90-M9F
 0x0B2B: [('LDY', 0xD6), ('CALZ', 0xBC), ('CALZ', 0xCE), ('LBPX', 0x44), ('JP', 0x3B)],          # intro jingle; base 0x40; text at +2 px
 0x0B3B: [('PSET', 0x07), ('CALL', 0x92), ('CALZ', 0xF5), ('LDY', 0x90), ('JP', 0x4B)],          # both rows +2 px
 0x0B4B: [('LDX', 0x42), ('PSET', 0x07), ('CALL', 0xA3), ('JP', 0x5B)],                          # top row again at +1 px
 0x0B5B: [('PSET', 0x07), ('CALL', 0xA3), ('PSET', 0x07), ('CALL', 0xA3), ('JP', 0x6B)],
 0x0B6B: [('PSET', 0x07), ('CALL', 0xA3), ('LDX', 0x40), ('LBPX', 0x00), ('JP', 0x7B)],          # clear column 0 (top)
 0x0B7B: [('LDX', 0xC0), ('LBPX', 0x00), ('LBPX', 0x00), ('CALZ', 0x56), ('JP', 0x8B)],          # clear columns 0-1 (bottom), show
 0x0B8B: [('LDX', 0x0D), ('CALZ', 0x3C), ('RET',)],
}
P_INIT = {   # page 0B state 0xB-0xF slots: reel start positions from the clock and the 36 Hz counter, each 0-5
 0x0B0B: [('LDX', 0x10), ('LD', 'A', 'MX'), ('CALL', 0x1B), ('LDX', 0x80), ('JP', 0x2B)],        # reel 1: seconds units mod 5
 0x0B1B: [('label', 'm'), ('CPI', 'A', 5), ('JPC', 0x1F), ('ADDI', 'A', 0xB), ('JP', 'm'), ('RET',)],   # A mod 5
 0x0B2B: [('LDPX', 'MX', 'A'), ('LDX', 0x5A), ('LD', 'A', 'MX'), ('CALL', 0x1B), ('JP', 0x3B)],  # reel 2: 36 Hz counter mod 5
 0x0B3B: [('LDX', 0x81), ('LDPX', 'MX', 'A'), ('LDX', 0x11), ('LD', 'A', 'MX'), ('JP', 0x4B)],   # reel 3: seconds tens...
 0x0B4B: [('CALL', 0x1B), ('LDX', 0x82), ('LDPX', 'MX', 'A'), ('JP', 0x5B)],                     # ...mod 5
 0x0B5B: [('LDPXI', 0), ('LDPXI', 0), ('RET',)],                                                 # 0 reels stopped, no coast
}
P_DISC = [('LDI', 'A', 2), ('LDYP', 'A'), ('LDY', 0x09), ('CPI', 'MY', 0), ('RET',)]                # 0x0A8B: Z = no discipline call
P_WINY = [('CALZ', 0xBC), ('LDI', 'A', 7), ('LDY', 6), ('PSET', 0x09), ('JP', 0x03)]                 # 0x0A9B: jingle Y, happy reaction
P_LOSE1 = [('label', 'q'), ('LDX', 0x41), ('ADDI', 'MX', 0xC), ('JPC', 0xAF), ('LDI', 'MX', 0), ('RET',)]   # 0x0AAB: happy -4, floor 0                                                                    # 0x0A7B
TOP_IDS = [0x3C, 0x3D, 0x3E, 0x3F, 0x35, 0x36]
BOT_IDS = [0x37, 0x38, 0x0E, 0x17, 0x28, 0x30]
def window(sym):     # row 0 / row 15 carry the outer box line; screen rows 2-13 the reel window
    rows = ['.######.', '#......#'] + ['#' + r + '#' for r in sym] + ['#......#', '.######.']
    return ['########', '........'] + rows[:6], rows[6:] + ['........', '########']

def build(src, outp, lst=None, profile='P1'):
    global PR
    PR = PROFILES[profile]
    W0 = load(src)
    W, flo, fhi, _ = repack(W0, {1, 7}); assert (flo, fhi) == (HEARTS, 0x0E59)
    ORG, END = PR['ORG'], PR['END']
    S = None; sub = []
    if PR['SUB']:
        subp = [('label', 'Exit'), ('PSET', 0x05), ('JP', 0x0517),
                ('label', 'WtSub'), ('LDX', 0x46), ('SETD',), ('ADDI', 'MX', 9), ('INCX',), ('ADCI', 'MX', 9), ('RSTD',), ('JP', PR['WCLAMP'])]
        sub, S, sl = assemble(subp, PR['SUB'])
        for a in range(PR['SUB'], PR['SUB'] + 34): assert W0[a] == 0xFFF, hex(a)
    words, labels, listing = assemble(program(S), ORG)
    n = len(words); assert ORG + n - 1 <= END, f'code too long: {n} words, room {END-ORG+1}'
    out = list(W)
    for i, w in enumerate(words): out[ORG + i] = w
    for a in range(ORG + n, END + 1): out[a] = 0xFFF
    if PR['SUB']:
        for i, w in enumerate(sub): out[PR['SUB'] + i] = w
        listing += ['', '; free words after the game'] + sl
    else:
        assert W0[0x06FE] == 0xFFF and W0[0x06FF] == 0xFFF
        out[0x06FE] = 0xE45; out[0x06FF] = 0x017
        place(out, W0, P_WSTUB, WSTUB, 0x02FC, 0x02FF, lambda w, a: w == 0xFFF, 'weight stub', listing)
        place(out, W0, P_WEIGHT, WEIGHT, 0x0BFC, 0x0BFF, lambda w, a: w == 0xFFF, 'weight -1', listing)
    place(out, W, P_HEARTS, HEARTS, 0x0E52, 0x0E59, lambda w, a: w == 0xFFF, 'intro hearts', listing)
    for a in range(0x0E7D, 0x0F00): assert out[a] == W0[a]
    place(out, W0, P_REACT, 0x0900, 0x0900, 0x0905, lambda w, a: True, 'lose / react tail (stock GameRound, dead)', listing)
    place(out, W0, P_BODY, PR['BODY'], PR['BODY'], PR['BODY'] + 10, lambda w, a: True, 'frame columns (stock score template, dead)', listing)
    place(out, W0, P_PASS, 0x0A6B, 0x0A6B, 0x0A6F, lambda w, a: w >> 8 == 1, 'reel lookup loop (state 0xB-0xF slots)', listing)
    for a, prog in P_INIT.items():
        place(out, W0, prog, a, a, a + len(prog) - 1 - sum(1 for x in prog if x[0] == 'label'), lambda w, a: w >> 8 == 1 and (a & 0xF) >= 0xB, f'reel init {a:04X}', listing)
    place(out, W0, P_DISC, 0x0A8B, 0x0A8B, 0x0A8F, lambda w, a: w >> 8 == 1, 'discipline check', listing)
    place(out, W0, P_WINY, 0x0A9B, 0x0A9B, 0x0A9F, lambda w, a: w >> 8 == 1, 'win reaction', listing)
    place(out, W0, P_LOSE1, 0x0AAB, 0x0AAB, 0x0AAF, lambda w, a: w >> 8 == 1, 'two skulls: happy -1 heart', listing)
    place(out, W0, P_TB, 0x0A7B, 0x0A7B, 0x0A7C, lambda w, a: w >> 8 == 1, 'lookup trampoline', listing)
    for s in range(NSYM):                                         # lookup: page 0A row s, col B = top id, col C = bottom id
        for col, ids in ((0xB, TOP_IDS), (0xC, BOT_IDS)):
            a = 0x0A00 | s << 4 | col
            assert W0[a] >> 8 == 1, hex(a)
            out[a] = 0x100 | ids[s]
        top, bot = window(SYMBOLS[s])
        for gid, rows in ((TOP_IDS[s], top), (BOT_IDS[s], bot)):
            base = 0x1600 + 8 * gid
            assert all((W0[base + k] & 0xF00) == (0x900 if k < 7 else 0x100) for k in range(8)), hex(gid)
            for x in range(8):
                out[base + x] = (0x900 if x < 7 else 0x100) | sum(1 << y for y in range(8) if rows[y][x] == '#')
    assert W0[0x0417] == 0xB20; out[0x0417] = 0xB30                 # sleep Z fix
    open(outp, 'wb').write(bytes(b for w in out for b in (w >> 8, w & 0xFF)))
    if lst: open(lst, 'w').write('\n'.join(listing) + '\n')
    return n
if __name__ == '__main__':
    a = sys.argv[1:]; prof = 'P2' if 'p2' in a else 'P1'; a = [x for x in a if x != 'p2']
    n = build(a[0], a[1], a[2] if len(a) > 2 else None, prof)
    print(f'{prof}: {n} words, {PROFILES[prof]["END"]-PROFILES[prof]["ORG"]+1-n} left')
