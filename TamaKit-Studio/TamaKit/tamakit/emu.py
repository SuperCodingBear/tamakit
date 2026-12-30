"""Run a ROM in the repository emulator (emu/, build/emu/tamacov) with scripted button presses."""
import os, subprocess, tempfile
from .bases import REPO
EMU = os.environ.get('TAMAKIT_EMU', os.path.join(REPO, 'build', 'emu', 'tamacov' + ('.exe' if os.name == 'nt' else '')))
BOOT = '3:M,4.0:L,4.6:L,5.2:L,5.8:L,6.4:L,7.0:L,7.6:L,8.2:L,8.8:L,9.4:L,11:R'   # egg select (if any) / clock set
EGG_B = '1:L,'                                                                       # flip to the second egg first


class EmuError(Exception):
    pass


def menu(t, icon, *after):
    """press A icon times from t, then B; `after` = extra presses (key, delay) after the B press.
    icons: 1 food, 2 lights, 3 game, 4 medicine, 5 toilet, 6 status, 7 discipline"""
    ev = [f'{t + i:.1f}:L' for i in range(icon)] + [f'{t + icon:.1f}:M']
    tb = t + icon
    for k, d in after: tb += d; ev.append(f'{tb:.1f}:{k}')
    return ev


# In the browser (Pyodide: sys.platform 'emscripten') there are no programs to start: the page provides
# tamakitEmu(argv, env), which runs the same emulator compiled to WebAssembly on the files in Pyodide's file system
# (reading the ROM, writing the output files where argv says) and returns what it wrote to stderr.
import sys as _sys
WEB = _sys.platform == 'emscripten'


def _web_run(argv, env):
    import js, json
    class R: pass
    r = R(); r.stderr = str(js.tamakitEmu(json.dumps(argv), json.dumps({k: v for k, v in env.items() if k.isupper()}))); r.returncode = 0
    return r


def run(rom, secs, presses=(), pokes=(), prefix='', pchist=False, pclog=None, guard=False, maxstate=None, frames=False, sound=False, shotstep=32768, boot=None, save_state=None, load_state=None, fetched=False, pcram=None, roster=()):
    """returns dict(ram=[per-second RAM snapshots as hex strings] or, with frames, [per-second 32x16 screens as '#'/'.'],
    pc={address: count}, pclog=[lines], guard=[lines], sound=[(tick, 'F'|'E', value)]).
    boot: the start-up presses in place of BOOT (the P1/P2 clock set), e.g. umino.BOOT"""
    if not WEB and not os.path.exists(EMU): raise EmuError(f'emulator not built: run make -C emu ({EMU})')
    with tempfile.TemporaryDirectory() as d:
        out, ph, sl = os.path.join(d, 'ram.txt'), os.path.join(d, 'pc.txt'), os.path.join(d, 'snd.txt')
        env = dict(os.environ, QUIET='1', QUIETPOKE='1', SHOTSTEP=str(shotstep), SCRIPT=','.join([prefix + (BOOT if boot is None else boot)] + list(presses)))
        if load_state: env['LOADSTATE'] = os.fspath(load_state)
        if save_state: env['SAVESTATE'] = os.fspath(save_state)
        if not frames: env['RAMSNAP'] = '1'
        if sound: env['SNDLOG'] = sl
        if pokes: env['POKE'] = ','.join(pokes)
        if fetched: env['TK_FETCH'] = os.path.join(d, 'fetch.bin')
        if pchist: env['PCHIST'] = ph
        if pcram: env['PCRAM'] = ','.join(f'{a:X}' for a in pcram)
        if pclog: env['PCLOG'] = f'{pclog:X}'
        if guard:
            env['GUARD'] = '1'
            env['GUARD_ROSTER'] = format(sum(1 << c for c in range(12,16) if c in roster), 'X')
        if maxstate is not None: env['GUARD_MAXSTATE'] = f'{maxstate:X}'
        if WEB: r = _web_run([os.fspath(rom), str(secs), '3', 'x', out], env)
        else: r = subprocess.run([EMU, rom, str(secs), '3', 'x', out], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=1800,
                                 creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if frames: ram = [l[:512] for l in open(out) if len(l) >= 512] if os.path.exists(out) else []
        else: ram = [l.strip() for l in open(out) if len(l.strip()) >= 0x280] if os.path.exists(out) else []
        if fetched:
            if not os.path.exists(env['TK_FETCH']): raise EmuError('Rebuild the emulator with make -C emu for instruction coverage.')
            with open(env['TK_FETCH'], 'rb') as f: bitmap = f.read()
            if len(bitmap) != 8192: raise EmuError('Incomplete instruction coverage.')
        snd = [tuple(l.split()) for l in open(sl)] if sound and os.path.exists(sl) else []
        pc = {int(a, 16): int(n) for a, n in (l.split() for l in open(ph))} if pchist and os.path.exists(ph) else {}
    err = r.stderr.splitlines()
    return dict(**(dict(at_pc=[line for line in err if line.startswith('PCRAM ')]) if pcram else {}), **(dict(fetched={i for i,v in enumerate(bitmap) if v}) if fetched else {}), ram=ram, sound=snd, pc=pc, pclog=[l for l in err if l.startswith('PCLOG')],
                guard=[l for l in err if l.split(' ', 1)[0] in ('TRAP', 'BADSTATE')])


def nib(line, a): return int(line[a], 16)


def run_link(a, b, secs, watch=()):
    """two pets side by side with their contacts joined (Digital Monster battles). a, b: dict(rom, boot, presses, pokes).
    -> dict(a=..., b=..., wire=[(tick, pet, low)]), each pet dict(ram=[per-second snapshots], watch=[(t, address, old, new)]).
    Two processes with shared memory, so not on Windows or in the browser."""
    if WEB or os.name != 'posix': raise EmuError('linking two pets needs Linux or macOS')
    if not os.path.exists(EMU): raise EmuError(f'emulator not built: run make -C emu ({EMU})')
    with tempfile.TemporaryDirectory() as d:
        out, w = os.path.join(d, 'ram.txt'), os.path.join(d, 'wire')
        env = dict(os.environ, QUIET='1', QUIETPOKE='1', RAMSNAP='1', LINK=b['rom'], LINKLOG=w + '1', LINKLOG2=w + '2')
        for p, n in ((a, ''), (b, '2')):
            for key, var in [('load_state','LOADSTATE'), ('save_state','SAVESTATE')]:
                env.pop(var+n, None)
                if p.get(key): env[var+n]=os.fspath(p[key])
            env['SCRIPT' + n] = ','.join([p.get('boot',BOOT)] + list(p.get('presses', ()))); env['POKE' + n] = ','.join(p.get('pokes', ()))
            if watch: env['WATCH' + n] = ','.join(f'{x:X}' for x in watch)
        r = subprocess.run([EMU, a['rom'], str(secs), '3', 'x', out], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=1800)
        rd = lambda p: open(p).read().splitlines() if os.path.exists(p) else []
        def pet(o, err):
            ev = []
            for l in err:
                m = _WATCH.search(l)
                if m: ev.append((float(m[1]), int(m[2], 16), int(m[3], 16), int(m[4], 16)))
            return dict(ram=[l for l in o if len(l) >= 0x280], watch=ev)
        wire = sorted(tuple(map(int, l.split())) for n in '12' for l in rd(w + n))
        return dict(a=pet(rd(out), r.stderr.splitlines()), b=pet(rd(out + '.2'), rd(out + '.2.err')), wire=wire)


import re as _re
_WATCH = _re.compile(r'WATCH t=\s*([\d.]+) M([0-9A-F]{3}) ([0-9A-F]+)->([0-9A-F]+)')
