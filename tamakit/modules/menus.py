# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module


class Menus(Module):
    title = 'Menus as data (main icons, list menus)'
    description = ('Gives main-menu icons other actions and adds list menus (two lines a page, A moves, B runs, C '
                   'back), e.g. the stock MEAL / SNACK and ON / OFF menus rebuilt as data, or new menus. params: '
                   '{"icons": {"food": "list:food", ...}, "lists": {"food": {"entries": [{"stock_text": ["0x0BE8", 0], '
                   '"do": "meal"}, {"text": "TREAT", "do": "snack"}], "start": {"ram": "0x073"}, "asleep": "back"}}}. '
                   'Lists need a 16 KB build (their pages are pictures in bank 1). See docs/MENUS.md.')
    families = ('P1', 'P2')
    params = {'icons': {}, 'lists': {}, 'games_return': None, 'foods': {}}   # games_return: list the compiled games go back to

    def plan(self, b, p):
        from .. import menus as M, minigame as MG
        W = b.input('base'); lists = p.get('lists') or {}
        isa = __import__('tamakit.isa', fromlist=['x'])
        try: stock = M.stock_table(W)
        except M.MenuError as e: raise ValueError(f'menus: {e}') from None
        from .minigame import place
        _foods(b, p, lists)
        for name, spec in lists.items():
            if not name.isidentifier(): raise ValueError(f'menus: list name {name!r}: letters, digits, _')
            try:
                prog = M.list_program(name, spec, W, lists)
                MG.compile_game(prog, b.family, W)            # problems in the menu's own words before placing
            except (M.MenuError, MG.GameError) as e: raise ValueError(f'menus: list {name}: {e}') from None
            place(b, prog, common=False)
        if lists and 'helpers' not in [e['use'] for e in b.c.p['modules']]:   # the small-graphics draw call (as helpers' DG)
            b.block('DG', [('label', 'DG'), ('PUSH', 'A'), ('CALZ', 0xF5), ('POP', 'A'), ('PSET', 0x07), ('JP', 0xA5)], bank=0)
            b.export('DG')
        gr = p.get('games_return')
        if gr:
            if gr not in lists: raise ValueError(f'menus: games_return {gr!r} is not one of the lists')
            if 'game_menu' in [e['use'] for e in b.c.p['modules']]: raise ValueError('menus: games_return and game_menu both give the games a menu to return to; use one')
            b.block('GMenu', [('label', 'GMenu'), ('JP', M.list_label(gr))], bank=0); b.export('GMenu')
        for icon, action in (p.get('icons') or {}).items():
            if icon not in M.ICONS[1:]: raise ValueError(f'menus: icons: {icon!r} is not one of {", ".join(M.ICONS[1:])}')
            if action == 'stock': continue
            try: t, a = M.target(action, W, lists)
            except M.MenuError as e: raise ValueError(f'menus: icon {icon}: {e}') from None
            k = M.ICONS.index(icon); at = M.MENU_TABLE + 2 * k
            old = [W[at], W[at + 1]]
            if a is None: b.write(at, [('JPFAR', t)], f'menu icon {icon}: {action}', expect=old)
            else:                              # needs A set first: a 3-word stub elsewhere
                b.block(f'icon_{icon}', [('label', f'icon_{icon}'), ('LDI', 'A', a), ('JP', t)], bank=0)
                b.write(at, [('JPFAR', f'icon_{icon}')], f'menu icon {icon}: {action}', expect=old)


def _foods(b, p, lists):
    """foods of your own: {"cake": {"as": "snack", "happy": 1, "hunger": 0, "weight": 2}}. A list line "do": "food:cake"
    notes the food in a RAM nibble and runs the stock meal / snack (its animation, its heart, its weight, the
    secrets' counting); rules on fed_meal / fed_snack then add the food's extra hearts (0-3) and weight (0-9)"""
    from .. import menus as M
    from .rules import spare_ram
    foods = p.get('foods') or {}
    used = {e['do'][5:] for L in lists.values() for e in L.get('entries') or [] if str(e.get('do', '')).startswith('food:')}
    for nm in used:
        if nm not in foods: raise ValueError(f'menus: "food:{nm}" is not one of the "foods"')
    if not foods: return
    if len(foods) > 15: raise ValueError('menus: at most 15 foods')
    mods = [e['use'] for e in b.c.p['modules']]
    if 'rules' not in mods or mods.index('rules') < mods.index('menus'): raise ValueError('menus: foods need the rules module after menus (it adds their effects)')
    free = [a for a in spare_ram(b.layout) if a not in b.c.ledger.ram]
    FK = free[0]; b.ram(FK, 'rule variable food_kind')
    X = b.shared.setdefault('rules_extra', {'vars': {}, 'rules': []}); X['vars']['food_kind'] = {'at': [f'0x{FK:03X}']}
    eq = lambda a, n: {'ram': a, 'op': '==', 'value': n}
    for k, (nm, f) in enumerate(sorted(foods.items()), 1):
        if not nm.isidentifier(): raise ValueError(f'menus: food {nm!r}: letters, digits, _')
        kind = f.get('as', 'meal')
        if kind not in ('meal', 'snack'): raise ValueError(f'menus: food {nm}: "as" is meal or snack (the animation and stock effect it starts from)')
        extra = {x: f.get(x, 0) for x in ('hunger', 'happy', 'weight')}
        for x, top in (('hunger', 3), ('happy', 3), ('weight', 9)):
            if not (isinstance(extra[x], int) and 0 <= extra[x] <= top): raise ValueError(f'menus: food {nm}: {x} is 0-{top} more than the stock {kind}')
        t, a = M.target(kind, b.input('base'), lists)
        b.block(f'food_{nm}', [('label', f'food_{nm}'), ('CALZ', 0xEF), ('LDX', FK & 0xFF), ('LDI', 'MX', k), ('LDI', 'A', a), ('JP', t)], bank=0)
        hook = 'fed_meal' if kind == 'meal' else 'fed_snack'
        R = []
        for meter, ram in (('hunger', '0x040'), ('happy', '0x041')):
            for _ in range(extra[meter]):          # a heart more: +4, and 15 at the top (the game keeps 0, 4, 8, 12, 15)
                R += [{'name': f'food {nm}: {meter} full', 'when': hook, 'if': [eq('var:food_kind', k), {'ram': ram, 'op': '>=', 'value': 12}], 'then': [{'set': ram, 'value': 15}]},     # the limit first
                      {'name': f'food {nm}: a {meter} heart more', 'when': hook, 'if': [eq('var:food_kind', k), {'ram': ram, 'op': '<', 'value': 12}], 'then': [{'add': ram, 'value': 4}]}]
        for _ in range(extra['weight']):
            R += [{'name': f'food {nm}: 1 more weight', 'when': hook, 'if': [eq('var:food_kind', k)], 'then': [{'add': '0x046', 'value': 1}]},
                  {'name': f'food {nm}: weight carries', 'when': hook, 'if': [eq('0x046', 10)], 'then': [{'set': '0x046', 'value': 0}, {'add': '0x047', 'value': 1}]}]
        R.append({'name': f'food {nm}: done', 'when': hook, 'if': [eq('var:food_kind', k)], 'then': [{'set': 'var:food_kind', 'value': 0}]})
        X['rules'] += R
    b.note(f'menus: {len(foods)} foods ({", ".join(sorted(foods))}); food kind in 0x{FK:03X}')
