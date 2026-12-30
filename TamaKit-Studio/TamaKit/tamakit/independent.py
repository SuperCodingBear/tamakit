"""Optional character paths on top of exact-source Garden builds."""

from . import bases, garden, otherpets, tamaotch
from .variants import put


def angel(w, settings):
    # Leave the first two characters' common final three bytes in record 3.
    assert w[0xC20:0xC23] == w[0xC2A:0xC2D]
    put(w, 0xC20, [("JP", 0x2A), ("PSET", 11), ("JP", 0xFB)])
    put(w, 0xC0E, [("JP", 0x21)])
    # ID 14's pose table entry can set the offset itself.
    put(w, 0xA0E, [("JP", 0xFD)])
    put(w, 0xAFD, [("LBPX", 24), ("LDI", "MX", 0), ("RET",)])
    put(w, 0xCF6, [("PSET", 10), ("CALL", 16)])
    put(w, 0xBFB, [("LBPX", x) for x in settings[:3]] + [("PSET", 5), ("JP", 0xFC)])
    put(w, 0x5FC, [("LBPX", settings[3]), ("PSET", 12), ("JP", 0x77)])


def morino(w, stock, settings):
    # Move the egg one word to the right, sharing its two-word ending with the child.
    assert w[0xC16:0xC18] == w[0xC20:0xC22]
    w[0xC0F:0xC17] = w[0xC0E:0xC16]
    put(w, 0xC17, [("JP", 0x20)])
    put(w, 0xC00, [("JP", 15), ("JP", 15)])
    put(w, 0xC0E, [("JP", 0xFC)])
    w[0xCF4:0xCFC] = stock[0xCF4:0xCFC]
    put(w, 0xCFC, [("LBPX", x) for x in settings] + [("JP", 0x43)])
    put(w, 0xA0E, [("PSET", 9), ("JP", 0x9A)])
    put(w, 0x99A, [("LBPX", 0x23), ("LDI", "MX", 0), ("RET",)])
    put(
        w,
        0x1E99,
        [("LDX", 0x30), ("CPI", "MX", settings[0]), ("LDX", 0x78), ("JPZ", 0xC9), ("RETD", 0xBA)],
    )
    # Share two duplicated rule endings. Preserve entry points into shared lists.
    assert w[0xEC1:0xEC3] == w[0xEC7:0xEC9] and w[0xED5:0xED7] == w[0xEE1:0xEE3]
    w[0xEC2:0xED2] = w[0xEC3:0xED3]
    put(w, 0xEC1, [("JP", 0xC6)])
    w[0xED4:0xED6] = w[0xED3:0xED5]
    put(w, 0xED6, [("JP", 0xE1)])
    put(w, 0xED2, [("LBPX", 0xC0), ("LBPX", 0xEF)])
    for i in range(0xEEE, 0xEF6):
        w[i] -= 1


FACE = ["..####..", ".#....#.", "#.####.#", "##....##", "#.#..#.#", "#......#", ".#.##.#.", "..####.."]


def stage(w, settings, face):
    # One jump per ID and a single shared exit for records 2–9.
    records = [w[a : a + 18] for a in range(0xB5A, 0xBFA, 20)]
    targets = [0x26] + [0x5A + 19 * i for i in range(8)]
    put(w, 0xB02, [("LDI", "B", 0), ("ADDI", "A", 6), ("ADCI", "B", 0), ("LDX", 0xC0), ("JPBA",)])
    put(
        w,
        0xB07,
        [("JP", t) for t in targets + [0x16, 0x18, 0x1B, 0x1E, 0x21, 0xF4]] + [("PSET", 12), ("JP", 0)],
    )
    for i, hour in enumerate(settings[:4]):
        put(
            w,
            0xB18 + 3 * i,
            [("LBPX", 0), ("LBPX", hour // 10 * 16 + hour % 10), ("JP", targets[i + 1] + 2)],
        )
    for i, record in enumerate(records):
        a = 0xB00 + targets[i + 1]
        assert _site_hash(w[2906 + 20 * i + 18:2906 + 20 * i + 20]) == 'e9eb3130b968efb9efd0f7341bb0e7c97aafecee3be95eb4b3fdf6af69562997'
        if i == 4:
            record[13] = 0xEEB  # LDPX MX, MY stores the caller's ID (6 or 15).
        w[a : a + 19] = record + [0xF2]
    put(w, 0xBF2, [("PSET", 12), ("JP", 0x13)])
    w[0xBF4:0xBF9] = [*tamaotch._tword(settings[4], 0), *tamaotch._tword(settings[5], 0), targets[5] + 4]
    # Move the outcome dispatch down one word, giving 15 a terminal entry.
    table = w[0xA17:0xA25]
    put(w, 0xA12, [("LDI", "B", 1), ("ADDI", "A", 5), ("ADCI", "B", 0), ("JPBA",)])
    w[0xA16:0xA25] = table + [0xBF]
    assert w[0xA72:0xA76] == w[0xA76:0xA7A]
    put(w, 0xA71, [("JPC", 0x72)])
    put(w, 0xA76, [("LDI", "A", 15), ("JP", 0xBD)])
    put(w, 0xA83, [("JPZ", 0x76)])
    # Three repeated column tails leave exactly enough room for one more face.
    for a, b, n in [(0x1E63, 0x1E2F, 5), (0x1E72, 0x1E50, 7), (0x1E95, 0x1E52, 5)]:
        assert w[a : a + n] == w[b : b + n]
        put(w, a, [("JP", b & 255)])
    put(w, 0x18FD, [("PSET", 30), ("JP", 0x64)])
    put(w, 0x1E64, [("CPI", "MY", 14), ("PSET", 23), ("JPZ", 0x79), ("JP", 0x73)])
    c = garden.columns(face)
    put(w, 0x1E73, [("LBPX", x) for x in c[:5]] + [("JP", 0x96)])
    put(w, 0x1E96, [("LBPX", c[5]), ("LBPX", c[6]), ("RETD", c[7])])


DEFAULTS = {"angel": [8, 21, 53, 59], "morino": [7, 21, 52], "tamaotch": [9, 8, 7, 6, 8, 21]}


def extend(key, w, stock, settings=None, face=FACE):
    if key not in DEFAULTS:
        raise ValueError("No independent profile for this model.")
    s = DEFAULTS[key] if settings is None else settings
    if not isinstance(s, list) or len(s) != len(DEFAULTS[key]) or any(type(x) != int for x in s):
        raise ValueError("Wrong number or type of settings")
    if key == "tamaotch":
        if not all(5 <= x <= 11 for x in s[:5]) or not 17 <= s[5] <= 23:
            raise ValueError("Choose wake hours from 5 to 11.")
        stage(w, s, face)
    else:
        if not (5 <= s[0] <= 11 and 17 <= s[1] <= 23 and all(1 <= v <= 99 for v in s[2:])):
            raise ValueError("Choose wake 5–11, bedtime 17–23 and intervals 1–99.")
        if key == "angel":
            angel(w, s)
        else:
            if s[0] >= 8:
                raise ValueError("Leaf beetle wakes at 5, 6 or 7.")
            morino(w, stock, s)
    return w


def build(raw, recipe, settings=None):
    key = otherpets.identify(raw)["id"].lower()
    w = bases.words(garden.build(raw, recipe))
    return otherpets.to_bytes(extend(key, w, bases.words(raw), settings))

from tamakit.sites import fingerprint as _site_hash
