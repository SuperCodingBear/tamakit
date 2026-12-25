# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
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
from game_cards2 import load, repack, P_SCORE, P_OFFS, P_HEARTS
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

def build(outp, lst=None):
    tmp = outp + '.base'
    out0, pmap, lay = BP.build(tmp)
    W0 = load(tmp)
    W, flo, fhi, _ = repack(W0, {1, 7}); assert (flo, fhi) == (HEARTS, 0x0E59)
    out = list(W)
    w, _, _ = AS.assemble(P_HEARTS, HEARTS)
    for i, x in enumerate(w): assert out[HEARTS + i] == 0xFFF; out[HEARTS + i] = x
    # bank-1 entries for the slot and card tile pages (CALL t; PSET 0A; JP BK; t: JPBA)
    b1 = BP.Bank1(out)
    def entry(page):
        a = b1.alloc(4, page << 8, (page + 1) << 8)
        for i, x in enumerate([0x400 | (a + 3) & 0xFF, 0xE40 | BP.BK >> 8, BP.BK & 0xFF, 0xFE8]): out[a + i] = x
        return a
    # reserve the tile rows so entries don't land there
    cq, c0, crb, crby = lay['card']
    tiles = {k: [lay[k][0] << 8 | (lay[k][1] << 4) + i for i in range(16 * n)] for k, n in (('glyph', 6), ('slot', 5))}
    tiles['card'] = [cq << 8 | r << 4 | i for r in list(range(c0, c0 + 4)) + [crb, crby] for i in range(16)]
    for v in tiles.values():
        for a in v: out[a] = 0x000
    ent_s = entry(lay['slot'][0]); ent_c = entry(lay['card'][0])
    for v in tiles.values():
        for a in v: out[a] = 0xFFF
    setup(lay, ent_s, ent_c)
    # GUESS: P1 stock game copied to the same offsets of page 0x0B
    P1 = load(P1EN)
    for a in range(0x0624, 0x06E5):
        b = 0x0B00 | a & 0xFF; assert out[b] == 0xFFF, hex(b); out[b] = P1[a]
    for a, o, n in ((0x0B2E, 0xE25, 0xE26), (0x0B61, 0xE25, 0xE26),             # P2 characters: look left / right = state 6 ('no')
                    (0x0B9D, 0x4F5, 0x4F2), (0x0BB2, 0x4E5, 0x4E2), (0x0BBE, 0x4E5, 0x4C5)):   # score text, hunger+4, weight clamp
        assert out[a] == o, hex(a); out[a] = n
    assert out[0x0BBD] == 0xE46 and out[0x0B9C] == 0xE4C and out[0x0BB1] == 0xE4C
    for a, w in ((0x0B1E, 0xE46), (0x0B1F, NO & 0xFF), (0x0B22, 0xE46), (0x0B23, BACK & 0xFF)):  # P1 'no' / 'back' -> P2
        assert out[a] == 0xFFF; out[a] = w
    c_main, c_draw, c_arrows, c_face, c_offs, c_score = cards(lay)
    s_main, s_body = CG.slots(quiet_timeout=True)
    sh = CG.shared()
    isb, poop, ms1, ms2, sc = egg_b_patches()
    i1 = s_main.index(('label', 'Done')); i2 = s_main.index(('label', 'sDraw'))
    i3 = c_main.index(('label', 'NoA'))
    i4 = c_main.index(('label', 'Miss'))
    # menu names text and slot frame columns live in bank 1 (slot page), fetched through RFS by index
    menu = CG.game_menu(); it = menu.index(('label', 'Txt0'))
    txt = menu[it:]; menu = menu[:it]
    spg = lay['slot'][0]
    def b1put(prog):
        w, _, _ = AS.assemble(prog, 0x1800); a = b1.alloc(len(w), spg << 8, (spg + 1) << 8)
        w, lab, _ = AS.assemble(prog, a)
        for i, x in enumerate(w): out[a + i] = x
        return a, lab
    for v in tiles.values():
        for a in v: out[a] = 0x000
    t0, tl = b1put([x for x in txt]); body, _ = b1put([x for x in s_body if x[0] != 'label'])
    for v in tiles.values():
        for a in v: out[a] = 0xFFF
    def via_rfs(a): return [I('LDI', 'B', a >> 4 & 0xF), I('LDI', 'A', a & 0xF), I('CALL', 'RFS')]
    def sub(blk, name, a):
        o = []
        for x in blk: o += via_rfs(a) if x == ('CALL', name) else [x]
        return o
    menu = sub(sub(menu, 'Txt0', tl['Txt0']), 'Txt1', tl['Txt1'])
    s_main = sub(s_main, 'Body', body)
    i1 = s_main.index(('label', 'Done')); i2 = s_main.index(('label', 'sDraw'))
    big = [('cm1', c_main[:i3]), ('cm2', c_main[i3:i4]), ('cm3', c_main[i4:]), ('sm1', s_main[:i1]), ('sm2', s_main[i1:i2]),
           ('sm3', s_main[i2:]), ('menu', menu), ('draw', c_draw)]
    fixed = [('C6', [L('hlEnd'), I('JP', 'GMenu')]), ('CB2', [L('gsEnd'), I('JP', 'GMenu')]), ('CB0', ms1 + ms2 + isb), ('CC', sc), ('C1', poop), ('C6', CG.sunfix_block())]
    rest = big + [('arrows', c_arrows), ('face', c_face), ('Offs', c_offs), ('Score', c_score)]
    for k in ('Weight', 'Lose1', 'Disc', 'DG', 'RFS', 'React', 'Quit', 'Intro', 'EggSel'): rest.append((k, sh[k]))
    def size(blk): return sum(1 for x in blk if x[0] != 'label')
    def cost(blk, ch):            # words + a PSET for every branch that may leave the chunk's page
        own = {x[1] for x in blk if x[0] == 'label'}; n = size(blk); pg = CHUNKS[ch][0] >> 8
        for k, x in enumerate(blk):
            if x[0] in ('JP', 'JPC', 'JPNC', 'JPZ', 'JPNZ', 'CALL') and not (k and blk[k - 1][0] == 'PSET'):
                t = x[1]
                if isinstance(t, str) and t not in own: n += 1
                elif isinstance(t, int) and t > 0xFF and t >> 8 != pg: n += 1
        return n
    rest.sort(key=lambda kv: -size(kv[1]))
    import random
    allnames = {}
    for name, blk in rest:
        for x in blk:
            if x[0] == 'label': allnames[x[1]] = name
    def exact(bl, unplaced):
        stubs = [('label', l) for n, blk in unplaced for l in [x[1] for x in blk if x[0] == 'label']] + [('RET',)]
        ch = dict(CHUNKS); ch['ZZ'] = (0x0F80, 0x0FFF)
        try:
            r = link(ch, bl + [('ZZ', stubs)])
            return r[3]
        except AssertionError: return None
    blocks = None
    for seed in range(400):
        order = list(rest)
        if seed: random.Random(seed).shuffle(order); order.sort(key=lambda kv: -(size(kv[1]) // 15))
        bl = list(fixed); ok = True
        for i, (name, blk) in enumerate(order):
            cands = []
            for ch in CHUNKS:
                if name == 'SunFix' and ch == 'C1': continue
                u = exact(bl + [(ch, blk)], order[i + 1:])
                if u is not None: cands.append((CHUNKS[ch][1] - CHUNKS[ch][0] + 1 - u[ch], ch, ch))   # tie-break by chunk name: repeatable builds
            if not cands: ok = False; break
            cands.sort(); bl.append((cands[0][2], blk))
        if ok: blocks = bl; break
    assert blocks, 'could not pack the code'
    words, labels, listing, used = link(CHUNKS, blocks)
    for a, x in words.items(): assert out[a] == 0xFFF, hex(a); out[a] = x
    # stock games: after a game -> menu (HI-LO 0x06A6, copied GUESS 0x0BC4)
    assert out[0x06A6] == 0x608 and out[0x0BC4] == 0x626
    assert labels['hlEnd'] >> 8 == 0x06 and labels['gsEnd'] >> 8 == 0x0B
    out[0x06A6] = 0x600 | labels['hlEnd'] & 0xFF; out[0x0BC4] = 0x600 | labels['gsEnd'] & 0xFF
    # GUESS look speed. P1's GUESS pose lasts one loop (pose timer M62=0); every P2 'no' pose lasts two (M62=1),
    # so P2 characters looked left/right at half speed. Clear the pose timer M5F before each draw so every
    # character changes pose once per loop, like P1. The 3 spare words after the copied GUESS are used:
    #   0B69 CALZ 40 -> CALL 0BE4;  0BE4: LD X,5F / LD MX,0 / CALZ 40 / RET   (XP is 0 here, as the stock loop expects)
    #   0BD7 JPZ E4 -> JPZ E7 (the RET moved);  0BE3 CALL 07A5 -> JP 07A5 (tail jump, frees the old RET at 0BE4)
    for a, o, n in ((0x0B69, 0x540, 0x4E4), (0x0BD7, 0x6E4, 0x6E7), (0x0BE3, 0x4A5, 0x0A5),
                    (0x0BE4, 0xFDF, 0xB5F), (0x0BE5, 0xFFF, 0xE20), (0x0BE6, 0xFFF, 0x540), (0x0BE7, 0xFFF, 0xFDF)):
        assert out[a] == o, hex(a); out[a] = n
    assert out[0x0BE2] == 0xE47
    # Baby eating 1 px to the right, so it no longer touches the meal / snack. The baby (char 1) shares its
    # eating animation (seq 0 at 0x098B -> 0x1F8B, one looping step at 0x1F9B, x = 0x10) with chars 2, 4, 9, so the
    # baby gets its own copy in the unused sequence slots 0x1F96-0x1F99 (seq 0xB) with x = 0x12 (= +1 px).
    #   0x1F96 RETD 97 (seq B -> step 0x97);  0x1F97 LBPX CF;  0x1F98 LBPX 12;  0x1F99 RETD 97 (loop)
    #   0x1E12 (char 1, state 2 = eat; relocated 0x0B00 table) RETD 00 -> RETD B0 (M01 = seq B, M00 = 0 unchanged)
    for a, o, n in ((0x1F96, 0x100, 0x197), (0x1F97, 0x100, 0x9CF), (0x1F98, 0x100, 0x912), (0x1F99, 0x100, 0x197),
                    (0x1E12, 0x100, 0x1B0),
                    (0x1E16, 0x105, 0x1B5)):   # char 1, state 6 ('no': refusing food when full, GUESS look) -> same x+1 sequence
        assert out[a] == o, hex(a); out[a] = n
    assert out[0x1F9B] == 0x9CF and out[0x1F9C] == 0x910 and out[0x1F9D] == 0x19B
    # GUESS uses its own copy of the 'no' look as unused state C, so the baby can look from x = 0x10 there (lined up
    # with the turned pose GUESS draws at the fixed x 0x10) while its food-refusal 'no' (state 6) stays 1 px right.
    # State C = copy of state 6 in both per-state tables (0x0A00 -> 0x1Dcs, 0x0B00 -> 0x1Ecs; all state-C entries are
    # unused 0x100), except the baby's 0x0B00 entry keeps the stock RETD 05 (position sequence 0, x = 0x10).
    for c in range(12):
        for t in (0x1D00, 0x1E00):
            assert out[t + c * 16 + 0xC] == 0x100, hex(t + c * 16 + 0xC)
            out[t + c * 16 + 0xC] = out[t + c * 16 + 6]
    assert out[0x1E1C] == 0x1B5; out[0x1E1C] = 0x105
    for a in (0x0B2E, 0x0B61):
        assert out[a] == 0xE26; out[a] = 0xE2C
    # egg-B bank-0 words
    assert out[0x0781] == 0x9FF and out[0x0782] == 0x90F
    out[0x0781] = 0xE40 | labels['vPoop'] >> 8; out[0x0782] = 0x400 | labels['vPoop'] & 0xFF
    assert labels['vMs1'] >> 8 == 0x0B and labels['vMs2'] >> 8 == 0x0B and labels['vSc'] >> 8 == 0x0C
    assert out[0x0BF6] == 0x93E and out[0x0BFB] == 0x132 and out[0x0CF7] == 0x90F
    out[0x0BF6] = 0x400 | labels['vMs1'] & 0xFF; out[0x0BFB] = labels['vMs2'] & 0xFF; out[0x0CF7] = 0x400 | labels['vSc'] & 0xFF
    # sun / puff fix
    import game_slots_en
    sf = labels['SunFix']
    for i, x in enumerate(game_slots_en.sunfix(sf)): out[sf + i] = x
    assert out[0x08E2] == 0xEA4 and out[0x08E3] == 0xDC0
    out[0x08E2] = 0xE40 | sf >> 8; out[0x08E3] = sf & 0xFF
    # menu, egg select
    assert out[0x0706] == 0xE46 and out[0x0707] == 0x006
    out[0x0706] = 0xE40 | labels['GMenu'] >> 8; out[0x0707] = labels['GMenu'] & 0xFF
    es = labels['EggSel']
    for a, o, n in ((0x0984, 0x540, 0xE40 | es >> 8), (0x0985, 0x552, 0x400 | es & 0xFF), (0x0986, 0x521, 0xE45), (0x0987, 0xDA2, 0x053),
                    (0x0222, 0x521, 0xE40 | es >> 8), (0x0223, 0xD87, 0x400 | es & 0xFF), (0x0224, 0x722, 0xFFF)):
        assert out[a] == o, hex(a); out[a] = n
    # graphics
    def put(addr, prog):
        w, _, _ = AS.assemble(prog, addr)
        for i, x in enumerate(w): assert out[addr + i] == 0xFFF, hex(addr + i); out[addr + i] = x
    for s in range(5):
        top, bot = GS.window(GS.SYMBOLS[s])
        for k, h in enumerate(CG.tile_halves(top + bot)): put(lay['slot'][0] << 8 | (CG.SLOT_ROW0 + s) << 4 | 4 * k, h)
    for k, word in enumerate(CG.LABELS):
        for j, gl in enumerate(CG.label_glyphs(word)):
            put(lay['glyph'][0] << 8 | 8 * ((CG.GLYPH0 - 0x40) + 3 * k + j), gl)
    T = load(CARD_SRC)
    tcols = lambda gid: [T[0x1600 + 8 * gid + k] & 0xFF for k in range(8)]
    halves = lambda c: [[('LBPX', x) for x in c[:3]] + [('RETD', c[3])], [('LBPX', x) for x in c[4:7]] + [('RETD', c[7])]]
    cp, r0, rb, rby = lay['card']
    def tile(r, a, cols):
        h = halves(cols); put(cp << 8 | r << 4 | a, h[0]); put(cp << 8 | r << 4 | a + 4, h[1])
    for s in range(4): tile(r0 + s, 0, tcols(0x35 + s)); tile(r0 + s, 8, tcols(0x3C + s))
    tile(rb, 0, tcols(0x17)); tile(rb, 8, tcols(0x30))
    A = load(D + 'Tamagotchi-P2-A-JPtoEN.bin')
    left = big_tile(A, 0x00)[4:12]
    tile(rby, 0, left); tile(rby, 8, left[::-1])
    CG.germ(out, labels, {'E': (0x1C9E, 0x1C9F), 'K1': (0x1BE4, 0x1BEF), 'K2': (0x1AF6, 0x1AFF), 'K3': (0x11F7, 0x11FF),
                          'K4': (0x145A, 0x145F), 'K5': (0x1A6D, 0x1A6F)})
    open(outp, 'wb').write(bytes(b for w in out for b in (w >> 8, w & 0xFF)))
    if lst: open(lst, 'w').write('\n'.join(listing) + '\n')
    return used, labels, lay

if __name__ == '__main__':
    used, labels, lay = build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(lay)
    for ch, n in used.items(): print(ch, n, 'of', CHUNKS[ch][1] - CHUNKS[ch][0] + 1)
