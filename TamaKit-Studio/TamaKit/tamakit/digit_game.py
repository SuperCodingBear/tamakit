"""Compile bounded, user-defined LCD games directly to E0C6200 instructions."""

from . import vintage_games as vg

FORMAT = "tamakit-digits/1"
REGS = ("x", "y", "z", "s")
BRANCH = {"==": "JPNZ", "!=": "JPZ", "<": "JPNC", ">=": "JPC"}


def register_base(model):
    return 10 if model == "tamaotch" else 8


def lower(game, base):
    if (
        not isinstance(game, dict)
        or game.get("format") != FORMAT
        or set(game) - {"format", "title", "about", "init", "tick", "A", "B"}
    ):
        raise ValueError("Expected a tamakit-digits/1 game with init, tick, A and B handlers.")
    for name, limit in [("title", 48), ("about", 500)]:
        if not isinstance(game.get(name, ""), str) or len(game.get(name, "")) > limit:
            raise ValueError("Invalid " + name)
    if not game.get("title", "").strip() or not (game.get("A") or game.get("B")):
        raise ValueError("Supply a title and at least one button action.")
    init = game.get("init", [0] * 4)

    def digit(v):
        return type(v) == int and 0 <= v <= 9

    if not isinstance(init, list) or len(init) != 4 or not all(map(digit, init)):
        raise ValueError("init needs four digits from 0 to 9.")

    def addr(v):
        if v not in REGS:
            raise ValueError("Expected x, y, z or s.")
        return base + REGS.index(v)

    def load(v, r="A"):
        return ("LDI", r, v) if digit(v) else ("LDM", r, addr(v))

    count = 0

    def body(lines, depth=0):
        nonlocal count
        if depth > 8 or not isinstance(lines, list):
            raise ValueError("Expected an action list, nested at most eight levels.")
        out = []
        for line in lines:
            count += 1
            if count > 64:
                raise ValueError("Too many actions. Limit is 64.")
            if not isinstance(line, list) or not line:
                raise ValueError("Expected an action array.")
            op = line[0]
            if op == "reset" and len(line) == 1:
                out.append(("JP", "start"))
            elif op in ("set", "add", "sub") and len(line) == 3:
                _, dst, v = line
                a = addr(dst)
                if op == "set":
                    out.append(load(v))
                else:
                    out.append(("LDM", "A", a))
                    if digit(v):
                        out.append(("ADDI", "A", v if op == "add" else (-v) % 10))
                    else:
                        out.extend([load(v, "B"), ("ADD" if op == "add" else "SUB", "A", "B")])
                out.append(("STM", a, "A"))
            elif op == "if" and len(line) in (5, 6):
                _, left, cmp, right, yes, *no = line
                if not isinstance(cmp, str) or cmp not in BRANCH:
                    raise ValueError("Use ==, !=, < or >=.")
                other, end = "else" + str(count), "end" + str(count)
                out.append(("LDM", "A", addr(left)))
                if digit(right):
                    out.append(("CPI", "A", right))
                else:
                    out.extend([load(right, "B"), ("CP", "A", "B")])
                out.append((BRANCH[cmp], other))
                out.extend(body(yes, depth + 1))
                if no:
                    out.append(("JP", end))
                out.append(("label", other))
                if no:
                    out.extend(body(no[0], depth + 1))
                    out.append(("label", end))
            else:
                raise ValueError("Use set, add, sub, if or reset with the documented arguments.")
        return out

    start = []
    for v in sorted(set(init)):
        start.append(("LDI", "A", v))
        start.extend(("STM", base + i, "A") for i, x in enumerate(init) if x == v)
    return start, {k: body(game.get(k, [])) for k in ("tick", "A", "B")}


def link_game(model, game, start, end, blank, draw, glyph, io, leave, entry=None):
    init, actions = lower(game, register_base(model))
    # Direct M(n) instructions isolate the four variables from X/Y used by glyph routines.
    prefix = [
        ("label", "start"),
        ("RST", 0),
        *init,
        *blank,
        ("label", "release"),
        ("RSTD",),
        ("CALL", "keys"),
        ("CPI", "A", 7),
        ("JPNZ", "release"),
    ]
    frame = [("label", "frame"), ("RSTD",), *draw]
    if model.startswith("digi-"):
        # The bank-one LCD routine returns to a fixed address. This path contains only
        # local calls, CALZ and an explicit PSET, each exactly one word.
        padding = (
            0x18F - start - sum(op[0] != "label" for op in prefix + frame[: frame.index(("label", "resume"))])
        )
        if padding < 0:
            raise ValueError("Initial values exceed the Digital Monster LCD return window.")
        prefix += [("NOP5",)] * padding
    main = prefix + frame + [("CALL", "keys"), ("CPI", "A", 6), ("JPZ", leave), ("SETD",)]
    for name, k in [("A", 3), ("B", 5)]:
        if actions[name]:
            main.extend([("CPI", "A", k), ("JPZ", name)])
    main.extend([("label", "update"), *actions["tick"], ("JP", "frame")])
    for name in ("A", "B"):
        if actions[name]:
            main.extend([("label", name), *actions[name]])
            if main[-1][0] != "JP":
                main.append(("JP", "release"))
    main.extend(
        [
            ("label", "keys"),
            ("CALZ", io),
            ("LDX", 0x40),
            ("LD", "A", "MX"),
            ("ANDI", "A", 7),
            ("RET",),
            *glyph,
        ]
    )
    try:
        blocks, labels = vg.compile_windows((entry or []) + [(start, end, main)])
    except ValueError as e:
        import re

        m = re.search(r"(\d+) of (\d+) OVER", str(e))
        if m:
            used, capacity = map(int, m.groups())
            raise ValueError(
                f"This game needs {used} words but this area holds {capacity}. Shorten the handlers by {used-capacity} words."
            ) from None
        raise
    if model.startswith("digi-") and labels["resume"] != 0x18F:
        raise ValueError("LCD return moved")
    return blocks, labels


def assemble(model, game):
    from . import power_arcade, tamaotch_arcade

    if not isinstance(game, dict):
        raise ValueError("Expected a digit game object.")
    if model == "tamaotch":
        return tamaotch_arcade.assemble(game)
    return power_arcade.assemble(model, game)


def check(path, model, game):
    from . import emu

    _, labels = assemble(model, game)
    r = emu.run(path, 10, ["0:L:0.6", "2:L:0.4", "4:M:0.4", "7:R:0.4"], boot="", fetched=True, shotstep=8192)
    base = register_base(model)
    # The reset handler must return to normal startup after C.
    leave = (
        0x177
        if model == "tamaotch"
        else 0x114 if model == "umino" else 0x10E if model.startswith("digi-") else 0x110
    )
    return (
        leave in r["fetched"]
        and len(r["ram"]) == 40
        and all(labels[k] in r["fetched"] for k in ("frame", "update", "A", "B") if k in labels)
        and all(s[base : base + 4].isdigit() for s in r["ram"][4:27])
    )


def portable(game):
    """Translate the same inputs to the stock P1/P2 compiler's nibble operations."""
    import re

    lower(game, 8)
    title = re.sub("[^A-Z]", "", game["title"].upper())[:5] or "PLAY"
    initial = [["set", k, v] for k, v in zip(REGS, game.get("init", [0] * 4))]

    def translate(lines):
        result = []
        for op, *args in lines:
            if op == "if":
                left, cmp, right, yes, *no = args
                result.append(["if", [cmp, left, right], translate(yes), translate(no[0]) if no else []])
            elif op == "reset":
                result.append(["break"])
            elif op == "set":
                result.append(["set", *args])
            else:
                dest, value = args
                if isinstance(value, int):
                    amount = value if op == "add" else (-value) % 10
                    result.extend(
                        [
                            ["add", dest, amount],
                            ["if", ["or", [">=", dest, 10], ["<", dest, amount]], [["sub", dest, 10]]],
                        ]
                    )
                elif op == "add":
                    result.extend(
                        [
                            ["set", "limit", 9],
                            ["sub", "limit", value],
                            [
                                "if",
                                [">", dest, "limit"],
                                [["sub", dest, "limit"], ["sub", dest, 1]],
                                [["add", dest, value]],
                            ],
                        ]
                    )
                else:
                    result.append(
                        [
                            "if",
                            ["<", dest, value],
                            [["sub", dest, value], ["add", dest, 10]],
                            [["sub", dest, value]],
                        ]
                    )
        return result

    update = translate(game.get("tick", []))
    for key in ["B", "A"]:
        if game.get(key):
            update = [["if", ["key", key], [["idle_reset"], *translate(game[key])], update]]
    frame = [
        ["clear"],
        *[["digit", k, 4 + i * 10, "bottom"] for i, k in enumerate(REGS[:3])],
        ["present"],
        ["wait", 4],
        ["read_keys"],
        ["if", ["key", "C"], [["quit"]]],
        ["if", ["idle_over"], [["exit"]]],
        *update,
    ]
    return dict(
        name="lcd_" + title.lower(),
        title=title,
        about=game.get("about", ""),
        vars=[*REGS, "limit"],
        pictures={},
        start=[
            ["start_checks"],
            ["pet", "state", 5],
            ["pet", "draw"],
            ["intro"],
            ["idle_reset"],
            ["loop", [*initial, ["loop", frame]]],
        ],
    )
