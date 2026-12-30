"""Original sprites for the vintage variants. Only exact stock dumps are accepted."""

from . import variants as v, duo, vintage_slots, bases, otherpets, isa
from .variants import put, branch
from pathlib import Path
import json, hashlib


def columns(rows):
    if len(rows) != 8 or any(len(r) != 8 or set(r) - set(".#") for r in rows):
        raise ValueError("Expected eight rows of eight pixels")
    return [sum((row[x] == "#") << y for y, row in enumerate(rows)) for x in range(8)]


def gear(w, k, art):
    xp = v.XP[k]
    entry = (w[0x1206] & 31) * 256 + (w[0x1207] & 255)
    temp = 0xD2 if k.startswith("digi-v1") else 0x90
    check = [("CALZ", xp), ("LDX", 0x35), ("CPI", "MX", 1), ("CALZ", xp + 2), ("LDX", temp)]
    c = columns([row[::-1] for row in art[::-1]])
    badge = [("LDX", 0xD8)] + [("LBPX", x) for x in c[:-1]] + [("RETD", c[-1])]
    a, b, h, space = {
        "digi-v1": (0x138D, 0x1FB4, 0x4B0, 0x1EF0),
        "digi-v2": (0x1394, 0x1FAF, 0x48E, 0x17FB),
        "digi-v3": (0x139B, 0x1F9E, 0x48D, 0x1FF0),
        "digi-v4": (0x1395, 0x1FC2, 0x490, 0x14EF),
    }[k]
    assert w[a + 1 : a + 18] == w[b + 1 : b + 18] and all((x >> 8 == 9 for x in w[a + 1 : a + 18]))
    x, y = (w[a] & 255, w[b] & 255)
    w[a : a + 17] = w[a + 1 : a + 17] + [0x100 | w[a + 17] & 255]
    put(w, b, [("LDX", y)] + branch(b, a, "CALL") + branch(b, b + 18))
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
        put(w, space, check + branch(space, entry, "JPC") + branch(space, entry, "CALL") + branch(space, b + 9))
    return w


def build(raw, recipe, *, target=None, relocate=True, as_words=False):
    k = next((name for name, h in v.HASHES.items() if h == hashlib.sha256(raw).hexdigest()), None)
    if not k:
        raise ValueError("Expected an exact original vintage dump")
    w = vintage_slots.patch(raw, preserve=duo.source())[0] if target is None else target
    art = recipe[k]
    w = gear(w, k, art)
    data = otherpets.to_bytes(w)
    if len(data) != 16384:
        raise ValueError("Wrong length")
    return list(w) if as_words else data
