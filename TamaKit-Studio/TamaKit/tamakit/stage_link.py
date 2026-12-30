"""Expanded artwork for the six verified Digital Monster layouts and TamaOtch."""

from . import compressed_link, garden, rommap
from .cpu6200 import Cpu

MASK = {
    "digi-v1": 0x1FBD,
    "digi-v1ja": 0x1FBD,
    "digi-v1es": 0x1EF7,
    "digi-v2": 0x1FB8,
    "digi-v3": 0x1FA7,
    "digi-v4": 0x1FCB,
}
MODELS = {*MASK, "tamaotch"}


def prepare(key, art):
    if key == "tamaotch":
        if not isinstance(art, dict) or "body" not in art:
            return art, None
        art = art.copy()
        rows = art.pop("body")
    else:
        rows = art.get("drawing") if isinstance(art, dict) else art
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], str) or len(rows[0]) != 16:
            return art, None
    if (
        not isinstance(rows, list)
        or len(rows) != 8
        or any(not isinstance(row, str) or len(row) != 16 or set(row) - set(".#") for row in rows)
    ):
        raise ValueError("Expected eight rows of sixteen pixels.")
    if key in MASK:
        centered = [row[4:12] for row in rows]
        art = dict(art, drawing=centered) if isinstance(art, dict) else centered
        rows = [row[::-1] for row in rows[::-1]]
    return art, garden.columns([r[:8] for r in rows]) + garden.columns([r[8:] for r in rows])


def place(key, w, stock, edited, cells, free, cols, budget):
    # stock_pack.apply has already matched the complete stock image digest.
    # Only the audited page endings below may supplement the shared tails.
    tama = key == "tamaotch"
    if tama:
        extra = set(range(0x13F5, 0x13FA)) | {0x13FF}
        reserved = set(range(0x13FA, 0x13FF)) | set(range(0x1F98, 0x1FA1)) | {0x10FF}
    else:
        first = MASK[key]
        reserved = set(range(first, first + 9))
        extra = (
            set(range(0x10FC, 0x1100))
            if key.startswith("digi-v1")
            else set(range(0x1EF6, 0x1F00)) if key == "digi-v4" else set()
        )
    if extra:
        end = min(extra)
        tail = 2 if key == "digi-v4" else 1
        if w[end - tail : end] != stock[end - tail : end] or any(
            cells[i][0] not in ("stock", "candidate") for i in extra
        ):
            raise ValueError("The page ending reserved for character art has changed.")
    if (
        any(edited[i] != stock[i] for i in reserved | extra)
        or any(w[i] != 0xFFF or stock[i] != 0xFFF for i in extra)
        or any(
            b in extra or (b in reserved and b not in ((0x13FA, 0x1F98) if tama else (first,)))
            for _, b in rommap.targets(w)
        )
    ):
        raise ValueError("Another edit uses part of the expanded character writer.")
    if any(cells[i][0] != "held" for i in reserved):
        raise ValueError("Missing generated character writer.")
    ops = [0x900 | c for c in cols[:-1]] + [0x100 | cols[-1]]
    if tama:
        # Finish the 8-column head, then skip to the start of the lower row.
        if _site_hash(w[4350:4352]) != 'ec3863d67bb2f50c45870122f1ae67f8536eb3713e18af1ee8589d0b43032412' or _site_hash(w[5114:5119]) != '202aabfd78f81d8f2f71ddec2e84a285dafea25feb6c08c4efc51d1cb6d60b85':
            raise ValueError("Unexpected shared body entry.")
        chunks = {0x10FF: [0xF5], 0x13F5: [*w[0x13FA:0x13FC], *ops[:7], *w[0x13FD:0x13FF]], 0x1F98: ops[7:]}
        start, x, dest = 0x13F5, 0x218, 0x280
        budget["art"] = (56, 56)
    else:
        if w[first] != 0xBD8 or w[first + 8] >> 8 != 1:
            raise ValueError("Unexpected training mask entry.")
        ops.insert(0, 0xBD0)
        route, _ = compressed_link.route(free | extra | reserved, len(ops), first=first)
        if not route:
            raise ValueError("The training mask needs more linked space.")
        chunks = {}
        for j, (a, n) in enumerate(route):
            chunk, ops = ops[:n], ops[n:]
            if j + 1 < len(route):
                target = route[j + 1][0]
                if a >> 8 != target >> 8:
                    chunk.append(0xE40 | (target >> 8))
                chunk.append(target & 255)
            chunks[a] = chunk
        start, x, dest = first, 0x100, 0x1D0
        budget["art"] = (16, 16)
    free.update(extra | reserved)
    for a, data in chunks.items():
        for i, value in enumerate(data, a):
            free.remove(i)
            w[i] = value
            cells[i] = ("held", "Shared 16 × 8 body" if tama else "Wide training mask")
    cpu = Cpu(w).call(start, x=x, limit=100)
    if (
        cpu.m[dest : dest + 32] != [n for col in cols for n in (col & 15, col >> 4)]
        or cpu.x != dest + 32
    ):
        raise ValueError("Expanded picture failed its display check.")
    return len(extra)


def drift(main, keys, key, r):
    """Selector 3 uses the player's forward step as an automatic current."""
    from .relocate import replace

    reg = "A" if key == "tamaotch" else "B"
    # The keys window has one word to spare. RET leaves the flags intact.
    replace(keys, [("RET",)], [("CPI", reg, 7), ("RET",)])
    replace(main, [("CALL", "keys"), ("CPI", reg, 7)], [("CALL", "keys")])
    # CPI orders A (3), B (5) and no press (7) with a single comparison.
    replace(
        main,
        [
            ("label", "menu"),
            ("CPI", reg, 7),
            ("JPZ", "frame"),
            ("LDX", r + 2),
            ("CPI", reg, 5),
            ("JPZ", "B"),
            ("label", "A"),
            ("XORI", "MX", 3),
            ("JP", "release"),
        ],
        [
            ("label", "menu"),
            ("LDX", r + 2),
            ("CPI", reg, 5),
            ("JPZ", "B"),
            ("JPNC", "frame"),
            ("label", "A"),
            ("CPI", "MX", 3),
            ("JPZ", "start"),
            ("JP", "advance"),
        ],
    )
    # Timer underflows to 13, 14 or 15. The carry and zero flags dispatch
    # to BEAM's target, BOLT's mirror or DRIFT's automatic forward step.
    replace(
        main,
        [("FAN", "MX", 1), ("JPNZ", "jump")],
        [("CPI", "MX", 14), ("JPC", "jump"), ("JPNZ", "step")],
    )


COSTUME = [
    "....##....##....",
    "..##..####..##..",
    ".#...#.##.#...#.",
    ".#.##..##..##.#.",
    "..#..######..#..",
    "....#..##..#....",
    "...##......##...",
    "..####....####..",
]
MASK_ART = [
    "#..............#",
    "##..########..##",
    ".###..####..###.",
    "..############..",
    ".###..####..###.",
    "#..##..##..##..#",
    "....########....",
    ".....#.##.#.....",
]
SHIP = ["...##...", "..####..", "..#..#..", "..####..", "#.####.#", "##.##.##", ".######.", "...##..."]


def preset(key, profile):
    """Inputs shared between Studio and the button-only regression."""
    from . import duo

    if key not in MODELS:
        raise ValueError("Unsupported three-game preset")
    art = dict(profile, body=COSTUME) if key == "tamaotch" else dict(profile, drawing=MASK_ART)
    return dict(bank_link=True, slots=duo.trio(), player_art=SHIP, form_art=art, p1_lcd=key in MASK)

from tamakit.sites import fingerprint as _site_hash
