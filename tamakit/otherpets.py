# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Other pets on the same CPU family (first step): look at a dump, find its pictures, redraw them, play the result.

What is confirmed and what is not (see docs/OTHER_PETS.md):
- These dumps are 8,192 twelve-bit words (16 KB) of E0C62xx code; the kit's emulator runs them.
- A *picture* here is a run of LBPX words (0x9xx: one 8-dot column each) ending in RETD (0x1xx), the same shape the
  P1/P2 use. That shape alone is a hypothesis: LBPX only stores a byte, so a run can be a data table (one found in
  Umino is executed as a data write and changes how the pet walks). A run counts as **on screen** only when its exact
  dots appear on a screen of the check run; that is the evidence it is a picture.
- An edit changes only the column bytes of LBPX words (opcode kept) and is checked by running the original and the
  edited ROM side by side: an edit counts as working only when its new picture appears on the edited screens. No memory map of these pets is assumed.
Nothing here builds modules (evolutions, games, secrets): those need each pet's map, which the kit does not have.
"""
import hashlib, json, os
from . import bases

# sha256 -> what the dump is. Identification is by contents and play; confidence says how sure.
KNOWN = {
    '9142d58924afe0e1': dict(id='UMINO', name='Tamagotchi Umino (ocean)', confidence='confirmed: opens on an ocean scene; earlier label work'),
    'd90e8e2081e1fe44': dict(id='MOTHRA', name='Mothra Tamagotchi (very likely; filed as "ROM2")', confidence=
        'very likely: the opening shows two small figures beside a patterned egg that hatches a larva, and its meters include '
        '"justice" (seigi). Not Morino: Morino and Umino are sister releases, yet this dump shares no 8-word code runs with Umino '
        '(Digimon V1-V3 share 33-48%)'),
    'ca00d3bfcf854cd6': dict(id='ANGEL', name='Angel Tamagotchi', confidence='confirmed: winged egg and gravestone opening; earlier label work'),
    'b4eecf69ef28de62': dict(id='TAMAOTCH', name='Tamaotch (filed as "Tamaotch")', confidence='name from the file only: opens on a three-icon screen'),
    'eac3c98bf623cfcf': dict(id='DIGI-V1', name='Digital Monster Ver. 1', confidence='confirmed: earlier sprite and label work'),
    '9a8458c11c66d3e7': dict(id='DIGI-V2', name='Digital Monster Ver. 2', confidence='confirmed: earlier label work; shares 39% code with V1'),
    '059df7ee74de7e26': dict(id='DIGI-V3', name='Digital Monster Ver. 3', confidence='confirmed: earlier label work; shares 48% code with V2'),
}
SECS = 600                                         # length of the "seen drawn" run
PRESSES = tuple(f'{t}:{k}' for s in range(150, SECS - 20, 30) for t, k in ((s, 'L'), (s + 6, 'R'), (s + 12, 'M'), (s + 18, 'M')))   # wander the menus: A, C, B, B


class PetError(Exception):
    pass


def identify(data):
    """dict(id, name, confidence, sha256) for a 16 KB dump of this CPU family; known ones by hash, others as 'unknown'"""
    if len(data) != 2 * bases.WORDS_EMU: raise PetError(f'{len(data):,} bytes: the other pets are 16,384-byte dumps')
    bases.words(data)                              # 12-bit words or refuse
    sha = hashlib.sha256(data).hexdigest()
    k = KNOWN.get(sha[:16])
    from . import policy
    if policy.PUBLIC and not k:
        raise PetError(f'SHA-256 {sha[:12]}…: not one of the Bandai pet dumps TamaKit knows (Angel, Umino, Mothra, Tamaotch, '
                       'Digital Monster Ver. 1-3). TamaKit uses only original Bandai ROMs, not modified ones.')
    return dict(k or dict(id='PET-' + sha[:8].upper(), name='an unknown 16 KB pet', confidence='not identified'), sha256=sha)


def scan(folder):
    """[identify(...) + file] for every 16 KB dump in folder that is not a P1/P2 base"""
    out = []
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        p = os.path.join(folder, f)
        if not os.path.isfile(p) or os.path.getsize(p) != 2 * bases.WORDS_EMU: continue
        data = open(p, 'rb').read()
        if bases.recognise(data): continue          # a P1/P2 dump padded to 16 KB: the main kit handles it
        try: out.append(dict(identify(data), file=f))
        except (PetError, ValueError): pass
    return out


def pictures(W):
    """[dict(addr, cols)]: runs of 3+ LBPX words ending in RETD; cols = one byte per column (bit 0 = top dot)"""
    out, i = [], 0
    while i < len(W):
        j = i
        while j < len(W) and 0x900 <= W[j] <= 0x9FF: j += 1
        if j - i >= 3 and j < len(W) and 0x100 <= W[j] <= 0x1FF:
            out.append(dict(addr=i, cols=[w & 0xFF for w in W[i:j]] + [W[j] & 0xFF])); i = j + 1
        else: i = max(j, i + 1)
    return out


def rows(cols):
    return [''.join('#' if c >> y & 1 else '.' for c in cols) for y in range(8)]


def cols_of(rws):
    if len(rws) != 8 or len({len(r) for r in rws}) != 1: raise PetError('a picture is 8 rows of one width')
    return [sum(1 << y for y in range(8) if rws[y][x] == '#') for x in range(len(rws[0]))]


def _variants(cols):
    """the column bytes as drawn, mirrored, and turned 180 degrees (Digimon screens are upside down), and flipped"""
    rb = lambda c: int(f'{c:08b}'[::-1], 2)
    return {tuple(cols), tuple(cols[::-1]), tuple(rb(c) for c in cols[::-1]), tuple(rb(c) for c in cols)}


def _bands(frame):
    """{tuple of 32 column bytes for each 8-row band starting at y = 0..8} of a 32 x 16 screen string"""
    return [tuple(sum(1 << k for k in range(8) if frame[(y + k) * 32 + x] == '#') for x in range(32)) for y in range(9)]


def _on(cols, bands):
    if sum(bin(c).count('1') for c in cols) < 6: return False       # too few dots to tell apart
    for v in _variants(cols):
        n = len(v)
        for band in bands:
            for x in range(33 - n):
                if band[x:x + n] == v: return True
    return False


def frames(path, secs=SECS, presses=PRESSES):
    from . import emu as E
    return E.run(path, secs, presses=presses, frames=True)['ram']


def seen(path, secs=SECS, presses=PRESSES, frs=None):
    """start addresses of pictures whose dots appear exactly on some screen of the run (6+ dots, any 8-row band)"""
    W = bases.words(open(path, 'rb').read())
    frs = frs if frs is not None else frames(path, secs, presses)
    bands = [_bands(f) for f in dict.fromkeys(frs)]
    flat = [b for bs in bands for b in bs]
    return {p['addr'] for p in pictures(W) if _on(p['cols'], flat)}


def survey(path, cache=None):
    """identify + pictures with 'seen' flags; cached on disk by hash when cache is a folder"""
    data = open(path, 'rb').read(); info = identify(data); W = bases.words(data)
    cf = os.path.join(cache, f'pet_{info["sha256"][:16]}.json') if cache else None
    if cf and os.path.exists(cf): return json.load(open(cf))
    s = seen(path)
    pics = [dict(p, rows=rows(p['cols']), seen=p['addr'] in s) for p in pictures(W)]
    out = dict(info, pictures=pics, seen_secs=SECS)
    if cf: os.makedirs(cache, exist_ok=True); json.dump(out, open(cf, 'w'))
    return out


def patch(W, edits):
    """edits {addr: 8 rows}; only column bytes of a found picture change, same width, opcodes kept.
    Returns (new words, log lines 'word XXXX byte YYYY: old -> new')"""
    found = {p['addr']: p for p in pictures(W)}; W2 = list(W); log = []
    for a, rws in sorted(edits.items()):
        a = int(a)
        if a not in found: raise PetError(f'0x{a:04X} is not the start of a picture in this dump')
        c = cols_of(rws)
        if len(c) != len(found[a]['cols']): raise PetError(f'the picture at 0x{a:04X} is {len(found[a]["cols"])} columns wide; {len(c)} given')
        for k, b in enumerate(c):
            w = (W[a + k] & 0xF00) | b
            if w != W2[a + k]: log.append(f'word {a + k:04X} byte {2 * (a + k):04X}: {W[a + k]:03X} -> {w:03X}  picture 0x{a:04X} column {k}'); W2[a + k] = w
    return W2, log


def to_bytes(W):
    return b''.join(bytes((w >> 8, w & 0xFF)) for w in W)


def check(orig, edited, edits, secs=SECS, presses=PRESSES):
    """run both with the same presses. dict(differ=[seconds whose screens differ], shown={addr: first second the new
    picture is on the edited screen, or None}). An edit counts as working only when its new picture is shown."""
    a, b = frames(orig, secs, presses), frames(edited, secs, presses)
    shown = {}
    for addr, rws in edits.items():
        c = cols_of(rws); shown[int(addr)] = next((i for i, f in enumerate(b) if a[i] != f and _on(c, _bands(f))), None)
    return dict(differ=[i for i, (x, y) in enumerate(zip(a, b)) if x != y], shown=shown, secs=secs)
