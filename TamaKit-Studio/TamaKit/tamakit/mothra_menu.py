"""Mothra game-icon extension. Leave the guessing game in states 2..7."""

from . import vintage_games as vg, graphics


def assemble(rules=None):
    rules = rules or graphics.default()
    a = [("LDX", 10), ("CPI", "MX", 4), ("JPZ", 0x2BD), ("CPI", "MX", 7), ("JPNC", 0x2F8), ("JP", 0x208)]
    cycle = [
        ("JPZ", 0x2BB),
        ("CPI", "MX", 11),
        ("JPNC", 0x208),
        ("ADDI", "MX", 1),
        ("CPI", "MX", 11),
        ("JPC", 0x2E4),
        ("LDI", "MX", 8),
        ("JP", 0x2E4),
    ]
    # States 8..A select Guess, SLOTS or 21. B..D stop one reel at a
    # time. E rolls the addend. RAM 98..9A and 51 belong to the paused game.
    # LDPXI advances once for SLOTS (0,2,4) or twice for 21 (0,0,2).
    # Only advance the suffix of reels that is still moving.
    # DB8 takes 0/3/5 for miss/pair/triple. Special triples 0 and 4
    # double as absolute happiness levels and native loss/win scores.
    core = [
        ("label", "key"),
        ("CPI", "MX", 8),
        ("JPC", "idle"),
        ("JPNZ", "choose"),
        ("LDI", "MX", 2),
        ("JP", "back"),
        ("label", "choose"),
        ("CPI", "MX", 11),
        ("JPNC", "take"),
        ("CPI", "MX", 9),
        ("LDI", "MX", 11),
        ("JPZ", "slots"),
        ("LDI", "MX", 14),
        ("label", "slots"),
        ("LDX", 0x98),
        ("LDPXI", 0),
        ("JPZ", "offset"),
        ("LDPXI", 0),
        ("label", "offset"),
        ("LBPX", rules.seed),
        ("label", "back"),
        ("JP", 0x30D),
        ("label", "take"),
        ("CPI", "MX", 14),
        ("JPZ", "add"),
        ("ADDI", "MX", 1),
        ("CPI", "MX", 14),
        ("JPC", "back"),
        ("JP", "score"),
        ("label", "screen"),
        ("CPI", "MX", 8),
        ("JPNC", "arcade"),
        ("CPI", "MX", 2),
        ("JPC", "exit"),
        ("JP", 0xD60),
        ("label", "arcade"),
        ("CPI", "MX", 11),
        ("JPNC", "spin"),
        ("CALZ", 0x3C),
        ("LDM", "A", 10),
        ("ADDI", "A", 9),
        ("LDX", 28),
        ("CALZ", 0xD8),
        ("JP", "exit"),
        ("label", "spin"),
        ("LD", "A", "MX"),
        ("LDX", 0x51),
        ("ADDI", "MX", 1),
        ("JPNC", "draw"),
        ("LDX", 0x9A),
        ("CPI", "A", 14),
        ("JPNZ", "inc"),
        *rules.advance(8),
        ("JP", "draw"),
        ("label", "inc"),
        ("ADDI", "A", 13),
        ("LDXL", "A"),
        *rules.spin(11),
        ("label", "draw"),
        ("CALZ", 0x3C),
        ("LDY", 0x98),
        ("LDX", 6),
        ("CALL", "symbol"),
        ("LDX", 26),
        ("CALL", "symbol"),
        ("LDX", 46),
        ("CALL", "symbol"),
        ("JP", "exit"),
    ]
    # All drawing calls stay in bank zero. RETD writes the last column
    # and returns directly to the next reel. 21 still needs decimal digits.
    core += [
        ("label", "symbol"),
        ("LDM", "A", 10),
        ("CPI", "A", 14),
        ("PSET", 0),
        ("JPZ", 0xD7),
        ("LDPY", "A", "MY"),
        ("CPI", "A", 2),
        ("JPC", "faces"),
        ("JPZ", 0xBAE),
        ("CPI", "A", 3),
        ("JPZ", 0xEE9),
        ("JP", "seven"),
    ]
    # 0133 must fall through even on A reset. 01D4..01D8 is live.
    fixed = [
        (0x133, 0x134, [("JPZ", 0x134)]),
        (0x181, 0x1D4, core),
        (0x1D9, 0x1DE, [("label", "faces"), ("CPI", "A", 0), ("PSET", 0), ("JPNZ", 0xDD), ("JP", 0xEF8)]),
        (0xFFD, 0x1000, [("label", "seven"), ("INCX",), ("INCX",), ("JP", 0xF40)]),
        (0x3FD, 0x400, [("label", "idle"), ("CPI", "MX", 7), ("JPZ", 0x372), ("JP", 0x30F)]),
        (0x2B5, 0x2BB, a),
        (0x2F8, 0x300, cycle),
        (0x370, 0x372, [("JP", "key")]),
        (0xD5E, 0xD60, [("JP", "screen")]),
        (0x1FE, 0x200, [("label", "exit"), ("JP", 0xD7C)]),
        (0x663, 0x664, [("LDI", "MX", 8)]),
    ]
    add = rules.add(0x98)
    # Split the BCD addition at page boundaries. PSET/JP preserve
    # carry, decimal mode and comparison flags across these short runs.
    fixed += [
        (
            0x10F9,
            0x1100,
            [
                ("label", "add"),
                *add[:5],
                ("JP", "tens"),
            ],
        ),
        (
            0x12FA,
            0x1300,
            [
                ("label", "tens"),
                *add[5:],
                ("JP", "check"),
            ],
        ),
        (0x18F9, 0x1900, [("label", "check"), ("JPC", "back"), ("INCX",), ("CPI", "MX", 0), ("JP", "units")]),
        (
            0x17F9,
            0x1800,
            [("label", "units"), ("JPZ", "back"), ("CPI", "MX", 1), ("INCX",), ("JP", "result")],
        ),
        (
            0x11FB,
            0x1200,
            [
                ("label", "result"),
                ("JPNZ", "lose"),
                ("label", "win"),
                ("LDI", "MX", 5),
                ("label", "pay"),
                ("JP", 0xDB8),
            ],
        ),
        (0x1FFC, 0x2000, [("label", "lose"), ("LDI", "MX", 0), ("JP", 0xDB8)]),
        (0x15FB, 0x1600, [("label", "triple"), ("FAN", "A", 3), ("JPNZ", "win"), ("JP", "jackpot")]),
        (0x19FC, 0x1A00, [("label", "jackpot"), ("LDX", 0x3D), ("LD", "MX", "A"), ("JP", 0xDB8)]),
        (
            0x13F5,
            0x1400,
            [
                ("label", "score"),
                ("LDX", 0x98),
                ("LDPX", "A", "MX"),
                ("LDPX", "B", "MX"),
                ("CP", "A", "B"),
                ("JPNZ", "miss"),
                ("CP", "A", "MX"),
                ("JPZ", "triple"),
                ("JP", "pair"),
            ],
        ),
        (
            0x19F4,
            0x19FC,
            [
                ("label", "miss"),
                ("CP", "A", "MX"),
                ("JPZ", "pair"),
                ("CP", "B", "MX"),
                ("JPNZ", "lose"),
                ("label", "pair"),
                ("LDI", "MX", 3),
                ("JP", 0xDB8),
            ],
        ),
    ]
    return vg.compile_windows(fixed, banks=2)


def play(path, choice, presses, seconds=466, frames=False):
    from . import emu

    keys = ["432:L", "432.8:L", "433.6:L", "434.4:M"] + ["435.2:L", "436:L"][:choice] + ["437:M"]
    return emu.run(path, seconds, keys + presses, frames=frames, shotstep=8192)["ram"]


def check(path, goal=21):
    from . import emu

    # One complete boot per check. Native runs can fork the hatched state.
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        state = tmp + "/pet"
        if not emu.WEB:
            emu.run(path, 431, save_state=state)
        for g, n in enumerate((16, 3, goal + 2)):
            keys = [f"{438+i*1.2:.2f}:M" for i in range(n)]
            if emu.WEB:
                r = play(path, g, keys, seconds=466 + int(n * 1.2))
            else:
                keys = (
                    ["432:L", "432.8:L", "433.6:L", "434.4:M"] + ["435.2:L", "436:L"][:g] + ["437:M"] + keys
                )
                r = emu.run(
                    path,
                    35 + int(n * 1.2),
                    [str(float(t.split(":")[0]) - 431) + ":" + t.split(":")[1] for t in keys],
                    boot="",
                    shotstep=8192,
                    load_state=state,
                )["ram"]
            states = "".join(x[10] for x in r if x[9] == "4")
            if not all(v in states for v in ("83456", "89BCD6", "89AE6")[g]):
                return False
        return True
