# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module

DAYS = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]      # February has 29: the toy does not know the year


class Calendar(Module):
    title = 'Calendar and special days'
    description = ('A date the P1 / P2 do not keep: month and day in spare RAM, moved on at midnight by the clock, and '
                   'a "set the date" screen for the game menu (MG_date: A = next month, B = next day, C = done). '
                   'Special days light a flag that scenes (backgrounds) and secrets (condition "special_day") read. '
                   'params: {"start": [12, 24], "events": [{"name": "christmas", "month": 12, "day": 25}], '
                   '"set_screen": true}. Put it before scenes, secrets and rules; needs rules (it adds its rules there) '
                   'and helpers for the set screen.')
    families = ('P1', 'P2')
    requires = ('rules',)
    params = {'start': [1, 1], 'events': [], 'set_screen': None}

    def plan(self, b, p):
        from .rules import spare_ram
        mods = [e['use'] for e in b.c.p['modules']]
        if mods.index('rules') < mods.index(self.id): raise ValueError('calendar: put it before the rules module (it adds rules there)')
        m0, d0 = p['start']
        if not (1 <= m0 <= 12 and 1 <= d0 <= DAYS[m0 - 1]): raise ValueError('calendar: "start" is [month, day], a real date')
        ev = p['events'] or []
        if len(ev) > 15: raise ValueError('calendar: at most 15 special days')
        for i, e in enumerate(ev):
            if not (isinstance(e.get('name'), str) and e['name'].isidentifier()): raise ValueError(f'calendar: special day {i + 1}: a "name" (letters, digits, _)')
            if not (1 <= e.get('month', 0) <= 12 and 1 <= e.get('day', 0) <= DAYS[e['month'] - 1]): raise ValueError(f'calendar: {e["name"]}: month 1-12 and a day that month has')
        free = [a for a in spare_ram(b.layout) if a not in b.c.ledger.ram]
        if len(free) < 5: raise ValueError('calendar: needs 5 free RAM nibbles')
        M, DT, DO, LATE, EV = free[:5]
        V = {'cal_m': M, 'cal_dt': DT, 'cal_do': DO, 'cal_late': LATE, 'cal_ev': EV}
        for k, a in V.items(): b.ram(a, f'rule variable {k}')        # the rules module takes them over by this name
        b.shared['calendar'] = dict(month=M, day_t=DT, day_o=DO, event=EV, events=[e['name'] for e in ev])
        X = b.shared.setdefault('rules_extra', {'vars': {}, 'rules': []})
        X['vars'].update({k: {'at': [f'0x{a:03X}']} for k, a in V.items()})
        eq = lambda a, n: {'ram': a, 'op': '==', 'value': n}
        hour = lambda op, n: {'ram': ['0x014', '0x015'], 'op': op, 'value': n}
        R = X['rules']
        R.append({'name': 'calendar: no date yet (power-on): the start date', 'when': 'tick', 'if': [eq('var:cal_m', 0)],
                  'then': [{'set': 'var:cal_m', 'value': m0}, {'set': 'var:cal_dt', 'value': d0 // 10}, {'set': 'var:cal_do', 'value': d0 % 10}]})
        R.append({'name': 'calendar: 23:00', 'when': 'tick', 'if': [hour('==', 23)], 'then': [{'set': 'var:cal_late', 'value': 1}]})
        R.append({'name': 'calendar: midnight: the next day', 'when': 'tick', 'if': [hour('==', 0), eq('var:cal_late', 1)],
                  'then': [{'set': 'var:cal_late', 'value': 0}, {'add': 'var:cal_do', 'value': 1}]})
        R.append({'name': 'calendar: ones of the day past 9', 'when': 'tick', 'if': [eq('var:cal_do', 10)],
                  'then': [{'set': 'var:cal_do', 'value': 0}, {'add': 'var:cal_dt', 'value': 1}]})
        for m, n in enumerate(DAYS, 1):            # the day after the last of the month: the 1st of the next
            n1 = n + 1
            R.append({'name': f'calendar: end of month {m}', 'when': 'tick', 'if': [eq('var:cal_m', m), eq('var:cal_dt', n1 // 10), eq('var:cal_do', n1 % 10)],
                      'then': [{'set': 'var:cal_dt', 'value': 0}, {'set': 'var:cal_do', 'value': 1}] + ([{'add': 'var:cal_m', 'value': 1}] if m < 12 else [{'set': 'var:cal_m', 'value': 1}])})
        R.append({'name': 'calendar: no special day', 'when': 'tick', 'if': [], 'then': [{'set': 'var:cal_ev', 'value': 0}]})
        for i, e in enumerate(ev, 1):
            R.append({'name': f'calendar: {e["name"]}', 'when': 'tick', 'if': [eq('var:cal_m', e['month']), eq('var:cal_dt', e['day'] // 10), eq('var:cal_do', e['day'] % 10)],
                      'then': [{'set': 'var:cal_ev', 'value': i}]})
        menu = next((e.get('params', {}).get('games') or [] for e in b.c.p['modules'] if e['use'] == 'game_menu'), [])
        if p.get('set_screen') if p.get('set_screen') is not None else 'MG_date' in menu:      # by default: when the game menu lists it
            from .minigame import place
            place(b, date_program(M, DT, DO))
            b.note('calendar: the set-the-date screen is MG_date (add it to game_menu "games")')
        b.note(f'calendar: month 0x{M:03X}, day 0x{DT:03X} (tens) 0x{DO:03X} (ones), special day 0x{EV:03X}; {len(ev)} special days')


def date_program(M, DT, DO):
    """the set-the-date screen in the minigame language: month and day as digits; A = next month, B = next day, C = done"""
    show = [['clear'], ['digit', 'mt', 6, 'top'], ['digit', 'mo', 10, 'top'], ['digit', 'cal_dt', 18, 'top'], ['digit', 'cal_do', 22, 'top'], ['present']]
    month_digits = [['set', 'mt', 0], ['set', 'mo', 'cal_m'], ['if', ['>=', 'cal_m', 10], [['set', 'mt', 1], ['set', 'mo', 'cal_m'], ['sub', 'mo', 10]]]]
    next_month = [['add', 'cal_m', 1], ['if', ['==', 'cal_m', 13], [['set', 'cal_m', 1]]],
                  ['set', 'cal_dt', 0], ['set', 'cal_do', 1]]
    days = [(m, n) for m, n in enumerate(DAYS, 1)]
    over = ['or'] + [['and', ['==', 'cal_m', m], ['==', 'cal_dt', (n + 1) // 10], ['==', 'cal_do', (n + 1) % 10]] for m, n in days]
    next_day = [['add', 'cal_do', 1], ['if', ['==', 'cal_do', 10], [['set', 'cal_do', 0], ['add', 'cal_dt', 1]]],
                ['if', over, [['set', 'cal_dt', 0], ['set', 'cal_do', 1]]]]
    loop = month_digits + show + [['wait', 4], ['read_keys'],
            ['if', ['key', 'A'], next_month], ['if', ['key', 'B'], next_day], ['if', ['key', 'C'], [['quit']]]]
    return {'name': 'date', 'title': 'DATE', 'about': 'set the date: A month, B day, C done', 'vars': ['mt', 'mo'],
            'ram': {'cal_m': f'0x{M:03X}', 'cal_dt': f'0x{DT:03X}', 'cal_do': f'0x{DO:03X}'},
            'start': [['start_checks'], ['read_keys'], ['loop', loop]]}
