#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Placement and linking of the kit's own code: shared far stubs, the refinement pass, and that real builds use
fewer words than plain one-PSET-per-branch placement (and still check out)."""
import json, os, sys, copy, random
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.link import link, far_plan, ends_closed
from tamakit import alloc
from tamakit.compiler import Compiler
ROMS = os.path.join(REPO, 'roms')
results = []
def check(name, ok, why=''): results.append((name, bool(ok), why))


class B:
    def __init__(self, key, prog, bank=0): self.key, self.prog, self.within, self.bank = key, prog, None, bank
    def bounds(self, size): return (0, 0xFFF) if self.bank == 0 else (0x1000, size - 1)


# far_plan: counts and stubs
far = lambda t: 5 if t == 'f' else 2
p3 = [('label', 'a')] + [('CALL', 'f')] * 3 + [('RET',)]
check('3 far calls in a closed block share one stub', far_plan(p3, 2, far) == (2, {'f'}), far_plan(p3, 2, far))
check('2 far calls keep their PSETs', far_plan(p3[:-2] + [('RET',)], 2, far) == (2, set()))
open_ = [('label', 'a')] + [('CALL', 'f')] * 4 + [('LDI', 'A', 1)]
check('a block that runs on past its end gets no stub', not ends_closed(open_) and far_plan(open_, 2, far) == (4, set()))
afterpset = [('label', 'a'), ('PSET', 5), ('CALL', 'f'), ('CALL', 'f'), ('CALL', 'f'), ('CALL', 'f'), ('RET',)]
check("a module's own PSET + branch is left alone, the other 3 share a stub", far_plan(afterpset, 2, far) == (2, {'f'}), far_plan(afterpset, 2, far))
w3, l3, _, u3 = link({'a': (0x200, 0x2FF), 'f': (0x500, 0x5FF)}, [('a', [(x[0], 'F') + x[2:] if x[0] == 'CALL' else x for x in afterpset]), ('f', [('label', 'F'), ('RET',)])])
check('...and links that way: own PSET kept, CALLs 2-4 go to the stub', u3['a'] == 6 + 2 and [w3[a] for a in range(0x200, 0x208)] == [0xE45, 0x400, 0x406, 0x406, 0x406, 0xFDF, 0xE45, 0x000], [hex(w3[a]) for a in range(0x200, 0x208)])
check('same-page calls cost nothing', far_plan([('label', 'a'), ('CALL', 'f'), ('RET',)], 5, far) == (0, set()))

# link: the stub is real code that lands on the right page, and the sizes match the allocator's count
prog_a = [('label', 'A')] + [('CALL', 'F')] * 5 + [('RET',)]
prog_f = [('label', 'F'), ('RET',)]
chunks = {'a': (0x200, 0x2FF), 'f': (0x500, 0x5FF)}
words, labels, listing, used = link(chunks, [('a', prog_a), ('f', prog_f)])
check('linked size = words + 2-word stub', used['a'] == 6 + 2, used)
stub = labels[next(l for l in labels if l.startswith('~stub'))]
check('stub sits after the block and jumps to the far page', stub == 0x206 and words[stub] >> 8 == 0xE and words[stub] & 0x1F == 5, (hex(stub), hex(words.get(stub, 0))))
words2, _, _, used2 = link(chunks, [('a', prog_a), ('f', prog_f)], stubs_for=set())
check('locked chunks keep one PSET per branch', used2['a'] == 11, used2)
check('cost() agrees with the linker', alloc.cost(B('a', prog_a), 2, {'F': 5}) == used['a'], alloc.cost(B('a', prog_a), 2, {'F': 5}))

# refinement: never more words, every run still fits, deterministic
rnd = random.Random(7)
def synth(n):
    bl = []
    for i in range(n):
        prog = [('label', f'L{i}')] + [('LDI', 'A', 1)] * rnd.randint(4, 30)
        for _ in range(rnd.randint(0, 5)): prog.append(('CALL', f'L{rnd.randrange(n)}'))
        bl.append(B(f'b{i}', prog + [('RET',)]))
    return bl
runs = [(p << 8 | 0x80, p << 8 | 0x80 + rnd.randint(30, 90)) for p in range(1, 14)]
blocks = synth(25)
def total(plan):
    where = {l: lo >> 8 for (lo, hi), bl in plan.values() for b in bl for l in alloc._labels(b.prog)}
    return sum(alloc.cost(b, lo >> 8, where) for (lo, hi), bl in plan.values() for b in bl), \
        all(sum(alloc.cost(b, lo >> 8, where) for b in bl) <= hi - lo + 1 for (lo, hi), bl in plan.values())
plain = alloc.allocate(blocks, runs, 0x2000, refine=False); fine = alloc.allocate(blocks, runs, 0x2000)
(tp, okp), (tf, okf) = total(plain), total(fine)
check('refinement uses no more words and every run fits', okp and okf and tf <= tp, (tp, tf))
check('placement is deterministic', {k: [b.key for b in v[1]] for k, v in fine.items()} == {k: [b.key for b in v[1]] for k, v in alloc.allocate(blocks, runs, 0x2000).items()})

# real builds: fewer words than before (numbers measured for commit 264f163) and they still build
before = {'games_pack/P1J_jump_dice_quick_stop': 1542, 'games_pack/P2J_dice_quick_stop_pick': 1358,
          'showcase/P1J_secret_code_games': 614, 'roster/P1J_roster_demo': 675}
for name, was in before.items():
    f = os.path.join(REPO, 'projects', name + '.json'); p = json.load(open(f))
    c = Compiler(p, ROMS, os.path.dirname(f)); c.build()
    now = sum(v['used'] for v in c.placed.values())
    check(f'{name}: placed code {was} -> {now} words', now < was, now)

# a combination that did not fit before
g = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
g['modules'] = [m for m in g['modules'] if m['use'] not in ('minigame', 'game_menu')]
g['modules'] += [{'use': 'game_menu', 'params': {'games': ['MG_jump', 'MG_quick', 'MG_stop'], 'names': ['JUMP', 'QUICK', 'STOP']}}]
g['modules'] += [{'use': 'minigame', 'params': {'program': f'../../games/pack/{x}.json'}} for x in ('jump', 'quick', 'stop')]
g['modules'] += [{'use': 'behind_pet', 'params': {'behind': ['1E', '1F']}}]
try: Compiler(g, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); check('P1J: JUMP + QUICK + STOP + behind_pet now fits', True)
except Exception as e: check('P1J: JUMP + QUICK + STOP + behind_pet now fits', False, str(e)[:120])

for n, ok, why in results: print(('PASS ' if ok else 'FAIL ') + n + (f'  ({why})' if why and not ok else ''))
print(f'{sum(ok for _, ok, _ in results)}/{len(results)} passed')
sys.exit(0 if all(ok for _, ok, _ in results) else 1)
