# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module

# the rare meal's default pictures: whole, then three bites (8 x 8, top row first), drawn where the meal's are
RARE_FOOD = [
    ['...##...', '....#...', '.######.', '########', '##.#####', '########', '.######.', '..####..'],
    ['...##...', '....#...', '.####...', '#####...', '##.###..', '########', '.######.', '..####..'],
    ['........', '........', '........', '####....', '##.##...', '#####...', '.####...', '..###...'],
    ['........', '........', '........', '........', '........', '##......', '.##.....', '..#.....'],
]
STOCK_ENTRY = [0xFA0, 0xFB1, 0xE56, 0xFE8]      # LDM A,0; LDM B,1; PSET 0x16; JPBA: graphics page index 6 (ids 00-1F)


def glyph_words(pic):
    if len(pic) != 8 or any(len(r) != 8 or set(r) - set('.#') for r in pic): raise ValueError('secrets: a rare meal picture is 8 rows of 8 . or #')
    cols = [sum(1 << y for y in range(8) if pic[y][x] == '#') for x in range(8)]
    return [0x900 | c for c in cols[:7]] + [0x100 | cols[7]]


class Secrets(Module):
    title = 'Secret characters (conditions, rare meal, generations)'
    description = ('Secret characters from plain conditions: what the pet grows out of, when (its normal evolution, or a '
                   'set time alive) and conditions that must all hold: care or discipline mistakes, meals, snacks, nights '
                   'with the lights left on (this stage, earlier stages or the whole life), evolving by day or by night, '
                   'the hour, weight, age, times sick, a rare meal that appears once on a hunger call, and memory across '
                   'generations. Built on the rules module (put it before rules and roster). params: {"secrets": [...], '
                   '"rare_meal": {...}}; see docs/SECRETS.md.')
    families = ('P1', 'P2')
    requires = ('rules',)
    params = {'secrets': [], 'rare_meal': None}

    def plan(self, b, p):
        from .. import secret_engine as SE
        mods = [e['use'] for e in b.c.p['modules']]
        if mods.index('rules') < mods.index(self.id): raise ValueError('secrets: put it before the rules module (it adds rules there)')
        roster = next((e.get('params', {}).get('characters', {}) for e in b.c.p['modules'] if e['use'] == 'roster'), {})
        chars = set(range(1, 12)) | {int(k, 16) for k in roster}
        try:
            p = _dates(b, p)                 # special days / dates: RAM conditions on the calendar module's nibbles
            for w in SE.check(p, chars): b.note('warning: ' + w)
            V, R = SE.compile_design(p)
        except SE.DesignError as e: raise ValueError(f'secrets: {e}') from None
        if SE._CODES: self.key_codes(b, list(SE._CODES), V)
        X = b.shared.setdefault('rules_extra', {'vars': {}, 'rules': []})
        clash = set(V) & set(X['vars'])
        if clash: raise ValueError(f'secrets: variable {sorted(clash)[0]} is also made by another module')
        X['vars'].update(V); X['rules'].extend(R)
        for s in p.get('secrets') or []: b.note(SE.describe(s, [str(i) for i in range(14)]))
        if p.get('rare_meal'): self.rare_pictures(b, p['rare_meal'])

    def key_codes(self, b, codes, V):
        """Button codes are matched where the game latches a new press: in the timer interrupt, which ORs the keys that
        went down since its last run into M27 (P1 0x018E, P2 0x1447, found by the hash of its 6 words). Each press is
        seen there once and in order, also while the egg is busy for about 2 s after a B press (no key reads then; the
        latch would merge two presses of one key, and the order of two keys). The interrupt code moves into a small
        routine in the same bank (calls do not keep the bank) that then advances each code's position, and sets the
        code's "done" nibble when the last press matches; the rules turn done into the condition (egg or not)."""
        from ..compiler import Sealed
        from .. import secret_engine as SE
        from .rules import spare_ram
        site = Sealed(6, '51897380144ae982')                # LDX 26; LD A,MX; LDPX MX,B; XOR A,B; AND A,B; OR MX,A
        at = [a for a in range(0, min(len(b.out), 0x1800) - 6) if site.of(b.out[a:a + 6])]
        if len(at) != 1: raise ValueError('secrets: button codes need the key latch in the timer interrupt, which this ROM does not have where the kit knows it')
        a = at[0] + 4                                       # AND A,B; OR MX,A: replaced by PSET; CALL to the routine
        bank = 1 if a >= 0x1000 else 0
        fixed = {int(x, 16) if isinstance(x, str) else x for v in V.values() if isinstance(v, dict) for x in v['at']}
        free = [x for x in spare_ram(b.c.layout) if x < 0x100 and x not in b.c.ledger.ram and x not in fixed]
        if len(free) < 2 * len(codes): raise ValueError('secrets: not enough spare RAM in page 0 for the button codes')
        mask = {k: 1 << bit for k, bit in SE.KEYBIT.items()}
        prog = [('label', 'KeyCodes'), ('AND', 'A', 'B'), ('OR', 'MX', 'A'), ('CPI', 'A', 0), ('JPZ', 'kcRet'),
                ('PUSH', 'B'), ('PUSHXP',), ('PUSH', 'A'), ('LDI', 'A', 0), ('LDXP', 'A'), ('POP', 'A')]
        for i, (code, when) in enumerate(codes):
            pos, done = free[-2 - 2 * i], free[-1 - 2 * i]
            V[f'code{i}_pos'] = {'at': [f'0x{pos:03X}']}; V[f'code{i}_done'] = {'at': [f'0x{done:03X}']}
            n, m = len(code), [mask[k] for k in code]
            prog += [('LDX', pos & 0xFF)]
            for q in range(n):
                prog += [('label', f'kc{i}p{q}'), ('CPI', 'MX', q), ('JPNZ', f'kc{i}p{q + 1}'), ('CPI', 'A', m[q]), ('JPZ', f'kc{i}adv'), ('JP', f'kc{i}bad')]
            prog += [('label', f'kc{i}p{n}'), ('LDI', 'MX', 0), ('JP', f'kc{i}bad'),
                     ('label', f'kc{i}adv'), ('ADDI', 'MX', 1), ('CPI', 'MX', n), ('JPNZ', f'kc{i}next'), ('LDI', 'MX', 0),
                     ('LDX', done & 0xFF), ('LDI', 'MX', 1), ('JP', f'kc{i}next'),
                     ('label', f'kc{i}bad'), ('CPI', 'A', m[0]), ('JPZ', f'kc{i}one'), ('LDI', 'MX', 0), ('JP', f'kc{i}next'),
                     ('label', f'kc{i}one'), ('LDI', 'MX', 1), ('label', f'kc{i}next')]
        prog += [('POPXP',), ('POP', 'B'), ('label', 'kcRet'), ('RET',)]
        b.block('KeyCodes', prog, bank=bank)
        b.write_later(a, 2, lambda L: [0xE40 | L['KeyCodes'] >> 8 & 0x1F, 0x400 | L['KeyCodes'] & 0xFF], 'key latch (timer interrupt): button codes',
                      expect=b.out[a:a + 2])
        b.note(f'button codes {", ".join(c for c, _ in codes)}: matched in the timer interrupt at 0x{a:04X} (bank {bank})')

    def rare_pictures(self, b, rm):
        if any(m in [e['use'] for e in b.c.p['modules']] for m in ('two_eggs', 'p2_two_eggs')):
            raise ValueError('secrets: the rare meal is not built for two-egg ROMs yet (each egg draws its own graphics)')
        if b.read(0x1018, 4) != STOCK_ENTRY: raise ValueError('secrets: the graphics fetch entry 0x1018 was changed by another module; the rare meal cannot show its pictures')
        words = [w for pic in (rm.get('pictures') or RARE_FOOD) for w in glyph_words(pic)]
        if len(words) != 32: raise ValueError('secrets: the rare meal takes 4 pictures (whole, then three bites)')
        st = b.c.ledger.state
        page = next((pg for pg in range(0x1F, 0x0F, -1) if pg != 0x16 and (pg << 8 | 0x9F) < len(st) and all(st[pg << 8 | 0x80 | i] == 'free' for i in range(32))), None)
        if page is None: raise ValueError('secrets: no bank-1 page has words 0x80-0x9F free for the rare meal pictures (16 KB target needed)')
        b.write(page << 8 | 0x80, words, 'rare meal pictures (in place of graphics 10-13 while it is eaten)', kind='data')
        S = 'RareFetch'
        prog = [('label', S), ('LDM', 'A', 0xF), ('CPI', 'A', 1), ('JPNZ', 'rfN'), ('LDM', 'B', 1), ('CPI', 'B', 8), ('JPZ', 'rfR'),
                ('CPI', 'B', 9), ('JPZ', 'rfR'),
                ('label', 'rfN'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', 0x16), ('JPBA',),
                ('label', 'rfR'), ('LDM', 'A', 0), ('LDM', 'B', 1), ('PSET', page), ('JPBA',)]
        b.block(S, prog, within=(0x1000, 0x1FFF))
        b.write_later(0x1018, 2, lambda L: [0xE40 | L[S] >> 8 & 0x1F, 0x000 | L[S] & 0xFF], 'graphics page 6 -> the rare meal check', expect=STOCK_ENTRY[:2])
        b.note(f'rare meal pictures at 0x{page:02X}80; graphics fetch entry 0x1018 checks RAM 0x00F')


def _dates(b, p):
    """'special_day' {"name"} and 'date' {"month", "day"} conditions read the calendar (it must come before secrets)"""
    import copy
    uses = [c for s in p.get('secrets') or [] for c in s.get('conditions') or [] if c.get('type') in ('special_day', 'date', 'meter')]
    if not uses: return p
    cal = b.shared.get('calendar')
    meters = b.shared.get('meters') or {}
    if any(c['type'] == 'meter' for c in uses) and not meters: raise ValueError('secrets: "meter" conditions need the care_meters module before secrets')
    if not cal and any(c['type'] != 'meter' for c in uses): raise ValueError('secrets: "special_day" and "date" conditions need the calendar module before secrets')
    p = copy.deepcopy(p)
    for s in p.get('secrets') or []:
        out = []
        for c in s.get('conditions') or []:
            if c.get('type') == 'special_day':
                if c.get('name') not in cal['events']: raise ValueError(f'secrets: no special day {c.get("name")!r} in the calendar ({", ".join(cal["events"]) or "none"})')
                out.append({'type': 'ram', 'ram': f'0x{cal["event"]:03X}', 'op': '==', 'value': cal['events'].index(c['name']) + 1})
            elif c.get('type') == 'meter':
                if c.get('name') not in meters: raise ValueError(f'secrets: no meter {c.get("name")!r} ({", ".join(meters) or "none"})')
                out.append({'type': 'ram', 'ram': f'0x{meters[c["name"]]:03X}', 'op': c.get('op', '>='), 'value': c.get('value', 0), 'text': f'{c["name"]} {c.get("op", ">=")} {c.get("value", 0)}'})
            elif c.get('type') == 'date':
                m, d = c.get('month'), c.get('day')
                if not (isinstance(m, int) and 1 <= m <= 12 and isinstance(d, int) and 1 <= d <= 31): raise ValueError('secrets: a date is a month 1-12 and a day 1-31')
                out += [{'type': 'ram', 'ram': f'0x{cal["month"]:03X}', 'op': '==', 'value': m},
                        {'type': 'ram', 'ram': f'0x{cal["day_t"]:03X}', 'op': '==', 'value': d // 10},
                        {'type': 'ram', 'ram': f'0x{cal["day_o"]:03X}', 'op': '==', 'value': d % 10}]
            else: out.append(c)
        s['conditions'] = out
    return p
