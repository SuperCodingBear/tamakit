from . import Module

HOUR_SITE = 0x05B6           # LDX 0x08; CALL E3: the hour (B:A, binary) into its digits M8 / M9 (12-hour, bit 3 of M9 = PM)
# the face's place: LBPX C4 into M3A / M3B before each of the 3 calls of 05A6 (P1J 0x02A1, 0x04F1, 0x0592; P1-EN-retail 0x0298, ...;
# P2 0x02A2, ...). C4 = top half, column 2; 44 = bottom half (the AM / PM mark then goes to the top); 2 a column.
def pos_sites(W): return [a for a in range(0x0200, 0x0600) if W[a] == 0x9C4 and 0x4A6 in W[a + 1:a + 3]]
# the seconds bar under the time: five small pictures (page 5, 0x1550: 20 = empty chevron, 21 = filled), at X = E2
# (bottom half, column 17), drawn after the face (P1J 0x02AC, P1-EN-retail 0x02A3, P2 0x02AD: LDX 0xE2)
def bar_site(W): return [a for a in range(0x0280, 0x02C0) if W[a] == 0xBE2]
BAR_PICS = 0x1550
STOCK_BAR = [['...', '...', '#..', '.#.', '..#', '.#.', '#..', '...'], ['...', '...', '#..', '##.', '###', '##.', '#..', '...']]   # [empty, filled] as on the toy
AMPM_SITE = 0x05C2           # ORI A, 0A; LDI B, 0: the AM / PM mark's graphic (0A / 0B), then PSET 07; CALL A5 draws it


class Clock(Module):
    title = 'Clock: 24-hour time, where the time sits, the seconds bar'
    description = ('The clock screen shows the hour as 0-23 instead of 1-12 with AM / PM: the hour digits are worked '
                   'out by a small routine in place of the 12-hour conversion, and the AM / PM mark is left out. '
                   'params: {"hours": 24, "shift": 0, "row": "top", "bar": "stock"}. shift: the time -2 to +2 columns; '
                   'row: "top" (as the toy) or "bottom" (the time in the lower half, AM / PM above it; the seconds bar '
                   'then goes to the top half); bar: "stock", "hidden", or two pictures of 3 x 8 dots [empty, filled] '
                   'for the five seconds marks (drawn 3 columns apart). P1 and P2 (the clock face is the same code at the same place on the supported P1/P2 bases).')
    families = ('P1', 'P2')
    params = {'hours': 12, 'shift': 0, 'row': 'top', 'bar': 'stock'}

    def plan(self, b, p):
        if p.get('hours') not in (12, 24): raise ValueError('clock: "hours" is 12 or 24')
        sh = p.get('shift', 0) or 0
        if sh not in range(-2, 3): raise ValueError('clock: "shift" moves the time -2 to +2 columns (more runs off the screen)')
        row = p.get('row', 'top') or 'top'
        if row not in ('top', 'bottom'): raise ValueError('clock: "row" is "top" or "bottom"')
        bar = p.get('bar', 'stock') or 'stock'
        if sh or row == 'bottom':              # the face's place: LBPX C4 into M3A / M3B before each of its 3 calls
            sites = pos_sites(b.out)
            if len(sites) != 3: raise ValueError(f'clock: the clock face\'s position byte (LBPX C4 before CALL 05A6) is at {len(sites)} places on this ROM, not 3')
            v = (0xC4 if row == 'top' else 0x44) + 2 * sh
            for a in sites: b.write(a, [0x900 | v], f'clock: the time {sh:+d} column(s), {row} half', expect=_Hook(1, "ebbb11c8f59b403f66668cc95e0db57bd4e2497576522ddebec771d77670abd8"))
        if bar != 'stock':
            if bar == 'hidden': pics = [['....'] * 8] * 2
            elif isinstance(bar, list) and len(bar) == 2 and all(isinstance(g, list) and len(g) == 8 and all(isinstance(r, str) and len(r) == 3 for r in g) for g in bar): pics = [[r + '.' for r in g] for g in bar]
            else: raise ValueError('clock: "bar" is "stock", "hidden" or two pictures [empty, filled], each 8 rows of 3 dots ("#" or ".")')
            # the marks are drawn 3 columns apart, so a picture's 4th column would be covered by the next mark: it is left blank
            old = b.out[BAR_PICS:BAR_PICS + 8]
            if [w & 0xF00 for w in old] != [0x900, 0x900, 0x100, 0x100] * 2: raise ValueError('clock: the seconds bar pictures (0x1550) are not as expected on this ROM')
            # 0x1550 = picture 20, the filled mark (stock: a solid chevron); 0x1554 = picture 21, the empty mark (an outline);
            # each is 4 columns, one word a column (LBPX, LBPX, RETD, RETD), bit 0 = the top dot
            empty, filled = pics
            new = [old[x] & 0xF00 | sum(1 << y for y in range(8) if g[y][x] == '#') for g in (filled, empty) for x in range(4)]
            b.write(BAR_PICS, new, f'clock: seconds bar pictures ({"hidden" if bar == "hidden" else "drawn"})', expect=old)
        if row == 'bottom' and bar != 'hidden':
            s2 = bar_site(b.out)
            if len(s2) != 1: raise ValueError('clock: the seconds bar\'s place (LDX 0xE2 after the clock face) was not found on this ROM')
            b.write(s2[0], [0xB62], 'clock: the seconds bar in the top half (the time is in the bottom half)', expect=_Hook(1, "1bf559bf6e3347d052964659a664e082ba9f437675814ce1e66220a0ca63eb65"))
        if p.get('hours', 12) == 12: return
        if _site_hash(b.out[HOUR_SITE:HOUR_SITE + 2]) != '486af1088c505ea92e61499af8ee2783bb1cc159cea78ac55189c0524165e2bc' or _site_hash(b.out[AMPM_SITE:AMPM_SITE + 2]) != '3d92ce044cfcf7a8af0cf31620275d9c6ccac092b50d76f799c4a0fc1b815c3b':
            raise ValueError('clock: the clock face (0x05B6 / 0x05C4) is not as expected on this ROM')
        # B:A = the hour 0-23 (binary): ones into M8, tens into M9 (bit 3, PM, clear)
        H = [('label', 'Clock24'), ('LDX', 0x08),
             ('CPI', 'B', 0), ('JPNZ', 'c24_hi'),
             ('CPI', 'A', 10), ('JPC', 'c24_lo'), ('ADDI', 'A', 6), ('LDI', 'B', 1), ('JP', 'c24_st'),
             ('label', 'c24_lo'), ('LDI', 'B', 0), ('JP', 'c24_st'),
             ('label', 'c24_hi'), ('CPI', 'A', 4), ('JPC', 'c24_t1'), ('ADDI', 'A', 12), ('LDI', 'B', 2), ('JP', 'c24_st'),
             ('label', 'c24_t1'), ('ADDI', 'A', 6), ('LDI', 'B', 1),
             ('label', 'c24_st'), ('LDPX', 'MX', 'A'), ('LD', 'MX', 'B'), ('RET',)]
        b.block('Clock24', H, bank=0)
        b.write_later(HOUR_SITE, 2, lambda L: [0xE40 | L['Clock24'] >> 8 & 0x1F, 0x400 | L['Clock24'] & 0xFF], 'clock: 24-hour digits', expect=_Hook(2, "486af1088c505ea92e61499af8ee2783bb1cc159cea78ac55189c0524165e2bc"))
        # the mark's draw also moves the drawing place on: draw the blank graphic 3F there instead of leaving it out
        g = __import__('tamakit.tables', fromlist=['x']).CODECS['glyphs'].decode(b.out)['glyphs'].get('3F')
        if g is None or any('#' in r for r in g): raise ValueError('clock: small graphic 3F is not blank in this build (24-hour time draws it in place of AM / PM)')
        b.write(AMPM_SITE, [0xE0F, 0xE13], 'clock: the blank graphic 3F in place of AM / PM', expect=_Hook(2, "3d92ce044cfcf7a8af0cf31620275d9c6ccac092b50d76f799c4a0fc1b815c3b"))
        b.note('clock: 24-hour time')

from ..compiler import Sealed as _Hook

from tamakit.sites import fingerprint as _site_hash
