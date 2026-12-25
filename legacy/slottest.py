#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Forced-payout + behaviour test for slot builds.  slottest.py ROM TAG
Pokes reel values / all-stopped right after the game opens, reads happy meter (M41) at the end."""
import os, subprocess, sys
sys_=__import__('sys'); sys_.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import _paths as _P
rom, tag = sys.argv[1], sys.argv[2]
BOOT = '3:M,4.0:L,4.6:L,5.2:L,5.8:L,6.4:L,7.0:L,7.6:L,8.2:L,8.8:L,9.4:L,11:R'
OPEN = '340:L,341:L,342:L,343:M'
def run(out, extra, secs, poke='', ram='41,80,81,82,83,84,57'):
    env = dict(os.environ, SHOTSTEP='4096', QUIET='1', QUIETPOKE='1', SNDLOG=out + '.snd',
               FRAMERAM=ram, SCRIPT=BOOT + ',' + extra)
    if poke: env['POKE'] = poke
    subprocess.run(['timeout', '900', _P.EMU, rom, str(secs), '3', 'x', out],
                   env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    fr = [l.rstrip('\n') for l in open(out) if len(l) > 513]
    return fr
def ram(line): return line[513:]
cases = {  # name: (reels, happy before, expected after)
 'jack': ('000', 8, 'F'), 'doom': ('222', 8, '0'), 'triple': ('444', 8, 'F'),
 'pair': ('113', 8, 'C'), 'none': ('013', 8, '8'), 'sk2': ('224', 8, '4'), 'sk2low': ('242', 2, '0')}
ok = True
for n, (r, h0, exp) in cases.items():
    p = f'345:041={h0:X},345:080={r[0]},345:081={r[1]},345:082={r[2]},345:084=0,345:083=3'
    fr = run(f'{_P.TMP}/x_{tag}_{n}.txt', OPEN, 362, p)
    last = ram(fr[-1]); got = last[0]
    res = 'ok' if got == exp else 'FAIL'
    ok &= res == 'ok'
    print(f'{n:7s} reels {r} happy {h0:X} -> {got} (want {exp}) {res}')
print('PAYOUTS', 'PASS' if ok else 'FAIL')
