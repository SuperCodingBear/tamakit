# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module

# where the stock code draws a small graphic next to the pet (PSET 0x07; CALL 0xA5: graphic id in B:A, screen place
# in X), the same on all 7 bases, and the graphics each place can draw
SITES = {0x045D: ('poop piles', ['1E', '1F']), 0x0430: ('sick skull', ['22']), 0x0427: ('sleep Z (lights on)', ['3A', '3B']),
         0x08F2: ('animations: food, snacks, flush, reactions', None)}      # None: the overlay table's graphics
CALL_A5 = [0xE47, 0x4A5]
CALL_A3 = [0xE47, 0x4A3]          # the other entry: reads the id through Y first (LDPY A,MY; LDPY B,MY)


def fill_down(v):
    """from the half's top dark pixel to its last row (bit 0 = top row): the pet goes on into the half below"""
    return 0 if not v else 0xFF ^ ((v & -v) - 1)


def fill_up(v):
    """from the half's first row to its bottom dark pixel: the pet comes from the half above"""
    return 0 if not v else (1 << v.bit_length()) - 1


def span(v): return fill_down(v) & fill_up(v)


class BehindPet(Module):
    title = 'Small graphics behind the pet'
    description = ('Chosen small graphics (poop, the sick skull, the sleep Z, food, the flush and reaction marks) are '
                   'drawn behind the pet instead of over it: in each column, the rows between the pet\'s top and bottom '
                   'pixel keep the pet, and the graphic shows only around it. params: {"behind": ["1E", "1F", ...]} '
                   '(small-graphic ids; the app lists them with their pictures). About 50 bank-0 words in small pieces, 165 more in either bank '
                   '(bank 1 on 16 KB builds frees bank 0 for games), and 22 RAM nibbles; put it before rules. '
                   '"columns_bank": "any" (default), 0 or 1.')
    families = ('P1', 'P2')
    params = {'behind': ['1E', '1F'], 'columns_bank': 'any'}

    @staticmethod
    def candidates(W):
        from .. import tables as T
        # overlay steps drawn beside the pet only: not 'none' (FF at 50), and not overlay 7 at position B0, which is the
        # lights screen's text (on English P1 graphic 17 is half of "OFF"; reported by the user 21 Dec 2026)
        ov = sorted({f'{int(s["glyph"], 16) & 0x3F:02X}' for s in T.CODECS['overlays'].decode(W)['steps']
                     if s.get('glyph') not in (None, 'FF') and s.get('pos') not in ('50', 'B0')})
        return {a: (name, g if g is not None else ov) for a, (name, g) in SITES.items()}

    def plan(self, b, p):
        mods = [e['use'] for e in b.c.p['modules']]
        want = sorted({str(x).upper().zfill(2) for x in p['behind']})
        bad = [x for x in want if not (len(x) == 2 and int(x, 16) < 0x40)]
        if bad: raise ValueError(f'behind_pet: {bad[0]} is not a small-graphic id (00-3F)')
        cands = self.candidates(b.out)
        sites = [a for a, (nm, g) in cands.items() if set(g) & set(want)]
        if not sites: raise ValueError(f'behind_pet: none of {", ".join(want)} is drawn next to the pet (choose from {", ".join(sorted({x for _, g in cands.values() for x in g}))})')
        for a in sites:
            if b.out[a:a + 2] not in (CALL_A5, CALL_A3): raise ValueError(f'behind_pet: 0x{a:04X} is not the small-graphic call on this ROM (another module changed it)')
        # 18 nibbles of page-2 RAM: the graphic (16) and the pet's outline for one column (2)
        free = [x for x in range(0x218, 0x230) if x not in b.c.ledger.ram]
        run = next((free[i:i + 22] for i in range(len(free) - 21) if free[i + 21] - free[i] == 21), None)
        if run is None: raise ValueError('behind_pet: needs 22 free RAM nibbles in 0x218-0x22F (put it before rules)')
        b.ram(run, 'behind_pet: a graphic and one column of the pet\'s outline')
        SCR, TMP, T2 = run[0] & 0xFF, run[16] & 0xFF, run[20] & 0xFF
        helpers = []
        # the outline fills, worked out in code (no tables): A = a nibble -> A; a byte B:A -> TMP (low), TMP+1 (high)
        helpers += [('label', 'BpFD4'), ('CPI', 'A', 0), ('JPZ', 'fd4r'), ('LDI', 'B', 0), ('SUB', 'B', 'A'), ('AND', 'B', 'A'),   # lowest dark row ...
                          ('ADDI', 'B', 0xF), ('XORI', 'B', 0xF), ('LD', 'A', 'B'), ('label', 'fd4r'), ('RET',)]                # ... and every row below it
        helpers += [('label', 'BpFU4'), ('LD', 'B', 'A')] + [('RCF',), ('RRC', 'B'), ('OR', 'A', 'B')] * 3 + [('RET',)]   # every row above the last dark one
        helpers += [('label', 'BpFD'), ('CPI', 'A', 0), ('JPZ', 'fdh'), ('CALL', 'BpFD4'), ('LD', 'MX', 'A'), ('INCX',), ('LDI', 'MX', 0xF), ('RET',),
                         ('label', 'fdh'), ('LD', 'A', 'B'), ('CALL', 'BpFD4'), ('LDI', 'MX', 0), ('INCX',), ('LD', 'MX', 'A'), ('RET',)]
        helpers += [('label', 'BpFU'), ('CPI', 'B', 0), ('JPZ', 'ful'), ('LD', 'A', 'B'), ('CALL', 'BpFU4'), ('LDI', 'MX', 0xF), ('INCX',), ('LD', 'MX', 'A'), ('RET',),
                         ('label', 'ful'), ('CALL', 'BpFU4'), ('LD', 'MX', 'A'), ('INCX',), ('LDI', 'MX', 0), ('RET',)]
        sel = [('label', 'BpSel')]
        for i, g in enumerate(want):
            v = int(g, 16)
            sel += [('CPI', 'B', v >> 4), ('JPNZ', f'bn{i}'), ('CPI', 'A', v & 15), ('JPZ', 'BpDraw'), ('label', f'bn{i}')]
        sel += [('PSET', 0x07), ('JP', 0xA5)]                  # not chosen: the stock drawing
        b.block('BpSel', sel, bank=0)
        b.block('BpSel3', [('label', 'BpSel3'), ('LDPY', 'A', 'MY'), ('LDPY', 'B', 'MY'), ('JP', 'BpSel')], bank=0)
        D = TMP + 2                                         # (screen place - pet place) & 0x7F, as it goes along
        col = [('LD', 'A', 'MX'), ('INCX',), ('LD', 'B', 'MX'), ('INCX',),                       # the graphic's column
               ('PUSHXH',), ('PUSHXL',), ('PUSH', 'A'), ('PUSHYL',), ('PUSH', 'B'),
               ('LDX', D + 1), ('LD', 'A', 'MX'), ('ANDI', 'A', 7), ('CPI', 'A', 2), ('JPNC', 'bpo'),   # outside the pet's 16 columns?
               # the pet's outline in this column, over all 16 rows: is there pet in the other half of the column?
               ('PUSHYH',), ('PUSHYL',), ('LDRYH', 'A'), ('XORI', 'A', 8), ('LDYH', 'A'), ('LD', 'A', 'MY'), ('INCY',), ('OR', 'A', 'MY'),
               ('POPYL',), ('POPYH',), ('JPZ', 'bpa'),
               ('LDRYH', 'A'), ('FAN', 'A', 8), ('JPZ', 'bpt'),
               ('LD', 'A', 'MY'), ('INCY',), ('LD', 'B', 'MY'), ('LDX', TMP), ('CALL', 'BpFU'), ('JP', 'bpm'),        # lower half, pet above
               ('label', 'bpt'), ('LD', 'A', 'MY'), ('INCY',), ('LD', 'B', 'MY'), ('LDX', TMP), ('CALL', 'BpFD'), ('JP', 'bpm'),   # upper, pet below
               ('label', 'bpa'), ('LD', 'A', 'MY'), ('INCY',), ('LD', 'B', 'MY'), ('PUSH', 'A'), ('PUSH', 'B'),    # only this half
               ('LDX', TMP), ('CALL', 'BpFD'), ('POP', 'B'), ('POP', 'A'), ('LDX', T2), ('CALL', 'BpFU'),
               ('LDX', T2), ('LD', 'A', 'MX'), ('LDX', TMP), ('AND', 'MX', 'A'), ('LDX', T2 + 1), ('LD', 'A', 'MX'), ('LDX', TMP + 1), ('AND', 'MX', 'A'),
               ('label', 'bpm'),
               ('LDX', TMP + 1), ('LD', 'B', 'MX'), ('XORI', 'B', 0xF), ('POP', 'A'), ('AND', 'A', 'B'), ('OR', 'MY', 'A'),
               ('POPYL',),
               ('LDX', TMP), ('LD', 'B', 'MX'), ('XORI', 'B', 0xF), ('POP', 'A'), ('AND', 'A', 'B'), ('OR', 'MY', 'A'),
               ('INCY',), ('INCY',), ('JP', 'bpj'),
               ('label', 'bpo'), ('POP', 'B'), ('POPYL',), ('POP', 'A'), ('LD', 'MY', 'A'), ('INCY',), ('LD', 'MY', 'B'), ('INCY',),   # as stock
               ('label', 'bpj'), ('LDX', D), ('ADDI', 'MX', 2), ('INCX',), ('ADCI', 'MX', 0),
               ('POPXL',), ('POPXH',)]
        # entry (bank 0): save Y, then the door; the set-up arithmetic runs on the other side (BpPre, either bank)
        draw = [('label', 'BpDraw'), ('PUSHYP',), ('PUSHYH',), ('PUSHYL',), ('PUSHF',), ('DI',), ('JP', 'BpPre')]
        pre = [('label', 'BpPre'),
               ('PUSH', 'A'), ('PUSH', 'B'), ('LDRXH', 'A'), ('LDYH', 'A'), ('LDRXL', 'A'), ('LDYL', 'A'), ('LDRXP', 'A'), ('LDYP', 'A'),
               ('LDI', 'A', 0), ('LDXP', 'A'), ('LDX', 0x6C), ('LD', 'A', 'MX'), ('INCX',), ('LD', 'B', 'MX'),      # the pet's place
               ('PUSH', 'A'), ('LDI', 'A', 2), ('LDXP', 'A'), ('POP', 'A'), ('LDX', D), ('LD', 'MX', 'A'), ('INCX',), ('LD', 'MX', 'B'),
               ('LDX', D), ('LDRYL', 'A'), ('SUB', 'A', 'MX'), ('LD', 'MX', 'A'), ('INCX',), ('LDRYH', 'A'), ('SBC', 'A', 'MX'), ('LD', 'MX', 'A'),
               ('POP', 'B'), ('POP', 'A'), ('LDX', SCR), ('JP', 'BpGfx')]
        gfx = [('label', 'BpGfx'), ('POPF',),
               ('PSET', 0x07), ('CALL', 0xA5),                                                     # the graphic, into RAM (stock, bank 0)
               ('LDX', SCR), ('LDI', 'A', 0), ('PUSH', 'A'),
               ('label', 'bpc'), ('PUSHF',), ('DI',), ('JP', 'BpCol')]                             # one column: door to either bank
        # one column and the outline helpers, one block (it CALLs them, so they share its bank); in bank 1 when there is
        # room. Entered after PUSHF; DI, left by JP to BpNext, which takes the flags back: interrupts are off for one
        # column at a time (about 11 ms on the real CPU, less than one 32 Hz tick), never for the whole drawing
        cols = [('label', 'BpCol')] + col + [('JP', 'BpNext')] + helpers
        tail = [('label', 'BpNext'), ('POPF',),
                ('POP', 'A'), ('ADDI', 'A', 1), ('CPI', 'A', 8), ('JPZ', 'bpd'), ('PUSH', 'A'), ('JP', 'bpc'),
                ('label', 'bpd'), ('LDRYH', 'A'), ('LDXH', 'A'), ('LDRYL', 'A'), ('LDXL', 'A'), ('LDRYP', 'A'), ('LDXP', 'A'),
                ('POPYL',), ('POPYH',), ('POPYP',), ('RET',)]
        b.block('BpDraw', draw, bank=0)
        b.block('BpGfx', gfx, bank=0)
        b.block('BpNext', tail, bank=0)
        side = None if p.get('columns_bank', 'any') == 'any' else int(p['columns_bank'])
        b.block('BpPre', pre, bank=side)
        b.block('BpCol', cols, bank=side)
        for a in sites:
            ent, old = ('BpSel3', CALL_A3) if b.out[a:a + 2] == CALL_A3 else ('BpSel', CALL_A5)
            b.write_later(a, 2, lambda L, ent=ent: [0xE40 | L[ent] >> 8 & 0x1F, 0x400 | L[ent] & 0xFF], f'behind_pet: {cands[a][0]}', expect=old)
        if 0x045D in sites:                 # poop behind: the stock shift of the picture away from the poop goes (the pet stays put)
            b.write(0x0441, [0x056], 'behind_pet: no shift of the picture for the poop (JP past it)', expect=[b.out[0x0441]], kind='code')
        b.note(f'behind the pet: {", ".join(want)} at {", ".join(f"0x{a:04X}" for a in sites)}')
