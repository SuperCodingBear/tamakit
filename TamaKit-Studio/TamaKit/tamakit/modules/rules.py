import json, os
from . import Module

# Save all general registers using the ISA register order. Derive the
# inverse at the same time, so every new register also has a restore.
def context_ops(action, registers):
    return [(action,r) if len(r)==1 else (action+r,) for r in registers]


_registers = ['A','B'] + [r+part for r in ('X','Y') for part in ('P','H','L')]
PUSH = context_ops('PUSH',_registers)
POP = context_ops('POP',reversed(_registers))


def spare_ram(base_id):
    d = json.load(open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'spare_ram.json')))[base_id]
    return [a for lo, hi in d for a in range(int(lo, 16), int(hi, 16) + 1)]


class Rules(Module):
    title = 'Rules (hooks + rule data)'
    description = ('Runs rules at hook points of the stock game. params: {"vars": {"name": nibbles}, "rules": [{"name": ..., '
                   '"when": hook, "if": [conditions], "then": [actions], "stop": false}]}. Hooks: tick, event, evolved, '
                   'fed_meal, fed_snack (see docs/RULES.md). Rules are compiled to bank-1 code; each hook used costs 7 '
                   'bank-0 words and about 20 bank-1 words plus its rules (so far this needs the emulator16 target).')
    params = {'vars': {}, 'rules': []}
    amends = ('guess_p1',)          # game_played: the end of P1 GUESS copied to P2 (0x0BC2)

    def plan(self, b, p):
        from .. import rules as RU
        # variables in spare RAM (not claimed by other modules)
        free = [a for a in spare_ram(b.layout) if a not in b.c.ledger.ram]
        vars_ = {}
        extra = b.shared.get('rules_extra', {'vars': {}, 'rules': []})      # rules other modules (secret_path) add
        p = dict(p, vars=dict(p['vars'], **extra['vars']), rules=list(p['rules']) + extra['rules'])
        for name, n in sorted(p['vars'].items(), key=lambda kv: not isinstance(kv[1], dict)):   # fixed places first
            if isinstance(n, dict):                                    # a variable at a fixed place: {"at": ["0x00F", ...]}
                run = [int(x, 16) if isinstance(x, str) else x for x in n['at']]
                # a module that set the variable up (calendar, scenes) claims it first under the same name, so nothing
                # placed before the rules can take it
                mine = lambda x: isinstance(b.c.ledger.ram.get(x), tuple) and b.c.ledger.ram[x][1] == f'rule variable {name}'
                taken = [x for x in run if x in b.c.ledger.ram and not mine(x)]
                if taken: raise ValueError(f'rules: variable {name!r} needs RAM 0x{taken[0]:03X}, which {b.c.ledger.ram[taken[0]]} already uses')
                for x in run:
                    if x in free: free.remove(x)
                unclaimed = [x for x in run if not mine(x)]
                if unclaimed: b.ram(unclaimed, f'rule variable {name}')
                vars_[name] = run if len(run) > 1 else run[0]
                b.note(f'variable {name}: RAM 0x{run[0]:03X}' + (f'-0x{run[-1]:03X}' if len(run) > 1 else '') + ' (fixed)')
                continue
            run = next((free[i:i + n] for i in range(len(free) - n + 1) if free[i + n - 1] - free[i] == n - 1), None)
            if run is None: raise ValueError(f'rules: no {n} free RAM nibbles in a row for variable {name!r}')
            for a in run: free.remove(a)
            b.ram(run, f'rule variable {name}'); vars_[name] = run if n > 1 else run[0]
            b.note(f'variable {name}: RAM 0x{run[0]:03X}' + (f'-0x{run[-1]:03X}' if n > 1 else ''))
        by = {}
        for i, r in enumerate(p['rules']):
            if r.get('when') not in RU.HOOKS: raise ValueError(f'rules: rule {i} ({r.get("name", "")}): unknown hook {r.get("when")!r}; hooks: {", ".join(RU.HOOKS)}')
            by.setdefault(r['when'], []).append(r)
        base = b.input('base')
        for hook, rules in by.items():
            if RU.HOOKS[hook]['kind'] == 'gameend':
                self.game_end(b, rules, vars_); continue
            try:
                site = RU.find_site(base, hook, b.c.word_class)
                ret = RU.ret_words(base, hook, site)
            except RU.RuleError as e: raise ValueError(f'rules: {e}') from None
            h = f'{hook}'
            b.write_later(site, 2, lambda L, h=h: [0xE40 | L[f'Hk_{h}'] >> 8 & 0x1F, 0x400 | L[f'Hk_{h}'] & 0xFF],
                          f'hook {hook}: call the rules', expect=base[site:site + 2])
            b.block(f'Hk_{h}', [('label', f'Hk_{h}'), ('PUSHF',), ('DI',), ('JP', f'E_{h}')], bank=0)
            b.block(f'Ret_{h}', [('label', f'Ret_{h}')] + [('WORD', w) for w in ret], bank=0)
            labels = [f'R_{h}_{i}' for i in range(len(rules))] + [f'R_{h}_end']
            b.block(f'E_{h}', [('label', f'E_{h}')] + PUSH + [('CALL', labels[0])] + POP + [('JP', f'Ret_{h}')], within=(0x1000, 0x1FFF))
            for i, r in enumerate(rules):
                try: prog = RU.compile_rule(r, labels[i], labels[i + 1], vars_)
                except (RU.RuleError, KeyError, ValueError) as e: raise ValueError(f'rules: rule {r.get("name", i)!r}: {e}') from None
                b.block(labels[i], prog, within=(0x1000, 0x1FFF))
            b.block(labels[-1], [('label', labels[-1]), ('RET',)], within=(0x1000, 0x1FFF))
            b.note(f'hook {hook} at 0x{site:04X}: {len(rules)} rule(s)')

    def game_end(self, b, rules, vars_):
        """game_played: the stock game ends (and P1 GUESS on P2) call GameEnd in place of the scheduler; the added games
        call it too (the compiler swaps their CALL 0x0F00 when the project counts games). GameEnd runs the rules, then
        jumps on into the scheduler, whose RET goes back to the game."""
        from .. import rules as RU
        if not b.c.game_end: raise ValueError('rules: game_played rules must be in the project file (not added later)')
        sites = list(RU.GAME_END_SITES[b.family]) + ([RU.GAME_END_GUESS_P2] if 'guess_p1' in [e['use'] for e in b.c.p['modules']] else [])
        for s in sites:
            b.write_later(s, 2, lambda L: [0xE40 | L['GameEnd'] >> 8 & 0x1F, 0x400 | L['GameEnd'] & 0xFF], 'a game ended: game_played rules',
                          expect=_Hook(2, "d46816691906e8682dca0ef43dd39063dca80c4a9f29e848740d9adf1f614f0b"))
        b.export('GameEnd')
        b.block('GameEnd', [('label', 'GameEnd'), ('PUSHF',), ('DI',), ('JP', 'E_game_played')], bank=0)
        b.block('Ret_game_played', [('label', 'Ret_game_played'), ('WORD', 0xFDA), ('WORD', 0xE4F), ('WORD', 0x000)], bank=0)
        labels = [f'R_game_played_{i}' for i in range(len(rules))] + ['R_game_played_end']
        b.block('E_game_played', [('label', 'E_game_played')] + PUSH + [('CALL', labels[0])] + POP + [('JP', 'Ret_game_played')], within=(0x1000, 0x1FFF))
        for i, r in enumerate(rules):
            try: prog = RU.compile_rule(r, labels[i], labels[i + 1], vars_)
            except (RU.RuleError, KeyError, ValueError) as e: raise ValueError(f'rules: rule {r.get("name", i)!r}: {e}') from None
            b.block(labels[i], prog, within=(0x1000, 0x1FFF))
        b.block(labels[-1], [('label', labels[-1]), ('RET',)], within=(0x1000, 0x1FFF))
        b.note(f'hook game_played at {", ".join(f"0x{s:04X}" for s in sites)} and the added games: {len(rules)} rule(s)')

from ..compiler import Sealed as _Hook
