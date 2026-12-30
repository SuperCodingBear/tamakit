"""A clock secret on the Mothra / Digital Monster engine (docs/MOTHRA_MAP.md, docs/DIGIMON_MAP.md, "Clock secret"):
"if the pet would become C at hour H, it becomes X instead".

Every rule ends at the store 0x0D18 (STM 0B,A ; PSET 0C ; CALL t ; RET) with the next character in A. The store's
first three words become DI ; PSET p ; JP lo. The hook compares A with C and the clock (RAM 0x01E: hour 1-12, 0x01F:
1 after noon) with H, sets A = X on a match, then stores and tail-jumps to the evolve-time routine (STM 0B,A ; EI ;
PSET 0C ; JP t); its RET returns to the rule's caller. Interrupts are on when the store runs (seen in the emulator), and
tamalib runs an interrupt's handler in the current bank, so the hook keeps them off while it runs in bank 1: the DI is
in bank 0, and nothing is taken just after an EI or a PSET, so EI ; PSET ; JP reaches bank 0 first.
13 words in one spare run, or 11 + 7 in two (the Mothra).

Ver. 2 has only short runs, so there the hook is threaded through five of them (5, 4, 4, 3 and 5 words, all in bank 1).
It leaves interrupts on: this engine's bank 1 has handlers of its own (its vectors at 0x1102 and 0x1106 are PSET ; JP),
which is what saves the two words it takes. The store's first three words become LD X,#1E ; PSET p ; JP lo."""
from . import bases

STORE = 0x0D18


class SecretError(Exception):
    pass


def _runs(W):
    out = []; a = 0
    while a < len(W):
        if W[a] in (0xFFF, 0xFFB):
            b = a
            while b < len(W) and W[b] in (0xFFF, 0xFFB) and (b >> 8) == (a >> 8): b += 1
            prev = W[a - 1]
            if prev in (0xFDF, 0xFDE) or prev >> 8 in (0, 1): out.append((a, b - a))
            a = b
        else: a += 1
    return out


def _target(W):
    if W[STORE] != 0xF8B or W[STORE + 1] != 0xE4C or W[STORE + 2] >> 8 != 4 or W[STORE + 3] != 0xFDF: return None
    return 0x0C00 | (W[STORE + 2] & 0xFF)


def _clock(h):
    pm = 1 if h >= 12 else 0; h12 = h % 12 or 12
    return h12, pm


def layout(W):
    """(run1, run2 or None) where the hook goes, or None"""
    rs = sorted([r for r in _runs(W) if r[0] >= 0x1000], key=lambda r: -r[1])
    if rs and rs[0][1] >= 13: return rs[0][0], None
    one = [r for r in rs if r[1] >= 11]; two = [r for r in rs if r[1] >= 7]
    for a, _ in one:
        for b, _ in two:
            if b != a: return a, b
    return None


def threaded(W):
    """the five runs the threaded hook takes, (5, 4, 4, 3, 5 words), or None"""
    if not all(W[a] & 0xFE0 == 0xE40 and W[a + 1] >> 8 == 0 for a in (0x1102, 0x1106)): return None      # bank 1's own handlers
    rs = sorted((r for r in _runs(W) if r[0] >= 0x1000), key=lambda r: (r[1], r[0])); out = {}
    for need, slot in ((3, 3), (4, 1), (4, 2), (5, 0), (5, 4)):
        r = next((r for r in rs if r[1] >= need), None)
        if r is None: return None
        rs.remove(r); out[slot] = r[0]
    return tuple(out[k] for k in range(5))


def _thread_words(t, c, h, x, rs):
    h12, pm = _clock(h); a, b, d, e, f = rs; L = (f & 0xFF) + 2
    go = lambda r: [0xE40 | r >> 8, r & 0xFF]; no = [0xE40 | f >> 8, 0x700 | L]
    run = {a: [0xDC0 | c] + no + go(b), b: [0xDE0 | h12, 0xEE0] + go(d), d: no + go(e), e: [0xDE0 | pm] + go(f),
           f: [0x700 | L, 0xE00 | x, 0xF8B, 0xE4C, t & 0xFF]}
    out = {r + k: w for r, ws in run.items() for k, w in enumerate(ws)}
    out.update({STORE: 0xB1E, STORE + 1: 0xE40 | a >> 8, STORE + 2: a & 0xFF}); return out


def _words(t, c, h, x, at):
    h12, pm = _clock(h); r1, r2 = at
    p1, l1 = r1 >> 8, r1 & 0xFF
    if r2 is None:
        L = l1 + 9
        hook = [0xDC0 | c, 0x700 | L, 0xB1E, 0xDE0 | h12, 0x700 | L, 0xEE0, 0xDE0 | pm, 0x700 | L, 0xE00 | x,
                0xF8B, 0xF48, 0xE4C, 0x000 | (t & 0xFF)]
        return {r1 + k: w for k, w in enumerate(hook)}
    p2, l2 = r2 >> 8, r2 & 0xFF
    L = l1 + 7
    run1 = [0xDC0 | c, 0x700 | L, 0xB1E, 0xDE0 | h12, 0x700 | L, 0xE40 | p2, 0x000 | l2,
            0xF8B, 0xF48, 0xE4C, 0x000 | (t & 0xFF)]
    run2 = [0xEE0, 0xDE0 | pm, 0xE40 | p1, 0x700 | L, 0xE00 | x, 0xE40 | p1, 0x000 | L]
    out = {r1 + k: w for k, w in enumerate(run1)}; out.update({r2 + k: w for k, w in enumerate(run2)}); return out


def secret(W):
    """the secret in this ROM (dict(becomes, hour, instead)), or None"""
    if W[STORE] == 0xB1E and W[STORE + 1] & 0xFE0 == 0xE40 and W[STORE + 2] >> 8 == 0:
        at = lambda r: (W[r] & 0x1F) << 8 | (W[r + 1] & 0xFF)
        a = at(STORE + 1); b = at(a + 3); d = at(b + 2); e = at(d + 2); f = at(e + 1)
        return dict(becomes=W[a] & 0xF, hour=(W[b] & 0xF) % 12 + 12 * (W[e] & 0xF), instead=W[f + 1] & 0xF)
    if W[STORE] != 0xF57 or W[STORE + 1] & 0xFE0 != 0xE40: return None
    r1 = (W[STORE + 1] & 0x1F) << 8 | (W[STORE + 2] & 0xFF)
    c = W[r1] & 0xF; h12 = W[r1 + 3] & 0xF
    two = W[r1 + 5] & 0xFE0 == 0xE40
    if two:
        r2 = (W[r1 + 5] & 0x1F) << 8 | (W[r1 + 6] & 0xFF); pm = W[r2 + 1] & 0xF; x = W[r2 + 4] & 0xF
    else: pm = W[r1 + 6] & 0xF; x = W[r1 + 8] & 0xF
    return dict(becomes=c, hour=(h12 % 12) + 12 * pm, instead=x)


def available(W):
    return (_target(W) is not None and (layout(W) or threaded(W)) is not None) or secret(W) is not None


def write(W, becomes, hour, instead):
    c, h, x = int(becomes), int(hour), int(instead)
    if not (1 <= c <= 15 and 1 <= x <= 15): raise SecretError('characters are 1-15')
    if not 0 <= h <= 23: raise SecretError('the hour is 0-23')
    if c == x: raise SecretError('the secret character is the one it would become anyway')
    W2 = list(W); log = []
    if secret(W) is not None: raise SecretError('this ROM already has a secret; start from the original')
    t = _target(W)
    if t is None: raise SecretError('the character store is not the shape the map describes')
    at = layout(W)
    if at is None:
        rs = threaded(W)
        if rs is None: raise SecretError('no spare run is large enough for the secret (13 words, or 11 and 7, or 5, 5, 4, 4 and 3)')
        ws = _thread_words(t, c, h, x, rs)
    else:
        ws = _words(t, c, h, x, at); r1 = at[0]
        ws.update({STORE: 0xF57, STORE + 1: 0xE40 | (r1 >> 8), STORE + 2: r1 & 0xFF})
    for a, w in sorted(ws.items()):
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  clock secret'); W2[a] = w
    if secret(W2) != dict(becomes=c, hour=h, instead=x): raise SecretError('the secret did not read back as written')
    return W2, log
