from . import Module

HATCH = 0x0FF9          # LDX 0x5D; LBPX 0x11 (character 1, state 1) at hatching, the same on all seven bases
EGG_VAR = 0x00A         # the egg chosen, kept as 0, 2, 4, 6 (the same nibble and values two_eggs uses for A and B)
LETTERS = 'ABCD'


class Eggs(Module):
    title = 'Eggs to choose from (2-4), each hatching its own baby'
    description = ('At power-on and after a death an egg screen shows the egg, its number and arrows: A goes to the next '
                   'egg, B picks it (A is ignored while C is held: the A+C restart after a death). The choice is kept in M0A (0, 2, 4, 6: egg A, B, C, D), which secrets read with the '
                   'condition {"type": "egg", "value": "C"}. At hatching (0x0FF9, where the game sets character 1) the '
                   'pet becomes the baby of the chosen egg, any character 1-15, on the branch of the evolution table it has '
                   'there (or "branch"), so it grows up as that character does. The egg screen replaces the wait for B '
                   'on the power-on clock screen (0x0984) and the wait for a key after a death (0x0222), as two_eggs does.')
    ram_first = ((0x00A, 'egg chosen (0, 2, 4, 6 = A-D)'),)
    families = ('P1', 'P2')
    params = {'eggs': []}
    exports = ('EggPick', 'EggHatch')

    def plan(self, b, p):
        eggs = p.get('eggs') or []
        if not 2 <= len(eggs) <= 4: raise ValueError('eggs: give 2 to 4 eggs, each {"baby": character}')
        used = [m['use'] for m in b.c.p['modules']]
        if 'two_eggs' in used or 'p2_two_eggs' in used:
            raise ValueError('eggs: the two-edition egg modules (two_eggs, p2_two_eggs) already have an egg screen; use one or the other')
        babies, branches = [], []
        evo = next((m['params']['evolution'] for m in b.c.p['modules'] if m['use'] == 'tables' and 'evolution' in (m.get('params') or {})), None)
        if evo is None:
            from .. import tables as T
            evo = T.CODECS['evolution'].decode(b.input('base'))
        first = {}
        for br in evo['branches']:
            for e in br.get('entries') or []: first.setdefault(e['character'], e['next_branch'])
        roster = next((m.get('params', {}).get('characters', {}) for m in b.c.p['modules'] if m['use'] == 'roster'), {})
        for i, e in enumerate(eggs):
            c = e.get('baby', 1)
            if not isinstance(c, int) or not 1 <= c <= 15: raise ValueError(f'eggs: egg {LETTERS[i]}: "baby" is a character 1-15 (1 = the stock baby)')
            if c >= 12 and f'{c:X}' not in roster:
                raise ValueError(f'eggs: egg {LETTERS[i]} needs character {c:X} defined in roster')
            bn = e.get('branch', 0 if c == 1 else first.get(c, 15))
            if not isinstance(bn, int) or not 0 <= bn <= 15: raise ValueError(f'eggs: egg {LETTERS[i]}: "branch" is 0-15 (15: it does not evolve again)')
            babies.append(c); branches.append(bn)
        n = len(eggs)
        b.ram(EGG_VAR, 'egg chosen (0, 2, 4, 6 = A-D)')
        b.shared['eggs'] = {'count': n, 'babies': babies, 'branches': branches, 'names': [e.get('name') or f'Egg {LETTERS[i]}' for i, e in enumerate(eggs)]}
        # the egg screen: egg, arrows, the egg's number; A = next egg (with a beep), B = this one
        glyph = lambda x, a, bb: [('LDX', x), ('LDI', 'A', a), ('LDI', 'B', bb), ('CALL', 'EggGl')]
        b.block('EggGl', [('label', 'EggGl'), ('PUSH', 'A'), ('CALZ', 0xF5), ('POP', 'A'), ('PSET', 0x07), ('JP', 0xA5)], bank=0)
        # the egg itself: the egg's own scene if the scenes module has egg backgrounds (ScnEgg picks it from M0A), else the stock egg
        from .scenes import egg_draw
        draw = egg_draw(b.c.p)
        b.block('EggPick', [('label', 'EggPick'), ('CALZ', 0x40), ('CALL', draw)] + glyph(0x84, 6, 2) + glyph(0xAC, 7, 2) +
                [('LDM', 'A', EGG_VAR), ('RCF',), ('RRC', 'A'), ('ADDI', 'A', 1), ('LDX', 0x34), ('LDI', 'B', 0), ('CALL', 'EggGl'),
                 ('CALZ', 0x54), ('CALZ', 0x21), ('FAN', 'B', 1), ('JPNZ', 'EggPick'), ('FAN', 'B', 4), ('JPZ', 'ep1'), ('CALZ', 0xBB),
                 ('LDM', 'A', EGG_VAR), ('ADDI', 'A', 2), ('CPI', 'A', 2 * n), ('JPNZ', 'ep0'), ('LDI', 'A', 0),
                 ('label', 'ep0'), ('STM', EGG_VAR, 'A'), ('JP', 'EggPick'),
                 ('label', 'ep1'), ('FAN', 'B', 2), ('JPZ', 'EggPick'), ('RET',)], bank=0)
        call = lambda L: [0xE40 | L['EggPick'] >> 8, 0x400 | L['EggPick'] & 0xFF]
        b.write_later(0x0984, 2, call, 'power-on clock screen: the egg screen', expect=_Hook(2, "b3c969d5f440cbd5d55307f73583861d0050d83fab6aaa7477e09295966c6430"))
        b.write(0x0986, [0xE45, 0x053], 'power-on clock screen: then on as after B (PSET 05; JP 0553)', expect=_Hook(2, "c86c805e37a2f11fc8e5db7b21c32398c8ec92c13f774f839b780f5dc09c607d"))
        b.write_later(0x0222, 2, call, 'after a death: the egg screen', expect=_Hook(2, "624e289a99d89a21afd1dc2bdd2fecda15b3be9bbe84ce1ac98c8af8661d7370"))
        b.write(0x0224, [0xFFF], 'after a death: (the key wait is the egg screen now)', expect=_Hook(1, "10cf6e091057291d955484dbe5de65d2070299e28784ae956015fee9b5510d5c"))
        # hatching: the baby of the chosen egg (its branch of the evolution table, the character, then state 1), then on as the game does (PSET 04; CALL 65 ...)
        prog = [('label', 'EggHatch'), ('LDM', 'A', EGG_VAR)]
        for i, c in enumerate(babies[1:], 1): prog += [('CPI', 'A', 2 * i), ('JPZ', f'eh{i}')]
        prog += [('LDI', 'B', babies[0]), ('LDI', 'A', branches[0]), ('JP', 'ehs')]
        for i, c in enumerate(babies[1:], 1): prog += [('label', f'eh{i}'), ('LDI', 'B', c), ('LDI', 'A', branches[i]), ('JP', 'ehs')]
        prog += [('label', 'ehs'), ('LDX', 0x50), ('LD', 'MX', 'A'), ('LDX', 0x5D), ('LD', 'MX', 'B'), ('INCX',), ('LDI', 'MX', 1), ('PSET', 0x0F), ('JP', 0xFB)]
        b.block('EggHatch', prog, bank=0)
        b.write_later(HATCH, 2, lambda L: [0xE40 | L['EggHatch'] >> 8, L['EggHatch'] & 0xFF], 'hatching: the baby of the chosen egg', expect=_Hook(2, "aad403f780e3f8873c03a36228d6dd3bbadd0e3246bbaa3605ffba00afb5d91f"))
        b.note(f'eggs: {n} eggs, babies {babies} on branches {branches}; egg chosen in M0A')

from ..compiler import Sealed as _Hook
