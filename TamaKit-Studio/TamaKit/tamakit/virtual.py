"""Virtual ID 16. Native 3 stays on the wire. The stage schedule selects the variant."""

from . import isa, variants
from .variants import put


def label(s):
    return ("label", s)


def a(n):
    return ("LDI", "A", n)


def cp(n):
    return ("CPI", "MX", n)


def cy(n):
    return ("CPI", "MY", n)


def x(n):
    return ("LDX", n)


def y(n):
    return ("LDY", n)


def j(s):
    return ("JP", s)


def lt(s):
    return ("JPC", s)


def ge(s):
    return ("JPNC", s)


def eq(s):
    return ("JPZ", s)


def ne(s):
    return ("JPNZ", s)


def fold_exits(program):
    """Share identical labelled LD A,n / JP local exits on one page.
    Retain the final copy, including its fall-through entry. Never move a PSET pair.
    """
    result = []
    seen = {}
    for i in range(len(program) - 1, -1, -1):
        op = program[i]
        if (
            op[0] == "label"
            and i + 2 < len(program)
            and program[i + 1][:2] == ("LDI", "A")
            and program[i + 2][0] == "JP"
            and isinstance(program[i + 2][1], str)
            and (not i or program[i - 1][0] != "PSET")
        ):
            tail = tuple(program[i + 1 : i + 3])
            if tail in seen:
                result[-2:] = [j(seen[tail])]
            else:
                seen[tail] = op[1]
        result.append(op)
    return result[::-1]


def digital(k, w, wake, bed, outcome):
    first = k.startswith("digi-v1")
    limit = 0xD5A if first else 0xD5E
    battle = 0x67 if first else 0x6B
    store = 0x18
    p = [
        a(1),
        ("STM", 11, "A"),
        ("PSET", 12),
        j(w[0xD1A] & 255),
        label("baby"),
        a(2),
        j(store),
        label("child"),
        a(4),
        ge(store),
        a(3),
        cp(0),
        ne(store),
        ("CALL", store),
        x(0x66),
        ("RETD", wake * 16 + bed),
        label("three"),
        ge("poor3"),
        x(0x67),
        cp(wake),
        eq("out" + str(outcome)),
        cy(2 if first else 3),
        label("out5"),
        a(5),
        ge("done"),
        label("out7"),
        a(7),
        j("done"),
        label("four"),
        a(11),
        ge("poor4"),
        cy(3),
        ge("out7"),
        label("out9"),
        a(8 if first else 9),
        j("done"),
        label("poor3"),
        a(11),
        x(0x32),
        cp(3),
        lt("done"),
        ("INCX",),
    ]
    if first:
        p += [cy(0), ne("high")]
    else:
        p += [cy(1), eq("low"), ge("high")]
    p += [
        y(0x34),
        cy(5),
        lt("done"),
        label("low"),
        cp(5),
        ge("done"),
        label("out6"),
        a(6),
        j("done"),
        label("high"),
        cp(7),
        ge("done"),
        label("out8"),
        a(8),
        j("done"),
        label("poor4"),
        cy(1),
        y(0x34),
    ]
    p += [eq("few"), ge("done")] if first else [ge("many")]
    p += [cy(8), lt("done"), label("few"), x(0x32), cp(4 if first else 6)]
    if first:
        p += [
            ge("many"),
            ("INCX",),
            cp(9),
            lt("done"),
            a(9),
            j("done"),
            label("many"),
            ("INCX",),
            cp(9),
            ge("done"),
        ]
    else:
        p += [
            ge("done"),
            ("INCX",),
            cp(5),
            lt("done"),
            j("out8"),
            label("many"),
            x(0x32),
            cp(6),
            lt("done"),
            ("INCX",),
            cp(5),
            ge("done"),
        ]
    p += [label("out10"), a(10), label("done"), ("CALL", battle), j(store)]
    words, labels, _ = isa.assemble(fold_exits(p), 0xD17)
    assert len(words) <= limit - 0xD17
    w[0xD17:limit] = words + [0xFDF] * (limit - 0xD17 - len(words))
    for i, name in enumerate(("baby", "child", "three", "four"), 1):
        w[0xD00 + i] = labels[name] & 255
    w[limit + 8] = 0xFDF


def moth(w, wake, bed, outcome):
    put(
        w,
        0x2F8,
        [
            a(3),
            cp(0),
            ("PSET", 13),
            ne(0x18),
            ("PSET", 13),
            ("CALL", 0x18),
            x(0x66),
            ("RETD", wake * 16 + bed),
        ],
    )
    p = [
        a(1),
        ("STM", 11, "A"),
        ("PSET", 12),
        j(0x1A),
        label("baby"),
        a(2),
        j(0x18),
        label("child"),
        a(4),
        cp(3),
        ge(0x18),
        ("PSET", 2),
        j(0xF8),
        label("three"),
        lt("low3"),
        cy(4),
        lt("mid3"),
        cp(0),
        a(7),
        eq(0x18),
        label("mid3"),
        cp(4),
        lt("eight"),
        j("ten"),
        label("low3"),
        y(0x67),
        cy(wake),
        eq({8: "eight", 9: "nine", 10: "ten"}[outcome]),
        cp(3),
        ge("ten"),
        label("eight"),
        a(8),
        j(0x18),
        label("four"),
        lt("low4"),
        cy(4),
        lt("mid4"),
        cp(2),
        lt("eight"),
        label("mid4"),
        cp(5),
        lt("nine"),
        label("ten"),
        a(10),
        j(0x18),
        label("low4"),
        cp(4),
        ge("ten"),
        label("nine"),
        a(9),
        j(0x18),
    ]
    words, labels, _ = isa.assemble(fold_exits(p), 0xD17)
    assert len(words) <= 0x3F - 0x17, len(words)
    w[0xD17 : 0xD17 + len(words)] = words
    for i, name in enumerate(("baby", "child", "three", "four"), 1):
        w[0xD00 + i] = labels[name] & 255
    w[0xD46] = 0xFDF


def apply(k, w, settings=None):
    mo = k == "mothra"
    if k not in variants.XP or len(w) != 8192 or w[0xD10] != (0x583 if mo else 0x589):
        raise ValueError("Unsupported virtual profile")
    if settings is None:
        settings = [10, 9, 9 if mo else 6]
    if not isinstance(settings, list) or len(settings) != 3 or any(type(v) != int for v in settings):
        raise ValueError("Expected three integer settings")
    wake, bed, outcome = settings
    if (
        wake not in (10, 11)
        or bed not in range(6, 12)
        or outcome not in ([8, 9, 10] if mo else [5, 6, 7, 8, 10])
    ):
        raise ValueError("Invalid virtual form settings")
    if mo:
        moth(w, wake, bed, outcome)
        read, check = 0x13F6, 0x13F7
    else:
        digital(k, w, wake, bed, outcome)
        start = {
            "digi-v1": 0x1EF0,
            "digi-v1ja": 0x1EEA,
            "digi-v1es": 0x13FC,
            "digi-v2": 0x17FB,
            "digi-v3": 0x1FF0,
            "digi-v4": 0x14EF,
        }[k]
        read, check = start + 1, 0x18F8 if k == "digi-v1es" else start + 2
    assert w[read] == (0xB3B if mo else 0xB35)
    w[read], w[check] = 0xB67, 0xDE0 + wake
    return w
