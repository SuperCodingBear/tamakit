from . import Module
from . import _legacy


SHAPES = {   # inner 6 x 10 picture of each card face, as shipped (Card Match v4)
 0: ['......', '......', '......', '.####.', '.####.', '.####.', '.####.', '......', '......', '......'],
 1: ['......', '......', '......', '..##..', '.####.', '.####.', '..##..', '......', '......', '......'],
 2: ['......', '......', '..##..', '..##..', '.####.', '.####.', '..##..', '..##..', '......', '......'],
 3: ['......', '......', '......', '..##..', '..##..', '..##..', '..##..', '......', '......', '......'],
}
BACK = ['#.#.#.', '.#.#.#', '#.#.#.', '.#.#.#', '#.#.#.', '.#.#.#', '#.#.#.', '.#.#.#', '#.#.#.', '.#.#.#']   # card back pattern


def check_card_art(shapes, back):
    if len(shapes) != 4 or any(len(sh) != 10 or any(len(r) != 6 for r in sh) for sh in shapes) or len(back) != 10 or any(len(r) != 6 for r in back):
        raise ValueError('card pictures: 4 shapes and a back, each 10 rows of 6 characters (# = dot)')


def card_glyphs(baby_src, shapes=None, back=None):
    """glyph pictures (8 x 8 rows): tops 3C-3F, bottoms 35-38, back 17 / 30, baby side tile 0E / 28 (from the ROM)"""
    card = lambda inner: ['.######.'] + ['#' + r + '#' for r in inner] + ['.######.']
    G = {}
    shapes = shapes or [SHAPES[i] for i in range(4)]; back = back or BACK; check_card_art(shapes, back)
    for s, inner in enumerate(shapes):
        c = card(inner); G[0x3C + s] = ['........'] * 2 + c[:6]; G[0x35 + s] = c[6:] + ['........'] * 2
    c = card(back); G[0x17] = ['........'] * 2 + c[:6]; G[0x30] = c[6:] + ['........'] * 2
    G2 = _legacy.get('game_cards2').gfx(baby_src); G[0x0E] = G2[0x0E]; G[0x28] = G2[0x28]
    return G


class CardsHiLo(Module):
    title = 'CARDS and HI-LO minigames'
    description = ('Card Match (find the CPU card: A flips the choice, B reveals) and Higher/Lower (a digit 1-9 on the left '
                   'card, A = lower, B = higher), one engine (mode in RAM M0B). 5 rounds; 3 or more wins = +1 heart. The '
                   'current pet watches HI-LO. CARDS keeps the small spectator. Card pictures: JPBA tiles in page 0D rows 1-4; card tops in glyphs 0x3C-0x3F.')
    families = ('P1',)
    requires = ('helpers', 'game_menu')
    exports = ('Card', 'HL')
    params = {'shapes': None, 'back': None}   # card faces / back: 10 rows of 6 ('#' = dot); None = as shipped

    def plan(self, b, p):
        CG = _legacy.get('combo_games'); G2 = _legacy.get('game_cards2'); isa = __import__('tamakit.isa', fromlist=['x'])
        b.ram(0x0B, 'card game mode (0 = cards, 1 = higher/lower)')
        main, hl, draw, tH, face, offs, score = CG.cards()
        # C/D fragment the main bank. Split only after unconditional jumps.
        # Two eggs reserve different gaps, leaving a longer run for the input loop.
        mods = {m['use'] for m in b.c.p['modules']}
        cuts = {}
        if 'roster' in mods:
            cuts = {'main': ('result', 'Miss')} if 'two_eggs' in mods else {
                'main': ('round', 'NoA'), 'draw': ('look', 'Look')}
        locked = {key for ch in b.c.p.get('placement', {}).get('chunks', {}).values()
                  for key in ch['blocks']}
        for name, prog in (('main', main), ('hl', hl), ('draw', draw), ('face', face), ('tH', tH), ('Offs', offs), ('Score', score)):
            if name in cuts:
                part, label = cuts[name]
                # A lock saved before splitting still names the whole block.
                if 'cards_hilo/'+name not in locked or 'cards_hilo/'+part in locked:
                    cut = prog.index(('label', label))
                    b.block(part, prog[cut:], bank=0)
                    prog = prog[:cut]
            b.block(name, prog, bank=0)
        # card graphics, drawn from the shape tables and the baby's side tile of this ROM
        G = card_glyphs(b.input('base'), p['shapes'], p['back'])
        cols = lambda gid: [sum(1 << y for y in range(8) if G[gid][y][x] == '#') for x in range(8)]
        halves = lambda c: [[('LBPX', x) for x in c[:3]] + [('RETD', c[3])], [('LBPX', x) for x in c[4:7]] + [('RETD', c[7])]]
        tiles = {(s + 1, 0): 0x35 + s for s in range(4)}
        tiles.update({(1, 8): 0x17, (2, 8): 0x30, (3, 8): 0x0E, (4, 8): 0x28})
        for (r, c), gid in tiles.items():
            h = halves(cols(gid))
            for k in (0, 1):
                a = CG.CARD_PAGE << 8 | r << 4 | c + 4 * k
                b.write(a, isa.assemble(h[k], a)[0], f'card tile {gid:02X} half {k}')
        for k in range(4):                          # card tops: glyphs 3C-3F (empty in the stock ROM)
            base = 0x1600 + 8 * (0x3C + k); old = b.read(base, 8)
            if any(w & 0xFF for w in old): raise ValueError(f'glyph {0x3C + k:02X} is not empty')
            b.write(base, [(old[j] & 0xF00) | cols(0x3C + k)[j] for j in range(8)], f'card top glyph {0x3C + k:02X}', expect=old)
