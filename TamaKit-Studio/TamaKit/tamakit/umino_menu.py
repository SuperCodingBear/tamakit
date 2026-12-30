"""In-care Umino arcade. Intercept the chest game's initial state only."""

from . import vintage_games as vg, graphics


def assemble(rules=None):
    rules = rules or graphics.default()
    # RAM 00A holds menu choices 1..3, reel states 4..7 or 21 states 8..9.
    # The three working digits live off screen at 260..262 in the LCD buffer.
    code = selector(3) + [
        ("LDX", 0x60),
        ("LDM", "A", 10),
        ("CPI", "A", 2),
        ("JPNZ", "cards"),
        ("LBPX", rules.initial[1] << 4),
        ("LDPXI", rules.initial[2]),
        ("LDI", "A", 4),
        ("JP", "start"),
        ("label", "cards"),
        ("LDI", "A", 8),
        ("label", "start"),
        ("STM", 10, "A"),
        ("label", "frame"),
        ("CALZ", 0x1C),
        ("LDX", 0),
        ("label", "clear"),
        ("LBPX", 0),
        ("CPXH", 4),
        ("JPNZ", "clear"),
        *[
            op
            for i in range(3)
            for op in [("LDX", 0x60 + i), ("LD", "B", "MX"), ("LDX", 4 + 20 * i), ("CALL", "glyph")]
        ],
        ("LDM", "A", 10),
        ("CPI", "A", 9),
        ("JPZ", "hold"),
        ("label", "wait"),
        ("CALL", "input"),
        ("CALZ", 0x4A),
        ("JPZ", "take"),
        ("LDX", 0x98),
        ("CALZ", 0xD5),
        ("JPNZ", "wait"),
        ("LDI", "MX", 5),
        ("CALZ", 0x1C),
        ("LDX", 0x62),
        ("LDM", "A", 10),
        ("CPI", "A", 8),
        ("JPC", "slots"),
        *rules.advance(8),
        ("JP", "frame"),
        ("label", "slots"),
        ("ADDI", "A", 12),
        ("LDXL", "A"),
        *rules.spin(3),
        ("JP", "frame"),
        ("label", "take"),
        ("CALL", 0x745),
        ("LDM", "A", 10),
        ("CPI", "A", 8),
        ("JPZ", "add"),
        ("INCM", 10),
        ("CPI", "A", 6),
        ("JPC", "wait"),
        ("label", "hold"),
        ("CALL", "input"),
        ("CALZ", 0x4A),
        ("JPNZ", "hold"),
        ("JP", "first"),
        ("label", "input"),
        ("CALZ", 0xF0),
        ("CALZ", 0xDE),
        ("JPZ", "cancel"),
        ("CALZ", 0x4C),
        ("JPNZ", "back"),
        ("label", "cancel"),
        ("POP", "A"),
        ("JP", "leave"),
        ("label", "back"),
        ("RET",),
        ("label", "glyph"),
        ("LDM", "A", 10),
        ("CPI", "A", 8),
        ("JPC", "art"),
        ("CPXH", 2),
        ("JPNZ", "digit"),
        ("LDX", 0x9A),
        ("JP", "digit"),
        ("label", "art"),
    ]
    code += [
        ("CPI", "B", 4),
        ("JPNZ", "picture"),
        ("LDI", "B", 7),
        ("label", "digit"),
        ("JP", 0x542),
        ("label", "picture"),
        ("LDY", 0x92),
        ("CALZ", 0xC4),
        ("JP", 0x128C),
    ]
    # Decimal carry crosses a window boundary. Cancellation drops the three
    # return nibbles from CALL input before entering the original chest exit.
    add = [
        ("label", "add"),
        ("CALZ", 0x1C),
        *rules.add(0x60),
        ("JPC", "frame"),
        ("INCX",),
        ("CPI", "MX", 0),
        ("JPZ", "frame"),
        ("JP", "done"),
    ]
    return vg.compile_windows(
        [
            (0x126, 0x127, [("NOP5",)]),
            (0x224, 0x226, [("JP", 0xD2A)]),
            (0xD2A, 0xDA1, code),
            (0x1F7, 0x200, add[:8] + [("JP", "carry")]),
            (0x11F5, 0x1200, [("label", "carry")] + add[8:]),
            (0x1DF9, 0x1DFC, [("label", "done"), ("INCM", 10), ("JP", "frame")]),
            (0x1DFC, 0x1E00, [("label", "leave"), ("POP", "A"), ("POP", "A"), ("JP", 0xE1D)]),
        ],
        banks=2,
    )


def check(path, goal=21):
    """Exercise each menu entry after normal hatch, without editing care RAM."""
    from . import emu, umino
    from tempfile import TemporaryDirectory

    intro = ["601:L", "605:L", "606:L", "607:L", "608:L", "609:M"]
    with TemporaryDirectory() as tmp:
        state = tmp + "/menu"
        if not emu.WEB:
            emu.run(path, 610, intro, boot=umino.BOOT, save_state=state)

        def play(seq):
            duration = max(18, int(len(seq) * 1.25) + 4)
            start = 610 if emu.WEB else 0
            buttons = [f"{start+1+i*1.25}:{key}" for i, key in enumerate(seq)]
            if emu.WEB:
                return emu.run(path, 610 + duration, intro + buttons, boot=umino.BOOT, shotstep=8192)["ram"][
                    2440:
                ]
            return emu.run(path, duration, buttons, boot="", load_state=state, shotstep=8192)["ram"]

        again = play("LMMRLLMLM")
        chest = play("M")
        slots = play("LMMMMMR")
        cards = play("LL" + "M" * (goal + 2))
        return (
            any(row[0x75] == "2" for row in chest)
            and any(row[10] == "5" for row in again[:21])
            and any(row[10] == "1" for row in again[30:41])
            and any(row[10] == "4" for row in again[46:])
            and all(n in [row[10] for row in slots] for n in "124567")
            and any(row[10] == "1" for row in slots[31:])
            and any(row[10] == "9" and graphics.terminal(row[0x260:0x262], goal) for row in cards)
        )


def selector(count):
    return [
        ("LDX", 0x21),
        ("LBPX", 0),
        ("label", "first"),
        ("LDI", "A", 1),
        ("label", "select"),
        ("STM", 10, "A"),
        ("CALZ", 0xF4),
        ("LDM", "B", 10),
        ("LDX", 28),
        ("CALL", "digit"),
        ("label", "menu"),
        ("CALL", "input"),
        ("CALZ", 0x48),
        ("JPNZ", "confirm"),
        ("INCM", 10),
        ("LDM", "A", 10),
        ("CPI", "A", count + 1),
        ("JPZ", "first"),
        ("JP", "select"),
        ("label", "confirm"),
        ("CALZ", 0x4A),
        ("JPNZ", "menu"),
        ("LDM", "A", 10),
        ("CPI", "A", 1),
        ("JPZ", 0xE00),
        ("CALL", 0x745),
        ("CALZ", 0xF4),
    ]
