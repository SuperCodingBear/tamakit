# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module

EVENTS = {   # what raises (or lowers) a meter: a rules hook, or a change seen on the tick
    'meal': 'fed_meal', 'snack': 'fed_snack', 'game': 'game_played', 'cleaned': 'tick', 'medicine': 'tick', 'scolded': 'tick'}


class CareMeters(Module):
    title = 'Care meters of your own'
    description = ('Meters the stock pet does not have (energy, hygiene, fun, ...), 0-15 each: each falls by "by" every '
                   '"every" minutes while awake, and rises with what you choose: sleep (per minutes asleep), meals, '
                   'snacks, games, clean-ups, medicine, scoldings. A new egg starts each at "start". Secrets read them '
                   '(condition {"type": "meter", "name": "energy", "op": ">=", "value": 10}); "status_screen" adds MG_meters '
                   '(each meter\'s name and value; A next, C done) for the game menu. params: {"meters": [{"name": "energy", '
                   '"start": 15, "falls": {"every": 10, "by": 1}, "rises": {"asleep": {"every": 5, "by": 1}, "snack": 2, '
                   '"game": 3}}], "status_screen": true}. Put it before secrets and rules; needs rules.')
    families = ('P1', 'P2')
    requires = ('rules',)
    params = {'meters': [], 'status_screen': None}

    def plan(self, b, p):
        from .rules import spare_ram
        mods = [e['use'] for e in b.c.p['modules']]
        if mods.index('rules') < mods.index(self.id): raise ValueError('care_meters: put it before the rules module (it adds rules there)')
        ms = p['meters'] or []
        if not 1 <= len(ms) <= 6: raise ValueError('care_meters: 1-6 meters')
        free = [a for a in spare_ram(b.layout) if a not in b.c.ledger.ram]
        need = 2 * len(ms) + 5
        if len(free) < need: raise ValueError(f'care_meters: needs {need} free RAM nibbles')
        X = b.shared.setdefault('rules_extra', {'vars': {}, 'rules': []}); R = X['rules']
        def claim(name):
            a = free.pop(0); b.ram(a, f'rule variable {name}'); X['vars'][name] = {'at': [f'0x{a:03X}']}; return a
        MIN, POOP, SICK, DISC = claim('cm_min'), claim('cm_poop'), claim('cm_sick'), claim('cm_disc')
        eq = lambda a, n: {'ram': a, 'op': '==', 'value': n}
        awake, asleep = {'ram': '0x04A', 'bit': 3, 'is': 0}, {'ram': '0x04A', 'bit': 3, 'is': 1}
        alive = {'ram': '0x05D', 'op': '!=', 'value': 0}
        shared = {}
        R.append({'name': 'meters: a minute passed', 'when': 'tick', 'if': [{'ram': '0x012', 'op': '!=', 'ram2': 'var:cm_min'}],
                  'then': [{'copy': '0x012', 'to': 'var:cm_min'}, {'set': 'var:cm_tick', 'value': 1}]})
        X['vars']['cm_tick'] = 1
        def change(v, by):             # add by (negative: take), kept within 0-15
            # the limit first: rules run in order, and the add would otherwise be seen by the limit's check
            if by >= 0: return [[{'ram': v, 'op': '>', 'value': 15 - by}], [{'set': v, 'value': 15}]], [[{'ram': v, 'op': '<=', 'value': 15 - by}], [{'add': v, 'value': by}]]
            by = -by; return [[{'ram': v, 'op': '<', 'value': by}], [{'set': v, 'value': 0}]], [[{'ram': v, 'op': '>=', 'value': by}], [{'sub': v, 'value': by}]]
        def rules_for(nm, when, ifs, v, by):
            for cond, act in change(v, by): R.append({'name': f'meter {nm}: {"+" if by >= 0 else ""}{by}', 'when': when, 'if': ifs + cond, 'then': act})
        for m in ms:
            nm = m.get('name')
            if not (isinstance(nm, str) and nm.isidentifier() and len(nm) <= 8): raise ValueError('care_meters: each meter has a "name" (letters, digits, _; at most 8)')
            V, C = claim(f'm_{nm}'), claim(f'mc_{nm}')
            v, c = f'var:m_{nm}', f'var:mc_{nm}'
            shared[nm] = V
            st = m.get('start', 15)
            if not (isinstance(st, int) and 0 <= st <= 15): raise ValueError(f'care_meters: {nm}: start 0-15')
            R.append({'name': f'meter {nm}: a new egg', 'when': 'tick', 'if': [eq('0x05D', 0)], 'then': [{'set': v, 'value': st}, {'set': c, 'value': 0}]})
            fall = m.get('falls') or {}
            if fall:
                ev, by = fall.get('every', 10), fall.get('by', 1)
                if not (1 <= ev <= 15 and 1 <= by <= 15): raise ValueError(f'care_meters: {nm}: falls every 1-15 minutes by 1-15')
                R.append({'name': f'meter {nm}: minutes awake', 'when': 'tick', 'if': [eq('var:cm_tick', 1), awake, alive], 'then': [{'add': c, 'value': 1}]})
                R.append({'name': f'meter {nm}: time to fall', 'when': 'tick', 'if': [{'ram': c, 'op': '>=', 'value': ev}], 'then': [{'set': c, 'value': 0}, {'set': 'var:cm_due', 'value': 1}]})
                X['vars']['cm_due'] = 1
                rules_for(nm, 'tick', [eq('var:cm_due', 1)], v, -by)
                R.append({'name': f'meter {nm}: fallen', 'when': 'tick', 'if': [], 'then': [{'set': 'var:cm_due', 'value': 0}]})
            for what, val in (m.get('rises') or {}).items():
                if what == 'asleep':
                    ev, by = val.get('every', 5), val.get('by', 1)
                    if not (1 <= ev <= 15 and 1 <= by <= 15): raise ValueError(f'care_meters: {nm}: asleep: every 1-15 minutes, by 1-15')
                    R.append({'name': f'meter {nm}: minutes asleep', 'when': 'tick', 'if': [eq('var:cm_tick', 1), asleep, alive], 'then': [{'add': c, 'value': 1}]})
                    R.append({'name': f'meter {nm}: rested', 'when': 'tick', 'if': [asleep, {'ram': c, 'op': '>=', 'value': ev}], 'then': [{'set': c, 'value': 0}, {'set': 'var:cm_due', 'value': 2}]})
                    X['vars']['cm_due'] = 1
                    rules_for(nm, 'tick', [eq('var:cm_due', 2)], v, by)
                    R.append({'name': f'meter {nm}: rest done', 'when': 'tick', 'if': [eq('var:cm_due', 2)], 'then': [{'set': 'var:cm_due', 'value': 0}]})
                    continue
                if what not in EVENTS: raise ValueError(f'care_meters: {nm}: "rises" by {what!r}: one of asleep, {", ".join(EVENTS)}')
                if not (isinstance(val, int) and -15 <= val <= 15 and val): raise ValueError(f'care_meters: {nm}: {what}: -15..15 (not 0)')
                hook = EVENTS[what]
                ifs = {'cleaned': [eq('0x04D', 0), eq('var:cm_poop', 1)], 'medicine': [{'ram': '0x048', 'bit': 3, 'is': 0}, eq('var:cm_sick', 1)],
                       'scolded': [{'ram': 'var:cm_disc', 'op': '<', 'ram2': '0x043'}]}.get(what, [])
                rules_for(nm, hook, ifs + [alive], v, val)
        R.append({'name': 'meters: minute done', 'when': 'tick', 'if': [], 'then': [{'set': 'var:cm_tick', 'value': 0}]})
        # what the tick sees change: poop cleaned, cured, scolded (the "seen" copies move after the meters' rules)
        R += [{'name': 'meters: poop seen', 'when': 'tick', 'if': [{'ram': '0x04D', 'op': '!=', 'value': 0}], 'then': [{'set': 'var:cm_poop', 'value': 1}]},
              {'name': 'meters: no poop', 'when': 'tick', 'if': [eq('0x04D', 0)], 'then': [{'set': 'var:cm_poop', 'value': 0}]},
              {'name': 'meters: sick seen', 'when': 'tick', 'if': [{'ram': '0x048', 'bit': 3, 'is': 1}], 'then': [{'set': 'var:cm_sick', 'value': 1}]},
              {'name': 'meters: well', 'when': 'tick', 'if': [{'ram': '0x048', 'bit': 3, 'is': 0}], 'then': [{'set': 'var:cm_sick', 'value': 0}]},
              {'name': 'meters: discipline seen', 'when': 'tick', 'if': [], 'then': [{'copy': '0x043', 'to': 'var:cm_disc'}]}]
        b.shared['meters'] = shared
        menu = next((e.get('params', {}).get('games') or [] for e in b.c.p['modules'] if e['use'] == 'game_menu'), [])
        if p.get('status_screen') if p.get('status_screen') is not None else 'MG_meters' in menu:   # by default: when the game menu lists it
            from .minigame import place
            place(b, status_program(ms, shared))
            b.note('care_meters: the status screen is MG_meters (add it to game_menu "games")')
        b.note('care_meters: ' + ', '.join(f'{k} 0x{a:03X}' for k, a in shared.items()))


def status_program(ms, shared):
    """one page a meter: its name (menu font, up to 5 letters) and its value 0-15; A = next, C = done"""
    from .font import FONT
    pics = {}
    for i, m in enumerate(ms):
        word = ''.join(ch for ch in m['name'].upper() if ch in FONT)[:5].ljust(5)
        rows = ['.' * 24] + [''.join(FONT[ch][r] + '.' for ch in word)[:24] for r in range(7)]
        pics[f'n{i}'] = {'rows': [r.ljust(24, '.')[:24] for r in rows]}
    ram = {f'v{i}': f'0x{shared[m["name"]]:03X}' for i, m in enumerate(ms)}
    pages = []
    for i in range(len(ms)):
        show = [['clear'], ['picture', f'n{i}', 4, 'top'], ['set', 't', 0], ['set', 'o', f'v{i}'],
                ['if', ['>=', f'v{i}', 10], [['set', 't', 1], ['sub', 'o', 10]]],
                ['if', ['==', 't', 1], [['digit', 't', 12, 'bottom']]], ['digit', 'o', 16, 'bottom'], ['present']]
        wait = ['loop', [['wait', 2], ['read_keys'], ['if', ['key', 'C'], [['quit']]], ['if', ['key', 'A'], [['break']]], ['if', ['key', 'B'], [['break']]]]]
        pages += show + [wait]
    return {'name': 'meters', 'title': 'METER', 'about': 'care meters', 'vars': ['t', 'o'], 'ram': ram, 'pictures': pics,
            'start': [['start_checks'], ['read_keys'], ['loop', pages]]}
