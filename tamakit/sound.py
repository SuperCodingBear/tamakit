# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Sound: the stock sequencer's data as editable jingles (docs/SOUND.md).

Engine (all 7 bases): PlaySound (CALZ BC, Y = start offset, plays until the sequence ends) and PlaySoundCount
(CALZ B7, R0 = repeats) set the pointer; the sequencer (SoundStep, from the 36.57 Hz timer interrupt) fetches the
next entry by JPBA into page 0E (PSET 0E; CALL 7C at 0x01B2 on P1, 0x018B on P2):
  LBPX dd ; RETD tt              a note: dd + 1 ticks (27.34 ms each), tone tt
  LBPX dd ; LBPX tt ; RETD pp    a note, then go on at pp; a counted play jumps while its repeats last, then ends
tone: low nibble bits 0-2 = pitch (buzzer BZFQ, 8 pitches), bit 3 = rest; high nibble = envelope bits (stock: 0).
Offset 0x7D is the silence entry (a sequence ends by jumping there). Stock jingles live in 0x0E7D-0x0EFC.
"""
import math, wave

TICK = 896 / 32768.0                          # seconds per sequencer tick (27.34 ms)
FREQ = [4096.0, 3276.8, 2730.7, 2340.6, 2048.0, 1638.4, 1365.3, 1170.3]     # BZFQ 0-7 (OSC1 32768 Hz)
NAMES = ['C8', 'G#7', 'F7', 'D7', 'C7', 'G#6', 'F6', 'D6']                  # nearest notes (within 25 cents)
SILENCE, AREA = 0x7D, (0x7D, 0xFC)
PAGE = 0x0E

# the stock jingles, by the offset the code points to (same on all 7 bases), and what plays them
STOCK = {0x94: 'key_click', 0x80: 'power_on', 0xA5: 'call', 0xAE: 'evolve', 0xBF: 'death_1', 0xC4: 'death_2',
         0xC9: 'death_3', 0xCE: 'death_4', 0xD6: 'game_start', 0x97: 'game_wait', 0xE5: 'game_score',
         0x83: 'game_win', 0x9E: 'game_lose', 0xF0: 'scold', 0xD1: 'hatch'}
EVENT_DOC = {'key_click': 'every key press', 'power_on': 'power-on and a new egg', 'call': 'attention, sleep and discipline calls (repeated)',
             'evolve': 'evolution (repeated)', 'death_1': 'dying, 1st beep', 'death_2': 'dying, 2nd', 'death_3': 'dying, 3rd',
             'death_4': 'dying, last', 'game_start': 'game opening (hearts screen)', 'game_wait': 'game: waiting for a key',
             'game_score': 'game score screen', 'game_win': 'game: round won', 'game_lose': 'game: round lost',
             'scold': 'discipline (scolding)', 'hatch': 'the egg hatches (repeated)'}


class SoundError(Exception):
    pass


def note_name(p): return '-' if p is None else NAMES[p]


def loop_point(text):
    """the note a repeated jingle goes back to: the one after '|' (0 = the start)"""
    before = text.split('|')[0] if '|' in text else ''
    return len(parse(before)) if before.strip() else 0


def parse(text):
    """'C7:4 F7:3 -:2 G#7' -> [(pitch 0-7 or None, ticks)]. A note: one of C8 G#7 F7 D7 C7 G#6 F6 D6 (or Ab7 / Ab6),
    a pitch number p0-p7, or - for a rest; ':n' = n ticks of 27 ms (default 4), 1-256 (longer notes are split).
    '|' marks where a repeated jingle starts again (default: its first note)"""
    alias = {'AB7': 'G#7', 'AB6': 'G#6'}
    out = []
    for tok in text.replace(',', ' ').replace('|', ' ').split():
        name, _, n = tok.partition(':')
        name = alias.get(name.upper(), name.upper())
        if name in ('-', 'REST', 'R'): p = None
        elif name in NAMES: p = NAMES.index(name)
        elif len(name) == 2 and name[0] == 'P' and name[1] in '01234567': p = int(name[1])
        else: raise SoundError(f'{tok!r}: notes are {" ".join(NAMES)}, p0-p7 or - (rest)')
        try: n = int(n) if n else 4
        except ValueError: raise SoundError(f'{tok!r}: the length after ":" is a number of ticks') from None
        if n < 1: raise SoundError(f'{tok!r}: at least 1 tick')
        while n > 256: out.append((p, 256)); n -= 256
        out.append((p, n))
    if not out: raise SoundError('a jingle needs at least one note')
    return out


def text(notes): return ' '.join(f'{note_name(p)}:{n}' for p, n in notes)


def encode(notes, at, end='stop', loop=0):
    """words of a jingle placed at page offset `at`; end: 'stop' (then silence) or 'loop' (back to its start, for
    counted plays: it repeats as many times as the caller asks, then stops)"""
    words = []
    for i, (p, n) in enumerate(notes):
        tone = 8 if p is None else p
        words.append(0x900 | (n - 1))
        if i < len(notes) - 1: words.append(0x100 | tone)
        else: words += [0x900 | tone, 0x100 | (SILENCE if end == 'stop' else at + 2 * loop)]
    return words


def size(notes): return 2 * len(notes) + 1


def expected(notes, loop=0, end='stop', repeat=0xF0):
    """what the sequencer plays for a jingle (repeat as PlaySound F0 / PlaySoundCount R0): the encoding run through
    decode(). Note the engine's rule: when a counted play's repeats are used up, the final note is skipped"""
    W = [0] * 0x1000; at = 0x00
    for i, w in enumerate(encode(notes, at, end, loop)): W[0x0E00 + at + i] = w
    W[0x0E00 + SILENCE:0x0E00 + SILENCE + 3] = [0x9FF, 0x908, 0x100 | SILENCE]
    return decode(W, at, repeat)


def decode(W, start, repeat=0xF0, page=PAGE, maxn=400, once=True):
    """[(pitch or None, ticks)] the sequencer plays from `start` (repeat: R0:R1 as PlaySound / PlaySoundCount set);
    a jingle that loops forever is followed once round (once) or up to maxn notes"""
    ptr, cnt, out, seen = start, repeat, [], set()
    while len(out) < maxn:
        a = page << 8 | ptr; ws = []
        while True:
            w = W[a + len(ws)]; ws.append(w)
            if w & 0xF00 == 0x100: break
            if w & 0xF00 != 0x900 or len(ws) > 3: raise SoundError(f'0x{a:04X}: not a sound entry')
        dur, tone = ws[0] & 0xFF, ws[1] & 0xFF
        if ptr == SILENCE: break
        if len(ws) == 2: ptr = (ptr + 2) & 0xFF
        elif len(ws) == 3:
            j = ws[2] & 0xFF
            if cnt >> 4 != 0xF:
                cnt -= 1
                if cnt < 0: break                              # repeats used up: this last note is not played
            ptr = j
        else: raise SoundError(f'0x{a:04X}: {len(ws)}-word entry')
        out.append((None if tone & 8 else tone & 7, dur + 1))
        key = (ptr, cnt if cnt >> 4 != 0xF else -1)
        if key in seen and once: break                          # loops forever: one round is enough (once)
        seen.add(key)
    return out


def sites(W):
    """{event: [(LD Y address, kind 'play' / 'count' / 'beep')]} on this base"""
    out = {}
    for a in range(1, 0x1000):
        w = W[a]
        if w & 0xF00 != 0x500 or (w & 0xFF) not in (0xB7, 0xBC): continue
        for b in range(a - 1, max(a - 6, 0), -1):
            if W[b] & 0xF00 == 0x800:
                y = W[b] & 0xFF
                if y in STOCK: out.setdefault(STOCK[y], []).append((b, 'count' if w & 0xFF == 0xB7 else 'play'))
                break
    bb = next((a for a in range(0x00B7, 0x00C0) if W[a] == 0x894), None)      # Beep: LD Y 94 before PlaySound
    if bb is not None: out.setdefault('key_click', []).append((bb, 'beep'))
    return out


def repeats(W):
    """{event: R0} for the counted plays (LDI A, n before the LD Y / CALZ B7)"""
    out = {}
    for ev, ss in sites(W).items():
        for a, k in ss:
            if k != 'count': continue
            r = next((W[b] & 0xF for b in range(a - 1, max(a - 4, 0), -1) if W[b] & 0xFF0 == 0xE00), None)
            if r is not None: out[ev] = r
    return out


def fetch_site(W):
    hits = [a for a in range(0x1000) if W[a] == 0xE40 | PAGE and W[a + 1] == 0x47C]
    if len(hits) != 1: raise SoundError(f'the sequencer\'s fetch (PSET 0E; CALL 7C) found {len(hits)} times, expected once')
    return hits[0]


def wav(notes, path, rate=22050, repeat=1):
    """a square-wave preview of the buzzer; returns the length in seconds"""
    fr = bytearray()
    for _ in range(repeat):
        for p, n in notes:
            k = int(round(n * TICK * rate))
            if p is None: fr += b'\x80' * k
            else: fr += bytes(0xB8 if (i * FREQ[p] / rate) % 1.0 < 0.5 else 0x48 for i in range(k))
    fr += b'\x80' * int(0.15 * rate)
    with wave.open(path, 'wb') as w: w.setnchannels(1); w.setsampwidth(1); w.setframerate(rate); w.writeframes(bytes(fr))
    return len(fr) / rate


def heard(log, t0, t1):
    """the buzzer as the emulator played it between t0 and t1 (s): [(pitch or None, ticks)], from its sound log
    (frequency writes 'F' in dHz; 'E' 1 when a note starts, 'E' 0 on every tick of silence)"""
    ev = sorted((int(t) / 1e6, k, int(v)) for t, k, v in log)
    freq, marks = None, []
    for t, k, v in ev:
        if k == 'F': freq = v / 10; continue
        if t0 <= t < t1: marks.append((t, None if not v or freq is None else min(range(8), key=lambda i: abs(FREQ[i] - freq))))
    out = []
    for i, (t, p) in enumerate(marks):
        nxt = marks[i + 1][0] if i + 1 < len(marks) else t + TICK
        n = max(1, round((nxt - t) / TICK))
        if out and out[-1][0] == p and p is None: out[-1][1] += n
        else: out.append([p, n])
    while out and out[0][0] is None: out.pop(0)
    while out and out[-1][0] is None: out.pop()
    return [tuple(x) for x in out]


def merge(notes):
    """joins neighbouring notes of the same pitch (the buzzer cannot tell them apart)"""
    out = []
    for p, n in notes:
        if out and out[-1][0] == p: out[-1][1] += n
        else: out.append([p, n])
    return [tuple(x) for x in out]
