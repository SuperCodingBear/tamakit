"""Umino arcade. Keep the ocean engine's squid, input and reaction calls."""

from . import vintage_games as vg


def assemble():
    # The invisible half of the video buffer holds the three digits at
    # 260..262, stopped count at 263 and game at 264. Scroll stays zero.
    main = [
        ("CALZ", 0x15),
        ("LDX", 0x21),
        ("LBPX", 0),
        ("CALZ", 0xF4),
        ("JP", "init"),
        ("JP", "menu"),  # 218, original callback
        ("label", "init"),
        ("LDX", 0x75),
        ("CALZ", 0xCF),
        ("CALL", 0x745),
        ("label", "select"),
        ("CALZ", 0x1C),
        ("LDX", 0x60),
        ("LBPX", 0x77),
        ("LBPX", 7),
        ("LDI", "MX", 0),
        ("label", "menu"),
        ("CALL", "frame"),
        ("CALZ", 0x48),
        ("JPNZ", "confirm"),
        ("CALZ", 0x1C),
        ("LDX", 0x64),
        ("CPI", "MX", 1),
        ("JPZ", "select"),
        ("CALZ", 0xF4),
        ("LDX", 0x60),
        ("LBPX", 0x12),
        ("LDX", 0x64),
        ("LDI", "MX", 1),
        ("JP", "menu"),
        ("label", "confirm"),
        ("CALZ", 0x4A),
        ("JPNZ", "menu"),
        ("CALZ", 0x1C),
        ("LDX", 0x60),
        ("LBPX", 0),
        ("LBPX", 0),
        ("CPI", "MX", 1),
        ("JPZ", "cards"),
        ("LDX", 0x60),
        ("LBPX", 0x54),
        ("LBPX", 6),
        ("label", "spin"),
        ("CALL", "frame"),
        ("CALZ", 0x4A),
        ("JPZ", "stop"),
        ("LDX", 0x98),
        ("CALZ", 0xD5),
        ("JPNZ", "spin"),
        ("LDI", "MX", 5),
        ("CALZ", 0x1C),
        ("LDY", 0x63),
        ("CALZ", 0x1E),
        ("LDX", 0x60),
        ("CPI", "MY", 1),
        ("JPNC", "second"),
        ("CALL", "step"),
        ("label", "second"),
        ("INCX",),
        ("CPI", "MY", 2),
        ("JPNC", "third"),
        ("CALL", "step"),
        ("label", "third"),
        ("INCX",),
        ("CALL", "step"),
        ("JP", "spin"),
        ("label", "step"),
        ("ADDI", "MX", 1),
        ("ANDI", "MX", 3),
        ("ORI", "MX", 4),
        ("label", "ret"),
        ("RET",),
        ("label", "stop"),
        ("CALL", "risk"),
        ("JPZ", "squid"),
        ("CALZ", 0x1C),
        ("LDX", 0x63),
        ("ADDI", "MX", 1),
        ("CPI", "MX", 3),
        ("JPC", "spin"),
        ("JP", "finish"),
        ("label", "squid"),
        ("CALZ", 0xF4),
        ("JP", 0xF00),
        ("label", "risk"),
        ("CALL", 0x745),
        ("LDX", 2),
        ("JP", 0xDF9),
        ("label", "cards"),
        ("CALL", "frame"),
        ("CALZ", 0x4A),
        ("JPZ", "finish"),
        ("CALZ", 0x48),
        ("JPNZ", "cards"),
        ("CALL", "risk"),
        ("JPZ", "squid"),
        ("LDY", 0x92),
        ("CALZ", 0x0D),
        ("ANDI", "A", 7),
        ("ADDI", "A", 1),
        ("LDI", "B", 2),
        ("LDXP", "B"),
        ("LDX", 0x62),
        ("LD", "MX", "A"),
        ("LDX", 0x61),
        ("SET", 4),
        ("ADD", "MX", "A"),
        ("LDX", 0x60),
        ("ADCI", "MX", 0),
        ("RST", 11),
        ("CPI", "MX", 2),
        ("JPC", "cards"),
        ("INCX",),
        ("CPI", "MX", 0),
        ("JPZ", "cards"),
        ("label", "finish"),
        ("CALL", "render"),
        ("LDI", "B", 3),
        ("CALL", 0x2B4),
        ("CALZ", 0x1C),
        ("CALZ", 0x1E),
        *vg.scoring(0x64, 0x60),
        ("STM", 10, "A"),
        ("CPI", "A", 0),
        ("JPZ", "sad"),
        ("label", "more"),
        ("CALL", 0xA20),
        ("DECM", 10),
        ("JPNZ", "more"),
        ("LDI", "B", 1),
        ("JP", "react"),
        ("label", "sad"),
        ("LDI", "B", 2),
        ("label", "react"),
        ("STM", 9, "B"),
        ("CALZ", 0xF4),
        ("CALL", 0xED4),
        ("JP", 0xE1D),
    ]
    helpers = [
        ("label", "frame"),
        ("CALL", "render"),
        ("CALZ", 0xF0),
        ("CALZ", 0xDE),
        ("JPZ", "cancel"),
        ("CALZ", 0x4C),
        ("JPNZ", "back"),
        # frame has a single caller depth. Discard its three-nibble return PC
        # before using the original game exit, which returns to the icon loop.
        ("label", "cancel"),
        ("POP", "A"),
        ("POP", "A"),
        ("POP", "A"),
        ("JP", 0xE1D),
        ("label", "back"),
        ("RET",),
        ("label", "render"),
        ("CALZ", 0x1C),
        *[
            op
            for i, x in enumerate((8, 28))
            for op in [("LDX", 0x60 + i), ("LD", "B", "MX"), ("LDX", x), ("CALL", 0x542)]
        ],
        ("LDX", 0x62),
        ("LD", "B", "MX"),
        ("CPI", "B", 0),
        ("JPZ", "back"),
        ("LDX", 0x64),
        ("CPI", "MX", 1),
        ("LDX", 48),
        ("JPNZ", "digit"),
        ("LDX", 0x92),
        ("label", "digit"),
        ("JP", 0x542),
    ]
    return vg.compile_windows([(0x213, 0x2B4, main), (0x2C1, 0x2E2, helpers)])


def play(path, keys, *, squid=False, frames=False):
    """Use the real menu after hatch. Control the risk byte at each action."""
    from . import emu, umino

    buttons = ["601:L", "605:L", "606:L", "607:L", "608:L", "609:M"]
    pokes = ["600:07F=2", "600:080=0"]
    for i, key in enumerate(keys):
        t = 611 + i * 1.5
        buttons.append(f"{t}:{key}")
        if i:
            pokes.extend([f"{t}:093=0", f"{t}:094={0 if squid else 8}"])
    return emu.run(path, 635, buttons, pokes=pokes, boot=umino.BOOT, frames=frames)["ram"]


def check(path):
    for game, keys in [("SLOTS", "MMMM"), ("21", "LMLLM")]:
        r = play(path, keys)
        if r[610][0x260:0x265] != "77700" or r[-1][0x75] != "0":
            return False
        if game == "SLOTS":
            if [r[i][0x263] for i in (613, 615, 616)] != list("123"):
                return False
            digits = r[616][0x260:0x263]
        else:
            if r[612][0x260:0x265] != "21001" or r[615][0x262] == "0":
                return False
            digits = r[616][0x260:0x263]
            if int(digits[:2]) != int(r[615][0x262]) + int(digits[2]):
                return False
        if int(r[624][0x7F]) != min(4, 2 + vg.prize(game, tuple(map(int, digits)))):
            return False
    return True
