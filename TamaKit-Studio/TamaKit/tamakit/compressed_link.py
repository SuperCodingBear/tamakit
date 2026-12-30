"""Bank 1 streams for the 16 × 16 Angel and Morino picture decoders."""

from itertools import combinations
from . import angel
from .cpu6200 import Cpu

# Only these generated records can be replaced. Their entry addresses stay fixed.
WRITERS = {
    "angel": [(0x11C5, 26)],
    "morino": [(0x1EC9, 7), (0x1EE1, 7), (0x1EF9, 7)],
}


def prepare(art):
    rows = art["drawing"] if isinstance(art, dict) else art
    if (
        not isinstance(rows, list)
        or len(rows) != 16
        or any(not isinstance(r, str) or len(r) != 16 or set(r) - set(".#") for r in rows)
    ):
        raise ValueError("Expected 16 × 16 character artwork.")
    data = angel.record_words(angel.encode_stream(angel.nibbles(rows)))
    # Ask Garden to install the normal dispatcher with a short temporary
    # record. Its in-place size check does not know about the extra windows.
    blank = ["." * 16] * 16
    return (dict(art, drawing=blank) if isinstance(art, dict) else blank), rows, data


def route(free, length, first=None, last_min=1):
    """Group fragments by page. Cross a page once and end each group
    with its longest run, which can afford a two-word outgoing jump.
    """
    from .bank_link import spans

    runs = spans(free)
    pieces = [r for r in runs if r[1] >= 2 and r[0] != first]
    prefix = [] if first is None else [(first, dict(runs)[first])]
    maximum = 0
    best = None
    for count in range(int(not prefix), len(pieces) + 1):
        for subset in combinations(pieces, count):
            groups = {}
            for a, n in subset:
                groups.setdefault(a >> 8, []).append((a, n))
            pages = sorted(
                groups, key=lambda p: (first is None or p != first >> 8, max(n for a, n in groups[p]))
            )
            order = prefix + [r for p in pages for r in sorted(groups[p], key=lambda r: (r[1], r[0]))]
            sizes = [n - (1 + (a >> 8 != b >> 8)) for (a, n), (b, _) in zip(order, order[1:])]
            # A two-word window cannot carry data as well as a far JP.
            if 0 in sizes:
                continue
            cap = sum(sizes) + order[-1][1]
            maximum = max(maximum, cap)
            if cap < length or length - sum(sizes) < last_min:
                continue
            overhead = sum(n for a, n in order) - cap
            rank = (overhead, len(order), cap, order)
            if best is None or rank < best[0]:
                best = rank, [(a, n) for (a, _), n in zip(order, sizes + [length - sum(sizes)])]
    return (best[1] if best else None), min(35, maximum)


def place(key, w, stock, edited, cells, free, rows, data, budget):
    from .bank_link import addresses

    old = WRITERS[key]
    first = old[0][0]
    reserved = addresses(old)
    if key == "morino":
        # This glyph now jumps to the blank glyph. The 5-word selector at
        # 1E99 ends in RETD, leaving two words before the next glyph.
        if w[0x1E98] != 0x90 or w[0x1E9D] != 0x1BA:
            raise ValueError("Unexpected Morino picture selector.")
        reserved.update((0x1E9E, 0x1E9F))
    if any(edited[i] != stock[i] for i in reserved):
        raise ValueError("Another edit occupies the character writer.")
    free.update(reserved)
    if key == "morino":
        # Same checked windows as the clock-secret installer. Avoid 1FFE,
        # the return sentinel in the picture interpreter.
        for a, n in [(0x16FA, 6), (0x19FD, 3), (0x1FFB, 3)]:
            if all(w[i] == stock[i] == 0xFFF and cells[i][0] == "candidate" for i in range(a, a + n)):
                free.update(range(a, a + n))
    room = len(free)
    chunks, cap = route(free, len(data), first)
    if chunks is None or len(data) > cap:
        raise ValueError(f"Drawing needs {len(data)} compressed words. This layout holds {cap}.")
    for i in free:
        w[i] = 0xFFF
        cells[i] = ("free", "Unused compressed picture space")
    pos = 0
    for j, (a, n) in enumerate(chunks):
        part = data[pos : pos + n]
        pos += n
        if j + 1 < len(chunks):
            dest = chunks[j + 1][0]
            if a >> 8 != dest >> 8:
                part.append(0xE40 | (dest >> 8))
            part.append(dest & 255)
        w[a : a + len(part)] = part
        cells[a : a + len(part)] = [("held", "Compressed character picture")] * len(part)
        free.difference_update(range(a, a + len(part)))
    budget["art"] = (len(data), cap)
    budget["compressed"] = dict(pool=room, words=room - len(free), parts=chunks)
    verify(key, w, rows)


def verify(key, w, rows):
    # Execute the game's selector, both trailing BB writes and the decoder.
    # The two output nibbles touched by the last BB at maximum size are
    # replaced before being read. Check every output pixel on every build.
    if key == "angel":
        c, _, r = angel._select(w, angel.BASE, 24)
        if r != 0x11C5:
            raise ValueError("Unexpected Angel pose entry.")
    else:
        c = Cpu(w)
        c.m[0x200 + (w[0x1E99] & 255)] = w[0x1E9A] & 15
        c.call(0x1E99, x=0x278)
    if not 0x278 < c.x <= 0x2BE:
        raise ValueError("Picture exceeds decoder input buffer.")
    c.m[c.x : c.x + 4] = [11] * 4
    c.x += 4
    c.call(0xA88 if key == "angel" else 0xA8A, a=2)
    if angel.rows(c.m[0x2C0:0x300]) != rows:
        raise ValueError("Character pixels failed the ROM decoder check.")
