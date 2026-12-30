"""Experimental, exact-source vintage character builds."""

import hashlib
import json
from pathlib import Path
from . import bases, duo, isa, otherpets, rommap, vintage_slots

HASHES = vintage_slots.DIGITAL_SHA
XP = {"digi-v1": 0xE9, "digi-v2": 0x82, "digi-v3": 0x77, "digi-v4": 0x8E}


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
            for i in [0] if a == b else range(1, len(head) + 1):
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
    cell, threshold = (0x35, 1)
    head = [
        ("CALZ", xp),
        ("LDX", cell),
        ("CPI", "MX", threshold),
        ("CALZ", xp + 2),
        ("LDX", 0xD2 if k.startswith("digi-v1") else 0x90),
    ]

    def target(a):
        return (w[a] & 31) * 256 + (w[a + 1] & 255)

    gaps = [(a, n) for a, n in rommap.gaps(w) if a >= 0x1000 and n >= 4 and ((a & 255) + n <= 256)]
    blocks = place(gaps, head, target(0x1206), target(0x1208))
    for a, ops in blocks:
        put(w, a, ops)
    put(w, 0x1206, branch(0x1206, blocks[0][0]))
    return [(hex(a), len(ops)) for a, ops in blocks]
