#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The quick check: the core of tests/run_all.py in a few minutes (two at a time). Run it after every change;
run run_all.py (about two hours) before a release.
  compiler, placement, validator  the build itself and its safety checks
  rules, evolution_room           rule data and the evolution table's room
  gui                             the app in headless Chrome
  try_these                       the projects in projects/try_these built and played (eggs + pictures, clocks, built games)
  egg_looks                       egg pictures on the egg screen, in the emulator
  goldens, audit                  shipped products unchanged; no ROM content in the repo"""
import os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JOBS = [('compiler', ['tests/test_compiler.py']), ('placement', ['tests/test_placement.py']), ('validator', ['tests/test_validator.py']),
        ('rules', ['tests/test_rules.py']), ('evolution room', ['tests/test_evolution_room.py']), ('app (headless Chrome)', ['tests/test_gui.py']),
        ('try-these projects', ['tests/test_try_these.py']), ('egg pictures', ['tests/test_egg_looks.py']), ('mod files', ['tests/test_mod.py']),
        ('goldens', ['tools/build_all.py']), ('ROM content audit', ['tools/audit_rom_content.py'])]


def run(job):
    name, args = job; t = time.time()
    r = subprocess.run([sys.executable] + args, cwd=REPO, capture_output=True, text=True, timeout=1800)
    last = (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:]])[-1]
    return name, r.returncode == 0, last, time.time() - t


if __name__ == '__main__':
    t0 = time.time()
    with ThreadPoolExecutor(2) as ex: res = list(ex.map(run, JOBS))
    for name, ok, last, s in res: print(f'{"PASS" if ok else "FAIL"}  {name:24s} {s:5.0f} s  {last[:110]}')
    bad = [n for n, ok, *_ in res if not ok]
    print(f'{len(res) - len(bad)}/{len(res)} quick checks pass in {time.time() - t0:.0f} s' + (f'; failed: {", ".join(bad)}' if bad else ''))
    sys.exit(1 if bad else 0)
