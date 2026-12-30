"""Rule engine: hook points in the stock code, and a compiler from rule data to E0C6200 code.

Rules are compiled, not interpreted: each rule becomes a short piece of bank-1 code (conditions jump past it when
they fail, then its actions run), so there is no interpreter to fit into the ROM, a rule costs only its own words,
and the validator checks the generated code like any other module.

At a hook the stock code calls a 4-word bank-0 entry (PUSH F; DI; PSET; JP) into bank 1, where the registers are
saved, the hook's rules run, the registers are restored, and a bank-0 return (POP F, then the two stock words the
hook replaced) carries on exactly as before. Rules can read and change RAM, start sounds, and keep variables in
spare RAM.
"""
from . import isa

HOOKS = {
 'tick':      dict(kind='displace', desc='every pass of any main loop (egg, main screen, games, menus): the start of the life scheduler 0x0F00'),
 'event':     dict(kind='displace', desc='before an event is handled: M5C = 1 sleep, 2 attention call, 3 discipline call, 4 poop, 5 evolve, 6 die (0 = none); a rule may change or clear M5C'),
 'evolved':   dict(kind='wrap', desc='after the stock evolution choice (M5D = new character, M50 = new branch), before it is loaded; a rule may change both'),
 'fed_meal':  dict(kind='wrap', desc='a meal is eaten, before its hunger heart is added'),
 'fed_snack': dict(kind='wrap', desc='a snack is eaten, before its happy heart is added'),
 'keys':      dict(kind='displace', desc='a program reads the buttons (0x0023): M26 holds the buttons pressed since the last read, before the game acts on them'),
 'game_played': dict(kind='gameend', desc='a game has ended (any game: the stock one, GUESS on P2, and the added games), before the life scheduler runs'),
}
# where the stock games end: PSET 0x0F; CALL 0x00 (the life scheduler), then back to the game or its menu
GAME_END_SITES = {'P1': [0x06C2], 'P2': [0x06A4]}
GAME_END_GUESS_P2 = 0x0BC2            # P1 GUESS copied to page 0B by guess_p1 (0x0624 -> 0x0B24)
GAME_MODULES = ('cards_hilo', 'cards_p2', 'slots', 'minigame')


def game_end_wanted(project):
    """does any rule (or a secret condition) need the game_played hook? decided from the project before planning,
    so the game modules can call GameEnd instead of the scheduler only when it is there"""
    for e in project.get('modules', []):
        prm = e.get('params') or {}
        if e['use'] == 'rules' and any(r.get('when') == 'game_played' for r in prm.get('rules', [])): return True
        if e['use'] == 'secrets':
            conds = [c for s in prm.get('secrets') or [] for c in s.get('conditions') or []] + ((prm.get('rare_meal') or {}).get('conditions') or [])
            if any(c.get('type') in ('games', 'prefers') for c in conds): return True
    return False
class RuleError(Exception):
    pass


def _key(w):
    return w & 0xF00 if (w & 0xF00) in (0x000, 0x200, 0x300, 0x400, 0x600, 0x700) else w


def find_site(W, hook, word_class):
    """address of the hooked word pair in this ROM, or raise RuleError"""
    from .sites import fingerprint
    sig = SIGS[hook]
    hits = [x + sig['at'] for x in sig['sites']
            if fingerprint(W[x+i] & m for i,m in enumerate(sig['masks'])) == sig['digest']]
    if len(hits) != 1: raise RuleError(f'hook {hook}: found {len(hits)} places in this ROM (need exactly 1)')
    a = hits[0]
    # nothing may branch to the second word of the pair (it would land in the middle of the replaced code)
    for s in range(0x1000):
        if word_class[s] not in 'CJ': continue
        ins = isa.decode(W[s])
        if ins[0] in ('JP', 'JPC', 'JPNC', 'JPZ', 'JPNZ', 'CALL'):
            pset = s and word_class[s - 1] in 'CJ' and isa.decode(W[s - 1])[0] == 'PSET'
            t = (isa.decode(W[s - 1])[1] << 8 if pset else s & 0x1F00) | ins[1]
            if t == a + 1: raise RuleError(f'hook {hook}: stock code at 0x{s:04X} branches into the middle of the hook site 0x{a:04X}')
    return a


def ret_words(W, hook, a):
    """bank-0 return path: POP F, then the stock work the hook replaced"""
    w0, w1 = W[a], W[a + 1]
    if HOOKS[hook]['kind'] == 'wrap':
        if not (w0 & 0xFE0 == 0xE40 and w1 & 0xF00 == 0x400): raise RuleError(f'hook {hook}: 0x{a:04X} is not PSET; CALL')
        return [0xFDA, w0, w1 & 0xFF]                       # POP F; PSET p; JP x  (x returns to the site)
    return [0xFDA, w0, w1, 0xFDF]                           # POP F; the two stock words; RET


# ------------------------------------------------------------------ rule compiler
OPS = ('<', '<=', '==', '!=', '>', '>=')


def _addr(x, vars_):
    if isinstance(x, int): a = x
    elif isinstance(x, str) and x.startswith('var:'):
        if x[4:] not in vars_: raise RuleError(f'unknown variable {x[4:]!r}')
        a = vars_[x[4:]]
    else: a = int(x, 16)
    if not 0 <= a < 0x280: raise RuleError(f'RAM address {x} is outside 0x000-0x27F')
    return a


def _addrs(x, vars_):
    if isinstance(x, str) and x.startswith('var:') and isinstance(vars_.get(x[4:]), list): return vars_[x[4:]]
    return [_addr(y, vars_) for y in x] if isinstance(x, list) else [_addr(x, vars_)]


class _Gen:
    def __init__(self, prefix):
        self.p = prefix; self.n = 0; self.out = []; self.xp = None
    def lab(self):
        self.n += 1; return f'{self.p}_{self.n}'
    def x(self, a):
        if self.xp != a >> 8: self.out += [('LDI', 'A', a >> 8), ('LDXP', 'A')]; self.xp = a >> 8
        self.out.append(('LDX', a & 0xFF))
    def emit(self, *ins): self.out.append(ins)
    def label(self, l): self.out.append(('label', l)); self.xp = None


def _value(v, n, bcd=False):
    if isinstance(v, str): v = int(v, 16)
    if bcd: v = int(str(v), 16)
    if not 0 <= v < 16 ** n: raise RuleError(f'value {v} does not fit in {n} nibble(s)')
    return v


def _cond(g, c, fail, vars_):
    """jump to `fail` unless condition c holds"""
    if 'bit' in c:
        (a,) = _addrs(c['ram'], vars_); g.x(a); g.emit('FAN', 'MX', 1 << c['bit'])
        g.emit('JPZ' if c.get('is', 1) else 'JPNZ', fail); return
    addrs = _addrs(c['ram'], vars_); n = len(addrs); op = c['op']
    if op not in OPS: raise RuleError(f'unknown comparison {op!r}')
    if 'ram2' in c:                                          # nibble vs nibble
        if n != 1: raise RuleError('comparing two RAM values works on single nibbles')
        (b,) = _addrs(c['ram2'], vars_)
        g.x(b); g.emit('LD', 'B', 'MX'); g.x(addrs[0]); g.emit('LD', 'A', 'MX'); g.emit('CP', 'A', 'B')
        {'<': lambda: g.emit('JPNC', fail), '>=': lambda: g.emit('JPC', fail), '==': lambda: g.emit('JPNZ', fail),
         '!=': lambda: g.emit('JPZ', fail)}.get(op, lambda: (_ for _ in ()).throw(RuleError('use <, >=, == or != between two RAM values')))()
        return
    v = _value(c['value'], n, c.get('bcd', False)); top = 16 ** n - 1
    if op == '<=': op, v = ('<', v + 1) if v < top else ('always', 0)
    if op == '>': op, v = ('>=', v + 1) if v < top else ('never', 0)
    if op == 'always': return
    if op == 'never': g.emit('JP', fail); return
    digits = [v >> 4 * i & 0xF for i in range(n)]            # low nibble first, like the RAM
    ok = g.lab()
    for i in reversed(range(n)):                             # most significant nibble first
        g.x(addrs[i]); g.emit('CPI', 'MX', digits[i]); last = i == 0
        if op == '<':  g.emit('JPC', ok); g.emit('JPNZ', fail); (g.emit('JP', fail) if last else None)
        elif op == '>=': g.emit('JPC', fail); g.emit('JPNZ', ok); (None if not last else None)
        elif op == '==': g.emit('JPNZ', fail)
        elif op == '!=': g.emit('JPNZ', ok); (g.emit('JP', fail) if last else None)
    g.label(ok)


def _act(g, a, vars_):
    if 'sound' in a:
        off = int(a['sound'], 16) & 0xFF
        skip = g.lab()
        g.x(0x07B); g.emit('CPI', 'MX', 0); g.emit('JPZ', skip)                  # sound switched off: as PlaySound
        g.x(0x032); g.emit('LBPX', 0x00); g.x(0x036); g.emit('LBPX', off); g.x(0x058); g.emit('LBPX', 0xF0)
        g.label(skip); return
    if 'add_ram' in a:                                       # dst += src (one nibble each), stopping at max
        (src,) = _addrs(a['add_ram'], vars_); (dst,) = _addrs(a['to'], vars_); hi = _value(a.get('max', 15), 1)
        done = g.lab(); over = g.lab()
        g.x(src); g.emit('LD', 'B', 'MX'); g.x(dst); g.emit('ADD', 'MX', 'B'); g.emit('JPC', over)
        if hi < 15: g.emit('LD', 'A', 'MX'); g.emit('CPI', 'A', hi + 1); g.emit('JPC', done)
        else: g.emit('JP', done)
        g.label(over); g.x(dst); g.emit('LDI', 'MX', hi); g.label(done); return
    for k in ('set', 'add', 'sub', 'copy'):
        if k in a: break
    else: raise RuleError(f'unknown action {a}')
    if k == 'copy':
        src = _addrs(a['copy'], vars_); dst = _addrs(a['to'], vars_)
        if len(src) != len(dst): raise RuleError('copy: source and destination differ in length')
        for s, d in zip(src, dst): g.x(s); g.emit('LD', 'B', 'MX'); g.x(d); g.emit('LD', 'MX', 'B')   # g.x uses A
        return
    addrs = _addrs(a[k], vars_)
    if k == 'set':
        vals = a['value'] if isinstance(a['value'], list) else None
        v = None if vals else _value(a['value'], len(addrs), a.get('bcd', False))
        for i, ad in enumerate(addrs): g.x(ad); g.emit('LDI', 'MX', _value(vals[i], 1) if vals else v >> 4 * i & 0xF)
        return
    if k == 'add' and (len(addrs) > 1 or a.get('wrap')):  # counter over several nibbles: carry upwards, stop at all-F
        v = _value(a['value'], len(addrs)); done = g.lab(); over = g.lab()   # (or wrap round to 0 with "wrap": true)
        for i, ad in enumerate(addrs):
            g.x(ad); g.emit('ADDI' if i == 0 else 'ADCI', 'MX', v >> 4 * i & 0xF)
        if a.get('wrap'): return
        g.emit('JPC', over); g.emit('JP', done); g.label(over)
        for ad in addrs: g.x(ad); g.emit('LDI', 'MX', 0xF)
        g.label(done); return
    if len(addrs) != 1: raise RuleError(f'{k} works on one nibble (add may use several)')
    v = _value(a['value'], 1); g.x(addrs[0]); done = g.lab()
    if k == 'add':
        hi = _value(a.get('max', 15), 1)
        g.emit('ADDI', 'MX', v); over = g.lab(); g.emit('JPC', over)
        if hi < 15: g.emit('CPI', 'MX', hi + 1); g.emit('JPC', done)
        else: g.emit('JP', done)
        g.label(over); g.x(addrs[0]); g.emit('LDI', 'MX', hi)
    else:
        lo = _value(a.get('min', 0), 1)
        g.emit('ADDI', 'MX', (16 - v) & 0xF); under = g.lab()
        if v: g.emit('JPNC', under)
        if lo > 0: g.emit('CPI', 'MX', lo); g.emit('JPNC', done)
        else: g.emit('JP', done)
        g.label(under); g.x(addrs[0]); g.emit('LDI', 'MX', lo)
    g.label(done)


def compile_rule(rule, prefix, next_label, vars_):
    """one rule -> program lines (starts with its label, ends with a jump to next_label or RET when it stops)"""
    g = _Gen(prefix); g.label(prefix)
    for c in rule.get('if', []): _cond(g, c, next_label, vars_)
    for a in rule.get('then', []): _act(g, a, vars_)
    g.emit('RET' if rule.get('stop') else 'JP', *(() if rule.get('stop') else (next_label,)))
    return g.out


# Address candidates across supported editions. Only a local match can activate a hook.
SIGS = {
    'tick': {'at': 1, 'masks': [4095, 4095, 4095, 4095, 4095], 'digest': '7f79f45314cbec6b48580bfce41e72346fd995c3a1d5787dd5db4c882147c9c4', 'sites': [3839]},
    'event': {'at': 2, 'masks': [3840, 3840, 4095, 4095, 4095, 4095], 'digest': 'bcacdadca3e37d669734421faed5cd155a9ead55f9e988f840cdd89cc1bd06f2', 'sites': [773]},
    'evolved': {'at': 2, 'masks': [4095, 4095, 4095, 3840, 4095, 4095], 'digest': '71b4795dda380e0b8cc7f78399b0ae333768543e800478b8795cadaefb08d321', 'sites': [875]},
    'fed_meal': {'at': 2, 'masks': [4095, 3840, 4095, 3840, 4095, 3840], 'digest': '02fdf2bb367a2f1ee19706fb948c48977b29eef662f28a3a26cfcd8754d71af3', 'sites': [1841]},
    'keys': {'at': 2, 'masks': [4095, 4095, 4095, 4095, 4095, 4095, 4095], 'digest': 'e05bbba78bd09597e0d560abf7f9fc3b6b665c50bcd8bf074cef3e0ed773fc07', 'sites': [33]},
    'fed_snack': {'at': 2, 'masks': [3840, 4095, 4095, 3840, 4095, 3840], 'digest': 'cfd265e9916d2a79a03fc958c4b19ae47f9438162964bfe34f7e0b0384f8bbf2', 'sites': [1848]},
}
