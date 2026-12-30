"""Boot arcade for A-only factory tests."""

from . import vintage_games as vg

# Exclusive end. Mothra's 1D4 is also called at 142 on ordinary boots.
WINDOWS = dict(angel=(0x23C, 0x28A), morino=(0x24F, 0x29D), mothra=(0x181, 0x1D4), umino=(0xD2A, 0xDA1))


# Bank-one LCD transfers in the second checkerboard step return to 018F.
DIGI = {
    "digi-v1": 0x17DC,
    "digi-v1ja": 0x17DC,
    "digi-v1es": 0x17DC,
    "digi-v2": 0x12FC,
    "digi-v3": 0x12F8,
    "digi-v4": 0x12FD,
}
WINDOWS.update({k: (0x16E, 0x1C0) for k in DIGI})


def assemble(model, custom=None):
    start, end = WINDOWS[model]
    forest = model == "morino"
    twin = model in ("angel", "morino")
    ocean = model == "umino"
    page = (0xD0 if forest else 0xCE) if twin else (0x1C if ocean else 0x87)
    zero = (0xCA if forest else 0xC8) if twin else (0x15 if ocean else 0x83)
    io = (0xD6 if forest else 0xD4) if twin else (4 if ocean else 0x81)
    display = [("CALZ", 0x46 if forest else 0x43)] if twin else [("CALL", 0x900 if ocean else 0x66A)]
    digit = [("CALL", "glyph")] if twin else [("CALL", 0x542)] if ocean else [("CALZ", 0xD8)]
    # M8..A are the reels, MB selects the current reel, 11 holds, 12 adds, 13 holds.
    x = 4 if twin else 8
    positions = (x, x + 20, x + 40, 0x5A if model == "mothra" else 0x98 if twin else 0x9A)
    if model in DIGI:
        page, zero, io = 0x8D, 0x89, 0x87
        digit = [("CALZ", 0xF9)]
        display = [("PSET", DIGI[model] >> 8), ("JP", DIGI[model]), ("label", "resume")]
        positions = (0x74, 0x60, 0x44, 0x20)
    reg = "B" if ocean else "A"
    # Angel and Morino have a buffer clear and a throttled LCD blit.
    # Mothra and Umino instead wait for a transition of bit 1 of F21.
    blank = (
        [("CALZ", 0x31 if forest else 0x30)]
        if twin
        else [("CALZ", page), ("LDX", 0), ("label", "blank"), ("LBPX", 0), ("CPXH", 15), ("JPNZ", "blank")]
    )
    delay = (
        []
        if twin
        else [
            ("CALZ", io),
            ("LDX", 0x21),
            ("LD", "A", "MX"),
            ("label", "tick"),
            ("LD", "B", "MX"),
            ("XOR", "B", "A"),
            ("FAN", "B", 2),
            ("JPZ", "tick"),
        ]
    )
    if custom is not None:
        from .digit_game import link_game

        draw = [
            ("CALZ", page),
            *[op for i in range(3) for op in [("LDM", reg, 8 + i), ("LDX", positions[i]), *digit]],
            *display,
            *delay,
        ]
        glyph = [("label", "glyph"), ("LDI", "B", 0), ("JP", 0x7B9 if forest else 0x79E)] if twin else []
        return link_game(
            model,
            custom,
            start,
            end,
            blank,
            draw,
            glyph,
            io,
            0x114 if ocean else 0x10E if model in DIGI else 0x110,
        )
    if twin or model in DIGI:
        from . import twin_arcade
        return twin_arcade.assemble(model) if twin else twin_arcade.digital(model,DIGI[model])
    if ocean:
        from .picture_arcade import assemble as pictures
        return pictures(model)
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
        ("JPZ", 0x114 if ocean else 0x10E if model in DIGI else 0x110),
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
    if twin:
        main.extend([("label", "glyph"), ("LDI", "B", 0), ("JP", 0x7B9 if forest else 0x79E)])
    blocks, labels = vg.compile_windows([(start, end, main)])
    if model in DIGI and labels["resume"] != 0x18F:
        raise ValueError("Misaligned LCD return")
    return blocks, labels


def check(path):
    from .tamaotch_arcade import play

    slots = play(path, "MMM")
    chase = play(path, "LMMMMMMMMMMMM")
    return (
        all(slots[i][11] == v for i, v in [(6, "8"), (10, "9"), (15, "A"), (20, "B")])
        and slots[20][8:12] == slots[-1][8:12]
        and chase[10][11] == "C"
        and chase[-1][11] == "D"
        and 21 <= int(chase[-1][8:10]) <= 27
    )
