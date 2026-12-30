"""A shared four-lane engine with a two-entry selector."""

FORMAT = "tamakit-duo/1"


def source():
    return {"format": FORMAT, "title": "BEAM + BOLT"}


def trio():
    return {"format": FORMAT, "title": "BEAM + BOLT + DRIFT"}


def engine(r, ocean, page):
    p = r & 255
    t = p + 1
    s = p + 2
    m = p + 3
    release = "frame" if ocean else "release"
    refresh = [("CALL", 0x745), *page[:1]] if ocean else []
    # Timer low bits are the game ID. Subtracting four advances the
    # two-bit clock without touching the ID, even on underflow.
    # Share the menu test and button dispatch outside Umino's stock scanner.
    if ocean:
        entry = [("label", "tick"), ("LDX", m), ("CPI", "MX", 0), ("JPZ", "frame")]
        menu = [
            ("label", "A"),
            *refresh,
            ("LDX", m),
            ("CPI", "MX", 0),
            ("JPNZ", "step"),
            ("LDX", s),
            ("XORI", "MX", 3),
            ("JP", release),
            ("label", "B"),
            *refresh,
            ("LDX", m),
            ("CPI", "MX", 0),
            ("JPNZ", "fire"),
        ]
    else:
        entry = [
            ("LDX", m),
            ("CPI", "MX", 0),
            ("JPZ", "menu"),
            ("CPI", "A", 3),
            ("JPZ", "step"),
            ("CPI", "A", 5),
            ("JPZ", "fire"),
            ("label", "tick"),
        ]
        menu = [
            ("label", "menu"),
            ("CPI", "A", 7),
            ("JPZ", "frame"),
            ("LDX", s),
            ("CPI", "A", 5),
            ("JPZ", "B"),
            ("label", "A"),
            ("XORI", "MX", 3),
            ("JP", release),
            ("label", "B"),
        ]
    return entry + [
        ("ADDI", "MX", 12),
        ("JPC", "frame"),
        ("FAN", "MX", 1),
        ("LDX", s),
        ("JPNZ", "jump"),
        # Alternate diagonal pairs and mirror pairs with each successful turn.
        ("label", "slip"),
        ("LD", "A", "MX"),
        ("ORI", "A", 2),
        ("LDX", p),
        ("XOR", "MX", "A"),
        ("JP", "wrap"),
        ("label", "step"),
        ("LDX", p),
        ("label", "advance"),
        ("ADDI", "MX", 1),
        ("label", "wrap"),
        ("ANDI", "MX", 3),
        ("JP", release),
        *menu,
        *([("LDX", s)] if ocean else []),
        ("LD", "A", "MX"),
        ("LDPXI", 0),
        ("LD", "MX", "A"),
        ("JP", release),
        ("label", "fire"),
        ("LDX", p),
        ("LDPX", "A", "MX"),
        ("CP", "A", "MX"),
        ("JPNZ", "start"),
        ("label", "hit"),
        ("INCX",),
        ("ADDI", "MX", 1),
        ("CPI", "MX", 10),
        ("JPNC", "start"),
        # Both the hit and automatic BEAM tick move the digit by an odd stride.
        ("label", "jump"),
        ("LD", "A", "MX"),
        ("ORI", "A", 1),
        ("LDX", t),
        ("ADD", "MX", "A"),
        ("JP", "wrap"),
    ]


def pack(k, windows):
    """Keep one page when possible. Otherwise link each closed handler in
    each audited gap, counting far jumps on both sides of the move."""

    from . import vintage_games as vg

    try:
        return vg.compile_windows(windows, banks=2)
    except ValueError as e:
        if "chunk too small" not in str(e):
            raise
    if k.startswith("digi-"):
        raise ValueError("Digital Monster arcade exceeds its diagnostic window")
    holes = {
        "angel": [(0x1CF5, 0x1D00)],
        "morino": [(0x16FA, 0x1700), (0x1FFB, 0x2000), (0xCFC, 0xD00)],
        "mothra": [(0x10F9, 0x1100), (0x12FA, 0x1300), (0x18F9, 0x1900)],
        "tamaotch": [(0x13F5, 0x1400)],
        "umino": [(0x11F5, 0x1200)],
    }
    best = None
    a, b, code = max(windows, key=lambda x: len(x[2]))
    fixed = [w for w in windows if w[0] != a]
    for name in ("jump", "hit", "fire", "step", "slip", "B", "A", "menu"):
        if ("label", name) not in code:
            continue
        i = code.index(("label", name))
        if code[i - 1][0] != "JP":
            continue
        for j in range(i + 2, len(code) + 1):
            if code[j - 1][0] != "JP":
                continue
            if j - i > 17:
                break
            for lo, hi in holes[k]:
                try:
                    blocks, labels = vg.compile_windows(
                        fixed + [(a, b, code[:i] + code[j:]), (lo, hi, code[i:j])], banks=2
                    )
                except ValueError:
                    continue
                rank = sum(map(len, blocks.values()))
                if best is None or rank < best[0]:
                    best = rank, blocks, labels
    if not best:
        raise ValueError(f"No safe placement for BEAM and BOLT on {k}")
    return best[1:]


def check(path, k, *, relocated=False, compact=False, labels=None):
    """Use the stock input route, including a menu change and exit."""
    from . import emu, scene

    boot, t, presses = scene.route(k)
    if labels is None: labels = scene.assemble(k, source(),relocate=compact)[1]
    if relocated and not compact and k == "angel":
        labels = dict(labels, B=0x1efb)
    presses.extend(f"{t+n}:{key}:0.45" for n, key in [(0.5, "L"), (2, "M"), (4, "L"), (6, "M"), (9, "R")])
    run = emu.run(path, t + 12, presses, boot=boot, fetched=True)
    return all(labels[x] in run["fetched"] for x in ("start", "frame", "A", "B", "slip", "step", "fire"))
