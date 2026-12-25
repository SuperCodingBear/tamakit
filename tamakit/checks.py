# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Run checks: play a build in the emulator and compare what ran with what the compiler placed.

  R-EXEC-EMPTY   the CPU executed a word that is empty space in this build (ran off the end of something)
  R-OUTSIDE      the program counter left the ROM
  R-HANG         no screen update (PresentFrame) for over 30 s: the program is stuck in a loop somewhere
                 (the stock ROMs never go more than about 7 s)
  R-BADSTATE     the character or its state went out of range (a module may raise the limit with `max_state`)
  R-<MODULE>     checks a module brings (games playable to the end, slot payouts, hooks reached)
Each run plays: boot, hatch, a meal and a snack, the game icon, lights off and on, medicine, the toilet, status
and discipline, for every egg of the build. Findings hold addresses and names only, no ROM content.
"""
from . import emu
from .emu import menu, nib
from .validate import Finding

PLAY = (menu(345, 1, ('M', 2)) + menu(352, 1, ('L', 1), ('M', 1), ('M', 2)) + menu(362, 3, ('R', 3), ('R', 1)) +
        menu(372, 2, ('M', 1)) + menu(378, 2, ('L', 1), ('M', 1)) + menu(386, 4, ('M', 2)) + menu(394, 5, ('M', 2)) +
        menu(402, 6, ('M', 1), ('M', 1), ('M', 1), ('R', 1)) + menu(412, 7, ('M', 2)))


def eggs(c):
    return ['', emu.EGG_B] if 'egg_b' in c.inputs else ['']


def play(c, rom):
    from . import modules as M
    led, F = c.ledger, []
    maxstate = max([0xA] + [getattr(M.get(e['use']), 'max_state', 0xA) for e in c.p['modules']])
    for pre in eggs(c):
        egg = ' (second egg)' if pre else ''
        main = int(_routines()[c.layout]['PresentFrame'], 16)      # every foreground loop shows frames through it
        r = emu.run(rom, 430, PLAY, prefix=pre, pchist=True, guard=True, maxstate=maxstate, pclog=main)
        times = [0.0] + [float(l.split('t=')[1].split()[0]) for l in r['pclog']] + [430.0]
        gaps = [(b - a, a) for a, b in zip(times, times[1:]) if b - a > 30]
        if gaps:
            g, t0 = max(gaps)
            F.append(Finding('R-HANG', None, 'build', f'while playing{egg}, the screen was not updated for {g:.0f} s from {t0:.0f} s: the program is stuck somewhere.'))
        bad = sorted(a for a in r['pc'] if a >= c.size or led.state[a] in ('free', 'held'))
        if bad:
            F.append(Finding('R-EXEC-EMPTY', bad[0], led.released.get(bad[0], 'build'),
                             f'while playing{egg}, the CPU executed {len(bad)} empty word(s), first at 0x{bad[0]:04X}'
                             + (f' (released by {led.released[bad[0]]})' if bad[0] in led.released else '') + '.'))
        for l in r['guard']:
            k = l.split(' ', 1)[0]
            F.append(Finding('R-OUTSIDE' if k == 'TRAP' else 'R-BADSTATE', None, 'build', f'while playing{egg}: {l}'))
            break
        if len(r['ram']) < 425: F.append(Finding('R-OUTSIDE', None, 'build', f'while playing{egg}, the emulator stopped after {len(r["ram"])} s.'))
    return F


_RT = {}
def _routines():
    if not _RT:
        import json, os
        _RT.update(json.load(open(os.path.join(os.path.dirname(__file__), 'data', 'routines.json'))))
    return _RT


def _sym(rep, k): return int(rep['symbols'][k], 16)


def games(c, rom, rep):
    """every hand-written game in the game menu is played from the menu to its end"""
    mods = {e['use'] for e in c.p['modules']}; F = []
    lst = c.shared.get('game_menu') or []           # (name, what it plays) per menu line, as the game_menu module resolved it
    p2 = c.base_info['family'] == 'P2'
    S = rep['symbols']; sym = lambda k: int(S[k], 16) if k in S else None
    score = sym('cards_p2.Score' if p2 else 'cards_hilo.Score')
    # the address each hand-written game's play reaches at the end
    if p2: what = {0x0B24: sym('guess_p1.gsEnd'), 'stock': sym('game_menu.hlEnd'), 'Card': score}
    else: what = {'stock': 0x06FE, 'HL': score, 'Card': score}
    from .modules.font import FONT
    names = [n for n, t in lst] if len(lst) > 1 else []
    fr = emu.run(rom, 349.5, menu(345, 3), frames=True, shotstep=4096)['ram']     # the menu, 1.5 s after it opens
    scr = fr[-1] if fr else '.' * 512
    for line, word in enumerate(names[:2]):     # the first page: names 1 and 2, letters from x = 8, rows 1-7 of each half
        w = word.upper().ljust(5); want = [''.join(FONT[ch][r] + '.' for ch in w)[:24] for r in range(7)]
        got = [scr[(8 * line + 1 + r) * 32 + 8: (8 * line + 1 + r) * 32 + 32] for r in range(7)]
        if got != want:
            F.append(Finding('R-GAME', None, 'game_menu', f'the game menu does not show the name {word!r} '
                             + ('(nothing drawn there)' if not any('#' in g for g in got) else '(other letters drawn there)') + '.'))
    for choice, (name, g) in enumerate(lst):
        if g not in what or what[g] is None: continue        # compiled games: the minigame check; SLOTS: its own check
        end = what[g]
        presses = (menu(345, 3, *([('L', 1)] * choice), ('M', 1)) if len(lst) > 1 else menu(345, 3)) + [f'{352 + 2 * i:.1f}:M' for i in range(14)]
        r = emu.run(rom, 420, presses, pclog=end)
        if not r['pclog']:
            F.append(Finding('R-GAME', None, 'game_menu', f'{name}: picked from the game menu and played with B, it never reached its end.')); continue
        if g == 'Card' or g == 'HL':
            R = r['ram']; rnd = {nib(R[i], 0x82) for i in range(350, 400)}; mode = {nib(R[i], 0x0B) for i in range(350, 380)}
            if not ({5, 1} <= rnd and (1 in mode if g == 'HL' else 0 in mode)):
                F.append(Finding('R-GAME', None, 'cards_p2' if p2 else 'cards_hilo', f'{name}: the five rounds did not all play (rounds left seen: {sorted(rnd)}).'))
    return F


SLOT_CASES = {'777': ('000', 8, 0xF), 'three skulls': ('222', 8, 0x0), 'three hearts': ('444', 8, 0xF), 'pair': ('113', 8, 0xC),
              'nothing': ('013', 8, 0x8), 'two skulls': ('224', 8, 0x4), 'two skulls, low': ('242', 2, 0x0)}


def slots(c, rom, rep):
    """forced reel results pay out as designed (hunger M41 afterwards), on every egg"""
    F = []
    lst = c.shared.get('game_menu') or []
    k = next((i for i, (n, t) in enumerate(lst) if t == 'Slots'), None)
    if k is None: return F                            # slots built but not in the menu: nothing to play it from
    # the game starts at 357.5 s whatever its line (the forced reels are poked at 360 s)
    pick = ['350:L', '351:L', '352:L'] + (['353:M'] + [f'{354.5 + i * 0.9:.1f}:L' for i in range(k)] if len(lst) > 1 else []) + ['357.5:M']
    for pre in eggs(c):
        for name, (reels, h0, want) in SLOT_CASES.items():
            pokes = [f'360:041={h0:X}', f'360:080={reels[0]}', f'360:081={reels[1]}', f'360:082={reels[2]}', '360:084=0', '360:083=3']
            r = emu.run(rom, 378, pick, pokes=pokes, prefix=pre)
            got = nib(r['ram'][-1], 0x41) if r['ram'] else None
            if got != want:
                F.append(Finding('R-SLOTS', None, 'slots', f'slots{" (second egg)" if pre else ""}: {name} ({reels}) left hunger at {got}, expected {want}.'))
    return F


def poop(c, rom, rep):
    """a meal with poop on screen goes through the poop-sickness check and still counts"""
    r = emu.run(rom, 380, menu(345, 1, ('M', 2)), pokes=['340:04D=1'], pclog=_sym(rep, 'poop_sickness.g0'))
    h0, h1 = nib(r['ram'][344], 0x40), nib(r['ram'][-1], 0x40)
    if not r['pclog']: return [Finding('R-HOOK', None, 'poop_sickness', 'a meal with poop on screen did not reach the poop-sickness check.')]
    if h1 <= h0: return [Finding('R-HOOK', None, 'poop_sickness', 'after the poop-sickness check the meal did not count (hunger did not go up).')]
    return []


def minigames(c, rom, rep):
    """every minigame in the game menu, played from the menu with B: a game with a score screen reaches it after
    playing all its rounds (variable "rounds" seen 5 down to 1); then play returns to the menu"""
    import json, os
    from . import minigame as MG
    menu_games = next((e.get('params', {}).get('games') for e in c.p['modules'] if e['use'] == 'game_menu'), None) or []
    F = []
    for e in c.p['modules']:
        if e['use'] != 'minigame': continue
        prog = e['params']['program']
        if isinstance(prog, str): prog = json.load(open(prog if os.path.isabs(prog) else os.path.join(c.project_dir, prog)))
        n = prog['name']; label = f'MG_{n}'
        if label not in menu_games: continue
        idx = menu_games.index(label); flat = MG.json_flat(prog['start'])
        presses = menu(345, 3, *([('L', 1)] * idx), ('M', 1)) + [f'{352 + 2 * i:.1f}:M' for i in range(16)]
        if any(s_[0] == 'score' for s_ in flat):
            r = emu.run(rom, 425, presses, pclog=_sym(rep, f'minigame.{n}_score'))
            if not r['pclog']: F.append(Finding('R-GAME', None, 'minigame', f'{n}: picked from the game menu and played with B, it never reached its score screen.')); continue
            if 'rounds' in prog.get('vars', []):
                a = 0x80 + prog['vars'].index('rounds'); seen = {nib(r['ram'][t], a) for t in range(352, 420)}
                if not {5, 4, 3, 2, 1} <= seen: F.append(Finding('R-GAME', None, 'minigame', f'{n}: not all 5 rounds played (rounds seen {sorted(seen)}).'))
        r = emu.run(rom, 425, presses, pclog=_sym(rep, 'GMenu'))
        if len(r['pclog']) < 2: F.append(Finding('R-GAME', None, 'minigame', f'{n}: play did not come back to the game menu.'))
        if n == 'slots' and idx == 3: F += slots(c, rom, rep)        # same forced payouts as the hand-written SLOTS
    return F


MODULE_CHECKS = {'game_menu': games, 'slots': slots, 'poop_sickness': poop, 'minigame': minigames}


def run_all(c, rom, quick=False):
    """all run checks for a built project; returns findings"""
    rep = c.report(); F = play(c, rom)
    if not quick:
        for e in c.p['modules']:
            f = MODULE_CHECKS.get(e['use'])
            if f: F += f(c, rom, rep)
    return F
