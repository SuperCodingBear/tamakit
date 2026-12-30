from . import Module

POSE_SITE, MOVE_SITE = 0x046E, 0x0473     # in CHARSTATE (P1 and P2): PSET 0A; CALL BD  /  LDX 0x00; CALL 84


class Daytime(Module):
    title = 'Poses and moves by time of day (or special day)'
    description = ('Sets of Poses by state / Moves by state cells that replace the tables\' at some hours (or on a '
                   'calendar special day): {"sets": [{"name": "night", "hours": [20, 6], "poses": {"5": {"1": "33"}}, '
                   '"moves": {"5": {"1": "00"}}}]}. Keys are the character and the state (hex digits, as in Tables), '
                   'values the cell byte. The first set that holds wins. The game reads a cell when the pet changes '
                   'state, so a change shows from the next state change. Characters 0-B. Needs rules (after it), and '
                   'calendar (before it) for "special_day".')
    families = ('P1', 'P2')
    requires = ('rules',)
    params = {'sets': []}

    def plan(self, b, p):
        from .rules import spare_ram
        sets = p['sets'] or []
        if not 1 <= len(sets) <= 7: raise ValueError('daytime: 1-7 sets')
        mods = [e['use'] for e in b.c.p['modules']]
        if mods.index('rules') < mods.index(self.id): raise ValueError('daytime: put it before the rules module (it adds rules there)')
        if _site_hash(b.out[POSE_SITE:POSE_SITE + 2]) != '77aa717fc1fc69ce1555e54113a80b2678ace91cefab17506d93eea6eba4bdb7' or _site_hash(b.out[MOVE_SITE:MOVE_SITE + 2]) != '57ff0b0dbcdde413488d1c1aecf972c0b8a9ad1ec0130134ff6cec5aaeb33713':
            raise ValueError('daytime: the pose / move reads (0x046E, 0x0473) are not as expected on this ROM')
        free = [a for a in spare_ram(b.layout) if a not in b.c.ledger.ram and a < 0x100]
        TOD = free[0]; b.ram(TOD, 'rule variable tod')
        X = b.shared.setdefault('rules_extra', {'vars': {}, 'rules': []}); X['vars']['tod'] = {'at': [f'0x{TOD:03X}']}
        cal = b.shared.get('calendar')
        R = [{'name': 'time of day: none', 'when': 'tick', 'if': [], 'then': [{'set': 'var:tod', 'value': 0}]}]
        cells = {'poses': [], 'moves': []}         # (set k, char, state, byte)
        for k, s in reversed(list(enumerate(sets, 1))):     # later rules win: the first set is written last
            alts = [[]]
            if 'hours' in s:
                a, z = s['hours']
                if not (0 <= a <= 23 and 0 <= z <= 24 and a != z): raise ValueError(f'daytime: {s.get("name")}: hours [from, to], 0-23')
                ge = {'ram': ['0x014', '0x015'], 'op': '>=', 'value': a}; lt = {'ram': ['0x014', '0x015'], 'op': '<', 'value': z}
                alts = [[ge, lt]] if a < z else [[ge], [lt]]
            if 'special_day' in s:
                if not cal or s['special_day'] not in cal['events']: raise ValueError(f'daytime: special day {s["special_day"]!r}: add it to the calendar module (before daytime)')
                alts = [x + [{'ram': f'0x{cal["event"]:03X}', 'op': '==', 'value': cal['events'].index(s['special_day']) + 1}] for x in alts]
            for alt in alts: R.append({'name': f'time of day: {s.get("name", k)}', 'when': 'tick', 'if': alt, 'then': [{'set': 'var:tod', 'value': k}]})
        for k, s in enumerate(sets, 1):
            for kind in ('poses', 'moves'):
                for ch, row in (s.get(kind) or {}).items():
                    for st, v in row.items():
                        c, t, byte = int(str(ch), 16), int(str(st), 16), int(str(v), 16)
                        if not (0 <= c <= 11 and 0 <= t <= 10 and 0 <= byte <= 0xFF): raise ValueError(f'daytime: {s.get("name")}: {kind} {ch}/{st}: character 0-B, state 0-A, a byte 00-FF')
                        cells[kind].append((k, c, t, byte))
        X['rules'] += R

        def hook(name, cells, orig, pre):
            """B = character, A = state; the set now in force (tod) picks the cells; else the table as before"""
            H = [('label', name)] + pre + [('PUSH', 'A'), ('PUSHXH',), ('PUSHXL',), ('LDX', TOD & 0xFF), ('LD', 'A', 'MX'), ('POPXL',), ('POPXH',)]
            ks = sorted({k for k, *_ in cells})
            for k in ks: H += [('CPI', 'A', k), ('JPZ', f'{name}_s{k}')]
            H += [('POP', 'A'), ('JP', orig)]
            for k in ks:
                H += [('label', f'{name}_s{k}'), ('POP', 'A')]
                for i, (kk, c, t, byte) in enumerate(x for x in cells if x[0] == k):
                    H += [('CPI', 'B', c), ('JPNZ', f'{name}_{k}_{i}'), ('CPI', 'A', t), ('JPNZ', f'{name}_{k}_{i}'), ('LBPX', byte), ('RET',), ('label', f'{name}_{k}_{i}')]
                H += [('JP', orig)]
            return H
        if cells['poses']:
            b.block('DtPose', hook('DtPose', cells['poses'], 0x0ABD, []), bank=0)
            b.write_later(POSE_SITE, 2, lambda L: [0xE40 | L['DtPose'] >> 8 & 0x1F, 0x400 | L['DtPose'] & 0xFF], 'daytime: poses by the time of day', expect=_Hook(2, "77aa717fc1fc69ce1555e54113a80b2678ace91cefab17506d93eea6eba4bdb7"))
        if cells['moves']:
            b.block('DtMove', hook('DtMove', cells['moves'], 0x0484, [('LDX', 0x00)]), bank=0)
            b.write_later(MOVE_SITE, 2, lambda L: [0xE40 | L['DtMove'] >> 8 & 0x1F, 0x400 | L['DtMove'] & 0xFF], 'daytime: moves by the time of day', expect=_Hook(2, "57ff0b0dbcdde413488d1c1aecf972c0b8a9ad1ec0130134ff6cec5aaeb33713"))
        b.note(f'daytime: {len(sets)} sets, {len(cells["poses"])} pose and {len(cells["moves"])} move cells; set in force at 0x{TOD:03X}')

from ..compiler import Sealed as _Hook

from tamakit.sites import fingerprint as _site_hash
