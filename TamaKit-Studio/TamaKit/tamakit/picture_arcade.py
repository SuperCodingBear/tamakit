"""Two power-on games, sharing the stock picture writers and LCD refresh."""

from . import vintage_games as vg, graphics


def assemble(model, menu=False, rules=None):
    rules = rules or graphics.default()
    if model not in ("umino", "tamaotch"):
        raise ValueError("Unknown picture arcade")
    ocean = model == "umino"
    r = 8 if ocean else 10
    # Three adjacent nibbles hold reels or tens, units and draw.
    # The mode is the active address, then hold, play 21, hold 21.
    mode = r + 3
    chase = r + 4
    io = 4 if ocean else 0xD1

    fixed = []
    if ocean:
        init = [("RST", 0), ("LDI", "B", r), ("JP", "start")]
        clear = [("CALZ", 0x1C), ("LDX", 0), ("label", "blank"), ("LBPX", 0), ("CPXH", 15), ("JPNZ", "blank")]
        display = [
            ("CALL", 0x900),
            ("CALZ", io),
            ("LDX", 0x21),
            ("LD", "A", "MX"),
            ("label", "tick"),
            ("LD", "B", "MX"),
            ("XOR", "B", "A"),
            ("FAN", "B", 2),
            ("JPZ", "tick"),
        ]
        # 128C calls the address in Y on page 12 and returns through 0EFD.
        glyph = [("label", "glyph"), ("LDM", "A", mode), ("CPI", "A", chase), ("JPNC", 0x542)]
        for i, addr in enumerate([0x92, 0x96, 0x7D, 0x26]):
            glyph += [("LDY", addr), ("CPI", "B", i), ("JPZ", "picture")]
        glyph += [("LDI", "B", 7), ("INCX",), ("INCX",), ("JP", 0x542), ("label", "picture"), ("JP", 0x128C)]
    else:
        fixed.append((0x1FA, 0x200, [("LDI", "B", 0), ("LDYP", "B"), ("LDI", "B", r), ("JP", "start")]))
        init = []
        clear = [("CALZ", 0x89)]
        display = [("LDY", 0xB0), ("LDI", "B", 0), ("CALZ", 0), ("CALZ", 0x5D)]
        # Bank bridge CALZ 0 takes a page in B and offset in Y.
        glyph = [
            ("label", "glyph"),
            ("LDM", "B", mode),
            ("CPI", "B", chase),
            ("LDY", 0xC2),
            ("LDI", "B", 8),
            ("JPC", "paint"),
            ("LDY", 0x98),
            ("LDI", "B", 2),
            ("label", "paint"),
            ("CALZ", 0),
            ("RET",),
        ]
    reg = "B" if ocean else "A"
    keys = [("label", "keys"), ("CALZ", io), ("LDX", 0x40), ("LD", "A", "MX"), ("ANDI", "A", 7), ("RET",)]
    if ocean:
        zero = [("CALZ", 0x15)]
        reset = [
            *zero,
            ("LDX", r),
            ("CPI", "B", chase),
            ("JPZ", "decimal"),
            ("LBPX", 0x20),
            ("JP", "seed"),
            ("label", "decimal"),
            ("LBPX", 0),
            ("label", "seed"),
            ("LDPXI", 4),
            ("LD", "MX", "B"),
        ]
        cursor = [*zero, ("LDX", 0), ("LDXL", "B")]
        axis = "X"
    else:
        # Seed staggered reels 0,2,4 or a zero total with a 2 below it.
        # Write mode last because the longer path steps through it.
        reset = [
            ("LDY", r),
            ("LDPYI", 0),
            ("CPI", "B", chase),
            ("JPNZ", "seed"),
            ("LDPYI", 0),
            ("label", "seed"),
            ("LDPYI", rules.initial[1]),
            ("LDI", "MY", rules.initial[2]),
            ("STM", mode, "B"),
        ]
        cursor = [("LDY", 0), ("LDYL", "B")]
        axis = "Y"
    mem = "M" + axis
    add = [
        ("label", "add"),
        *rules.add(r, axis),
    ]
    check = [("label", "check"), ("JPC", "release"), ("INC" + axis,), ("CPI", mem, 0)]
    finish = [
        ("label", "finish"),
        ("JPZ", "release"),
        ("label", "advance"),
        ("INCM", mode),
        ("JP", "release"),
    ]
    switch = (
        [("ANDI", "B", 12), ("XORI", "B", 4)]
        if ocean
        else [("CPI", "B", chase), ("LDI", "B", r), ("JPNC", "start"), ("LDI", "B", chase)]
    )
    main = init + [
        ("label", "switch"),
        *switch,
        ("label", "start"),
        *reset,
        ("label", "release"),
        ("CALL", "keys"),
        ("CPI", "A", 7),
        ("JPNZ", "release"),
        ("label", "frame"),
        *clear,
        *[op for i in range(2) for op in [("LDM", reg, r + i), ("LDX", 4 + i * 20), ("CALL", "glyph")]],
        ("LDM", "B", mode),
        ("CPI", "B", chase),
        ("LDX", 44),
        ("JPC", "last"),
        ("LDX", 0x9A),
        ("label", "last"),
        ("LDM", reg, r + 2),
        ("CALL", "glyph"),
        *display,
        ("CALL", "keys"),
        ("CPI", "A", 6),
        ("JPZ", 0x114 if ocean else 0x177),
        ("LDM", "B", mode),
        ("CPI", "A", 3),
        ("JPZ", "switch"),
        ("CPI", "B", mode),
        ("JPZ", "frame"),
        ("CPI", "B", chase + 1),
        ("JPZ", "frame"),
        ("CPI", "A", 5),
        *cursor,
        ("JPZ", "take"),
        ("CPI", "B", chase),
        ("JPNZ", "roll"),
        ("LD" + axis, r + 2),
        *rules.advance(8, axis),
        ("JP", "frame"),
        *rules.spin(mode, axis),
        ("JP", "frame"),
        ("label", "take"),
        ("CPI", "B", chase),
        ("JPNZ", "advance"),
    ]
    if ocean:
        main += add + check + finish + glyph + keys
        return vg.compile_windows([(0xD2A, 0xDA1, main)], banks=2)
    if menu:
        # A past the third lesson opens the arcade. The first A wraps
        # 2 to 0. The next two steps select 1 and then the arcade. C uses the stock lesson cancellation.
        fixed = lesson_gate(r)
        main[main.index(("JPZ", 0x177))] = ("JPZ", 0x770)
    main += [("JP", "add"), *glyph]
    fixed += [(0xEB2, 0xF00, main), (0xDFA, 0xE00, keys)]
    # Cross-bank fragments only jump. CALL and RET cannot change banks.
    return vg.pack_closed(
        fixed,
        [add + [("JP", "check")], check + [("JP", "finish")], finish],
        [(0x13F5, 0x1400), (0x1CF9, 0x1D00), (0x18FB, 0x1900), (0x1DFC, 0x1E00)],
    )


def lesson_gate(r):
    fixed = [
        (
            0x1F6,
            0x200,
            [
                ("RET",),
                ("label", "entry"),
                ("JPZ", "arcade"),
                ("LDI", "MX", 0),
                ("JP", 0x737),
                ("label", "arcade"),
                ("LDI", "B", 0),
                ("LDYP", "B"),
                ("LDI", "B", r),
                ("JP", "start"),
            ],
        ),
        (0x734, 0x737, [("CPI", "MX", 2), ("JPNC", "entry")]),
    ]
    return fixed
