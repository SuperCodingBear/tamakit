"""Angel Tamagotchi: characters, evolution and settings (docs/ANGEL_MAP.md). The kit ships no dump.

Pictures are drawn by running Angel's own code on the kit's CPU interpreter (cpu6200), so what the kit shows is what
the game draws: a pose number goes through the selection chain at 0x1CC4 (base picture, pages 0x11-0x14) and 0x1BBD
(second layer, pages 0x17-0x19) to a picture record, the record's words leave a compressed stream in RAM from 0x278,
the game adds two LBPX 0xBB words, and the decoder at 0x0A88 unpacks 64 nibbles (a 16 x 16 picture). The screen shows
base XOR layer. Redrawing a pose writes a new base record (target XOR the pose's layer) in place of the old one, in the
words that belong to that record only; poses sharing the record change with it, and the app lists them.

Evolution: branch (RAM 0x050) -> head 0x0E67 + branch (a JP) -> rules from 0x0E46: 4 nibbles each, (care mistakes
0x042 at least, 0x047 at least) -> (next branch, next character). Confirmed by patch tests (docs/ANGEL_MAP.md).
Settings: character -> jump table 0x0C00 -> a 20-nibble record copied to RAM 0x230 (P1 field order)."""
from .cpu6200 import Cpu
from . import otherpets as OP, bases

ANGEL_SHA = 'ca00d3bfcf854cd6'
POSES = range(0x94)
BASE, LAYER = 0x1CC4, 0x1BBD
# slot -> (label, {state: poses}): the poses each character drew in the emulator, by state (RAM 0x05E), when made
# by setting 0x05D after the hatch and taken through every menu entry and a night. States: 1 idle, 2 eating (food on
# screen), 3 asleep (night), 5/8 during the game, 6 and 7 after menu entries 6 and 5. Poses not seen are listed apart.
# Names: mimitchi.com's Angelgotchi table, matched to the slots twice over: each named character's sleep hours equal its
# record's wake and bed hours, and its growth notes equal the decoded rule paths (27 Dec 2026). 12 and 14 share the
# records of 5 and 13 and stay numbered (not confirmed).
CHARACTERS = [
    (1, 'Egg', {1: (0x10, 0x13), 3: (0x12, 0x15)}),
    (2, 'Maruten (baby)', {1: (0x1A, 0x1D), 2: (0x1A, 0x1E), 3: (0x21, 0x22), 5: (0x1A, 0x1D), 6: (0x1B,), 7: (0x1A, 0x20), 8: (0x1B, 0x1C)}),
    (3, 'Kodoten', {1: (0x23, 0x24, 0x26), 2: (0x24, 0x25), 3: (0x2A, 0x2B), 5: (0x23, 0x24), 6: (0x26,), 7: (0x24, 0x27), 8: (0x26, 0x28)}),
    (4, 'Takoten', {1: (0x2D, 0x2E, 0x30), 2: (0x2D, 0x2F), 3: (0x31, 0x32), 5: (0x2D, 0x2E), 6: (0x33,), 7: (0x2F, 0x34), 8: (0x30, 0x33)}),
    (5, 'Futagotenshi', {1: (0x37, 0x38, 0x3A), 2: (0x3A, 0x3B), 3: (0x3D, 0x3E), 5: (0x38,), 6: (0x3A,), 7: (0x40,), 8: (0x3F,)}),
    (6, 'Kuriten', {1: (0x41, 0x44, 0x4C), 2: (0x41, 0x45), 3: (0x49, 0x4A), 5: (0x41, 0x42), 6: (0x44,), 7: (0x42, 0x4C), 8: (0x44, 0x4B)}),
    (7, 'Ginjirotenshi', {1: (0x51, 0x54, 0x5E, 0x5F), 2: (0x52, 0x55), 3: (0x5A, 0x5B), 5: (0x51, 0x52), 6: (0x53,), 7: (0x52, 0x5E), 8: (0x54, 0x56)}),
    (8, 'Pukuten', {1: (0x60, 0x61, 0x63), 2: (0x62, 0x63), 3: (0x66, 0x67), 5: (0x60, 0x62), 6: (0x61,), 7: (0x60, 0x64), 8: (0x61, 0x65)}),
    (9, 'Taraten', {1: (0x6E, 0x6F, 0x71), 2: (0x6F, 0x72), 3: (0x74, 0x75), 5: (0x6E, 0x6F), 6: (0x70,), 7: (0x6E, 0x72), 8: (0x70, 0x73)}),
    (10, 'Oyajitenshi', {1: (0x78, 0x7A, 0x7B), 2: (0x78, 0x7B), 3: (0x7C, 0x7D), 5: (0x78, 0x7A), 6: (0x7A,), 7: (0x78, 0x7B), 8: (0x7A, 0x7B)}),
    (11, 'Otonoten', {1: (0x7F, 0x81, 0x82), 2: (0x7F, 0x84), 3: (0x82, 0x83), 5: (0x7F, 0x81), 6: (0x85,), 7: (0x81, 0x84), 8: (0x81, 0x85)}),
    (12, 'Character 12', {1: (0x8A, 0x8D, 0x8F), 2: (0x90, 0x92), 3: (0x8D, 0x8E), 5: (0x8A, 0x8F), 6: (0x91,), 7: (0x8B, 0x8F), 8: (0x8C, 0x8F)}),
    (13, 'Sabotenshi', {1: (0x00, 0x03, 0x06, 0x07), 2: (0x06, 0x07), 3: (0x06, 0x07), 5: (0x06, 0x07), 6: (0x06, 0x07), 7: (0x06, 0x07), 8: (0x06, 0x07)}),
    (14, 'Character 14', {1: (0x10, 0x13), 2: (0x14, 0x18), 3: (0x12, 0x15), 5: (0x10, 0x13), 6: (0x17,), 7: (0x11, 0x13), 8: (0x15, 0x18)}),
]
STATE_NAMES = {1: 'idle', 2: 'eating', 3: 'asleep', 5: 'game', 8: 'game', 6: 'menu 6', 7: 'menu 5'}
EVO_HEAD, EVO_LO, EVO_HI = 0x0E67, 0x0E46, 0x0E61      # rule runs live in 0x0E46-0x0E61 (0x0E62 is code)
MAX_RULES = 4                                         # copied to RAM 0x090-0x09F before the scan
SET_TABLE, SET_SLOTS = 0x0C00, 15
KEY, TITLE, BOOT = 'angel', 'Angel Tamagotchi', None      # as the mapped pets name themselves (tamakit/petcare.py); the P1 start-up
SET_FIELDS = [('wake_hour', 0, 2), ('bed_hour', 2, 2), ('hunger_interval_min', 4, 2), ('happy_interval_min', 6, 2),
              ('evolution_or_lifespan_min', 16, 3)]   # the fields checked against play; the rest are shown raw


class AngelError(Exception):
    pass


def is_angel(data):
    return OP.identify(data).get('sha256', '')[:16] == ANGEL_SHA


# ---------------------------------------------------------------------------------------------------- pictures
def _select(W, entry, pose):
    """run the selection chain and the record; -> (cpu, table entry address, record start)"""
    c = Cpu(W); seen = []
    c.sp = 0xF0; sentinel = 0x0FFE | (entry & 0x1000)
    c.m[0xEF], c.m[0xEE], c.m[0xED] = 0xF, 0xF, 0xE; c.sp = 0xED
    c.pc, c.np, c.a, c.b, c.x = entry, entry >> 8, pose & 0xF, pose >> 4, 0x278
    ent = rec = None; after = None
    for _ in range(5000):
        if c.pc == sentinel: break
        if after == 'jpba': ent = c.pc; after = 'entry'
        elif after == 'entry': rec = c.pc; after = 'done'
        if after is None and c.W[c.pc] == 0xFE8: after = 'jpba'      # the selection chain's JPBA lands on the table entry
        c.step()
    else: raise AngelError(f'pose {pose:02X}: the selection did not return')
    if ent is not None and W[ent] >> 8 != 0: rec = None              # a RETD entry: no picture record
    if ent is not None and W[ent] >> 8 != 0: rec = None              # RETD entry: no picture record
    return c, ent, rec


def _decode_after(c):
    x = c.x
    for _ in range(2): c.m[x] = 0xB; c.m[(x & 0xF00) | ((x + 1) & 0xFF)] = 0xB; x = (x & 0xF00) | ((x + 2) & 0xFF)
    c.x = x; c.sp = 0xF0; c.call(0x0A88, a=2)
    return c.m[0x2C0:0x300]


def layer(W, pose, which):
    """(64 nibbles, table entry, record start) of the base ('base') or second layer ('layer') of a pose"""
    c, ent, rec = _select(W, BASE if which == 'base' else LAYER, pose)
    return _decode_after(c), ent, rec


def rows(n): return [''.join('#' if n[(y // 4) * 16 + x] >> (y % 4) & 1 else '.' for x in range(16)) for y in range(16)]


def nibbles(rws):
    if len(rws) != 16 or any(len(r) != 16 for r in rws): raise AngelError('a pose is 16 x 16 dots')
    n = [0] * 64
    for y, r in enumerate(rws):
        for x, ch in enumerate(r):
            if ch == '#': n[(y // 4) * 16 + x] |= 1 << (y % 4)
    return n


def _record_words(W, start):
    """the words a picture record runs through (following PSET + JP tails), in order"""
    out = []; a = start; np = None
    for _ in range(200):
        w = W[a]; out.append(a); k = w >> 8
        if (w & 0xFE0) == 0xE40: np = w & 0x1F; a += 1; continue
        if k == 0: a = ((np if np is not None else a >> 8) << 8) | (w & 0xFF); np = None; continue
        if k == 1: return out
        a += 1
    raise AngelError(f'picture record {start:04X} does not end')


def survey(W):
    """everything the app shows: poses (composed rows, base record, who shares it, room), characters, evolution, settings"""
    poses = []; recs = {}
    for p in POSES:
        b, be, br = layer(W, p, 'base'); l, le, lr = layer(W, p, 'layer')
        poses.append(dict(pose=p, rows=rows([x ^ y for x, y in zip(b, l)]), base_entry=be, base_record=br, layer_record=lr))
        for r in (br, lr):
            if r is not None and r not in recs: recs[r] = _record_words(W, r)
    owners = {}
    for r, ws in recs.items():
        for a in ws: owners.setdefault(a, set()).add(r)
    for p in poses:
        r = p['base_record']
        if r is None: p.update(shared_with=[], room=0); continue
        own = 0
        for a in recs[r]:
            if owners[a] == {r} and a == r + own: own += 1
            else: break
        p['room'] = own
        p['shared_with'] = [q['pose'] for q in poses if q['base_record'] == r and q['pose'] != p['pose']]
    chars = []; seen = set()
    for slot, name, states in CHARACTERS:
        ps = sorted({p for v in states.values() for p in v}); seen |= set(ps)
        chars.append(dict(slot=slot, name=name, poses=ps, states={str(k): v for k, v in states.items()},
                          labels={p: ', '.join(STATE_NAMES.get(k, f'state {k}') for k, v in sorted(states.items()) if p in v) for p in ps}))
    chars.append(dict(slot=None, name='Poses not seen in these runs (scenes, and states the runs did not reach)', poses=[p for p in POSES if p not in seen], states={}, labels={}))
    return dict(poses=poses, characters=chars, evolution=evolution(W), settings=settings(W))


def encode_stream(t, even=False):
    """shortest stream for 64 nibbles with every decoder code: literal (0-6, 7 n), zeros (8-A, B n, B 8|h m), and
    back-references C/E (short), D/F (short and long; E/F copy backwards). even=True: an even number of nibbles
    (whole words). Checked by decoding with the game's code."""
    n = len(t); INF = 10 ** 9; best = [[INF, INF] for _ in range(n + 1)]; how = [[None, None] for _ in range(n + 1)]; best[n][0] = 0
    for i in range(n - 1, -1, -1):
        def offer(L, cost, code):
            for par in (0, 1):
                c = best[i + L][par ^ (cost & 1)] + cost
                if c < best[i][par]: best[i][par] = c; how[i][par] = (L, code, par ^ (cost & 1))
        for L in range(1, min(23, n - i) + 1): offer(L, 1 + L if L <= 7 else 2 + L, ('lit',))
        if t[i] == 0:
            z = 0
            while i + z < n and t[i + z] == 0: z += 1
            for L in range(1, min(z, 64) + 1): offer(L, 1 if 2 <= L <= 4 else 2 if 5 <= L <= 12 else 3, ('zero',))
        for dist in range(1, min(i, 64) + 1):
            for rev in (0, 1):
                L = 0
                while i + L < n and L < 34:
                    s = i - dist + L if not rev else i - dist - L
                    if s < 0 or t[s] != t[i + L]: break
                    L += 1
                for k in range(3, L + 1):
                    if dist <= 2 and k <= 10: offer(k, 2, ('C', dist, rev))
                    elif dist <= 8 and k <= 18: offer(k, 3, ('D', dist, rev))
                    else: offer(k, 4, ('DL', dist, rev))
    par = 0 if (even or best[0][0] <= best[0][1]) else 1
    if best[0][par] >= INF: return None
    out = []; i = 0
    while i < n:
        L, code, nxt = how[i][par]; k = code[0]; par = nxt
        if k == 'lit': out += ([L - 1] if L <= 7 else [7, L - 8]) + list(t[i:i + L])
        elif k == 'zero':
            out += [6 + L] if 2 <= L <= 4 else [0xB, L - 5] if 5 <= L <= 12 else [0xB, 8 | ((L - 1) >> 4), (L - 1) & 0xF]
        elif k == 'C': out += [0xC | code[2] << 1, (code[1] - 1) << 3 | (L - 3)]
        elif k == 'D': out += [0xD | code[2] << 1, code[1] - 1, L - 3]
        else:
            off = code[1] - 1; ln = L - 3
            out += [0xD | code[2] << 1, 8 | ((off >> 4) & 3) << 1 | (off >> 3 & 1), (off & 7) << 1 | (ln >> 4 & 1), ln & 0xF]
        i += L
    return out


def record_words(stream):
    s = list(stream) + ([0] if len(stream) % 2 else [])
    ws = [0x900 | s[k] | s[k + 1] << 4 for k in range(0, len(s), 2)]
    ws[-1] = 0x100 | (ws[-1] & 0xFF); return ws


def redraw(W, sv, pose, target_rows):
    """-> (new words, log, also_changed poses). The new base = target XOR this pose's layer, written over the base
    record's own words; refused, with the numbers, when it does not fit."""
    P = sv['poses'][pose]
    if P['base_record'] is None: raise AngelError(f'pose {pose:02X} has no picture of its own to redraw')
    lay, _, _ = layer(W, pose, 'layer')
    want = [a ^ b for a, b in zip(nibbles(target_rows), lay)]
    r = P['base_record']; tgt = nibbles(target_rows)
    def attempt(ws):
        W2 = list(W)
        for k, w in enumerate(ws): W2[r + k] = w
        got, _, _ = layer(W2, pose, 'base')
        return W2 if [a ^ b for a, b in zip(got, lay)] == tgt else None
    s = encode_stream(want); ws = record_words(s); W2 = attempt(ws) if len(ws) <= P['room'] else None
    need = len(ws)
    if W2 is None:                                     # a new start, then a jump into the plain-data end of any record
        own = set(range(r, r + P['room'])); found = []
        for t, tail in _tails(W, sv):
            if t in own: continue
            for y in range(1, 64):
                got = decode_from(tail, 0, want[:y])
                if got == want: found.append((y, t)); break
        found.sort(key=lambda yt: -yt[0])
        tried = 0
        for y, t in found:
            pre = encode_stream(want[:y], even=True)
            if pre is None: continue
            cand = [0x900 | pre[j] | pre[j + 1] << 4 for j in range(0, len(pre), 2)] + [0xE40 | (t >> 8), t & 0xFF]
            need = min(need, len(cand))
            if len(cand) > P['room']: continue
            W2 = attempt(cand); tried += 1
            if W2 is not None: ws = cand; break
            if tried > 8: break
    if W2 is None:                                     # repack the run of plain records around it in its page
        W2 = _repack(W, sv, r, record_words(encode_stream(want)), pose, tgt, lay)
        if W2 is not None:
            log = [f'word {a:04X} byte {2 * a:04X}: {W[a]:03X} -> {W2[a]:03X}  pose {pose:02X} picture (page repacked)' for a in range(len(W)) if W[a] != W2[a]]
            return W2, log, P['shared_with']
    if W2 is None:
        raise AngelError(f'pose {pose:02X}: the new picture needs {need} words and its record has {P["room"]} of its own. '
                         'Fewer separate dots, more plain runs or repeats, or changes kept to the top part of the picture pack smaller.')
    log = [f'word {r + k:04X} byte {2 * (r + k):04X}: {W[r + k]:03X} -> {w:03X}  pose {pose:02X} picture' for k, w in enumerate(ws) if W[r + k] != w]
    return W2, log, P['shared_with']


def decode_from(stream, s=0, prefix=()):
    """Angel's decoder (0x0A88) on its RAM page as the game has it: the stream from 0x78 (followed by the game's two
    LBPX 0xBB words), the output from 0xC0. Resumed at stream offset s with the output so far = prefix (the earlier
    output nibbles); -> 64 nibbles, or None when it would write past the end of the page (into the game's timers)."""
    m = [0] * 256
    for k, v in enumerate(list(stream) + [0xB] * 4):
        if 0x78 + k < 0xC0: m[0x78 + k] = v & 0xF
    for k, v in enumerate(prefix): m[0xC0 + k] = v
    X = 0x78 + s; Y = 0xC0 + len(prefix)
    def rd():
        nonlocal X
        if X > 0xFF: raise IndexError
        v = m[X]; X += 1; return v
    def put(v):
        nonlocal Y
        if Y > 0xFF: raise IndexError
        m[Y] = v; Y += 1
    try:
        while Y <= 0xFF:
            c = rd()
            if not c & 8:
                n = c if c != 7 else 7 + rd()
                for _ in range(n + 1): put(rd())
            elif not c & 4:
                n = (c & 3) + 1
                if n == 4:
                    a = rd(); n = ((a & 3) << 4 | rd()) if a & 8 else a + 4
                for _ in range(n + 1):
                    put(0)
                    if Y > 0xFF: break
            else:
                a = rd()
                if not c & 1: off = a >> 3; L = (a & 7) + 2
                elif not a & 8: off = a; L = rd() + 2
                else:
                    b = rd(); n3 = rd(); off = (((a >> 1) & 3) << 4) | ((a & 1) << 3) | (b >> 1); L = ((b & 1) << 4 | n3) + 2
                src = (Y - off - 1) & 0xFF
                for _ in range(L + 1):
                    put(m[src]); src = (src + (-1 if c & 2 else 1)) & 0xFF
    except IndexError:
        return None
    return m[0xC0:0x100]


def _repack(W, sv, rec, new_words, pose, tgt, lay):
    """Lay the run of plain picture records around rec (same page, back to back, only LBPX/RETD, entered only from the
    page's table) out again: rec gets new_words; each other record keeps its words or takes the kit's encoding when
    shorter. Table entries are pointed at the new places. -> new words, or None when the run has no room. Every other
    pose must still draw exactly as before (checked)."""
    page = rec >> 8
    users = {}                                         # record -> table entries (in its page) that jump to it
    for p in sv['poses']:
        for which in ('base', 'layer'):
            r = p[f'{which}_record']
            if r is not None and r >> 8 == page:
                c, ent, _ = _select(W, BASE if which == 'base' else LAYER, p['pose'])
                users.setdefault(r, set()).add(ent)
    words = {r: _record_words(W, r) for r in users}
    plain = {r for r, ws in words.items() if ws == list(range(r, r + len(ws))) and all(W[a] >> 8 in (9, 1) for a in ws)}
    entered = set()
    for r, ws in words.items():
        for a in ws: entered.add(a)
    if rec not in plain: return None
    run = [rec]                                       # extend backwards and forwards over adjacent plain records
    while True:
        prev = [r for r in plain if r + len(words[r]) == run[0]]
        if not prev: break
        run.insert(0, prev[0])
    while True:
        last = run[-1]; nxt = last + len(words[last])
        if nxt in plain: run.append(nxt)
        else: break
    lo = run[0]; hi = run[-1] + len(words[run[-1]])
    pics = {}
    for p in sv['poses']:
        for which in ('base', 'layer'):
            r = p[f'{which}_record']
            if r in run and r not in pics: pics[r] = layer(W, p['pose'], which)[0]
    layout = []
    for r in run:
        if r == rec: ws = new_words
        else:
            mine = record_words(encode_stream(list(pics[r])))
            ws = [W[a] for a in words[r]] if len(words[r]) <= len(mine) else mine
        layout.append((r, ws))
    if sum(len(ws) for _, ws in layout) > hi - lo: return None
    W2 = list(W); a = lo; moved = {}
    for r, ws in layout:
        moved[r] = a
        for w in ws: W2[a] = w; a += 1
    for x in range(a, hi): W2[x] = 0xFFF
    for r in run:
        for ent in users[r]: W2[ent] = (W2[ent] & 0xF00) | (moved[r] & 0xFF)
    sv2 = survey(W2)                                  # every pose draws as before, except the redrawn one
    for p, q in zip(sv['poses'], sv2['poses']):
        if p['pose'] == pose: continue
        if p['rows'] != q['rows'] and p['base_record'] != rec: return None
    got, _, _ = layer(W2, pose, 'base')
    if [x ^ y for x, y in zip(got, lay)] != tgt: return None
    return W2


def _tails(W, sv):
    """(word address, stream) for every point in a picture record from which the rest is plain data (LBPX, RETD,
    PSET + JP): jumping there gives that stream whatever came before"""
    starts = {p['base_record'] for p in sv['poses']} | {p['layer_record'] for p in sv['poses']}
    out = {}
    for r in sorted(x for x in starts if x is not None):
        ws = _record_words(W, r)
        for i in range(len(ws)):
            if ws[i] in out: continue
            seq = ws[i:]; ok = True; stream = []
            for k, a in enumerate(seq):
                w = W[a]; kind = w >> 8
                if kind in (9, 1): stream += [w & 0xF, (w >> 4) & 0xF]
                elif (w & 0xFE0) == 0xE40 or (kind == 0 and k and (W[seq[k - 1]] & 0xFE0) == 0xE40): continue
                else: ok = False; break
            if ok and stream and (W[ws[i - 1]] & 0xFE0) != 0xE40 if i else ok and stream: out[ws[i]] = stream
    return sorted(out.items())


def _tail_points(W, pose, r):
    """(word index k in the record, output position y): places where the decoder starts a code at the start of word k
    of the original record, from the latest (most kept) to the earliest"""
    c, ent, rec = _select(W, BASE, pose)
    trace = []; c2 = Cpu(W); c2.x = 0x278; c2.sp = 0xF0; c2.c = 1 if (ent >> 8) in (0x12, 0x13, 0x14) else 0
    c2.m[0xEF], c2.m[0xEE], c2.m[0xED] = 0xF, 0xF, 0xE; c2.sp = 0xED; c2.pc = r; c2.np = r >> 8; sentinel = 0x0FFE | (r & 0x1000)
    for _ in range(400):
        if c2.pc == sentinel: break
        if r <= c2.pc < r + 64 and W[c2.pc] >> 8 in (9, 1): trace.append((c2.pc - r, c2.x - 0x278))
        c2.step()
    stream = c2.m[0x278:c2.x]
    starts = {}; X = 0; Y = 0                         # code starts while decoding this stream: stream offset -> output position
    def rd():
        nonlocal X
        v = stream[X] if X < len(stream) else 0xB; X += 1; return v
    while Y < 64 and X < len(stream):
        starts[X] = Y; cc = rd()
        if not cc & 8: n = cc if cc != 7 else 7 + rd(); X += n + 1; Y += n + 1
        elif not cc & 4:
            n = (cc & 3) + 1
            if n == 4:
                a = rd(); n = ((a & 3) << 4 | rd()) if a & 8 else a + 4
            Y += n + 1
        else:
            if not cc & 1: rd(); L = 0
            else:
                a = rd()
                if not a & 8: L = rd()
                else: b = rd(); L = ((b & 1) << 4 | rd()) - 0
            Y += (L + 2 + 1) if cc & 1 else 0
            if not cc & 1: Y += (stream[X - 1] & 7) + 3
    pts = [(k, starts[x]) for k, x in trace if x in starts and 0 < starts[x] < 64]
    return sorted(set(pts), key=lambda kv: -kv[0])


# ---------------------------------------------------------------------------------------------------- evolution
def _heads(W):
    hs = []; a = EVO_HEAD
    while W[a] >> 8 == 0 and len(hs) < 16: hs.append((W[a] & 0xFF) | (a & 0x1F00)); a += 1
    return hs


def evolution(W):
    out = []; first = {}
    for b, t in enumerate(_heads(W)):
        if t in first: out.append(dict(branch=b, same_as=first[t])); continue
        first[t] = b; bs = []; a = t
        while True:
            w = W[a]; bs.append(w & 0xFF)
            if w >> 8 == 1: break
            if w >> 8 != 9: raise AngelError(f'evolution rule run at {t:04X} has an unexpected word at {a:04X}')
            a += 1
        rules = [dict(min_care_mistakes=bs[j] & 15, min_0x047=bs[j] >> 4, next_branch=bs[j + 1] & 15, character=bs[j + 1] >> 4) for j in range(0, len(bs) - 1, 2)]
        out.append(dict(branch=b, rules=rules))
    return out


def evolution_problems(branches, W):
    probs = []; nb = len(_heads(W))
    if len(branches) != nb: probs.append(f'there are {nb} branches; keep them all (0-{nb - 1})')
    words = 0
    for b in branches:
        if 'same_as' in b: continue
        rs = b.get('rules', [])
        if not rs: probs.append(f'branch {b["branch"]} has no rules')
        if len(rs) > MAX_RULES: probs.append(f'branch {b["branch"]} has {len(rs)} rules; the game copies at most {MAX_RULES} into RAM')
        if rs and fingerprint((rs[-1]['min_care_mistakes'], rs[-1]['min_0x047'])) != 'df3f619804a92fdb4057192dc43dd748ea778adc52bc498ce80524c014b81119': probs.append(f'branch {b["branch"]}: its last rule needs 0 and 0, so every pet matches one')
        for k, r in enumerate(rs):
            if not 0 <= r['character'] < SET_SLOTS: probs.append(f'branch {b["branch"]} rule {k + 1}: character {r["character"]} does not exist (0-14)')
            if r['next_branch'] != 15 and not 0 <= r['next_branch'] < nb: probs.append(f'branch {b["branch"]} rule {k + 1}: branch {r["next_branch"]} does not exist (or 15 = final)')
            for f in ('min_care_mistakes', 'min_0x047'):
                if not 0 <= r[f] <= 15: probs.append(f'branch {b["branch"]} rule {k + 1}: {f} is 0-15')
        words += 2 * len(rs)
    room = EVO_HI - EVO_LO + 1
    if words > room: probs.append(f'the rules need {words} words; the table has {room}')
    return probs


def write_evolution(W, branches):
    probs = evolution_problems(branches, W)
    if probs: raise AngelError('; '.join(probs))
    W2 = list(W); log = []; a = EVO_LO; start = {}
    by = {b['branch']: b for b in branches}
    for b in sorted(by):
        if 'same_as' in by[b]: continue
        start[b] = a
        for k, r in enumerate(by[b]['rules']):
            last = k == len(by[b]['rules']) - 1
            for v, kind in ((r['min_care_mistakes'] | r['min_0x047'] << 4, 9), (r['next_branch'] | r['character'] << 4, 1 if last else 9)):
                W2[a] = kind << 8 | v; a += 1
    for b in sorted(by):
        t = start[b] if 'same_as' not in by[b] else start[by[b]['same_as']]
        W2[EVO_HEAD + b] = t & 0xFF
    for x in range(a, EVO_HI + 1): W2[x] = 0xFFF
    for x in range(len(W)):
        if W2[x] != W[x]: log.append(f'word {x:04X} byte {2 * x:04X}: {W[x]:03X} -> {W2[x]:03X}  evolution table')
    if evolution(W2) != [dict(b) for b in sorted(branches, key=lambda b: b['branch'])]:
        raise AngelError('the evolution table did not read back as written')
    return W2, log


# ---------------------------------------------------------------------------------------------------- settings
def _set_record(W, slot, table=SET_TABLE): return table + (W[table + slot] & 0xFF)


def settings(W, table=SET_TABLE, slots=SET_SLOTS):
    """[{slot, record, shared_with, raw, fields...}]; table / slots: another pet with this layout (the Morino)"""
    out = []; first = {}
    for s in range(slots):
        r = _set_record(W, s, table); nib = []
        for k in range(10): v = W[r + k] & 0xFF; nib += [v & 15, v >> 4]
        f = {nm: sum(nib[o + k] << 4 * k for k in range(n)) for nm, o, n in SET_FIELDS}
        out.append(dict(slot=s, record=r, shared_with=[], raw=''.join(f'{v:X}' for v in nib), **f))
        first.setdefault(r, []).append(s)
    for x in out: x['shared_with'] = [s for s in first[x['record']] if s != x['slot']]
    return out


def write_settings(W, slot, values, table=SET_TABLE):
    r = _set_record(W, slot, table); nib = []
    for k in range(10): v = W[r + k] & 0xFF; nib += [v & 15, v >> 4]
    for nm, o, n in SET_FIELDS:
        if nm not in values: continue
        v = int(values[nm])
        if not 0 <= v < 16 ** n: raise AngelError(f'{nm} = {v} does not fit ({16 ** n - 1} at most)')
        if nm in ('wake_hour', 'bed_hour') and not 0 <= v <= 23 and v != 0xFF: raise AngelError(f'{nm} is an hour 0-23')
        for k in range(n): nib[o + k] = v >> 4 * k & 0xF
    W2 = list(W); log = []
    for k in range(10):
        w = (W[r + k] & 0xF00) | nib[2 * k] | nib[2 * k + 1] << 4
        if w != W2[r + k]: log.append(f'word {r + k:04X} byte {2 * (r + k):04X}: {W[r + k]:03X} -> {w:03X}  settings of character {slot}'); W2[r + k] = w
    return W2, log


# ---------------------------------------------------------------------------------------------------- text
# Labels are LBPX words holding glyph numbers (>= 0x60 draws nothing); glyph n is drawn from 0x1D00 + 8n (columns of
# 8 dots, bit 0 at the top) up to its RETD, by the routine at 0x1FD3. Found by touring every menu in the emulator and
# logging the glyphs drawn (docs/ANGEL_MAP.md); the cells are the words each label's string uses.
TEXT_LABELS = [
    ('Status: age', [0x0860, 0x0866, 0x0867, 0x086D]),
    ('Status: happy', list(range(0x0875, 0x087D))),
    ('Status: hunger', [0x0898, 0x0899, 0x089A, 0x089B]),
    ('Status: effort', [0x089E, 0x089F, 0x08A0, 0x08A1]),
    ('Food menu', list(range(0x072D, 0x0735))),
    ('Lights menu', list(range(0x09D6, 0x09DE))),
]
GLYPHS = range(0x60)
BLANK = 0xFF


def glyph_addr(n): return 0x1D00 + 8 * n


def glyph_words(W, n, *, read_shared=False):
    a = glyph_addr(n); out = []
    while len(out) < 32:
        # Packed exports may jump once to another glyph's identical tail.
        # Only follow for inspection. Writes must never alter a shared tail.
        if read_shared and 0x1D00 <= a < 0x1F00 and W[a] >> 8 != 9:
            j = a + int(W[a] in (0xE5D, 0xE5E))
            if W[j] < 0x100:
                page = W[a] & 31 if j != a else a >> 8
                a = (page << 8) | W[j]
                read_shared = False
        out.append(a); 
        if W[a] >> 8 == 1: return out
        if W[a] >> 8 != 9: raise AngelError(f'glyph {n:02X}: word {a:04X} is not part of a picture')
        a += 1
    raise AngelError(f'glyph {n:02X} has no end')


def _spec(spec):
    import sys
    return spec if spec is not None else sys.modules[__name__]


def text(W, spec=None):
    S = _spec(spec)
    glyphs = []
    for n in GLYPHS:
        try: ws = glyph_words(W, n, read_shared=True)
        except AngelError: continue                    # past the last glyph (0x1FD0 is the drawing routine)
        if len(ws) < 2 and n >= 0x50: continue         # single RETD words at the end of page 0x1F: a table, not glyphs
        glyphs.append(dict(glyph=n, cols=[W[a] & 0xFF for a in ws], words=ws))
    for g in glyphs:                                   # glyphs whose columns overlap another's
        s = set(g['words']); g['overlaps'] = [h['glyph'] for h in glyphs if h['glyph'] != g['glyph'] and s & set(h['words'])]
    labels = []
    for name, cells in S.TEXT_LABELS:
        cs = [dict(word=a, glyph=W[a] & 0xFF) for a in cells if W[a] >> 8 in (9, 1)]
        labels.append(dict(name=name, cells=cs))
    for g in glyphs:
        g['used_by'] = [l['name'] for l in labels if any(c['glyph'] == g['glyph'] for c in l['cells'])]
        del g['words']
    return dict(glyphs=glyphs, labels=labels)


def write_text(W, cells=None, glyphs=None, spec=None):
    """cells {word address: glyph number or 0xFF}; glyphs {glyph: [column bytes]} (same width as the original)"""
    S = _spec(spec)
    W2 = list(W); log = []; known = {a for _, cs in S.TEXT_LABELS for a in cs}
    for a, g in (cells or {}).items():
        a, g = int(a), int(g)
        if a not in known: raise AngelError(f'word {a:04X} is not a label cell')
        if not (g in {x['glyph'] for x in text(W, spec)['glyphs']} or g == BLANK): raise AngelError(f'glyph {g:02X} does not exist (FF is blank)')
        w = (W2[a] & 0xF00) | g
        if w != W2[a]: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  label cell -> glyph {g:02X}'); W2[a] = w
    for n, cols in (glyphs or {}).items():
        n = int(n); ws = glyph_words(W, n)
        if len(cols) != len(ws): raise AngelError(f'glyph {n:02X} is {len(ws)} columns wide; the drawing has {len(cols)}')
        for a, c in zip(ws, cols):
            if not 0 <= int(c) <= 0xFF: raise AngelError(f'glyph {n:02X}: a column is 8 dots')
            w = (W2[a] & 0xF00) | int(c)
            if w != W2[a]: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  glyph {n:02X}'); W2[a] = w
    return W2, log


# Typed words (tamakit/pettext.py): each label split into the words it shows. Glyphs drawn by the game's code outside
# these labels (clock, hearts, game, cursor, digits: seen in text_tour) are never redrawn. Spares: 0x2E and 0x2F were
# never drawn by 0x1FD3 in 160,000 s of random play plus the menu tour, and their words never ran in a 30,000 s
# coverage run: very likely unused (27 Dec 2026).
WORDS = [('Status: age unit', [0x0866]), ('Status: happy', list(range(0x0875, 0x087D))), ('Status: hunger', [0x0898, 0x0899, 0x089A, 0x089B]),
         ('Status: effort', [0x089E, 0x089F, 0x08A0, 0x08A1]), ('Food: meal', list(range(0x072D, 0x0731))), ('Food: snack', list(range(0x0731, 0x0735))),
         ('Lights: on', list(range(0x09D6, 0x09DA))), ('Lights: off', list(range(0x09DA, 0x09DE)))]
CODE_GLYPHS = {0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x1C, 0x1D,
               0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x27, 0x30, 0x31, 0x3A, 0x3B, 0x3C, 0x3D, 0x48}
SPARES = [0x2E, 0x2F]
ENGLISH = {'Status: age unit': 'YR', 'Status: happy': 'HAPPY', 'Status: hunger': 'HUNGRY', 'Status: effort': 'EFFORT',
           'Food: meal': 'MEAL', 'Food: snack': 'SNACK', 'Lights: on': 'ON', 'Lights: off': 'OFF'}


def text_words(W, spec=None):
    """[dict(name, cells=[(address, glyph)], widths)] for typing"""
    S = _spec(spec)
    return [dict(name=n, cells=[(a, W[a] & 0xFF) for a in cs], widths=[8] * len(cs), align=getattr(S, 'ALIGN', 'centre')) for n, cs in S.WORDS]


def translate(W, texts, spec=None):
    """words typed per label ({name: word}) -> (cells, glyphs, notes) for write_text, in the kit's own font"""
    from . import pettext as PT
    S = _spec(spec)
    words = text_words(W, spec); known = {w['name'] for w in words}
    for n in texts:
        if n not in known: raise AngelError(f'no label "{n}"')
    G = {g['glyph']: g['cols'] for g in text(W, spec)['glyphs']}
    uses = {}
    for _, cs in S.TEXT_LABELS:
        for a in cs: uses.setdefault(W[a] & 0xFF, set()).add(a)
    for g in S.CODE_GLYPHS: uses.setdefault(g, set()).add(-1)
    try: return PT.plan(words, texts, lambda g: G.get(g, []), uses, S.SPARES)
    except PT.TextError as e: raise AngelError(str(e))


def _tour_presses():
    pr = []; t = 4300.0
    for k in range(1, 9):
        for i in range(k): pr.append(f'{t:.1f}:L'); t += 0.8
        pr.append(f'{t:.1f}:M'); t += 3
        for j in range(4): pr.append(f'{t:.1f}:L'); t += 2.5
        pr.append(f'{t:.1f}:M'); t += 6; pr.append(f'{t:.1f}:R'); t += 2; pr.append(f'{t:.1f}:R'); t += 3
    return pr, t


def text_check(rom_path, names=None, spec=None):
    """{word label: seen} : each label's dots (as its cells and glyphs now draw them) found on a screen of the menu tour"""
    from . import emu
    S = _spec(spec)
    W = bases.words(open(rom_path, 'rb').read()); G = {g['glyph']: g['cols'] for g in text(W, spec)['glyphs']}
    if spec is not None: F = S.tour_frames(rom_path)
    else:
        pr, t = _tour_presses()
        F = emu.run(rom_path, int(t) + 5, pr, frames=True)['ram'][4300:]
    bands = set()
    for f in F:
        for y0 in (0, 8): bands.add(tuple(sum(1 << r for r in range(8) if f[(y0 + r) * 32 + x] == '#') for x in range(32)))
    out = {}
    for n, cs in S.WORDS:
        if names is not None and n not in names: continue
        cols = [c for a in cs for c in (G.get(W[a] & 0xFF, [0] * 8) if (W[a] & 0xFF) != BLANK else [0] * 8)]
        while cols and not cols[0]: cols.pop(0)
        while cols and not cols[-1]: cols.pop()
        out[n] = any(any(b[x:x + len(cols)] == tuple(cols) for x in range(33 - len(cols))) for b in bands) if cols else True
    return out


def text_tour(rom_path):
    """the glyphs drawn on each text screen in the emulator: (when, which menu entry, glyph numbers in order)"""
    from . import emu
    pr = []; t = 4300.0; marks = []
    for k in range(1, 9):
        for i in range(k): pr.append(f'{t:.1f}:L'); t += 0.8
        marks.append((t, k)); pr.append(f'{t:.1f}:M'); t += 3
        for j in range(4): pr.append(f'{t:.1f}:L'); t += 2.5
        pr.append(f'{t:.1f}:M'); t += 6; pr.append(f'{t:.1f}:R'); t += 2; pr.append(f'{t:.1f}:R'); t += 3
    r = emu.run(rom_path, int(t) + 5, pr, pclog=0x1FD3)
    seqs = []; cur = []; last = -9; first = 0
    for l in r['pclog']:
        tt = float(l.split()[1][2:]); d = dict(kv.split('=') for kv in l.split()[1:] if '=' in kv); v = int(d['B'] + d['A'], 16)
        if tt - last > 0.2 and cur: seqs.append((first, cur)); cur = []
        if not cur: first = tt
        cur.append(v); last = tt
    if cur: seqs.append((first, cur))
    return [(tt, max((m[1] for m in marks if m[0] <= tt), default=0), s) for tt, s in seqs]


# ---------------------------------------------------------------------------------------------------- clock secret
# One secret fits Angel's spare words: "if the pet would become character C during hour H (8-15), it becomes X
# instead". The evolve code at 0x0378-0x037A (LD X,#50; LD MX,A; LD X,#5D: store the next branch, point at the
# character) becomes DI; PSET 1C; JP F5. The hook, in two spare runs in bank 1 (0x1CF5-0x1CFF and 0x1FFB-0x1FFF, NOP7
# padding never run), stores the branch, compares B (the next character) with C and the clock hour's low nibble (RAM
# 0x014) with H, sets B = X on a match, points X at 0x05D and jumps back to 0x037B (LD MX,B). The game runs the evolve
# code with interrupts off (the store at 0x037B relies on it); the hook keeps them off (DI, harmless if already off) and
# leaves turning them on to the game: an interrupt in bank 1 code would run its handler in bank 1, and turning them on
# early let a pending one corrupt the store (both seen in the emulator).
# Hours 8-15 only: the room allows one nibble of the clock, and for 8-15 the low nibble alone is unambiguous (a
# sleeping pet does not evolve at night anyway). The branch stays the one the rule chose.
SECRET_ENTRY = 0x0378
SECRET_RUNS = ((0x1CF5, 11), (0x1FFB, 5))
SECRET_HOURS = range(8, 16)


def _secret_words(c, h, x, W):
    at = SECRET_ENTRY if clock_secret(W) is None else SECRET_RUNS[0][0]
    run1 = list(W[at:at+2])+[
            0xDD0 | c,             # 1CF7 CP B,#c
            0xE5F,                 # 1CF8 PSET 1F
            0x7FC,                 # 1CF9 JP NZ,FC -> 1FFC (no secret)
            0xB14,                 # 1CFA LD X,#14
            0xDE0 | (h & 0xF),     # 1CFB CP MX,#h
            0xE5F,                 # 1CFC PSET 1F
            0x7FC,                 # 1CFD JP NZ,FC
            0xE5F,                 # 1CFE PSET 1F
            0x0FB]                 # 1CFF JP FB -> 1FFB (the secret)
    run2 = [0xE10 | x,             # 1FFB LD B,#x
            W[SECRET_ENTRY+2] if at==SECRET_ENTRY else W[0x1FFC],
            0xE43,                 # 1FFD PSET 03
            0x07B,                 # 1FFE JP 7B -> 037B (LD MX,B)
            0xFFF]                 # 1FFF (spare)
    return [0xF57, 0xE5C, 0x0F5], run1, run2  # entry: DI; PSET 1C; JP F5


def clock_secret(W):
    """the secret if this ROM has one (dict(becomes=C, hour=H, instead=X)), else None"""
    if fingerprint((W[SECRET_ENTRY], W[SECRET_ENTRY + 1], W[SECRET_ENTRY + 2])) != '531162843d7ccb23e1436820b980e5a0f06ab0dbeb3e770a2d2b660c72a28f5c': return None
    return dict(becomes=W[0x1CF7] & 0xF, hour=W[0x1CFB] & 0xF, instead=W[0x1FFB] & 0xF)


def write_clock_secret(W, becomes, hour, instead):
    becomes, hour, instead = int(becomes), int(hour), int(instead)
    if not (0 <= becomes < SET_SLOTS and 0 <= instead < SET_SLOTS): raise AngelError('characters are 0-14')
    if hour not in SECRET_HOURS: raise AngelError('the secret hour is 8-15 (8:00 to 15:59): the room allows one nibble of the clock')
    if becomes == instead: raise AngelError('the secret character is the one it would become anyway')
    entry, r1, r2 = _secret_words(becomes, hour, instead, W)
    if clock_secret(W) is None:
        if fingerprint((W[SECRET_ENTRY], W[SECRET_ENTRY + 1], W[SECRET_ENTRY + 2])) != 'f079312a8e9eb44daab830e45f096f70cdf7be78d6b49cd1098c497ad3dd03f8': raise AngelError('the evolve code is not the original here: no room for the secret')
        for a, n in SECRET_RUNS:
            if any(W[a + k] != 0xFFF for k in range(n)): raise AngelError(f'the spare words at {a:04X} are in use')
    W2 = list(W); log = []
    for a, ws in ((SECRET_ENTRY, entry), (SECRET_RUNS[0][0], r1), (SECRET_RUNS[1][0], r2)):
        for k, w in enumerate(ws):
            if W2[a + k] != w: log.append(f'word {a + k:04X} byte {2 * (a + k):04X}: {W2[a + k]:03X} -> {w:03X}  clock secret'); W2[a + k] = w
    if clock_secret(W2) != dict(becomes=becomes, hour=hour, instead=instead): raise AngelError('the secret did not read back as written')
    return W2, log


# ---------------------------------------------------------------------------------------------------- sound
# The sequencer is the P1's (tamakit/petsound.py, docs/SOUND.md) on page 0x10: the timer interrupt fetches each entry by
# the JPBA at 0x1046 (CALL 46 at 0x1047), the play routine 0x00A3 stores the start offset (Y) at RAM 0x036-0x037 and the
# repeat count (A, B) at 0x058-0x059 (it plays only while 0x07B is not 0: sound on). The silence entry is 0x4C (a rest
# that jumps to itself). The jingles: every start offset the game used in 80,000 s of random play (logged at 0x00A9)
# plus two more set before a play call (0xC5, 0xD2). Which event plays each is not mapped yet, except the key click.
SOUND = dict(page=0x10, silence=0x4C, test_t=400, boot=None,
             play=lambda at: [(0x032, 0), (0x033, 0), (0x058, 0), (0x059, 0xF), (0x036, at & 0xF), (0x037, at >> 4)],
             jingles={0x4A: ('jingle 4A', 'started at 0x0214 and 0x0231'), 0x4F: ('jingle 4F', 'started at 0x03A2'),
                      0x71: ('key click', 'every key press'), 0x74: ('jingle 74', 'started at 0x0552 and 0x069F'),
                      0x7B: ('jingle 7B', 'started at 0x06F1'), 0x86: ('jingle 86', 'started at 0x0321, played 8 times'),
                      0x91: ('jingle 91', 'started at 0x035C'), 0xA2: ('jingle A2', 'started at 0x062B'),
                      0xA9: ('jingle A9', 'started at 0x0664'), 0xB6: ('jingle B6', 'started at 0x06CC'),
                      0xC5: ('jingle C5', 'started at 0x03D9 and 0x0B32'), 0xD2: ('jingle D2', 'started at 0x0345')})

from .sites import matches, fingerprint
