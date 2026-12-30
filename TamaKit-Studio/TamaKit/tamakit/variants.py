"""Experimental, exact-source vintage character builds."""

import hashlib
import json
from pathlib import Path
from . import angel, bases, duo, isa, otherpets, rommap, vintage_slots, umino

HASHES = vintage_slots.SHA | vintage_slots.DIGITAL_SHA
XP = dict(
    zip(
        ("mothra", "digi-v1", "digi-v1es", "digi-v1ja", "digi-v2", "digi-v3", "digi-v4"),
        (0x92, 0xE9, 0xE9, 0xE9, 0x82, 0x77, 0x8E),
    )
)
DONORS = (4, 6, 7, 8, 9)


def put(w, a, ops):
    code = isa.assemble(ops, a)[0]
    if a + len(code) > (a | 255) + 1:
        raise ValueError("Page overflow")
    w[a : a + len(code)] = code


def branch(a, dest, op="JP"):
    return ([] if a >> 8 == dest >> 8 else [("PSET", dest >> 8)]) + [(op, dest & 255)]


def place(gaps, head, low, high):
    """Minimize executed transfers and words, resolving both branch orders and all split points."""
    choices = []
    for a, n in gaps:
        for b, m in [(a, n)] + [(b, m) for b, m in gaps if a != b]:
            for i in ([0] if a == b else range(1, len(head) + 1)):
                first = head[:i] + branch(a, b) if i else []
                for op, x, y in [("JPC", low, high), ("JPNC", high, low)]:
                    tail = head[i:] + branch(b, x, op) + branch(b, y)
                    if len(first) <= n and len(tail) <= m:
                        blocks = ([(a, first)] if i else []) + [(b, tail)]
                        choices.append(((len(first) + len(tail), len(blocks), m + (n if i else 0)), blocks))
    if not choices:
        raise ValueError("No safe placement for appearance switch")
    return min(choices, key=lambda item: item[0])[1]


def conditional(w, k):
    xp = XP[k]
    cell, threshold = (0x3B, 2) if k == "mothra" else (0x35, 1)
    # XP must return to 1 with the original drawing buffer address before dispatch.
    head = [
        ("CALZ", xp),
        ("LDX", cell),
        ("CPI", "MX", threshold),
        ("CALZ", xp + 2),
        ("LDX", 0xD2 if k.startswith("digi-v1") else 0x90),
    ]

    def target(a):
        return (w[a] & 31) * 256 + (w[a + 1] & 255)

    gaps = [(a, n) for a, n in rommap.gaps(w) if a >= 0x1000 and n >= 4 and (a & 255) + n <= 256]
    blocks = place(gaps, head, target(0x1206), target(0x1208))
    for a, ops in blocks:
        put(w, a, ops)
    put(w, 0x1206, branch(0x1206, blocks[0][0]))
    return [(hex(a), len(ops)) for a, ops in blocks]


def woodland(w):
    put(w, 0x24A, [("NOP5",)])
    put(w, 0xCF2, [("PSET", 2), ("CALL", 0x4F)])
    put(
        w,
        0x24F,
        [
            ("CPI", "A", 2),
            ("JPNZ", "stock"),
            ("CALZ", 0xD3),
            ("LDX", 0x22),
            ("CPI", "MX", 1),
            ("CALZ", 0xCA),
            ("LDX", 0),
            ("LDI", "A", 2),
            ("JPNZ", "stock"),
            ("LDI", "A", 3),
            ("label", "stock"),
            ("PSET", 10),
            ("JP", 16),
        ],
    )


SPRITE = [
    "................",
    "......####......",
    "................",
    "...##......##...",
    "...##########...",
    "...##########...",
    "...##..##..##...",
    "...##..##..##...",
    "...##########...",
    "...####..####...",
    "....########....",
    ".....######.....",
    ".....##..##.....",
    "................",
    "................",
    "................",
]


def celestial(w):
    w, _, also = angel.redraw(w, angel.survey(w), 24, SPRITE)
    if also:
        raise ValueError("Shared Angel art")
    w, _ = angel.write_clock_secret(w, 3, 13, 14)
    # Return pose 24 in M0/M1 and suppress the state offset in M2 for ID 14.
    put(w, 0x235, [("NOP5",)])
    put(w, 0xCF6, [("PSET", 2), ("CALL", 0x3C)])
    put(
        w,
        0x23C,
        [
            ("CPI", "A", 14),
            ("JPZ", "custom"),
            ("PSET", 10),
            ("JP", 16),
            ("label", "custom"),
            ("LBPX", 24),
            ("LDI", "MX", 0),
            ("RET",),
        ],
    )
    return w


def costumes(w, art):
    if len(art) != 4 or any(x not in range(1, 11) for x in art):
        raise ValueError("Choose four TamaOtch source pages from 1 to 10")
    offsets = [(5 + x - i) & 15 for i, x in enumerate(art, 11)]
    if len(set(offsets)) == 1:
        put(w, 0x157D, [("SBCI", "B", (5 - offsets[0]) & 15)])
        return []
    gaps = sorted(((n, a) for a, n in rommap.gaps(w) if a >= 4096 and n >= 2), reverse=True)
    put(w, 0x157C, [("PSET", gaps[0][1] >> 8), ("CALL", gaps[0][1] & 255)])
    blocks = []
    for i, offset in enumerate(offsets):
        n, a = gaps[i]
        ops = [("JPC", "done")] if i == 0 else []
        if i < 3:
            ops += [("CPI", "MY", 11 + i)] + branch(a, gaps[i + 1][1], "JPNZ")
        ops += [("LDI", "B", offset), ("label", "done"), ("RET",)]
        if len(ops) - 1 > n:
            raise ValueError("Costume table overflow")
        put(w, a, ops)
        blocks.append((hex(a), len(ops) - 1))
    return blocks


def ocean(w, settings):
    put(w, 0x126, [("NOP5",)])
    ops = [("label", "record"), ("CPI", "MX", 10), ("JPC", "normal")]
    # Five complete loader routines occupy the last 40 diagnostic words.
    records = 0xD79
    for i, d in enumerate(DONORS, 10):
        dest = records + 8 * (i - 10)
        ops += [("CPI", "MX", i), ("JPNZ", str(i)), ("LDX", 0x81), ("JP", dest & 255), ("label", str(i))]
        source = umino.record_at(w, d)
        temp, _ = umino.write_settings(w, {d: settings.get(str(i), {})})
        w[dest : dest + 8] = temp[source : source + 8]
    ops += [
        ("label", "normal"),
        ("LDY", 8),
        ("CALZ", 0xAD),
        ("PSET", 14),
        ("JP", 0xFB),
        ("label", "growth"),
        ("CPI", "A", 10),
        ("JPC", "keep"),
        ("LDI", "A", 4),
        ("label", "keep"),
        ("LDI", "B", 8),
        ("RST", 7),
        ("RET",),
        ("label", "picture"),
        ("LD", "A", "MY"),
        ("LDI", "B", 0),
        ("JP", "map"),
        ("label", "pose"),
        ("LD", "A", "MX"),
        ("LDX", 0x2A),
        ("label", "map"),
        ("CPI", "A", 10),
        ("JPC", "end"),
        ("CPI", "A", 15),
        ("JPZ", "end"),
        ("RST", 11),
        ("ADDI", "A", 8),
        ("label", "end"),
        ("RET",),
    ]
    code, labels, _ = isa.assemble(ops, 0xD2A)
    if 0xD2A + len(code) > records:
        raise ValueError("Diagnostic overflow")
    put(w, 0xD2A, ops)
    for a, label in [(0x868, "record"), (0xBB9, "growth"), (0x9B7, "picture"), (0x9C8, "pose")]:
        put(w, a, [("PSET", 13), ("CALL", labels[label] & 255)])
    put(w, 0x86A, [("JP", 0x76)])
    # Only an outcome of 4 at 10 through 14 hours enters this route.
    put(w, 0x1DDF, [("JP", 0xF9)])
    put(
        w,
        0x1DF9,
        [("CPI", "A", 4), ("JPNZ", 0xFE), ("PSET", 17), ("JP", 0xF5), ("NOP5",), ("LDY", 0xC6), ("JP", 0xE0)],
    )
    put(
        w,
        0x11F5,
        [
            ("LDY", 0x18),
            ("CPI", "MY", 1),
            ("JPNZ", "back"),
            ("LDY", 0x17),
            ("CPI", "MY", 5),
            ("JPNC", "back"),
            ("LD", "A", "MY"),
            ("RST", 11),
            ("ADDI", "A", 10),
            ("label", "back"),
            ("PSET", 29),
            ("JP", 0xFE),
        ],
    )


def build(raw, recipe=None):
    recipe = recipe or {}
    if set(recipe) == {"forms", "fins"}:
        recipe = {"reef": recipe}
    if "reef" in recipe and "umino" in recipe:
        raise ValueError("Set Umino settings inside the Reef forms")
    if set(recipe) - {"umino", "tamaotch", "reef"} or set(recipe.get("umino", {})) - {str(i) for i in range(10, 15)}:
        raise ValueError("Unknown variant model or Umino slot")
    k = next((k for k, h in HASHES.items() if hashlib.sha256(raw).hexdigest() == h), None)
    if not k:
        raise ValueError("Expected an exact supported vintage dump")
    original = bases.words(raw)
    arcade = k in XP or k == "tamaotch"
    w = vintage_slots.patch(raw, preserve=duo.source())[0] if arcade else list(original)
    blocks = []
    if k in XP:
        blocks = conditional(w, k)
    elif k == "tamaotch":
        blocks = costumes(w, recipe.get("tamaotch", [6, 8, 7, 9]))
    elif k == "angel":
        w = celestial(w)
    elif k == "morino":
        woodland(w)
    elif k == "umino" and "reef" in recipe:
        from . import reef
        data, _ = reef.build(raw, recipe["reef"])
        w = bases.words(data)
        arcade = True
    elif k == "umino":
        ocean(w, recipe.get("umino", {}))
    data = otherpets.to_bytes(w)
    if len(data) != 16384:
        raise ValueError("Unexpected size")
    return data, dict(
        model=k,
        duo=arcade,
        switches=blocks,
        sha256=hashlib.sha256(data).hexdigest(),
        changed=sum(a != b for a, b in zip(w, original)),
    )


