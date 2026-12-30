"""Bounded, event-driven two-row LCD programs. No raw registers or jumps in source."""

from . import vintage_games as vg, power_arcade, twin_arcade, picture_arcade, umino_menu, isa

FORMAT = "tamakit-scene/1"
ART = {
    "star": ["...##...", ".#.##.#.", "..####..", "########", "########", "..####..", ".#.##.#.", "...##..."],
    "ship": ["...##...", "...##...", "..####..", "..#..#..", "#.####.#", "########", "##.##.##", ".#....#."],
    "heart": ["........", ".##..##.", "########", "########", ".######.", "..####..", "...##...", "........"],
    "skull": ["..####..", ".######.", "##.##.##", "##.##.##", ".######.", "..#..#..", "..####..", "........"],
}
BR = {"==": "JPNZ", "!=": "JPZ", "<": "JPNC", ">=": "JPC"}


def is_scene(g):
    return isinstance(g, dict) and g.get("format") == FORMAT


def validate(g):
    import re

    if not is_scene(g) or set(g) - set("format title about vars init draw A B tick pictures".split()):
        raise ValueError("Expected tamakit-scene/1 fields")
    if not isinstance(g.get("title"), str) or not re.fullmatch("[A-Z][A-Z0-9]{0,4}", g["title"]):
        raise ValueError("Use a menu title of 1–5 uppercase letters or digits")
    if not isinstance(g.get("about", ""), str) or len(g.get("about", "")) > 500:
        raise ValueError("Invalid description")
    v = g.get("vars")
    if (
        not isinstance(v, dict)
        or not 1 <= len(v) <= 4
        or not all(
            isinstance(k, str) and re.fullmatch("[a-z][a-z0-9_]{0,15}", k) and type(n) == int and 2 <= n <= 10
            for k, n in v.items()
        )
    ):
        raise ValueError("Use 1–4 named counters with periods 2–10")

    def valid(x, limit):
        return 0 <= x < limit if type(x) == int else isinstance(x, str) and x in v and v[x] <= limit

    if not isinstance(g.get("init", {}), dict) or any(
        k not in v or type(x) != int or not valid(x, v[k]) for k, x in g.get("init", {}).items()
    ):
        raise ValueError("Initial values must be inside the counter ranges")
    if not isinstance(g.get("draw"), list) or not 1 <= len(g["draw"]) <= 8:
        raise ValueError("Draw 1–8 objects")
    for row in g["draw"]:
        if not isinstance(row, list) or len(row) != 4:
            raise ValueError("Expected [sprite or digit, value, lane, row]")
        op, val, lane, band = row
        if band not in ("top", "bottom") or not valid(lane, 4):
            raise ValueError("Use lanes 0–3 and top or bottom")
        if not (
            (op == "sprite" and isinstance(val, str) and val in ART) or (op == "digit" and valid(val, 10))
        ):
            raise ValueError("Invalid digit or sprite")
    if not isinstance(g.get("pictures", {}), dict):
        raise ValueError("Invalid pictures")
    for key, rows in g.get("pictures", {}).items():
        if (
            key not in ART
            or not isinstance(rows, list)
            or len(rows) != 8
            or any(not isinstance(x, str) or len(x) != 8 or set(x) - set("#.") for x in rows)
        ):
            raise ValueError("Use an 8 by 8 sprite override")
    count = 0

    def block(lines, depth=0):
        nonlocal count
        if not isinstance(lines, list) or depth > 6:
            raise ValueError("Use action lists nested at most six levels")
        for line in lines:
            count += 1
            if count > 64 or not isinstance(line, list) or not line:
                raise ValueError("Use up to 64 action arrays")
            if line == ["reset"]:
                continue
            if len(line) < 2 or not isinstance(line[1], str) or line[1] not in v:
                raise ValueError("Expected a declared variable")
            op, k, *args = line
            if op in ("inc", "dec") and not args:
                continue
            if op == "set" and len(args) == 1 and valid(args[0], v[k]):
                continue
            if (
                op == "if"
                and len(args) in (3, 4)
                and isinstance(args[0], str)
                and args[0] in BR
                and valid(args[1], 10)
            ):
                for arm in args[2:]:
                    block(arm, depth + 1)
                continue
            raise ValueError("Invalid action or out-of-range assignment")

    for event in ("A", "B", "tick"):
        block(g.get(event, []))
    if not (g.get("A") or g.get("B")):
        raise ValueError("Define a button action")
    return v


def _drawing(g,v,val):
    draw = []
    pics = {}
    for op, x, pos, band in g["draw"]:
        if op == "sprite":
            pics[x] = {"rows": g.get("pictures", {}).get(x, ART[x])}

        def at(i):
            return [
                "picture" if op == "sprite" else "digit",
                x if op == "sprite" else val(x),
                i * 8 + (2 if op == "digit" else 0),
                band,
            ]

        if type(pos) == int:
            draw.append(at(pos))
        else:
            draw.extend(["if", ["==", val(pos), i], [at(i)]] for i in range(v[pos]))
    return draw, pics


def arcade_beam():
    """P1/P2 arcade edition. Use the scene artwork and the full game DSL."""
    g = source()
    draw, pics = _drawing(g, validate(g), lambda x:x)
    # Sample one of the two other lanes. Never respawn on the same star.
    spawn = [
        ['set','step',['random',2]], ['add','target',1], ['add','target','step'],
        ['if',['>=','target',3],[['sub','target',3]]],
        ['add','wave',1],
        ['if',['==','wave',3],[
            ['set','wave',0],
            ['if',['>','period',3],[['sub','period',1]]]]],
        ['set','timer','period']]
    move = [['add','ship',1], ['if',['==','ship',3],[['set','ship',0]]]]
    hit = [['add','score',1],['if',['==','score',10],[['set','score',0]]],
           ['set','timer',1]]
    # Judge the displayed frame first, then advance time even on a button press.
    frame = [['clear'], *draw, ['present'], ['wait',3], ['read_keys'],
             ['if',['key','C'],[['quit']]], ['if',['idle_over'],[['exit']]],
             ['if',['key','A'],[['idle_reset'],*move],
                [['if',['key','B'],[['idle_reset'],
                    ['if',['==','ship','target'],hit,[['set','score',0]]]]]]],
             ['sub','timer',1], ['if',['==','timer',0],spawn]]
    return dict(name='scene_beam',title='BEAM',pictures=pics,
                about='A moves, B fires. Each hit moves the star. A miss clears your streak. The star speeds up every three moves.',
                vars=['ship','target','score','timer','period','wave','step'],
                start=[['start_checks'],['pet','state',5],['pet','draw'],['intro'],['idle_reset'],
                       ['set','ship',['random',3]],['set','target','ship'],['set','score',0],
                       ['set','period',6],['set','wave',0],*spawn,['loop',frame]])


def portable(g):
    """Lower to the existing P1/P2 minigame language and its picture allocator."""
    v = validate(g)
    names = {k: "v" + str(i) for i, k in enumerate(v)}

    def val(x):
        return names.get(x, x)

    def code(lines):
        out = []
        for op, *args in lines:
            if op == "reset":
                out.append(["break"])
                continue
            k, *a = args
            reg = val(k)
            if op == "set":
                out.append(["set", reg, val(a[0])])
            elif op in ("inc", "dec"):
                plus = op == "inc"
                end = v[k] - 1
                out.append(
                    [
                        "if",
                        ["==", reg, end if plus else 0],
                        [["set", reg, 0 if plus else end]],
                        [[("add" if plus else "sub"), reg, 1]],
                    ]
                )
            else:
                out.append(["if", [a[0], reg, val(a[1])], code(a[2]), code(a[3]) if len(a) > 3 else []])
        return out

    draw, pics = _drawing(g,v,val)
    events = code(g.get("tick", []))
    for key in ("B", "A"):
        if g.get(key):
            events = [["if", ["key", key], [["idle_reset"], *code(g[key])], events]]
    init = [["set", val(k), g.get("init", {}).get(k, 0)] for k in v]
    frame = [
        ["clear"],
        *draw,
        ["present"],
        ["wait", 3],
        ["read_keys"],
        ["if", ["key", "C"], [["quit"]]],
        ["if", ["idle_over"], [["exit"]]],
        *events,
    ]
    return dict(
        name="scene_" + g["title"].lower(),
        title=g["title"],
        about=g.get("about", ""),
        vars=list(names.values()),
        pictures=pics,
        start=[
            ["start_checks"],
            ["pet", "state", 5],
            ["pet", "draw"],
            ["intro"],
            ["idle_reset"],
            ["loop", [*init, ["loop", frame]]],
        ],
    )


def base(k):
    return (
        8
        if k in power_arcade.DIGI
        else {"angel": 12, "morino": 12, "tamaotch": 10, "umino": 0x260, "mothra": 0x98}[k]
    )


def assemble(k, g, *, relocate=False, stats=None, bank_gaps=None, ship=None, preserve=False):
    """Emit native instructions for one of the eleven fixed-size images."""
    from . import duo

    drift = g == duo.trio()
    if drift and bank_gaps is None:
        raise ValueError("DRIFT requires bank linking.")
    paired = drift or g == duo.source()
    if paired:
        # The engine owns the four nibbles in this exact order.
        v = ("ship", "target", "score", "clock")
        g = {
            "draw": [["digit", "score", "target", "top"], ["sprite", "ship", "ship", "bottom"]],
            "init": {"target": 2, "score": 1},
        }
    else:
        v = validate(g)
    pictures=None
    if bank_gaps is not None:
        from .bank_link import Pictures
        from .stage_link import MODELS
        if not relocate or k not in ("umino","mothra","angel","morino",*MODELS):
            raise ValueError("Unsupported bank 1 layout.")
        overrides=({"ship":ship} if ship is not None else {}) if paired else g.get("pictures",{})
        pictures=Pictures(bank_gaps,overrides,g,preserve,k in ("angel","morino",*MODELS))
    r = base(k)
    digi = k in power_arcade.DIGI
    twin = k in ("angel", "morino")
    forest = k == "morino"
    ocean = k == "umino"
    moth = k == "mothra"
    tama = k == "tamaotch"
    at = {name: r + i for i, name in enumerate(v)}

    def load(a, reg="A"):
        if type(a) == int:
            return [("LDI", reg, a)]
        if r < 16:
            return [("LDM", reg, at[a])]
        return [("LDY", at[a] & 255), ("LD", reg, "MY")]

    serial = 0

    def actions(lines):
        nonlocal serial
        out = []
        for op, *args in lines:
            serial += 1
            end = f"e{serial}"
            alt = f"n{serial}"
            if op == "reset":
                out.append(("JP", "start"))
                continue
            name, *a = args
            addr = at[name] & 255
            if op == "set":
                out.extend(
                    [("LDX", addr), ("LDI", "MX", a[0])]
                    if type(a[0]) == int
                    else [*load(a[0]), ("LDX", addr), ("LD", "MX", "A")]
                )
            if op in ("inc", "dec"):
                n = v[name]
                out += [("LDX", addr)]
                if n == 2:
                    out += [("XORI", "MX", 1)]
                elif n in (4, 8):
                    out += [("ADDI", "MX", 1 if op == "inc" else 15), ("ANDI", "MX", n - 1)]
                elif op == "dec":
                    out += [("ADDI", "MX", 15), ("JPC", end), ("LDI", "MX", n - 1), ("label", end)]
                else:
                    out += [
                        ("ADDI", "MX", 1),
                        ("CPI", "MX", n),
                        ("JPC", end),
                        ("LDI", "MX", 0),
                        ("label", end),
                    ]
            if op == "if":
                out += [("LDX", addr)]
                out += [("CPI", "MX", a[1])] if type(a[1]) == int else [*load(a[1]), ("CP", "MX", "A")]
                out += [(BR[a[0]], alt), *actions(a[2])]
                if len(a) == 4:
                    out += [("JP", end)]
                out.append(("label", alt))
                if len(a) == 4:
                    out += [*actions(a[3]), ("label", end)]
        return out

    io = 0x87 if digi else 0xD6 if forest else 0xD4 if twin else 0x81 if moth else 4 if ocean else 0xD1
    page = (
        [("CALZ", 0x1C), ("CALZ", 0x1E)]
        if ocean
        else (
            [("CALZ", 0x83)]
            if moth
            else (
                [("CALZ", 0x89)]
                if digi
                else [("CALZ", 0xCA if forest else 0xC8)] if twin else [("LDI", "B", 0), ("LDXP", "B")]
            )
        )
    )
    init = [g.get("init", {}).get(x, 0) for x in v]
    init = (
        [("LDX", r & 255)]
        + [("LBPX", a + 16 * b) for a, b in zip(init[::2], init[1::2])]
        + ([("LDI", "MX", init[-1])] if len(init) % 2 else [])
    )
    draw = []
    if ocean:
        draw = [("CALZ", 0x1C), ("CALZ", 0x1E)]
        for x in (0, 128):
            draw += [
                ("LDX", x),
                ("label", "blank" + str(x)),
                ("LBPX", 0),
                ("CPXH", 4 + x // 16),
                ("JPNZ", "blank" + str(x)),
            ]
    else:
        draw = [("CALZ", 0x4C if digi else 0x31 if forest else 0x30 if twin else 0x89 if tama else 0x3C)]
    for op, x, pos, band in g["draw"]:
        y = (4 if digi or moth else 8) if band == "bottom" else 0
        digit = op == "digit"
        lo = 4 if digit else 0
        if type(pos) == int:
            draw.append(("LDX", ((7 - y - pos if digi else y + pos) << 4) + lo))
        else:
            draw += [*load(pos), ("LDX", lo)]
            if digi:
                draw += [("XORI", "A", 7 - y)]
            elif y:
                draw += [("ORI", "A", y)]
            draw += [("LDXH", "A")]
        if pictures and not digit and x in pictures.pictures:
            if digi or tama:
                from .garden import columns
                rows=pictures.pictures[x]
                if digi:
                    rows=[row[::-1] for row in rows[::-1]]
                draw.extend(("LBPX",v) for v in columns(rows))
                continue
            # Match the native glyph routine. Interrupt vectors belong to bank 0.
            if twin: draw.append(("CALZ",9))
            draw+=pictures.draw(x)
            if twin: draw.append(("CALZ",0))
            continue
        index = list(ART).index(x) if not digit else None
        if twin:
            draw += (
                load(x) + [("LDI", "B", 0)]
                if digit
                else [("LDI", "A", index + (0 if forest else 8)), ("LDI", "B", 1)]
            ) + [("CALL", 0x7B9 if forest else 0x79E)]
        if digi:
            draw += (
                load(x) + [("CALZ", 0xF9)]
                if digit
                else [("LDI", "A", index + 2), ("CALL", 0xE13 if k.startswith("digi-v1") else 0xE15)]
            )
        if moth:
            draw += (
                load(x) + [("CALZ", 0xD8)]
                if digit
                else [("CALZ" if index == 1 else "CALL", [0xBAE, 0xDD, 0xEE9, 0xEF8][index])]
            )
        if tama:
            draw += [
                *load(x if digit else index),
                ("LDY", 0x98 if digit else 0xC2),
                ("LDI", "B", 2 if digit else 8),
                ("CALZ", 0),
            ]
        if ocean:
            draw += (
                load(x, "B") + [("CALL", 0x542)]
                if digit
                else [("LDY", [0x92, 0x96, 0x7D, 0x26][index]), ("CALL", "picture"), ("CALZ", 0x1E)]
            )
    if paired and ocean and draw[-1]==("CALZ",0x1E):
        # The ship is the last draw. The engine only uses X until next frame.
        assert draw[-1] == ("CALZ", 0x1E)
        draw.pop()
    keys = [("label", "keys"), ("CALZ", io), ("LDX", 0x40), ("LD", "A", "MX"), ("ANDI", "A", 7), ("RET",)]
    main = [("label", "start"), *page, *init]
    if ocean:
        main += [
            ("label", "frame"),
            *draw,
            ("label", "wait"),
            ("CALL", "input"),
            ("CALZ", 0x48),
            ("JPZ", "A"),
            ("CALZ", 0x4A),
            ("JPZ", "B"),
            ("LDX", 0x98),
            ("CALZ", 0xD5),
            ("JPNZ", "wait"),
            ("LDI", "MX", 5),
            *(page[:1] if paired else page),
        ]
    else:
        if digi:
            transfer = power_arcade.DIGI[k]
            display = [("JP", transfer), ("label", "resume")]
        if moth:
            display = [("CALL", 0x66A)]
        if tama:
            display = [("LDY", 0xB0), ("LDI", "B", 0), ("CALZ", 0), ("CALZ", 0x5D)]
        if twin:
            display = [("CALZ", 0x46 if forest else 0x43)]
        if digi or moth:
            display += [
                ("CALZ", io),
                ("LDX", 0x21),
                ("LD", "A", "MX"),
                ("label", "wait"),
                ("LD", "B", "MX"),
                ("XOR", "B", "A"),
                ("FAN", "B", 2),
                ("JPZ", "wait"),
            ]
        leave = 0x770 if tama else (0x6F2 if forest else 0x6E8) if twin else "leave"
        main += [
            ("label", "release"),
            ("CALL", "keys"),
            ("CPI", "A", 7),
            ("JPNZ", "release"),
            ("label", "frame"),
            *draw,
            *display,
            ("CALL", "keys"),
            ("CPI", "A", 6),
            ("JPZ", leave),
            ("LDI", "B", 0),
            ("LDXP", "B"),
        ]
        if moth:
            main += [("LDYP", "B")]
        if not paired:
            main += [("CPI", "A", 3), ("JPZ", "A"), ("CPI", "A", 5), ("JPZ", "B")]
    if paired:
        main += duo.engine(r, ocean, page)
        if relocate:
            from . import relocate as relocator
            relocator.compact(k,main,keys,r)
            if drift:
                from . import stage_link
                if k not in stage_link.MODELS:
                    raise ValueError("DRIFT requires TamaOtch or Digital Monster.")
                stage_link.drift(main,keys,k,r)
    else:
        if relocate:
            from . import relocate as relocator
            relocator.compact(k,main,keys,r,False)
        # Both button handlers leave through the same route. Share only
        # whole source actions so no branch can enter a partial condition.
        common=0
        if relocate:
            for left,right in zip(reversed(g.get("A",[])),reversed(g.get("B",[]))):
                if left!=right: break
                common+=1
        for event in ("tick", "A", "B"):
            if event != "tick":
                main += [("label", event)]
                if ocean:
                    main += [("CALL", 0x745), *page]
            lines=g.get(event,[])
            if common and event in ("A","B"):
                main+=actions(lines[:-common])
                if event=="B":
                    main.append(("JP","button_tail"))
                    continue
                main.append(("label","button_tail"))
                lines=lines[-common:]
            main += [*actions(lines), ("JP", "frame" if ocean or event == "tick" else "release")]
        # Skip redundant address loads and use flags from the preceding increment.
        for i in range(len(main) - 2, 2, -1):
            if (
                main[i][0] == "LDX"
                and main[i - 1][:2] == ("ANDI", "MX")
                and main[i - 2][:2] == ("ADDI", "MX")
                and main[i] == main[i - 3]
                and main[i + 1] == ("CPI", "MX", 0)
            ):
                del main[i : i + 2]
    if ocean:
        code = (
            umino_menu.selector(2)
            + main
            + [("label", "picture"), ("JP", 0x128C), ("label", "digit"), ("JP", 0x542)]
        )
        # Both cancellation paths must discard all three CALL return nibbles.
        reader = [
            ("label", "input"),
            ("CALZ", 0xF0),
            ("CALZ", 0xDE),
            ("JPZ", "cancel"),
            ("CALZ", 0x4C),
            ("JPZ", "cancel"),
            ("label", "back"),
            ("RET",),
        ]
        cancel = [("label", "cancel"), ("POP", "A"), ("POP", "A"), ("POP", "A"), ("JP", 0xE1D)]
        windows = [
            (0x1F7, 0x200, reader),
            (0x1DF9, 0x1E00, cancel),
            (0x126, 0x127, [("NOP5",)]),
            (0x224, 0x226, [("JP", 0xD2A)]),
            (0xD2A, 0xDA1, code),
        ]
    if twin:
        a, b = power_arcade.WINDOWS[k]
        windows = twin_arcade.title_gate(forest, a) + [(a, b, [("label", "enter")] + main + keys)]
    if tama and (paired or relocate):
        gate = picture_arcade.lesson_gate(r)
        if pictures:
            # Initialise both pages at the lesson gate. Button handlers
            # already restore XP before a restart.
            relocator.replace(gate[0][2], [("LDI", "B", r)], [("LDXP", "B")])
            relocator.replace(main, [("label","start"), *page], [("label","start")])
        windows = gate + [(0xDFA, 0xE00, keys), (0xEB2, 0xF00, main)]
    elif tama:
        # Try a single page first, then spill the smaller closed handler.
        fixed = picture_arcade.lesson_gate(r) + [(0xDFA, 0xE00, keys)]
        i = main.index(("label", "A"))
        j = main.index(("label", "B"))
        for begin, end in [(0, 0), *sorted([(i, j), (j, len(main))], key=lambda pair: pair[1] - pair[0])]:
            spill = [(0x13F5, 0x1400, main[begin:end])] if end else []
            try:
                return vg.compile_windows(
                    fixed + [(0xEB2, 0xF00, main[:begin] + main[end:])] + spill, banks=2
                )
            except ValueError as exc:
                if "chunk too small" not in str(exc):
                    raise
        raise ValueError("Game exceeds TamaOtch's lesson and diagnostic windows")
    if moth:
        gate = [
            ("label", "gate"),
            ("CPI", "MY", 4),
            ("LDI", "MY", 0),
            ("JPZ", "start"),
            ("label", "leave"),
            ("CALZ", 0xDB),
            ("RET",),
        ]
        windows = [
            (0x303, 0x305, [("CALL", "gate")]),
            (0x133, 0x134, [("NOP5",)]),
            (0x181, 0x1D4, gate + main),
            (0x1D9, 0x1DE, keys),
        ]
    if digi:
        hook, gate, exit_code, entry = twin_arcade.digital_gate(k)
        windows = [
            (hook, hook + 2, [("CALL", "gate")]),
            (0x125, 0x12A, gate),
            (0xBF3, 0xBFD, exit_code),
            (0x16E, 0x1CA, entry[:-1] + main),
            (0x1CF, 0x1DB, [("label", "normal"), ("CALZ", 0xFC), ("RET",), *keys]),
        ]
    if relocate:
        blocks,labels=relocator.pack(k, windows, stats, pictures)
    else:
        blocks, labels = duo.pack(k, windows) if paired else vg.compile_windows(windows, banks=2)
    if digi:
        blocks[transfer + (2 if k == "digi-v4" else 3)] = [isa.encode("JP", [labels["resume"] & 255])]
    return blocks, labels


def source(*, kick=False):
    import json
    from pathlib import Path

    return json.loads((Path(__file__).resolve().parents[1] / ("games/scenes/kick.json" if kick else "games/scenes/beam.json")).read_text())


def route(k):
    from . import care_arcade as ca, umino

    if k.startswith("P"):
        return None, 362, ["350:L", "351:L", "352:L", "353:M", "354.5:L", "357.5:M"]
    if k == "mothra":
        return None, 437, ["432:L", "432.8:L", "433.6:L", "434.4:R"]
    if k == "umino":
        return umino.BOOT, 614, ["601:L", "605:L", "606:L", "607:L", "608:L", "609:M", "611:L", "612.25:M"]
    boot, t, _, delay, _ = ca.route(k)
    return boot, t + delay, ca.buttons(k, t)


def check(path, k, g, *, relocate=False, labels=None):
    from . import emu

    if labels is None: _, labels = assemble(k, g,relocate=relocate)
    boot, t, presses = route(k)
    presses.extend(f"{t+n}:{key}:0.45" for n, key in [(1, "L"), (3, "M"), (6, "R")])
    run = emu.run(path, t + 10, presses, boot=boot, fetched=True)
    return all(labels[x] in run["fetched"] for x in ("start", "frame", "A", "B"))
