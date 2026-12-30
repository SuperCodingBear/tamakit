"""Tamagotchi Umino (ocean): characters and evolution (docs/UMINO_MAP.md). The kit ships no dump.

Start: the toy shows a demo (bubbles and passing ocean characters) until the clock is set: the middle button opens
SET, each short left press adds an hour, the middle button adds minutes, the right button confirms. About five minutes
later the egg appears; it hatches into the baby (character 0) and, about an hour later, the baby becomes character 1.

RAM (confirmed): 0x027 the character (0-14; F = none), 0x025 the life phase, 0x165 care mistakes (ignored hunger and
happiness calls), 0x166 discipline mistakes (ignored discipline calls), 0x07B/0x07C the weight's ones and tens digits,
0x162/0x163 the evolution timer, 0x0C6 "evolve to" (set by the rules), 0x1F3 "adult period started", clock: 0x013/0x014
minutes, 0x017/0x018 the 24-hour hour, 0x015/0x016 the 12-hour hour, 0x010 PM.

Evolution: when the timer at 0x162 runs out, 0x0BB6 jumps through the table at 0x1D80 by the character. Each
character's rules are code: comparisons with constants (CP MX/MY,#n) and jumps into a ladder at 0x1DCE that stores
the next character (LD A,#n for 1-9) in 0x0C6. The kit edits the constants and the jumps' targets in place, so nothing
moves. The baby -> character 1 step is fixed in code (0x08B2). Confirmed by poke and patch tests in the emulator."""
from . import otherpets as OP

UMINO_SHA = '9142d58924afe0e1'
# start-up presses: open the clock (middle), 10 short left presses = 10:00, confirm (right)
BOOT = ','.join(['5:M'] + [f'{6 + 0.5 * k:.1f}:L:0.1' for k in range(10)] + ['12:R:0.1'])
HATCH_S = 400            # the baby is on screen by then (the egg appears about 300 s after the clock is set)
SLOTS = 15
CHAR_RAM, CARE_RAM, DISC_RAM, W1_RAM, W10_RAM, TIMER_RAM, F3_RAM, M080_RAM = 0x027, 0x165, 0x166, 0x07B, 0x07C, 0x162, 0x1F3, 0x080
LADDER, STAYS = 0x1DCE, 0x8A          # ladder entry for character n (1-9): 0x1DCE + 2 (n - 1); 0x1D8A: no evolution
TABLE = 0x1D80
STAGES = {0: 'baby', 1: 'child', 2: 'teen', 3: 'teen', 4: 'adult', 5: 'adult', 6: 'adult', 7: 'adult', 8: 'adult', 9: 'secret adult'}

# The rules, in the order the game tests them. A condition is (input, test, value addresses); 'weight' has two
# addresses (ones digit, tens digit). 'then' is the address of the jump whose low byte picks the outcome.
# Shared constants (character 2's "care == 0" heads two rules) are listed in both, at the same address.
RULES = {
    1: [dict(cond=[('disc', '==', (0x1D93,))], then=0x1D94),
        dict(cond=[('care', '>=', (0x1D96,))], then=0x1D97),
        dict(cond=[('disc', '==', (0x1D99,))], then=0x1D9A),
        dict(cond=[], then=0x1D9B)],
    2: [dict(cond=[('weight', '==', (0x1D9D, 0x1DA0))], then=0x1DA1),
        dict(cond=[('care', '==', (0x1DA3,)), ('disc', '==', (0x1DA6,))], then=0x1DA7),
        dict(cond=[('care', '==', (0x1DA3,))], then=0x1DA8),
        dict(cond=[('care', '>=', (0x1DAA,))], then=0x1DAB),
        dict(cond=[('disc', '<', (0x1DAD,))], then=0x1DAE),
        dict(cond=[], then=0x1DAF)],
    3: [dict(cond=[('weight', '==', (0x1DB1, 0x1DB4))], then=0x1DB5),
        dict(cond=[('0x080', '==', (0x1DB7,))], then=0x1DB8),
        dict(cond=[('care', '>=', (0x1DBA,))], then=0x1DBB),
        dict(cond=[('disc', '<', (0x1DBD,))], then=0x1DBE),
        dict(cond=[], then=0x1DBF)],
    # character 5: "care >= a -> stays; disc >= b -> stays; weight == w -> 9": shown as one rule with < tests
    5: [dict(cond=[('care', '<', (0x1DC1,)), ('disc', '<', (0x1DC4,)), ('weight', '==', (0x1DC7, 0x1DCA))], then=0x1DCB)],
}
# the shape the code must have for the rules above to be where they are (the opcode bits, constants masked out)
SHAPE = ([7552, 7553, 7554, 7555, 7557, 7647, 7648, 3003, 3004], '67f98e067fe184e90863e0b1f84a068c0d64da8eab7dd56226be66e366528fa8')
HOOKED = ([7552, 7553, 7554, 7555, 7557, 7647, 7648, 3003, 3004], '73e0a6caa2f5497b9aa78197dfd6b6ab40c7be5b630fc3e25ca3c26d6c4244a6')
INPUTS = {'care': 'care mistakes (RAM 0x165)', 'disc': 'discipline mistakes (RAM 0x166)', 'weight': 'weight (RAM 0x07C/0x07B)',
          '0x080': 'RAM 0x080 (meaning not confirmed)'}


class UminoError(Exception):
    pass


def is_umino(data):
    return OP.identify(data).get('sha256', '')[:16] == UMINO_SHA


def looks_like_umino(W):
    """the code the rules live in is where the map says (also true of a copy edited by the kit)"""
    if not (matches(W,SHAPE) or (W[0x1DFB]==0xE51 and matches(W,HOOKED))): return False
    return all(W[LADDER + 2 * (n - 1)] == 0xE00 | n and W[LADDER + 2 * (n - 1) + 1] == 0x0DF for n in range(1, 9)) and W[0x1DDE] == 0xE09


def _target(W, a):
    lo = W[a] & 0xFF
    if lo == STAYS: return None
    n = (lo - (LADDER & 0xFF)) // 2 + 1
    if (lo - (LADDER & 0xFF)) % 2 or not 1 <= n <= 9: raise UminoError(f'the jump at {a:04X} does not go to an outcome')
    return n


def _value(W, cond):
    kind, test, addrs = cond
    if kind == 'weight': return (W[addrs[1]] & 0xF) * 10 + (W[addrs[0]] & 0xF)
    return W[addrs[0]] & 0xF


def evolution(W):
    """[{character, stage, rules: [{conditions: [{input, test, value, at}], becomes (None = stays)}]}], in test order;
    at = the address of the constant (two rules can share one: give them the same value)"""
    if not looks_like_umino(W): raise UminoError('this is not the Umino code the map describes')
    out = []
    for ch, rules in RULES.items():
        out.append(dict(character=ch, stage=STAGES[ch], rules=[dict(conditions=[dict(input=k, test=t, value=_value(W, (k, t, a)), at=a[0]) for k, t, a in r['cond']],
                                                                     becomes=_target(W, r['then'])) for r in rules]))
    return out


def evolution_problems(branches):
    """plain-English problems with edited rules, or []"""
    probs = []
    for b in branches:
        ch = b['character']
        if ch not in RULES: probs.append(f'character {ch} has no rules to edit'); continue
        if len(b['rules']) != len(RULES[ch]): probs.append(f'character {ch}: the rules cannot be added or removed, only changed'); continue
        for k, (r, spec) in enumerate(zip(b['rules'], RULES[ch])):
            if r.get('becomes') is not None and not 1 <= int(r['becomes']) <= 9: probs.append(f'character {ch}, rule {k + 1}: it can become characters 1-9 (or stay)')
            if len(r['conditions']) != len(spec['cond']): probs.append(f'character {ch}, rule {k + 1}: conditions cannot be added or removed'); continue
            for c, (kind, test, addrs) in zip(r['conditions'], spec['cond']):
                v = int(c['value'])
                if kind == 'weight' and not 0 <= v <= 99: probs.append(f'character {ch}, rule {k + 1}: the weight is 0-99')
                elif kind != 'weight' and not 0 <= v <= 15: probs.append(f'character {ch}, rule {k + 1}: {INPUTS[kind]} is compared with 0-15')
        # a constant shared by two rules must agree
        seen = {}
        for r, spec in zip(b['rules'], RULES[ch]):
            for c, (kind, test, addrs) in zip(r['conditions'], spec['cond']):
                if addrs in seen and seen[addrs] != int(c['value']): probs.append(f'character {ch}: two rules share the "{INPUTS[kind]} {test}" test; give them the same number')
                seen[addrs] = int(c['value'])
    return probs


def write_evolution(W, branches):
    """-> (W2, log); every word changed is in the log. Raises UminoError with the problems."""
    if not looks_like_umino(W): raise UminoError('this is not the Umino code the map describes')
    probs = evolution_problems(branches)
    if probs: raise UminoError('; '.join(probs))
    W2 = list(W); log = []
    def put(a, w, why):
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  {why}'); W2[a] = w
    for b in branches:
        ch = b['character']
        for k, (r, spec) in enumerate(zip(b['rules'], RULES[ch])):
            for c, (kind, test, addrs) in zip(r['conditions'], spec['cond']):
                v = int(c['value'])
                if kind == 'weight':
                    put(addrs[0], (W2[addrs[0]] & 0xFF0) | v % 10, f'character {ch} rule {k + 1}: weight ones digit')
                    put(addrs[1], (W2[addrs[1]] & 0xFF0) | v // 10, f'character {ch} rule {k + 1}: weight tens digit')
                else: put(addrs[0], (W2[addrs[0]] & 0xFF0) | v, f'character {ch} rule {k + 1}: {kind} {test}')
            t = r.get('becomes'); lo = STAYS if t is None else (LADDER & 0xFF) + 2 * (int(t) - 1)
            put(spec['then'], (W2[spec['then']] & 0xF00) | lo, f'character {ch} rule {k + 1}: becomes {t if t is not None else "(stays)"}')
    norm = lambda bs: {b['character']: [([(c['input'], c['test'], int(c['value'])) for c in r['conditions']], None if r.get('becomes') is None else int(r['becomes']))
                                         for r in b['rules']] for b in bs}
    got, want = norm(evolution(W2)), norm(branches)
    if any(got[ch] != want[ch] for ch in want): raise UminoError('the rules did not read back as written')
    return W2, log


def describe(branches):
    """the rules in words, one line each"""
    out = []
    words = {'==': 'is', '>=': 'is at least', '<': 'is below'}
    for b in branches:
        for k, r in enumerate(b['rules']):
            cond = ' and '.join(f"{INPUTS[c['input']].split(' (')[0]} {words[c['test']]} {c['value']}" for c in r['conditions']) or 'otherwise'
            out.append(f"character {b['character']}: {'if ' + cond if r['conditions'] else cond} -> {r['becomes'] if r['becomes'] is not None else 'stays'}")
    return out


# ---------------------------------------------------------------------------------------------------- characters
def clock_pokes(t, hour, minute=0):
    """pokes that set the clock to hour:minute at second t"""
    h12 = hour % 12 or 12
    return [f'{t}:010={1 if hour >= 12 else 0:X}', f'{t}:015={h12 % 10:X}', f'{t}:016={h12 // 10:X}', f'{t}:017={hour % 10:X}',
            f'{t}:018={hour // 10:X}', f'{t}:013={minute % 10:X}', f'{t}:014={minute // 10:X}']


RECORDS = range(10)       # characters with a record (the loader's table at 0x1308 has ten entries); 10-14 have none


def record(W, ch):
    """{RAM address: value}: the 16-nibble record the game copies to 0x081-0x090 for character ch, by running the
    game's own loader (0x1305, Y = 8 + ch) on the kit's CPU interpreter"""
    from .cpu6200 import Cpu
    c = Cpu(W); c.sp = 0xF0
    c.call(0x1305, x=0x081, y=8 + ch)
    return {a: c.m[a] for a in range(0x081, 0x091)}


def character_pictures(rom_path, slots=range(SLOTS), window=45):
    """{slot: [two 32 x 16 screens as rows of '#'/'.']}: each character made after the hatch, at 10:00, by setting RAM
    0x027 and (for 0-9) its record, as an evolution does; the two fullest screens of the next 45 s (the characters swim
    around and sometimes leave the screen). The game's own drawing, in the emulator."""
    from . import emu, bases
    W = bases.words(open(rom_path, 'rb').read())
    t0 = HATCH_S + 200; pokes = []; slots = list(slots)
    for i, s in enumerate(slots):
        t = t0 + window * i
        pokes.append(f'{t}:{CHAR_RAM:03X}={s:X}')
        if s in RECORDS: pokes += [f'{t}:{a:03X}={v:X}' for a, v in record(W, s).items()]
    F = emu.run(rom_path, t0 + window * len(slots) + 1, [], pokes=pokes, frames=True, boot=BOOT)['ram']
    rows = lambda f: [f[y * 32:(y + 1) * 32] for y in range(16)]
    out = {}
    for i, s in enumerate(slots):
        fr = [F[t] for t in range(t0 + window * i + 3, min(t0 + window * (i + 1), len(F)))]
        best = sorted(range(len(fr)), key=lambda k: -fr[k].count('#'))
        pick = [best[0]] + [k for k in best[1:] if fr[k] != fr[best[0]]][:1]
        out[s] = [rows(fr[k]) for k in sorted(pick)]
    return out


# ---------------------------------------------------------------------------------------------------- checking rules
def first_match(rules, care, disc, weight, m080):
    """the outcome the rules give for these inputs: (rule index, becomes) or (None, None) when none matches"""
    val = {'care': care, 'disc': disc, 'weight': weight, '0x080': m080}
    ok = {'==': lambda a, b: a == b, '>=': lambda a, b: a >= b, '<': lambda a, b: a < b}
    for k, r in enumerate(rules):
        if all(ok[c['test']](val[c['input']], int(c['value'])) for c in r['conditions']): return k, r['becomes']
    return None, None


def rule_tests(branches):
    """for every rule, inputs that reach it first: [{character, rule, care, disc, weight, m080, becomes}]; rules no
    inputs can reach (an earlier rule always matches first) are listed with reachable False"""
    import itertools
    out = []
    for b in branches:
        rules = b['rules']
        vals = lambda kind, base: sorted({v for v in base} | {int(c['value']) + d for r in rules for c in r['conditions'] if c['input'] == kind for d in (-1, 0, 1)} - {-1})
        cares, discs, m080s = vals('care', range(6)), vals('disc', range(6)), vals('0x080', range(6))
        weights = vals('weight', (5, 20, 50))
        found = {}
        for care, disc, weight, m080 in itertools.product(cares, discs, weights, m080s):
            if not (0 <= care <= 15 and 0 <= disc <= 15 and 0 <= m080 <= 15 and 0 <= weight <= 99): continue
            k, t = first_match(rules, care, disc, weight, m080)
            if k is not None and k not in found: found[k] = dict(care=care, disc=disc, weight=weight, m080=m080)
        for k, r in enumerate(rules):
            out.append(dict(character=b['character'], rule=k, becomes=r['becomes'], reachable=k in found, **found.get(k, {})))
    return out


def run_rule_tests(rom_path, tests, gap=25, hour=10, secret_hour=None):
    """run each reachable test in the emulator (one run): the clock set to hour:05 (another daytime hour if that is
    the secret's; a test's own 'hour' wins), the character set (with its record), the inputs poked, the 'adult period' flag set, the evolution
    timer zeroed; -> the tests with 'got' (the character 20 s later)"""
    if secret_hour is not None and hour == secret_hour: hour = 11 if hour != 11 else 12
    from . import emu, bases
    W = bases.words(open(rom_path, 'rb').read())
    t0 = HATCH_S + 200; pokes = []; run = [t for t in tests if t['reachable']]
    for i, t in enumerate(run):
        s = t0 + gap * i; ch = t['character']
        pokes += clock_pokes(s - 2, t.get('hour', hour), 5) + [f'{s}:{CHAR_RAM:03X}={ch:X}'] + [f'{s}:{a:03X}={v:X}' for a, v in record(W, ch).items()]
        pokes += [f'{s}:{CARE_RAM:03X}={t["care"]:X}', f'{s}:{DISC_RAM:03X}={t["disc"]:X}', f'{s}:{W1_RAM:03X}={t["weight"] % 10:X}',
                  f'{s}:{W10_RAM:03X}={t["weight"] // 10:X}', f'{s}:{M080_RAM:03X}={t["m080"]:X}', f'{s}:{F3_RAM:03X}=1',
                  f'{s + 3}:{TIMER_RAM:03X}=0', f'{s + 3}:{TIMER_RAM + 1:03X}=0']
    R = emu.run(rom_path, t0 + gap * len(run) + 1, [], pokes=pokes, boot=BOOT)['ram'] if run else []
    for i, t in enumerate(run):
        t['got'] = int(R[t0 + gap * i + 20][CHAR_RAM], 16)
        t['ok'] = t['got'] == (t['character'] if t['becomes'] is None else t['becomes'])
    return tests


# ---------------------------------------------------------------------------------------------------- names
# From Gotchi Garden's Umino care sheet (gotchi-garden.blogspot.com), matched to slots by the decoded rules and
# confirmed by the records: every character's sleep and wake hours in its record equal the sheet's (27 Dec 2026).
KEY, TITLE = 'umino', 'Tamagotchi Umino'
NAMES = {0: 'Planktontchi', 1: 'Kuragetchi', 2: 'Otototchi', 3: 'Kingyotchi', 4: 'Kujiratchi', 5: 'Kaitchi',
         6: 'Keropyontchi', 7: 'Ashigyotchi', 8: 'Taiyakitchi', 9: 'Ningyotchi'}
INPUTS['0x080'] = 'water dirt (RAM 0x080, likely)'

# ---------------------------------------------------------------------------------------------------- settings
# Each character's record (copied to RAM 0x081-0x090 when it evolves) is 8 words of code at 0x1312 + 8k, reached
# through the table at 0x1308. Fields (BCD digits, ones then tens; confirmed in the emulator unless marked):
#   word +0 (0x081/0x082): awake hours to the next evolution: copied to the timer 0x162, which counts down on each
#     hour while awake (22 -> 21 -> 20 seen for Kuragetchi); matches the care sheet's stage lengths
#   word +1 (0x083/0x084): wake hour; word +2 (0x085/0x086): sleep hour (24-hour): equal to the care sheet for all 9
#   word +4 (0x088/0x089): weight on arriving (Kuragetchi 5, seen in RAM 0x07B/0x07C)
# The other nibbles are not identified and are left alone. Slots 0 and 1 share one record (the baby's own comes from
# the hatch code), so the table lists slots 1-9.
FIELDS = (('evolve_hours', 0, 'awake hours to the next evolution', 0, 99), ('wake', 1, 'wake hour', 0, 23),
          ('sleep', 2, 'sleep hour', 0, 23), ('weight', 4, 'weight on arriving', 0, 99))


def record_at(W, slot):
    """the address of the character's 8-word record (slots 1-9)"""
    return 0x1300 | (W[0x1308 + slot] & 0xFF)


def _bcd(w):
    return ((w >> 4) & 0xF) * 10 + (w & 0xF)


def settings(W):
    """{slot: {field: value}} for slots 1-9"""
    if not looks_like_umino(W): raise UminoError('this is not the Umino code the map describes')
    out = {}
    for s in range(1, 10):
        a = record_at(W, s)
        if any((W[a + k] >> 8) != 0x9 for k in (0, 1, 2, 4)): raise UminoError(f'character {s}: the record is not the shape the map describes')
        out[s] = {f: _bcd(W[a + k]) for f, k, _, _, _ in FIELDS}
    return out


def write_settings(W, edits):
    """edits {slot: {field: value}} -> (W2, log)"""
    cur = settings(W); W2 = list(W); log = []
    lim = {f: (k, lo, hi, why) for f, k, why, lo, hi in FIELDS}
    for s, fs in edits.items():
        s = int(s)
        if s not in cur: raise UminoError(f'character {s} has no settings to edit (1-9)')
        for f, v in fs.items():
            if f not in lim: raise UminoError(f'unknown setting {f}')
            k, lo, hi, why = lim[f]; v = int(v)
            if not lo <= v <= hi: raise UminoError(f'{NAMES[s]}: the {why} is {lo}-{hi}')
            if f == 'evolve_hours' and v == 0: raise UminoError(f'{NAMES[s]}: at least 1 awake hour to the next evolution')
            a = record_at(W2, s) + k; w = 0x900 | (v // 10) << 4 | v % 10
            if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  {NAMES[s]} {why} {v}'); W2[a] = w
    return W2, log


# ---------------------------------------------------------------------------------------------------- clock secret
# One fits: "if the pet would become C at hour H (an evolution happens as an hour starts), it becomes X instead".
# The ladder's store at 0x1DDF (LD Y,#C6; LD MY,A) becomes JP F9; the hook, in spare words of the same page
# (0x1DF9-0x1DFF, 7) and of bank 1 (0x11F5-0x11FF, 11), compares A (the next character) with C and the 24-hour clock
# (RAM 0x017 ones, 0x018 tens) with H, sets A = X on a match, then stores as before (LD Y,#C6 at 0x1DFE, back to
# 0x1DE0). It stays in bank 1, like the code it replaces. X is 1-9: 10-14 have no record. Only evolutions through the
# rules (not the baby -> Kuragetchi step) pass here.
SECRET_STORE = 0x1DDF
SECRET_RUNS = ((0x1DF9, 7), (0x11F5, 11))


def _secret_words(c, h, x, W):
    near = [0xDC0 | c,             # 1DF9 CP A,#c
            0x7FE,                 # 1DFA JP NZ,FE -> 1DFE (no secret)
            0xE51,                 # 1DFB PSET 11
            0x0F5,                 # 1DFC JP F5 -> 11F5
            0xFFF,                 # 1DFD (spare)
            W[SECRET_STORE] if clock_secret(W) is None else W[0x1DFE],
            0x0E0]                 # 1DFF JP E0 -> 1DE0 (LD MY,A)
    far = [0x817,                  # 11F5 LD Y,#17   (hour, ones)
           0xDF0 | h % 10,         # 11F6 CP MY,#ones
           0xE5D, 0x7FE,           # 11F7 PSET 1D; JP NZ,FE
           0xEF0,                  # 11F9 INC Y      (hour, tens)
           0xDF0 | h // 10,        # 11FA CP MY,#tens
           0xE5D, 0x7FE,           # 11FB PSET 1D; JP NZ,FE
           0xE00 | x,              # 11FD LD A,#x
           0xE5D, 0x0FE]           # 11FE PSET 1D; JP FE -> 1DFE (store)
    return near, far


def clock_secret(W):
    """dict(becomes, hour, instead) if this ROM has the secret, else None"""
    if W[SECRET_STORE] != 0x0F9 or W[0x1DFB] != 0xE51: return None
    return dict(becomes=W[0x1DF9] & 0xF, hour=(W[0x11FA] & 0xF) * 10 + (W[0x11F6] & 0xF), instead=W[0x11FD] & 0xF)


def write_clock_secret(W, becomes, hour, instead):
    becomes, hour, instead = int(becomes), int(hour), int(instead)
    if not looks_like_umino(W): raise UminoError('this is not the Umino code the map describes')
    if not 2 <= becomes <= 9: raise UminoError('the secret works on evolutions through the rules: characters 2-9')
    if not 1 <= instead <= 9: raise UminoError('the secret character is 1-9 (10-14 have no record)')
    if not 0 <= hour <= 23: raise UminoError('the hour is 0-23')
    if becomes == instead: raise UminoError('the secret character is the one it would become anyway')
    if clock_secret(W) is None:
        if fingerprint((W[SECRET_STORE], W[SECRET_STORE + 1])) != '632bd85223a276e372813e3b7b7844e25b1c0d755f58ecb611bc7338f1f6c353': raise UminoError('the store at 0x1DDF is not the original: no room for the secret')
        for a, n in SECRET_RUNS:
            if any(W[a + k] != 0xFFF for k in range(n)): raise UminoError(f'the spare words at {a:04X} are in use')
    near, far = _secret_words(becomes, hour, instead, W)
    W2 = list(W); log = []
    for a, ws in ((SECRET_STORE, [0x0F9]), (SECRET_RUNS[0][0], near), (SECRET_RUNS[1][0], far)):
        for k, w in enumerate(ws):
            if W2[a + k] != w: log.append(f'word {a + k:04X} byte {2 * (a + k):04X}: {W2[a + k]:03X} -> {w:03X}  clock secret'); W2[a + k] = w
    if clock_secret(W2) != dict(becomes=becomes, hour=hour, instead=instead): raise UminoError('the secret did not read back as written')
    return W2, log


def secret_test(rom_path, branches, secret):
    """the clock secret played out: a pet reaching secret['becomes'] through a rule, once at the secret hour (expect
    'instead') and once an hour later (expect 'becomes'). -> dict(ok, at, other, character, rule) or None when no rule
    leads to that character"""
    t = next((x for x in rule_tests(branches) if x['reachable'] and x['becomes'] == int(secret['becomes'])), None)
    if not t: return None
    h = int(secret['hour'])
    a, b = (x['got'] for x in run_rule_tests(rom_path, [dict(t, hour=h), dict(t, hour=(h + 1) % 24)]))
    return dict(ok=a == int(secret['instead']) and b == int(secret['becomes']), at=a, other=b, character=t['character'], rule=t['rule'])


# ---------------------------------------------------------------------------------------------------- text
# Glyph k (0-13) is drawn from 0x147C + 8k (8 LBPX/RETD columns, bit 0 at the top) through the JPBA at 0x147B; glyph
# 14 (0x14EC) is 16 columns wide and overlaps where 15 would be, so the labels have 14 glyphs between them. A label
# is code: LD X,#E8; LBPX words holding one glyph number per nibble (low nibble first); LD A,#length; the screen
# position; a draw call (CALZ 0xFA). 0x15ED draws the RAM copy glyph by glyph (0x1DED). Found by touring the menus in
# the emulator and matching the screens' cells to the glyph columns (27 Dec 2026). A cell is (word address x 2 +
# nibble). Shorter words draw fewer cells (the length is lowered); longer ones can use the nibbles the LBPX words have.
GLYPH0, GLYPHS = 0x147C, 14
TEXT = [('Food: meal', 0x0458, 2, 0x045A), ('Food: snack', 0x045F, 2, 0x0461), ('Status: water', 0x0548, 2, 0x054A),
        ('Status: hunger', 0x0561, 2, 0x0563), ('Status: happy', 0x057A, 2, 0x057C), ('Status: discipline', 0x0593, 2, 0x0595),
        ('Lights: on', 0x0723, 1, 0x0724), ('Lights: off', 0x0729, 1, 0x072A)]
# Units the game's code draws as pictures, not glyph cells: a run of LBPX words (one 8-dot column each, bit 0 at the top),
# rewritten in place at the same width. The age unit 才 (years) is drawn by 0x146B on the age / weight page (seen on the
# menu tour); a second copy at 0x12F4 (8 columns, ending in RETD) is the pet's age on its memorial (0x070 bit 0 set; a
# press or two on the scene without it).
UNITS = [('Status: age unit', 0x146B, 8), ('Memorial: age unit', 0x12F4, 8)]
ENGLISH = {'Status: age unit': 'YR', 'Memorial: age unit': 'YR', 'Food: meal': 'FOOD', 'Food: snack': 'CAKE', 'Status: water': 'TANK', 'Status: hunger': 'FOOD', 'Status: happy': 'HAPPY',
           'Status: discipline': 'RULE', 'Lights: on': 'ON', 'Lights: off': 'OFF'}


def glyph_cols(W, k): return [W[GLYPH0 + 8 * k + i] & 0xFF for i in range(8)]


def unit_cols(W, a, n):
    if not all(W[a + i] >> 8 in (9, 1) for i in range(n)): raise UminoError(f'the unit at {a:04X} is not the shape the map describes')
    return [W[a + i] & 0xFF for i in range(n)]


def _unit_word(W, name, word):
    """8 columns for a typed unit, centred, in the kit's font (rows 2-6)"""
    from . import pettext as PT
    _, a, n = next(u for u in UNITS if u[0] == name)
    try: PT.letters_ok(word); cols = PT.word_cols(word)
    except PT.TextError as e: raise UminoError(f'{name}: {e}')
    if len(cols) > n: raise UminoError(f'{name}: "{word}" is {len(cols)} columns wide; the unit has {n}')
    left = (n - len(cols) + 1) // 2
    return [0] * left + cols + [0] * (n - len(cols) - left)


def _strings(W):
    out = []
    for name, a, n, la in TEXT:
        if not all(W[a + i] >> 8 == 9 for i in range(n)) or (W[la] & 0xFF0) != 0xE00 or W[a - 1] != 0xBE8: raise UminoError(f'{name}: the label code is not the shape the map describes')
        length = W[la] & 0xF
        cells = [(2 * (a + i // 2) + i % 2, (W[a + i // 2] >> 4 * (i % 2)) & 0xF) for i in range(2 * n)]
        out.append(dict(name=name, length=length, cells=cells, len_at=la))
    return out


def text(W):
    """{glyphs: [{glyph, cols}], labels: [{name, length, glyphs}]}"""
    if not looks_like_umino(W): raise UminoError('this is not the Umino code the map describes')
    return dict(glyphs=[dict(glyph=k, cols=glyph_cols(W, k)) for k in range(GLYPHS)],
                labels=[dict(name=s['name'], length=s['length'], glyphs=[g for _, g in s['cells'][:s['length']]]) for s in _strings(W)],
                units=[dict(name=n, at=a, cols=unit_cols(W, a, k)) for n, a, k in UNITS])


def translate(W, texts):
    """{label: word} -> dict(cells={cell: glyph}, lengths={name: n}, glyphs={glyph: cols}, notes)"""
    from . import pettext as PT
    ss = {s['name']: s for s in _strings(W)}; un = {u[0] for u in UNITS}
    units = {n: _unit_word(W, n, w) for n, w in texts.items() if n in un and w}
    texts = {n: w for n, w in texts.items() if n not in un}
    for n in texts:
        if n not in ss: raise UminoError(f'no label "{n}"')
    labels = [dict(name=s['name'], cells=[(c, g) for c, g in s['cells']], widths=[8] * len(s['cells']), align='left') for s in ss.values()]
    uses = {}
    for s in ss.values():
        for c, g in s['cells'][:s['length']]: uses.setdefault(g, set()).add(c)
    uses.setdefault(14, set()).add(-1)                    # the 16-column glyph of another screen
    for s in ss.values():                                 # nibbles past a label's length are not drawn: free to retype
        for c, g in s['cells'][s['length']:]: pass
    try: cells, glyphs, notes = PT.plan(labels, texts, lambda g: glyph_cols(W, g) if g < GLYPHS else [0] * 8, uses, [])
    except PT.TextError as e: raise UminoError(str(e))
    lengths = {}
    for n in texts:
        s = ss[n]; drawn = [cells.get(c, g) for c, g in s['cells']]
        k = len(drawn)
        while k and drawn[k - 1] == 0xFF: k -= 1
        if 0xFF in drawn[:k]: raise UminoError(f'{n}: a blank cell inside the word (the Umino has no blank glyph)')
        lengths[n] = k
        for i, (c, g) in enumerate(s['cells']):
            if i >= k and cells.get(c) == 0xFF: cells[c] = g if g < GLYPHS else 0      # past the end: left as it was
    return dict(cells=cells, lengths=lengths, glyphs=glyphs, notes=notes, units=units)


def write_text(W, cells=None, lengths=None, glyphs=None, units=None):
    """cells {cell (word x 2 + nibble): glyph 0-13}, lengths {label: cells drawn}, glyphs {glyph: 8 columns},
    units {unit name: columns (its width)}"""
    ss = {s['name']: s for s in _strings(W)}; W2 = list(W); log = []; known = {c for s in ss.values() for c, _ in s['cells']}
    def put(a, w, why):
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  {why}'); W2[a] = w
    for c, g in (cells or {}).items():
        c, g = int(c), int(g)
        if c not in known: raise UminoError(f'cell {c} is not a label cell')
        if not 0 <= g < GLYPHS: raise UminoError(f'glyph {g} does not exist (0-{GLYPHS - 1})')
        a, nb = c // 2, c % 2
        put(a, (W2[a] & ~(0xF << 4 * nb)) | g << 4 * nb, f'label cell -> glyph {g}')
    for n, k in (lengths or {}).items():
        s = ss[n]; k = int(k)
        if not 1 <= k <= len(s['cells']): raise UminoError(f'{n}: 1-{len(s["cells"])} cells')
        put(s['len_at'], (W2[s['len_at']] & 0xFF0) | k, f'{n}: {k} cells')
    for g, cols in (glyphs or {}).items():
        g = int(g)
        if not 0 <= g < GLYPHS or len(cols) != 8: raise UminoError(f'glyph {g}: 8 columns, glyphs 0-{GLYPHS - 1}')
        for i, v in enumerate(cols): put(GLYPH0 + 8 * g + i, (W2[GLYPH0 + 8 * g + i] & 0xF00) | (int(v) & 0xFF), f'glyph {g}')
    for n, cols in (units or {}).items():
        u = next((u for u in UNITS if u[0] == n), None)
        if not u: raise UminoError(f'no unit "{n}"')
        _, a, k = u; unit_cols(W2, a, k)
        if len(cols) != k or not all(0 <= int(v) <= 0xFF for v in cols): raise UminoError(f'{n}: {k} columns of 8 dots')
        for i, v in enumerate(cols): put(a + i, (W2[a + i] & 0xF00) | int(v), f'{n}')
    return W2, log


def _tour_presses(status_pages=3):
    """every menu icon in turn (middle press through its screens, right twice to leave); status_pages for menu 2"""
    t = HATCH_S + 300; pr = []
    for k in range(0, 9):
        for i in range(k): pr.append(f'{t:.1f}:L:0.1'); t += 1.0
        pr.append(f'{t:.1f}:M:0.1'); t += 3
        for j in range(status_pages if k == 2 else 3): pr.append(f'{t:.1f}:M:0.1'); t += 3
        pr.append(f'{t:.1f}:R:0.1'); t += 2; pr.append(f'{t:.1f}:R:0.1'); t += 3
    return pr, t


def text_check(rom_path, names=None):
    """{label: seen}: each label's dots, as its cells, length and glyphs now draw them, found on a screen of the tour"""
    from . import emu, bases as B
    W = B.words(open(rom_path, 'rb').read()); bands = set()
    for pages in (3, 6):                                  # three pages reach food and lights; six, every status page
        pr, t = _tour_presses(pages)
        F = emu.run(rom_path, int(t) + 3, pr, frames=True, boot=BOOT)['ram'][HATCH_S + 300:]
        bands |= {tuple(sum(1 << r for r in range(8) if f[(y0 + r) * 32 + x] == '#') for x in range(32)) for f in F for y0 in (0, 8)}
    out = {}
    if names is None or UNITS[1][0] in names:             # the memorial: a child, gone, and a press on its scene
        t = HATCH_S + 200; pk = [f'{t - 2}:162=0', f'{t - 2}:163=9', f'{t}:{CHAR_RAM:03X}=1'] + [f'{t}:{a:03X}={v:X}' for a, v in record(W, 1).items()] + [f'{t + 2}:070=1']
        F = emu.run(rom_path, t + 45, [f'{t + 1}:L', f'{t + 25}:R:0.3', f'{t + 32}:R:0.3'], pokes=pk, frames=True, boot=BOOT)['ram'][t + 25:]
        grave = {tuple(sum(1 << r for r in range(8) if f[(y0 + r) * 32 + x] == '#') for x in range(32)) for f in F for y0 in (0, 8)}
    for n, a, k in UNITS:
        if names is not None and n not in names: continue
        cols = unit_cols(W, a, k)
        while cols and not cols[-1]: cols.pop()
        while cols and not cols[0]: cols.pop(0)
        out[n] = any(any(b[x:x + len(cols)] == tuple(cols) for x in range(33 - len(cols))) for b in (bands if n == UNITS[0][0] else grave))
    for s in _strings(W):
        if names is not None and s['name'] not in names: continue
        cols = [c for _, g in s['cells'][:s['length']] for c in glyph_cols(W, g)]
        while cols and not cols[-1]: cols.pop()
        while cols and not cols[0]: cols.pop(0)
        out[s['name']] = any(any(b[x:x + len(cols)] == tuple(cols) for x in range(33 - len(cols))) for b in bands)
    return out


# Sound (docs/UMINO_MAP.md, "Sound"): tamakit/petsound.py step_*. Jingle k's length codes are written by the data
# routine at table index 0x04 + k (into RAM 0x184-), its pitches by the one at 0x14 + k (RAM 0x1B4-), through the JPBA
# at 0x1103. Length code n lasts LENS[n] kit ticks (measured in the emulator, 28 Dec 2026). Checked by pointing the
# power-on sound (jingle 1) at each jingle.
SOUND = dict(table=0x1100, len_idx=0x04, pitch_idx=0x14, len_ram=0x184, pitch_ram=0x1B4, count=16,
             lens=[2, 3, 4, 5, 7, 10, 11, 13, 14, 17, 23, 28, 33, 49, 81], hook=1, test_t=0.2,
             by_click={3: 450},   # silent when started at power-on: checked as the key click of a press at 450 s, where it repeats
             names={0: 'key click', 1: 'power on', 3: 'jingle 3 (repeats)'})

from .sites import matches, fingerprint
