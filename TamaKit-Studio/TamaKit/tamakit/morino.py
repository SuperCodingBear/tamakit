"""Mori de Hakken! Tamagotchi (Morino): start-up, characters and evolution rules (docs/MORINO_MAP.md). The kit ships
no dump.

It runs the Angel's engine, moved (1,461 of the Angel's 2,046 8-word code shapes are in it): the character is RAM
0x05D, the branch 0x050, the evolution timer 0x210-0x212, and the evolution rules are a table like the Angel's: the
branch picks a head entry at 0x0EEA (15 JPs), which points at a run of code-as-data (LBPX ... RETD) in 0x0EB9-0x0EE4,
copied to RAM 0x090. A rule is four nibbles: (min A, min B) -> (next branch, character), and the first whose A and B
are both reached wins; a next branch of 0 means "the next branch in order". The routine before it (0x0334) picks the
values: for the cocoon (character 13) B is its temperature (RAM 0x043, 8 to start with; at 0 or 15 it dies instead) and
A a candy value (RAM 0x01A's low two bits, or all of RAM 0x051, which is 15 once a cocoon has gone back to being
Imotchi); for the others A is RAM 0x047 (the weight's tens digit) and B is RAM 0x01D (a play score). The start-up: the middle button opens SET, short left presses set the hour, right
confirms, then the middle button picks the egg; the hatched pet lives in a forest scene."""
from . import petrules as PR, bases

KEY, TITLE = 'morino', 'Mori de Hakken! Tamagotchi (Morino)'
MORINO_SHA = 'a956dcf287a58396'
BOOT = ','.join(['5:M'] + [f'{6 + 0.5 * k:.1f}:L:0.1' for k in range(10)] + ['12:R:0.1', '16:M:0.1'])
CHAR_RAM, BRANCH_RAM = 0x05D, 0x050
SLOTS = 15
HEAD, HEADS, LO, HI = 0x0EEA, 15, 0x0EB9, 0x0EE4
DOC = 'docs/MORINO_MAP.md'
ABOUT = ('The Morino keeps its rules as a table, like the Angel: each branch has a list of rules, and the first whose two '
         'values are both reached decides the next character. Before the cocoon the values are the weight\'s tens digit and a '
         'play score (2 more for each finished game, 1 less at each happiness drop). In the cocoon they are its temperature '
         '(0-15, 8 to start with; at 0 or 15 it dies) and a candy value, which is 15 the second time it is a cocoon.')
# Matched by the published sleep and wake hours, least weights and evolution conditions (Tamagotchi Wiki, Mori de Hakken!)
# against the records at 0x0C00 and the rules, and by the pictures; 29 Dec 2026, docs/MORINO_MAP.md
NAMES = {0: 'Egg', 1: 'Babymotchi', 2: 'Imotchi', 3: 'Chobitamatchi', 4: 'Minotchi', 5: 'Kabutotchi', 6: 'Koganetchi', 7: 'Tentotchi',
         8: 'Funkorogatchi', 9: 'Twinaritchi', 10: 'Mushibatchi', 11: 'Gejitchi', 12: 'Helmetchi', 13: 'Mayutchi (cocoon)', 14: 'Mayutchi (spare slot)'}
STAGES = {0: 'egg', 1: 'baby', 2: 'child', **{c: 'adult' for c in range(3, 13)}, 9: 'secret adult', 12: 'secret adult', 13: 'cocoon', 14: 'cocoon'}
COCOON, TEMP_RAM, CANDY_RAM, AGAIN_RAM = 13, 0x043, 0x01A, 0x051
INPUTS = {'a': dict(label='weight, tens of mg', ram=[0x047], max=15),
          'b': dict(label='play score (+2 a finished game, -1 a happiness drop)', ram=[0x01D], max=15),
          'candy': dict(label='candy value (0-3; 15 in a second cocoon)', ram=[CANDY_RAM], max=15),
          'temp': dict(label='cocoon temperature (1-14)', ram=[TEMP_RAM], min=1, max=14)}
COCOON_BRANCHES = range(9, 15)             # the rules a cocoon follows, by the branch its caterpillar earned
OUTCOME = 'imm'
OUTCOMES = list(range(1, 15))
TEST_T0, TEST_GAP, TEST_READ = 420, 30, 25


def heads(W):
    return [0x0E00 | (W[HEAD + b] & 0xFF) for b in range(HEADS)]


def _rules(W):
    out = {}; seen = {}
    for b, t in enumerate(heads(W)):
        if t in seen: continue          # a branch sharing another's rules is shown once, under the first
        seen[t] = b; a = t; rs = []; A, B = ('candy', 'temp') if b in COCOON_BRANCHES else ('a', 'b')
        while True:
            w1, w2 = W[a], W[a + 1]
            if not (w1 >> 8 == 9 and (w2 >> 8) in (9, 1)): break
            rs.append(dict(cond=[(A, '>=', (a,)), (B, '>=', (a | PR.HI,))], then=(a + 1) | PR.HI, branch_at=a + 1))
            if w2 >> 8 == 1: break
            a += 2
        out[b] = rs
    return out


RULES = {}
RULESET_NAMES = {}


def looks_like(W):
    try:
        if not all((W[HEAD + b] >> 8) == 0 for b in range(HEADS)): return False
        if not all(LO <= t <= HI for t in heads(W)): return False
        if fingerprint((W[3813], W[3814], W[3817])) != '6501e911708d35009b0467eae612329ad508c8c8ec374636057a45c254e762e7': return False
        r = _rules(W)
        return bool(r) and all(r.values()) and r.keys() == RULES.keys()
    except IndexError: return False


def setup(W):
    """read the rule layout from a dump (the layout never changes with the kit's edits: values only)"""
    global RULES, RULESET_NAMES
    RULES = _rules(W)
    shared = {}
    for b, t in enumerate(heads(W)): shared.setdefault(t, []).append(b)
    RULESET_NAMES = {bs[0]: ('Cocoon, branch ' if bs[0] in COCOON_BRANCHES else 'Branch ') + ', '.join(str(x) for x in bs) for bs in shared.values()}


def outcomes_text():
    return 'characters 1-14'


def test_solo(t):
    """branches 12-14 (the late ones) leave the pet in state 6, from which the next test's rules do not run"""
    return t['character'] >= 12


PIC_FRAMES = (3, 9)          # the pet is shown for a few seconds after a press; otherwise the forest


def picture_presses(t):
    return [f'{t + 1}:R:0.3']


def read_char(r):
    return int(r[CHAR_RAM], 16)


def test_pokes(W, branch, inputs, s, hour=None, want=None, **kw):
    """branch and inputs at second s, the character set to the cocoon on its branches, else Imotchi (or Babymotchi when
    the rule gives Imotchi), the timer run out"""
    who = COCOON if branch in COCOON_BRANCHES else 1 if want == 2 else 2; vals = dict(inputs); extra = []
    if 'candy' in vals: v = vals.pop('candy'); extra = [f'{s}:{CANDY_RAM:03X}={v & 3:X}', f'{s}:{AGAIN_RAM:03X}={v & 12:X}']
    p = [f'{s}:{BRANCH_RAM:03X}={branch:X}', f'{s}:{CHAR_RAM:03X}={who:X}'] + PR.poke_inputs(__import__(__name__, fromlist=['x']), vals, s) + extra
    p += [f'{s + 1}:{a:03X}=0' for a in (0x210, 0x211, 0x212)]
    return p


def find(data):
    if len(data) != 2 * bases.WORDS_EMU: return None
    W = bases.words(data)
    try:
        if not RULES and fingerprint((W[3813], W[3814], W[3817])) == '6501e911708d35009b0467eae612329ad508c8c8ec374636057a45c254e762e7': setup(W)
    except IndexError: return None
    import sys
    return sys.modules[__name__] if looks_like(W) else None


# ---------------------------------------------------------------------------------------------------- text and sound
# Text: the Angel's scheme (tamakit/angel.py: glyph n at 0x1D00 + 8n, drawn by 0x1FBB here; labels are LBPX cells holding
# glyph numbers, FF blank), with the Morino's own glyphs and cells, found by touring its menus with the draw routine
# logged and finding each sequence in the ROM (28 Dec 2026). The food menu is pictures, not words.
import types as _types
TEXT_LABELS = [('Status: age', [0x087C, 0x0882, 0x0883]), ('Status: hunger', [0x08B1, 0x08B2, 0x08B3, 0x08B4]),
               ('Status: happy', [0x08B7, 0x08B8, 0x08B9, 0x08BA]), ('Lights menu', [0x09DB, 0x09DC, 0x09DF, 0x09E0])]
WORDS = [('Status: age unit', [0x0882]), ('Status: hunger', [0x08B1, 0x08B2, 0x08B3, 0x08B4]),
         ('Status: happy', [0x08B7, 0x08B8, 0x08B9, 0x08BA]), ('Lights: on', [0x09DB, 0x09DC]),
         ('Lights: off', [0x09DF, 0x09E0])]           # the middle two cells of each (the outer ones are not drawn)
# glyphs the code draws outside these labels (digits, AM / PM, hearts, meters, icons, cursor), seen in 50,000 s of
# random play and the tour: never redrawn by typed words
CODE_GLYPHS = {0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x10, 0x20, 0x21, 0x23, 0x24, 0x25,
               0x26, 0x27, 0x30, 0x31, 0x3A, 0x3B, 0x3D, 0x3E, 0x40, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47}
SPARES = []
ENGLISH = {'Status: age unit': 'YR', 'Status: hunger': 'FOOD', 'Status: happy': 'HAPPY', 'Lights: on': 'ON', 'Lights: off': 'OFF'}


def tour_frames(rom):
    from . import emu
    pr = []; t = 500.0
    for k in range(1, 9):
        for i in range(k): pr.append(f'{t:.1f}:L'); t += 0.8
        pr.append(f'{t:.1f}:M'); t += 3
        for j in range(4): pr.append(f'{t:.1f}:L'); t += 2.5
        pr.append(f'{t:.1f}:M'); t += 6; pr.append(f'{t:.1f}:R'); t += 2; pr.append(f'{t:.1f}:R'); t += 3
    return emu.run(rom, int(t) + 5, pr, frames=True, boot=BOOT)['ram'][500:]


# left-aligned (two letters to a glyph): its labels have nine redrawable glyphs between them, too few for centred words
TEXT = _types.SimpleNamespace(TEXT_LABELS=TEXT_LABELS, WORDS=WORDS, CODE_GLYPHS=CODE_GLYPHS, SPARES=SPARES, tour_frames=tour_frames, ALIGN='left')

# Sound: the Angel's sequencer (the P1's entry format) on page 0x1B, silence 0x83, the same play routine (0x00A5) and RAM.
# Jingles: every start offset logged at 0x00AB in 80,000 s of random play, and the ones set before a play call.
SOUND = dict(page=0x1B, silence=0x83, test_t=420, boot=BOOT,
             play=lambda at: [(0x032, 0), (0x033, 0), (0x058, 0), (0x059, 0xF), (0x036, at & 0xF), (0x037, at >> 4)],
             jingles={0x81: ('jingle 81', 'started at 0x0246'), 0x86: ('jingle 86', 'started at 0x06F6'), 0x93: ('key click', 'every key press'),
                      0x96: ('jingle 96', 'started at 0x0EFD'), 0x9D: ('jingle 9D', 'started at 0x03BE'), 0x9F: ('jingle 9F', 'started at 0x06FB'),
                      0xAA: ('jingle AA', 'started at 0x0324'), 0xAC: ('jingle AC', 'started at 0x0316'), 0xBD: ('jingle BD', 'started at 0x036C'),
                      0xCE: ('jingle CE', 'started at 0x038C'), 0xDB: ('jingle DB', 'started at 0x0A1B'), 0xE4: ('jingle E4', 'started at 0x067D'),
                      0xF1: ('jingle F1', 'started at 0x06D2')})


# ---------------------------------------------------------------------------------------------------- clock secret
# "If the pet would become C at hour H, it becomes X instead" (docs/MORINO_MAP.md, "Clock secret"). The next character is
# in B where the evolve routine compares it with the present one (0x035F LD X,#5D ; 0x0360 CP MX,B). Interrupts are on
# there and bank 1 has no handlers, so the hook needs DI, EI and 20 words, and the spare runs hold 18. The routine's own
# code gives the rest: its step to the next rule (three INC X, always with carry set) and its "next branch 0 means the
# next in order" are written in one word less each, with the same results, which leaves room for DI ; PSET ; JP before
# the comparison. The hour (RAM 0x014, binary, low nibble) is enough: it tells 16-23 from 0-7 only by the fact that
# the Morino's pets are awake, and evolve, only between 8 and 23.
SECRET_AT, SECRET_RUNS = 0x0352, (0x16FA, 0x1FFB, 0x19FD, 0x0CFC)
_OLD = ([849, 850, 851, 852, 853, 854, 858, 859, 863, 864, 865], 'cd24376cb1e357666f04e207c353f471b36cd7aec67397cfb2ca2b76b0124ab3')
SPARE = (0xFFF, 0xFFB)


class MorinoError(Exception):
    pass


def clock_secret(W):
    """the secret in this ROM (dict(becomes, hour, instead)), or None"""
    if W[0x035D] != 0xF57 or W[0x035F] != SECRET_RUNS[0] & 0xFF: return None
    a, b, c, _ = SECRET_RUNS; h = W[b] & 0xF
    return dict(becomes=W[a] & 0xF, hour=h if h >= 8 else h + 16, instead=W[c] & 0xF)


def secret_fits(W):
    return clock_secret(W) is not None or (matches(W,_OLD) and
                                           all(W[r + k] in SPARE for r, n in zip(SECRET_RUNS, (6, 5, 3, 4)) for k in range(n)))


def write_clock_secret(W, becomes, hour, instead):
    c, h, x = int(becomes), int(hour), int(instead)
    if not (1 <= c <= 13 and 1 <= x <= 13): raise MorinoError('characters are 1-13')
    if not 8 <= h <= 23: raise MorinoError('the hour is 8-23: the Morino sleeps, and does not evolve, before 8')
    if c == x: raise MorinoError('the secret character is the one it would become anyway')
    if clock_secret(W) is not None: raise MorinoError('this ROM already has a secret; start from the original')
    if not secret_fits(W): raise MorinoError('the evolve routine is not the shape the map describes')
    W2 = list(W); log = []; a, b, s, l = SECRET_RUNS; no = [0xE40 | l >> 8, 0x700 | l & 0xFF]; go = lambda r: [0xE40 | r >> 8, r & 0xFF]
    ws = {0x0351: [0x355, 0xA12, 0xA00, 0x04D, 0xEE0] + W[0x0357:0x035A] + [0xDC1, 0x25C, 0xE20, 0xA98, 0xF57] + go(a),
          a: [0xDD0 | c] + no + [0xB14] + go(b), b: [0xDE0 | h & 0xF] + no + go(s), s: [0xE10 | x] + go(l), l: [0xF48, 0xB5D] + go(0x0360)}
    for r, v in ws.items():
        for k, w in enumerate(v):
            if W2[r + k] != w: log.append(f'word {r + k:04X} byte {2 * (r + k):04X}: {W2[r + k]:03X} -> {w:03X}  clock secret'); W2[r + k] = w
    if clock_secret(W2) != dict(becomes=c, hour=h, instead=x): raise MorinoError('the secret did not read back as written')
    return W2, log


def secret_result(W, becomes, hour):
    """what the evolve routine makes of character `becomes` at `hour`, on the kit's CPU: from the matched rule (0x0356) to
    the comparison"""
    from .cpu6200 import Cpu
    c = Cpu(W); c.sp = 0xE0; at = 0x0355 if clock_secret(W) else 0x0356
    c.x = 0x092 - 1; c.m[0x092], c.m[0x093] = 5, becomes; c.m[0x050] = 1; c.m[0x014], c.m[0x015] = hour & 15, hour >> 4; c.m[CHAR_RAM] = 0 if becomes else 1
    c.pc = at; c.np = at >> 8
    for _ in range(60):
        if c.pc == 0x0361: return c.b, c.m[0x050], c.i
        c.step()
    return None, None, None

from .sites import matches, fingerprint
