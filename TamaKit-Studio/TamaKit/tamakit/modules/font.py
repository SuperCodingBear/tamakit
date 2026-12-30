"""4 x 7 letters for menu names, in the style of the stock MEAL / SNACK glyphs (the first 14 are the shipped ones)."""
FONT = {
 'G': ['.##.', '#..#', '#...', '#.##', '#..#', '#..#', '.###'], 'U': ['#..#', '#..#', '#..#', '#..#', '#..#', '#..#', '.##.'],
 'E': ['####', '#...', '#...', '###.', '#...', '#...', '####'], 'S': ['.##.', '#..#', '#...', '.##.', '...#', '#..#', '.##.'],
 'H': ['#..#', '#..#', '#..#', '####', '#..#', '#..#', '#..#'], 'I': ['###.', '.#..', '.#..', '.#..', '.#..', '.#..', '###.'],
 '-': ['....', '....', '....', '###.', '....', '....', '....'], 'L': ['#...', '#...', '#...', '#...', '#...', '#...', '####'],
 'O': ['.##.', '#..#', '#..#', '#..#', '#..#', '#..#', '.##.'], 'C': ['.##.', '#..#', '#...', '#...', '#...', '#..#', '.##.'],
 'A': ['.##.', '#..#', '#..#', '####', '#..#', '#..#', '#..#'], 'R': ['###.', '#..#', '#..#', '###.', '#.#.', '#..#', '#..#'],
 'D': ['###.', '#..#', '#..#', '#..#', '#..#', '#..#', '###.'], 'T': ['###.', '.#..', '.#..', '.#..', '.#..', '.#..', '.#..'],
 # added for M4 (any menu name)
 'B': ['###.', '#..#', '#..#', '###.', '#..#', '#..#', '###.'], 'F': ['####', '#...', '#...', '###.', '#...', '#...', '#...'],
 'J': ['...#', '...#', '...#', '...#', '...#', '#..#', '.##.'], 'K': ['#..#', '#..#', '#.#.', '##..', '#.#.', '#..#', '#..#'],
 'M': ['#..#', '####', '####', '#..#', '#..#', '#..#', '#..#'], 'N': ['#..#', '##.#', '##.#', '#.##', '#.##', '#..#', '#..#'],
 'P': ['###.', '#..#', '#..#', '###.', '#...', '#...', '#...'], 'Q': ['.##.', '#..#', '#..#', '#..#', '#.##', '#..#', '.###'],
 'V': ['#..#', '#..#', '#..#', '#..#', '#..#', '.##.', '.##.'], 'W': ['#..#', '#..#', '#..#', '#..#', '####', '####', '#..#'],
 'X': ['#..#', '#..#', '.##.', '.##.', '.##.', '#..#', '#..#'], 'Y': ['#.#.', '#.#.', '#.#.', '.#..', '.#..', '.#..', '.#..'],
 'Z': ['####', '...#', '..#.', '.##.', '.#..', '#...', '####'],
 '0': ['.##.', '#..#', '#.##', '####', '##.#', '#..#', '.##.'], '1': ['.#..', '##..', '.#..', '.#..', '.#..', '.#..', '###.'],
 '2': ['.##.', '#..#', '...#', '..#.', '.#..', '#...', '####'], '3': ['###.', '...#', '...#', '.##.', '...#', '...#', '###.'],
 '4': ['#..#', '#..#', '#..#', '####', '...#', '...#', '...#'], '5': ['####', '#...', '###.', '...#', '...#', '#..#', '.##.'],
 '6': ['.##.', '#...', '#...', '###.', '#..#', '#..#', '.##.'], '7': ['####', '...#', '...#', '..#.', '.#..', '.#..', '.#..'],
 '8': ['.##.', '#..#', '#..#', '.##.', '#..#', '#..#', '.##.'], '9': ['.##.', '#..#', '#..#', '.###', '...#', '...#', '.##.'],
 ' ': ['....'] * 7, '!': ['.#..', '.#..', '.#..', '.#..', '.#..', '....', '.#..'],
 '?': ['.##.', '#..#', '...#', '..#.', '.#..', '....', '.#..'], '.': ['....'] * 6 + ['.#..'],
}


def name_glyphs(word):
    """a name of up to 5 characters -> 3 glyphs of 8 columns (4 px letters + 1 px gap), each 7 LBPX + RETD"""
    word = word.upper()
    if len(word) > 5: raise ValueError(f'menu name {word!r} is longer than 5 characters')
    bad = [ch for ch in word if ch not in FONT]
    if bad: raise ValueError(f'menu name {word!r}: no letter for {"".join(bad)!r} (letters A-Z, digits, space - ! ? .)')
    word = word.ljust(5)
    rows = ['.' * 24] + [''.join(FONT[ch][r] + '.' for ch in word)[:24] for r in range(7)]
    cols = [sum(1 << y for y in range(8) if rows[y][x] == '#') for x in range(24)]
    return [[('LBPX', c) for c in cols[8 * k: 8 * k + 7]] + [('RETD', cols[8 * k + 7])] for k in range(3)]


def line_pictures(text, n):
    """render a line of text into n 8 x 8 glyph pictures (rows 1-7, 4 px letters + 1 px gap, left aligned)"""
    text = text.upper(); room = (8 * n + 1) // 5
    if len(text) > room: raise ValueError(f'{text!r} needs {len(text) * 5 - 1} pixels; these {n} glyphs hold {room} letters')
    bad = [ch for ch in text if ch not in FONT]
    if bad: raise ValueError(f'{text!r}: no letter for {"".join(bad)!r} (letters A-Z, digits, space - ! ? .)')
    w = 8 * n
    rows = ['.' * w] + [(''.join(FONT[ch][r] + '.' for ch in text) + '.' * w)[:w] for r in range(7)]
    return [[row[8 * k:8 * k + 8] for row in rows] for k in range(n)]


def raise_glyph_limit(b):
    """the stock letter routine (0x07A3) draws letters 0x00-0x3F only (CPI B,4 at 0x07AB) and blanks the rest;
    letters 0x40-0x5F live at 0x1800-0x18FF (16 KB builds). Raise the limit once, whichever module needs it first."""
    if b.read(0x07AB) == [0xDD6]: return
    b.write(0x07AB, [0xDD6], 'glyph ids up to 0x5F (page index 8)', expect=_Hook(1, "5ddc1801ae95349d08978897618b6efe93136a8d4defbc1e84e84d25374b0342"))


def glyph_page8(b, page=0x18, row=0xF, offset=0):
    """route letter page 8 (letters 0x40-0x5F) on builds without a two-egg draw stub. The stock fetch at 0x0000 keeps
    page & 7, so page 8 would read stock page 0x10. Same structure as the two-egg stubs (without the egg offset): at
    0x1023 test the full page (M02) for 8 and go to a 4-word handler in the letters' own page (row `row`), which
    fetches from that page. P1 uses page 0x18 (row F); single-egg P2 builds use the layout's name page."""
    isa = __import__('tamakit.isa', fromlist=['x'])
    hi = page << 8 | row << 4 | offset
    handler = isa.assemble([('POPA',), ('LDM', 'A', 0), ('LDM', 'B', 1), ('JPBA',)], hi)[0]
    if b.read(0x1023) != [0xFE8]:
        if b.read(hi, 4) == handler: return                     # two_eggs did it
        raise ValueError('the draw stub at 0x1023 was changed by another module; letters 0x40-0x5F cannot be routed')
    b.expect(0x1024, _Hook(6, "ef00a6ad541ac0ff551fe602a2777e73232775aefeb074b9efa082bc9781161a"), 'free words after the draw stub')
    b.write(0x1023, isa.assemble([('PUSHA',), ('LDM', 'A', 2), ('CPI', 'A', 8), ('PSET', 0x10 | page & 0xF), ('JPZ', hi & 255), ('POPA',), ('JPBA',)], 0x1023)[0],
            f'draw stub: letter page 8 -> handler at 0x{hi:04X}', kind='code')
    b.write(hi, handler, f'letter page 8 -> page 0x{page:02X}', kind='code')

from ..compiler import Sealed as _Hook
