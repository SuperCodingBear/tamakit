# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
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
from game_cards2 import assemble, load, repack, place, P_WSTUB, P_WEIGHT, P_HEARTS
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

def program(PR, S):
    """S: addresses of helpers outside the game area (Exit, WtSub, Intro, PairT, PairB)"""
    P = []; L = lambda n: P.append(('label', n)); I = lambda *x: P.append(x)
    def call(a):                                            # call into page 06 (1 word) or another page (2)
        if isinstance(a, str): I('CALL', a)
        elif a >> 8 == 0x06: I('CALL', a & 0xFF)
        else: I('PSET', a >> 8); I('CALL', a & 0xFF)
    def jp(a):
        if a >> 8 == 0x06: I('JP', a & 0xFF)
        else: I('PSET', a >> 8); I('JP', a & 0xFF)
    L('Game'); I('CALZ', 0xB3); I('JPNZ', PR['BACK'])
    L('Again'); I('CALZ', 0xFB); I('JPNZ', PR['NO'])
    call(DISC); I('JPNZ', PR['NO'])                                         # discipline call pending -> No (leaves YP = 2)
    # reel start positions: M80 = seconds units mod 5, M81 = seconds tens mod 5, M82 = 36 Hz counter & 3; M83 = M84 = 0
    I('LDI', 'A', 0); I('LDYP', 'A'); I('LDY', 0x80); I('LDX', 0x10)   # XP = 0 from CALZ FB
    L('i1'); I('LD', 'A', 'MX'); I('CPI', 'A', 5); I('JPC', 'i2'); I('ADDI', 'A', 0xB)
    L('i2'); I('LDPY', 'MY', 'A'); I('INCX'); I('CPYL', 2); I('JPNZ', 'i1')
    I('LDX', 0x5A); I('LD', 'A', 'MX'); I('ANDI', 'A', 3); I('LDPY', 'MY', 'A')
    I('LDX', 0x83); I('LBPX', 0x00)                                        # M83 = M84 = 0
    I('CALZ', 0x40)
    if S.get('Intro'): call(S['Intro'])                                     # stock hearts intro (helper)
    else: I('CALZ', 0xEF); I('LDX', 0x90); I('PSET', 0x0E); I('CALL', HEARTS & 0xFF); I('LDY', 0xD6); I('CALZ', 0xBC); I('CALZ', 0xDE); I('CALZ', 0x56)
    I('LDX', 0x0D); I('CALZ', 0x3C)
    I('CALZ', 0xF5); I('RSTC'); I('LDX', 0x00); I('PSET', 0x0C); I('CALL', PR['BODY'] & 0xFF); I('LDX', 0x80); I('PSET', 0x0C); I('CALL', PR['BODY'] & 0xFF)
    I('CALL', 'Draw')
    I('LDI', 'B', 0xC); I('PSET', 0x05); I('CALL', 0x00)                   # slide in
    I('CALZ', 0xEF); I('LDX', 0x2A); I('LBPX', 0x00); I('CALZ', 0x56)          # undo the slide's 2-column overshoot, show
    I('CALZ', 0xEF); I('LDX', 0x57); I('LDI', 'MX', 0xF)
    # ---- spin loop (XP = 0 and YP = 0 on every entry)
    L('Loop'); I('LDI', 'A', 0); I('LDYP', 'A'); I('LDY', 0x83); I('LD', 'A', 'MY'); I('CPI', 'A', 3); I('JPZ', 'Done')
    I('LDYL', 'A')                                                          # Y = first reel still spinning
    L('adv'); I('CPYL', 3); I('JPZ', 'cst'); I('ADDI', 'MY', 1); I('CPI', 'MY', NSYM); I('JPNZ', 'a2'); I('LDI', 'MY', 0)
    L('a2'); I('INCY'); I('JP', 'adv')
    L('cst'); I('LDX', 0x84); I('CPI', 'MX', 0); I('JPZ', 'go'); I('ADDI', 'MX', 0xF); I('JPNZ', 'go'); I('LDX', 0x83); I('ADDI', 'MX', 1)
    L('go'); I('CALL', 'Draw'); I('CALZ', 0x56); I('LDX', 1); I('CALZ', 0x3C)
    I('CALZ', 0x21)
    I('LDX', 0x57); I('FAN', 'B', 1); I('JPZ', 'nc'); I('LDI', 'MX', 0)    # C = give up: same as the 15 s idle timeout
    L('nc'); I('LDX', 0x84); I('CPI', 'MX', 0); I('JPNZ', 'Loop')           # this reel is already coasting
    I('LDX', 0x57); I('CPI', 'MX', 0); I('JPZ', 'bp')                      # timed out: stop the next reel, no click
    I('FAN', 'B', 2); I('JPZ', 'Loop')
    I('LDI', 'MX', 0xF)                                                     # B press: idle timer (X = M57) back to 15 s
    I('CALZ', 0xBB)
    L('bp')
    I('LDX', 0x5A); I('LD', 'A', 'MX'); I('ANDI', 'A', 7); I('CPI', 'A', 7); I('JPNC', 'lg')   # coast 1-2 steps, 1 in 8 presses 5
    I('ANDI', 'A', 1); I('ADDI', 'A', 3)
    L('lg'); I('ADDI', 'A', 0xE); I('LDX', 0x84); I('LD', 'MX', 'A')
    I('JP', 'Loop')
    # ---- result
    L('Done'); I('LDX', 0x20); I('CALZ', 0x3C)                              # (XP stays 0)
    I('LDX', 0x57); I('LD', 'A', 'MX'); I('PUSH', 'A')                       # 0 = finished by timeout / C (the reaction reuses M57)
    I('LDX', 0x80); I('LD', 'A', 'MX'); I('LDY', 0x81); I('CP', 'A', 'MY'); I('JPZ', 'e01')
    I('LDX', 0x82); I('CP', 'A', 'MX'); I('JPZ', 'Pair')
    I('LD', 'A', 'MY'); I('CP', 'A', 'MX'); I('JPZ', 'Pair')
    I('JP', 'nm')                                                           # no match: angry
    L('e01'); I('LDX', 0x82); I('CP', 'A', 'MX'); I('JPNZ', 'Pair')
    I('CPI', 'A', SEVEN); I('JPZ', 'Jack'); I('CPI', 'A', SKULL); I('JPZ', 'Doom')
    I('LDX', 0x41); I('PSET', 0x0C); I('CALL', PR['HUNGER'] & 0xFF)       # three of a kind: +1 heart, then the pair's +1
    L('Pair'); I('CPI', 'A', SKULL); I('JPNZ', 'p2')
    call(LOSE1)                                                             # two skulls: -1 heart, angry
    L('nm'); I('LDY', 0x9E); I('JP', 'dt')
    L('p2'); I('LDY', 0x83); I('LDX', 0x41)
    L('w0'); I('PSET', 0x0C); I('CALL', PR['HUNGER'] & 0xFF)
    call(WINY); I('JP', 'Wt')
    L('Jack'); I('LDX', 0x41); I('LDI', 'MX', 0xC); I('LDY', 0xAE); I('JP', 'w0')   # 777: full (+4 from 0xC), fanfare
    L('Doom'); I('LDX', 0x41); I('LDI', 'MX', 0); I('LDX', 0x5C); I('LDI', 'MX', 2); I('LDY', 0xBF)   # three skulls: empty, attention call raised; game ends after the reaction
    L('dt'); I('PSET', 0x09); I('CALL', 0x00)                                # jingle Y, angry reaction (0x0900)
    L('Wt'); I('CALZ', 0xEF)
    if S.get('WtSub'): call(S['WtSub'])
    else: I('PSET', 0x02); I('CALL', WSTUB & 0xFF); I('RSTD'); I('CALL', PR['WCLAMP'] & 0xFF)
    I('POP', 'A'); I('CPI', 'A', 0); I('JPZ', S['Exit'] & 0xFF)       # finished by timeout / C: quiet exit
    I('LDX', 0x29); I('FAN', 'MX', 1); I('JPNZ', S['Quit'] & 0xFF)
    I('PSET', 0x0F); I('CALL', 0x00); I('JPZ', 'Again')   # event pending (e.g. the attention call): silent exit to idle
    I('JP', S['Exit'] & 0xFF)                                               # event pending: back to idle
    # ---- draw the three reels at x = 3, 12, 21 (VRAM X = 06, 18, 2A top / +80 bottom); YP = 0
    L('Draw'); I('CALZ', 0xF5); I('LDI', 'A', 0); I('LDYP', 'A'); I('LDI', 'A', 0xB); I('LDY', 0x80); I('LDX', 0x06)
    L('d1'); I('LDPY', 'B', 'MY'); call(S['PairT']); I('RSTC'); I('ADCXH', 7); I('ADDI', 'B', 0xB)
    call(S['PairB'])
    I('RSTC'); I('ADCXL', 2); I('ADCXH', 8); I('CPYL', 3); I('JPNZ', 'd1'); I('RET')
    if S['PairT'] == 'PairT': P += [('label', 'PairT')] + pair(0x0B) + [('label', 'PairB')] + pair(0x0A)
    return P

def pair(page):   # A = 0xB, B = symbol: draw the halves at rows B and B+5 of page (step row*16+0xB); returns B+5
    t = f't{page:02X}'
    return [('CALL', t), ('ADDI', 'B', 5), ('label', t), ('PSET', page), ('JPBA',)]
_enc5 = GS.A.enc
def enc5(op, a, labels, here):
    if op == 'ADCXL': return 0xA10 | (a[0] & 0xF)
    return _enc5(op, a, labels, here)
GS.A.enc = enc5
P_INTRO = [('CALZ', 0xEF), ('LDX', 0x90), ('PSET', 0x0E), ('CALL', HEARTS & 0xFF), ('LDY', 0xD6), ('CALZ', 0xBC),
           ('CALZ', 0xDE), ('CALZ', 0x56), ('RET',)]
P_LOSE1 = [('LDX', 0x41), ('ADDI', 'MX', 0xC), ('JPC', 'r'), ('LDI', 'MX', 0), ('label', 'r'), ('RET',)]

def sunfix(org):   # baby sun / puffs at the adult position (same 12 words as apply_baby_overlay_fix.py)
    b = (org & 0xFF) + 8
    return [0x8A9, 0xDF2, 0x700 | b, 0x8A8, 0xDF2, 0x600 | b, 0xE48, 0x0F0, 0xEA4, 0xDC0, 0xE48, 0x0E4]

def tile_bytes(rows): return [sum(1 << y for y in range(8) if rows[y][x] == '#') for x in range(8)]

def build(src, outp, lst=None, profile='P1', fix=True):
    PR = PROFILES[profile]
    W0 = load(src)
    W, flo, fhi, _ = repack(W0, {1, 7}); assert (flo, fhi) == (HEARTS, 0x0E59)
    ORG, END = PR['ORG'], PR['END']
    out = list(W); listing = []
    S = {}
    slot = lambda w, a: w >> 8 == 1 and (a & 0xF) >= 0xB                 # state 0xB-0xF RETD entries only
    if PR['SUB']:                                                           # P2: free words 0x06DE-0x06FF, same page as the game
        subp = [('label', 'WtSub'), ('LDX', 0x46), ('SETD',), ('ADDI', 'MX', 9), ('INCX',), ('ADCI', 'MX', 9), ('RSTD',), ('JP', PR['WCLAMP'] & 0xFF),
                ('label', 'Quit'), ('label', 'Exit'), ('PSET', 0x05), ('JP', 0x17),
                ('label', 'Intro')] + P_INTRO
        for a in range(PR['SUB'], 0x0700): assert W0[a] == 0xFFF, hex(a)
        sub, sl_lab, sl = assemble(subp, PR['SUB'])
        for i, w in enumerate(sub): out[PR['SUB'] + i] = w
        S = {k: v for k, v in sl_lab.items() if k in ('WtSub', 'Intro', 'Quit', 'Exit')}
        sub_end = PR['SUB'] + len(sub)
        listing += ['; helpers in the free words after the game'] + sl
    else:                                                                   # P1: pair helpers at the end of the game area
        for a in range(0x02F3, 0x0300): assert W0[a] == 0xFFF, hex(a)
        place(out, W0, P_INTRO, PR['INTRO'], PR['INTRO'], PR['INTRO'] + 8, lambda w, a: w == 0xFFF, 'hearts intro helper', listing)
        S['Intro'] = PR['INTRO']
        assert W0[0x06FE] == 0xFFF and W0[0x06FF] == 0xFFF
        out[0x06FE] = 0xE45; out[0x06FF] = 0x017; S['Exit'] = S['Quit'] = 0x06FE    # exit stub: PSET 05; JP 0517
        place(out, W0, P_WSTUB, WSTUB, 0x02FC, 0x02FF, lambda w, a: w == 0xFFF, 'weight stub', listing)
        place(out, W0, P_WEIGHT, WEIGHT, 0x0BFC, 0x0BFF, lambda w, a: w == 0xFFF, 'weight -1', listing)
    S.setdefault('PairT', 'PairT'); S.setdefault('PairB', 'PairB')       # P1: pair helpers follow the game code
    words, labels, gl = assemble(program(PR, S), ORG)
    n = len(words); assert ORG + n - 1 <= END, f'code too long: {n} words, room {END-ORG+1}'
    for i, w in enumerate(words): out[ORG + i] = w
    for a in range(ORG + n, END + 1): out[a] = 0xFFF
    listing = ['; game'] + gl + [''] + listing
    for a in range(0x0E7D, 0x0F00): assert out[a] == W0[a]
    place(out, W, P_HEARTS, HEARTS, 0x0E52, 0x0E59, lambda w, a: w == 0xFFF, 'intro hearts', listing)
    place(out, W0, GS.P_REACT, 0x0900, 0x0900, 0x0905, lambda w, a: True, 'lose / react tail (stock GameRound, dead)', listing)
    GS.PR = PR
    place(out, W0, GS.P_BODY, PR['BODY'], PR['BODY'], PR['BODY'] + 10, lambda w, a: True, 'frame columns (stock score template, dead)', listing)
    place(out, W0, GS.P_DISC, DISC, DISC, DISC + 4, slot, 'discipline check (state slot)', listing)
    place(out, W0, GS.P_WINY, WINY, WINY, WINY + 4, slot, 'win reaction (state slot)', listing)
    place(out, W0, P_LOSE1, LOSE1, LOSE1, LOSE1 + 4, slot, 'two skulls: happy -1 heart (state slot)', listing)
    for s in range(NSYM):                                                   # window tile halves
        top, bot = GS.window(GS.SYMBOLS[s])
        for page, rows in ((0x0B, top), (0x0A, bot)):
            h = halves(tile_bytes(rows))
            for k in (0, 1):
                a = page << 8 | (s + 5 * k) << 4 | 0xB
                place(out, W0, h[k], a, a, a + 4, slot, f'symbol {s} {"top" if page == 0x0B else "bottom"} {"left" if k == 0 else "right"} half', listing)
    if W0[0x0417] == 0xB20: out[0x0417] = 0xB30                             # sleep Z fix
    assert out[0x0417] == 0xB30
    fixat = None
    if fix:
        import hashlib
        assert hashlib.sha256(bytes(b for w in W0[0x08DF:0x08E5] for b in (w >> 8, w & 0xFF))).hexdigest()[:16] == 'ffdc635a5a57e05c', 'baby overlay code not where expected'   # by hash
        if END + 1 - (ORG + n) >= 12: fixat = ORG + n
        elif PR['SUB'] and 0x0700 - sub_end >= 12: fixat = sub_end
        assert fixat, 'no room for the baby sun / puff fix'
        for i, w in enumerate(sunfix(fixat)): out[fixat + i] = w
        out[SUNFIX_HOOK] = 0xE40 | fixat >> 8; out[SUNFIX_HOOK + 1] = fixat & 0xFF
        listing += ['', f'; baby sun / puff fix at {fixat:04X}, hooked at 08E2-08E3']
    open(outp, 'wb').write(bytes(b for w in out for b in (w >> 8, w & 0xFF)))
    if lst: open(lst, 'w').write('\n'.join(listing) + '\n')
    return n, fixat

if __name__ == '__main__':
    a = sys.argv[1:]; prof = 'P2' if 'p2' in a else 'P1'; fix = 'nofix' not in a
    a = [x for x in a if x not in ('p2', 'nofix')]
    n, fx = build(a[0], a[1], a[2] if len(a) > 2 else None, prof, fix)
    R = PROFILES[prof]
    print(f'{prof}: {n} words, {R["END"] - R["ORG"] + 1 - n} left in the game area; sun/puff fix at {fx and hex(fx)}')
