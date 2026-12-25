# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Minigame language and compiler.

A minigame is a small JSON program (docs/MINIGAMES.md). It compiles to bank-0 code that calls the game's own
routines (drawing, keys, sound, pet animation, reactions), because code running in bank 1 cannot call bank-0
routines and return; its pictures and their drawing code live in bank 1, entered through 4-word doors in bank 0.
Variables are nibbles in the minigame RAM area 0x80-0x8F (the stock game uses the same area).

Program:
  {"name": "hilo", "title": "HI-LO", "vars": ["rounds", "wins", ...],
   "pictures": {"back": {"rows": ["....", ...]}, "baby": {"pose_of": 1, "pose": 0, "mirror": false}},
   "start": [statements]}
"""
from . import isa

VAR0, NVARS, KEYVAR = 0x80, 15, 0x8F           # 0x80-0x8E program variables, 0x8F = last keys read
BUILTIN = {'happy': 0x41, 'hunger': 0x40, 'event': 0x5C, 'seconds': 0x10, 'discipline': 0x43,   # the pet's own RAM
           'idle': 0x57,                                                                       # idle seconds left (15 -> 0)
           'odds': 0x245, 'suspense_win': 0x246, 'suspense_lose': 0x247}                           # its settings (P1)


class GameError(Exception):
    pass


# services per family: CALZ helpers (same in P1 and P2) and bank-0 routines
CALZ = dict(xp0=0xEF, xp0b=0xF2, xp1=0xF5, clear=0x40, present=0x56, show=0xDE, wait=0x3C, keys=0x21, sound=0xBC, beep=0xBB,
            asleep=0xB3, sick=0xFB, overlays=0x54)
ROUTINES = {
 'P1': dict(NO=0x061E, BACK=0x0622, EXIT=0x0517, ADDHEART=0x0CE5, CHARSTATE=0x0465, DRAWCHAR=0x0486, TURN=0x03EE,
            ROUND=0x0900, SCHED=0x0F00, REACT=0x08A9),
 'P2': dict(NO=0x0600, BACK=0x0604, EXIT=0x0517, ADDHEART=0x0CE2, CHARSTATE=0x0465, DRAWCHAR=0x0486, TURN=0x03EE,
            ROUND=0x0900, SCHED=0x0F00, REACT=0x08A9),
}
STATEMENTS = ('start_checks', 'intro', 'set', 'add', 'sub', 'clear', 'present', 'wait', 'glyph', 'digit', 'picture',
              'picture_n', 'text', 'pet', 'sound', 'beep', 'react', 'reward', 'penalty', 'weight_down', 'score', 'read_keys',
              'idle_reset', 'if', 'loop', 'while', 'repeat', 'break', 'end', 'quit', 'exit', 'no', 'goto', 'do')
CONDITIONS = ('==', '!=', '<', '<=', '>', '>=', 'key', 'idle_over', 'round_win', 'odd', 'asleep', 'event_due', 'not', 'and', 'or')
BANDS = {'top': 0x00, 'bottom': 0x80}

# Argument kinds of each statement and condition, for editors (the app's game editor reads this; tests/test_gui.py
# checks it names exactly STATEMENTS and CONDITIONS). A kind ending in "?" is optional (only as the last argument).
#   var: a variable name   value: 0-15, a variable or ["random", n]   nvar: a number or a variable   ticks: 1-255
#   glyph: a small-graphic id 0-255   x: column 0-28   band: top / bottom   digit: 0-9 or a variable
#   pic / pics: picture name(s)   text8: 8 glyph ids   pet: show / draw / overlays / look_left / look_right / state
#   sound: "0xNN" or a jingle name   count: 0-15   winlose: win / lose   heart: happy / hunger   happy: happy
#   cond: a condition   block: statements   label: a label or "0xADDR"   nibble: 0-15   routine: a routine name
#   key: A / B / C   conds: two or more conditions
ARGS = {'start_checks': [], 'intro': ['block?'], 'set': ['var', 'value'], 'add': ['var', 'value'], 'sub': ['var', 'value'],
        'clear': [], 'present': [], 'wait': ['ticks'], 'glyph': ['glyph', 'x', 'band'], 'digit': ['digit', 'x', 'band'],
        'picture': ['pic', 'x', 'band'], 'picture_n': ['pics', 'nvar', 'x', 'band'], 'text': ['text8'], 'pet': ['pet'],
        'sound': ['sound', 'count?'], 'beep': [], 'react': ['winlose', 'sound?'], 'reward': ['heart'], 'penalty': ['happy'],
        'weight_down': [], 'score': ['var', 'nvar'], 'read_keys': [], 'idle_reset': [], 'if': ['cond', 'block', 'block?'],
        'loop': ['block'], 'while': ['cond', 'block'], 'repeat': ['nvar', 'block'], 'break': [], 'end': [], 'quit': [],
        'exit': [], 'no': [], 'goto': ['label', 'nibble?'], 'do': ['routine']}
COND_ARGS = {'==': ['nvar', 'nvar'], '!=': ['nvar', 'nvar'], '<': ['nvar', 'nvar'], '<=': ['nvar', 'nvar'], '>': ['nvar', 'nvar'],
             '>=': ['nvar', 'nvar'], 'key': ['key'], 'idle_over': [], 'round_win': [], 'odd': ['var'], 'asleep': [],
             'event_due': [], 'not': ['cond'], 'and': ['conds'], 'or': ['conds']}


XP0 = (0xEF, 0xF2)                             # CALZ helpers that set XP = 0 (EF loses A, F2 loses B)


class _C:
    def __init__(self, prog, family, name):
        self.family, self.name, self.R = family, name, ROUTINES[family]
        self.vars = {}
        for i, v in enumerate(prog.get('vars', [])):
            if v in self.vars: raise GameError(f'variable {v!r} declared twice')
            self.vars[v] = VAR0 + i
        for v, a in prog.get('ram', {}).items():    # named RAM nibbles of the game (e.g. a menu's remembered choice)
            if v in self.vars or v in BUILTIN: raise GameError(f'ram name {v!r} is already a variable')
            a = int(a, 16) if isinstance(a, str) else a
            if not 0 <= a < 0x280: raise GameError(f'ram {v}: 0x000-0x27F')
            self.vars[v] = a
        self.hidden = len(self.vars)
        self.pics = prog.get('pictures', {}); self.out = []; self.n = 0; self.loops = []
        self.draws = 0; self.frame_warn = []; self.xp0 = False; self.xv = None; self.used_pics = set(); self.groups = {}

    def lab(self, k='l'):
        self.n += 1; return f'{self.name}_{k}{self.n}'

    def e(self, *ins):
        self.out.append(ins)
        op = ins[0]
        if op == 'label' or op in ('CALL', 'JPBA') or (op == 'CALZ' and ins[1] not in XP0): self.xp0 = False; self.xv = None
        elif op == 'CALZ': self.xp0 = True; self.xv = None              # XP0 helper (it leaves X alone, but be safe)
        elif op == 'LDX': self.xv = ins[1]
        elif op in ('LBPX', 'LDPX', 'LDPXI', 'INCX', 'LDXP', 'LDXH', 'LDXL', 'ADCXH', 'ADCXL'): self.xv = None
        if op == 'LDXP': self.xp0 = False

    def var(self, v):
        if isinstance(v, str) and v in self.vars: return self.vars[v]
        if isinstance(v, str) and v in BUILTIN: return BUILTIN[v]
        raise GameError(f'unknown variable {v!r} (declare it in "vars", or use {", ".join(BUILTIN)})')

    def temp(self):
        if self.hidden >= NVARS: raise GameError(f'too many variables (at most {NVARS}, counting one per repeat loop)')
        a = VAR0 + self.hidden; self.hidden += 1; return a

    def x(self, addr, keep='A'):               # point X at a RAM nibble (services may change XP); keep = register(s) to keep
        if addr >> 8:                          # page 1 / 2: set XP without losing A
            self.e('PUSH', 'A'); self.e('LDI', 'A', addr >> 8); self.e('LDXP', 'A'); self.e('POP', 'A'); self.e('LDX', addr & 0xFF)
            self.xp0 = False; self.xv = None; return
        if not self.xp0:                       # XP0 via A (CALZ EF) or via B (CALZ F2)
            if keep == 'AB': self.e('PUSH', 'A'); self.e('CALZ', CALZ['xp0']); self.e('POP', 'A'); self.xp0 = True
            else: self.e('CALZ', CALZ['xp0b'] if keep == 'A' else CALZ['xp0'])
        if self.xv != addr: self.e('LDX', addr)

    def val(self, v, keep=''):                 # value into A (keep 'B': B stays as it is)
        if isinstance(v, int):
            if not 0 <= v <= 15: raise GameError(f'value {v} is not a nibble (0-15)')
            self.e('LDI', 'A', v)
        elif isinstance(v, list) and v and v[0] == 'random':
            n = v[1]
            if not 1 <= n <= 16: raise GameError('random needs a range of 1-16')
            if n == 16: self.x(0x5A, keep or 'A'); self.e('LD', 'A', 'MX')
            else:
                if keep: self.e('PUSH', 'B')
                self.e('LDI', 'B', n); self.e('CALL', 'MGRnd')                 # shared: common_code()
                if keep: self.e('POP', 'B')
        else:
            self.x(self.var(v), keep or 'A'); self.e('LD', 'A', 'MX')

    # ---------------------------------------------------------- conditions: jump to `fail` unless true
    def cond(self, c, fail):
        if not isinstance(c, list) or not c or c[0] not in CONDITIONS: raise GameError(f'unknown condition {c!r}')
        op = c[0]
        if op == 'key':
            bit = {'A': 4, 'B': 2, 'C': 1}.get(c[1])
            if bit is None: raise GameError('key is A, B or C')
            self.x(KEYVAR); self.e('FAN', 'MX', bit); self.e('JPZ', fail); return
        if op == 'asleep': self.e('CALZ', CALZ['asleep']); self.e('JPZ', fail); return
        if op == 'event_due': self.e('CALL', self.R['SCHED']); self.e('JPZ', fail); return   # the life scheduler has an event (or a time-out)
        if op == 'odd': self.x(self.var(c[1])); self.e('FAN', 'MX', 1); self.e('JPZ', fail); return
        if op == 'idle_over': self.x(0x57); self.e('CPI', 'MX', 0); self.e('JPNZ', fail); return
        if op == 'round_win':                  # the stock left/right game's decision (settings odds); C = win
            self.e('CALL', 'MGSeed'); self.e('LDX', 0x5A); self.e('LD', 'MX', 'A')   # stir its counter (else it follows the game's timing)
            self.e('CALZ', CALZ['xp0']); self.e('LDI', 'A', 2); self.e('LDYP', 'A')
            self.e('LDY', 0x45); self.e('LD', 'A', 'MY'); self.e('CALL', self.R['ROUND']); self.e('JPNC', fail); return
        if op == 'not':
            ok = self.lab(); self.cond(c[1], ok); self.e('JP', fail); self.e('label', ok); return
        if op == 'and':
            for cc in c[1:]: self.cond(cc, fail)
            return
        if op == 'or':
            ok = self.lab()
            for cc in c[1:-1]:
                nxt = self.lab(); self.cond(cc, nxt); self.e('JP', ok); self.e('label', nxt)
            self.cond(c[-1], fail); self.e('label', ok); return
        a, b = c[1], c[2]
        if isinstance(a, int) and isinstance(b, int): raise GameError(f'comparing two numbers: {c}')
        if isinstance(a, int):                 # constant OP variable  ->  variable FLIPPED-OP constant
            a, b, op = b, a, {'<': '>', '>': '<', '<=': '>=', '>=': '<=', '==': '==', '!=': '!='}[op]
        if isinstance(b, int):                 # variable OP constant
            if not 0 <= b <= 15: raise GameError(f'{b} is not a nibble (0-15)')
            if op == '>':
                if b == 15: self.e('JP', fail); return
                op, b = '>=', b + 1
            if op == '<=':
                if b == 15: return
                op, b = '<', b + 1
            self.x(self.var(a)); self.e('CPI', 'MX', b)
        else:                                  # variable OP variable
            if op in ('>', '<='): a, b, op = b, a, ('<' if op == '>' else '>=')
            self.x(self.var(a)); self.e('LD', 'A', 'MX'); self.x(self.var(b), 'A'); self.e('CP', 'A', 'MX')
        self.e({'==': 'JPNZ', '!=': 'JPZ', '<': 'JPNC', '>=': 'JPC'}[op], fail)

    # ---------------------------------------------------------- statements
    def block(self, stmts):
        for s in stmts: self.stmt(s)

    def stmt(self, s):
        if not isinstance(s, list) or not s or s[0] not in STATEMENTS:
            raise GameError(f'unknown statement {s!r}; statements: {", ".join(STATEMENTS)}')
        k = s[0]; R = self.R
        if k == 'start_checks':                # asleep -> back to the menu; sick or discipline call -> "no"
            self.e('CALL', 'MGStart')         # shared: common_code() (it leaves the game itself when the pet can't play)
        elif k == 'intro':                     # hearts screen with the game jingle, then the stock wipe into the game screen
            if len(s) > 1:                     # ["intro", [statements]]: draw the first game screen (not shown) for the wipe
                self.e('CALL', 'MGHearts'); self.block(s[1]); self.e('CALL', 'MGWipe')
            else: self.e('CALL', 'MGIntro')   # shared by all games: common_code()
        elif k == 'set':
            if isinstance(s[2], int):
                if not 0 <= s[2] <= 15: raise GameError(f'value {s[2]} is not a nibble (0-15)')
                self.x(self.var(s[1])); self.e('LDI', 'MX', s[2])
            else: self.val(s[2]); self.x(self.var(s[1])); self.e('LD', 'MX', 'A')
        elif k in ('add', 'sub'):
            if isinstance(s[2], int):
                n = s[2] if k == 'add' else (16 - s[2]) & 0xF; self.x(self.var(s[1])); self.e('ADDI', 'MX', n)
            else:
                self.val(s[2]); self.x(self.var(s[1])); self.e('ADD' if k == 'add' else 'SUB', 'MX', 'A')
        elif k == 'clear': self.e('CALZ', CALZ['clear']); self.draws = 0
        elif k == 'present':
            self.e('CALZ', CALZ['present'])
            if self.draws > 24: self.frame_warn.append(self.draws)
            self.draws = 0
        elif k == 'wait':
            if not 1 <= s[1] <= 255: raise GameError('wait takes 1-255 ticks')
            self.e('LDX', s[1]); self.e('CALZ', CALZ['wait'])
        elif k in ('glyph', 'digit'):          # small graphic id (or a variable's digit) at column x, band top / bottom
            x, band = s[2], BANDS.get(s[3])
            if band is None or not 0 <= x <= 28: raise GameError(f'{k}: x 0-28, band top / bottom')
            if k == 'digit' or isinstance(s[1], str): self.val(s[1]); self.e('LDI', 'B', 0)
            else: self.e('LDI', 'A', s[1] & 0xF); self.e('LDI', 'B', s[1] >> 4)
            self.e('LDX', band | 2 * x); self.e('CALL', 'DG'); self.draws += 1
        elif k == 'picture':
            name, x, band = s[1], s[2], BANDS.get(s[3])
            if name not in self.pics: raise GameError(f'unknown picture {name!r}')
            if band is None: raise GameError('picture band: top / bottom')
            if band and any(h for h, *_ in self.pieces[name]): raise GameError(f'picture {name!r} is 16 rows high: draw it at band top')
            self.used_pics.add(name)
            self.e('CALZ', CALZ['xp1']); self.e('LDX', band | 2 * x); self.e('CALL', f'{self.name}_draw_{name}')
            self.draws += sum(g[2] for g in self.pieces[name])
        elif k == 'picture_n':                 # one of several pictures, chosen by a variable (0 = the first)
            names, v, x, band = s[1], s[2], s[3], s[4]
            if not names or len(names) > 16: raise GameError('picture_n: 1-16 pictures')
            for nm in names:
                if nm not in self.pics: raise GameError(f'unknown picture {nm!r}')
                if BANDS.get(band) is None: raise GameError('picture band: top / bottom')
                if BANDS[band] and any(h for h, *_ in self.pieces[nm]): raise GameError(f'picture {nm!r} is 16 rows high: draw it at band top')
            gid = self.groups.setdefault(tuple(names), len(self.groups))
            if isinstance(v, str): self.x(self.var(v)); self.e('LD', 'B', 'MX')
            else: self.val(v); self.e('LD', 'B', 'A')
            self.e('CALZ', CALZ['xp1']); self.e('LDX', BANDS[band] | 2 * x)
            self.e('CALL', f'{self.name}_draw_n{gid}')
            self.draws += max(sum(g[2] for g in self.pieces[nm]) for nm in names)
        elif k == 'text':                      # 8 glyph ids into the text buffer (two rows of four), shown with `present`
            if len(s[1]) != 8: raise GameError('text takes 8 glyph ids (FF = blank)')
            self.e('CALZ', CALZ['xp0']); self.e('LDX', 0x90)
            for g in s[1]: self.e('LBPX', g)
            self.e('CALZ', CALZ['show'])
        elif k == 'pet':
            what = s[1]
            if what == 'show': self.e('CALZ', CALZ['clear']); self.e('CALL', R['DRAWCHAR']); self.e('CALZ', CALZ['overlays'])
            elif what == 'draw': self.e('CALZ', CALZ['clear']); self.e('CALL', R['DRAWCHAR'])          # then glyphs, then overlays
            elif what == 'overlays': self.e('CALZ', CALZ['overlays'])                                # overlays + show the frame
            elif what in ('look_left', 'look_right'):
                self.x(0x3A); self.e('LBPX', 0x10); self.e('LDI', 'A', 0); self.e('LDI', 'B', 0 if what == 'look_left' else 8); self.e('CALL', R['TURN'])   # then glyphs, then overlays
            elif what == 'state':
                self.x(0x5E); self.e('LDI', 'MX', s[2]); self.e('CALL', R['CHARSTATE'])
            else: raise GameError('pet: show, draw, overlays, look_left, look_right, state N')
            self.draws += 4
        elif k == 'sound':
            try: off = int(s[1], 16) & 0xFF
            except (TypeError, ValueError): raise GameError(f'sound {s[1]!r}: a stock id "0xNN", or a jingle name (resolved by the sounds module in a project)') from None
            if len(s) > 2:                      # ["sound", id, n]: n + 1 times through its repeat (0 = once), then stop
                if not 0 <= s[2] <= 15: raise GameError('sound repeats: 0-15')
                self.e('LDI', 'A', s[2]); self.e('LDY', off); self.e('CALZ', 0xB7)
            else: self.e('LDY', off); self.e('CALZ', CALZ['sound'])
        elif k == 'beep': self.e('CALZ', CALZ['beep'])
        elif k == 'react':                     # the pet's stock happy / angry reaction with the round jingle
            if s[1] not in ('win', 'lose'): raise GameError('react win / lose [jingle]')
            j = int(s[2], 16) & 0xFF if len(s) > 2 else (0x83 if s[1] == 'win' else 0x9E)
            self.e('LDY', j); self.e('CALL', 'WinY' if s[1] == 'win' else 'LoseY')
        elif k == 'reward':                    # +1 heart (happy / hunger)
            self.e('CALZ', CALZ['xp0']); self.e('LDX', {'happy': 0x41, 'hunger': 0x40}[s[1]]); self.e('CALL', R['ADDHEART'])
        elif k == 'penalty':
            if s[1] != 'happy': raise GameError('penalty happy')
            self.e('CALL', 'Lose1')
        elif k == 'weight_down': self.e('CALL', 'Weight')
        elif k == 'score':                     # stock score screen: face  wins VS losses
            if not any(ln == ('label', f'{self.name}_score') for ln in self.out): self.e('label', f'{self.name}_score')
            if isinstance(s[2], int): self.e('LDI', 'B', s[2])
            else: self.val(s[2]); self.e('LD', 'B', 'A')
            self.val(s[1], 'B'); self.e('CALL', 'MGScore')   # A wins, B rounds
        elif k == 'read_keys':                 # keys pressed since the last read -> conditions ["key", "A" / "B" / "C"]
            self.e('CALZ', CALZ['keys']); self.x(KEYVAR, 'B'); self.e('LD', 'MX', 'B')
        elif k == 'idle_reset': self.x(0x57); self.e('LDI', 'MX', 0xF)
        elif k == 'if':
            no, done = self.lab(), self.lab()
            self.cond(s[1], no); self.block(s[2])
            if len(s) > 3 and s[3]: self.e('JP', done); self.e('label', no); self.block(s[3]); self.e('label', done)
            else: self.e('label', no)
        elif k in ('loop', 'while'):
            top, end = self.lab('top'), self.lab('end')
            self.e('label', top)
            if k == 'while': self.cond(s[1], end)
            self.loops.append(end); self.block(s[-1]); self.loops.pop()
            self.e('JP', top); self.e('label', end)
        elif k == 'repeat':
            t = self.temp(); top, end = self.lab('top'), self.lab('end')
            self.val(s[1]); self.x(t); self.e('LD', 'MX', 'A')
            self.e('label', top); self.x(t); self.e('CPI', 'MX', 0); self.e('JPZ', end)
            self.loops.append(end); self.block(s[2]); self.loops.pop()
            self.x(t); self.e('ADDI', 'MX', 0xF); self.e('JP', top); self.e('label', end)
        elif k == 'break':
            if not self.loops: raise GameError('break outside a loop')
            self.e('JP', self.loops[-1])
        elif k == 'end':                       # standard ending: C held -> quit; else back to the game menu (or an event)
            self.e('JP', 'MGEnd')
        elif k == 'quit': self.e('JP', 'Quit')                 # with a beep (C pressed)
        elif k == 'exit': self.e('JP', R['EXIT'])               # silently (idle timeout)
        elif k == 'no': self.e('JP', R['NO'])
        elif k == 'do':                        # ["do", routine]: run one of the program's "routines" and come back
            if s[1] not in self.routines: raise GameError(f'unknown routine {s[1]!r} (define it in "routines")')
            self.e('CALL', f'{self.name}_r_{s[1]}')
        elif k == 'goto':                      # ["goto", label or "0xADDR", A?]: leave for that code (A = a value it expects)
            t = s[1]
            if isinstance(t, str) and t.lower().startswith('0x'): t = int(t, 16)
            if isinstance(t, int) and not 0 <= t < 0x1000: raise GameError('goto: a bank-0 address 0x0000-0x0FFF')
            if len(s) > 2:
                if not 0 <= s[2] <= 15: raise GameError('goto: A is 0-15')
                self.e('LDI', 'A', s[2])
            self.e('JP', t)


def common_code(family, seed):
    """bank-0 code every compiled game shares (placed once per ROM): MGStart, MGScore, MGRnd, MGIntro, MGEnd.
    seed: a page-0 RAM nibble for the random numbers"""
    R = ROUTINES[family]
    return [('label', 'MGStart'),             # asleep -> back to the menu; sick or discipline call -> "no"; else RET
            ('CALZ', CALZ['asleep']), ('JPNZ', 'MGStart1'), ('CALZ', CALZ['sick']), ('JPNZ', 'MGStart2'),
            ('CALL', 'Disc'), ('JPNZ', 'MGStart2'), ('RET',),
            ('label', 'MGStart1'), ('INCSP',), ('INCSP',), ('INCSP',), ('JP', R['BACK']),       # drop the game's return
            ('label', 'MGStart2'), ('INCSP',), ('INCSP',), ('INCSP',), ('JP', R['NO']),
            ('label', 'MGScore'),             # score screen: face  A VS B-A  (A wins of B rounds)
            ('SUB', 'B', 'A'), ('PUSH', 'A'), ('CALZ', CALZ['xp0']), ('POP', 'A'), ('LDX', 0x90),
            ('LBPX', 0x18), ('LBPX', 0xFF), ('LBPX', 0x1D), ('LBPX', 0xFF),
            ('LDPX', 'MX', 'A'), ('LDPXI', 0), ('LBPX', 0x0F), ('LDPX', 'MX', 'B'), ('LDPXI', 0),
            ('LDY', 0xE5), ('CALL', 'Show'), ('LDX', 0x52), ('CALZ', CALZ['wait']), ('RET',),
            ('label', 'MGRnd'),               # A = random 0 .. B-1
            ('PUSH', 'B'), ('CALL', 'MGSeed'), ('POP', 'B'),
            ('label', 'MGRnd1'), ('CP', 'A', 'B'), ('JPC', 'MGRnd2'), ('SUB', 'A', 'B'), ('JP', 'MGRnd1'),
            ('label', 'MGRnd2'), ('RET',),
            ('label', 'MGSeed'),              # A = seed = seed * 5 + 3 + the 36 Hz counter (draws in a row differ); XP = 0
            ('CALZ', CALZ['xp0']), ('LDX', seed), ('LD', 'A', 'MX'),
            ('ADD', 'A', 'A'), ('ADD', 'A', 'A'), ('ADD', 'A', 'MX'), ('ADDI', 'A', 3), ('LDX', 0x5A), ('ADD', 'A', 'MX'),
            ('LDX', seed), ('LD', 'MX', 'A'), ('RET',),
            ('label', 'MGIntro'),             # hearts screen with the game jingle, then the stock wipe into the screen
            ('CALL', 'MGHearts'),
            ('label', 'MGWipe'),              # the stock wipe into the screen, then its scroll offset (M2A-2B) back to 0
            ('LDI', 'B', 0xC), ('CALL', 0x0500), ('CALZ', CALZ['xp0']), ('LDX', 0x2A), ('LBPX', 0x00), ('RET',),
            ('label', 'MGHearts'),            # the hearts screen alone (the game then draws its first screen)
            ('CALL', 'Intro'), ('LDX', 0x0D), ('CALZ', CALZ['wait']), ('RET',),
            ('label', 'MGEnd'),               # standard ending: C held -> quit; else back to the game menu (or an event)
            ('CALZ', CALZ['xp0']), ('LDX', 0x29), ('FAN', 'MX', 1), ('JPNZ', 'Quit'),
            ('CALL', R['SCHED']), ('JPZ', 'GMenu'), ('JP', R['EXIT'])]


def _loops_wait(stmts, path='start', routines=None):
    routines = routines or {}
    """every loop must show a frame or wait (else the pet's life and the keys stop while it spins)"""
    probs = []
    def has(stmts):
        for s in stmts:
            if not isinstance(s, list) or not s: continue
            if s[0] in ('present', 'wait', 'react', 'score', 'intro', 'end', 'quit', 'exit', 'no', 'goto') or (s[0] == 'pet' and s[1] in ('show', 'overlays')): return True
            if s[0] == 'if' and (has(s[2]) or (len(s) > 3 and has(s[3] or []))): return True
            if s[0] == 'do' and s[1] in routines and has(routines[s[1]]): return True
            if s[0] in ('loop', 'while', 'repeat') and has(s[-1]): return True
        return False
    def walk(stmts, p):
        for i, s in enumerate(stmts):
            if not isinstance(s, list) or not s: continue
            if s[0] in ('loop', 'while', 'repeat'):
                if not has(s[-1]): probs.append(f'{p}[{i}] {s[0]}: the loop never shows a frame or waits')
                walk(s[-1], f'{p}[{i}]')
            if s[0] == 'if': walk(s[2], f'{p}[{i}].then'); walk(s[3] if len(s) > 3 and s[3] else [], f'{p}[{i}].else')
    walk(stmts, path)
    return probs


def check(prog):
    """problems a program has before compiling (plain language); [] = fine"""
    probs = []
    for k in ('name', 'start'):
        if k not in prog: probs.append(f'missing "{k}"')
    if probs: return probs
    if not prog['name'].isidentifier(): probs.append('name: letters, digits and _ only')
    if len(prog.get('vars', [])) > NVARS: probs.append(f'at most {NVARS} variables')
    probs += _loops_wait(prog['start'], routines=prog.get('routines'))
    for r, body in prog.get('routines', {}).items(): probs += _loops_wait(body, f'routines.{r}', prog.get('routines'))
    flat = json_flat(prog['start']) + [x for body in prog.get('routines', {}).values() for x in json_flat(body)]
    if not any(s[0] in ('end', 'quit', 'exit', 'no', 'goto') for s in flat): probs.append('the game never ends: use "end" (back to the menu) or "quit"')
    if prog.get('kind') != 'menu' and not any(s[0] == 'start_checks' for s in flat): probs.append('use "start_checks" first (a sleeping pet must not play)')
    for n, p in prog.get('pictures', {}).items():
        if 'rows' in p: probs += _pic_problem(n, picture_rows(p))
        elif 'pose_of' not in p: probs.append(f'picture {n}: give "rows" or "pose_of" / "pose"')
    return probs


def _pic_problem(n, r):
    if len(r) not in (8, 16) or any(len(x) != len(r[0]) for x in r) or len(r[0]) % 4 or not 4 <= len(r[0]) <= 32:
        return [f'picture {n}: 8 or 16 rows, all the same width, a multiple of 4 columns (4-32)']
    return []


def json_flat(stmts):
    out = []
    for s in stmts:
        if not isinstance(s, list) or not s: continue
        out.append(s)
        if s[0] == 'if': out += json_flat(s[2]) + json_flat(s[3] if len(s) > 3 and s[3] else [])
        if s[0] == 'intro' and len(s) > 1: out += json_flat(s[1])
        if s[0] in ('loop', 'while', 'repeat'): out += json_flat(s[-1])
    return out


def picture_rows(p, W=None):
    if 'rows' in p: rows = p['rows']
    else:
        from . import sprites
        a, b = sprites.poses(W)[p['pose_of']][p.get('pose', 0)]
        rows = sprites.frame(W, a, b)
        if p.get('mirror'): rows = [r[::-1] for r in rows]
    if 'crop' in p:                            # [first column, last column + 1], multiples of 4
        x0, x1 = p['crop']; rows = [r[x0:x1] for r in rows]
    if p.get('band') in ('top', 'bottom'):     # keep 8 rows of a 16-row picture
        rows = rows[:8] if p['band'] == 'top' else rows[8:]
    return rows


def count_pieces(prog, W=None):
    return sum((len(r) // 8) * (len(r[0]) // 4) for r in (picture_rows(p, W) for p in prog.get('pictures', {}).values()))


def layouts(prog, family, W):
    """the piece layouts to try, best first: whole groups or one piece at a time, the one with fewer drawing words
    first (then fewer words in all); a layout that cannot be made at all is left out"""
    out = []
    for sp in (False, True):
        try: r = compile_game(prog, family, W, None, True, split=sp)
        except GameError: continue
        dw = sum(1 for ln in r[3] if ln[0] != 'label'); out.append((dw, 4 * len(r[1]) + dw, sp))
    if prog.get('prefer') == 'fewest_words': out = [(t, d, sp) for d, t, sp in out]     # scenes: the tile budget counts pieces
    return [sp for *_, sp in sorted(out)] or [True]


def compile_game(prog, family, W, slots=None, with_bank1=False, split=None):
    """-> (code lines, pieces {page offset: 4 column bytes}, warnings[, bank-1 code]). slots: the free page offsets
    (multiples of 4) of the bank-1 page the pieces go to. A piece is drawn by JPBA with B:A = its offset; up to 4
    pieces side by side sit at offsets o, o+4, .. in one 16-word row of the page and are drawn by one call to
    <name>_R1 .. _R4 (pt_code())"""
    probs = check(prog)
    if probs: raise GameError('; '.join(probs))
    if split is None:                         # both ways (whole groups / one piece at a time, every equal piece shared): the
        out = []                              # one with fewer drawing words (bank-1 code needs longer free runs than the
        for sp in (False, True):              # 4-word pieces do: choosing by the total crowded bank 1 so much that the
                                              # pack games + behind_pet no longer fitted), then fewer words in all
            try: r = compile_game(prog, family, W, slots, True, split=sp)
            except GameError as e:
                if 'free 4 x 8 pieces' not in str(e): raise
                continue
            dw = sum(1 for ln in r[3] if ln[0] != 'label'); tw = 4 * len(r[1]) + dw
            out.append((tw, dw, sp, r) if prog.get('prefer') == 'fewest_words' else (dw, tw, sp, r))
        if not out: return compile_game(prog, family, W, slots, with_bank1, split=True)        # its own message
        r = min(out, key=lambda x: (x[0], x[1], x[2]))[3]
        return r if with_bank1 else r[:3]
    c = _C(prog, family, prog['name'])
    pieces, c.pieces = {}, {}
    free = sorted(set(slots if slots is not None else range(0x10, 0x100, 4)))
    for n, p in prog.get('pictures', {}).items():
        rows = picture_rows(p, W); w = len(rows[0]); lst = []
        bad = _pic_problem(n, rows)
        if bad: raise GameError(bad[0])
        for half in range(len(rows) // 8):
            band = rows[8 * half: 8 * half + 8]
            cols = [[sum(1 << y for y in range(8) if band[y][x0 + kk] == '#') for kk in range(4)] for x0 in range(0, w, 4)]
            if split:
                for cc in cols:
                    same = next((o for o in sorted(pieces) if pieces[o] == cc), None)
                    if same is None:
                        if not free: raise GameError(f'pictures need more free 4 x 8 pieces in their page (picture {n!r})')
                        same = free.pop(0); pieces[same] = cc
                    lst.append((half, same, 1))
                continue
            for g in range(0, len(cols), 4):                 # up to 4 pieces drawn by one call: same B, A + 4 each
                grp = cols[g:g + 4]; m = len(grp)
                same = next((o for o in sorted(pieces) if (o & 0xF) + 4 * (m - 1) <= 0xC and all(pieces.get(o + 4 * i) == grp[i] for i in range(m))), None)
                if same is not None: lst.append((half, same, m)); continue        # the same pixels already in the page: share them
                at = next((o for o in free if (o & 0xF) + 4 * (m - 1) <= 0xC and all(o + 4 * i in free for i in range(m))), None)
                if at is None: raise GameError(f'pictures need more free 4 x 8 pieces in their page (picture {n!r})')
                for i, cc in enumerate(grp): pieces[at + 4 * i] = cc; free.remove(at + 4 * i)
                lst.append((half, at, m))
        c.pieces[n] = lst
    c.routines = prog.get('routines', {})
    for r in c.routines:
        if not str(r).isidentifier(): raise GameError(f'routine name {r!r}: letters, digits, _')
    c.e('label', f'MG_{c.name}'); c.block(prog['start'])
    last = [ln for ln in c.out if ln[0] != 'label'][-1:]
    if not last or last[0][0] not in ('JP', 'RET'): c.e('JP', 'Quit')         # never fall off the end
    for r, body in c.routines.items():        # routines: CALLed; a "break" inside cannot leave the caller's loop
        loops, c.loops = c.loops, []
        c.e('label', f'{c.name}_r_{r}'); c.block(body); c.e('RET'); c.loops = loops
    b1 = []                                   # bank-1 code: one drawing routine per picture (X = top-left in VRAM, XP = 1)
    for name in sorted(c.used_pics):          # pictures drawn by name: a bank-0 door into bank 1
        c.e('label', f'{c.name}_draw_{name}'); c.e('PUSHF'); c.e('DI'); c.e('JP', f'{c.name}_D_{name}')
    for names, gid in c.groups.items():       # pictures chosen by a variable (in B): the choice is made in bank 1
        c.e('label', f'{c.name}_draw_n{gid}'); c.e('PUSHF'); c.e('DI'); c.e('JP', f'{c.name}_N{gid}')
        b1.append(('label', f'{c.name}_N{gid}'))
        for i, nm in enumerate(names[:-1]): b1 += [('CPI', 'B', i), ('JPZ', f'{c.name}_D_{nm}')]
        b1.append(('JP', f'{c.name}_D_{names[-1]}'))
    for name in sorted(c.used_pics | {nm for g in c.groups for nm in g}):
        b1.append(('label', f'{c.name}_D_{name}'))
        lst = c.pieces[name]; w = 4 * sum(m for h, _, m in lst if h == 0)
        skip = 0                              # blank pieces not drawn yet (programs that draw on a cleared screen)
        blank = lambda st, m: prog.get('blank_pieces') == 'skip' and all(not any(pieces.get(st + 4 * k, [1])) for k in range(m))
        def flush():
            nonlocal skip
            if skip:
                d = 8 * skip
                while d: e = min(d, 0xF8); b1.extend([('RSTC',), ('ADCXL', e & 0xF), ('ADCXH', e >> 4)]); d -= e
                skip = 0
        regs, low = (None, None), False
        for i, (half, step, m) in enumerate(lst):
            if half == 1 and not low:                                            # top band done: X += 0x80 - 2w
                low = True; flush()
                if i: d = (0x80 - 2 * w) & 0xFF; b1 += [('RSTC',), ('ADCXL', d & 0xF), ('ADCXH', d >> 4)]
            if blank(step, m) and all(blank(s2, m2) for h2, s2, m2 in lst[i:]): break    # nothing more to draw
            if blank(step, m): skip += m; continue
            flush()
            # B:A = the piece. The pieces (LBPX ... RETD) and the runner leave B as it was and A moved on by 4 a piece
            # after the first, so a load of the value already there is left out: a tile drawn again costs one CALL
            if regs[0] != step >> 4: b1.append(('LDI', 'B', step >> 4))
            if regs[1] != step & 0xF: b1.append(('LDI', 'A', step & 0xF))
            b1.append(('CALL', f'{c.name}_R{m}'))
            regs = (step >> 4, (step + 4 * (m - 1)) & 0xF)
        b1.append(('JP', f'{c.name}_BK'))
    warn = [f'a frame draws {n} things before it is shown (redraws take about 0.35 s; keep it under ~24)' for n in c.frame_warn]
    out = optimize(c.out, entries={f'MG_{c.name}'})
    return (out, pieces, warn, b1) if with_bank1 else (out, pieces, warn)


JCC = {'JPZ': 'JPNZ', 'JPNZ': 'JPZ', 'JPC': 'JPNC', 'JPNC': 'JPC'}
_XCLOB = ('LBPX', 'LDPX', 'LDPXI', 'ACPX', 'SCPX', 'INCX', 'ADCXH', 'ADCXL', 'LDXH', 'LDXL')


def optimize(lines, entries=()):
    """smaller code, same behaviour: jump fixes (a skip over a jump becomes one inverted jump; jumps to the next line,
    jumps to jumps and code nobody reaches go) and dropped XP / X loads whose value is already known on every path"""
    L = list(lines)
    while True:
        n0 = len(L)
        lab = {ln[1]: i for i, ln in enumerate(L) if ln[0] == 'label'}
        def first(i):                          # first instruction at / after i (skipping labels)
            while i < len(L) and L[i][0] == 'label': i += 1
            return i
        for i, ln in enumerate(L):             # thread jumps to jumps
            if ln[0] in ('JP',) + tuple(JCC) and isinstance(ln[1], str) and ln[1] in lab:
                j = first(lab[ln[1]])
                if j < len(L) and L[j][0] == 'JP' and L[j][1] != ln[1] and j != i: L[i] = (ln[0], L[j][1])
        out = []; i = 0
        while i < len(L):
            ln = L[i]
            if ln[0] in JCC and i + 2 < len(L) and L[i + 1][0] == 'JP' and L[i + 2] == ('label', ln[1]):
                out.append((JCC[ln[0]], L[i + 1][1])); i += 2; continue
            if ln[0] in ('JP',) + tuple(JCC) and isinstance(ln[1], str):
                j = i + 1
                while j < len(L) and L[j][0] == 'label' and L[j][1] != ln[1]: j += 1
                if j < len(L) and L[j] == ('label', ln[1]): i += 1; continue
            out.append(ln); i += 1
            if ln[0] in ('JP', 'RET'):         # unreachable until the next label
                while i < len(L) and L[i][0] != 'label': i += 1
        L = out
        used = {ln[1] for ln in L if ln[0] != 'label' and len(ln) > 1 and isinstance(ln[1], str)}
        L = [ln for ln in L if ln[0] != 'label' or ln[1] in used or ln[1] in entries or ln[1].endswith('_score')]
        L = _drop_known_x(L, entries)
        if len(L) == n0: return L


def _drop_known_x(L, entries):
    lab = {ln[1]: i for i, ln in enumerate(L) if ln[0] == 'label'}
    called = {ln[1] for ln in L if ln[0] == 'CALL' and isinstance(ln[1], str)}
    UNK = (None, None); IN = [False] * (len(L) + 1)
    meet = lambda a, b: b if a is False else (a[0] if a[0] == b[0] else None, a[1] if a[1] == b[1] else None)
    def step(ln, st):
        op = ln[0]; xp, x = st
        if op == 'label': return st
        if op == 'CALZ': return (0, x) if ln[1] in XP0 else UNK
        if op == 'CALL' and ln[1] in ('MGRnd', 'MGSeed'): return (0, None)                # leaves XP = 0
        if op in ('CALL', 'JPBA'): return UNK
        if op == 'LDX': return (xp, ln[1])
        if op == 'LDXP' or (op == 'POP' and ln[1] in ('XP', 'XH', 'XL')): return UNK
        if op in _XCLOB: return (xp, None)
        return st
    work = [0]; IN[0] = UNK
    for i, ln in enumerate(L):
        if ln[0] == 'label' and (ln[1] in entries or ln[1] in called): IN[i] = UNK; work.append(i)
    while work:
        i = work.pop()
        if i >= len(L): continue
        ln = L[i]; st = step(ln, IN[i]); succ = []
        if ln[0] not in ('JP', 'RET'): succ.append(i + 1)
        if ln[0] in ('JP',) + tuple(JCC) and isinstance(ln[1], str) and ln[1] in lab: succ.append(lab[ln[1]])
        for j in succ:
            if j < len(L) and L[j][0] == 'label' and (L[j][1] in entries or L[j][1] in called): continue
            new = meet(IN[j], st)
            if new != IN[j]: IN[j] = new; work.append(j)
    out = []
    for i, ln in enumerate(L):
        st = IN[i]
        if st is not False:
            if ln[0] == 'CALZ' and ln[1] in XP0 and st[0] == 0: continue
            if ln[0] == 'LDX' and st[1] == ln[1] and st[0] is not None: continue
        out.append(ln)
    return out


def pt_code(name):
    """the bank-1 piece runner, in the pieces' page: <name>_R<k> draws k pieces from B:A on (A + 4 each)"""
    out = []
    for k in (4, 3, 2):
        out += [('label', f'{name}_R{k}'), ('CALL', f'{name}_R1'), ('ADDI', 'A', 4)]
    return out + [('label', f'{name}_R1'), ('label', f'{name}_pt'), ('JPBA',)]


def split(lines, prefix, size=100):
    """cut a long program into blocks of at most `size` words: where possible right after a jump or return (no glue
    needed), else with a glue jump (never between a PSET and its jump)"""
    blocks, cur, n, k = [], [], 0, 0
    for ln in lines:
        if ln[0] != 'label' and cur:
            free_cut = cur[-1][0] in ('JP', 'RET') and n >= size * 0.5
            if free_cut or (n >= size and cur[-1][0] != 'PSET'):
                if not free_cut:
                    nxt = f'{prefix}{k + 1}'; cur.append(('JP', nxt)); cur_next = [('label', nxt)]
                else: cur_next = []
                blocks.append(cur); k += 1; cur, n = cur_next, 0
        if ln[0] == 'label' and cur and n >= size * 0.5 and cur[-1][0] in ('JP', 'RET'):
            blocks.append(cur); k += 1; cur, n = [], 0
        cur.append(ln); n += ln[0] != 'label'
    blocks.append(cur)
    return [b for b in blocks if b]
