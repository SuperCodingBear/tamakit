# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""TamaTool cross-check: every stock base, every product ROM and every demo ROM runs in two emulators -
build/emu/tamacov (the kit's instrumented harness) and build/emu/tamaref (the pristine tamalib that TamaTool
pins, loaded the way TamaTool loads a ROM file) - with the same scripted presses, and the screens must agree
frame by frame (4 frames a second). Run: python3 tests/test_tamatool.py [--secs N]"""
import os, sys, glob, json, random, subprocess, tempfile, zlib
from multiprocessing import Pool
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit import emu
REF = os.path.join(REPO, 'build', 'emu', 'tamaref')
OUT = os.path.join(REPO, 'build', 'tamatool')
STEP = 8192                 # 32768 Hz ticks between frames: 4 a second


def script(seed, secs):
    """boot, then the care menus and the game, then seeded random presses on all three buttons"""
    ev = [emu.BOOT] + emu.menu(345, 1, ('M', 1), ('R', 2)) + emu.menu(352, 3, ('M', 2)) + [f'{356 + 2 * i:.1f}:M' for i in range(10)]
    ev += emu.menu(380, 6, ('L', 1), ('L', 1), ('R', 1)) + emu.menu(390, 2, ('M', 1), ('R', 1))
    rnd = random.Random(seed); t = 400.0
    while t < secs - 5:
        t += rnd.choice((0.4, 0.7, 1.0, 1.5, 3, 8)); ev.append(f'{t:.1f}:{rnd.choice("LLLMMR")}')
    return ev


def ref_frames(rom, secs, ev):
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'f.txt')
        subprocess.run([REF, rom, str(secs), out], env=dict(os.environ, SCRIPT=','.join(ev), SHOTSTEP=str(STEP)), check=True, timeout=1800)
        return [l.rstrip('\n') for l in open(out) if len(l) >= 512]


def job(a):
    name, rom, secs = a
    ev = script(zlib.crc32(name.encode()), secs)
    ours = emu.run(rom, secs, ev[1:], frames=True, shotstep=STEP)['ram']
    ref = ref_frames(rom, secs, ev)
    n = min(len(ours), len(ref)); diff = [i for i in range(n) if ours[i] != ref[i]]
    return dict(name=name, frames=n, ours=len(ours), ref=len(ref), differ=len(diff), first=(diff[0] / 4 if diff else None),
                lit=sum(1 for f in ref if '#' in f), distinct=len(set(ref)))


def roms():
    from tamakit.compiler import Compiler
    out = []
    for f in sorted(glob.glob(os.path.join(REPO, 'roms', '*.bin'))): out.append(('stock ' + os.path.basename(f), f))
    for f in sorted(glob.glob(os.path.join(REPO, 'build', 'products', '*.bin'))): out.append(('product ' + os.path.basename(f), f))
    os.makedirs(OUT, exist_ok=True)
    for p in sorted(glob.glob(os.path.join(REPO, 'projects', '*', '*.json'))):
        rel = os.path.relpath(p, os.path.join(REPO, 'projects'))
        c = Compiler(json.load(open(p)), os.path.join(REPO, 'roms'), os.path.dirname(p)).build()
        f = os.path.join(OUT, rel.replace('/', '_').replace('.json', '.bin')); open(f, 'wb').write(c.rom_bytes())
        out.append(('demo ' + rel, f))
    return out


def main():
    secs = float(sys.argv[sys.argv.index('--secs') + 1]) if '--secs' in sys.argv else 600
    if not os.path.exists(REF): sys.exit(f'reference emulator not built: run make -C emu ({REF})')
    R = Pool(max(2, os.cpu_count() or 2)).map(job, [(n, f, secs) for n, f in roms()])
    json.dump(R, open(os.path.join(OUT, 'tamatool.json'), 'w'), indent=1)
    bad = [r for r in R if r['differ'] or r['ours'] != r['ref'] or r['frames'] < secs * 4 - 8 or not r['lit']]
    for r in R:
        print(f"{r['name']:52s} {r['frames']:5d} frames ({r['distinct']:4d} different screens)  {'same' if not r['differ'] else str(r['differ']) + ' differ, first at ' + str(r['first']) + ' s'}")
    print(f'{len(R) - len(bad)}/{len(R)} ROMs show the same screens in the kit emulator and the TamaTool core')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
