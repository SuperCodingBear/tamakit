#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Baseline gameplay scenarios: run on any P1/P2 ROM, check rules that hold for the stock game, and record what was
observed so later builds can be compared with it.

usage: python3 tests/scenarios.py ROM [ROM...] [--update] [--only NAME,...]
  Checks:   each scenario's rule (must hold on stock bases and on our builds).
  Goldens:  goldens/scenarios/<sha256>.json = observed values of a known-good run of that exact ROM; a ROM with a
            golden must reproduce it.  --update writes / rewrites the golden (only after a deliberate change).

Timing is in emulated seconds after power-on. The clock is set with the standard boot presses; the egg hatches
at about 317 s. Menu icons: A n times then B (1 food, 2 lights, 3 game, 4 medicine, 5 toilet, 6 status, 7 discipline).
RAM names: see legacy/ann_P1J.py.
"""
import hashlib, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMU = os.environ.get('TAMAKIT_EMU', os.path.join(REPO, 'build', 'emu', 'tamacov'))
TMP = os.path.join(REPO, 'build', 'tmp', 'scenarios'); os.makedirs(TMP, exist_ok=True)
BOOT = '3:M,4.0:L,4.6:L,5.2:L,5.8:L,6.4:L,7.0:L,7.6:L,8.2:L,8.8:L,9.4:L,11:R'
def menu(t, icon, *after):
    """press A icon times from t, then B; `after` = extra presses (key, delay) relative to the B press"""
    ev = [f'{t + i:.1f}:L' for i in range(icon)] + [f'{t + icon:.1f}:M']
    tb = t + icon
    for k, d in after: tb += d; ev.append(f'{tb:.1f}:{k}')
    return ev
def nib(line, a): return int(line[a], 16)
def byte(line, a): return nib(line, a) | nib(line, a + 1) << 4

# each scenario: presses, pokes, length, and a check over the per-second RAM snapshots (list of 640-char hex strings)
SCEN = {}
# (natural first poop: 1,220 s on P1J/P2J/P1-EN/P1-JPtoEN/P2-A, 3,620 s on P2-EN and P2-B: their baby's poop interval differs)
def scenario(name, secs, presses=(), pokes=(), frames=False, boot=True):
    def d(check): SCEN[name] = dict(secs=secs, presses=list(presses), pokes=list(pokes), check=check, frames=frames, boot=boot); return check
    return d

@scenario('hatch', 400)
def _(R):
    t = next((i for i in range(len(R)) if nib(R[i], 0x5D) != 0), None)       # character leaves 0 (egg)
    ok = t is not None and 250 <= t <= 380 and nib(R[-1], 0x5D) == 1
    return ok, dict(hatch_second=t, char_at_end=nib(R[-1], 0x5D), clock_moves=R[390][0x10:0x16] != R[399][0x10:0x16])

@scenario('meal_and_snack', 400, presses=menu(340, 1, ('M', 2)) + menu(360, 1, ('L', 2), ('M', 1)))
def _(R):
    h0, h1 = nib(R[338], 0x40), nib(R[358], 0x40); p0, p1 = nib(R[358], 0x41), nib(R[378], 0x41)
    w0, w2 = byte(R[338], 0x46), byte(R[378], 0x46)
    return h1 > h0 and p1 > p0, dict(hunger=[h0, h1], happy=[p0, p1], weight_bcd=[hex(w0), hex(w2)])

@scenario('sick_and_cure', 460, pokes=['345:20D=0', '345:20E=0', '345:20F=0'],
          presses=menu(400, 4, ('M', 2)) + menu(420, 4, ('M', 2)) + menu(440, 4, ('M', 2)))
def _(R):
    sick_t = next((i for i in range(345, len(R)) if nib(R[i], 0x48) & 8), None)
    cured = not (nib(R[-1], 0x48) & 8)
    return sick_t is not None and sick_t < 400 and cured, dict(sick_second=sick_t, cured=cured, times_sick=nib(R[-1], 0x49))

@scenario('poop_and_clean', 520, pokes=['345:206=1', '345:207=0'], presses=menu(480, 5, ('M', 2)))   # poop timer -> 1 minute
def _(R):
    pooped = max(nib(R[i], 0x4D) for i in range(475))
    first = next((i for i in range(len(R)) if nib(R[i], 0x4D) > 0), None)
    return pooped >= 1 and nib(R[-1], 0x4D) == 0, dict(first_poop_second=first, poops_before_clean=pooped, after_clean=nib(R[-1], 0x4D))

@scenario('evolve', 420, pokes=['345:05C=5'])
def _(R):
    c0, c1 = nib(R[340], 0x5D), nib(R[-1], 0x5D)
    return c1 != c0 and c1 not in (0, 1), dict(char_before=c0, char_after=c1, branch=nib(R[-1], 0x50))

@scenario('death', 420, pokes=['345:05C=6'])
def _(R):
    dying = next((i for i in range(345, len(R)) if nib(R[i], 0x5E) == 0xA), None)    # state A = dying
    gone = next((i for i in range(345, len(R)) if nib(R[i], 0x5D) == 0), None)       # character cleared afterwards
    return dying is not None and gone is not None and gone > dying, dict(dying_second=dying, char_cleared_second=gone, m74=nib(R[-1], 0x74))

@scenario('game_open_and_quit', 420, presses=menu(345, 3, ('M', 2), ('R', 6), ('R', 1), ('R', 1)))
def _(R):
    states = sorted({nib(R[i], 0x5E) for i in range(346, 360)})
    back = nib(R[-1], 0x5E) in (1, 2, 3, 4)
    return back, dict(states_during=states, state_at_end=nib(R[-1], 0x5E))

@scenario('lights_off_on', 400, presses=menu(345, 2, ('L', 2), ('M', 1)) + menu(370, 2, ('L', 2), ('M', 1)))   # the ON/OFF cursor toggles with A
def _(R):
    l0, off, on = nib(R[343], 0x4B), nib(R[362], 0x4B), nib(R[-1], 0x4B)
    return off != l0 and on == l0, dict(lights=[l0, off, on])

@scenario('lcd_test_mode', 16, frames=True, boot=False, presses=['0:L:3', '5:M', '7:M', '9:M', '11:R', '13:L'])
def _(R):
    """developer LCD test (code 0x0256): hold A at power-on -> all pixels on; B -> checkerboard 5A, B -> A5; then the
    game starts (egg) without the clock-setting screen"""
    on = lambda f: f.count('#')
    checker = lambda f: all(f[y * 32 + x] != f[y * 32 + x + 1] for y in range(16) for x in range(31))
    allon = next((i / 16 for i, f in enumerate(R) if on(f) == 512), None)
    chk = [i / 16 for i, f in enumerate(R) if checker(f)]
    two = len({R[int(t * 16)] for t in chk}) >= 2
    egg = 0 < on(R[-1]) < 200
    return allon is not None and two and egg, dict(all_on_second=allon, checker_from=chk[0] if chk else None, two_patterns=two, pixels_at_end=on(R[-1]))

def _died(R, t0):
    return next((i for i in range(t0, len(R)) if nib(R[i], 0x5E) == 0xA), None)
# death rules (P1J 0x0F5B-0x0F74): checked after evolving out of the baby stage (the baby skips two of them)
@scenario('death_sick_three_times', 420, pokes=['345:05C=5', '365:049=3'])
def _(R): t = _died(R, 365); return t is not None and t < 400, dict(dying_second=t)
@scenario('death_starved', 460, pokes=['345:05C=5', '400:040=0', '400:20A=0', '400:20B=D', '400:20C=2'])   # hunger 0 keeps the timer running
def _(R): c = nib(R[399], 0x5D); t = _died(R, 400); return c > 1 and t is not None and t < 440, dict(char=c, dying_second=t)
@scenario('death_sick_too_long', 460, pokes=['345:05C=5', '400:048=F', '400:20D=0', '400:20E=6', '400:20F=1'])
def _(R): c = nib(R[399], 0x5D); t = _died(R, 400); return c > 1 and t is not None and t < 440, dict(char=c, dying_second=t)
@scenario('baby_spared_starving_and_long_sickness', 420, pokes=['345:040=0', '345:20B=D', '345:20C=2', '345:048=F', '345:20E=6', '345:20F=1'])
def _(R): t = _died(R, 345); return nib(R[344], 0x5D) == 1 and t is None, dict(dying_second=t)
@scenario('death_old_age', 420, pokes=['345:05C=5', '365:04F=5'])
def _(R): t = _died(R, 365); return t is not None and t < 400, dict(dying_second=t)
@scenario('no_death_below_limits', 420, pokes=['345:05C=5', '365:049=2', '365:20B=C', '365:04F=4'])
def _(R): t = _died(R, 345); return t is None, dict(dying_second=t)

def run(rom, name):
    s = SCEN[name]; out = os.path.join(TMP, f'{os.path.basename(rom)}_{name}.txt')
    env = dict(os.environ, QUIET='1', QUIETPOKE='1', SCRIPT=','.join(([BOOT] if s['boot'] else []) + s['presses']))
    env.update(dict(SHOTSTEP='2048') if s['frames'] else dict(RAMSNAP='1', SHOTSTEP='32768'))
    if s['pokes']: env['POKE'] = ','.join(s['pokes'])
    subprocess.run([EMU, rom, str(s['secs']), '3', 'x', out], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    if s['frames']:            # 16 frames per second, 32 x 16 pixels each ('#' = on)
        R = [l[:512] for l in open(out) if len(l) >= 512]
        if len(R) < 16 * s['secs'] - 4: return name, False, dict(error=f'emulator stopped after {len(R) / 16:.1f} s')
        ok, obs = s['check'](R); return name, bool(ok), obs
    R = [l.strip() for l in open(out) if len(l.strip()) >= 0x280]
    if len(R) < s['secs'] - 2: return name, False, dict(error=f'emulator stopped after {len(R)} s')
    ok, obs = s['check'](R)
    return name, bool(ok), obs

def main(argv):
    roms = [a for a in argv if not a.startswith('--')]; upd = '--update' in argv
    only = next((a.split('=', 1)[1].split(',') for a in argv if a.startswith('--only=')), list(SCEN))
    if not roms: print(__doc__); return 2
    allok = True
    for rom in roms:
        sha = hashlib.sha256(open(rom, 'rb').read()).hexdigest()
        with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
            res = list(ex.map(lambda n: run(rom, n), only))
        gp = os.path.join(REPO, 'goldens', 'scenarios', sha + '.json')
        gold = json.load(open(gp)) if os.path.exists(gp) else None
        print(f'== {os.path.basename(rom)}  ({sha[:12]})' + ('' if gold else '  [no golden yet]'))
        rec = {}
        for name, ok, obs in res:
            rec[name] = dict(ok=ok, observed=obs)
            g = gold.get(name) if gold else None
            same = g is None or g == rec[name]
            allok &= ok and same
            print(f"  {'PASS' if ok else 'FAIL'}{'' if same else ' (differs from golden)'}  {name:20s} {json.dumps(obs)}"
                  + ('' if same else f"\n        golden: {json.dumps(g['observed'])}"))
        if upd:
            os.makedirs(os.path.dirname(gp), exist_ok=True)
            json.dump(dict(rom=os.path.basename(rom), **rec), open(gp, 'w'), indent=1)
    return 0 if allok else 1

if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
