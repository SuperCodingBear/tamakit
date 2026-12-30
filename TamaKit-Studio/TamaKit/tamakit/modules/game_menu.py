from . import Module
from . import _legacy


class GameMenu(Module):
    title = 'Game menu (GUESS / HI-LO / CARDS / SLOTS)'
    description = ('Replaces the game icon\'s direct start of the stock game with a menu in the style of MEAL / SNACK: two '
                   'names per page, A moves the arrow, B plays, C goes back; the last choice is kept in RAM M0C. After '
                   'any game ends, play returns to this menu (stock GUESS too: 0x06C4 -> 0x06FE). Names are new glyphs '
                   'up to 0x50-0x5E at 0x1880-0x18F7 (page index 8).')
    families = ('P1', 'P2')   # P2: needs a layout from bank1_tables (one egg) or p2_two_eggs
    requires = ('helpers',)
    exports = ('GMenu',)
    params = {'names': None,   # up to 5 characters each, in menu order; None = each game's own name
              'games': None}   # 1-8 with fish_stack, 1-5 normally, 1-4 on two-egg P2: "stock" (the base ROM's own game: P1 GUESS, P2 HI-LO), GUESS / HI-LO / CARDS / SLOTS,
                               # or a compiled game's label such as "MG_react"; None = the games whose modules are in the project
    # the games each family can offer: (name, target, module that provides it); "stock" = the base ROM's own game
    CATALOG = {'P1': [('GUESS', 'stock', None), ('HI-LO', 'HL', 'cards_hilo'), ('CARDS', 'Card', 'cards_hilo'), ('SLOTS', 'Slots', 'slots')],
               'P2': [('GUESS', 0x0B24, 'guess_p1'), ('HI-LO', 'stock', None), ('CARDS', 'Card', 'cards_p2'), ('SLOTS', 'Slots', 'slots')]}

    def plan(self, b, p):
        CG = _legacy.get('combo_games'); isa = __import__('tamakit.isa', fromlist=['x'])
        b.ram(0x0C, 'last game chosen in the game menu')
        mods = [e['use'] for e in b.c.p['modules']]
        cat = self.CATALOG[b.family]; stock = 0x0624 if b.family == 'P1' else 0x0606   # the base's own game: P1 GUESS, P2 HI-LO
        by_name = {n: (t, m) for n, t, m in cat}
        stock_name = next(n for n, t, m in cat if t == 'stock')
        if p['games'] is None:                            # the games whose modules are in the project, in the shipped order
            chosen = [(n, t) for n, t, m in cat if m is None or m in mods]
        else:
            limit = 4 if 'p2_two_eggs' in mods else (8 if 'fish_stack' in mods or (b.family == 'P1' and b.c.p.get('compact_games')) else 5)
            if not 1 <= len(p['games']) <= limit: raise ValueError(f'game_menu: give 1 to {limit} games')
            chosen = []
            for g in p['games']:
                if g == 'stock': chosen.append((stock_name, 'stock')); continue
                if g in by_name:
                    t, m = by_name[g]
                    if m and m not in mods: raise ValueError(f'game_menu: {g} needs the {m} module in the project')
                    chosen.append((g, t)); continue
                hit = next(((n, t) for n, t, m in cat if t == g), None)
                if hit: chosen.append(hit); continue
                if isinstance(g, str) and g.startswith('MG_'): chosen.append((g[3:].upper()[:5], g)); continue
                raise ValueError(f'game_menu: unknown game {g!r} (give "stock", {", ".join(by_name)}, or a compiled game\'s label MG_<name>)')
        labels = list(p['names']) if p.get('names') else [n for n, t in chosen]
        if len(labels) != len(chosen): raise ValueError(f'game_menu: give {len(chosen)} names, one per game ({", ".join(n for n, t in chosen)})')
        targets = [stock if t == 'stock' else t for n, t in chosen]
        N = len(chosen)
        if N == 1 and chosen[0][1] == 'stock': raise ValueError(f'game_menu: with only {chosen[0][0]} (the base\'s own game) there is nothing to choose: leave game_menu out')
        b.shared['game_menu'] = [(nm, t) for nm, (n, t) in zip(labels, chosen)]       # for the checks: what each line plays
        extra = {} if p['games'] is None and N == 4 else {'GAMES': (targets + [targets[-1]] * 4)[:4]}
        if N > 5 and b.family == 'P1':
            extra['GLYPH0'] = 0x40
        with _legacy.cg_for(b, **extra) as CGx:
            menu = CGx.game_menu(b.input()); g0 = CGx.GLYPH0; SND, BACK = CGx.SOUNDSTART, CGx.BACK
        if N != 4: menu = _resize(menu, targets, SND, BACK)
        if N == 5:
            j = menu.index(('label', 'gp2')) + 1
            menu[j:j+1] = [('CPI', 'A', 4), ('JPZ', 'gp5'), ('CALL', 'Txt1'), ('JP', 'gp3'),
                           ('label', 'gp5'), ('CALL', 'Txt2')]
            menu += [('label', 'Txt2'), ('LBPX', 255), ('LBPX', g0+12), ('LBPX', g0+13),
                     ('LBPX', g0+14), ('LBPX', 255), ('LBPX', 255), ('LBPX', 255), ('RETD', 255)]
        if N > 5:
            j = menu.index(('label', 'gp2')) + 1
            more = [('CPI', 'A', 4), ('JPC', 'page1')]
            if N >= 7:
                more += [('CPI', 'A', 6), ('JPC', 'page2'), ('CALL', 'Txt3'), ('JP', 'gp3')]
            menu[j:j+1] = more + [('label', 'page2'), ('CALL', 'Txt2'), ('JP', 'gp3'),
                                  ('label', 'page1'), ('CALL', 'Txt1')]
            for k in range(4, N, 2):
                g = g0 + 3*k
                row = [255,g,g+1,g+2,255] + ([g+3,g+4,g+5] if k+1 < N else [255]*3)
                menu += [('label', f'Txt{k//2}')] + [('LBPX', x) for x in row[:-1]] + [('RETD', row[-1])]
        from .font import name_glyphs, raise_glyph_limit, glyph_page8
        glyphs = [name_glyphs(w) for w in labels] if N > 1 else []
        if b.family == 'P1':
            b.block('GMenu', menu, bank=0); gpage = 0x18
            b.write(0x0706, [('JPFAR', 'GMenu')], 'menu: game icon opens the game menu', expect=_Hook(2, "5353cb0af0c276c8be059335c9e725c7be0b4ad1edd126573d58814d932a8253"))
            if 'stock' in [t for n, t in chosen]:
                b.write(0x06FE, [('JPFAR', 'GMenu')], 'stock GUESS: after a game, back to the game menu', expect=_Hook(2, "5e7d07579be646e6488bcfc117b994d30918181552bfb95ab77a47556fb4d077"))
                b.write(0x06C4, [0x6FE], 'stock GUESS end -> 0x06FE', expect=_Hook(1, "932fa7e598801a70afaf752e9cd7fdb70e9785cd40f5adea64b5eceec98279a7"))
        else:
            # P2: the name pages are drawn from bank 1 (slot page) through RFS; HI-LO is the stock P2 game
            if N > 1:
                it = menu.index(('label', 'Txt0')); txt, menu = menu[it:], menu[:it]
                sq = b.shared['p2_layout']['slot'][0]
                _, tl = b.place_now(txt, sq << 8, sq << 8 | 0xFF, 'menu name pages (drawn through RFS)')
            def via(name):
                a = tl[name]; return [('LDI', 'B', a >> 4 & 0xF), ('LDI', 'A', a & 0xF), ('CALL', 'RFS')]
            menu = [y for x in menu for y in (via(x[1]) if x[0] == 'CALL' and x[1] in ('Txt0', 'Txt1', 'Txt2', 'Txt3') else [x])]
            b.block('GMenu', menu, bank=0)
            gpage = b.shared['p2_layout']['glyph'][0]
            if 'stock' in [t for n, t in chosen]:
                b.block('hlEnd', [('label', 'hlEnd'), ('JP', 'GMenu')], within=(0x0600, 0x06FF))
                b.write_later(0x06A6, 1, lambda Lb: [0x600 | Lb['hlEnd'] & 0xFF], 'stock HI-LO: after a game, back to the game menu', expect=_Hook(1, "557c754d26e2667287367a856ea5fcd584f35ab796d24a6a875d1648a4637d23"))
            b.write(0x0706, [('JPFAR', 'GMenu')], 'menu: game icon opens the game menu', expect=_Hook(2, "a5908c7c8b2c481dda2e008a3dd2ea2cd721fa495745274baa81f6fe0156f4b9"))
        if b.family == 'P1':
            # The fifth name occupies 18E0-18F7, including the normal handler.
            raise_glyph_limit(b)
            glyph_page8(b, offset=8 if N == 5 else 0)
        elif 'p2_glyph_handler' in b.shared:                         # P2, one egg (bank1_tables); p2_two_eggs does its own
            raise_glyph_limit(b); glyph_page8(b, *b.shared['p2_glyph_handler'])
        for k, word in enumerate(labels if N > 1 else []):
            for j, gl in enumerate(glyphs[k]):
                a = gpage << 8 | 8 * ((g0 - 0x40) + 3 * k + j)
                b.write(a, isa.assemble(gl, a)[0], f'menu name {word} glyph {j}')


def _resize(menu, targets, SND, BACK):
    """the shipped 4-game menu resized to len(targets) games: the choice count, the jump to the chosen game, a blank line
    for an odd count; one game: the game icon starts it (no menu), and its end comes back to it"""
    N = len(targets)
    if N == 1:
        return [('label', 'GMenu'), ('CALZ', 0xB3), ('JPNZ', BACK), ('JP', targets[0])]
    out = []; i = 0
    while i < len(menu):
        ln = menu[i]
        if ln == ('LDI', 'A', 4) and i + 2 < len(menu) and menu[i + 2] == ('CALL', SND): out.append(('LDI', 'A', N)); i += 1; continue
        if ln == ('CPI', 'A', 1) and menu[i + 1][0] == 'JPC':                # the 4-way jump -> N-way
            for k, t in enumerate(targets[:-1]): out += [('CPI', 'A', k), ('JPZ', t)]
            out.append(('JP', targets[-1])); i += 6; continue
        out.append(ln); i += 1
    if N == 3:                                     # page 2 shows the third name and an empty line
        j = out.index(('label', 'Txt1')); g = out[j + 2][1]
        out[j + 1:j + 9] = [('LBPX', 0xFF), ('LBPX', g), ('LBPX', g + 1), ('LBPX', g + 2), ('LBPX', 0xFF), ('LBPX', 0xFF), ('LBPX', 0xFF), ('RETD', 0xFF)]
    return out

from ..compiler import Sealed as _Hook
