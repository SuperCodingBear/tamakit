# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Watch a secret happen: a scripted emulator run that meets the secret's conditions by itself.

The secret engine turns every condition into RAM comparisons (secret_engine._conds). This module writes, for each
comparison, a value that makes it true, at the right moment, into the running game (the same RAM writes the live
debug buttons use), presses the buttons of a button code, and then makes the pet evolve:

  1. the egg hatches (the emulator's boot script sets the clock; a code "on the egg" is pressed before it hatches)
  2. if the secret grows out of a later character: jump there (branch + the table's mistakes, then evolve), as the
     debug "Become" button does; the clock is set to 10:00 so the pet is awake
  3. the conditions are written (twice, 30 s apart: hearts drop with time), and their bookkeeping with them (a care
     mistake count also sets the engine's "seen" copy, so the engine does not count the write as new mistakes)
  4. evolve now (or, for a timed secret, its minutes alive are set to just short of the time)
  5. the run goes on for a while; the verdict is the character on the screen at the end

What it writes are the counters' values, not the actions themselves (it does not feed 3 meals: it sets "meals this
stage" to 3), so it shows that the secret's conditions and the evolution are wired up right; the counting of each
action is checked in the emulator by tests/test_secrets.py. Some conditions cannot be set up this way (they are said
so in the steps): an hour inside the pet's sleep hours (it does not evolve asleep).
"""
from . import secret_engine as SE

KEY = {'A': 'L', 'B': 'M', 'C': 'R'}
T_JUMP, T_COND, T_EVOLVE, T_END = 330, 420, 452, 540


class RunError(Exception):
    pass


def variables(notes):
    """'rules: variable NAME: RAM 0x0AB-0x0AD' notes -> {name: [addresses, low nibble first]}"""
    out = {}
    for n in notes:
        n = n[1] if isinstance(n, (list, tuple)) else n
        if 'variable ' not in n or 'RAM 0x' not in n: continue
        name = n.split('variable ', 1)[1].split(':', 1)[0].strip()
        span = n.split('RAM ', 1)[1].split()[0]
        lo, _, hi = span.partition('-')
        lo = int(lo, 16); hi = int(hi, 16) if hi else lo
        out[name] = list(range(lo, hi + 1))
    return out


def pick(op, value, top=15):
    """a value that makes `x op value` true (within 0..top)"""
    v = {'<': value - 1, '<=': value, '==': value, '>': value + 1, '>=': value, '!=': value + 1 if value < top else value - 1}[op]
    if not 0 <= v <= top: raise RunError(f'nothing in 0-{top} is {op} {value}')
    return v


def nibbles(v, n, bcd=False):
    if bcd: return [int(d) for d in reversed(str(v).zfill(n))][:n]
    return [(v >> 4 * i) & 15 for i in range(n)]


def evo_jump(evo, want, branch=None):
    """(branch, care, discipline) of a table rule that makes `want` (on `branch`, if given)"""
    for b in evo['branches']:
        for e in b.get('entries') or []:
            if e['character'] == want and (branch is None or e.get('next_branch') == branch):
                return b['branch'], e['min_care_mistakes'], e['min_discipline_mistakes']
    return None


def plan(design, index, notes, evo, names=None, eggs=None):
    """-> dict(presses, pokes, secs, start, expect, steps, prefix) for secret `index` of the secrets design.
    eggs: the babies of the eggs module's eggs (A, B, ...), if the build has one: the run picks the egg on the egg screen
    (A presses before the boot script's B), the one the secret's "egg" condition names or the one whose baby it grows out of."""
    names = names or (lambda c: f'character {c}')
    secrets = design.get('secrets') or []
    if not 0 <= index < len(secrets): raise RunError('no such secret')
    s = secrets[index]
    SE.compile_design(design)                    # sets the engine's list of button codes (_conds reads it)
    V = variables(notes)
    at = lambda name: V.get(name[4:]) if isinstance(name, str) and name.startswith('var:') else None
    pokes, presses, steps = [], [], []
    poke = lambda t, a, v: pokes.append(f'{t}:{a:03X}={v:X}')
    def write(t, ram, v, bcd=False):            # a number at an address, a list of addresses or a variable
        addrs = at(ram) if isinstance(ram, str) and ram.startswith('var:') else ([int(x, 16) for x in ram] if isinstance(ram, list) else [int(ram, 16)])
        if addrs is None: raise RunError(f'the build has no {ram[4:]} (is the secrets module in it?)')
        for a, d in zip(addrs, nibbles(v, len(addrs), bcd)): poke(t, a, d)
        return addrs
    frm = (s.get('from') or [1])[0]
    want = frm if isinstance(frm, dict) else {'character': frm}
    c0, br = want['character'], want.get('branch')
    t_cond = T_COND
    egg = next((ord(c['value']) - 65 for c in s.get('conditions') or [] if c['type'] == 'egg'), None)
    if eggs and egg is None and c0 in eggs and br is None: egg = eggs.index(c0)
    if eggs and egg is not None and egg >= len(eggs): raise RunError(f'the build has {len(eggs)} eggs, not egg {chr(65 + egg)}')
    prefix = ''.join(f'{0.5 + 0.4 * i:.1f}:L,' for i in range(egg)) if eggs and egg else ''
    if eggs and egg is not None: steps.append(f'0 s: pick egg {chr(65 + egg)} on the egg screen')
    hatched = eggs[egg] if eggs and egg is not None else 1
    if c0 != hatched:
        j = evo_jump(evo, c0, br)
        if j is None: raise RunError(f'{names(c0)} is not made by the evolution table, so the run cannot get there')
        b, care, disc = j
        for a, v in ((0x015, 1), (0x014, 0), (0x013, 0), (0x012, 0)): poke(T_JUMP, a, v)            # 10:00
        poke(T_JUMP, 0x050, b); poke(T_JUMP, 0x042, care); poke(T_JUMP, 0x051, disc)
        for name, v in (('care_mistakes_seen', care), ('discipline_mistakes_seen', disc)):
            for a in V.get(name, []): poke(T_JUMP, a, v)
        for a in (0x210, 0x211, 0x212): poke(T_JUMP, a, 0)
        steps.append(f'{T_JUMP} s: become {names(c0)} (branch {b}, {care} care / {disc} discipline mistakes, then evolve)')
    else:
        t_cond = T_JUMP + 20
        steps.append(f'{T_JUMP} s: the egg has hatched: {names(hatched)}')
    atoms = SE._conds(s.get('conditions') or [], 'this_stage')
    said = set()
    for t in (t_cond, t_cond + 30):
        for a in atoms:
            if isinstance(a.get('ram'), str) and a['ram'].startswith('var:code'): continue      # codes: proven by the presses below
            if eggs and a.get('ram') == '0x00A': continue                                     # the egg: picked on the egg screen
            if 'bit' in a:                           # sick: the sickness timer runs out and the game makes it sick itself
                if a['is']:                          # (writing M48 alone kills the pet); well: M48 = 7
                    if t == t_cond:
                        for ad in (0x20D, 0x20E, 0x20F): poke(t, ad, 0)
                    what = 'gets sick (the sickness timer runs out)'
                else: write(t, a['ram'], 0x7); what = 'well'
            elif 'ram2' in a:                        # "prefers": more of one than the other
                write(t, a['ram2'], 1); write(t, a['ram'], 0); what = f'{a["ram2"][7:]} more than {a["ram"][7:]}'
            elif '_hour' in a:
                h0, h1 = a['_hour']
                for ad, v in ((0x015, h0 >> 4), (0x014, h0 & 15), (0x013, 0), (0x012, 0)): poke(t, ad, v)
                what = f'the clock at {h0}:00'
            elif '_not_hearts' in a:
                ram, lo, hi = a['_not_hearts']; write(t, ram, 0 if lo > 0 else 15); what = f'{ram} outside {lo}-{hi}'
            else:
                ram = a['ram']; n = len(at(ram) or (ram if isinstance(ram, list) else [ram]))
                top = (10 ** n - 1) if a.get('bcd') else (16 ** n - 1)
                v = pick(a['op'], a['value'], top); write(t, ram, v, a.get('bcd'))
                if ram in ('0x042', '0x051'):
                    for ad in V.get('care_mistakes_seen' if ram == '0x042' else 'discipline_mistakes_seen', []): poke(t, ad, v)
                what = f'{ram[4:] if isinstance(ram, str) and ram.startswith("var:") else ram} = {v}'
            if what not in said: said.add(what); steps.append(f'{t} s: {what}')
    for c in s.get('conditions') or []:
        if c['type'] != 'button_code': continue
        code = str(c['code']).upper()
        t0 = 100 if c.get('during', 'egg') == 'egg' else t_cond + 5
        presses += [f'{t0 + 1.5 * i:.1f}:{KEY[k]}' for i, k in enumerate(code)]
        if c.get('during', 'egg') != 'egg': presses += [f'{t0 + 1.5 * len(code) + 1:.1f}:R', f'{t0 + 1.5 * len(code) + 2:.1f}:R']
        steps.append(f'{t0} s: press {" ".join(code)}' + (' on the egg' if c.get('during', 'egg') == 'egg' else ''))
    trig = s.get('trigger') or {}
    t_ev = t_cond + 32
    if trig.get('type') == 'time':
        if 'minutes_alive' in trig:
            n = int(trig['minutes_alive']); write(t_ev, 'var:alive', max(0, n - 1))
            steps.append(f'{t_ev} s: {n - 1} minutes alive (the secret is due at {n})')
        else:
            n = int(trig['minutes_in_stage']); write(t_ev, 'var:staged', max(0, n - 1))
            steps.append(f'{t_ev} s: {n - 1} minutes as {names(c0)} (the secret is due at {n})')
    else:
        for a in (0x210, 0x211, 0x212): poke(t_ev, a, 0)
        steps.append(f'{t_ev} s: evolve now')
    expect, line = s['character'], [s['character']]
    for k, st in enumerate(s.get('then') or []):                  # a path: each later evolution forced, one every 40 s
        t = t_ev + 40 * (k + 1)
        for a in (0x210, 0x211, 0x212): poke(t, a, 0)
        steps.append(f'{t} s: evolve again (step {k + 2} of the path: {names(st["character"])})')
        expect = st['character']; line.append(st['character'])
    secs = t_ev + 40 * len(s.get('then') or []) + 90
    return dict(presses=presses, pokes=pokes, secs=secs, start=max(0, t_cond - 15), expect=expect, line=line, steps=steps, prefix=prefix,
                name=s.get('name') or f'secret {index + 1}')
