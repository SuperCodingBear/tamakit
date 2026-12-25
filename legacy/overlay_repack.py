# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Repack the overlay-animation scripts in page 0x0E (P1/P2), dropping unused overlay ids, so the freed words end up
contiguous right before 0x0E5A (TwoChoiceMenu). Index 0x0E00+id holds RETD start offsets; steps are 2-word
(LBPX gfx ; RETD pos) or 3-word (LBPX gfx ; LBPX pos ; RETD next) entries, see ui.py.
repack(words, drop_ids) -> (new_words, free_lo, free_hi, report)"""
def parse(W, start):
    """follow one overlay from offset `start`; returns list of (offset, nwords) entries in walk order"""
    seen = []; ptr = start
    while ptr not in [p for p, _ in seen]:
        a = 0x0E00 | ptr; n = 0
        while True:
            w = W[a + n]; n += 1
            if (w & 0xF00) == 0x100: break
            assert (w & 0xF00) == 0x900 and n < 4, hex(a)
        seen.append((ptr, n))
        if n == 3: ptr = W[a + 2] & 0xFF
        else: ptr = (ptr + 2) & 0xFF
        if n == 3 and ptr in [p for p, _ in seen]: break
    return seen
def repack(W, drop_ids, lo=0x0E0E, hi=0x0E59):
    W = list(W)
    nids = 0
    while (W[0x0E00 + nids] & 0xF00) == 0x100: nids += 1
    starts = {i: W[0x0E00 + i] & 0xFF for i in range(nids)}
    keep_entries = {}                         # offset -> nwords, entries reachable from kept ids
    for i, s in starts.items():
        if i in drop_ids: continue
        for off, n in parse(W, s): keep_entries[off] = n
    # every word in lo..hi must belong to some overlay (kept or dropped)
    all_entries = {}
    for i, s in starts.items():
        for off, n in parse(W, s): all_entries[off] = n
    covered = set(a for off, n in all_entries.items() for a in range(0x0E00 | off, (0x0E00 | off) + n))
    assert covered == set(range(lo, hi + 1)), (sorted(set(range(lo, hi + 1)) - covered), sorted(covered - set(range(lo, hi + 1))))
    # lay kept entries out in original order (keeps fall-through of 2-word entries intact)
    order = sorted(keep_entries)
    # fall-through check: a 2-word entry's successor must be the next kept entry in order
    for k, off in enumerate(order):
        if keep_entries[off] == 2:
            assert k + 1 < len(order) and order[k + 1] == off + 2, f'fall-through broken at {off:02X}'
    newoff = {}; a = lo & 0xFF
    for off in order: newoff[off] = a; a += keep_entries[off]
    out = list(W)
    for x in range(lo, hi + 1): out[x] = 0xFFF
    for off in order:
        n = keep_entries[off]; src = 0x0E00 | off; dst = 0x0E00 | newoff[off]
        for k in range(n): out[dst + k] = W[src + k]
        if n == 3: out[dst + 2] = 0x100 | newoff[W[src + 2] & 0xFF]          # remap loop/jump target
    for i, s in starts.items():
        tgt = newoff.get(s, newoff[starts[0]])          # dropped ids -> overlay 0 (blank)
        out[0x0E00 + i] = 0x100 | tgt
    free_lo = 0x0E00 | a; free_hi = hi
    rep = {f'{i:X}': f'0x{0x0E00|s:04X}->0x{out[0x0E00+i]&0xFF|0x0E00:04X}' + (' (dropped -> blank)' if i in drop_ids else '') for i, s in starts.items()}
    return out, free_lo, free_hi, rep
if __name__ == '__main__':
    import sys
    sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
    from dis import load
    W = load(sys.argv[1]); out, flo, fhi, rep = repack(W, {1, 7})
    print(f'free 0x{flo:04X}-0x{fhi:04X} ({fhi-flo+1} words)'); print(rep)
    if len(sys.argv) > 2:
        d = bytearray()
        for w in out: d += bytes([w >> 8, w & 0xFF])
        open(sys.argv[2], 'wb').write(d)
