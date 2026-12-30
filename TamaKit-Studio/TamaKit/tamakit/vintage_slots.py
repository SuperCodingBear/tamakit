"""Compact vintage arcade builds, restricted to known original images."""

import hashlib
from . import bases, isa, otherpets, vintage_games, mothra_arcade, umino_arcade, tamaotch_arcade

from . import duo, graphics, mothra_menu, umino_menu, care_arcade

MENUS = {"mothra": mothra_menu, "umino": umino_menu, **dict.fromkeys(care_arcade.MODELS,care_arcade)}
ARCADES = {"tamaotch": tamaotch_arcade, "mothra": mothra_arcade, "umino": umino_arcade}

DIGITAL_SHA = {
    "digi-v1": "eac3c98bf623cfcfb751b165e0707de43216b745e4abbf5621cd37e169dbb2d9",
    "digi-v1es": "b8cf00494b84a3e71b30025d848ba10f9e792e7878afb750c29a9b7b06ef6765",
    "digi-v1ja": "eae93f82b8cf6ec017a32188545fe96425f1ecf3584a74afa109a25a53c56cb9",
    "digi-v2": "9a8458c11c66d3e71a7b94bc426eb791a2404be1b8e4c925b42290a8cb3330c7",
    "digi-v3": "059df7ee74de7e26a9df9f7f9d82bcd87af4c47af180728e44f3c3d056289db3",
    "digi-v4": "3b7eae59a7469e941b6059a3c0b03123aabb13e4e7ea20bd02fabfff2320890e",
}

SHA = {
    "tamaotch": "b4eecf69ef28de62c4b4270c5773f229e1ba9591cfd6669f2d14e0adbd8e7481",
    "umino": "9142d58924afe0e122b446c605157f5ba99826c546daf949ebc57438384f9342",
    "mothra": "d90e8e2081e1fe44528a0d23a45e6542320c96a6574e5d5f8448f88a97f75a30",
    "angel": "ca00d3bfcf854cd6fc5a7d7dbf991f72cd5419a91cdd010f88d354e1bdccd2f2",
    "morino": "a956dcf287a58396f60332434184e10099e257f83610368bc8ab24d59a9d0d7e",
}

START = dict(angel=0x654, morino=0x66D)
EXIT = dict(angel=0x6E8, morino=0x6F2)
TILES = 0x91A
ART = [
    ["...#....", "..#.#...", "...#....", ".######.", ".#.#.#..", ".######.", ".#....#.", ".######."],
    ["..####..", ".######.", "##.##.##", "##.##.##", ".######.", "..#..#..", "..####..", "........"],
    ["........", "########", "#......#", "#......#", "########", "........", "########", "........"],
]


def program(model, original_words=None):
    """One shared game. Branches and ROM calls stay in bank zero."""
    forest = model == "morino"
    if forest and (original_words is None or hashlib.sha256(otherpets.to_bytes(original_words)).hexdigest()!=SHA[model]):
        raise ValueError("Compact SLOTS needs the exact local Morino input.")
    leave = EXIT[model]
    zero, one, yp = (0xCA, 0xD0, 0xD9) if forest else (0xC8, 0xCE, 0xD7)
    win, lose = (0x6F5, 0x6FA) if forest else (0x6EB, 0x6F0)
    clamp = 0xF09 if forest else 0x90D
    # A full play on Morino adds two evolution points, then takes off
    # one unit of weight, bounded by the character's own minimum.
    finish = (
        [
            ("LDX", 0x1D),
            ("ADDI", "MX", 2),
            ("JPNC", "weight"),
            ("LDI", "MX", 15),
            ("label", "weight"),
            *[("WORD",word) for word in original_words[0x6D8:0x6E0]],
        ]
        if forest
        else []
    )
    # Angel's game-only cloud shifter holds three eight-column tiles.
    # Morino instead keeps its own four native symbols and the seven.
    draw = (
        [
            ("LDI", "B", 4),
            ("ADDI", "A", 3),
            ("CPI", "A", 3),
            ("JPNZ", "glyph"),
            ("LDI", "A", 7),
            ("LDI", "B", 0),
            ("label", "glyph"),
            ("PSET", 7),
            ("JP", 0x7B9),
        ]
        if forest
        else [
            ("CPI", "A", 1),
            ("PSET", 9),
            ("JPZ", TILES),
            ("CPI", "A", 2),
            ("PSET", 9),
            ("JPZ", TILES + 8),
            ("CPI", "A", 3),
            ("PSET", 9),
            ("JPZ", TILES + 16),
            ("CPI", "A", 0),
            ("LDI", "A", 7),
            ("LDI", "B", 0),
            ("JPZ", "glyph"),
            ("LDI", "A", 12),
            ("LDI", "B", 1),
            ("label", "glyph"),
            ("PSET", 7),
            ("JP", 0x79E),
        ]
    )

    # 80..82 reels, 83 stopped count, 84..85 inactivity counter.

    p = [
        ("LDX", 0x5E),
        ("LDI", "MX", 0 if forest else 5),
        ("CALZ", 0xF7 if forest else 0xFB),
        ("CALZ", 0x31 if forest else 0x30),
        # Vertical dividers in the top half of the LCD buffer.
        *[op for x in (() if forest else (2, 22, 42, 62)) for op in [("LDX", x), ("LBPX", 0xFF)]],
        ("CALZ", zero),
        ("LDX", 0x5A),
        ("LD", "A", "MX"),
        ("ANDI", "A", 3),
        ("LDX", 0x80),
        ("LDPX", "MX", "A"),
        ("LBPX", 0x31),
        ("LBPX", 0),
        ("LDPXI", 11),
        ("CALZ", 0x18),
        ("label", "spin"),
        ("CALZ", yp),
        ("LDY", 0x83),
        ("LD", "B", "MY"),
        ("LDX", 0x80),
        ("CPI", "B", 1),
        ("JPNC", "second"),
        ("CALL", "next"),
        ("label", "second"),
        ("INCX",),
        ("CPI", "B", 2),
        ("JPNC", "third"),
        ("CALL", "next"),
        ("label", "third"),
        ("INCX",),
        ("CALL", "next"),
        ("CALZ", one),
        ("LDY", 0x80),
        ("LDX", 4),
        ("CALL", "draw"),
        ("LDX", 24),
        ("CALL", "draw"),
        ("LDX", 44),
        ("CALL", "draw"),
        ("CALZ", 0x46 if forest else 0x43),
        ("CALZ", 0x18),
        ("FAN", "B", 1),
        ("JPNZ", leave),
        ("LDX", 0x84),
        ("ADDI", "MX", 1),
        ("INCX",),
        ("ADCI", "MX", 0),
        ("JPC", leave),
        # B requests a stop. On odd random ticks the reel coasts one more
        # frame. Zero is outside the running timer range B0..FF.
        *([] if forest else [("CPI", "MX", 0), ("JPZ", "stop")]),
        ("FAN", "B", 2),
        ("JPZ", "spin"),
        *([] if forest else [("LDI", "MX", 0), ("LDX", 0x5A), ("FAN", "MX", 1), ("JPNZ", "spin")]),
        ("label", "stop"),
        ("LDX", 0x83),
        ("ADDI", "MX", 1),
        # A stopped reel gets a pointer.
        ("LDPX", "B", "MX"),
        ("LBPX", 0xB0),
        ("CALZ", one),
        ("LDX", 0x84 if forest else 0x88),
        ("CPI", "B", 1),
        ("JPZ", "mark"),
        ("LDX", 0x98 if forest else 0x9C),
        ("CPI", "B", 2),
        ("JPZ", "mark"),
        ("LDX", 0xAC if forest else 0xB0),
        ("label", "mark"),
        *(
            [("LDI", "A", 13), ("LDI", "B", 3), ("PSET", 7), ("CALL", 0x7B9)]
            if forest
            else [("LBPX", 8), ("LBPX", 12), ("LBPX", 0x3E), ("LBPX", 12), ("LBPX", 8)]
        ),
        ("CALZ", 0x49 if forest else 0x46),
        *([] if forest else [("LDY", 0x74), ("CALZ", 0xA1)]),
        ("CALZ", zero),
        ("LDX", 0x83),
        ("CPI", "MX", 3),
        ("JPNZ", "spin"),
        *finish,
        ("LDX", 32),
        ("CALZ", 0x22),
        ("CALZ", zero),
        ("label", "score"),
        ("LDX", 0x80),
        ("LDPX", "A", "MX"),
        ("LDPX", "B", "MX"),
        ("CP", "A", "B"),
        ("JPZ", "match"),
        ("CP", "A", "MX"),
        ("JPZ", "pair"),
        ("CP", "B", "MX"),
        ("JPNZ", "lose"),
        ("LD", "A", "B"),
        ("JP", "pair"),
        ("label", "match"),
        ("CP", "A", "MX"),
        ("JPNZ", "pair"),
        ("LDX", 0x41),
        ("CPI", "A", 0),
        ("JPZ", "jackpot"),
        ("CPI", "A", 2),
        ("JPZ", "bust"),
        ("ADDI", "MX", 8),
        ("JP", "win"),
        ("label", "jackpot"),
        ("LDI", "MX", 15),
        ("JP", "win"),
        ("label", "bust"),
        ("LDI", "MX", 0),
        ("JP", "lose"),
        ("label", "pair"),
        ("LDX", 0x41),
        ("CPI", "A", 2),
        ("JPZ", "penalty"),
        ("ADDI", "MX", 4),
        ("label", "win"),
        ("PSET", clamp >> 8),
        ("CALL", clamp),
        ("CALL", win),
        ("JP", leave),
        ("label", "penalty"),
        ("CPI", "MX", 4),
        ("JPC", "bust"),
        ("ADDI", "MX", 12),
        ("label", "lose"),
        ("CALL", lose),
        ("JP", leave),
        ("label", "next"),
        ("ADDI", "MX", 1),
        ("CPI", "MX", 5),
        ("JPNZ", "ret"),
        ("LDI", "MX", 0),
        ("label", "ret"),
        ("RET",),
        ("label", "draw"),
        ("LDPY", "A", "MY"),
        *draw,
    ]
    return p


def assemble(model, preserve=False, *, relocate=False, original_words=None):
    from . import scene
    if preserve==duo.source() or scene.is_scene(preserve):return scene.assemble(model,preserve,relocate=relocate)
    if graphics.is_graphic(preserve):
        rules=graphics.lower(preserve)
        if model not in MENUS: raise ValueError("Unsupported graphical target")
        return care_arcade.assemble(model,rules) if model in care_arcade.MODELS else MENUS[model].assemble(rules)
    if isinstance(preserve,dict):
        from . import digit_game
        return digit_game.assemble(model,preserve)
    if preserve=="menu":
        if model not in MENUS: raise ValueError("No in-care menu for this model.")
        return care_arcade.assemble(model) if model in care_arcade.MODELS else MENUS[model].assemble()
    if model in DIGITAL_SHA or (preserve and model != "tamaotch"):
        from . import power_arcade

        return power_arcade.assemble(model)
    if model in ARCADES:
        return ARCADES[model].assemble()
    blocks, labels = vintage_games.compile_windows([(START[model], EXIT[model], program(model,original_words))])
    if model == "angel":
        blocks[TILES] = [
            isa.encode("RETD" if j == 7 else "LBPX", [col])
            for rows in ART
            for j, col in enumerate(otherpets.cols_of(rows))
        ]
    return blocks, labels


def patch(original, edited=None, *, preserve=False, relocate=False):
    model = next(
        (k for k, h in (SHA | DIGITAL_SHA).items() if h == hashlib.sha256(original).hexdigest()), None
    )
    if not model:
        raise ValueError("The arcade needs a supported source ROM with an exact SHA-256 match.")
    words = bases.words(original)
    out = list(words if edited is None else edited)
    if relocate:
        from .relocate import validate_helpers
        validate_helpers(model,words,out)
    blocks, _ = assemble(model, preserve,relocate=relocate,original_words=words)
    label = "Graphical arcade" if graphics.is_graphic(preserve) else "Custom LCD game" if isinstance(preserve,dict) else "SLOTS"
    log = []
    for a, block in blocks.items():
        if out[a : a + len(block)] != words[a : a + len(block)]:
            raise ValueError("Another edit uses the arcade space. Remove it before adding a game.")
        for i, v in enumerate(block, a):
            if out[i] != v:
                log.append(f"word {i:04X} byte {2 * i:04X}: {out[i]:03X} -> {v:03X}  {label}")
                out[i] = v
    return out, log


def play(path, model, presses=(1.6, 3.1, 4.6), seconds=31, frames=False):
    """Accelerated hatch and healthy starting conditions for repeatable emulator checks."""
    from . import emu, morino

    forest = model == "morino"
    if forest and (original_words is None or hashlib.sha256(otherpets.to_bytes(original_words)).hexdigest()!=SHA[model]):
        raise ValueError("Compact SLOTS needs the exact local Morino input.")
    t, go = (262, 266.6) if forest else (420, 427.4)
    setup = [] if forest else ["330:210=1", "330:211=0", "330:212=0"]
    setup += [
        f"{t}:{x}"
        for x in (
            "040=8",
            "041=8",
            "042=0",
            "049=0",
            "01E=0",
            "01F=0",
            "208=0",
            "209=0",
            "201=3",
            "203=3",
            "014=B",
            "015=0",
            "01D=0",
        )
    ]
    menu = [263, 263.8, 264.6, 265.4] if forest else [425, 425.8, 426.6]
    keys = [f"{x}:L:0.1" for x in menu] + [f"{go}:M:0.12"]
    for v in presses:
        dt, key = v if isinstance(v, tuple) else (v, "M")
        keys.append(f"{go + dt:.2f}:{key}")
    return emu.run(
        path, int(go) + seconds, keys, pokes=setup, boot=morino.BOOT if forest else None, frames=frames
    )["ram"][int(go) :]


def happiness(reels, initial):
    """Expected quarter-hearts after three stops. Index 0 is seven, 2 is the hazard."""
    for symbol in range(5):
        n = reels.count(symbol)
        if n == 3:
            return 15 if symbol == 0 else 0 if symbol == 2 else min(15, initial + 8)
        if n == 2:
            return max(0, initial - 4) if symbol == 2 else min(15, initial + 4)
    return initial


def check(path, model, *, preserve=False):
    from . import scene
    if preserve==duo.source():return duo.check(path,model)
    if scene.is_scene(preserve):return scene.check(path,model,preserve)
    if graphics.is_graphic(preserve):
        rules=graphics.lower(preserve)
        if model in care_arcade.MODELS: return care_arcade.check(path,model,rules.goal)
        return model in MENUS and MENUS[model].check(path,rules.goal)
    if isinstance(preserve,dict):
        from . import digit_game
        return digit_game.check(path,model,preserve)
    if preserve=="menu":
        if model in care_arcade.MODELS: return care_arcade.check(path,model)
        return model in MENUS and MENUS[model].check(path)
    if model in DIGITAL_SHA or (preserve and model != "tamaotch"):
        from . import power_arcade

        return power_arcade.check(path)
    if model in ARCADES:
        return ARCADES[model].check(path)
    ram = play(path, model)
    stops = [int(row[0x83], 16) for row in ram]
    reels = [int(v, 16) for v in ram[8][0x80:0x83]]
    return (
        all(i in stops for i in (1, 2, 3))
        and max(reels) < 5
        and int(ram[12][0x41], 16) == happiness(reels, 8)
        and ram[-1][0x5E] == "1"
        and (model != "morino" or ram[12][0x1D] == "2")
    )
