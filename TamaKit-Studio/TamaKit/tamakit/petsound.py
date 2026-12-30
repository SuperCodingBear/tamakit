"""Jingles of other pets whose sequencer reads the P1's entry format from another page, edited in place
(docs/SOUND.md for the format; docs/ANGEL_MAP.md "Sound" for the Angel).

An entry is "LBPX dd ; RETD tt" (dd + 1 ticks, tone tt: bits 0-2 the pitch, bit 3 a rest) or "LBPX dd ; LBPX tt ;
RETD pp" (the same, then go on at pp). A pet's map gives the page, the silence entry and the jingles' start offsets.
In place means the same entries: a jingle keeps its number of notes; each note's pitch (or a rest) and length (1-256
ticks) can change. Entries two jingles share change for both (refused when the two edits disagree).
Nothing here comes from a ROM: the notes are read from the user's dump."""
from . import sound as S


class PetSoundError(Exception):
    pass


def entries(W, cfg, start):
    """[(address of the length word, address of the tone word)] in the order the sequencer plays them from start
    (one round of a loop)"""
    ptr, out, seen = start, [], set()
    while ptr != cfg['silence'] and ptr not in seen and len(out) < 200:
        seen.add(ptr); a = cfg['page'] << 8 | ptr; ws = []
        while True:
            w = W[a + len(ws)]; ws.append(w)
            if w & 0xF00 == 0x100: break
            if w & 0xF00 != 0x900 or len(ws) > 3: raise PetSoundError(f'0x{a:04X}: not a sound entry')
        out.append((a, a + 1))
        ptr = (ptr + 2) & 0xFF if len(ws) == 2 else ws[2] & 0xFF
    return out


def notes(W, cfg, start):
    return [(None if W[t] & 8 else W[t] & 7, (W[d] & 0xFF) + 1) for d, t in entries(W, cfg, start)]


def survey(W, cfg):
    """[dict(at, name, heard, notes, count)] for the pet's jingles"""
    out = []
    for at, (name, heard) in sorted(cfg['jingles'].items()):
        ns = notes(W, cfg, at)
        out.append(dict(at=at, name=name, heard=heard, notes=S.text(ns), count=len(ns)))
    return out


def write(W, cfg, edits):
    """edits {start offset: 'C7:4 -:2 ...'} -> (words, log); each jingle keeps its number of notes"""
    W2 = list(W); log = []; want = {}
    for at, txt in edits.items():
        at = int(at)
        if at not in cfg['jingles']: raise PetSoundError(f'no jingle at {at:02X}')
        name = cfg['jingles'][at][0]
        import re
        if any(int(n) > 256 for n in re.findall(r':(\d+)', txt)): raise PetSoundError(f'{name}: a note is at most 256 ticks in place')
        try: ns = S.parse(txt)
        except S.SoundError as e: raise PetSoundError(f'{name}: {e}')
        es = entries(W, cfg, at)
        if len(ns) != len(es): raise PetSoundError(f'{name}: it has {len(es)} notes in place; this has {len(ns)}')
        for (d, t), (p, n) in zip(es, ns):
            if n > 256: raise PetSoundError(f'{name}: a note is at most 256 ticks')
            v = ((W[d] & 0xF00) | (n - 1), (W[t] & 0xFF0) | (8 if p is None else p))
            if want.get(d, v) != v: raise PetSoundError(f'{name}: a note it shares with another jingle is edited two ways')
            want[d] = v
    for d, (dw, tw) in sorted(want.items()):
        for a, w in ((d, dw), (d + 1, tw)):
            if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  sound'); W2[a] = w
    return W2, log


def play_pokes(cfg, at, t):
    """pokes that make the sequencer start the jingle at `at` once, at second t (as the pet's play routine would)"""
    return [f'{t}:{a:03X}={v:X}' for a, v in cfg['play'](at)]


def heard(rom, cfg, at, t=None, boot=None):
    """[(pitch or None, ticks)] the emulator's buzzer plays for the jingle, started by pokes"""
    from . import emu
    t = t or cfg['test_t']
    secs = t + 2 + sum(n for _, n in notes(__import__('tamakit.bases', fromlist=['words']).words(open(rom, 'rb').read()), cfg, at)) * S.TICK
    r = emu.run(rom, int(secs) + 2, [], pokes=play_pokes(cfg, at, t), sound=True, boot=boot if boot is not None else cfg.get('boot'))
    return S.heard(r['sound'], t, secs + 1)


def check(rom, cfg, ats=None, boot=None):
    """{start offset: (ok, heard, expected)}: each jingle as the emulator plays it against its notes in the ROM
    (neighbouring notes of one pitch merged: the buzzer cannot tell them apart)"""
    from . import bases
    W = bases.words(open(rom, 'rb').read()); out = {}
    for at in (ats if ats is not None else sorted(cfg['jingles'])):
        want = S.merge(notes(W, cfg, at))
        while want and want[0][0] is None: want.pop(0)
        while want and want[-1][0] is None: want.pop()
        got = S.merge(heard(rom, cfg, at, boot=boot))
        # a looping jingle (played in the game with a repeat count) goes round until stopped here: its first round counts
        ok = len(got) >= len(want) and all(g[0] == w[0] and (abs(g[1] - w[1]) <= 1 or (k == len(want) - 1 and g[1] >= w[1]))
                                         for k, (g, w) in enumerate(zip(got, want)))
        out[at] = (ok, S.text(got), S.text(want))
    return out


# ---------------------------------------------------------------------------------------------------- nibble jingles
# The Mothra's engine (docs/MOTHRA_MAP.md, "Sound"): a jingle is a routine that points X at a RAM buffer and writes one
# nibble per note with immediates (LBPX: two notes, low nibble first; RETD likewise; LDPX MX,#n: one), sometimes through
# a shared run it calls, then jumps to the player. A note nibble: bits 0-2 the buzzer pitch (1-7 = G#7 ... D6, the P1's
# numbers; 0 = a rest), bit 3 long. The kit runs each routine on its CPU interpreter to see which word writes which
# note, and edits those immediates in place: a jingle keeps its number of notes; each note takes a pitch (C8 is not
# available: 0 is the rest) and is short or long.

# The Digital Monster's format (cfg fmt 'onbit'): bit 3 sounds pitch n & 7 (0 = C8 here), a nibble without it is a
# rest; every note lasts the jingle's tempo, a timer value the code after the end call sets (0x00AC: A, B), which the
# trace follows to read.

def nib_tempo(W, cfg, entry):
    """the ticks a note of this jingle lasts ('onbit' engines)"""
    return nib_trace(W, cfg, entry, tempo=True)


def nib_trace(W, cfg, entry, tempo=False):
    """[(word address, nibble 0 / 1)] in the order the routine at entry writes its notes"""
    from .cpu6200 import Cpu, CpuError
    c = Cpu(W); c.sp = 0xE0
    sent = 0x0FFE | (entry & 0x1000)
    c.m[(c.sp - 1) & 0xFF] = sent >> 8 & 0xF; c.m[(c.sp - 2) & 0xFF] = sent >> 4 & 0xF; c.m[(c.sp - 3) & 0xFF] = sent & 0xF
    c.sp = (c.sp - 3) & 0xFF; c.pc = entry; c.np = entry >> 8 & 0x1F
    out = []
    done = False
    for _ in range(20000):
        if c.pc in cfg['play_at'] and not done:
            if not tempo: return out
            done = True
        if tempo and done and c.pc == cfg['tempo_at']:
            v = c.a | c.b << 4
            if v not in cfg['tempo_ticks']: raise PetSoundError(f'jingle {entry:04X}: tempo value {v:02X} is not one the map knows')
            return cfg['tempo_ticks'][v]
        if done:
            c.step(); continue
        pc = c.pc; w = W[pc]; x = c.x
        try: c.step()
        except CpuError as e: raise PetSoundError(f'jingle {entry:04X}: {e}')
        lo, hi = cfg['buffer']
        if w >> 8 in (9, 1): out += [(pc, k) for k in (0, 1) if lo <= ((x & 0xF00) | ((x + k) & 0xFF)) < hi]   # notes land in the buffer only
        elif w & 0xFF0 == 0xE60 and lo <= x < hi: out.append((pc, 0))
        if c.pc == sent: break
    raise PetSoundError(f'jingle {entry:04X} does not reach the player')


def nib_notes(W, cfg, entry):
    """the notes the routine writes: [(pitch or None, ticks)]"""
    out = []
    if cfg.get('fmt') == 'onbit':
        t = nib_tempo(W, cfg, entry)
        for a, k in nib_trace(W, cfg, entry):
            v = W[a] >> 4 * k & 0xF
            out.append((v & 7 if v & 8 else None, t))
        return out
    for a, k in nib_trace(W, cfg, entry):
        v = W[a] >> 4 * k & 0xF
        out.append((None if v & 7 == 0 else v & 7, cfg['long'] if v & 8 else cfg['short']))
    return out


def nib_survey(W, cfg):
    out = []
    for at, (name, where) in sorted(cfg['jingles'].items()):
        ns = nib_notes(W, cfg, at)
        out.append(dict(at=at, name=name, heard=where, notes=S.text(ns), count=len(ns)))
    return out


def nib_write(W, cfg, edits):
    """edits {entry: 'D7:15 G#7:2 -:2 ...'} (lengths: the short or the long one only) -> (words, log)"""
    W2 = list(W); log = []; want = {}
    for at, txt in edits.items():
        at = int(at)
        if at not in cfg['jingles']: raise PetSoundError(f'no jingle at {at:04X}')
        name = cfg['jingles'][at][0]
        onbit = cfg.get('fmt') == 'onbit'
        if onbit:                                       # every note lasts the jingle's tempo: a length may be left out
            t = nib_tempo(W, cfg, at)
            txt = ' '.join(x if ':' in x else f'{x}:{t}' for x in txt.replace(',', ' ').replace('|', ' ').split())
        try: ns = S.parse(txt)
        except S.SoundError as e: raise PetSoundError(f'{name}: {e}')
        tr = nib_trace(W, cfg, at)
        if len(ns) != len(tr): raise PetSoundError(f'{name}: it has {len(tr)} notes in place; this has {len(ns)}')
        for (a, k), (p, n) in zip(tr, ns):
            if onbit:
                if n != t: raise PetSoundError(f'{name}: every note of this jingle lasts {t} ticks (its tempo)')
                v = 0 if p is None else 8 | p
                if want.get((a, k), v) != v: raise PetSoundError(f'{name}: a note written by a shared or repeated word (0x{a:04X}) is edited two ways')
                want[(a, k)] = v; continue
            if p == 0: raise PetSoundError(f'{name}: C8 is not available here (pitch 0 is the rest)')
            if n not in (cfg['short'], cfg['long']): raise PetSoundError(f'{name}: a note is short ({cfg["short"]} ticks) or long ({cfg["long"]})')
            v = (0 if p is None else p) | (8 if n == cfg['long'] else 0)
            key = (a, k)
            if want.get(key, v) != v: raise PetSoundError(f'{name}: a note written by a shared or repeated word (0x{a:04X}) is edited two ways')
            want[key] = v
    for (a, k), v in sorted(want.items()):
        w = (W2[a] & ~(0xF << 4 * k)) | v << 4 * k
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  sound'); W2[a] = w
    return W2, log


def nib_heard(rom, cfg, at, boot=None):
    """the jingle at `at` as the emulator plays it: a copy whose hook entry (a jingle the game plays by itself at
    cfg['test_t']) jumps to it; no key press, so no menu or timeout gets in the way"""
    from . import emu, bases
    import tempfile, os
    W = bases.words(open(rom, 'rb').read())
    hook = cfg['hook']
    if at != hook:
        if at >> 8 == hook >> 8: W[hook] = at & 0xFF                     # JP within the page
        else: W[hook] = 0xE40 | (at >> 8 & 0x1F); W[hook + 1] = at & 0xFF  # PSET ; JP
    for a in cfg.get('mute', ()): W[a] = 0xFFB                           # NOP5: the game's own repeats of the hook
    f = tempfile.mktemp(suffix='.bin'); open(f, 'wb').write(bytes(b for w in W for b in (w >> 8, w & 0xFF)))
    t = cfg['test_t']; secs = t + cfg['window']
    try:
        r = emu.run(f, int(secs) + 2, [], sound=True, boot=boot if boot is not None else cfg.get('boot'))
        return S.heard(r['sound'], t - 0.2, secs)
    finally: os.remove(f)


def nib_check(rom, cfg, ats=None):
    from . import bases
    W = bases.words(open(rom, 'rb').read()); out = {}
    for at in (ats if ats is not None else sorted(cfg['jingles'])):
        ns, left, cut = [], (cfg['window'] - 0.5) / S.TICK, False      # the part that fits the window before the game's next sound
        for p, n in nib_notes(W, cfg, at):
            if n > left: cut = True; break
            ns.append((p, n)); left -= n
        want = S.merge(ns)
        while want and want[0][0] is None: want.pop(0)
        while want and want[-1][0] is None: want.pop()
        got = S.merge(nib_heard(rom, cfg, at))
        # every note heard as written; a jingle that repeats (its end flag) goes round again after it, which is fine
        ok = len(got) >= len(want) and all(g[0] == w[0] and (abs(g[1] - w[1]) <= max(1, w[1] // 8) or (k == len(want) - 1 and g[1] >= w[1]))
                                         for k, (g, w) in enumerate(zip(got, want)))
        out[at] = (ok, S.text(got), S.text(want))
    return out


# The TamaOtch's engine (docs/TAMAOTCH_MAP.md, "Sound"): a jingle is a bank-1 routine of CALZ words that the sound
# coroutine runs: a pitch call (cfg['pitch'] + 2n: buzzer pitch n, 0 = C8 ... 7 = D6, and sound on), a length call
# (cfg['length'] + 2k: wait k units, k = 0 a short wait) that yields until the time is up, a re-sound call (cfg['on'])
# and the off calls (cfg['off']). A note is a pitch (or off: a rest) and the length calls after it. The game starts a
# jingle with LD X,#lo ; LD Y,#page ; PSET ; CALL starter (cfg['starter']). In place: the same calls, each pitch and
# each length call changed; a note keeps its number of length calls.

def call_ticks(cfg, k):
    """kit ticks of one length call k"""
    return cfg['short'] if k == 0 else int(round(k * cfg['unit'] / S.TICK))


def call_jingles(W, cfg):
    """{entry: [caller addresses]} read from the dump: every start of a jingle through the starter"""
    st = cfg['starter']; out = {}
    for a in range(4, len(W)):
        if W[a] == 0x400 | (st & 0xFF) and W[a - 1] == 0xE40 | (st >> 8 & 0x1F) and W[a - 3] >> 8 == 0xB and W[a - 2] >> 8 == 0x8:
            e = 0x1000 | (W[a - 2] & 0xF) << 8 | (W[a - 3] & 0xFF)
            out.setdefault(e, []).append(a)
    return out


def call_tokens(W, cfg, entry):
    """[(address, kind, value)] from the jingle's first sound call to the first word that is not one (up to 3 words
    of set-up first): kind 'p' pitch n, 'l' length k, 'on', 'off'"""
    a = entry
    def kind(w):
        if w >> 8 != 5: return None
        lo = w & 0xFF; p, l = cfg['pitch'] & 0xFF, cfg['length'] & 0xFF
        if p <= lo <= p + 14 and (lo - p) % 2 == 0: return 'p', (lo - p) // 2
        if l <= lo <= l + 8 and (lo - l) % 2 == 0: return 'l', (lo - l) // 2
        if w == cfg['on']: return 'on', 0
        if w in cfg['off']: return 'off', 0
        return None
    while a < entry + 4 and not kind(W[a]): a += 1
    out = []
    while a < len(W) and kind(W[a]):
        out.append((a,) + kind(W[a])); a += 1
    if not out or out[0][1] not in ('p', 'off'): raise PetSoundError(f'jingle {entry:04X}: no sound calls where the map expects them')
    return out


def call_notes(W, cfg, entry):
    """[(pitch or None, ticks, length address or None, pitch address or None)]: the sound coroutine turns the buzzer
    off each time it resumes, so a pitch (or re-sound) call sounds through the first wait after it only; any further
    wait is a rest, and so is every wait after an off call. A pitch call with no wait after it is a blip (one tick)."""
    out = []; pitch = None; fresh = None
    for a, k, v in call_tokens(W, cfg, entry):
        if k in ('p', 'on'):
            if fresh: out.append((fresh[0], 1, None, fresh[1]))
            if k == 'p': pitch = v
            fresh = (pitch, a if k == 'p' else None)
        elif k == 'off':
            if fresh: out.append((fresh[0], 1, None, fresh[1]))
            fresh = None
        else:
            if fresh: out.append((fresh[0], call_ticks(cfg, v), a, fresh[1])); fresh = None
            else: out.append((None, call_ticks(cfg, v), a, None))
    if fresh: out.append((fresh[0], 1, None, fresh[1]))
    return out


def call_beeps(W, cfg):
    """{first address: (name, [pitch addresses], (from, to))}: single beeps the code sounds itself between two waits of
    its animations, each one length unit; only their pitches can be typed"""
    out = {}
    for name, ps, win in cfg.get('beeps', ()):
        p = cfg['pitch'] & 0xFF
        if all(W[a] >> 8 == 5 and p <= W[a] & 0xFF <= p + 14 and (W[a] & 0xFF) - p & 1 == 0 for a in ps): out[ps[0]] = (name, ps, win)
    return out


def _beep_notes(W, cfg, ps): return [((W[a] & 0xFF) - (cfg['pitch'] & 0xFF) >> 1, call_ticks(cfg, 1)) for a in ps]


def call_survey(W, cfg):
    out = [dict(at=at, name=n, heard='the game sounds it itself; only the pitches can be changed', notes=S.text(_beep_notes(W, cfg, ps)), count=len(ps))
           for at, (n, ps, _) in call_beeps(W, cfg).items()]
    for at in sorted(call_jingles(W, cfg)):
        ns = call_notes(W, cfg, at)
        out.append(dict(at=at, name=cfg.get('names', {}).get(at, f'jingle {at:04X}'), heard='started by the game',
                        notes=S.text([(p, n) for p, n, _, _ in ns]), count=len(ns)))
    return out


def call_write(W, cfg, edits):
    """edits {entry: 'C7:7 -:7 D7:22 ...'} (lengths 3 short, 7, 15, 22, 30) -> (words, log)"""
    W2 = list(W); log = []; want = {}; js = call_jingles(W, cfg)
    lens = {call_ticks(cfg, k): k for k in range(5)}
    beeps = call_beeps(W, cfg)
    for at, txt in edits.items():
        at = int(at)
        if at in beeps:
            name, ps, _ = beeps[at]
            try: ns = S.parse(txt)
            except S.SoundError as e: raise PetSoundError(f'{name}: {e}')
            old = _beep_notes(W, cfg, ps)
            if len(ns) != len(old): raise PetSoundError(f'{name}: it has {len(old)} notes in place; this has {len(ns)}')
            for a, (p, n), (_, on) in zip(ps, ns, old):
                if p is None or n != on: raise PetSoundError(f'{name}: only the pitches can be changed; each beep stays {on} ticks')
                want[a] = 0x500 | ((cfg['pitch'] & 0xFF) + 2 * p)
            continue
        if at not in js: raise PetSoundError(f'no jingle at {at:04X}')
        name = cfg.get('names', {}).get(at, f'jingle {at:04X}')
        try: ns = S.parse(txt)
        except S.SoundError as e: raise PetSoundError(f'{name}: {e}')
        old = call_notes(W, cfg, at)
        if len(ns) != len(old): raise PetSoundError(f'{name}: it has {len(old)} notes in place; this has {len(ns)}')
        for (p, n), (op, on, la, pa) in zip(ns, old):
            if pa is None:
                if p != op: raise PetSoundError(f'{name}: note {"rest" if op is None else "repeat"} in place stays a {"rest" if op is None else "repeat of the note before"}')
            else:
                if p is None: raise PetSoundError(f'{name}: a sounding note cannot become a rest in place')
                if want.get(pa, None) not in (None, 0x500 | ((cfg['pitch'] & 0xFF) + 2 * p)):
                    raise PetSoundError(f'{name}: one pitch call (0x{pa:04X}) is edited two ways')
                want[pa] = 0x500 | ((cfg['pitch'] & 0xFF) + 2 * p)
            if la is None:
                if n != 1: raise PetSoundError(f'{name}: a blip (a pitch with no wait after it) lasts 1 tick in place')
                continue
            if n not in lens: raise PetSoundError(f'{name}: a note lasts {", ".join(map(str, sorted(lens)))} ticks here (one wait call each)')
            want[la] = 0x500 | ((cfg['length'] & 0xFF) + 2 * lens[n])
    for a, w in sorted(want.items()):
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  sound'); W2[a] = w
    return W2, log


def call_heard(rom, cfg, at):
    """the jingle as the emulator plays it: a test copy whose key click starts it instead (at cfg['hook'] the click must
    point X at the buzzer register 0xF74 and write it); one press at cfg['test_t']"""
    from . import emu, bases
    import tempfile, os
    W = bases.words(open(rom, 'rb').read()); h = cfg['hook']; st = cfg['starter']
    if W[h] != 0xB74 or W[h + 1] >> 8 != 9: raise PetSoundError('the key click is not where the map expects it')
    W[h:h + 6] = [0xB00 | (at & 0xFF), 0x800 | (at >> 8 & 0xFF), 0xE40 | (st >> 8 & 0x1F), 0x400 | (st & 0xFF), 0xFFB, 0xFFB]
    f = tempfile.mktemp(suffix='.bin'); open(f, 'wb').write(bytes(b for w in W for b in (w >> 8, w & 0xFF)))
    t = cfg['test_t']
    try:
        r = emu.run(f, int(t + cfg['window']) + 2, [f'{t}:L'], sound=True)
        return S.heard(r['sound'], t, t + cfg['window'])
    finally: os.remove(f)


def call_check(rom, cfg, ats=None):
    """{entry: (ok, heard, wanted)}: the pitches in order, and each length within the engine's timing (waits count on a
    free-running timer, so a note can be up to one unit shorter; the last may be cut when the jingle hands back)"""
    from . import bases
    W = bases.words(open(rom, 'rb').read()); out = {}
    unit = cfg['unit'] / S.TICK; beeps = call_beeps(W, cfg)
    for at in (ats if ats is not None else sorted(beeps) + sorted(call_jingles(W, cfg))):
        if at in beeps:                                                 # heard as the game starts up: cfg's rhythm, a pattern over the pitches in place
            from . import emu
            _, ps, (t0, t1) = beeps[at]; import re
            got = ''.join(str(p) for p, _ in S.heard(emu.run(rom, t1 + 1, [], sound=True, boot=cfg.get('boot'))['sound'], t0, t1) if p is not None)
            want = [p for p, _ in _beep_notes(W, cfg, ps)]
            ok = bool(re.match(cfg['beep_rhythm'].format(*want), got))
            out[at] = (ok, ' '.join(S.note_name(p) for p in want) if ok else got[:24], ' '.join(S.note_name(p) for p in want))
            continue
        ns = call_notes(W, cfg, at)
        want = [(p, n) for p, n, _, _ in ns]
        got = [x for x in call_heard(rom, cfg, at) if not (x[0] is None and x[1] <= 1)]     # the off tick at each resume
        g = S.merge(got); w = S.merge(want)
        while w and w[-1][0] is None: w.pop()
        g = g[:len(w)]                                                  # a jingle that loops while the game waits
        ok = len(g) == len(w) and all(gp == wp for (gp, _), (wp, _) in zip(g, w))
        if ok:
            for i, ((gp, gn), (wp, wn)) in enumerate(zip(g, w)):
                # waits count on a free-running timer of one unit: a note lasts up to one unit less than written (or a
                # little more); the last one ends when the jingle hands back
                if i == len(w) - 1: ok &= gn <= wn + 2
                else: ok &= wn - unit - 1 <= gn <= wn + unit / 2 + 1
        out[at] = (ok, S.text(g), S.text(w))
    return out


# The Umino's engine (docs/UMINO_MAP.md, "Sound"): jingle k is two data routines reached through a JPBA table
# (cfg['table'] + index: JP into the page), one writing its steps' length codes into RAM from cfg['len_ram'] (index
# cfg['len_idx'] + k, F ends the jingle) and one their pitches from cfg['pitch_ram'] (index cfg['pitch_idx'] + k; the
# buzzer number, 0 = C8 ... 7 = D6, F a rest). A length code n lasts cfg['lens'][n] kit ticks (measured). The kit runs
# each routine on its CPU to see which word writes which step; in place, a jingle keeps its number of steps.

def step_trace(W, cfg, idx, ram):
    """[(word address, nibble 0 / 1)] in the order the data routine at table index idx writes RAM from `ram`"""
    from .cpu6200 import Cpu, CpuError
    t = cfg['table'] & 0x1F00 | (W[cfg['table'] + idx] & 0xFF)
    c = Cpu(W); c.sp = 0xE0; sent = 0x0FFE | (t & 0x1000)
    c.m[0xDF] = sent >> 8 & 0xF; c.m[0xDE] = sent >> 4 & 0xF; c.m[0xDD] = sent & 0xF; c.sp = 0xDD
    c.pc = t; c.np = t >> 8 & 0x1F; c.x = ram; pos = {}
    for _ in range(5000):
        if c.pc == sent: break
        pc = c.pc; w = W[pc]; x = c.x
        try: c.step()
        except CpuError as e: raise PetSoundError(f'jingle data at {t:04X}: {e}')
        if w >> 8 in (9, 1):
            for k in (0, 1):
                a = (x & 0xF00) | ((x + k) & 0xFF)
                if ram <= a < ram + 48: pos[a - ram] = (pc, k)
    else: raise PetSoundError(f'jingle data at {t:04X} does not return')
    return [pos.get(i) for i in range(48)]


def step_value(W, at): return None if at is None else W[at[0]] >> 4 * at[1] & 0xF


def step_notes(W, cfg, k):
    """[(pitch or None, ticks, length place, pitch place)] of jingle k"""
    L = step_trace(W, cfg, cfg['len_idx'] + k, cfg['len_ram']); P = step_trace(W, cfg, cfg['pitch_idx'] + k, cfg['pitch_ram'])
    out = []
    for i in range(48):
        n = step_value(W, L[i])
        if n is None or n == 0xF: break
        p = step_value(W, P[i])
        out.append((None if p in (None, 0xF) else p, cfg['lens'][n], L[i], P[i]))
    return out


def step_survey(W, cfg):
    out = []
    for k in range(cfg['count']):
        if k in cfg.get('skip', ()): continue
        ns = step_notes(W, cfg, k)
        out.append(dict(at=k, name=cfg.get('names', {}).get(k, f'jingle {k}'), heard=f'sound {k} (table index {cfg["len_idx"] + k:02X} / {cfg["pitch_idx"] + k:02X})',
                        notes=S.text([(p, n) for p, n, _, _ in ns]), count=len(ns)))
    return out


def step_write(W, cfg, edits):
    """edits {k: 'C7:5 -:3 ...'} (lengths: one of cfg['lens']) -> (words, log)"""
    W2 = list(W); log = []; want = {}
    code = {n: i for i, n in enumerate(cfg['lens'])}
    for k, txt in edits.items():
        k = int(k)
        if not 0 <= k < cfg['count'] or k in cfg.get('skip', ()): raise PetSoundError(f'no jingle {k} that can be edited')
        name = cfg.get('names', {}).get(k, f'jingle {k}')
        try: ns = S.parse(txt)
        except S.SoundError as e: raise PetSoundError(f'{name}: {e}')
        old = step_notes(W, cfg, k)
        if len(ns) != len(old): raise PetSoundError(f'{name}: it has {len(old)} notes in place; this has {len(ns)}')
        for (p, n), (op, on, lp, pp) in zip(ns, old):
            if n not in code: raise PetSoundError(f'{name}: a note lasts one of {", ".join(map(str, cfg["lens"]))} ticks here')
            for place, v in ((lp, code[n]), (pp, 0xF if p is None else p)):
                if place is None:
                    if v != 0xF: raise PetSoundError(f'{name}: a rest at the end of its pitches cannot sound in place')
                    continue
                if want.get(place, v) != v: raise PetSoundError(f'{name}: a step written by a shared or repeated word (0x{place[0]:04X}) is edited two ways')
                want[place] = v
    for (a, k), v in sorted(want.items()):
        w = (W2[a] & ~(0xF << 4 * k)) | v << 4 * k
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  sound'); W2[a] = w
    # a data routine can serve more than one jingle (0x1124 on the Umino: jingles 0 and 14), and a jingle left out
    # (cfg['skip']) may be data for other code too: an edit must not change any jingle it was not meant for
    ed = {int(k) for k in edits}
    for j in range(cfg['count']):
        if j in ed: continue
        if j in cfg.get('skip', ()):
            used = {p[0] for i in (cfg['len_idx'], cfg['pitch_idx']) for p in step_trace(W, cfg, i + j, cfg['len_ram' if i == cfg['len_idx'] else 'pitch_ram']) if p}
            if used & {a for a, _ in want}: raise PetSoundError(f'this edit writes words that jingle {j} (left out) also uses')
            continue
        if step_notes(W2, cfg, j) != step_notes(W, cfg, j):
            raise PetSoundError(f'jingle {j} shares its data with an edited jingle; edit it the same way, or leave the shared notes as they are')
    return W2, log


def step_heard(rom, cfg, k):
    """jingle k as the emulator plays it: a test copy whose power-on sound (cfg['hook'], its two table entries) is
    jingle k's; no key presses"""
    from . import emu, bases
    import tempfile, os
    W = bases.words(open(rom, 'rb').read()); tb = cfg['table']; press = cfg.get('by_click', {}).get(k); h = 0 if press else cfg['hook']
    W[tb + cfg['len_idx'] + h] = W[tb + cfg['len_idx'] + k]; W[tb + cfg['pitch_idx'] + h] = W[tb + cfg['pitch_idx'] + k]
    f = tempfile.mktemp(suffix='.bin'); open(f, 'wb').write(bytes(b for w in W for b in (w >> 8, w & 0xFF)))
    secs = cfg['test_t'] + sum(n for _, n, _, _ in step_notes(W, cfg, k)) * S.TICK + 1.5
    if press:                   # one that power-on does not start: the key click is jingle k's, and one key is pressed
        from . import umino
        try: return S.heard(emu.run(f, int(press + 2 * secs) + 6, [f'{press}:L:0.3'], sound=True, boot=umino.BOOT)['sound'], press - 0.5, press + 2 * secs + 4)
        finally: os.remove(f)
    try:
        r = emu.run(f, int(secs) + 2, [], sound=True, boot=f'{int(secs) + 60}:M')
        return S.heard(r['sound'], cfg['test_t'], secs)
    finally: os.remove(f)


def step_check(rom, cfg, ats=None):
    from . import bases
    W = bases.words(open(rom, 'rb').read()); out = {}
    for k in (ats if ats is not None else [k for k in range(cfg['count']) if k not in cfg.get('skip', ())]):
        want = S.merge([(p, n) for p, n, _, _ in step_notes(W, cfg, k)])
        while want and want[-1][0] is None: want.pop()
        while want and want[0][0] is None: want.pop(0)
        got = S.merge(step_heard(rom, cfg, k))
        near = lambda g: len(g) == len(want) and all(gp == wp and abs(gn - wn) <= 1 for (gp, gn), (wp, wn) in zip(g, want))
        if k in cfg.get('by_click', {}):         # it follows the screen's own sound and repeats: one whole pass is looked for
            i = next((i for i in range(len(got) - len(want) + 1) if near(got[i:i + len(want)])), None)
            if i is not None: got = got[i:i + len(want)]
        ok = len(got) == len(want) and all(gp == wp and abs(gn - wn) <= 1 for (gp, gn), (wp, wn) in zip(got, want))
        out[k] = (ok, S.text(got), S.text(want))
    return out
