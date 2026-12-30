import json, os
from . import Module


class Minigame(Module):
    title = 'Minigame from a program'
    description = ('Compiles a minigame program (docs/MINIGAMES.md) into the ROM. params: {"program": "games/hilo.json"} '
                   '(path from the project file) or the program itself. Exports MG_<name> for game_menu "games". The code '
                   'goes in bank 0 (it calls the game\'s own routines), the pictures in a free bank-1 page. Needs '
                   'helpers and game_menu; on P1 16 KB builds use bank1_tables for room in bank 0. A project may use '
                   'this module once per game ("program" differs).')
    families = ('P1', 'P2')   # P2: needs a layout from bank1_tables (one egg) or p2_two_eggs
    requires = ('helpers',)
    params = {'program': None}

    def plan(self, b, p):
        from .. import minigame as MG, tables as T
        prog = p['program']
        if isinstance(prog, str):
            path = prog if os.path.isabs(prog) else os.path.join(b.c.project_dir, prog)
            prog = json.load(open(path))
        if prog is None: raise ValueError('minigame: give "program"')
        uses = [e for e in b.c.p['modules'] if e['use'] in ('game_menu', 'menus')]
        if not any(e['use'] == 'game_menu' or (e.get('params') or {}).get('games_return') for e in uses):
            raise ValueError('minigame: the games need a menu to come back to: add game_menu, or menus with "games_return"')
        place(b, prog)


def place(b, prog, common=True):
    """compile a program of the minigame language into the build: bank-0 code, bank-1 pictures (shared by the
    minigame and menus modules). common: bring the code all games share (MGStart, MGEnd, ...)"""
    from .. import minigame as MG, tables as T
    n = prog.get('name', '?')
    jn = b.shared.get('jingles', {})
    def names(x):                              # ["sound", "fanfare"]: a jingle of the sounds module, by name
        if isinstance(x, list):
            if len(x) in (2, 3) and x[0] == 'sound' and isinstance(x[1], str) and not x[1].lower().startswith('0x'):
                if x[1] not in jn: raise ValueError(f'minigame {n}: sound {x[1]!r}: no such jingle (sounds module before this one?)')
                return ['sound', f'0x{jn[x[1]]:02X}'] + x[2:]
            return [names(y) for y in x]
        if isinstance(x, dict): return {k: names(v) for k, v in x.items()}
        return x
    prog = dict(prog, start=names(prog['start']), routines=names(prog.get('routines', {})))
    from .. import reel_bank
    b.export(f'MG_{n}')
    if common: shared_code(b)
    if b.c.p.get('compact_games') and 'table_return' in b.shared and reel_bank.matches(prog):
        return reel_bank.place(b, prog)
    W0 = b.input('base')
    compact = common and b.c.p.get('compact_games') and 'table_return' in b.shared
    if compact:
        from .. import game_pack
        prog = game_pack.prune(prog)
        if game_pack.direct(b,prog,W0):
            return
    try: order = MG.layouts(prog, b.family, W0) if prog.get('pictures') else [None]
    except Exception as e: raise ValueError(f'minigame {n}: pictures: {e}') from None
    taken = b.c.__dict__.setdefault('_minigame_bank1', set())     # words other minigames of this build chose
    free = lambda a: b.c.ledger.state[a] == 'free' and a not in taken
    page = slots = entry = split = None; NPT = 10; npieces = 0   # the piece runner (pt_code) is 10 words
    for sp in order:                       # the best layout in any page that has room for it, before the other layout
        try: npieces = len(MG.compile_game(prog, b.family, W0, split=sp)[1]) if prog.get('pictures') else 0   # pieces after sharing identical ones
        except Exception as e: raise ValueError(f'minigame {n}: pictures: {e}') from None
        for q in (range((b.c.size >> 8) - 1, 0x0F, -1) if npieces else ()):                # a bank-1 page with room for the pieces and the runner
            base_ = q << 8
            runs = [o for o in range(0, 256 - NPT) if all(free(base_ + o + i) for i in range(NPT))]
            if not runs: continue
            e0 = runs[0]
            sl = [o for o in range(0, 256, 4) if all(free(base_ + o + i) for i in range(4)) and not (e0 - 3 <= o < e0 + NPT)]
            try: MG.compile_game(prog, b.family, W0, sl, split=sp)
            except MG.GameError: continue
            page, slots, entry, split = q, sl, e0, sp; break
        if page is not None or not npieces: break
    if page is None and npieces: raise ValueError(f'minigame {n}: no second-half page has room for its {npieces} picture pieces' + (' (a 16 KB build has more room)' if b.c.size < 0x2000 else '') + f' (4 words each, side by side in 16-word rows) and the {NPT}-word piece runner')
    if npieces: taken.update(page << 8 | entry + i for i in range(NPT))
    try: code, pieces, warn, b1 = MG.compile_game(prog, b.family, W0, slots, with_bank1=True, split=split)
    except MG.GameError as e: raise ValueError(f'minigame {n}: {e}') from None
    for w in warn: b.note(f'{n}: {w}')
    if compact:
        game_pack.emit(b,prog,code)
    else:
        for i, blk in enumerate(MG.split(code, f'{n}_part', 60)):
            b.block(f'{n}_code{i}', blk, bank=0)
    # pictures: drawn in bank 1 (entered by PUSHF; DI; JP from the bank-0 doors in the code), left by JP <n>_BK;
    # each 4 x 8 piece is reached by JPBA (B:A = its offset) from <n>_pt in the pieces' page
    if not npieces: return
    if b.c.p.get('compact_games') and 'table_return' in b.shared:
        # The table reader already has the same POPF / RET in bank 0.
        b1 = [('JP', b.shared['table_return']) if ln == ('JP', f'{n}_BK') else ln for ln in b1]
        b.shared['return_words_saved'] = b.shared.get('return_words_saved', 0) + 2
    else:
        b.block(f'{n}_BK', [('label', f'{n}_BK'), ('POPF',), ('RET',)], bank=0)
    if b1:
        cur, k = [], 0                     # one block per routine (each ends with a jump), so they fit small gaps
        for ln in b1:
            cur.append(ln)
            if ln[0] == 'JP': b.block(f'{n}_pics{k}', cur, bank=1); cur, k = [], k + 1
    b.block(f'{n}_pt', MG.pt_code(n), at=page << 8 | entry)
    taken.update(page << 8 | o + i for o in pieces for i in range(4))
    for step, cols in sorted(pieces.items()):
        b.write(page << 8 | step, T.run_words(cols), f'{n} picture piece {step:02X}', kind='data')
    b.note(f'{n}: pictures in page {page:02X} ({len(pieces)} pieces)')


def shared_code(b):
    from .. import minigame as MG
    if not b.c.__dict__.get('_minigame_common'):          # the first game brings the shared code
        from .rules import spare_ram
        seed = next(a for a in spare_ram(b.layout) if a not in b.c.ledger.ram and a < 0x80)
        b.ram(seed, 'minigames: random seed')
        b.c._minigame_common = True; cc = MG.common_code(b.family, seed)
        if not any(e['use'] in ('game_menu', 'menus') for e in b.c.p['modules']):     # no game menu (scenes alone): a game's end goes back as Quit does
            cc = [('JPZ', 'Quit') if ln == ('JPZ', 'GMenu') else ln for ln in cc]
        b.block('MG_common', cc, bank=0)
        b.export('MGIntro'); b.export('MGHearts'); b.export('MGWipe'); b.export('MGEnd'); b.export('MGScore'); b.export('MGRnd'); b.export('MGSeed'); b.export('MGStart')
