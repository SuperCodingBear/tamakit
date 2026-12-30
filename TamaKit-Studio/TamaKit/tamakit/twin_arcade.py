"""Digital Monster stock tile dispatch.

RAM 8..A stores three reels or decimal tens, units and addend. B holds
the first moving address, B for a stopped row, C for 21 or D for hold.
"""

from . import vintage_games as vg, graphics


def digital(model, transfer, menu=False, rules=None):
    rules = rules or graphics.default()
    # The original LCD bridge always returns to 018F. Only the two
    # diagnostic handlers on either side of 01CA..01CE can be replaced.
    main = [
        ("LDI", "B", 8),
        ("JP", "start"),
        ("label", "start"),
        ("CALZ", 0x89),
        ("LDX", 8),
        ("LDPXI", 0),
        ("CPI", "B", 12),
        ("JPNZ", "seed"),
        ("LDPXI", 0),
        ("label", "seed"),
        ("LBPX", rules.seed),
        ("STM", 11, "B"),
        ("label", "release"),
        ("CALL", "keys"),
        ("CPI", "A", 7),
        ("JPNZ", "release"),
        ("label", "frame"),
        ("CALZ", 0x8D),
        ("LDX", 0),
        ("label", "blank"),
        ("LBPX", 0),
        ("CPXH", 15),
        ("JPNZ", "blank"),
        *[
            op
            for i, x in enumerate([0x70, 0x60])
            for op in [("LDM", "A", 8 + i), ("LDX", x), ("CALL", "glyph")]
        ],
        ("LDM", "B", 11),
        ("CPI", "B", 12),
        ("LDX", 0x40),
        ("JPC", "last"),
        ("LDX", 0x20),
        ("label", "last"),
        ("LDM", "A", 10),
        ("CALL", "glyph"),
        ("JP", transfer),
        ("label", "resume"),
        ("CALZ", 0x87),
        ("LDX", 0x21),
        ("LD", "A", "MX"),
        ("label", "tick"),
        ("LD", "B", "MX"),
        ("XOR", "B", "A"),
        ("FAN", "B", 2),
        ("JPZ", "tick"),
        ("CALL", "keys"),
        ("CPI", "A", 6),
        ("JPZ", 0x10E),
        ("LDM", "B", 11),
        ("CPI", "A", 3),
        ("JPZ", "switch"),
        ("CPI", "B", 11),
        ("JPZ", "frame"),
        ("CPI", "B", 13),
        ("JPZ", "frame"),
        ("CPI", "A", 5),
        ("CALZ", 0x89),
        ("LDX", 10),
        ("JPZ", "take"),
        ("CPI", "B", 12),
        ("JPNZ", "roll"),
        *rules.advance(8),
        ("JP", "frame"),
        ("label", "roll"),
        ("LDXL", "B"),
        *rules.spin(11, label="step"),
        ("JP", "frame"),
        ("label", "take"),
        ("CPI", "B", 12),
        ("JPNZ", "advance"),
        ("label", "add"),
        *rules.add(8),
        ("JPC", "release"),
        ("INCX",),
        ("CPI", "MX", 0),
        ("JPZ", "release"),
        ("label", "advance"),
        ("INCM", 11),
        ("JP", "release"),
    ]
    keys = [
        ("label", "switch"),
        ("ANDI", "B", 12),
        ("XORI", "B", 4),
        ("JP", "start"),
        ("label", "keys"),
        ("CALZ", 0x87),
        ("LDX", 0x40),
        ("LD", "A", "MX"),
        ("ANDI", "A", 7),
        ("RET",),
    ]
    glyph = [
        ("label", "glyph"),
        ("LDM", "B", 11),
        ("CPI", "B", 12),
        ("JPNC", "digit"),
        ("CPI", "A", 4),
        ("JPNZ", "pic"),
        ("LDI", "A", 7),
        ("label", "digit"),
        ("PSET", 0),
        ("JP", 0xF9),
        ("label", "pic"),
        ("ADDI", "A", 2),
        ("JP", 0xE13 if model.startswith("digi-v1") else 0xE15),
    ]
    # The successful addition falls through directly into advance.
    keys = main[-3:] + keys
    main = main[:-3]
    if menu:
        hook, gate, leave, entry = digital_gate(model)
        main = entry + main[2:]
        i = main.index(("label", "frame")) + 1
        main[i : i + 6] = [("CALZ", 0x4C)]
        i = main.index(("label", "resume"))
        j = main.index(("CALL", "keys"), i)
        main[i:j] = [
            ("label", "normal"),
            ("CALZ", 0xFC),
            ("RET",),
            ("label", "resume"),
            ("CALZ", 0x87),
            ("LDX", 0x21),
            ("label", "tick"),
            ("FAN", "MX", 1),
            ("JPZ", "tick"),
        ]
        main[main.index(("JPZ", 0x10E))] = ("JPZ", "leave")
        # The LCD bridge already selects page 1. Only its low jump byte moves.
        windows = [
            (hook, hook + 2, [("CALL", "gate")]),
            (0x125, 0x12A, gate),
            (0xBF3, 0xBFD, leave),
            (0x16E, 0x1C0, main),
            (0x1CF, 0x1DB, glyph),
            (0x1C0, 0x1CA, keys),
        ]
        blocks, labels = vg.compile_windows(windows)
        from . import isa

        blocks[transfer + (2 if model == "digi-v4" else 3)] = [isa.encode("JP", [labels["resume"] & 255])]
        return blocks, labels
    blocks, labels = vg.compile_windows([(0x16E, 0x1C0, main), (0x1CF, 0x1DB, glyph), (0x1C0, 0x1CA, keys)])
    if labels["resume"] != 0x18F or labels["advance"] != 0x1C0 or len(blocks[0x16E]) != 82:
        raise ValueError("Misaligned LCD return or result handler")
    return blocks, labels


def digital_gate(model):
    # C on the highlighted training icon. B retains the original path.
    # Guard the character and flags while using 008..00B. Icon and
    # substate 009..00A are both zero on a normal menu dismissal.
    hook = 0x302 if model == "digi-v4" else 0x303
    gate = [
        ("JP", 0x12A),
        ("label", "gate"),
        ("LDI", "MY", 0),
        ("CPI", "B", 4),
        ("JPZ", "enter"),
        ("JP", "normal"),
    ]
    leave = [
        ("label", "leave"),
        ("CALZ", 0x89),
        ("LDX", 8),
        ("POP", "MX"),
        ("INCX",),
        ("LBPX", 0),
        ("POP", "MX"),
        ("SET", 8),
        ("CALZ", 0xFC),
        ("RET",),
    ]
    entry = [
        ("label", "enter"),
        ("RST", 7),
        ("LDX", 11),
        ("PUSH", "MX"),
        ("LDX", 8),
        ("PUSH", "MX"),
        ("LDI", "B", 8),
    ]
    return hook, gate, leave, entry
