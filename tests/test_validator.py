#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Deliberately broken builds must be rejected by the validator (with the right rule and a clear message);
the unchanged bases must give no findings at all, even with stock-to-stock branches checked.
usage: python3 tests/test_validator.py [--no-run]   (--no-run skips the emulator check)"""
import os, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from tamakit.compiler import Compiler
from tamakit import modules as M, validate as V, checks
ROMS = os.path.join(REPO, 'roms')
class Probe(M.Module):
    id = '_probe'; families = ('P1', 'P2')
    def plan(self, b, p): self.fn(b)
def build(fn, base='P1J', target='real12'):
    m = Probe(); m.fn = fn; M.all_modules()['_probe'] = m
    return Compiler(dict(format='tamakit-project/1', name='t', target=target, inputs={'base': base}, modules=[{'use': '_probe'}]), ROMS).build()
results = []
def expect(name, fn, rule, base='P1J', target='real12'):
    try: F = V.static(build(fn, base, target))
    except Exception as e: results.append((name, False, f'{type(e).__name__}: {e}')); return
    hit = [f for f in F if f['rule'] == rule]
    results.append((name, bool(hit), hit[0]['message'] if hit else f'no {rule}; got {[f["rule"] for f in F]}'))
I = lambda *x: x
# kept off page 02: the allocator would put x at the free word 0x02FC itself (no PSET there), and jump to itself
expect('jump into empty space', lambda b: b.block('x', [('label', 'x'), I('JP', 0x02FC)], within=(0x0400, 0x0FFF)), 'E-EMPTY')
expect('code running off its end', lambda b: b.write(0x02FC, [0xE01], 'no ending', kind='code'), 'E-RUNOFF')
expect('a word that is no instruction', lambda b: b.write(0x02FC, [0xF20, 0xFDF], 'bad word', kind='code'), 'E-INSTR')
expect('bank-1 code calling bank 0', lambda b: b.block('x', [('label', 'x'), I('CALL', 0x0500), I('RET',)], within=(0x1000, 0x17FF)), 'E-BANK0CALL')
expect('entering bank 1 with interrupts on', lambda b: (b.block('y', [('label', 'y'), I('RET',)], within=(0x1000, 0x17FF)),
                                                        b.block('x', [('label', 'x'), I('CALL', 'y'), I('RET',)], bank=0)), 'E-BANK1ENTRY')
expect('stock code jumps into released words', lambda b: b.release(0x0624, 0x0630, 'removed the stock game'), 'E-EMPTY')
expect('jump onto data that is not a picture', lambda b: (b.write(0x02FC, [0xB12, 0xB12], 'some data', kind='data'),
                                                          b.block('x', [('label', 'x'), I('JP', 0x02FC)], bank=0)), 'E-DATA')
expect('CALZ inside bank-1 code', lambda b: b.block('x', [('label', 'x'), I('CALZ', 0x40), I('RET',)], within=(0x1000, 0x17FF)), 'W-CALZ1')
expect('jump to stock code the original never runs', lambda b: b.block('x', [('label', 'x'), I('JP', 0x027D)], bank=0), 'W-DEADCODE')
# calibration: unchanged bases, stock branches included
for base in H.bases('P1J', 'P2J', 'P1-EN', 'P1-JPtoEN', 'P2-EN', 'P2-A-JPtoEN', 'P2-B-JPtoEN'):
    F = V.static(build(lambda b: None, base), include_stock=True)
    results.append((f'no findings on unchanged {base}', not F, '; '.join(f['rule'] for f in F[:3])))
# run check: a hook that jumps (through JPBA, invisible to the static checks) into empty space when the game icon is used
if '--no-run' not in sys.argv:
    def bad_hook(b):            # placed away from 0x02FC so the jump really lands in empty space
        b.block('x', [('label', 'x'), I('LDI', 'A', 0xC), I('LDI', 'B', 0xF), I('PSET', 0x02), I('JPBA',)], within=(0x0BFC, 0x0BFF))
        b.write(0x0706, [('JPFAR', 'x')], 'game icon -> computed jump', expect=[0xE46, 0x024])
    def stuck(b):               # the game icon leads into a loop that never ends
        b.block('x', [('label', 'x'), I('JP', 'x')], bank=0)
        b.write(0x0706, [('JPFAR', 'x')], 'game icon -> endless loop', expect=[0xE46, 0x024])
    for name, fn, rules in (('run check: computed jump into empty space', bad_hook, ('R-EXEC-EMPTY', 'R-OUTSIDE')),
                            ('run check: program stuck in a loop', stuck, ('R-HANG',))):
        c = build(fn)
        with tempfile.TemporaryDirectory() as d:
            rom = os.path.join(d, 'bad.bin'); open(rom, 'wb').write(c.rom_bytes()); F = checks.play(c, rom)
        hit = [f for f in F if f['rule'] in rules]
        results.append((name, bool(hit), hit[0]['message'] if hit else str(F)))
    with tempfile.TemporaryDirectory() as d:          # and an unchanged base passes the run check
        c = build(lambda b: None); rom = os.path.join(d, 'ok.bin'); open(rom, 'wb').write(c.rom_bytes()); F = checks.play(c, rom)
        results.append(('run check: unchanged P1J plays clean', not F, str(F)))
bad = 0
for n, ok, d in results:
    bad += not ok; print(f'{"PASS" if ok else "FAIL"}  {n:45s} {d}')
print(f'{len(results)} validator checks, {bad} failed'); sys.exit(1 if bad else 0)
