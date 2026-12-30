"""Evolve times on the Mothra / Digital Monster engine (docs/MOTHRA_MAP.md, docs/DIGIMON_MAP.md, "Settings").

When a character arrives, the game jumps on the character (LDM A,0B ; LDI B,0 ; ... ; JPBA, in page 0x0C) to a path
that sets the time to evolve at, RAM 0x04C-0x04F, compared each minute with the time since the last evolution
(0x048-0x04B; the hours a binary count, 0x0097). The hours' high nibble (0x04F) is an LDI MX,n word of the path; the
low nibble is 8 | a varying RAM digit (0x0A2) and the minutes vary too, so the pet evolves 16n + 8 to 16n + 15 hours
after arriving. Several characters' paths end in the same word: an edit changes the time of all of them. Found by
running each path on the kit's CPU; the baby's path is separate (minutes) and not offered."""
from . import bases
from .cpu6200 import Cpu


class EvoTimeError(Exception):
    pass


def entry(W):
    for a in range(0x0C00, 0x0D00):
        if W[a] == 0xFAB and W[a + 1] == 0xE10 and 0xFE8 in W[a + 2:a + 6]: return a
    raise EvoTimeError('the evolve-time jump is not where the map expects it')


def word_of(W, ch, at=None):
    """the LDI MX,n word that sets character ch's evolve time, or None"""
    e = at or entry(W); c = Cpu(W); c.m[0x0B] = ch & 0xF; sent = 0x0FFE
    c.m[0xEF] = sent >> 8; c.m[0xEE] = sent >> 4 & 0xF; c.m[0xED] = sent & 0xF; c.sp = 0xED; c.pc = e; c.np = e >> 8
    found = None
    for _ in range(300):
        if c.pc == sent: break
        pc = c.pc; w = W[pc]; x = c.x & 0xFF
        c.step()
        if w >> 4 == 0xE2 and x == 0x4F: found = pc
    return found


def groups(W, chars):
    """[{word, n, hours: (lo, hi), chars: [..]}] in order of first character"""
    e = entry(W); out = {}
    for ch in chars:
        a = word_of(W, ch, e)
        if a is None: continue
        out.setdefault(a, dict(word=a, n=W[a] & 0xF, chars=[]))['chars'].append(ch)
    for g in out.values(): g['hours'] = (16 * g['n'] + 8, 16 * g['n'] + 15)
    return sorted(out.values(), key=lambda g: g['chars'][0])


def write(W, edits, names=None):
    """edits {word: n (0-15)} -> (W2, log)"""
    W2 = list(W); log = []
    ok = {g['word']: g for g in groups(W, range(16))}
    for a, n in edits.items():
        a, n = int(a), int(n)
        if a not in ok: raise EvoTimeError(f'0x{a:04X} is not an evolve-time word of this dump')
        if not 0 <= n <= 15: raise EvoTimeError('the hours step is 0-15 (16n + 8 to 16n + 15 hours)')
        w = 0xE20 | n
        who = ', '.join((names or {}).get(c, f'character {c}') for c in ok[a]['chars'])
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  evolve after {16 * n + 8}-{16 * n + 15} h: {who}'); W2[a] = w
    return W2, log


def check(rom, ch_after, word, n, t_arrive):
    """the target the game stores for a character after it arrives: (ok, hours stored)"""
    from . import emu
    R = emu.run(rom, t_arrive + 30, [])['ram']; m = R[t_arrive + 20]
    hi = int(m[0x04F], 16)
    return hi == n, hi
