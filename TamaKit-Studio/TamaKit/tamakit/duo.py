"""A shared four-lane engine with a two-entry selector."""

FORMAT = "tamakit-duo/1"


def source():
    return {"format": FORMAT, "title": "BEAM + BOLT"}


def trio():
    return {"format": FORMAT, "title": "BEAM + BOLT + DRIFT"}


def engine(r):
    p = r & 255
    t = p + 1
    s = p + 2
    m = p + 3
    release = "release"
    # Timer low bits are the game ID. Subtracting four advances the
    # two-bit clock without touching the ID, even on underflow.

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


def check(path, k, *, relocated=False, compact=False, labels=None):
    """Use the stock input route, including a menu change and exit."""
    from . import emu, scene

    boot, t, presses = scene.route(k)
    if labels is None:
        labels = scene.assemble(k, source(), relocate=compact)[1]
    presses.extend((f"{t + n}:{key}:0.45" for n, key in [(0.5, "L"), (2, "M"), (4, "L"), (6, "M"), (9, "R")]))
    run = emu.run(path, t + 12, presses, boot=boot, fetched=True)
    return all((labels[x] in run["fetched"] for x in ("start", "frame", "A", "B", "slip", "step", "fire")))
