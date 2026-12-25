# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Menu engine: the main icon menu and list menus as data (docs/MENUS.md).

The stock main menu is a jump table of 8 entries at 0x0700 (index = icon: 0 none, 1 food, 2 lights, 3 game,
4 medicine, 5 toilet, 6 status, 7 discipline; the 8th LCD icon, attention, is a status light, not selectable).
Each icon can be given another action. A list menu is a page of two lines like MEAL / SNACK: A moves the arrow
(down, then on to the next page, round to the first), B runs the chosen line's action, C goes back to the icons;
the pet's life goes on (the scheduler runs every pass) and an attention call or time-out leaves the menu.

A list menu is generated as a program of the minigame language (kind "menu") and compiled by it, so it gets the
same checker, optimizer and validator.

Actions (strings):
  "stock"            the base's own handler for that icon (only in "icons")
  "stock:<icon>"     the base's own handler of any icon: food, lights, game, medicine, toilet, status, discipline
  "meal", "snack"    the stock feeding with that choice (also remembered as the food menu's last choice)
  "lights_on", "lights_off"   the stock lights switch
  "list:<name>"      open one of the project's list menus
  "back"             back to the icon menu (same icon)
  any other string   a code label: another module's export, e.g. "GMenu", "MG_hilo"
"""
from . import minigame as MG

ICONS = ('none', 'food', 'lights', 'game', 'medicine', 'toilet', 'status', 'discipline')
MENU_TABLE = 0x0700
BACK, LEAVE = 0x051A, 0x0517          # icon menu loop: same icon kept / icon cleared (main screen)
FEED, LIGHTS_SET = 0x0722, 0x0ACF     # stock feeding with A = 0 meal / 1 snack; lights with A = 0 on / 1 off
ARROW = 0x27


class MenuError(Exception):
    pass


def stock_table(W):
    """the base's own handler address for each icon, read from its jump table (PSET p; JP a pairs)"""
    out = {}
    for i, name in enumerate(ICONS):
        p, j = W[MENU_TABLE + 2 * i], W[MENU_TABLE + 2 * i + 1]
        if p >> 4 != 0xE4 or j >> 8 != 0x0: raise MenuError(f'menu table entry {i} at 0x{MENU_TABLE + 2 * i:04X} is not PSET; JP (this base has a changed menu table)')
        out[name] = (p & 0xF) << 8 | j & 0xFF
    return out


def target(action, W, lists):
    """-> (jump target: label or address, A value or None)"""
    st = stock_table(W)
    if action.startswith('stock:'):
        k = action[6:]
        if k not in ICONS[1:]: raise MenuError(f'{action}: stock icons are {", ".join(ICONS[1:])}')
        return st[k], None
    fixed = {'meal': (FEED, 0), 'snack': (FEED, 1), 'lights_on': (LIGHTS_SET, 0), 'lights_off': (LIGHTS_SET, 1), 'back': (BACK, None)}
    if action in fixed: return fixed[action]
    if action.startswith('food:'): return f'food_{action[5:]}', None          # a food of the menus module's "foods"
    if action.startswith('list:'):
        if action[5:] not in lists: raise MenuError(f'{action}: no list menu called {action[5:]!r}')
        return list_label(action[5:]), None
    if action == 'stock': raise MenuError('"stock" is only for an icon (its own handler); use "stock:<icon>"')
    return action, None


def list_label(name): return f'MG_menu_{name}'


def line_rows(entry, W):
    """the 24 x 8 picture of one line's name: typed text (4 x 7 letters, up to 5) or 3 stock graphics"""
    if 'text' in entry:
        from .modules.font import FONT
        word = entry['text'].upper()
        if len(word) > 5: raise MenuError(f'name {word!r} is longer than 5 characters')
        bad = [ch for ch in word if ch not in FONT]
        if bad: raise MenuError(f'name {word!r}: no letter for {"".join(bad)!r} (A-Z, digits, space - ! ? .)')
        word = word.ljust(5)
        return ['.' * 24] + [''.join(FONT[ch][r] + '.' for ch in word)[:24] for r in range(7)]
    if 'stock_text' in entry: ids = stock_text_glyphs(W, *entry['stock_text'])
    elif 'glyphs' in entry: ids = [int(g, 16) if isinstance(g, str) else g for g in entry['glyphs']]
    else: raise MenuError('each entry needs "text", "stock_text" or "glyphs", and "do"')
    if len(ids) != 3: raise MenuError('"glyphs": 3 graphic ids (FF = blank)')
    from . import tables as T
    G = T.CODECS['glyphs'].decode(W)['glyphs']
    pics = []
    for g in ids:
        if g == 0xFF: pics.append(['.' * 8] * 8); continue
        if f'{g:02X}' not in G: raise MenuError(f'graphic {g:02X} is not one of this ROM\'s 64 small graphics')
        pics.append(G[f'{g:02X}'])
    return [''.join(pc[r] for pc in pics) for r in range(8)]


def list_program(name, spec, W, lists=()):
    """a list menu as a minigame-language program: each page (two lines) is one 24 x 16 picture drawn at x 8;
    the arrow is the stock arrow graphic at x 0"""
    E = spec.get('entries', [])
    if not 1 <= len(E) <= 15: raise MenuError(f'list {name}: 1-15 entries')
    n = len(E)
    rows = [line_rows(e, W) for e in E]
    pages = {}
    for p in range(0, n, 2):
        pages[f'page{p // 2}'] = {'rows': rows[p] + (rows[p + 1] if p + 1 < n else ['.' * 24] * 8)}
    prog = {'name': f'menu_{name}', 'kind': 'menu', 'vars': ['cur'], 'ram': {'idle_reload': '0x077'},
            'pictures': pages, 'start': []}
    st = prog['start']
    if spec.get('asleep') == 'back': st.append(['if', ['asleep'], [['goto', f'0x{BACK:04X}']]])
    start = spec.get('start', 0)
    if isinstance(start, dict):                       # {"ram": "0x073"} (index) or {"ram": "0x04B", "odd": 0, "even": 1}
        prog['ram']['start_ram'] = start['ram']
        if 'odd' in start: st.append(['if', ['odd', 'start_ram'], [['set', 'cur', start['odd']]], [['set', 'cur', start['even']]]])
        else: st += [['set', 'cur', 'start_ram'], ['if', ['>=', 'cur', n], [['set', 'cur', 0]]]]
    else: st.append(['set', 'cur', int(start)])
    loop = [['clear'], ['picture_n', [f'page{i // 2}' for i in range(n)], 'cur', 8, 'top'],
            ['if', ['odd', 'cur'], [['glyph', ARROW, 0, 'bottom']], [['glyph', ARROW, 0, 'top']]],
            ['present'], ['read_keys'],
            ['if', ['or', ['event_due'], ['idle_over']], [['goto', f'0x{LEAVE:04X}']]],
            ['if', ['or', ['key', 'A'], ['key', 'B'], ['key', 'C']], [['set', 'idle', 'idle_reload']]],   # as the stock keys do
            ['if', ['key', 'C'], [['beep'], ['goto', f'0x{BACK:04X}']]],
            ['if', ['key', 'B'], [['beep'], ['break']]]]
    if n > 1: loop.append(['if', ['key', 'A'], [['beep'], ['add', 'cur', 1], ['if', ['>=', 'cur', n], [['set', 'cur', 0]]]]])
    st.append(['loop', loop])
    for i, e in enumerate(E):                          # B: the chosen line's action
        t, a = target(e['do'], W, lists)
        go = ['goto', t if isinstance(t, str) else f'0x{t:04X}'] + ([a] if a is not None else [])
        st.append(go if i == n - 1 else ['if', ['==', 'cur', i], [go]])
    return prog


def stock_text_glyphs(W, addr, row):
    """the 3 glyph ids of one line of a stock two-line text (its first glyph is the arrow's place)"""
    from . import tables as T
    s = T.CODECS['texts'].decode(W)['strings'].get(addr if isinstance(addr, str) else f'0x{addr:04X}')
    if not s or len(s) != 8: raise MenuError(f'stock_text {addr}: not a two-line text of this base')
    return [int(g, 16) for g in s[4 * row + 1: 4 * row + 4]]
