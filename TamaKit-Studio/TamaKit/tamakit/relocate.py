"""Link generated LCD handlers in audited windows. Never infer free space from ROM bytes."""

from . import vintage_games as vg


def replace(code, before, after):
    offsets = [i for i in range(len(code)) if code[i : i + len(before)] == before]
    if len(offsets) != 1:
        raise ValueError("Unexpected arcade template for relocation")
    i = offsets[0]
    code[i : i + len(before)] = after


def compact(k, main, keys, r, paired=True):
    """Specialise the shared pair before addresses are assigned."""
    xp = [("LDI", "B", 0), ("LDXP", "B")]
    if k in ("angel", "morino"):
        replace(main, xp, [("CALZ", 0xCB if k == "angel" else 0xCD)])
    if k == "mothra" or k.startswith("digi-"):
        # CALZ resets both pages through A. Keep the sampled button in B instead.
        # Both stock leave paths reset A immediately.
        replace(keys, [("LD", "A", "MX"), ("ANDI", "A", 7)], [("LD", "B", "MX"), ("ANDI", "B", 7)])
        replace(
            main,
            xp + ([("LDYP", "B")] if k == "mothra" else []),
            [("CALZ", 0x83 if k == "mothra" else 0x89)],
        )
        main[:] = [("CPI", "B", op[2]) if op[:2] == ("CPI", "A") else op for op in main]
    if k == "tamaotch":
        # Stock drawing routines end in RET. They are safe only for an
        # exact match including the CALL and its position in the draw list.
        for before, after in [
            ([("LDY", 0x98), ("LDI", "B", 2), ("CALZ", 0)], ("CALL", 0x257)),
            ([("LDY", 0xB0), ("LDI", "B", 0), ("CALZ", 0)], ("CALZ", 0xCD)),
        ]:
            for i in range(len(main) - 3, -1, -1):
                if main[i : i + 3] == before:
                    main[i : i + 3] = [after]
    if not paired:
        if k == "umino":
            replace(
                main,
                [("label", "start"), ("CALZ", 0x1C), ("CALZ", 0x1E)],
                [("label", "start"), ("CALZ", 0x1C)],
            )
        return
    if r < 16:
        # An automatic tick always has a score below 10. Both paths can
        # share the ten-hit test when M(n) is directly addressable.
        s = r + 2
        replace(
            main,
            [("LDX", s), ("JPNZ", "jump"), ("label", "slip"), ("LD", "A", "MX")],
            [("JPNZ", "jump"), ("label", "slip"), ("LDM", "A", s)],
        )
        replace(
            main,
            [
                ("INCX",),
                ("ADDI", "MX", 1),
                ("CPI", "MX", 10),
                ("JPNC", "start"),
                ("label", "jump"),
                ("LD", "A", "MX"),
            ],
            [("INCM", s), ("label", "jump"), ("LDM", "A", s), ("CPI", "A", 10), ("JPNC", "start")],
        )
    else:
        # Position and score occupy consecutive nibbles in the same Y page.
        t = (r + 1) & 255
        replace(
            main,
            [("LDY", t), ("LD", "A", "MY"), ("LDX", 4), ("LDXH", "A"), ("LDY", t + 1)],
            [("LDY", t), ("LDPY", "A", "MY"), ("LDX", 4), ("LDXH", "A")],
        )
    if k == "umino":
        # Only X is used by init. Frame sets both pages again.
        replace(
            main,
            [("label", "start"), ("CALZ", 0x1C), ("CALZ", 0x1E)],
            [("label", "start"), ("CALZ", 0x1C)],
        )


def pack(k, windows, stats, pictures=None):
    windows = [(a, b, list(code)) for a, b, code in windows]
    if k == "umino":
        code = windows[-1][2]
        replace(code, [("CALL", "digit")], [("CALL", 0x542)])
        replace(code, [("label", "digit"), ("JP", 0x542)], [])
    main = max(windows, key=lambda w: len(w[2]))
    a, b, code = main
    # Move only complete, labelled handlers, with no incoming fallthrough.
    # Entry hooks, display continuations and raw jump tables stay pinned.
    if pictures:
        windows.extend(pictures.windows)
    candidates = [windows]
    # Angel reserves 1CF5 for clock evolution. TamaOtch stores a face
    # dispatcher at 13FA, leaving only five words when forms are installed.
    spill = {
        "morino": (0x16FA, 0x1700),
        "mothra": (0x10F9, 0x1100),
        "tamaotch": (0x13F5, 0x13FA),
        "umino": (0x11F5, 0x1200),
    }.get(k)
    spills = [spill] if spill else []
    if pictures:
        from .bank_link import spans

        if pictures.preserve or pictures.compact:
            spills = []
        if not pictures.compact:
            spills.extend((x, x + n) for x, n in spans(pictures.free) if n >= 3)
    for i, op in enumerate(code):
        if (
            op[0] != "label"
            or op[1] not in ("A", "B", "step", "fire", "slip", "jump", "menu", "hit")
            or not i
            or code[i - 1][0] != "JP"
        ):
            continue
        for j in range(i + 2, len(code) + 1):
            if code[j - 1] in [("label", "keys"), ("label", "picture"), ("label", "digit")]:
                break
            if code[j - 1][0] != "JP":
                continue
            if spills and j - i <= (48 if pictures else 22):
                m = i
                head = []
                if k == "umino" and code[i + 1][0] == "CALL":
                    # Keep bank-local refresh and X/Y page restoration in
                    # bank 0. Branch out only for the remaining closed tail.
                    m = i + 1
                    while m < j and code[m][0] in ("CALL", "CALZ"):
                        m += 1
                    name = "spill_" + op[1]
                    head = [("label", name)]
                tail = head + code[m:j]
                if m < j and not any(
                    x[0] in ("CALL", "CALZ", "RET", "RETD", "PSET", "JPBA") for x in tail
                ):
                    branch = [("JP", name)] if head else []
                    candidates.extend(
                        [(x, y, p[:m] + branch + p[j:] if x == a else p) for x, y, p in windows]
                        + [(*room, tail)]
                        for room in spills
                        if room[1] - room[0] >= sum(t[0] != "label" for t in tail)
                    )
            for dest, end, body in windows:
                if dest == a or body[-1][0] not in ("RET", "JP") or dest >> 8 != a >> 8:
                    continue
                if sum(x[0] != "label" for x in body + code[i:j]) > end - dest:
                    continue
                candidates.append(
                    [
                        (x, y, p[:i] + p[j:] if x == a else p + code[i:j] if x == dest else p)
                        for x, y, p in windows
                    ]
                )
    best = None
    tried = 0
    for layout in candidates:
        try:
            blocks, labels = vg.compile_windows(layout, banks=2)
        except ValueError as exc:
            if "chunk too small" in str(exc):
                continue
            raise
        tried += 1
        gaps = [
            (x + len(blocks[x]), y - x - len(blocks[x])) for x, y, _ in layout if len(blocks[x]) < y - x
        ]
        rank = (sum(map(len, blocks.values())), -max((n for _, n in gaps), default=0), len(blocks[a]))
        if best is None or rank < best[0]:
            best = rank, blocks, labels, gaps
    if best is None:
        raise ValueError("No safe arcade placement for " + k)
    rank, blocks, labels, gaps = best
    if stats is not None:
        stats.update(layouts=tried, words=rank[0], gaps=gaps)
    return blocks, labels


def measure(key, stock, words, owned, game):
    from . import scene
    from .rommap import runs

    stats = {}
    blocks, _ = scene.assemble(key, game, relocate=True, stats=stats)

    def footprint(b):
        return {i for a, body in b.items() for i in range(a, a + len(body))}

    used = footprint(blocks)
    try:
        original = footprint(scene.assemble(key, game)[0])
    except ValueError:
        original = None
    available = {i for a, n in stats["gaps"] for i in range(a, a + n)}
    available.update((original or set()) - used)
    gaps = list(runs(i for i in available - used - set(owned) if words[i] == stock[i]))
    stats.update(
        words=len(used),
        saved=len(original) - len(used) if original else None,
        gaps=gaps,
        largest=max((n for a, n in gaps), default=0),
    )
    return stats


def validate_helpers(k, stock, edited):
    """Guard shared helper bodies, even if the current edit came from another tool."""
    spans = {
        "angel": [(0xCB, 3)],
        "morino": [(0xCD, 3)],
        "mothra": [(0x83, 4)],
        "tamaotch": [(0x257, 4), (0xCD, 4)],
        "umino": [],
    }
    for a, n in spans.get(k, [(0x89, 4)]):
        if stock[a : a + n] != edited[a : a + n]:
            raise ValueError(f"Another edit changes a shared routine at {a:04X}. Disable relocation.")
