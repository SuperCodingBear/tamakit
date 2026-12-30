"""Two games in Mothra's game icon. All routines return to the stock scheduler."""

from . import emu, vintage_games


# 0A = screen, 50 = game, 51 = animation divider, 98..9A = reels or
# tens, units and last draw. 9B counts stops. After play 51 holds the prize.
def programs():
    # Both keys arrive with X pointing to 0A. Preserve the original eligibility
    # branch at 372 and restart at 2BB. C is handled by the stock engine.
    keys = [
        ("label", "key"),
        ("JPNZ", "playing"),
        ("CPI", "A", 4),
        ("JPNZ", "start"),
        ("XORI", "MY", 1),
        ("JP", 0x30D),
        ("label", "start"),
        ("LDI", "MX", 3),
        ("JP", 0x30D),
        ("label", "playing"),
        ("CPI", "MX", 4),
        ("JPNZ", 0x30F),
        ("CPI", "A", 4),
        ("JPZ", "hit"),
        ("CPI", "MY", 1),
        ("JPZ", "done"),
        ("LDY", 0x9B),
        ("ADDI", "MY", 1),
        ("CPI", "MY", 3),
        ("JPC", 0x30D),
        ("label", "done"),
        ("LDI", "MX", 5),
        ("JP", 0x30F),
        ("label", "hit"),
        ("CPI", "MY", 1),
        ("JPNZ", 0x30F),
        ("LDY", 0xA2),
        ("LD", "A", "MY"),
        ("ANDI", "A", 7),
        ("ADDI", "A", 1),
        ("LDY", 0x9A),
        ("LD", "MY", "A"),
        ("LDY", 0x99),
        ("SET", 4),
        ("ADD", "MY", "A"),
        ("LDY", 0x98),
        ("ADCI", "MY", 0),
        ("RST", 11),
        ("JP", 0x30D),
    ]
    screen = [
        ("CPI", "MX", 2),
        ("JPC", "exit"),
        ("JPZ", "menu"),
        ("CPI", "MX", 4),
        ("JPC", "init"),
        ("JPZ", "play"),
        ("CPI", "MX", 5),
        ("JPZ", "score"),
        ("CPI", "MX", 6),
        ("JPNZ", "exit"),
        ("CALZ", 0x89),
        ("LDX", 0x85),
        ("FAN", "MX", 1),
        ("JPZ", "draw"),
        ("CALZ", 0x83),
        ("LDX", 10),
        ("LDI", "MX", 7),
        ("LDX", 0x51),
        ("CPI", "MX", 0),
        ("JPZ", "sad"),
        ("CALL", 0xEBB),
        ("LDI", "A", 1),
        ("JP", "react"),
        ("label", "sad"),
        ("CALL", 0xEC5),
        ("LDI", "A", 8),
        ("label", "react"),
        ("STM", 12, "A"),
        ("CALZ", 0x57),
        ("label", "exit"),
        ("JP", 0x4E5),
        ("label", "menu"),
        ("LDX", 0x98),
        ("LBPX", 0x77),
        ("LBPX", 0x07),
        ("LDY", 0x50),
        ("CPI", "MY", 0),
        ("JPZ", "draw"),
        ("LDX", 0x98),
        ("LBPX", 0x12),
        ("LBPX", 0x0C),
        ("JP", "draw"),
        ("label", "init"),
        ("LDI", "MX", 4),
        ("LDX", 0x98),
        ("LBPX", 0),
        ("LBPX", 0),
        ("LDY", 0x50),
        ("CPI", "MY", 1),
        ("JPZ", "draw"),
        ("LDX", 0x98),
        ("LBPX", 0x54),
        ("LBPX", 0x06),
        ("label", "play"),
        ("LDY", 0x50),
        ("CPI", "MY", 1),
        ("JPZ", "limit"),
        ("LDX", 0x51),
        ("ADDI", "MX", 1),
        ("JPNC", "draw"),
        ("LDY", 0x9B),
        ("LDX", 0x98),
        ("CPI", "MY", 1),
        ("JPNC", "two"),
        ("CALL", "step"),
        ("label", "two"),
        ("INCX",),
        ("CPI", "MY", 2),
        ("JPNC", "three"),
        ("CALL", "step"),
        ("label", "three"),
        ("INCX",),
        ("CALL", "step"),
        ("JP", "draw"),
        ("label", "step"),
        ("ADDI", "MX", 1),
        ("CPI", "MX", 8),
        ("JPNZ", "ret"),
        ("LDI", "MX", 4),
        ("label", "ret"),
        ("RET",),
        ("label", "limit"),
        ("LDX", 0x98),
        ("LDPX", "A", "MX"),
        ("CPI", "A", 2),
        ("JPC", "draw"),
        ("CPI", "MX", 1),
        ("JPC", "draw"),
        *vintage_games.scoring(0x50, 0x98),
        ("LDX", 0x51),
        ("LD", "MX", "A"),
        ("LDX", 0x3D),
        ("CALZ", 0xEE),
        ("CPI", "A", 0),
        ("JPZ", "weight"),
        ("LDX", 0x65),
        ("ANDI", "MX", 13),
        ("CALZ", 0xDB),
        ("label", "weight"),
        ("CALL", 0x7D9),
        ("LDX", 10),
        ("LDI", "MX", 6),
        ("CALZ", 0x72),
        ("CALL", 0xEA8),
        ("label", "draw"),
        ("CALZ", 0x3C),
        ("LDI", "A", 0),
        ("LDYP", "A"),
        ("LDY", 0x98),
        ("LDX", 8),
        ("CALZ", 0xD7),
        ("LDX", 28),
        ("CALZ", 0xD7),
        ("LDX", 48),
        ("CALZ", 0xD7),
        ("LDY", 0x50),
        ("CPI", "MY", 1),
        ("JPNZ", "marks"),
        ("LDX", 0x4E),
        ("CALL", 0xCF8),
        ("JP", "exit"),
        ("label", "marks"),
        ("LDY", 0x9B),
        ("CPI", "MY", 1),
        ("JPC", "exit"),
        ("LDX", 0x46),
        ("CALL", 0xBAE),
        ("CPI", "MY", 2),
        ("JPC", "exit"),
        ("LDX", 0x5A),
        ("CALL", 0xBAE),
        ("JP", "exit"),
    ]
    entry = [("LDM", "A", 2), ("LDY", 0x50), ("CPI", "MX", 2)]
    return [
        (0x2B5, 0x2BB, entry + [("JP", 0x374)]),
        (0x36E, 0x372, entry + [("JP", 0x374)]),
        (0x374, 0x396, keys),
        (0xD5E, 0xDFE, screen),
    ]


def assemble():
    return vintage_games.compile_windows(programs())


def play(path, game, presses, seconds=456, frames=False):
    setup = ["430:" + v for v in "00B=3 076=0 005=0 007=0 036=0 037=0 03E=4 03D=1 062=0".split()]
    menu = ["432:L", "432.8:L", "433.6:L", "434.4:M"]
    if game == "21":
        menu.append("435.5:L")
    return emu.run(
        path,
        seconds,
        menu + ["436.5:M"] + [f"{438+i*1.5}:{key}" for i, key in enumerate(presses)],
        pokes=setup,
        frames=frames,
    )["ram"]


prize = vintage_games.prize

def check(path):
    for game, keys in [("SLOTS", "MMM"), ("21", "LLLLM")]:
        r = play(path, game, keys)
        if r[437][10] != "4" or r[437][0x50] != str(int(game == "21")):
            return False
        if game == "SLOTS" and [r[i][0x9B] for i in (439, 440)] != ["1", "2"]:
            return False
        if game == "21" and r[439][0x99] == "0":
            return False
        paid = next((row for row in r[438:] if row[10] == "6"), None)
        if not paid or r[-1][9:11] != "00":
            return False
        award = prize(game, tuple(map(int, paid[0x98:0x9B])))
        if int(paid[0x3D], 16) != min(4, 1 + award):
            return False
    return True
