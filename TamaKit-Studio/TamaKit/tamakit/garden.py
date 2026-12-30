"""Original sprites for the vintage variants. Only exact stock dumps are accepted."""

from . import variants as v, duo, vintage_slots, bases, otherpets, isa, angel
from .variants import put, branch
from pathlib import Path
import json, hashlib


def columns(rows):
    if len(rows) != 8 or any(len(r) != 8 or set(r) - set(".#") for r in rows):
        raise ValueError("Expected eight rows of eight pixels")
    return [sum((row[x] == "#") << y for y, row in enumerate(rows)) for x in range(8)]


def stage(w, art):
    # Four identical routine endings share one return path.
    for a in [0x1777, 0x1889, 0x1B7C, 0x1C8A]:
        assert w[a : a + 10] == w[0x1676:0x1680]
        put(w, a, branch(a, 0x1676))
    assert w[0x1B2B:0x1B34] == w[0x1B1A:0x1B23]
    put(w, 0x1B2B, [("JP", 0x1A)])
    put(w, 0x157C, [("PSET", 16), ("JPNC", 0xF6)])
    put(
        w,
        0x10F6,
        [
            ("SBCI", "B", 9),
            ("CPI", "A", 0),
            ("PSET", 21),
            ("JPNZ", 0x7E),
            ("POP", "B"),
            ("CALZ", 0x57),
            ("PSET", 27),
            ("CALL", 0x2C),
            ("PSET", 19),
            ("JP", 0xFA),
        ],
    )
    assert w[0x1F97:0x1FA1] == w[0x1F59:0x1F63]
    put(w, 0x1F97, [("JP", 0x59)])
    put(w, 0x13FA, [("CALZ", 0x57), ("CALZ", 0x66), ("CALZ", 0x57), ("PSET", 31), ("JP", 0x98)])
    put(w, 0x1F98, [("LBPX", x) for x in [0x24, 0x3F, 0x15, 0x1B, 0x15, 0x3F, 0x24]] + branch(0x1F98, 0x1056))
    for i, (a, dest, nxt) in enumerate(
        [(0x1B2C, 0x7E, 0x1CF9), (0x1CF9, 0x8C, 0x18FB), (0x18FB, 0x8B, 0x1779)]
    ):
        put(w, a, [("CPI", "MY", 11 + i), ("JPZ", dest)] + branch(a, nxt))
    for a, rows in zip([0x1B7E, 0x1C8C, 0x188B, 0x1779], art, strict=True):
        c = columns(rows)
        put(w, a, [("LBPX", x) for x in c[:-1]] + [("RETD", c[-1])])
    return w


def sky(w, orig, art, relocate=True):
    if relocate:
        # Share six trailing columns of the blank glyph with the glyph at 1E68.
        assert w[0x1EFA:0x1F00] == w[0x1E6A:0x1E70]
        put(w, 0x1EFA, [("JP", 0x6A)])
        w[0x1EFB:0x1F00] = w[0x1CF5:0x1CFA]
        put(w, 0x273, [("PSET", 30), ("JPZ", 0xFB)])
        w[0x1CF5:0x1CFA] = orig[0x1CF5:0x1CFA]
    w, _, also = angel.redraw(w, angel.survey(w), 24, art)
    if also:
        raise ValueError("Shared drawing")
    w, _ = angel.write_clock_secret(w, 3, 13, 14)
    put(w, 0xCF6, [("PSET", 11), ("CALL", 0xFB)])
    put(w, 0xBFB, [("CPI", "A", 14), ("PSET", 5), ("JPZ", 0xFC), ("PSET", 10), ("JP", 16)])
    put(w, 0x5FC, [("LBPX", 24), ("LDI", "MX", 0), ("RET",)])
    return w


def forest(w, art):
    # Fold the duplicate OR pattern. In the second egg, force ID 2 to blank pose 23.
    assert w[0x999:0x9A0] == w[0x9A3:0x9AA]
    put(
        w,
        0x999,
        [
            ("CALL", 0xA3),
            ("LDM", "A", 0),
            ("JPNZ", 0x9F),
            ("CPI", "MX", 1),
            ("JPNZ", 0x9F),
            ("LDI", "B", 9),
            ("RET",),
        ],
    )
    put(
        w,
        0xCF4,
        [
            ("CPI", "A", 2),
            ("CALZ", 0xD3),
            ("LDX", 0x22),
            ("LDM", "B", 2),
            ("PSET", 9),
            ("CALL", 0x9A),
            ("LDX", 0x78),
            ("ADD", "A", "B"),
            ("LDM", "B", 1),
            ("ADCI", "B", 0),
            ("RET",),
        ],
    )
    assert w[0x177E:0x1781] == w[0x1794:0x1797]
    put(w, 0x177E, [("JP", 0x94), ("PSET", 30), ("JP", 0x99)])
    put(w, 0x1723, [("JP", 0x7F)])
    for a in [0x98, 0xC8, 0xE0, 0xF8]:
        assert w[0x1E00 + a : 0x1E08 + a] == w[0x1E90:0x1E98]
        put(w, 0x1E00 + a, [("JP", 0x90)])
    put(w, 0x1E99, [("LDX", 0x22), ("CPI", "MX", 1), ("LDX", 0x78), ("JPZ", 0xC9), ("RETD", 0xBA)])
    stream = angel.record_words(angel.encode_stream(angel.nibbles(art)))
    if len(stream) > 19:
        raise ValueError("Morino sprite exceeds 19 compressed words")
    for a, nxt in [(0x1EC9, 0xE1), (0x1EE1, 0xF9), (0x1EF9, None)]:
        if len(stream) <= 7:
            w[a : a + len(stream)] = stream
            break
        w[a : a + 7] = stream[:6] + [nxt]
        stream = stream[6:]
    return w


def luna(w, art):
    if len(art) != 16 or any(len(row) != 12 or set(row) - set(".#") for row in art):
        raise ValueError("Expected 12 by 16 pixels")
    put(w, 0x1206, branch(0x1206, 0x13F5))
    put(
        w,
        0x13F5,
        [
            ("CALZ", 0x92),
            ("LDX", 59),
            ("CPI", "MX", 2),
            ("CALZ", 0x94),
            ("LDX", 0x90),
            ("PSET", 20),
            ("JPC", 16),
            ("LDX", 0x94),
            ("PSET", 25),
            ("JP", 0xF4),
        ],
    )
    ops = []
    for y in [0, 8]:
        if y:
            ops.append(("LDX", 0xD4))
        for x in range(12):
            ops.append(("LBPX", sum((art[y + b][x] == "#") << b for b in range(8))))
    ops[-1] = ("RETD", ops[-1][1])
    for a, n, b in [(0x19F4, 10, 0x17F9), (0x17F9, 5, 0x18F9), (0x18F9, 5, 0x12FA), (0x12FA, 4, 0x1FFC)]:
        put(w, a, ops[:n] + branch(a, b))
        ops = ops[n:]
    put(w, 0x1FFC, ops)
    return w


def gear(w, k, art):
    xp = v.XP[k]
    entry = (w[0x1206] & 31) * 256 + (w[0x1207] & 255)
    temp = 0xD2 if k.startswith("digi-v1") else 0x90
    check = [("CALZ", xp), ("LDX", 0x35), ("CPI", "MX", 1), ("CALZ", xp + 2), ("LDX", temp)]
    c = columns([row[::-1] for row in art[::-1]])
    badge = [("LDX", 0xD8)] + [("LBPX", x) for x in c[:-1]] + [("RETD", c[-1])]
    if k == "digi-v1es":
        put(w, 0x1206, branch(0x1206, 0x13FC))
        put(w, 0x13FC, check[:2] + branch(0x13FC, 0x18F8))
        put(w, 0x18F8, check[2:] + branch(0x18F8, entry, "JPC") + branch(0x18F8, 0x1EF5))
        put(w, 0x1EF5, branch(0x1EF5, entry, "CALL") + badge)
        return w
    # Share the 17 matching display columns. Retain the distinct X offsets and continuations.
    a, b, h, space = {
        "digi-v1": (0x138D, 0x1FB4, 0x4B0, 0x1EF0),
        "digi-v1ja": (0x138D, 0x1FB4, 0x4B0, 0x1EEA),
        "digi-v2": (0x1394, 0x1FAF, 0x48E, 0x17FB),
        "digi-v3": (0x139B, 0x1F9E, 0x48D, 0x1FF0),
        "digi-v4": (0x1395, 0x1FC2, 0x490, 0x14EF),
    }[k]
    assert w[a + 1 : a + 18] == w[b + 1 : b + 18] and all(x >> 8 == 9 for x in w[a + 1 : a + 18])
    x, y = w[a] & 255, w[b] & 255
    w[a : a + 17] = w[a + 1 : a + 17] + [0x100 | (w[a + 17] & 255)]
    put(w, b, [("LDX", y)] + branch(b, a, "CALL") + branch(b, b + 18))
    # The first path needs only a one-word local jump. The other path returns to page 13.
    put(w, b + 4, [("LDX", x)] + branch(b, a, "CALL") + branch(b, a + 18))
    put(w, h, branch(h, b + 4))
    put(w, b + 9, badge)
    put(w, 0x1206, branch(0x1206, space))
    if k == "digi-v2":
        put(w, space, check[:3] + branch(space, 0x1FFB))
        put(
            w,
            0x1FFB,
            check[3:] + branch(0x1FFB, entry, "JPC") + branch(0x1FFB, entry, "CALL") + branch(0x1FFB, b + 9),
        )
    else:
        put(
            w,
            space,
            check + branch(space, entry, "JPC") + branch(space, entry, "CALL") + branch(space, b + 9),
        )
    return w


def build(raw, recipe, *, target=None, relocate=True, as_words=False):
    k = next((name for name, h in v.HASHES.items() if h == hashlib.sha256(raw).hexdigest()), None)
    if not k:
        raise ValueError("Expected an exact original vintage dump")
    if k == "umino":
        from . import reef

        result=reef.build(raw,recipe[k],target=target)[0]
        if as_words:
            if target is None or otherpets.to_bytes(target)!=result:
                raise ValueError('Umino requires a tracked destination.')
            return list(target)
        return result
    w = vintage_slots.patch(raw, preserve=duo.source())[0] if target is None else target
    art = recipe[k]
    if k == "angel":
        w = sky(w, bases.words(raw), art, relocate)
    elif k == "morino":
        w = forest(w, art)
    elif k == "tamaotch":
        w = stage(w, art)
    elif k == "mothra":
        w = luna(w, art)
    else:
        w = gear(w, k, art)
    data = otherpets.to_bytes(w)
    if len(data) != 16384:
        raise ValueError("Wrong length")
    return list(w) if as_words else data


