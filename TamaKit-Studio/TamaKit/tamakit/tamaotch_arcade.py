"""TamaOtch's optional power-on arcade, using the LCD diagnostic and audited gaps."""

from . import vintage_games as vg


def assemble(custom=None):
    # On reset with A held the original machine enters this routine with
    # interrupts disabled. M(A..C) are display digits. M(D) indexes the spinning
    # reel (A..C), D freezes SLOTS. E plays 21 and F freezes its total.
    init = [("LDI", "B", 0), ("LDYP", "B"), ("LDI", "A", 10), ("JP", "start")]
    if custom is not None:
        from .digit_game import link_game

        draw = [
            ("CALZ", 0x89),
            *[op for i in range(3) for op in [("LDM", "A", 10 + i), ("LDX", 8 + 20 * i), ("CALL", "digit")]],
            ("LDY", 0xB0),
            ("LDI", "B", 0),
            ("CALZ", 0),
            ("CALZ", 0x5D),
        ]
        glyph = [("label", "digit"), ("LDY", 0x98), ("LDI", "B", 2), ("CALZ", 0), ("RET",)]
        return link_game(
            "tamaotch", custom, 0xEB2, 0xF00, [], draw, glyph, 0xD1, 0x177, [(0x1FA, 0x1FF, init)]
        )
    from .picture_arcade import assemble as pictures

    return pictures("tamaotch")


def play(path, keys, frames=False):
    from . import emu

    presses = ["0:L:0.6"] + [f"{2+i*1.2:.2f}:{k}:0.45" for i, k in enumerate(keys)]
    return emu.run(path, int(5 + 1.2 * len(keys)), presses, boot="", frames=frames, shotstep=8192)["ram"]


def check(path):
    slots = play(path, "MMM")
    chase = play(path, "LMMMMMMMMMMM")
    return (
        all(slots[i][13] == v for i, v in [(6, "A"), (10, "B"), (15, "C"), (20, "D")])
        and slots[20][10:14] == slots[-1][10:14]
        and chase[10][13] == "E"
        and chase[-1][13] == "F"
        and 21 <= int(chase[-1][10:12]) <= 27
    )
