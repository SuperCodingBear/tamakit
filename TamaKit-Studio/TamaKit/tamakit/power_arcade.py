"""Boot arcade for A-only factory tests."""

from . import vintage_games as vg

WINDOWS = {}

# Bank-one LCD transfers in the second checkerboard step return to 018F.
DIGI = {"digi-v1": 0x17DC, "digi-v2": 0x12FC, "digi-v3": 0x12F8, "digi-v4": 0x12FD}
WINDOWS.update({k: (0x16E, 0x1C0) for k in DIGI})


def assemble(model, custom=None):
    start, end = WINDOWS[model]
    page = 0x87
    zero = 0x83
    io = 0x81
    display = [("CALL", 0x66A)]
    digit = [("CALZ", 0xD8)]
    x = 8
    positions = (x, x + 20, x + 40, 0x9A)
    if model in DIGI:
        page, zero, io = (0x8D, 0x89, 0x87)
        digit = [("CALZ", 0xF9)]
        display = [("PSET", DIGI[model] >> 8), ("JP", DIGI[model]), ("label", "resume")]
        positions = (0x74, 0x60, 0x44, 0x20)
    reg = "A"
    blank = [("CALZ", page), ("LDX", 0), ("label", "blank"), ("LBPX", 0), ("CPXH", 15), ("JPNZ", "blank")]
    delay = [
        ("CALZ", io),
        ("LDX", 0x21),
        ("LD", "A", "MX"),
        ("label", "tick"),
        ("LD", "B", "MX"),
        ("XOR", "B", "A"),
        ("FAN", "B", 2),
        ("JPZ", "tick"),
    ]
    if custom is not None:
        from .digit_game import link_game

        draw = [
            ("CALZ", page),
            *[op for i in range(3) for op in [("LDM", reg, 8 + i), ("LDX", positions[i]), *digit]],
            *display,
            *delay,
        ]
        glyph = []
        return link_game(model, custom, start, end, blank, draw, glyph, io, 0x10E if model in DIGI else 0x110)
    if model in DIGI:
        from . import twin_arcade

        return twin_arcade.digital(model, DIGI[model])
    main = [
        *([] if model in DIGI else [("RST", 0)]),
        ("LDI", "B", 8),
        ("JP", "clear"),
        ("label", "switch"),
        ("ANDI", "B", 12),
        ("XORI", "B", 4),
        ("label", "clear"),
        ("CALZ", zero),
        ("LDX", 8),
        ("LBPX", 0),
        ("LDPXI", 0),
        ("LD", "MX", "B"),
        *blank,
        ("label", "release"),
        ("CALL", "keys"),
        ("CPI", "A", 7),
        ("JPNZ", "release"),
        ("label", "frame"),
        ("CALZ", page),
        *[op for i in range(2) for op in [("LDM", reg, i + 8), ("LDX", positions[i]), *digit]],
        ("LDM", "B", 11),
        ("CPI", "B", 12),
        ("LDX", positions[2]),
        ("JPC", "last"),
        ("LDX", positions[3]),
        ("label", "last"),
        ("LDM", reg, 10),
        *digit,
        *display,
        *delay,
        ("CALL", "keys"),
        ("CPI", "A", 6),
        ("JPZ", 0x10E if model in DIGI else 0x110),
        ("LDM", "B", 11),
        ("CPI", "A", 3),
        ("JPZ", "switch"),
        ("CPI", "B", 11),
        ("JPZ", "frame"),
        ("CPI", "B", 13),
        ("JPZ", "frame"),
        ("CPI", "A", 5),
        ("CALZ", zero),
        ("LDX", 0),
        ("LDXL", "B"),
        ("JPZ", "take"),
        ("CPI", "B", 12),
        ("JPNZ", "roll"),
        ("LDX", 10),
        ("label", "roll"),
        ("ADDI", "MX", 1),
        ("ANDI", "MX", 7),
        ("JP", "frame"),
        ("label", "take"),
        ("CPI", "B", 12),
        ("JPNZ", "advance"),
        ("LDM", "A", 10),
        ("LDX", 9),
        ("SET", 4),
        ("ADD", "MX", "A"),
        ("LDX", 8),
        ("ADCI", "MX", 0),
        ("RST", 11),
        ("CPI", "MX", 2),
        ("JPC", "release"),
        ("INCX",),
        ("CPI", "MX", 0),
        ("JPZ", "release"),
        ("label", "advance"),
        ("INCM", 11),
        ("JP", "release"),
        ("label", "keys"),
        ("CALZ", io),
        ("LDX", 0x40),
        ("LD", "A", "MX"),
        ("ANDI", "A", 7),
        ("RET",),
    ]
    blocks, labels = vg.compile_windows([(start, end, main)])
    if model in DIGI and labels["resume"] != 0x18F:
        raise ValueError("Misaligned LCD return")
    return (blocks, labels)


def check(path):

    slots = play(path, "MMM")
    chase = play(path, "LMMMMMMMMMMMM")
    return (
        all(slots[i][11] == v for i, v in [(6, "8"), (10, "9"), (15, "A"), (20, "B")])
        and slots[20][8:12] == slots[-1][8:12]
        and chase[10][11] == "C"
        and chase[-1][11] == "D"
        and 21 <= int(chase[-1][8:10]) <= 27
    )


def play(path, keys, frames=False):
    from . import emu

    presses = ["0:L:0.6"] + [f"{2 + i * 1.2:.2f}:{k}:0.45" for i, k in enumerate(keys)]
    return emu.run(path, int(5 + 1.2 * len(keys)), presses, boot="", frames=frames, shotstep=8192)["ram"]
