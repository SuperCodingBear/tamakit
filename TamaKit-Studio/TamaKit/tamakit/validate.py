"""Validator: checks a compiled build and explains problems in plain language.

Static checks (from the compiler's ledger: what every word is and which module put it there)
  E-INSTR        module code contains a word that is not an instruction
  E-EMPTY        a branch lands in empty space (free or never-filled words): the CPU would run whatever is there
  E-OUTSIDE      a branch leaves the ROM
  E-DATA         a branch lands on module data that is not a picture / table (LBPX, RETD)
  E-RUNOFF       module code runs off its end into empty space
  E-BANK0CALL    bank-1 module code branches into bank 0 other than by a JP to a POP F exit (which restores the
                 interrupt flag and returns from bank 0): a CALL's return address would be in the wrong bank
  E-BANK1ENTRY   bank-0 code enters bank-1 module code without turning interrupts off first (PUSH F; DI)
  W-MIDBLOCK     a branch lands inside a placed block, not on one of its labels
  W-DEADCODE     a branch lands on stock code that the original never reaches
  W-CALZ1        bank-1 module code uses CALZ, which reaches bank-1 page 0, not the bank-0 helpers
  I-UNCHECKED    words written as a mix of code and data (not checked word by word)
A module may acknowledge one finding at one address with a reason (`acknowledge`); it is then reported as a note.
Stock code that still branches into words a module released or changed is checked the same way.
Findings carry addresses, module names and rule ids only: the report holds no ROM content and can be shared.
"""
from . import isa

BRANCH = ('JP', 'JPC', 'JPNC', 'JPZ', 'JPNZ', 'CALL')
TERMINAL = ('JP', 'RET', 'RETS', 'RETD', 'JPBA')
SEV = {'E': 'error', 'R': 'error', 'W': 'warning', 'I': 'info'}   # R = run check (an error)


class Finding(dict):
    def __init__(self, rule, where, module, message):
        super().__init__(rule=rule, severity=SEV[rule[0]], address=f'0x{where:04X}' if where is not None else None,
                         module=module, message=message)


def static(c, include_stock=False):
    """c: a built Compiler. include_stock: also check stock-to-stock branches (only for calibrating the rules)"""
    out, led, size = c.out, c.ledger, c.size
    F = []
    owner = lambda a: led.owner[a] if 0 <= a < size and led.state[a] == 'owned' else None
    def is_code(a):
        if not 0 <= a < size: return False
        if led.state[a] == 'owned': return led.kind[a] == 'code'
        return led.state[a] == 'stock' and c.base_class(a) in 'CJ'
    labels = set(c.labels.values()) if c.labels else set()
    block_spans = {}
    for k, (s, n) in getattr(c, 'block_at', {}).items():
        for a in range(s, s + n): block_spans[a] = (k, s)
    def who(a): return owner(a) or 'stock code'
    def where_text(t):
        o = owner(t)
        if o: return f'{o} ({led.why[t]})'
        st = led.state[t] if t < size else 'outside'
        if st in ('free', 'held'): return 'empty space'
        return {'C': 'stock code', 'J': 'a stock jump table', 'D': 'a stock table', 'd': 'a stock table nothing reads',
                'G': 'stock graphics', 'F': 'unused filler', 'u': 'stock code the original never runs'}.get(c.base_class(t), st)
    mixed = sum(1 for a in range(size) if led.state[a] == 'owned' and led.kind[a] == 'mixed')
    if mixed:
        mods = sorted({led.owner[a] for a in range(size) if led.state[a] == 'owned' and led.kind[a] == 'mixed'})
        F.append(Finding('I-UNCHECKED', None, ', '.join(mods), f'{mixed} words were written as a mix of code and data and are not checked word by word.'))
    for a in range(size):
        if not is_code(a): continue
        src_mod = owner(a)
        w = out[a]; ins = isa.decode(w); op = ins[0]
        if src_mod and op == 'WORD':
            F.append(Finding('E-INSTR', a, src_mod, f'{src_mod} puts a word at 0x{a:04X} that is not an instruction the CPU knows.')); continue
        # runs off the end
        if src_mod and op not in TERMINAL and a + 1 < size and led.state[a + 1] in ('free', 'held'):
            F.append(Finding('E-RUNOFF', a, src_mod, f'{src_mod}: the code at 0x{a:04X} carries on into 0x{a + 1:04X}, which is empty space.'))
        if op not in BRANCH and op != 'CALZ': continue
        if op == 'CALZ': t = (a & 0x1000) | ins[1]
        else:
            pset = a > 0 and is_code(a - 1) and isa.decode(out[a - 1])[0] == 'PSET'
            t = (isa.decode(out[a - 1])[1] << 8 if pset else a & 0x1F00) | ins[1]
        tgt_mod = owner(t) if t < size else None
        if not include_stock and not src_mod and not tgt_mod and (t >= size or led.state[t] == 'stock'): continue
        name = src_mod or 'stock code'
        if t >= size:
            F.append(Finding('E-OUTSIDE', a, name, f'{name}: the {op} at 0x{a:04X} goes to 0x{t:04X}, outside the {size}-word ROM.')); continue
        st = led.state[t]
        if st in ('free', 'held') or (st == 'stock' and c.base_class(t) == 'F'):
            msg = (f'{name}: the {op} at 0x{a:04X} goes to 0x{t:04X}, which is empty space'
                   + (f' (released by {led.released[t]})' if t in led.released else '') + ': the CPU would run whatever ends up there.')
            F.append(Finding('E-EMPTY', a, name, msg)); continue
        if tgt_mod and led.kind[t] == 'data' and isa.decode(out[t])[0] not in ('LBPX', 'RETD'):
            F.append(Finding('E-DATA', a, name, f'{name}: the {op} at 0x{a:04X} goes to 0x{t:04X} in {where_text(t)}, which is data, not code or a picture.'))
        if t in block_spans and t not in labels and t != block_spans[t][1] and block_spans.get(a, (None,))[0] != block_spans[t][0]:
            F.append(Finding('W-MIDBLOCK', a, name, f'{name}: the {op} at 0x{a:04X} lands in the middle of block {block_spans[t][0]} (0x{t:04X}), not on one of its labels.'))
        if src_mod and st == 'stock' and c.base_class(t) == 'u':
            F.append(Finding('W-DEADCODE', a, name, f'{name}: the {op} at 0x{a:04X} goes to 0x{t:04X}, stock code the original never runs.'))
        if src_mod and a >= 0x1000:
            if op == 'CALZ':
                F.append(Finding('W-CALZ1', a, name, f'{name}: CALZ at 0x{a:04X} runs in bank 1, so it reaches 0x{t:04X}, not the bank-0 helper 0x{t & 0xFF:04X}.'))
            elif t < 0x1000 and not (op == 'JP' and out[t] == 0xFDA):
                F.append(Finding('E-BANK0CALL', a, name, f'{name}: bank-1 code at 0x{a:04X} branches to 0x{t:04X} in bank 0. Leave bank 1 only by a JP to a POP F exit (it turns interrupts back on and returns from bank 0); a CALL would return into the wrong bank.'))
        if a < 0x1000 and t >= 0x1000 and tgt_mod and led.kind[t] == 'code' and (src_mod or tgt_mod):
            if 0xF57 not in out[max(0, a - 3):a]:
                F.append(Finding('E-BANK1ENTRY', a, name, f'{name}: the {op} at 0x{a:04X} enters bank-1 code at 0x{t:04X} ({tgt_mod}) without PUSH F; DI first. An interrupt there would return into bank 0 at the wrong address.'))
    from .reachability import project_issues
    for issue in project_issues(c.p, c.inputs['base']):
        code = 'I-EVOLUTION' if issue['stock'] else 'W-EVOLUTION'
        F.append(Finding(code, None, 'tables', issue['message']))
    # findings a module acknowledges (module.acknowledge = {(rule, address): reason}) become notes
    from . import modules as M
    ack = {}
    for e in c.p['modules']:
        for (rule, addr), why in M.get(e['use']).acknowledge.items(): ack[(rule, f'0x{addr:04X}', e['use'])] = why
    for f in F:
        why = ack.get((f['rule'], f['address'], f['module']))
        if why: f.update(severity='info', message=f['message'] + f' Acknowledged by {f["module"]}: {why}')
    return F


def summary(F):
    n = {s: sum(1 for f in F if f['severity'] == s) for s in ('error', 'warning', 'info')}
    return n


def text(F):
    lines = [f"{f['severity'].upper():7s} {f['rule']:13s} {f['message']}" for f in sorted(F, key=lambda f: ('ERWI'.index(f['rule'][0]), f['address'] or ''))]
    n = summary(F)
    lines.append(f"{n['error']} errors, {n['warning']} warnings, {n['info']} notes")
    return '\n'.join(lines)
