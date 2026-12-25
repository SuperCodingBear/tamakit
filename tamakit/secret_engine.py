# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Secret engine: secret characters from plain conditions, compiled to rules (tamakit/rules.py).

A design names each secret, the characters it can grow out of, what makes it happen (the normal evolution of that
character, or a set time alive) and a list of conditions that must all hold. The engine keeps only the counters the
conditions use, each for "this stage" (since the last evolution), "earlier stages" and "the whole life", and a
rare meal that shows up once, on a hunger call. Facts the engine relies on (checked in the emulator, 20 Dec):

- care and discipline mistakes (M42, M51) are never reset during a life: they add up over every stage;
- the pet never evolves asleep: a timer (0x210-0x212, minutes) that runs out at night evolves it the moment it wakes;
- setting the event M5C to 5 makes the game evolve the pet at once (the stock choice, then the `evolved` hook);
- the reset after death clears RAM 0x000-0x0DF, 0x100-0x26F: 0x278-0x27F (spare on all bases) carry over.

Everything here is data for the rules module; nothing in the stock code changes except the hooks rules adds (and,
for the rare meal, the graphics fetch entry, done by the secrets module).
"""

COUNTED = {  # kind -> (nibbles, how it is counted)
    'care_mistakes': 1, 'discipline_mistakes': 1, 'meals': 2, 'snacks': 2, 'lights_on_nights': 1,
    'games': 2, 'cures': 1, 'cleanings': 1, 'scoldings': 1, 'lights_off_nights': 1,
}
DURING = ('this_stage', 'earlier_stages', 'whole_life')
# conditions read at the moment of the decision: RAM, kind ('n' = number with op, 'bit' = yes/no)
STATES = {'hunger_hearts': ('0x040', 'h', 4), 'happy_hearts': ('0x041', 'h', 4), 'discipline_meter': ('0x043', 'h', 4),
          'poop_on_screen': ('0x04D', 'n', 4), 'sick_now': ('0x048', 'bit', 3), 'sound_off': ('0x07B', 'zero', 0), 'egg': ('0x00A', 'egg', 0)}
PREFERS = {'snacks_over_meals': ('snacks', 'meals'), 'meals_over_snacks': ('meals', 'snacks'), 'snacks_over_games': ('snacks', 'games'),
           'games_over_snacks': ('games', 'snacks'), 'meals_over_games': ('meals', 'games'), 'games_over_meals': ('games', 'meals')}
# hearts lost and given back (care that answers a drop), per meter and heart: the game keeps 0, 4, 8, 12, 15
HEART_KINDS = ('hearts_answered', 'hearts_ignored')
METERS = {'hunger': '0x040', 'happy': '0x041'}
HEART_AT = {4: 12, 3: 8, 2: 4, 1: 0}        # heart k is gone when the meter drops to this value
KEYBIT = {'A': 2, 'B': 1, 'C': 0}     # the three buttons, left to right (M27 bits, checked in the emulator)
CODE_WHEN = ('egg', 'this_stage', 'whole_life')
OPS = ('<', '<=', '==', '!=', '>', '>=')
GEN_BASE = 0x278                       # 0x278-0x27D: generation memory, 0x27E/0x27F: check value 5, A
RARE_SHOW = 0x00F                      # read by the graphics fetch with LDM (only 0x000-0x00F can be)
TIMER = ['0x210', '0x211', '0x212']    # evolution timer, minutes, low nibble first
MAX_SECRETS = 12


class DesignError(ValueError):
    pass


def _num(v, lo, hi, what):
    if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi: raise DesignError(f'{what}: a number {lo}-{hi}')
    return v


def check(design, characters):
    """sanity bounds; returns warnings (strings). Raises DesignError for what cannot be built."""
    warn = []
    secrets = design.get('secrets') or []
    if len(secrets) > MAX_SECRETS: raise DesignError(f'at most {MAX_SECRETS} secrets in one design')
    gens = set()
    for i, s in enumerate(secrets):
        nm = s.get('name') or f'secret {i + 1}'
        _num(s.get('character'), 1, 13, f'{nm}: character')
        if s['character'] not in characters: raise DesignError(f'{nm}: character {s["character"]} is not in this ROM (add it with the roster first)')
        fr = s.get('from')
        if not isinstance(fr, list) or not fr: raise DesignError(f'{nm}: "from" lists the character(s) it grows out of')
        for c in fr:
            if isinstance(c, dict):                                   # {"character": 4, "branch": 5}: that character on one branch
                _num(c.get('branch'), 0, 14, f'{nm}: from branch'); c = c.get('character')
            _num(c, 1, 13, f'{nm}: from')
            if c not in characters: raise DesignError(f'{nm}: from character {c} is not in this ROM')
            if c == s['character']: raise DesignError(f'{nm}: a character cannot grow out of itself')
        br = s.get('branch', 15)
        if not (0 <= br <= 14 or br == 15): raise DesignError(f'{nm}: branch 0-14 (it evolves again by that branch) or 15 (final)')
        then = s.get('then') or []                                   # a path: after the secret, one set character per evolution
        if not isinstance(then, list) or len(then) > 6: raise DesignError(f'{nm}: "then" lists up to 6 further steps, each {{"character": c}}')
        for k, st in enumerate(then):
            if not isinstance(st, dict): raise DesignError(f'{nm}: then step {k + 1}: {{"character": c, "branch": b}}')
            _num(st.get('character'), 1, 13, f'{nm}: then step {k + 1}: character')
            if st['character'] not in characters: raise DesignError(f'{nm}: then step {k + 1}: character {st["character"]} is not in this ROM')
            b_ = st.get('branch', 15)
            if not (0 <= b_ <= 14 or b_ == 15): raise DesignError(f'{nm}: then step {k + 1}: branch 0-14 or 15 (final)')
        tr = s.get('trigger') or {'type': 'evolve'}
        if tr.get('type') not in ('evolve', 'time'): raise DesignError(f'{nm}: trigger is "evolve" or "time"')
        if tr['type'] == 'time':
            if ('minutes_alive' in tr) == ('minutes_in_stage' in tr): raise DesignError(f'{nm}: a timed secret has "minutes_alive" (since hatching) or "minutes_in_stage" (since it became this character)')
            _num(tr.get('minutes_alive', tr.get('minutes_in_stage')), 1, 4095, f'{nm}: minutes')
        seen = {}
        for c in s.get('conditions') or []:
            t = c.get('type'); where = f'{nm}: condition {t}'
            if t in COUNTED:
                if c.get('during', 'this_stage') not in DURING: raise DesignError(f'{where}: "during" is one of {", ".join(DURING)}')
                if c.get('op') not in OPS: raise DesignError(f'{where}: op is one of {" ".join(OPS)}')
                _num(c.get('value'), 0, 15 if COUNTED[t] == 1 else 255, where)
                if t in ('care_mistakes', 'discipline_mistakes') and c['value'] > 9 and c['op'] in ('>', '>='):
                    warn.append(f'{where}: {c["value"]}+ mistakes in a stage is beyond what most pets survive; the path may never be seen')
                key = (t, c.get('during', 'this_stage'))
                lo, hi = seen.get(key, (0, 255))
                v, op = c['value'], c['op']
                if op in ('<', '<='): hi = min(hi, v - (op == '<'))
                elif op in ('>', '>='): lo = max(lo, v + (op == '>'))
                elif op == '==': lo, hi = max(lo, v), min(hi, v)
                if lo > hi: raise DesignError(f'{nm}: the {t.replace("_", " ")} conditions contradict each other: no pet can meet them all')
                seen[key] = (lo, hi)
            elif t in STATES:
                ram, kind, top = STATES[t]
                if kind in ('n', 'h'):
                    if c.get('op') not in OPS: raise DesignError(f'{where}: op is one of {" ".join(OPS)}')
                    _num(c.get('value'), 0, top, where)
                elif kind == 'egg':
                    if c.get('value') not in ('A', 'B', 'C', 'D'): raise DesignError(f'{where}: egg "A"-"D" (the eggs module: 2-4 eggs; two-edition ROMs: A or B)')
                elif not isinstance(c.get('value', True), bool): raise DesignError(f'{where}: true or false')
            elif t == 'prefers':
                if c.get('value') not in PREFERS: raise DesignError(f'{where}: one of {", ".join(PREFERS)}')
                if c.get('during', 'this_stage') not in ('this_stage', 'whole_life'): raise DesignError(f'{where}: "during" is this_stage or whole_life')
            elif t == 'button_code':
                code = str(c.get('code', '')).upper()
                if not 2 <= len(code) <= 8 or set(code) - set(KEYBIT): raise DesignError(f'{where}: a code of 2-8 presses of A, B and C')
                if c.get('during', 'egg') not in CODE_WHEN: raise DesignError(f'{where}: "during" is egg, this_stage or whole_life')
                if len(set(code)) == 1 and len(code) < 4: warn.append(f'{where}: {code} is easy to press by accident')
            elif t == 'evolves_at':
                if c.get('value') not in ('day', 'night'): raise DesignError(f'{where}: "day" or "night"')
                if tr['type'] == 'time': raise DesignError(f'{where}: a timed secret does not wait for the evolution timer; use "hour" instead')
            elif t == 'hour':
                _num(c.get('from'), 0, 23, where); _num(c.get('to'), 0, 23, where)
                if c['from'] == c['to']: raise DesignError(f'{where}: from and to are the same hour')
            elif t in ('weight', 'age_days', 'times_sick'):
                if c.get('op') not in OPS: raise DesignError(f'{where}: op is one of {" ".join(OPS)}')
                _num(c.get('value'), 0, 99 if t != 'times_sick' else 15, where)
            elif t == 'rare_meal':
                if not design.get('rare_meal'): raise DesignError(f'{where}: the design has no rare meal')
                if not isinstance(c.get('value', True), bool): raise DesignError(f'{where}: true (eaten it) or false')
            elif t in ('previous_pet', 'generations_reached', 'streak'):
                _num(c.get('character'), 1, 13, where)
                if t != 'previous_pet':
                    if c.get('op') not in OPS: raise DesignError(f'{where}: op is one of {" ".join(OPS)}')
                    _num(c.get('value'), 0, 15, where)
                gens.add((t if t == 'previous_pet' else 'gen', c['character'] if t != 'previous_pet' else 0, t))
            elif t == 'meter':
                if not isinstance(c.get('name'), str) or c.get('op') not in OPS: raise DesignError(f'{where}: a meter "name" and an op')
                _num(c.get('value'), 0, 15, where)
            elif t == 'special_day':
                if not isinstance(c.get('name'), str): raise DesignError(f'{where}: the special day\'s "name" (from the calendar)')
            elif t == 'date':
                if not (isinstance(c.get('month'), int) and 1 <= c['month'] <= 12 and isinstance(c.get('day'), int) and 1 <= c['day'] <= 31): raise DesignError(f'{where}: a month 1-12 and a day 1-31')
            elif t == 'ram':                          # any RAM nibble (the calendar's date, a care meter ...)
                if not (isinstance(c.get('ram'), str) and c['ram'].startswith('0x') and int(c['ram'], 16) < 0x300): raise DesignError(f'{where}: "ram" is an address 0x000-0x2FF')
                if c.get('op') not in OPS: raise DesignError(f'{where}: op is one of {" ".join(OPS)}')
                _num(c.get('value'), 0, 15, where)
            elif t in HEART_KINDS:
                if c.get('meter', 'any') not in ('hunger', 'happy', 'any'): raise DesignError(f'{where}: meter is hunger, happy or any')
                if c.get('heart', 'any') not in (1, 2, 3, 4, 'any'): raise DesignError(f'{where}: heart is 1-4 (counted from the left) or any')
                if c.get('during', 'this_stage') not in ('this_stage', 'whole_life'): raise DesignError(f'{where}: "during" is this_stage or whole_life')
                if c.get('op') not in OPS: raise DesignError(f'{where}: op is one of {" ".join(OPS)}')
                _num(c.get('value'), 0, 255, where)
            else: raise DesignError(f'{nm}: unknown condition {t!r}')
        if tr['type'] == 'time' and not s.get('conditions'):
            warn.append(f'{nm}: a timed secret with no conditions happens to every pet that is {", ".join(map(str, fr))} at that time')
    counters = {(c, k) for (t, c, k) in gens if t == 'gen'}
    if len({c for c, k in counters}) + any(t == 'previous_pet' for t, *_ in gens) > 6:
        raise DesignError('generation memory holds 6 values: previous pet plus up to 5 characters to count or follow')
    rm = design.get('rare_meal')
    if rm:
        _num(rm.get('minutes', 15), 1, 255, 'rare meal: minutes')
        hc = rm.get('hunger_call') or {'pick': 'nth', 'n': 1}
        if hc.get('pick') == 'nth': _num(hc.get('n'), 1, 15, 'rare meal: hunger call number')
        elif hc.get('pick') == 'random': _num(hc.get('of'), 1, 4, 'rare meal: random among the first N hunger calls (1-4)')
        else: raise DesignError('rare meal: hunger_call pick is "nth" or "random"')
        for c in rm.get('from') or []:
            if c not in characters: raise DesignError(f'rare meal: from character {c} is not in this ROM')
        if any(c.get('type') == 'rare_meal' for c in rm.get('conditions') or []): raise DesignError('rare meal: it cannot depend on itself')
        if any(c.get('type') == 'evolves_at' for c in rm.get('conditions') or []): raise DesignError('rare meal: "evolves_at" only applies to a secret')
        if rm.get('minutes', 15) < 5: warn.append('rare meal: a window under 5 minutes is easy to miss even when watching')
    return warn


def compile_design(design):
    """-> (vars {name: nibbles or {"at": [...]}} , rules [...]) for the rules module"""
    V, R = {}, []
    secrets = design.get('secrets') or []
    rm = design.get('rare_meal')
    every = [c for s in secrets for c in s.get('conditions') or []] + (rm.get('conditions') or [] if rm else [])
    need = {(c['type'], c.get('during', 'this_stage')) for c in every if c['type'] in COUNTED}
    kinds = {k for k, _ in need}
    prefs = {(k, c.get('during', 'this_stage')) for c in every if c['type'] == 'prefers' for k in PREFERS[c['value']]}
    kinds |= {k for k, _ in prefs}
    codes = sorted({(str(c['code']).upper(), c.get('during', 'egg')) for c in every if c['type'] == 'button_code'})
    _CODES[:] = codes
    var = lambda n, w=1: V.setdefault(n, w) and f'var:{n}'
    eq = lambda a, n: {'ram': a, 'op': '==', 'value': n}
    ne = lambda a, n: {'ram': a, 'op': '!=', 'value': n}
    gen_used = [c for c in every if c['type'] in ('previous_pet', 'generations_reached', 'streak')]
    any_night = any(c['type'] == 'evolves_at' for c in every)
    timed = any((s.get('trigger') or {}).get('type') == 'time' for s in secrets)
    staged = any('minutes_in_stage' in (s.get('trigger') or {}) for s in secrets)
    minutes = timed or bool(rm)

    # ---- per-life bookkeeping (tick)
    by_branch = any(isinstance(f, dict) for s in secrets for f in s.get('from') or [])     # a secret from one branch's character
    var('was')
    if by_branch: var('wasbr')
    var('se_min'); var('se_tickmin')
    clear = []                                                   # what a new egg / a death resets
    W = lambda k: COUNTED[k]
    for k in kinds:
        for d in ('this', 'before', 'life'):
            if k in ('care_mistakes', 'discipline_mistakes') and d == 'life': continue
            clear.append(var(f'{k}_{d}', W(k)))
        if k in ('care_mistakes', 'discipline_mistakes'): clear.append(var(f'{k}_seen'))
    AUX = {'cures': 'sick_seen', 'cleanings': 'poop_seen', 'scoldings': 'scold_seen'}
    for k, a in AUX.items():
        if k in kinds: clear.append(var(a))
    for k, d in prefs: clear.append(var(f'pf_{k}_{"this" if d == "this_stage" else "life"}'))
    if kinds & {'lights_on_nights', 'lights_off_nights'}: clear += [var('lit'), var('slept')]
    if any_night: clear.append(var('night_due'))
    if timed: clear += [var('alive', 3), var('force')]
    if staged: clear.append(var('staged', 3))
    if rm: clear += [var('rm_state'), var('rm_calls'), var('rm_hz'), var('rm_elapsed', 2), var('rm_target')]
    if rm: V['rm_show'] = {'at': [f'0x{RARE_SHOW:03X}']}
    code_egg = []
    for i, (code, when) in enumerate(codes):      # pos / done: kept by the key interrupt (modules/secrets.py places them)
        var(f'code{i}_pos'); var(f'code{i}_done')
        (code_egg if when == 'egg' else clear).append(var(f'code{i}_ok'))
    for i, s_ in enumerate(secrets):                 # a path's step (0 = not on it): a new egg starts afresh
        if s_.get('then'): clear.append(var(f'pa{i}'))
    reached = sorted({c['character'] for c in gen_used if c['type'] != 'previous_pet'})
    for ch in reached: clear.append(var(f'reached_{ch:X}'))

    def zero(v):
        n = V[v[4:]] if isinstance(V[v[4:]], int) else 1
        return {'set': v, 'value': 0} if n == 1 else {'set': v, 'value': [0] * n}

    R.append({'name': 'secrets: a new egg (or a death) starts afresh', 'when': 'tick', 'if': [eq('0x05D', 0)],
              'then': [zero(v) for v in clear] + [{'set': 'var:was', 'value': 0}] + ([{'set': 'var:wasbr', 'value': 0}] if by_branch else [])})
    if rm:   # pick the hunger call while it is an egg: the 36 Hz counter M5A, sampled on the last egg tick
        hc = rm.get('hunger_call') or {'pick': 'nth', 'n': 1}
        if hc['pick'] == 'nth':
            R.append({'name': 'rare meal: on hunger call n', 'when': 'tick', 'if': [eq('0x05D', 0)], 'then': [{'set': 'var:rm_target', 'value': hc['n']}]})
        else:
            N = hc['of']; cuts = [round(16 * (i + 1) / N) for i in range(N)]
            for i in reversed(range(N)):
                R.append({'name': f'rare meal: random hunger call ({i + 1} of {N})', 'when': 'tick',
                          'if': [eq('0x05D', 0), {'ram': '0x05A', 'op': '<', 'value': cuts[i]}] if cuts[i] < 16 else [eq('0x05D', 0)],
                          'then': [{'set': 'var:rm_target', 'value': i + 1}]})
    # a minute passed (clock M12 = minutes, low digit)
    R.append({'name': 'secrets: minute flag', 'when': 'tick', 'if': [{'ram': '0x012', 'op': '!=', 'ram2': 'var:se_min'}],
              'then': [{'copy': '0x012', 'to': 'var:se_min'}, {'set': 'var:se_tickmin', 'value': 1}]})
    if timed:
        R.append({'name': 'secrets: minutes alive', 'when': 'tick', 'if': [eq('var:se_tickmin', 1), ne('0x05D', 0)], 'then': [{'add': 'var:alive', 'value': 1}]
                  + ([{'add': 'var:staged', 'value': 1}] if staged else [])})
    for k in ('care_mistakes', 'discipline_mistakes'):
        if k in kinds:
            ram = '0x042' if k == 'care_mistakes' else '0x051'
            R.append({'name': f'secrets: count {k.replace("_", " ")}', 'when': 'tick', 'if': [{'ram': ram, 'op': '!=', 'ram2': f'var:{k}_seen'}],
                      'then': [{'add': f'var:{k}_seen', 'value': 1}, {'add': f'var:{k}_this', 'value': 1}]})
    def inc(k):          # one more of k: this stage, life, and the 1-nibble mirrors that "prefers" compares
        a = [{'add': f'var:{k}_this', 'value': 1}, {'add': f'var:{k}_life', 'value': 1}]
        for kk, d in prefs:
            if kk == k: a.append({'add': f'var:pf_{k}_{"this" if d == "this_stage" else "life"}', 'value': 1})
        return a
    if 'cures' in kinds:
        R.append({'name': 'cures: it is sick', 'when': 'tick', 'if': [{'ram': '0x048', 'bit': 3, 'is': 1}], 'then': [{'set': 'var:sick_seen', 'value': 1}]})
        R.append({'name': 'cures: it got better', 'when': 'tick', 'if': [{'ram': '0x048', 'bit': 3, 'is': 0}, eq('var:sick_seen', 1), ne('0x05D', 0)],
                  'then': [{'set': 'var:sick_seen', 'value': 0}] + inc('cures')})
    if 'cleanings' in kinds:
        R.append({'name': 'cleaning: poop on screen', 'when': 'tick', 'if': [ne('0x04D', 0)], 'then': [{'set': 'var:poop_seen', 'value': 1}]})
        R.append({'name': 'cleaning: cleaned up', 'when': 'tick', 'if': [eq('0x04D', 0), eq('var:poop_seen', 1), ne('0x05D', 0)],
                  'then': [{'set': 'var:poop_seen', 'value': 0}] + inc('cleanings')})
    if 'scoldings' in kinds:
        R.append({'name': 'scolding: the discipline meter went up', 'when': 'tick', 'if': [{'ram': 'var:scold_seen', 'op': '<', 'ram2': '0x043'}],
                  'then': [{'copy': '0x043', 'to': 'var:scold_seen'}] + inc('scoldings')})     # one scolding raises it by 4 at once
        R.append({'name': 'scolding: the meter went down (a new stage)', 'when': 'tick', 'if': [{'ram': '0x043', 'op': '<', 'ram2': 'var:scold_seen'}],
                  'then': [{'copy': '0x043', 'to': 'var:scold_seen'}]})
    if 'games' in kinds:
        R.append({'name': 'secrets: count games', 'when': 'game_played', 'if': [ne('0x05D', 0)], 'then': inc('games')})
    # ---- hearts lost and given back. last_<m>: the meter a tick ago; pend_<m>: the heart lost and not given back yet
    hneed = {(c['type'], c.get('meter', 'any'), c.get('heart', 'any'), c.get('during', 'this_stage')) for c in every if c['type'] in HEART_KINDS}
    hc = {}                                       # (kind, meter, heart) -> counter base name (this / life kept)
    for k, m, hh, d in hneed: hc.setdefault((k, m, hh), f'{"ha" if k == "hearts_answered" else "hi"}_{m}_{hh}')
    for nmv in hc.values(): clear += [var(nmv + '_this', 2), var(nmv + '_life', 2)]
    def hinc(kind, m, k):          # one event: every counter it belongs to (that meter or any, that heart or any)
        out = []
        for (kk, mm, hh), nmv in hc.items():
            if kk == kind and mm in (m, 'any') and hh in (k, 'any'):
                out += [{'add': f'var:{nmv}_this', 'value': 1}, {'add': f'var:{nmv}_life', 'value': 1}]
        return out
    for m, ram in METERS.items():
        if not any(mm in (m, 'any') for (_, mm, _) in hc): continue
        last, pend = var(f'last_{m}'), var(f'pend_{m}')
        alive = [ne('0x05D', 0)]
        for k, v in HEART_AT.items():
            drop = alive + [{'ram': ram, 'op': '<', 'ram2': last}, eq(ram, v)]
            if any(kk == 'hearts_ignored' for (kk, _, _) in hc):
                R.append({'name': f'hearts: {m} heart {k} lost while an earlier one was not given back', 'when': 'tick', 'if': drop + [ne(pend, 0)], 'then': hinc('hearts_ignored', m, k)})
            R.append({'name': f'hearts: {m} heart {k} lost', 'when': 'tick', 'if': drop, 'then': [{'set': pend, 'value': k}]})
            if any(kk == 'hearts_answered' for (kk, _, _) in hc):
                R.append({'name': f'hearts: {m} heart {k} given back', 'when': 'tick', 'if': alive + [{'ram': last, 'op': '<', 'ram2': ram}, eq(pend, k)],
                          'then': hinc('hearts_answered', m, k) + [{'set': pend, 'value': 0}]})
        R.append({'name': f'hearts: {m} went up', 'when': 'tick', 'if': [{'ram': last, 'op': '<', 'ram2': ram}], 'then': [{'set': pend, 'value': 0}]})
        R.append({'name': f'hearts: remember the {m} meter', 'when': 'tick', 'if': [], 'then': [{'copy': ram, 'to': last}]})
    for i, (code, when) in enumerate(codes):        # the key interrupt matches the presses (in order, each once) and sets done
        done, ok = f'var:code{i}_done', f'var:code{i}_ok'
        when_ok = [eq('0x05D', 0)] if when == 'egg' else [ne('0x05D', 0)]
        R.append({'name': f'code {code}: entered', 'when': 'tick', 'if': [eq(done, 1)] + when_ok, 'then': [{'set': ok, 'value': 1}, {'set': done, 'value': 0}]})
        R.append({'name': f'code {code}: entered outside its time', 'when': 'tick', 'if': [eq(done, 1)], 'then': [{'set': done, 'value': 0}]})
    if code_egg:          # an egg-time code lasts the whole life: cleared when the pet dies, not while it is an egg
        R.append({'name': 'codes: the pet died', 'when': 'event', 'if': [eq('0x05C', 6)], 'then': [{'set': v, 'value': 0} for v in code_egg]})
    if kinds & {'lights_on_nights', 'lights_off_nights'}:
        asleep = {'ram': '0x04A', 'bit': 3, 'is': 1}; awake = {'ram': '0x04A', 'bit': 3, 'is': 0}
        R.append({'name': 'lights: asleep, lights on', 'when': 'tick', 'if': [asleep, eq('0x04B', 15)], 'then': [{'set': 'var:lit', 'value': 1}, {'set': 'var:slept', 'value': 1}]})
        R.append({'name': 'lights: asleep, lights off', 'when': 'tick', 'if': [asleep, ne('0x04B', 15)], 'then': [{'set': 'var:lit', 'value': 0}, {'set': 'var:slept', 'value': 1}]})
        if 'lights_on_nights' in kinds:
            R.append({'name': 'lights: woke with them still on', 'when': 'tick', 'if': [awake, eq('var:slept', 1), eq('var:lit', 1)], 'then': inc('lights_on_nights')})
        if 'lights_off_nights' in kinds:
            R.append({'name': 'lights: woke in the dark (they were turned off)', 'when': 'tick', 'if': [awake, eq('var:slept', 1), eq('var:lit', 0)], 'then': inc('lights_off_nights')})
        R.append({'name': 'lights: woke', 'when': 'tick', 'if': [awake, eq('var:slept', 1)], 'then': [{'set': 'var:slept', 'value': 0}, {'set': 'var:lit', 'value': 0}]})
    if any_night:
        R.append({'name': 'secrets: the evolution timer ran out while asleep', 'when': 'tick',
                  'if': [{'ram': '0x04A', 'bit': 3, 'is': 1}, {'ram': TIMER, 'op': '==', 'value': 0}, ne('0x050', 15)],
                  'then': [{'set': 'var:night_due', 'value': 1}]})
    # rare meal
    if rm:
        R.append({'name': 'rare meal: picture shown for one meal only', 'when': 'tick', 'if': [eq('var:rm_show', 1)], 'then': [{'set': 'var:rm_show', 'value': 0}]})
        R.append({'name': 'rare meal: a hunger call', 'when': 'tick', 'if': [eq('0x040', 0), eq('var:rm_hz', 0), ne('0x05D', 0)],
                  'then': [{'set': 'var:rm_hz', 'value': 1}, {'add': 'var:rm_calls', 'value': 1}]})
        R.append({'name': 'rare meal: fed', 'when': 'tick', 'if': [ne('0x040', 0)], 'then': [{'set': 'var:rm_hz', 'value': 0}]})
        ifs = [eq('var:rm_state', 0), eq('var:rm_hz', 1), {'ram': 'var:rm_calls', 'op': '>=', 'ram2': 'var:rm_target'}] + _conds(rm.get('conditions') or [], 'this_stage')
        for alt in _alts(ifs, rm.get('from') or [None], current=True):
            R.append({'name': 'rare meal: it appears', 'when': 'tick', 'if': alt, 'then': [{'set': 'var:rm_state', 'value': 1}, {'set': 'var:rm_elapsed', 'value': [0, 0]}]})
        R.append({'name': 'rare meal: a minute of the window', 'when': 'tick', 'if': [eq('var:rm_state', 1), eq('var:se_tickmin', 1)], 'then': [{'add': 'var:rm_elapsed', 'value': 1}]})
        R.append({'name': 'rare meal: gone', 'when': 'tick', 'if': [eq('var:rm_state', 1), {'ram': 'var:rm_elapsed', 'op': '>=', 'value': rm.get('minutes', 15)}],
                  'then': [{'set': 'var:rm_state', 'value': 3}]})
        R.append({'name': 'rare meal: eaten', 'when': 'fed_meal', 'if': [eq('var:rm_state', 1)], 'then': [{'set': 'var:rm_state', 'value': 2}, {'set': 'var:rm_show', 'value': 1}]})
    for k in ('meals', 'snacks'):
        if k in kinds:
            R.append({'name': f'secrets: count {k}', 'when': 'fed_meal' if k == 'meals' else 'fed_snack', 'if': [], 'then': inc(k)})
    # timed secrets: when the moment comes, ask the game for an evolution now (branch 15 first set to 0: the stock
    # choice reads the table by branch, and there is no branch 15 in it)
    for i, s in enumerate(secrets):
        tr = s.get('trigger') or {'type': 'evolve'}
        if tr['type'] != 'time': continue
        ifs = [eq('var:force', 0), eq('0x05C', 0), {'ram': '0x04A', 'bit': 3, 'is': 0},
               {'ram': 'var:alive', 'op': '>=', 'value': tr['minutes_alive']} if 'minutes_alive' in tr else
               {'ram': 'var:staged', 'op': '>=', 'value': tr['minutes_in_stage']}] + _conds(s.get('conditions') or [], 'this_stage')
        for alt in _alts(ifs, s['from'], current=True):
            R.append({'name': f'{s.get("name", "secret")}: its time has come', 'when': 'tick', 'if': alt,
                      'then': [{'set': 'var:force', 'value': i + 1}, {'set': '0x050', 'value': 0}, {'set': '0x05C', 'value': 5}]})
    # after an evolution (seen on the next tick): close this stage's counts
    after = []
    for k in kinds:
        n = W(k)
        if n == 1: after += [{'add_ram': f'var:{k}_this', 'to': f'var:{k}_before'}, {'set': f'var:{k}_this', 'value': 0}]
        else: after += [{'copy': f'var:{k}_life', 'to': f'var:{k}_before'}, {'set': f'var:{k}_this', 'value': [0] * n}]   # before = life - this, kept whole
    if any_night: after.append({'set': 'var:night_due', 'value': 0})
    for nmv in hc.values(): after.append({'set': f'var:{nmv}_this', 'value': [0, 0]})
    if staged: after.append({'set': 'var:staged', 'value': [0, 0, 0]})
    for k, d in prefs:
        if d == 'this_stage': after.append({'set': f'var:pf_{k}_this', 'value': 0})
    for i, (code, when) in enumerate(codes):
        if when == 'this_stage': after.append({'set': f'var:code{i}_ok', 'value': 0})
    for ch in reached:
        R.append({'name': f'generations: this pet reached {ch}', 'when': 'tick', 'if': [eq('0x05D', ch)], 'then': [{'set': f'var:reached_{ch:X}', 'value': 1}]})
    R.append({'name': 'secrets: the pet evolved: close the stage', 'when': 'tick', 'if': [{'ram': '0x05D', 'op': '!=', 'ram2': 'var:was'}, ne('0x05D', 0)],
              'then': after + [{'copy': '0x05D', 'to': 'var:was'}] + ([{'copy': '0x050', 'to': 'var:wasbr'}] if by_branch else [])})
    R.append({'name': 'secrets: minute flag off', 'when': 'tick', 'if': [], 'then': [{'set': 'var:se_tickmin', 'value': 0}]})

    # ---- generation memory (survives the reset after death)
    if gen_used:
        G = {'check_lo': GEN_BASE + 6, 'check_hi': GEN_BASE + 7, 'prev': GEN_BASE}
        slots = iter(range(GEN_BASE + 1, GEN_BASE + 6))
        cnt = {}
        for c in gen_used:
            if c['type'] == 'previous_pet': continue
            key = (c['type'], c['character'])
            if key not in cnt: cnt[key] = next(slots)
        V['gen_prev'] = {'at': [f'0x{G["prev"]:03X}']}; V['gen_chk'] = {'at': [f'0x{G["check_lo"]:03X}', f'0x{G["check_hi"]:03X}']}
        for (t, ch), a in cnt.items(): V[f'gen_{t}_{ch:X}'] = {'at': [f'0x{a:03X}']}
        wipe = [{'set': f'var:gen_{t}_{ch:X}', 'value': 0} for (t, ch) in cnt] + [{'set': 'var:gen_prev', 'value': 0}, {'set': 'var:gen_chk', 'value': [5, 10]}]
        R.insert(0, {'name': 'generations: memory not set up (first start, or a new battery)', 'when': 'tick', 'if': [{'ram': f'0x{G["check_lo"]:03X}', 'op': '!=', 'value': 5}], 'then': wipe})
        R.insert(1, {'name': 'generations: memory not set up', 'when': 'tick', 'if': [{'ram': f'0x{G["check_hi"]:03X}', 'op': '!=', 'value': 10}], 'then': wipe})
        died = lambda: [eq('0x05C', 6), ne('0x05D', 0)]
        R.append({'name': 'generations: remember this pet', 'when': 'event', 'if': died(), 'then': [{'copy': '0x05D', 'to': 'var:gen_prev'}]})
        for (t, ch), a in cnt.items():
            if t == 'generations_reached':
                R.append({'name': f'generations: one more pet reached {ch}', 'when': 'event', 'if': died() + [eq(f'var:reached_{ch:X}', 1)], 'then': [{'add': f'var:gen_{t}_{ch:X}', 'value': 1}]})
            else:
                R.append({'name': f'generations: the line of {ch} goes on', 'when': 'event', 'if': died() + [eq(f'var:reached_{ch:X}', 1)], 'then': [{'add': f'var:gen_{t}_{ch:X}', 'value': 1}]})
                R.append({'name': f'generations: the line of {ch} is broken', 'when': 'event', 'if': died() + [eq(f'var:reached_{ch:X}', 0)], 'then': [{'set': f'var:gen_{t}_{ch:X}', 'value': 0}]})

    # ---- the decisions (evolved hook; a forced evolution first, then first match wins, like the evolution table)
    # a step that is not the last always evolves again: its branch is the one given, or 0 (the table is not asked: the path decides)
    nb = lambda st, last: st.get('branch', 15) if last or st.get('branch', 15) != 15 else 0
    def to(s, i=None):
        th = s.get('then') or []
        out = [{'set': '0x05D', 'value': s['character']}, {'set': '0x050', 'value': nb(s, not th)}]
        if th: out.append({'set': f'var:pa{i}', 'value': 1})
        return out
    for i, s in enumerate(secrets):                   # a pet on a path goes on along it, before anything else is looked at
        th = s.get('then') or []
        for k in range(len(th) - 1, -1, -1):
            st = th[k]; last = k == len(th) - 1
            R.append({'name': f'{s.get("name") or i + 1}: path step {k + 2}', 'when': 'evolved', 'if': [eq(f'var:pa{i}', k + 1)],
                      'then': [{'set': '0x05D', 'value': st['character']}, {'set': '0x050', 'value': nb(st, last)}, {'set': f'var:pa{i}', 'value': 0 if last else k + 2}], 'stop': True})
    for i, s in enumerate(secrets):
        if (s.get('trigger') or {}).get('type') == 'time':
            R.append({'name': f'{s.get("name") or i + 1}: becomes it now', 'when': 'evolved', 'if': [eq('var:force', i + 1)], 'then': to(s, i) + [{'set': 'var:force', 'value': 0}], 'stop': True})
    for i, s in enumerate(secrets):
        nm = s.get('name') or f'secret {i + 1}'; tr = s.get('trigger') or {'type': 'evolve'}
        if tr['type'] == 'time': continue
        ifs = _conds(s.get('conditions') or [], 'this_stage')
        for alt in _alts(ifs, s['from']):
            R.append({'name': f'{nm}: the conditions hold', 'when': 'evolved', 'if': alt, 'then': to(s, i), 'stop': True})
    return V, R


_CODES = []


def _alts(ifs, froms, current=False):
    """one rule per starting character, and per alternative of an "or" (an hour range across midnight, hearts that
    are not a number): the rules themselves are ANDs"""
    out = []
    special = lambda c: c.get('_hour') or c.get('_not_hearts')
    rest = [c for c in ifs if not special(c)]
    hsets = [[]]
    for h in [c for c in ifs if special(c)]:
        if h.get('_hour'):
            a, b = h['_hour']
            ge = {'ram': ['0x014', '0x015'], 'op': '>=', 'value': a}; lt = {'ram': ['0x014', '0x015'], 'op': '<', 'value': b}
            alts = [[ge, lt]] if a < b else [[ge], [lt]]
        else:
            ram, lo, hi = h['_not_hearts']
            alts = ([[{'ram': ram, 'op': '<', 'value': lo}]] if lo > 0 else []) + ([[{'ram': ram, 'op': '>', 'value': hi}]] if hi < 15 else [])
        hsets = [x + y for x in hsets for y in alts]
    for f in froms:
        for hs in hsets:
            if isinstance(f, dict):            # one character on one branch: Tongaritchi 1 / 2 are the same character on two branches
                who = [{'ram': '0x05D' if current else 'var:was', 'op': '==', 'value': f['character']},
                       {'ram': '0x050' if current else 'var:wasbr', 'op': '==', 'value': f['branch']}]
            else: who = [{'ram': '0x05D' if current else 'var:was', 'op': '==', 'value': f}] if f is not None else []
            out.append(who + rest + hs)
    return out


def _conds(conds, default_during):
    out = []
    for c in conds:
        t = c['type']
        if t in COUNTED:
            d = c.get('during', default_during)
            if t in ('care_mistakes', 'discipline_mistakes') and d == 'whole_life':
                out.append({'ram': '0x042' if t == 'care_mistakes' else '0x051', 'op': c['op'], 'value': c['value']}); continue
            if COUNTED[t] == 2 and d == 'earlier_stages':      # kept as the life count when the stage began
                out.append({'ram': f'var:{t}_before', 'op': c['op'], 'value': c['value']}); continue
            out.append({'ram': f'var:{t}_{dict(this_stage="this", earlier_stages="before", whole_life="life")[d]}', 'op': c['op'], 'value': c['value']})
        elif t in STATES:
            ram, kind, top = STATES[t]
            if kind == 'n': out.append({'ram': ram, 'op': c['op'], 'value': c['value']})
            elif kind == 'h':                  # hearts (and the discipline meter) are kept as 0, 4, 8, 12, 15 (= 4)
                lo = lambda h: 15 if h >= 4 else 4 * h; hi = lambda h: 15 if h >= 4 else 4 * h + 3 if h < 3 else 14
                v, op = c['value'], c['op']
                if op in ('<', '<='): out.append({'ram': ram, 'op': '<=', 'value': hi(v if op == '<=' else v - 1)} if (v if op == '<=' else v - 1) >= 0 else {'ram': ram, 'op': '<', 'value': 0})
                elif op in ('>', '>='): out.append({'ram': ram, 'op': '>=', 'value': lo(v if op == '>=' else v + 1)})
                elif op == '==': out += [{'ram': ram, 'op': '>=', 'value': lo(v)}, {'ram': ram, 'op': '<=', 'value': hi(v)}]
                else: out.append({'_not_hearts': (ram, lo(v), hi(v))})
            elif kind == 'bit': out.append({'ram': ram, 'bit': top, 'is': 1 if c.get('value', True) else 0})
            elif kind == 'zero': out.append({'ram': ram, 'op': '==' if c.get('value', True) else '!=', 'value': 0})
            else: out.append({'ram': ram, 'op': '==', 'value': 2 * 'ABCD'.index(c['value'])})
        elif t == 'prefers':
            a, b = PREFERS[c['value']]; d = 'this' if c.get('during', 'this_stage') == 'this_stage' else 'life'
            out.append({'ram': f'var:pf_{b}_{d}', 'op': '<', 'ram2': f'var:pf_{a}_{d}'})       # more a than b
        elif t == 'button_code':
            i = sorted({(str(x[0]).upper(), x[1]) for x in _CODES}).index((str(c['code']).upper(), c.get('during', 'egg')))
            out.append({'ram': f'var:code{i}_ok', 'op': '==', 'value': 1})
        elif t == 'meter': raise DesignError('meters need the care_meters module (before secrets)')
        elif t in ('special_day', 'date'): raise DesignError('special days and dates need the calendar module (before secrets)')
        elif t == 'ram': out.append({'ram': c['ram'], 'op': c['op'], 'value': c['value']})
        elif t in HEART_KINDS:
            nmv = f'{"ha" if t == "hearts_answered" else "hi"}_{c.get("meter", "any")}_{c.get("heart", "any")}'
            out.append({'ram': f'var:{nmv}_{"this" if c.get("during", "this_stage") == "this_stage" else "life"}', 'op': c['op'], 'value': c['value']})
        elif t == 'evolves_at': out.append({'ram': 'var:night_due', 'op': '==', 'value': 1 if c['value'] == 'night' else 0})
        elif t == 'hour': out.append({'_hour': (c['from'], c['to'])})
        elif t == 'weight': out.append({'ram': ['0x046', '0x047'], 'op': c['op'], 'value': c['value'], 'bcd': True})
        elif t == 'age_days': out.append({'ram': ['0x054', '0x055'], 'op': c['op'], 'value': c['value'], 'bcd': True})
        elif t == 'times_sick': out.append({'ram': '0x049', 'op': c['op'], 'value': c['value']})
        elif t == 'rare_meal': out.append({'ram': 'var:rm_state', 'op': '==' if c.get('value', True) else '!=', 'value': 2})
        elif t == 'previous_pet': out.append({'ram': 'var:gen_prev', 'op': '==', 'value': c['character']})
        elif t in ('generations_reached', 'streak'): out.append({'ram': f'var:gen_{t}_{c["character"]:X}', 'op': c['op'], 'value': c['value']})
    return out


WORDS = {'<': 'fewer than', '<=': 'at most', '==': 'exactly', '!=': 'not', '>': 'more than', '>=': 'at least'}
WHEN = dict(this_stage='in this stage', earlier_stages='in earlier stages', whole_life='in its whole life')
NOUN = dict(care_mistakes='care mistakes', discipline_mistakes='discipline mistakes', meals='meals', snacks='snacks',
            lights_on_nights='nights with the lights left on', weight='weight', age_days='age (days)', times_sick='times sick',
            games='games played', cures='times nursed back to health', cleanings='clean-ups', scoldings='scoldings that counted',
            lights_off_nights='nights with the lights turned off', hunger_hearts='hunger hearts', happy_hearts='happy hearts',
            discipline_meter='discipline meter', poop_on_screen='poops on screen')
PREF_TEXT = {k: f'more {a} than {b}' for k, (a, b) in PREFERS.items()}


def cond_text(c, nm):
    t = c['type']; n = lambda: f'{WORDS[c["op"]]} {c["value"]}'
    if t in COUNTED:
        if c['op'] in ('==', '<=') and c['value'] == 0: return f'no {NOUN[t]} {WHEN[c.get("during", "this_stage")]}'
        return f'{n()} {NOUN[t]} {WHEN[c.get("during", "this_stage")]}'
    if t == 'meter': return f'its {c["name"]} meter is {WORDS[c["op"]]} {c["value"]}'
    if t == 'special_day': return f'it is {c["name"].replace("_", " ")} (calendar)'
    if t == 'date': return f'it is {c["day"]} {["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][c["month"] - 1]}'
    if t == 'ram': return c.get('text') or f'RAM {c["ram"]} {c["op"]} {c["value"]}'
    if t in HEART_KINDS:
        what = {'any': 'hearts', 'hunger': 'hunger hearts', 'happy': 'happy hearts'}[c.get('meter', 'any')]
        which = '' if c.get('heart', 'any') == 'any' else f' (heart {c["heart"]})'
        verb = 'lost and given back by care' if t == 'hearts_answered' else 'lost while an earlier one was still not given back'
        cnt = f'no {what}' if c['op'] in ('==', '<=') and c['value'] == 0 else f'{WORDS[c["op"]]} {c["value"]} {what}'
        return f'{cnt}{which} {verb} {WHEN[c.get("during", "this_stage")]}'
    if t == 'discipline_meter': return f'discipline {WORDS[c["op"]]} {[0, 25, 50, 75, 100][c["value"]] if 0 <= c["value"] <= 4 else c["value"]}% right then'
    if t in ('hunger_hearts', 'happy_hearts', 'poop_on_screen'): return f'{n()} {NOUN[t]} right then'
    if t == 'sick_now': return 'it is sick right then' if c.get('value', True) else 'it is not sick right then'
    if t == 'sound_off': return 'the sound is off' if c.get('value', True) else 'the sound is on'
    if t == 'egg': return f'it hatched from egg {c["value"]}'
    if t == 'prefers': return f'{PREF_TEXT[c["value"]]} {WHEN[c.get("during", "this_stage")]}'
    if t == 'button_code': return f'the code {" ".join(str(c["code"]).upper())} was pressed ' + {'egg': 'before the egg hatched', 'this_stage': 'in this stage', 'whole_life': 'during its life'}[c.get('during', 'egg')]
    if t == 'evolves_at': return 'its evolution comes at night (while asleep)' if c['value'] == 'night' else 'its evolution comes by day'
    if t == 'hour': return f'it is between {c["from"]}:00 and {c["to"]}:00'
    if t == 'rare_meal': return 'it ate the rare meal' if c.get('value', True) else 'it never ate the rare meal'
    if t == 'previous_pet': return f'the previous pet was {nm(c["character"])}'
    if t == 'generations_reached': return f'{n()} earlier pets reached {nm(c["character"])}'
    if t == 'streak': return f'{n()} pets in a row reached {nm(c["character"])}'
    return f'{NOUN.get(t, t)} {n()}'


def describe(s, names):
    """one plain sentence per secret, for the editor and the notes"""
    nm = lambda c: names[c] if c < len(names) and names[c] else f'character {c}'
    tr = s.get('trigger') or {'type': 'evolve'}
    who = ' or '.join(f'{nm(c["character"])} on branch {c["branch"]}' if isinstance(c, dict) else nm(c) for c in s['from'])
    when = (f'When {who} evolves' if tr['type'] == 'evolve' else f'Once the pet is {tr["minutes_alive"]} minutes old (since hatching), if it is {who}'
            if 'minutes_alive' in tr else f'Once it has been {who} for {tr["minutes_in_stage"]} minutes')
    parts = [cond_text(c, nm) for c in s.get('conditions') or []]
    th = s.get('then') or []
    after = (', then ' + ', then '.join(nm(st['character']) for st in th) + ' at the evolutions after that' if th else
             '' if s.get('branch', 15) == 15 else f' (then it evolves again by branch {s["branch"]})')
    joiner = ' and ' if tr['type'] == 'time' else ', if '
    return f'{when}' + (joiner + ' and '.join(parts) if parts else '') + f', it becomes {nm(s["character"])}{after}.'


def from_secret_path(p):
    """the old secret_path module's params -> the same thing as a secret with "then" steps. Its care / discipline
    limits read M42 / M51 directly (as "whole_life" does here); its snacks were counted while the pet was that
    character ("this_stage" here)"""
    path = p.get('path') or []
    if not path: raise DesignError('secret path: no steps')
    cond = p.get('conditions') or {}
    conds = []
    if cond.get('care_mistakes_max') is not None: conds.append({'type': 'care_mistakes', 'during': 'whole_life', 'op': '<=', 'value': int(cond['care_mistakes_max'])})
    if cond.get('discipline_mistakes_max') is not None: conds.append({'type': 'discipline_mistakes', 'during': 'whole_life', 'op': '<=', 'value': int(cond['discipline_mistakes_max'])})
    if cond.get('snacks_max') is not None: conds.append({'type': 'snacks', 'during': 'this_stage', 'op': '<=', 'value': int(cond['snacks_max'])})
    s = {'name': p.get('name') or 'secret path', 'character': path[0]['character'], 'from': [p.get('from', 1)], 'conditions': conds}
    if len(path) > 1:
        s['then'] = [dict({'character': st['character']}, **({'branch': st['branch']} if 'branch' in st and (st is path[-1] or st['branch'] != 15) else {})) for st in path[1:]]
        if path[0].get('branch', 15) != 15: s['branch'] = path[0]['branch']
    elif 'branch' in path[0]: s['branch'] = path[0]['branch']
    return s
