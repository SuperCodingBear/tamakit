# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""no_lcd_test on all 7 bases: the build fits 12 KB and passes the static and play checks; holding A at power-on
(the LCD test's key) shows the all-dots screen on the stock ROM but not on the build, which boots and hatches
normally; the test's words are free in the build."""
import os, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler, _scan_roms
from tamakit import emu, validate, checks
from tamakit.emu import nib
sys.path.insert(0, os.path.join(REPO, 'tests')); import scenarios as SC

res = []
LCD = ['0:L:3', '5:M', '7:M', '9:M', '11:R', '13:L']          # tests/scenarios.py lcd_test_mode
for base, (W, info) in sorted(_scan_roms(os.path.join(REPO, 'roms')).items()):
    p = {'format': 'tamakit-project/1', 'name': 'nolcd', 'target': 'real12', 'inputs': {'base': base}, 'modules': [{'use': 'no_lcd_test'}]}
    c = Compiler(p, os.path.join(REPO, 'roms'), REPO).build()
    rom = os.path.join(tempfile.mkdtemp(), 'nolcd.bin'); open(rom, 'wb').write(c.rom_bytes())
    lo = 0x0200 | (W[0x023F] & 0xFF)
    freed = sum(1 for a in range(lo, lo + 70) if c.ledger.state[a] == 'free')
    F = validate.static(c) + checks.run_all(c, rom, quick=True)
    errs = [f for f in F if f['severity'] == 'error']
    import glob
    src = next(f for f in glob.glob(os.path.join(REPO, 'roms', '*.bin')) if open(f, 'rb').read() == bytes(b for w in W for b in (w >> 8, w & 0xFF)))
    st_on, b_on = SC.run(src, 'lcd_test_mode')[1], SC.run(rom, 'lcd_test_mode')[1]
    R = emu.run(rom, 345, [])['ram']; hatched = nib(R[-1], 0x5D) == 1
    ok = c.report()['size']['fits_real_hardware']
    res.append((f'{base}: fits 12 KB, {freed} words freed, no errors; A at power-on: stock enters the test {st_on}, build {b_on}; hatches {hatched}',
                not errs and ok and freed in (61, 70) and st_on and not b_on and hatched, '; '.join(f['message'] for f in errs)))

for r in res: print(('PASS' if r[1] else 'FAIL'), r[0], ('' if r[1] else '- ' + str(r[2])))
k = sum(1 for r in res if r[1]); print(f'{k}/{len(res)} no_lcd_test checks pass')
sys.exit(0 if k == len(res) else 1)
