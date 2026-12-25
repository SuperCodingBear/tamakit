#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Compiler safety checks: each one must refuse a bad build with a clear message, and a good patch must round-trip."""
import json, os, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler, BuildError
from tamakit import modules as M, patchfile
ROMS = os.path.join(REPO, 'roms')
def proj(mods, base='P1J', target='real12', **kw): return dict(format='tamakit-project/1', name='t', target=target, inputs={'base': base}, modules=mods, **kw)
class Probe(M.Module):
    id = '_probe'; families = ('P1', 'P2')
    def plan(self, b, p): self.fn(b)
class Probe2(Probe): id = '_probe2'
def with_probe(fn, fn2=None, mods=None):
    a, c = Probe(), Probe2(); a.fn = fn; c.fn = fn2 or (lambda b: None)
    M.all_modules()['_probe'] = a; M.all_modules()['_probe2'] = c
    return Compiler(proj(mods or [{'use': '_probe'}, {'use': '_probe2'}]), ROMS).build()
results = []
def expect_fail(name, fn, needle):
    try: fn(); results.append((name, False, 'built, should have failed'))
    except (BuildError, ValueError) as e: results.append((name, needle in str(e), str(e)[:110]))
def expect_ok(name, fn, check=lambda c: True):
    try: c = fn(); results.append((name, bool(check(c)), ''))
    except Exception as e: results.append((name, False, f'{type(e).__name__}: {e}'[:110]))

expect_fail('two modules write one word', lambda: with_probe(lambda b: b.write(0x0300, [0x123], 'a'), lambda b: b.write(0x0300, [0x456], 'b')), 'already belongs to _probe')
expect_fail('expect mismatch is refused', lambda: with_probe(lambda b: b.write(0x0417, [0xB30], 'z', expect=[0x123])), 'not what this module expects')
expect_fail('module applied twice', lambda: Compiler(proj([{'use': 'sleepz_fix'}, {'use': 'sleepz_fix'}]), ROMS).build(), 'not what this module expects')
expect_fail('wrong family', lambda: Compiler(proj([{'use': 'p2_baby_eat_fix'}]), ROMS).build(), 'works on P2')
expect_fail('unknown parameter', lambda: Compiler(proj([{'use': 'slots', 'params': {'speed': 3}}]), ROMS).build(), 'unknown parameter')
expect_fail('missing required module', lambda: Compiler(proj([{'use': 'slots'}]), ROMS).build(), 'needs module')
expect_fail('missing input ROM', lambda: Compiler(proj([], base='P9'), ROMS).build(), 'no P9 ROM')
expect_fail('held words are kept for their module', lambda: with_probe(lambda b: (b.hold(0x02FC, 0x02FF, 'nobody', 'x'), b.write(0x02FC, [1], 'y'))), 'held for nobody')
expect_ok('held words go back to free', lambda: with_probe(lambda b: b.hold(0x02FC, 0x02FF, 'nobody', 'x')), lambda c: c.ledger.state[0x02FC] == 'free')
expect_fail('block that falls off its end', lambda: with_probe(lambda b: b.block('x', [('LDI', 'A', 1)])), 'must end with')
expect_fail('no room to place', lambda: with_probe(lambda b: b.block('x', [('LDI', 'A', 1)] * 300 + [('RET',)], bank=0)), 'is full')
expect_fail('placement lock over used words', lambda: Compiler(proj([{'use': 'sleepz_fix'}], placement={'chunks': {'X': {'range': ['0x0400', '0x0410'], 'blocks': []}}}), ROMS).build(), 'overlaps used word')
def placed(b):
    b.block('x', [('label', 'x'), ('CALL', 0x0D9), ('JP', 'x')], bank=0)
expect_ok('a block is placed in free space and linked', lambda: with_probe(placed), lambda c: c.ledger.owner[c.block_at['_probe/x'][0]] == '_probe')
def roundtrip():
    c = Compiler(proj([{'use': 'sleepz_fix'}], base='P2J'), ROMS).build()
    base = open(c.input_info['base']['file'], 'rb').read()
    return patchfile.apply(c.patch(), base) == c.rom_bytes()
expect_ok('patch round trip', roundtrip, lambda r: r)
def wrongbase():
    c = Compiler(proj([{'use': 'sleepz_fix'}], base='P2J'), ROMS).build()
    patchfile.apply(c.patch(), open(c.input_info['base']['file'], 'rb').read()[:-2] + b'\x0f\xff')
try: wrongbase(); results.append(('patch refuses another ROM', False, 'applied'))
except patchfile.PatchError as e: results.append(('patch refuses another ROM', 'different' in str(e), str(e)[:80]))
bad = 0
for n, ok, d in results:
    bad += not ok; print(f'{"PASS" if ok else "FAIL"}  {n}' + (f'   ({d})' if d and not ok else ''))
print(f'{len(results)} compiler checks, {bad} failed'); sys.exit(1 if bad else 0)
