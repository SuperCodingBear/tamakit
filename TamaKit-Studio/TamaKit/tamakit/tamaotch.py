"""TamaOtch (the entertainer Tamagotchi, 1998): characters and evolution rules (docs/TAMAOTCH_MAP.md). The kit ships no dump.

Its own engine (no code shared with the Angel, Umino, Mothra or Digital Monster maps). RAM (confirmed in the emulator):
0x1D8 the character (0x1D9 its high nibble, 0), 0x1C0-0x1DF the character's record (loaded by 0x0B00 through a JPBA
table, one LBPX run per character), 0x1DC-0x1DD the hours left until the next evolution (binary, from the record),
0x104 / 0x105 minutes (ones, tens), 0x106 / 0x107 hours. Each hour 0x0DCC counts 0x1DC down; at zero it jumps to
0x0A03, which runs the tree at 0x0A10 (a JPBA table by character) and stores the result at 0x1D8 (0x0A06). Characters
9 and 10 are skipped by the hourly countdown (0x0DB7): they are final. The tree's three tests: 0x0AD3 "0x1F7 < 3",
0x0AD6 "0x1E9 < 2" (one shared constant each) and 0x0AC1, the index (0, 1, 2) of the largest of 0x1E6, 0x1E7, 0x1E8
(ties go to the lower index), compared per rule with CP A,#n. Outcomes are LD A,#n words shared between rules."""
from . import petrules as PR

DOC = 'docs/TAMAOTCH_MAP.md'
KEY, TITLE = 'tamaotch', 'TamaOtch'
TAMAOTCH_SHA = 'b4eecf69ef28de62'
BOOT = ','.join(['3:M:3.2'] + [f'{6 + k}.0:L:0.3' for k in range(9)] + ['16:L:0.5', '20:R:0.3', '25:L:0.3'])
CHAR_RAM = 0x1D8
SLOTS = 15
MIST, POP = 0x0AD4, 0x0AD7          # the shared constants: CP MX,#3 (0x1F7) and CP MX,#2 (0x1E9)
SKILL_RAM = (0x1E6, 0x1E7, 0x1E8)
ABOUT = ('The rules run on the hour once the hours left in the character\'s record reach zero. Three things decide: care '
         'mistakes (calls left unanswered, cleared at each evolution), popularity (0-4; a fan letter sent when she calls with an '
         'empty meter adds one) and which training game she has played most: 0 Dancing, 1 Acting, 2 Ad-lib (ties go to the lower '
         'number). Popularity starts at 2. The care and popularity thresholds are shared by every rule, and each outcome number '
         'by the rules that load it. Characters 9 and 10 are final (the hourly countdown skips them).')
# Names (Tamagotchi Wiki), matched to slots: 1, 2, 5 and 8 by their records (sleep, wake and stage times equal to the
# wiki's for Ashitchi, AsaDoratchi, Kakuretchi and Tabakotchi), the rest by the rules (11-14 reuse the pictures and
# records of 2-5: the same characters at the next stage; 7 -> 9 is Baradorutchi -> TamaOtchi; 14 -> 10 Kakuretchi ->
# Sendatchi). The wiki's Kakuretchi conditions match the rules with training 0 Dancing, 1 Acting, popularity < 2 low.
NAMES = {0: 'Egg', 1: 'Ashitchi', 2: 'AsaDoratchi', 3: 'Mochimotchi', 4: 'Tamaotchi', 5: 'Kakuretchi', 6: 'Hariutchi',
         7: 'Baradorutchi', 8: 'Tabakotchi', 9: 'TamaOtchi', 10: 'Sendatchi', 11: 'AsaDoratchi (Active)',
         12: 'Mochimotchi (Active)', 13: 'Tamaotchi (Mature)', 14: 'Kakuretchi (Mature)'}
STAGES = {1: 'baby', 2: 'child', 3: 'child', 4: 'teen', 5: 'teen', 11: 'teen', 12: 'teen',
          6: 'adult', 7: 'adult', 8: 'adult', 13: 'adult', 14: 'adult', 9: 'final', 10: 'final'}
INPUTS = {'care': dict(label='care mistakes', ram=[0x1F7], max=15),
          'pop': dict(label='popularity (0-4)', ram=[0x1E9], max=4),
          'skill': dict(label='most-played training (0 Dancing, 1 Acting, 2 Ad-lib)', ram=list(SKILL_RAM), max=2)}
SKILLS = {0: 'Dancing', 1: 'Acting', 2: 'Ad-lib'}
OUTCOME = 'imm'
OUTCOMES = list(range(1, 15))


def _c(k, t, a): return (k, t, (a,))


M, P = _c('care', '<', MIST), _c('pop', '<', POP)
def S(a, t='=='): return _c('skill', t, a)
def R(cond, then): return dict(cond=cond, then=then)


RULES = {
    1: [R([M, S(0x0A28)], 0x0AA4), R([M], 0x0AA6), R([S(0x0A2B)], 0x0AA4), R([], 0x0AA6)],
    2: [R([M, P, S(0x0A39)], 0x0AA8), R([M, P], 0x0AAA), R([M, S(0x0A33)], 0x0AA8), R([M, S(0x0A35)], 0x0AB4), R([M], 0x0AAA),
        R([P], 0x0AAA), R([S(0x0A3F)], 0x0AB4), R([], 0x0AAA)],
    3: [R([M, P], 0x0AAA), R([M, S(0x0A47)], 0x0AA8), R([M, S(0x0A49)], 0x0AB2), R([M], 0x0AAA),
        R([P], 0x0AAA), R([S(0x0A4F)], 0x0AB2), R([], 0x0AAA)],
    4: [R([M, P, S(0x0A5D)], 0x0AAC), R([M, P, S(0x0A5F)], 0x0AB8), R([M, P], 0x0AB0), R([M, S(0x0A57)], 0x0AAC), R([M, S(0x0A59)], 0x0AB8), R([M], 0x0AB0),
        R([P, S(0x0A6B)], 0x0AB8), R([P], 0x0AB0), R([S(0x0A65)], 0x0AAE), R([S(0x0A67)], 0x0AB8), R([], 0x0AB0)],
    5: [R([M, P, S(0x0A77, '!=')], 0x0AB6), R([M, P], 0x0AB0), R([M, S(0x0A73, '!=')], 0x0AB6), R([], 0x0AB0)],
    6: [R([], None)],
    7: [R([M], 0x0ABA), R([], None)],
    8: [R([], None)],
    11: [R([M, P, S(0x0A88)], 0x0AB6), R([M, P, S(0x0A8A)], 0x0AB8), R([M, P], 0x0AB0), R([M, S(0x0A82)], 0x0AAC), R([M, S(0x0A84)], 0x0AAE), R([M], 0x0AB6),
         R([], 0x0AB0)],
    12: [R([M, P, S(0x0A98)], 0x0AB6), R([M, P, S(0x0A9A)], 0x0AB8), R([M, P], 0x0AB0), R([M, S(0x0A92)], 0x0AAC), R([M, S(0x0A94)], 0x0AAE), R([M], 0x0AB6),
         R([S(0x0A9E)], 0x0AB6), R([], 0x0AB0)],
    13: [R([], None)],
    14: [R([M], None), R([], 0x0ABC)],
}
# the code around the tree that the map relies on (word: value)
SHAPE = ([2563, 2564, 2566, 2567, 2568, 2569, 2576, 2582, 2753, 2771, 2774, 2749, 2751, 2816, 2825, 3511, 3532, 3540, 3541], '645bc8de5496946846abbf4fc6e66fb15bd59a8888810737543034d5da311ea4')
HOOKED = ([2563, 2564, 2566, 2567, 2568, 2569, 2576, 2582, 2753, 2771, 2774, 2749, 2751, 2816, 2825, 3511, 3532, 3540, 3541], '4120dd0640f870556aa71d8da7860ec3c6cde4ccbab4c530bd6afae3ea067ce6')
TABLE = ([2583, 2584, 2585, 2586, 2587, 2588, 2589, 2590, 2591, 2592, 2593, 2594, 2595, 2596], '5944b9176d75fa33b06c496d185ef7979fc17b35a070830b6c8fc5bb1b276cf0')
SKIP_COMMON = True               # the idle loop alternates the pet with a full-screen scene every second
TEST_T0, TEST_GAP, TEST_READ = 420, 100, 80     # after the hatch (about 265 s); the hour turns about 40 s after the pokes


def looks_like(W):
    try:
        return (matches(W,SHAPE) or matches(W,HOOKED)) and matches(W,TABLE) and \
            all((W[a] & 0xF00) == 0xD00 for rs in RULES.values() for r in rs for _, _, ads in r['cond'] for a in ads) and \
            all((W[r['then']] & 0xFF0) == 0xE00 for rs in RULES.values() for r in rs if r['then'] is not None)
    except IndexError: return False


def outcomes_text():
    return 'characters 1-14'


def is_tamaotch(data):
    from . import otherpets as OP
    return OP.identify(data).get('sha256', '')[:16] == TAMAOTCH_SHA


def record(W, ch):
    """{RAM address: value}: the record the game loads into 0x1C0-0x1DF for character ch, by running its own loader
    (0x0B00, character in 0x1D8) on the kit's CPU interpreter"""
    from .cpu6200 import Cpu
    c = Cpu(W); c.sp = 0xF0; c.m[0x1D8] = ch & 0xF; c.m[0x1D9] = ch >> 4
    c.xp = c.yp = 1
    c.call(0x0B00, x=0x1C0, y=0x1D8)
    return {a: c.m[a] for a in range(0x1C0, 0x1E0)}


def evolve_hours(W):
    """{character: hours from evolving into it until its next evolution}, read from each record"""
    out = {}
    for ch in range(1, SLOTS):
        r = record(W, ch); out[ch] = r[0x1DC] | r[0x1DD] << 4
    return out


def skill_pokes(v, s):
    """training counters with training v the highest"""
    return [f'{s}:{a:03X}={5 if k == v else 1:X}' for k, a in enumerate(SKILL_RAM)]


def test_pokes(W, ch, inputs, s, hour=None, **kw):
    """make ch the character with these inputs at second s, its record loaded, one hour left, and the clock at x:59"""
    p = [f'{s}:{CHAR_RAM:03X}={ch:X}', f'{s}:1D9=0']
    for kind, v in inputs.items():
        p += skill_pokes(v, s) if kind == 'skill' else [f'{s}:{INPUTS[kind]["ram"][0]:03X}={v:X}']
    p += [f'{s}:1DC=1', f'{s}:1DD=0', f'{s}:104=9', f'{s}:105=5']
    return p


def picture_pokes(W, s, t):
    if not 1 <= s < SLOTS: return [f'{t}:{CHAR_RAM:03X}={s:X}']
    return [f'{t}:{a:03X}={v:X}' for a, v in record(W, s).items() if a < 0x1DE]     # 0x1DE-0x1DF are live state bits


def read_char(r):
    return int(r[CHAR_RAM], 16) | int(r[CHAR_RAM + 1], 16) << 4


# Sound (docs/TAMAOTCH_MAP.md, "Sound"): the TamaOtch's own engine, tamakit/petsound.py call_*. Addresses only; the
# jingles are read from each dump (every LD X ; LD Y ; PSET 0F ; CALL 80).
SOUND = dict(starter=0x0F80, pitch=0x586, length=0x540, on=0x595, off=(0x59C, 0x59D),
             unit=6656 / 32768, short=3,                        # one length unit: 0.203 s; a 0 wait: under one unit
             hook=0x04F2,                       # the key click: points X at the buzzer register (0xF74), then sets its pitch
             test_t=60.0, window=7.0, boot=BOOT,
             beeps=(('the egg', (0x1431, 0x1448, 0x1FCC, 0x1FCF), (205, 300)),),
             beep_rhythm='(2{0})+(2{1}2)+(2{2}{3})+')      # shaking, hatching, the pet's first two notes; with the fixed F7s between them


# Text (docs/TAMAOTCH_MAP.md, "Text"): words are routines in page 0x16 that call shared glyph routines (one column per
# LBPX), and those glyph routines are also called by some 20 other routines on screens not mapped yet, so the menu
# words cannot be retyped in place without changing those. The greeting the idle loop shows (おはよう / ございます,
# 0x1B94) is its own: its bottom line is 32 columns of its own (0x1BAA-0x1BC9); its top line calls two glyphs (PSET ;
# CALL twice) and a two-column blank (CALZ 0x59) before 15 columns of its own, and those six call words become column
# words of their own (LBPX), the same number of words, so the line is 20 columns drawn from 0x1B95 (the screen is
# cleared before it; checked in the emulator). Placed by screen x as tamakit/pictext.py words ('cols').
TEXT = [dict(name='Greeting: top', cols=[(i, 0x1B95 + i) for i in range(20)], force=[0x1B95, 0x1B96, 0x1B97, 0x1B98, 0x1BA2]),
        dict(name='Greeting: bottom', cols=[(i, 0x1BAA + i) for i in range(32)]), dict(name='Status: age unit', cols=[(24 + i, 0x18BA + i) for i in range(8)])]
ENGLISH = {'Greeting: top': 'GOOD', 'Greeting: bottom': 'MORNING', 'Status: age unit': 'YR'}


def text_words():
    """[(name, size)] of every word that can be typed: the greeting's lines and the menu words (tamakit/totext.py)"""
    from . import totext as TT
    return [(w['name'], f'{len(w["cols"])} columns') for w in TEXT] + [(n, ' + '.join(f'{x} columns' for x in ws)) for n, _, ws, _ in TT.WORDS]


def text_english():
    from . import totext as TT
    return {**ENGLISH, **TT.ENGLISH}


def text_full(texts):
    """what a build writes for these typed words: a menu word brings the whole menu set with it (they share their
    letters in the ROM) and the greeting, which borrows two of them; what is not typed takes the English set"""
    from . import totext as TT
    texts = {n: t for n, t in texts.items() if t}
    return {**text_english(), **texts} if set(texts) & set(TT.ENGLISH) else texts


def text_write(W, texts):
    """-> (words, log): typed words written in place"""
    from . import pictext as PX, totext as TT
    texts = text_full(texts); W2 = list(W); log = []
    menu = {n: t for n, t in texts.items() if n in TT.ENGLISH}; greet = {n: t for n, t in texts.items() if n not in TT.ENGLISH}
    if menu: W2, log = TT.write(W2, menu)
    for w in TEXT:
        if w['name'] not in greet: continue
        for a in w.get('force', ()):                   # the call words of the top line become column words
            if W2[a] >> 8 != 9: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> 900  text (a call becomes a column)'); W2[a] = 0x900
    if greet: W2, lg = PX.write(W2, TEXT, PX.translate(W2, TEXT, greet)); log += lg
    return W2, log


def text_checks(W, rom, texts):
    """[(ok, note)] for a build: every word drawn on screen as typed in the menu tour, or, where the tour does not come
    by its screen, by its own routine on the kit's CPU"""
    from . import pictext as PX, totext as TT
    texts = text_full(texts); F = text_frames(rom); out = []
    greet = [n for n in texts if n not in TT.ENGLISH]; menu = [n for n in texts if n in TT.ENGLISH]
    for n, s in PX.check(W, TEXT, F, greet).items(): out.append((s, f'text "{n}": ' + ('drawn on screen as typed (checked in the emulator, menu tour).' if s else 'not seen on screen as typed in the menu tour.')))
    seen = TT.on_screen(W, F, menu) if menu else {}
    for n in menu:
        if n in seen: out.append((seen[n], f'text "{n}": ' + (f'{texts[n]} is on screen as typed (checked in the emulator, menu tour).' if seen[n] else 'on screen, but with something left beside it.')))
        elif n in TOUR_WORDS: out.append((False, f'text "{n}": not seen on screen in the menu tour.'))
        else: out.append((True, f'text "{n}": {texts[n]}, drawn by the game\'s own routine on the kit\'s CPU (the tour does not come by its screen).'))
    return out


# the menu words the tour's screens show on the original dump (the rest appear only at certain times)
TOUR_WORDS = ('Food: meal', 'Food: snack', 'Status: discipline', 'Status: hunger', 'Status: happy', 'Status: practice', 'Lights: on', 'Lights: off',
              'Training: ad-lib', 'Training: dancing', 'Training: acting')


def text_frames(rom):
    """the screens around the greeting (it alternates with the pet in the idle loop) and a menu tour, from 1500 s"""
    from . import emu
    t = 1500.0; pr = []
    for k in range(0, 9):
        for i in range(k): pr.append(f'{t:.1f}:L'); t += 0.8
        pr.append(f'{t:.1f}:M'); t += 2.5
        for j in range(3): pr.append(f'{t:.1f}:M'); t += 2.5
        for j in range(2): pr.append(f'{t:.1f}:L'); t += 2
        pr.append(f'{t:.1f}:R'); t += 2; pr.append(f'{t:.1f}:R'); t += 2
    day = emu.run(rom, int(t) + 3, pr, frames=True, shotstep=8192, boot=BOOT)['ram'][1500 * 4:]
    # the training names (one a press), then the lights, which only a sleeping pet's menu opens: the clock set to 19:58
    train = emu.run(rom, 313, [f'{301 + .8 * i:.1f}:L' for i in range(6)] + ['306.2:M', '308.4:L', '310.6:L'], frames=True, shotstep=8192, boot=BOOT)['ram'][300 * 4:]
    clock = [f'330:{a:03X}={v:X}' for a, v in ((0x104, 8), (0x105, 5), (0x106, 7), (0x107, 8))]
    night = emu.run(rom, 1215, [f'{1200 + .8 * i:.1f}:L' for i in range(8)] + ['1206.8:M', '1210.8:L'], pokes=clock, frames=True, shotstep=8192, boot=BOOT)['ram'][1200 * 4:]
    return day + train + night



# Settings (docs/TAMAOTCH_MAP.md, "Settings"): each character's record is one LBPX run (character c: the JP at
# 0x0B0A + 2(c - 1)), copied to RAM 0x1C0-0x1DF by 0x0B00. One word, two nibbles each. Times are the clock's own
# format (RAM 0x104-0x107): minutes BCD; hours 0-11 BCD with 8 added to the tens digit after noon (noon = PM 0).
# 0x0C4A compares the clock with 0x1C0 (wake) and 0x1C4 (sleep), and with 0x1C8 / 0x1CC (the stage, the daily
# 30-minute show); word +15 is the hours to the next evolution (binary). Characters 11-14 use the records of 2-5.
SET_FIELDS = (('wake', 0, 'wake time'), ('sleep', 2, 'sleep time'), ('stage_start', 4, 'stage start'),
              ('stage_end', 6, 'stage end'))   # k: the field's first word in the record (RAM 0x1C0 + 2k)


class TamaOtchError(Exception):
    pass


def name(ch):
    return NAMES.get(ch) or f'character {ch}'


def record_words(W, ch):
    """{RAM address: (word, nibble)}: which word of the ROM writes each record nibble for character ch, seen by running
    the game's own loader (0x0B00) on the kit's CPU"""
    from .cpu6200 import Cpu
    if not 1 <= ch < SLOTS: raise TamaOtchError(f'character {ch} has no record')
    c = Cpu(W); c.sp = 0xF0; c.m[0x1D8] = ch & 0xF; c.m[0x1D9] = ch >> 4; c.xp = c.yp = 1
    c.x = 0x1C0; c.y = 0x1D8; c.pc = 0x0B00; c.np = 0x0B
    sent = 0x0FFE; c.m[0xEF] = sent >> 8; c.m[0xEE] = sent >> 4 & 0xF; c.m[0xED] = sent & 0xF; c.sp = 0xED
    out = {}
    for _ in range(400):
        if c.pc == sent: break
        pc = c.pc; w = W[pc]; x = c.x
        c.step()
        if w >> 8 == 9:
            for k in (0, 1): out[(x & 0xF00) | ((x + k) & 0xFF)] = (pc, k)
    return out


def record_at(W, ch):
    """{field: word address} of character ch's record: the LBPX words that write each time (minutes, hours) and the
    hours to evolve"""
    rw = record_words(W, ch); out = {}
    for f, k, _ in SET_FIELDS:
        m, h = rw.get(0x1C0 + 2 * k), rw.get(0x1C0 + 2 * k + 2)
        if not m or not h or m[1] or h[1] or rw.get(0x1C1 + 2 * k, (0, 1))[0] != m[0] or rw.get(0x1C3 + 2 * k, (0, 1))[0] != h[0]:
            raise TamaOtchError(f'{name(ch)}: the record is not the shape the map describes')
        out[f] = (m[0], h[0])
    hrs = rw.get(0x1DC)
    if hrs and not hrs[1] and rw.get(0x1DD, (0, 1))[0] == hrs[0]: out['evolve_hours'] = hrs[0]
    return out


def _time(wm, wh):
    m = (wm >> 4 & 0xF) * 10 + (wm & 0xF); t = wh >> 4 & 0xF
    return (12 if t & 8 else 0) + (t & 7) * 10 + (wh & 0xF), m


def _tword(h, m):
    pm, h12 = h >= 12, h % 12
    return 0x900 | (m // 10) << 4 | m % 10, 0x900 | ((h12 // 10) | (8 if pm else 0)) << 4 | h12 % 10


def settings(W):
    """{character: {field: 'HH:MM' or hours}} for characters 1-10 (11-14 share 2-5)"""
    out = {}
    for ch in range(1, 11):
        a = record_at(W, ch); s = {}
        for f, _, _ in SET_FIELDS:
            h, m = _time(W[a[f][0]], W[a[f][1]]); s[f] = f'{h:02d}:{m:02d}'
        if 'evolve_hours' in a: s['evolve_hours'] = W[a['evolve_hours']] & 0xFF
        out[ch] = s
    return out


def write_settings(W, edits):
    """edits {character: {field: 'HH:MM' | hours}} -> (W2, log)"""
    W2 = list(W); log = []; why = {f: w for f, _, w in SET_FIELDS}
    for ch, fs in edits.items():
        ch = int(ch)
        if not 1 <= ch <= 10: raise TamaOtchError(f'character {ch}: settings are for characters 1-10 (11-14 share 2-5)')
        a = record_at(W2, ch)
        for f, v in fs.items():
            if f == 'evolve_hours':
                v = int(v)
                if not 1 <= v <= 255: raise TamaOtchError(f'{name(ch)}: hours to the next evolution are 1-255')
                if 'evolve_hours' not in a: raise TamaOtchError(f'{name(ch)}: its hours are not written by one word of its record')
                ws = [(a['evolve_hours'], 0x900 | v)]; what = f'hours to evolve {v}'
            elif f in why:
                try: h, m = (int(x) for x in str(v).split(':'))
                except ValueError: raise TamaOtchError(f'{name(ch)}: the {why[f]} is a time like 21:00')
                if not (0 <= h <= 23 and 0 <= m <= 59): raise TamaOtchError(f'{name(ch)}: the {why[f]} is a time from 00:00 to 23:59')
                wm, wh = _tword(h, m)
                ws = [(a[f][0], wm), (a[f][1], wh)]; what = f'{why[f]} {h:02d}:{m:02d}'
            else: raise TamaOtchError(f'unknown setting {f}')
            for ad, w in ws:
                if W2[ad] != w: log.append(f'word {ad:04X} byte {2 * ad:04X}: {W2[ad]:03X} -> {w:03X}  {name(ch)} {what}'); W2[ad] = w
    return W2, log


# Clock secret (docs/TAMAOTCH_MAP.md, "Clock secret"): "if the pet would become C at hour H, it becomes X instead".
# The rules return the next character in A to the store 0x0A06 (LD X,#D8 ; LD MX,A ; PSET 0B ; CALL 00: the record
# loader). Interrupts are on there (seen) and tamalib runs a handler in the current bank, so the first three words become
# DI ; PSET 13 ; JP F5 (bank 0). 0x13F5 (11 spare words) compares A with C and the clock (0x106 hour ones, 0x107 tens
# + 8 after noon) with H and sets A = X on a match; 0x1CF9 stores it, EI ; PSET 05 ; JP FC (nothing is taken after an
# EI or a PSET, so the jump reaches bank 0 first); 0x05FC (bank 0, 4 spare words) calls the loader from bank 0 (a RET
# in tamalib returns within the current bank) and jumps back to 0x0A0A.
SECRET_STORE, SECRET_RUNS = 0x0A06, ((0x13F5, 11), (0x1CF9, 5), (0x05FC, 4))


def _secret_words(c, h, x, W):
    pm, h12 = h >= 12, h % 12
    ones, tens = h12 % 10, (h12 // 10) | (8 if pm else 0)
    r1 = [0xDC0 | c, 0x7FE, 0xB06, 0xDE0 | ones, 0x7FE, 0xEE0, 0xDE0 | tens, 0x7FE, 0xE00 | x, 0xE5C, 0x0F9]
    r2 = list(W[SECRET_STORE:SECRET_STORE+2])+[ 0xF48, 0xE45, 0x0FC]
    r3 = list(W[SECRET_STORE+2:SECRET_STORE+4])+[ 0xE4A, 0x00A]
    return {0x13F5 + k: w for k, w in enumerate(r1)} | {0x1CF9 + k: w for k, w in enumerate(r2)} | \
           {0x05FC + k: w for k, w in enumerate(r3)} | {0x0A06: 0xF57, 0x0A07: 0xE53, 0x0A08: 0x0F5}


def clock_secret(W):
    if fingerprint((W[2566], W[2567], W[2568])) != 'f126b155f26c0356ebbb9bfc4c7e86c15252ca9d45a145c47705ecf303412178': return None
    ones, tens = W[0x13F8] & 0xF, W[0x13FB] & 0xF
    return dict(becomes=W[0x13F5] & 0xF, hour=(12 if tens & 8 else 0) + (tens & 7) * 10 + ones, instead=W[0x13FD] & 0xF)


def write_clock_secret(W, becomes, hour, instead):
    c, h, x = int(becomes), int(hour), int(instead)
    if not (1 <= c < SLOTS and 1 <= x < SLOTS): raise TamaOtchError('characters are 1-14')
    if not 0 <= h <= 23: raise TamaOtchError('the hour is 0-23')
    if c == x: raise TamaOtchError('the secret character is the one it would become anyway')
    if clock_secret(W) is not None: raise TamaOtchError('this ROM already has a secret; start from the original')
    if fingerprint((W[2566], W[2567], W[2568], W[2569])) != 'd798c73c5d6b9f4c364ab16592435758b6945fd54b3e5638c9a77faff73192ef': raise TamaOtchError('the store is not the shape the map describes')
    for a, n in SECRET_RUNS:
        if any(W[a + k] not in (0xFFF, 0xFFB) for k in range(n)): raise TamaOtchError(f'the spare words at {a:04X} are in use')
    W2 = list(W); log = []
    for a, w in sorted(_secret_words(c, h, x, W).items()):
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  clock secret'); W2[a] = w
    if clock_secret(W2) != dict(becomes=c, hour=h, instead=x): raise TamaOtchError('the secret did not read back as written')
    return W2, log

from .sites import matches, fingerprint
