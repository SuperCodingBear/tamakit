"""Umino Reef. Repack the original tile pages, then link five forms beside the two-game arcade."""

import hashlib, json, sys
from pathlib import Path
from itertools import groupby
from . import bases, duo, isa, otherpets, umino, vintage_slots
from .variants import DONORS, put, branch
from .cpu6200 import Cpu
from collections import Counter

pages = {21: 13, 22: 12, 23: 12, 25: 13, 26: 14, 27: 13, 28: 15, 31: 14}


def comp(w, p, n):
    ts = [tuple(w[a : a + 16]) for a in range(p * 256, p * 256 + 16 * n, 16)]
    # merge identical suffixes by branching into earlier rows
    rows = []
    locked = set()
    for i, t in enumerate(ts):
        for j in range(15):
            match = next((k for k in range(i) if t[j:] == ts[k][j:] and len(rows[k]) > j), None)
            if match != None:
                rows.append(t[:j] + ((match, j),))
                locked.add((match, j))
                break
        else:
            rows.append(t)
    # greedily extract calls to repeated segments
    lib = []
    entries = [set(j for k, j in locked if k == i) for i in range(n)]
    while True:
        C = Counter()
        for i, r in enumerate(rows):
            for j in range(len(r) - 2):
                for k in range(j + 1, len(r)):
                    if k in entries[i] or not isinstance(r[k - 1], int):
                        break
                    if k - j >= 2:
                        C[r[j:k]] += 1
        for t in C:
            if len(set(t)) == 1:
                C[t] = sum(sum(1 for _ in g) // len(t) for r in rows for x, g in groupby(r) if x == t[0])

        def score(t):
            return (len(t) - 1) * (C[t] - 1) - 2

        if not C or score(max(C, key=score)) <= 0:
            break
        t = max(C, key=score)
        occur = []
        for i, r in enumerate(rows):
            j = 0
            while j <= len(r) - len(t):
                if r[j : j + len(t)] == t and not any(l in entries[i] for l in range(j + 1, j + len(t))):
                    occur.append((i, j))
                    j += len(t)
                else:
                    j += 1
        C[t] = len(occur)
        if score(t) <= 0:
            break
        for i, j in reversed(occur):
            r = rows[i]
            rows[i] = r[:j] + ((len(lib),),) + r[j + len(t) :]
            entries[i] = {k if k <= j else k - len(t) + 1 for k in entries[i]}
            for z, s in enumerate(rows):
                if type(s[-1]) == tuple and len(s[-1]) == 2 and s[-1][0] == i and s[-1][1] > j:
                    rows[z] = s[:-1] + ((i, s[-1][1] - len(t) + 1),)
        lib.append(t)
    return rows, lib


def repack(w):
    free = {}
    original = w.copy()
    for p, n in pages.items():
        a = p * 256
        rows, lib = comp(original, p, n)
        starts = []
        cursor = n
        for r in rows + lib:
            starts.append(cursor)
            cursor += len(r)
            if len(starts) > n:
                cursor += 1
        if cursor > 16 * n:
            raise ValueError("Tile page overflow")
        code = starts[:n]
        for r in rows:
            for op in r:
                if isinstance(op, int):
                    code.append(op)
                elif len(op) == 2:
                    code.append(starts[op[0]] + op[1])
                else:
                    code.append(0x400 + starts[n + op[0]])
        for r in lib:
            code.extend(r)
            code.append(isa.assemble([("RET",)], 0)[0][0])
        if len(code) != cursor:
            raise ValueError("Tile layout mismatch")
        w[a : a + n * 16] = code + [0xFFF] * (n * 16 - cursor)
        free[p] = 16 * n - cursor
        cpu = Cpu(w)
        for i in range(n):
            cpu.call(a + i, x=0x2A)
            expected = [v for x in original[a + 16 * i : a + 16 * (i + 1)] for v in (x & 15, (x >> 4) & 15)]
            if cpu.m[0x2A:0x4A] != expected or cpu.x != 0x4A or cpu.sp != 0xF0:
                raise ValueError(f"Tile mismatch {p:02X}/{i:X}")
    put(w, 0x1042, [("LDI", "B", 0), ("LDPY", "A", "MY")])
    return free


def tile(rows):
    if len(rows) != 8 or any(len(r) != 16 or set(r) - set(".#") for r in rows):
        raise ValueError("Expected 16 by 8 dots")
    return [sum((row[x] == "#") << y for y, row in enumerate(rows)) for x in range(16)]


def build(raw, recipe, *, target=None):
    if hashlib.sha256(raw).hexdigest() != vintage_slots.SHA["umino"]:
        raise ValueError("Requires the original Umino ROM")
    w = vintage_slots.patch(raw, preserve=duo.source())[0] if target is None else target
    free = repack(w)
    if any(free[p] < size for p, size in {21: 39, 22: 55, 23: 40, 25: 16, 26: 32, 28: 48}.items()):
        raise ValueError("Insufficient free space")
    # Route the expanded pose list through the existing ID 4 animation schedule.
    put(w, 0xEBE, branch(0xEBE, 0x17B8))
    put(
        w,
        0x17B8,
        [
            ("CPI", "B", 1),
            ("JPC", "list"),
            ("CPI", "A", 4),
            ("JPC", "list"),
            ("LDI", "A", 8),
            ("LDI", "B", 0),
            ("label", "list"),
            ("PSET", 16),
            ("JPBA",),
        ],
    )
    # Terminal growth and 10-14 o'clock rule for outcome 4.
    put(w, 0xBBB, branch(0xBBB, 0x1CC5))
    put(
        w,
        0x1CC5,
        [("CPI", "A", 10), ("JPC", "normal"), ("LDI", "A", 4), ("label", "normal"), ("PSET", 29), ("JPBA",)],
    )
    put(w, 0x1DD4, branch(0x1DD4, 0x19C0))
    put(
        w,
        0x19C0,
        [
            ("LDI", "A", 4),
            ("LDY", 24),
            ("CPI", "MY", 1),
            ("JPNZ", "back"),
            ("LDY", 23),
            ("CPI", "MY", 5),
            ("JPNC", "back"),
            ("LD", "A", "MY"),
            ("RST", 11),
            ("ADDI", "A", 10),
            ("label", "back"),
            ("PSET", 29),
            ("JP", 0xDF),
        ],
    )
    # Five independent eight-word loaders, reached via a local computed call.
    put(w, 0xEFB, branch(0xEFB, 0x16B7))
    put(
        w,
        0x16B7,
        [
            ("LD", "A", "MX"),
            ("CPI", "A", 10),
            ("PSET", 19),
            ("JPC", 0),
            ("LDX", 0x81),
            ("LDI", "B", 8),
            ("CALL", 0x89),
            ("PSET", 14),
            ("JP", 0xFD),
        ],
    )
    put(w, 0x1689, [("JPBA",)])
    # Above ID 9, draw a unique head and the shared animated fins.
    put(w, 0xEC1, branch(0xEC1, 0x1CC0))
    put(w, 0x1CC0, [("CPI", "A", 10), ("PSET", 16), ("JPC", 0x4A), ("LDI", "B", 12), ("JPBA",)])
    if len(recipe["forms"]) != 5 or len(recipe["fins"]) != 2:
        raise ValueError("Expected five forms and two fin frames")
    for i, (form, d, a) in enumerate(zip(recipe["forms"], DONORS, [0x1798, 0x17A8, 0x1AC0, 0x1AD0, 0x1CDE])):
        record = 0x168F + i * 8
        temp, _ = umino.write_settings(bases.words(raw), {d: form.get("settings", {})})
        src = umino.record_at(bases.words(raw), d)
        w[record : record + 8] = temp[src : src + 8]
        put(w, 0x168A + i, [("JP", record & 255)])
        stub = 0x1CCF + 3 * i
        put(w, 0x1CCA + i, [("JP", stub & 255)])
        put(w, stub, [("PSET", a >> 8), ("CALL", a & 255), ("JP", 0xEE)])
        cols = tile(form["art"])
        put(w, a, [("LBPX", c) for c in cols[:-1]] + [("RETD", cols[-1])])
    put(w, 0x1CEE, branch(0x1CEE, 0x15A9))
    put(w, 0x15A9, [("INCY",), ("FAN", "MY", 4), ("JPZ", 0xBE)])
    for a, rows in zip((0x15AC, 0x15BE), recipe["fins"]):
        put(w, a, [("LBPX", c) for c in tile(rows)] + branch(a, 0x1048))
    return otherpets.to_bytes(w), free


if __name__ == "__main__":
    raw, recipe, out = map(Path, sys.argv[1:])
    data, gaps = build(raw.read_bytes(), json.loads(recipe.read_text()))
    with out.open("xb") as f:
        f.write(data)
    print(sum(gaps.values()), "words recovered")
