"""Evolution rules kept as code, for any mapped pet (2.0).

Several pets keep their evolution rules as code rather than tables: comparisons with constants (CP MX/MY,#n) and an
outcome (a constant loaded before a store, or a jump into a ladder of stores). A pet map describes where each
constant and outcome is; this module reads them, writes them in place (nothing moves, no room needed), finds inputs
that reach each rule first, and plays every rule out in the emulator.

A pet map (a module or object) gives:
  KEY, NAMES {slot: name}, STAGES {slot: stage}, CHAR_RAM, BOOT (start-up presses for emu.run)
  INPUTS {key: dict(label, ram=[addresses, ones digit first], digits=1|2, max, offset=0)}
      offset: what the game adds before testing (a counter it increments first): the poke is value - offset
  RULES {slot: [dict(cond=[(input, test, (addr,...))], then=addr or None)]}: test order; then=None: stays (fixed)
  OUTCOME: 'imm' (the low nibble of the word at 'then' is the next character) or 'ladder' (pet.ladder_target /
      pet.ladder_word convert between the word and a character)
  OUTCOMES: the characters an outcome may be
  looks_like(W): the code is where the map says
  test_pokes(W, slot, inputs, s): pokes that make slot the character with these inputs at second s and run its
      rules within a few seconds; TEST_T0 (a second after the hatch, daytime), TEST_GAP, TEST_READ (seconds after s)
Values: a two-digit input's constants are stored ones digit first at addrs[0], tens at addrs[1].
"""
import itertools

HI = 0x10000          # an address | HI: the constant is the high nibble of the word's byte (table rules)


def _nib(W, a):
    return (W[a & 0xFFFF] >> 4) & 0xF if a & HI else W[a] & 0xF


def _setnib(W2, a, v):
    b = a & 0xFFFF
    return (W2[b] & 0xF0F) | (v << 4) if a & HI else (W2[b] & 0xFF0) | v


TESTS = {'==': lambda a, b: a == b, '>=': lambda a, b: a >= b, '<': lambda a, b: a < b, '!=': lambda a, b: a != b}
WORDS = {'==': 'is', '>=': 'is at least', '<': 'is below', '!=': 'is not'}


class RulesError(Exception):
    pass


def _value(pet, W, kind, addrs):
    if pet.INPUTS[kind].get('digits', 1) == 2: return _nib(W, addrs[1]) * 10 + _nib(W, addrs[0])
    return _nib(W, addrs[0])


def _target(pet, W, a):
    if a is None: return None
    if pet.OUTCOME == 'imm': return _nib(W, a)
    return pet.ladder_target(W[a])


def evolution(pet, W):
    """[{character, stage, name, rules: [{conditions: [{input, test, value, at}], becomes, then (address or None)}]}]"""
    if not pet.looks_like(W): raise RulesError(f'this is not the {pet.TITLE} code the map describes')
    out = []
    for ch, rules in pet.RULES.items():
        out.append(dict(character=ch, stage=pet.STAGES.get(ch, '') if not hasattr(pet, 'RULESET_NAMES') else '', name=getattr(pet, 'RULESET_NAMES', pet.NAMES).get(ch),
                        rules=[dict(conditions=[dict(input=c[0], test=c[1], value=_value(pet, W, c[0], c[2]) if c[2] else c[3], at=c[2][0] if c[2] else None) for c in r['cond']],
                                    becomes=_target(pet, W, r['then']), then=r['then']) for r in rules]))
    return out


def problems(pet, branches):
    """plain-English problems with edited rules, or []"""
    probs = []; seen = {}; outs = {}
    nm = lambda c: getattr(pet, 'RULESET_NAMES', pet.NAMES).get(c, f'character {c}')
    for b in branches:
        ch = b['character']
        if ch not in pet.RULES: probs.append(f'{nm(ch)} has no rules to edit'); continue
        spec = pet.RULES[ch]
        if len(b['rules']) != len(spec): probs.append(f'{nm(ch)}: rules cannot be added or removed, only changed'); continue
        for k, (r, sp) in enumerate(zip(b['rules'], spec)):
            if sp['then'] is None:
                if r.get('becomes') is not None: probs.append(f'{nm(ch)}, rule {k + 1}: this rule can only stay')
            else:
                v = r.get('becomes')
                if v is None and pet.OUTCOME == 'imm': probs.append(f'{nm(ch)}, rule {k + 1}: pick what it becomes')
                elif v is not None and int(v) not in pet.OUTCOMES: probs.append(f'{nm(ch)}, rule {k + 1}: it can become {pet.outcomes_text()}')
                if sp['then'] in outs and outs[sp['then']] != v: probs.append(f'{nm(ch)}, rule {k + 1}: shares its outcome with another rule; give them the same character')
                outs[sp['then']] = v
            if len(r['conditions']) != len(sp['cond']): probs.append(f'{nm(ch)}, rule {k + 1}: conditions cannot be added or removed'); continue
            for c, spc in zip(r['conditions'], sp['cond']):
                kind, test, addrs = spc[:3]
                if addrs is None:
                    if int(c['value']) != spc[3]: probs.append(f'{nm(ch)}, rule {k + 1}: "{pet.INPUTS[kind]["label"]}" is fixed in the code')
                    continue
                inp = pet.INPUTS[kind]; v = int(c['value']); hi = inp.get('max', 15 if inp.get('digits', 1) == 1 else 99)
                if not 0 <= v <= hi: probs.append(f'{nm(ch)}, rule {k + 1}: {inp["label"]} is compared with 0-{hi}')
                if addrs in seen and seen[addrs] != v: probs.append(f'{nm(ch)}: the "{inp["label"]} {WORDS[test]}" test is shared with another rule; give them the same number')
                seen[addrs] = v
    return probs


def write_evolution(pet, W, branches):
    """-> (W2, log). Raises RulesError with the problems."""
    if not pet.looks_like(W): raise RulesError(f'this is not the {pet.TITLE} code the map describes')
    probs = problems(pet, branches)
    if probs: raise RulesError('; '.join(dict.fromkeys(probs)))
    W2 = list(W); log = []; nm = lambda c: getattr(pet, 'RULESET_NAMES', pet.NAMES).get(c, f'character {c}')
    def put(a, w, why):
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  {why}'); W2[a] = w
    for b in branches:
        ch = b['character']
        for k, (r, sp) in enumerate(zip(b['rules'], pet.RULES[ch])):
            for c, spc in zip(r['conditions'], sp['cond']):
                kind, test, addrs = spc[:3]; v = int(c['value'])
                if addrs is None: continue
                if pet.INPUTS[kind].get('digits', 1) == 2:
                    put(addrs[0] & 0xFFFF, _setnib(W2, addrs[0], v % 10), f'{nm(ch)} rule {k + 1}: {kind} ones')
                    put(addrs[1] & 0xFFFF, _setnib(W2, addrs[1], v // 10), f'{nm(ch)} rule {k + 1}: {kind} tens')
                else: put(addrs[0] & 0xFFFF, _setnib(W2, addrs[0], v), f'{nm(ch)} rule {k + 1}: {kind} {test}')
            if sp['then'] is not None:
                t = r.get('becomes')
                w = _setnib(W2, sp['then'], int(t)) if pet.OUTCOME == 'imm' else pet.ladder_word(W2[sp['then']], t)
                put(sp['then'] & 0xFFFF, w, f'{nm(ch)} rule {k + 1}: becomes {nm(int(t)) if t is not None else "(stays)"}')
    norm = lambda bs: {b['character']: [([(c['input'], c['test'], int(c['value'])) for c in r['conditions']], None if r.get('becomes') is None else int(r['becomes']))
                                         for r in b['rules']] for b in bs}
    got, want = norm(evolution(pet, W2)), norm(branches)
    if any(got[ch] != want[ch] for ch in want): raise RulesError('the rules did not read back as written')
    return W2, log


def describe(pet, branches):
    out = []; nm = lambda c: pet.NAMES.get(c, f'character {c}'); rs = lambda c: getattr(pet, 'RULESET_NAMES', pet.NAMES).get(c, f'character {c}')
    for b in branches:
        for r in b['rules']:
            cond = ' and '.join(f"{pet.INPUTS[c['input']]['label']} {WORDS[c['test']]} {c['value']}" for c in r['conditions'])
            out.append(f"{rs(b['character'])}: {'if ' + cond if cond else 'otherwise'} -> {nm(r['becomes']) if r['becomes'] is not None else 'stays'}")
    return out


def first_match(rules, vals):
    for k, r in enumerate(rules):
        if all(TESTS[c['test']](vals[c['input']], int(c['value'])) for c in r['conditions']): return k, r['becomes']
    return None, None


def rule_tests(pet, branches):
    """for every rule, inputs that reach it first: [{character, rule, becomes, reachable, inputs}]"""
    out = []
    for b in branches:
        rules = b['rules']; kinds = sorted({c['input'] for r in rules for c in r['conditions']})
        doms = []
        for kind in kinds:
            inp = pet.INPUTS[kind]; hi = inp.get('max', 15 if inp.get('digits', 1) == 1 else 99)
            base = set(range(0, 6)) | {hi} | set(inp.get('samples', ()))
            base |= {int(c['value']) + d for r in rules for c in r['conditions'] if c['input'] == kind for d in (-1, 0, 1)}
            doms.append(sorted(v for v in base if inp.get('min', 0) <= v <= hi))
        found = {}
        for combo in itertools.product(*doms):
            vals = dict(zip(kinds, combo)); k, t = first_match(rules, vals)
            if k is not None and k not in found: found[k] = vals
        for k, r in enumerate(rules):
            out.append(dict(character=b['character'], rule=k, becomes=r['becomes'], reachable=k in found, inputs=found.get(k, {})))
    return out


def run_rule_tests(pet, rom_path, tests, **kw):
    """play each reachable test out in the emulator, one run: -> tests with got / ok"""
    from . import emu, bases
    W = bases.words(open(rom_path, 'rb').read())
    cpu_keys = getattr(pet, 'CPU_INPUTS', ())
    for t in tests:              # rules a random value decides: the game's own code on the kit's CPU interpreter
        if t['reachable'] and any(k in t['inputs'] for k in cpu_keys):
            t['got'] = pet.cpu_test(W, t); t['cpu'] = True
            t['ok'] = t['got'] == (t['character'] if t['becomes'] is None else t['becomes'])
    todo = [t for t in tests if t['reachable'] and not t.get('cpu')]
    # tests a pet marks solo (they leave the pet in a mode later tests cannot start from) get an emulator run each
    solo = getattr(pet, 'test_solo', lambda t: False)
    groups = [[t for t in todo if not solo(t)]] + [[t] for t in todo if solo(t)]
    for run in groups:
        if not run: continue
        pokes = []
        for i, t in enumerate(run): pokes += pet.test_pokes(W, t['character'], t['inputs'], pet.TEST_T0 + pet.TEST_GAP * i, hour=t.get('hour'), want=t['becomes'], **kw)
        R = emu.run(rom_path, pet.TEST_T0 + pet.TEST_GAP * len(run) + 1, [], pokes=pokes, boot=pet.BOOT)['ram']
        for i, t in enumerate(run):
            t['got'] = pet.read_char(R[pet.TEST_T0 + pet.TEST_GAP * i + pet.TEST_READ])
            t['ok'] = t['got'] == (t['character'] if t['becomes'] is None else t['becomes'])
    return tests


def poke_inputs(pet, inputs, s):
    """pokes for input values at second s (two-digit inputs: ones digit first; offsets taken off)"""
    out = []
    for kind, v in inputs.items():
        inp = pet.INPUTS[kind]; v = v - inp.get('offset', 0)
        if inp.get('digits', 1) == 2: out += [f'{s}:{inp["ram"][0]:03X}={v % 10:X}', f'{s}:{inp["ram"][1]:03X}={v // 10:X}']
        else: out.append(f'{s}:{inp["ram"][0]:03X}={v & 0xF:X}')
    return out


def character_pictures(pet, rom_path, slots=None, window=30):
    """{slot: [two 32 x 16 screens]}: each character made after the hatch by setting its RAM (and anything the pet map
    adds, pet.picture_pokes), the two fullest screens of the next window seconds; the game's own drawing"""
    from . import emu, bases
    W = bases.words(open(rom_path, 'rb').read())
    slots = list(range(pet.SLOTS) if slots is None else slots); t0 = pet.TEST_T0; pokes = []; presses = []
    lo, hi = getattr(pet, 'PIC_FRAMES', (3, window))      # the seconds of each window the picture is taken from
    for i, s in enumerate(slots):
        t = t0 + window * i
        pokes += getattr(pet, 'picture_pokes', lambda W, s, t: [f'{t}:{pet.CHAR_RAM:03X}={s:X}'])(W, s, t)
        presses += getattr(pet, 'picture_presses', lambda t: [])(t)
    F = emu.run(rom_path, t0 + window * len(slots) + 1, presses, pokes=pokes, frames=True, boot=pet.BOOT)['ram']
    rows = (lambda f: [f[y * 32:(y + 1) * 32][::-1] for y in range(15, -1, -1)]) if getattr(pet, 'FLIP', False) else (lambda f: [f[y * 32:(y + 1) * 32] for y in range(16)])
    out = {}
    wins = [[F[t] for t in range(t0 + window * i + lo, min(t0 + window * i + hi, len(F)))] for i in range(len(slots))]
    common = set()
    if getattr(pet, 'SKIP_COMMON', False) and len(wins) > 2:     # a screen in most windows is the pet's own idle scene, not a character
        seen = {}
        for w in wins:
            for f in set(w): seen[f] = seen.get(f, 0) + 1
        common = {f for f, n in seen.items() if n > len(wins) // 2}
    for i, s in enumerate(slots):
        fr = [f for f in wins[i] if f not in common] or wins[i]
        fr = [f for f in fr if f.count('#') < 300] or fr          # not a full-screen flash
        best = sorted(range(len(fr)), key=lambda k: -fr[k].count('#'))
        pick = [best[0]] + [k for k in best[1:] if fr[k] != fr[best[0]]][:1]
        out[s] = [rows(fr[k]) for k in sorted(pick)]
    return out


def survey(pet, W, pictures):
    """what the app shows for a mapped pet"""
    ev = evolution(pet, W); reached = {}
    for b in ev:
        for k, r in enumerate(b['rules']):
            if r['becomes'] is not None: reached.setdefault(r['becomes'], []).append(dict(character=b['character'], rule=k + 1))
    return dict(key=pet.KEY, title=pet.TITLE, flip=getattr(pet, 'FLIP', False), evolution=ev, names=pet.NAMES, outcomes=list(pet.OUTCOMES),
                inputs={k: v['label'] for k, v in pet.INPUTS.items()}, doc=getattr(pet, 'DOC', ''), about=getattr(pet, 'ABOUT', ''),
                characters=[dict(slot=s, name=pet.NAMES.get(s), stage=pet.STAGES.get(s, ''), screens=pictures.get(s, []),
                                 reached_by=reached.get(s, [])) for s in range(pet.SLOTS)])


def build_notes(pet, out_path, W2):
    """every rule played out in the emulator on the built ROM: -> (notes, bad)"""
    notes, bad = [], []; nm = lambda c: pet.NAMES.get(c, f'character {c}'); rs = lambda c: getattr(pet, 'RULESET_NAMES', pet.NAMES).get(c, f'character {c}')
    for t in run_rule_tests(pet, out_path, rule_tests(pet, evolution(pet, W2))):
        who = f"{rs(t['character'])}, rule {t['rule'] + 1}"; want = t['character'] if t['becomes'] is None else t['becomes']
        shown = ', '.join(f"{pet.INPUTS[k]['label']} {v}" for k, v in sorted(t['inputs'].items()))
        if not t['reachable']: notes.append(f'{who}: never reached (an earlier rule always matches first).')
        elif t['ok']: notes.append(f"{who}: checked {'on the kit CPU (the game code; a random digit decides it in play)' if t.get('cpu') else 'in the emulator'} ({shown or 'no inputs'}) -> {nm(t['got'])}.")
        else: bad.append(f"{who}: {'on the kit CPU' if t.get('cpu') else 'in the emulator'} it became {nm(t['got'])}, not {nm(want)}.")
    return notes, bad


# ---------------------------------------------------------------------------------------------------- reading rule code
def decompile(W, table, entry, store, inputs, flag_ram=None, slots=16, limit=200):
    """Read rule code into rules, for pets whose rules are plain compare-and-branch code (the Mothra / Digital Monster
    engine). From the entry (which loads the character and may compare once) the table is taken by the character;
    each path through LD A,#n / LD X,#n / LD Y,#n / CP MX,#n / CP MY,#n / conditional jumps (same page) and CALLs
    (assumed to keep A) ends at the store (the outcome is the last LD A,#n) or at any other instruction (the character
    stays). inputs {RAM address: input key}; flag_ram: (address, input key) for `FAN MX,#n` on that RAM, read as a
    yes/no input set by a CALL before it. -> {slot: [dict(cond=[(input, test, (addr,))], then=addr or None)]};
    every condition on the path is kept (negated ones too), so the rules of a slot do not overlap."""
    page = entry & 0xF00
    def run(pc, regs, cond, steps):
        if steps > limit: raise RulesError(f'rule code at {pc:04X} loops')
        w = W[pc]; op = w >> 8; lo = w & 0xFF
        if pc == store: return [dict(cond=cond, then=regs.get('a_at'))]
        if (w & 0xFF0) == 0xE00: return run(pc + 1, dict(regs, a=w & 0xF, a_at=pc), cond, steps + 1)
        if op == 0xB: return run(pc + 1, dict(regs, x=lo), cond, steps + 1)
        if op == 0x8: return run(pc + 1, dict(regs, y=lo), cond, steps + 1)
        if (w & 0xFE0) == 0xDE0:                              # CP MX,#i / CP MY,#i
            ram = regs.get('x' if (w & 0x10) == 0 else 'y')
            if ram not in inputs: return [dict(cond=cond + [('?', f'{ram}', pc)], then=None, unknown=pc)]
            return run(pc + 1, dict(regs, flags=(inputs[ram], w & 0xF, pc)), cond, steps + 1)
        if (w & 0xFF0) == 0xDA0 and flag_ram and regs.get('x') == flag_ram[0]:     # FAN MX,#i on the flag
            return run(pc + 1, dict(regs, flags=(flag_ram[1], None, pc)), cond, steps + 1)
        if op in (0x2, 0x3, 0x6, 0x7):
            f = regs.get('flags')
            if f is None: return [dict(cond=cond, then=None, unknown=pc)]
            kind, v, at = f
            if v is None: yes, no = (('==', 1), ('==', 0)) if op == 0x7 else (('==', 0), ('==', 1))     # JPNZ after FAN: flag set
            else: yes, no = {0x2: ('<', '>='), 0x3: ('>=', '<'), 0x6: ('==', '!='), 0x7: ('!=', '==')}[op]
            c = lambda t: (kind, t if v is not None else t[0], (at,) if v is not None else None)
            if v is None:
                return run(page | lo, regs, cond + [(kind, '==', None, yes[1])], steps + 1) + run(pc + 1, regs, cond + [(kind, '==', None, no[1])], steps + 1)
            return run(page | lo, regs, cond + [(kind, yes, (at,))], steps + 1) + run(pc + 1, regs, cond + [(kind, no, (at,))], steps + 1)
        if op == 0x0: return run(page | lo, regs, cond, steps + 1)
        if op == 0x4 or (w & 0xF00) == 0x500: return run(pc + 1, regs, cond, steps + 1)   # CALL / CALZ: keep A
        if w == 0xE4C or (w & 0xFE0) == 0xE40: return run(pc + 1, regs, cond, steps + 1)  # PSET
        return [dict(cond=cond, then=None)]                     # anything else: no store, the character stays
    # the entry: run it to the JPBA
    regs = {}; pc = entry
    pre = []
    while W[pc] != 0xFE8:
        w = W[pc]
        if (w >> 8) == 0xB: regs['x'] = w & 0xFF
        elif (w >> 8) == 0x8: regs['y'] = w & 0xFF
        elif (w & 0xFE0) == 0xDE0:
            ram = regs.get('x' if (w & 0x10) == 0 else 'y'); regs['flags'] = (inputs[ram], w & 0xF, pc)
        pc += 1
    out = {}
    for s in range(slots):
        t = W[table + s]
        if (t >> 8) != 0x0: continue
        out[s] = run(page | (t & 0xFF), dict(regs), [], 0)
    return out


def rules_from_paths(paths, fixed_first=None):
    """drop always-true / contradictory conditions on one constant, merge nothing else; keep path order"""
    out = []
    for p in paths:
        cond = []; ok = True
        for c in p['cond']:
            if len(c) == 4: cond.append(c); continue
            if c in cond: continue
            cond.append(c)
        # contradictions on the same constant: '<' and '>=' or '==' and '!=' at one address
        seen = {}
        for c in cond:
            if len(c) == 4 or c[2] is None: continue
            seen.setdefault(c[2], set()).add(c[1])
        if any({'<', '>='} <= v or {'==', '!='} <= v for v in seen.values()): ok = False
        if ok: out.append(dict(cond=cond, then=p['then']))
    return out
