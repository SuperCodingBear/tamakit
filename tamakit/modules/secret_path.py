# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module

NAMES = {'care_mistakes_max': ('0x042', 'care mistakes'), 'discipline_mistakes_max': ('0x051', 'discipline mistakes')}


class SecretPath(Module):
    title = 'Secret path (a care condition leads down a set line)'
    description = ('When a character is left with its care inside the limits (care mistakes, discipline mistakes, snacks '
                   'while it was that character), the pet follows a set line of characters, one per evolution, whatever '
                   'the evolution table says: for example a perfect baby (no care mistakes, no snacks) -> Marutchi -> '
                   'Tamatchi -> Maskutchi -> a new secret. params: {"name": "...", "from": 1, "conditions": '
                   '{"care_mistakes_max": 0, "discipline_mistakes_max": null, "snacks_max": 0}, "path": [{"character": 2, '
                   '"branch": 1}, ...]}: each step is the character the pet becomes at that evolution and the branch it '
                   'follows (as in the evolution table; a step that is not the last always evolves again). Built on the '
                   'rules module (it adds its rules there); put it before rules and roster.')
    families = ('P1', 'P2')
    requires = ('rules',)
    params = {'name': 'secret path', 'from': 1, 'conditions': {}, 'path': []}

    def plan(self, b, p):
        mods = [e['use'] for e in b.c.p['modules']]
        if mods.index('rules') < mods.index(self.id): raise ValueError('secret_path: put it before the rules module (it adds rules there)')
        path = p['path']
        if not path: raise ValueError('secret_path: give a "path" of one or more steps')
        src = p['from']
        if not isinstance(src, int) or not 1 <= src <= 13: raise ValueError('secret_path: "from" is the character whose care counts (1 = the baby)')
        roster = next((e.get('params', {}).get('characters', {}) for e in b.c.p['modules'] if e['use'] == 'roster'), {})
        for i, st in enumerate(path):
            c, br = st.get('character'), st.get('branch', 15)
            if not isinstance(c, int) or not 1 <= c <= 13: raise ValueError(f'secret_path: step {i + 1}: character 1-13')
            if c > 11 and f'{c:X}' not in roster: raise ValueError(f'secret_path: step {i + 1}: character {c} needs the roster module to define it')
            if not (0 <= br <= 6 or br == 15): raise ValueError(f'secret_path: step {i + 1}: branch 0-6, or 15 for final')
        cond = p.get('conditions') or {}
        unknown = set(cond) - set(NAMES) - {'snacks_max'}
        if unknown: raise ValueError(f'secret_path: unknown condition(s) {", ".join(sorted(unknown))}; use care_mistakes_max, discipline_mistakes_max, snacks_max')
        k = len(b.shared.setdefault('rules_extra', {'vars': {}, 'rules': []})['rules'])     # several paths: their own variables
        v = lambda n: f'sp{k}_{n}'
        X = b.shared['rules_extra']; X['vars'].update({v('seen'): 1, v('step'): 1, v('snacks'): 1})
        R = X['rules']; nm = p.get('name') or 'secret path'
        eq = lambda a, n: {'ram': a, 'op': '==', 'value': n}
        R.append({'name': f'{nm}: a new egg starts afresh', 'when': 'tick', 'if': [eq('0x05D', 0)],
                  'then': [{'set': f'var:{v("seen")}', 'value': 0}, {'set': f'var:{v("step")}', 'value': 0}, {'set': f'var:{v("snacks")}', 'value': 0}]})
        R.append({'name': f'{nm}: the pet is character {src}', 'when': 'tick', 'if': [eq('0x05D', src)], 'then': [{'set': f'var:{v("seen")}', 'value': 1}]})
        if cond.get('snacks_max') is not None:
            R.append({'name': f'{nm}: count snacks', 'when': 'fed_snack', 'if': [eq('0x05D', src)], 'then': [{'add': f'var:{v("snacks")}', 'value': 1, 'max': 15}]})
        branch = lambda i: path[i].get('branch', 15) if i == len(path) - 1 or path[i].get('branch', 15) != 15 else 0   # not last: it evolves again
        step = lambda i: [{'set': '0x05D', 'value': path[i]['character']}, {'set': '0x050', 'value': branch(i)}, {'set': f'var:{v("step")}', 'value': i + 1}]
        for i in range(len(path) - 1, 0, -1):          # later steps first: one evolution, one step
            R.append({'name': f'{nm}: step {i + 1}', 'when': 'evolved', 'if': [{'ram': f'var:{v("step")}', 'op': '==', 'value': i}], 'then': step(i), 'stop': True})
        ifs = [eq(f'var:{v("seen")}', 1)]
        for key, (addr, _) in NAMES.items():
            if cond.get(key) is not None: ifs.append({'ram': addr, 'op': '<=', 'value': int(cond[key])})
        if cond.get('snacks_max') is not None: ifs.append({'ram': f'var:{v("snacks")}', 'op': '<=', 'value': int(cond['snacks_max'])})
        R.append({'name': f'{nm}: step 1 (the care was inside the limits)', 'when': 'evolved', 'if': ifs, 'then': step(0) + [{'set': f'var:{v("seen")}', 'value': 0}], 'stop': True})
        R.append({'name': f'{nm}: left character {src} without it', 'when': 'evolved', 'if': [eq(f'var:{v("seen")}', 1)], 'then': [{'set': f'var:{v("seen")}', 'value': 0}]})
        b.note(f'secret path {nm!r}: from character {src}, {len(path)} step(s): ' + ' -> '.join(f'{s["character"]}' for s in path))
