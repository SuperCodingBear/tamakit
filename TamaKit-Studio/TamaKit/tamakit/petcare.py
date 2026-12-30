"""Care and game rules of the mapped pets, edited in place (docs/CARE_RULES.md). The kit ships no dump.

Two kinds of value, both constants in the game's own code or tables:
  rules  one value for the whole game (hours sick before death, wins a game needs ...)
  chars  one value per character (wake and bed hours, stomach size ...); characters whose paths end in the same word
         share a value, and an edit changes all of them
A pet's engine gives rules(W) and chars(W): where each value is, found by code shape or by running the game's own
arrival code on the kit's CPU, never assumed. Every rule has a scenario (scenario()) that plays it in the emulator one
step below its number, where nothing may happen, and at it. Values are stored as cells: (address, part), part one of
'lo' / 'hi' (a nibble), 'byte' (binary), 'bcd' (two decimal digits), 'hi3' (bits 4-6; bit 7 is a flag and is kept),
'left' (16 less the low nibble: the digits a "digit is at least n" test lets through)."""

import re
from . import bases
from .cpu6200 import Cpu


class CareError(Exception):
    pass


# ---------------------------------------------------------------------------------------------------- cells
def cell_get(W, cell):
    a, part = cell
    w = W[a]
    return {
        "lo": w & 0xF,
        "hi": w >> 4 & 0xF,
        "hi3": w >> 4 & 7,
        "byte": w & 0xFF,
        "left": 16 - (w & 0xF),
        "bcd": (w >> 4 & 0xF) * 10 + (w & 0xF),
    }[part]


def cell_set(W, cell, v):
    a, part = cell
    w = W[a]
    if part == "lo":
        n = (w & 0xFF0) | v
    elif part == "left":
        n = (w & 0xFF0) | 16 - v
    elif part == "hi":
        n = (w & 0xF0F) | v << 4
    elif part == "hi3":
        n = (w & 0xF8F) | v << 4
    elif part == "byte":
        n = (w & 0xF00) | v
    else:
        n = (w & 0xF00) | (v // 10) << 4 | v % 10
    W[a] = n


from .sites import locate as shape

ANCHORS = [
    (
        [4095, 3840, 3840, 4095, 4080, 3840],
        "81fd479b8fa5a7b176ad6ac9c4f7f6c23f91e9cf85eaf84209cee111a7a3a563",
        [2159, 2162],
    ),
    (
        [4095, 4095, 4080, 3840, 4080],
        "5da88ffbb88fb82f3899df79c266bee6bda71d734dcfed78631b500e1a96f8c1",
        [1257, 2285],
    ),
    (
        [4095, 3840, 3840, 4095, 4080, 3840],
        "cc0160f40c576415beef13c379b7629db00e65c989ad330e434f13ea698162bb",
        [2262],
    ),
    ([4095, 4095, 4080, 3840], "c412f26097f9947006906bfb5f5779648454ec9db29b8a429af0d4d60f063b42", [1308]),
    ([4095, 3840, 4095, 3840], "9096f9f8901485d6c8aced30f9df482095b7a4a1ab1e68806e4738b95eb6b404", [2204]),
    ([4095, 3840, 4095, 4095], "97479e75fbdd3888ef9f348a9393e798a5c51321f42228166c4dd29457d7bdcf", [2214]),
    ([4095, 4095, 4080, 3840], "1d9312ed810b76ec1abe8072255979901640cd90716700bfa55e8a22c8d5baa7", [823]),
    (
        [4095, 4080, 3840, 4095, 3840, 4095],
        "c99ecc51ae532c8dbc96d4dc002f86386a62e4724216ba21a49e95addc257300",
        [3440],
    ),
    (
        [4095, 4080, 3840, 4095, 4080, 3840],
        "8f199be31943dbeb1e9f5ab2779cd378ef7f9a394d4531978c3412ddf1d67495",
        [3512],
    ),
    ([4095, 4080, 3840, 4095], "2b9fadefa5310b4336970ec533c20bf2ab1a16452e7942529c53f8c7f709d666", [3515]),
    (
        [4095, 4080, 3840, 4095, 3840, 4080],
        "b47981bbf57b240713222afa4007f5d1b0b3dd6b0093abd769d3348017968c1e",
        [3515],
    ),
    (
        [4080, 3840, 4095, 4080, 3840, 4080],
        "268881a44fb7e1b124e682515e8e8f1e8612e4f58fc96ec4f6dbec439a2db271",
        [888],
    ),
    ([4095, 3840, 4095, 4080, 3840], "dda776055b705204908cb9414271de06e133223ef973c56d4392d0d9a015c8ab", [1304]),
    ([4095, 4080, 3840, 4095], "26051f19735728818f1eceaee07c9cc8b7be42342cbc18eb14ece0b331cfff77", [2243]),
    ([4095, 4095, 4080, 3840], "7ec7d492e5ddd95dff6edce28a057c87bd6aa5d6107c93ccba1a567aa9247dbf", [833, 834]),
    ([4095, 4080, 4095, 3840, 3840], "74f971453fe9b8f2e1a18e1c9b80386bd7263ee5d6b1e170eb654f545ebcef2b", [1522]),
    ([4095, 4080, 3840, 4095], "be4a52d8199d6c5ed8796dfe0d42e08c30445b12e29a8dfdcef286134d098a84", [1641]),
    ([4095, 4080, 4095, 3840, 4095], "b53e240908d1881a614724ded4d160691a7dd467c45f7656551d01b6f4e22660", [950]),
    ([4080, 3840, 4095, 4095, 4095], "db586bb5e119896040a64b17462bfb4b009553f23dc4dd5234325214685bbd88", [973]),
    ([4080, 3840, 4095], "47c74231960c266d32eca9be3dab9720e85f4bb59c2beb20a7bd1da2d59c0ad0", [983]),
    ([4095, 3840, 4080, 3840], "06c8ccce7590544ea489cd41e77c692888dc13ad83d99cddf629a8fda258f33e", [935]),
    (
        [4095, 3840, 3840, 3840, 3840, 4080, 4095],
        "70942351036235e73b081a78f982153a742019fea014609685233fa9fa291af4",
        [1751],
    ),
    ([4095, 4080, 3840, 4080, 4095], "70aaf07428d7de94bc7b9c325ffcb23ad6bdacf94b2165ddaecf9662aa6d3004", [1639]),
    (
        [4095, 4080, 3840, 4095, 4095],
        "870c479c8aad238e76bf9cebb2dbee8590cbeaafcbad5eed35c6455aad9c37de",
        [896, 897, 898],
    ),
    (
        [4095, 3840, 4080, 4095, 3840, 4095],
        "dab0c9a8d854dfecc3a2155e24dab3ba4ae7c50d8d68c32998863ec0d83d2bf6",
        [1834],
    ),
    (
        [4095, 4095, 3840, 4095, 4080, 4095, 3840, 4080, 4095, 3840, 4080],
        "34176f49b81942e87f518ba2a84241448764aabaab4befa48b2a1c077b51b168",
        [3432, 3436],
    ),
    (
        [4095, 4095, 4095, 4095, 3840, 4095, 3840, 4095, 4080, 3840],
        "562b6aa3e93ec64971e6ed031801ba4d41ff40a641770a89ccf9f88708c11f48",
        [3450, 3454],
    ),
    ([4095, 4080, 4095], "676bf1941cc23ec8f4c7324c112a82734b7532b35fd7c6ce2d1d34a41efe9a2a", [3922]),
    (
        [4095, 4080, 3840, 4095, 3840, 3840, 3840],
        "de4b30258cb4091827936151956d8d8caa2731f5c9a102f90609eb589a103a4e",
        [4033],
    ),
    ([4080, 4095, 4095, 4095], "014322aeae62d8c4563def53c30039333f6bae145d3a34918c1fde9306914206", [3889]),
    ([4095, 3840, 4095, 4095, 4095], "cfa53ed1d83a14eb1441e0b27ad46c78c590da110bafe149dc0e536e5499c739", [1644]),
    ([4080, 4095, 4095, 4095], "93bfe12249f45facf159207d67af7cf7905c2d255702753dbac968a70d7dccff", [3939]),
    ([4095, 4080, 4095], "2bb0ec3dc8f3266fc117f7fde8f619b2d97eeeaa4fb2f52747255d0f2fc01436", [1669]),
    ([4095, 4095, 4080, 3840], "41a7f2ef729f17318c65cdb8692fdadb0c0fc5ebbb8c12cdc7ebab9fcfc3a6b2", [1712]),
    ([4095, 4080, 4095], "86684890fa7eefe0e781ca978e6975f4642e78f4851a090244c374853fd47d4b", [1732]),
    (
        [4095, 4095, 4095, 4095, 4095, 4095],
        "55d4c9cce036a1d08c1ffb565ef366b8346772d8eaf5d5ba8d5bb8fbf9226e5c",
        [1708],
    ),
    ([4095, 4095, 4095, 4095, 3840], "f449e9c554a291a41a6d622111b1b27028e700d0599e19b12a8fe5b9436f31db", [932]),
    ([4095, 4095, 4095, 4095], "ff565eb4d33fefb491467d32d7acb32a7e02e859dd3e60855d806c7657a1f76a", [884]),
    (
        [4095, 4095, 3840, 4080, 3840, 4095],
        "fde4ddf1f273567a515b2b43ce7f3ef8c709c242186063191023e2359ca88bb3",
        [970],
    ),
    ([4095, 4095, 4095, 4095], "aa853c351ebb932ea6f858babe49c0a4ac6094b3e2d6409ca11f0cb99e039b51", [2729]),
    ([4095, 3840, 4095, 4095], "3d1745ce2a9b57dfca3860fb126714269a01a0b8b014ef91aeb204f76313f7f0", [2620]),
    ([4095, 4080, 3840, 4095, 4095], "b6b58c1c58f8590dafbb07d42882ef7626b4f82e2d3fd098b79bc6c3750ea827", [6264]),
    ([4095, 4095, 3840], "fb435ea19388b418591d77af46da6d4441d6c26dafed72121be751ba8b957048", [2254]),
    ([4095, 3840, 3840, 4095, 4095], "d81b71977373922ab815e446f076c7a2769958b8fba9c47546ff1814a305c14b", [1506]),
    ([4095, 4095, 4080, 3840, 4095], "de5b979cccc619688dafa186b8759ef2a8179bf7d3594c55ad4aa455583f2f7c", [1509]),
    ([4095, 3840, 3840, 4095], "51f453d58b0e6ed020edfe2b4573603b79088623f2a6d19cd776a7cd28074bc2", [2889]),
    ([4095, 4095, 3840], "924f64f877746f3831c410ca1f2e10c92f059a137e2301d6b8946e8e73013884", [2263]),
    ([4095, 3840, 3840, 4095], "4d7c14e430a3af2af63288d2dfa2b031e82453f067650c302f32ad9b01fe713f", [2944]),
    ([4095, 4095, 3840], "c8950ca2e32a9a1dc1b5c9cfb55eba9716632fb0eda0925e1fbb6a9fd5da58d8", [2260]),
    ([4095, 4095, 3840, 4080], "0e27e0ceeb5d80446f2d6eeb3f725e6d73f51f1e9dbe8afc95e649ae3a29c9ca", [753]),
    ([4095, 4080, 3840, 4095], "fef56b17acf719eeb4b18d5eb75a555ad34b65ff5e1bb09371705c8baa2b5013", [645]),
    ([4095, 4080, 3840, 4095], "442a8e1a93e44408bcfad9639a6f8c205ff60b06277d5403137fabedaeab06f4", [680]),
    ([4095, 4095, 3840, 4095, 3840], "64b991c4943dd2702a49fd0eb791a342b5a4d121333310e55fce672b5f69214e", [585]),
    ([4095, 4095, 4095, 4095], "06ef66ba0d0cfe88bc453f0730dfbd012612307fe575d9e0e5342e35a7670a73", [1493]),
    ([4095, 4095, 4080, 3840], "90ae3bc015d28289e2e8e6df7d5abb4c92690bba16958e2436c700071325a55b", [3478]),
    ([4095, 4095, 4080, 3840], "6fb1fef63bca38c4d637b20ae8e96e244a67b81a686d229748d8d3b157bbcd3a", [3439]),
    ([4095, 4095, 3840, 4095], "e2ae01a246fa8cfe32446f7281da51761fd90b905229f639e0d95f484cda7d49", [3741]),
    ([4095, 4095, 4080, 3840], "b29f1f0983c448189f8856c34298d2bd6707039f17a58fa4785d91293cfefaf3", [3747]),
    ([4095, 4095, 4080, 3840], "4192d67f9cb22719d21021b5787c6d0bec3cf51b5f8ed17161cd4d0cf638c7ec", [2120]),
    ([4095, 4095, 3840, 4080, 3840], "c151e87d91d073de6d0614e1b604a32fb110f95abe1a705e8445068f7e26f784", [2141]),
]


def _md_kind(pm):
    k = getattr(pm, "KEY", "")
    return "digimon" if k.startswith("digimon") else None


def md_rules(pm, W):
    """[dict(key, label, cells, add, min, max, unit, about)]; a rule whose code is not found is left out"""
    out = []

    def rule(key, label, pat, idx, lo, hi, unit="", about="", part="lo", add=0, extra=()):
        cells = []
        for p, ix in [(pat, idx)] + list(extra):
            a = shape(W, p)
            if a is None:
                return
            cells += [(a + i, part) for i in (ix if isinstance(ix, tuple) else (ix,))]
        out.append(dict(key=key, label=label, cells=cells, add=add, min=lo, max=hi, unit=unit, about=about))

    rule("poop_hours", "Leaves a dropping every", ANCHORS[0], 4, 1, 15, "hours")
    rule("poops_sick", "Falls ill when this many droppings are left", ANCHORS[1], (2, 4), 1, 8, "droppings")
    rule("sick_hours", "Dies when left ill for", ANCHORS[2], 4, 1, 15, "hours")
    rule("injuries", "Dies at this many injuries in one stage", ANCHORS[12], 3, 1, 9, "x 10")
    rule("mistake_wait", "A call left this long is a care mistake", ANCHORS[13], 1, 1, 5, "x 10 minutes")
    rule(
        "protein_limit",
        "Energy +1, and a mark that raises the chance of injury, after every",
        ANCHORS[14],
        2,
        1,
        15,
        "proteins",
    )
    rule(
        "train_wins",
        "Training: rounds to win for strength",
        ANCHORS[15],
        1,
        1,
        5,
        "of 5",
        extra=[(ANCHORS[16], 1)],
    )
    rule(
        "train_high",
        "Training: the attack goes high",
        ANCHORS[17],
        1,
        0,
        15,
        "in 16 (16 - this)",
        extra=[(ANCHORS[18], 0), (ANCHORS[19], 0)],
    )
    rule("train_bar", "Training: the bar is a hit from 9x, x =", ANCHORS[20], 2, 0, 9)
    rule("train_presses_child", "Training: presses needed, child", ANCHORS[21], 4, 1, 99, "presses", part="bcd")
    rule("train_presses_adult", "Training: presses needed, adult", ANCHORS[21], 2, 1, 99, "presses", part="bcd")
    for who, i in (("child", 1), ("adult", 3)):
        rule(
            f"train_speed_{who}",
            f"Training: how fast the meter runs, {who}",
            ANCHORS[22],
            i,
            1,
            15,
            "",
            about="The meter goes up 10% each time this, added over and over, passes 15: 1 is slowest, 4 is a tenth of a second a step, 8 and up are all the same. Only 100% exactly is a hit.",
        )
    rule("train_seconds", "Training: time to press", ANCHORS[21], 5, 1, 9, "seconds")
    rule(
        "battle_from",
        "Battle: the first character that may fight, by number",
        ANCHORS[23],
        1,
        3,
        14,
        "",
        about="Any before it shakes its head: "
        + ", ".join((f"{c} {_name(pm, c)}" for c in range(3, 15)))
        + ". The two babies (1, 2) can never battle: on the link those numbers mean won and lost.",
    )
    rule("battle_weight", "Battle: weight lost in each", ANCHORS[24], 2, 0, 9, "g")
    for key, off, us, them in BATTLE:
        also = f" (and {_name(pm, 11)} against {_names(pm, _a0)})" if key == "pp" else ""
        rule(
            f"battle_{key}",
            f"Battle, chance to lose: {_names(pm, us)} against {_names(pm, them)}{also}",
            BATTLE_PAT,
            off,
            0,
            15,
            "in 16",
            about=BATTLE_ABOUT if key == "cc" else "",
        )
    for key, what, i in (("low", "under 5", 4), ("mid", "5 to 8", 7), ("high", "9 or more", 10)):
        rule(
            f"record_{key}",
            f"Perfect: chance that 15 battles are enough, {what} wins ahead",
            ANCHORS[25],
            i,
            1,
            16,
            "in 16",
            part="left",
            about="" if key != "low" else "Wins ahead: every win counts one up, every loss one down (0 to 15).",
        )
    return out


# Who wins a battle: the pet that pressed the button first decides. Its number for the pairing (one LDI word each, all
# versions alike), plus the other pet's effort and less its own (0-4 each), against a random digit: below it loses.
BATTLE_PAT = ANCHORS[26]
BATTLE_ABOUT = "These 16 numbers are who wins. Each counts for the pet that pressed its button first; the other gets the opposite result. The other pet's effort (0-4) is added and its own taken off. A pet of another version counts by its number."
_ch, _ad, _pe = (3, 4), range(5, 11), (12, 13, 14)
_a1, _a0 = (5, 7, 9, 11), (6, 8, 10)
BATTLE = [
    ("cc", 0x08, _ch, _ch),
    ("ca1", 0x13, _ch, _a1),
    ("ca0", 0x11, _ch, _a0),
    ("cp", 0x0E, _ch, _pe),
    ("ac1", 0x30, _ad, (3,)),
    ("ac0", 0x1A, _ad, (4,)),
    ("aa", 0x2B, _ad, range(5, 12)),
    ("ap1", 0x36, _ad, (13,)),
    ("ap0", 0x20, _ad, (12, 14)),
    ("nc", 0x4D, (11,), _ch),
    ("na1", 0x56, (11,), _a1),
    ("np", 0x53, (11,), _pe),
    ("pc", 0x3D, _pe, _ch),
    ("pa1", 0x45, _pe, _a1),
    ("pa0", 0x3A, _pe, _a0),
    ("pp", 0x58, _pe, _pe),
]  # the last also decides 11 against 6, 8, 10


def _names(pm, chs):
    n = [_name(pm, c) for c in chs]
    return "an adult" if len(n) > 4 else n[0] if len(n) == 1 else ", ".join(n[:-1]) + " or " + n[-1]


def battle_losses(W, me, other, effort=0, other_effort=0):
    """the game's own decision, run on the kit's CPU: on how many of the 16 random digits the pet that starts loses"""
    at = shape(W, BATTLE_PAT)
    n = 0
    for r in range(16):
        c = Cpu(W)
        c.sp = 0xE0
        c.a = 0
        c.m[0x00B], c.m[0x07F], c.m[0x07B], c.m[0x07E], c.m[0x0A3] = me, other, effort, other_effort, r
        c.call(at)
        n += c.m[0x079] == 2
    return n


def record_passes(W, ahead, battles=15):
    """on how many of the 16 random digits the battle record counts as good enough for Perfect"""
    at = shape(W, ANCHORS[25])
    n = 0
    for r in range(16):
        c = Cpu(W)
        c.sp = 0xE0
        c.m[0x099], c.m[0x098], c.m[0x0A3], c.m[0x076] = battles, ahead, r, 0
        c.call(at - 1)
        n += c.m[0x076] & 1
    return n


def _md_battle(pm, rom, ch, scene=True, energy=5):
    """choose Battle in the menu; with scene the partner's part is written into RAM as the link would leave it, and the
    game plays the battle and its result"""
    from . import emu

    t = T0 + 2
    pr = [f"{t + 0.8 * i:.1f}:L" for i in range(4)] + [f"{t + 3.2:.1f}:M"]
    q = [
        f"{T0}:{a:03X}={x:X}"
        for a, x in (
            (0x00B, ch),
            (0x005, 0),
            (0x006, 0),
            (0x007, 0),
            (0x076, 0),
            (0x03E, 4),
            (0x03D, 4),
            (0x08C, energy),
            (0x08D, 0),
            (0x056, 0),
            (0x057, 5),
        )
    ]
    if scene:
        q += [
            f"{t + 5}:{a:03X}={x:X}"
            for a, x in (
                (0x07A, 15),
                (0x079, 1),
                (0x07E, 2),
                (0x07F, 5),
                (0x010, 1),
                (0x00C, 13),
                (0x02D, 0),
                (0x00A, 3),
            )
        ]
    return emu.run(rom, t + (30 if scene else 6), pr, pokes=q, boot=pm.BOOT)["ram"], t


def md_arrival(W):
    """the routine the character store calls when a character arrives (0x0D18: STM ; PSET ; CALL), or the clock secret's
    tail jump to it"""
    if W[0x0D18] != 0xF57:
        return (W[0x0D19] & 0x1F) << 8 | W[0x0D1A] & 0xFF
    tails = [
        W[a + 2] & 0xFF
        for a in range(0x1000, 0x1FFE)
        if W[a] == 0xF48 and W[a + 1] == 0xE4C and W[a + 2] >> 8 == 0
    ]  # EI ; PSET 0C ; JP t
    if len(tails) != 1:
        raise CareError("the arrival routine was not found behind the clock secret")
    return 0x0C00 | tails[0]


def writers(W, entry, ch, cells, char_ram=0x00B, limit=600):
    """run the arrival code for a character on the kit's CPU: {RAM address: (word address, 'lo' | 'hi')}, the
    immediates that last wrote each cell"""
    c = Cpu(W)
    c.m[char_ram] = ch
    sent = 0x0FFE
    c.m[0xEF], c.m[0xEE], c.m[0xED] = sent >> 8, sent >> 4 & 0xF, sent & 0xF
    c.sp = 0xED
    c.pc = entry
    c.np = entry >> 8
    out = {}
    for _ in range(limit):
        if c.pc == sent:
            return out
        pc, w, x, y = c.pc, W[c.pc], c.x, c.y
        c.step()
        if w >> 8 in (9, 1):
            hits = [(x, "lo"), ((x & 0xF00) | (x + 1 & 0xFF), "hi")]
        elif w >> 4 in (0xE2, 0xE6):
            hits = [(x, "lo")]
        elif w >> 4 in (0xE3, 0xE7):
            hits = [(y, "lo")]
        else:
            continue
        for a, part in hits:
            if a in cells:
                out[a] = (pc, part)
    raise CareError("the arrival code did not finish")


def md_chars(pm, W):
    """(fields, {character: {field: cell}})"""
    F = [
        dict(key="wake", label="wakes at (am)", min=1, max=11),
        dict(key="bed", label="sleeps at (pm)", min=1, max=11),
        dict(key="min_weight", label="least weight", min=1, max=79),
    ]
    F += [
        dict(key="hunger16", label="hunger and strength drop every (x 16 min)", min=1, max=15),
        dict(key="stomach", label="stomach holds (meals)", min=4, max=99),
        dict(key="energy", label="energy (DP) when full", min=0, max=99),
        dict(key="doses", label="bandages to heal", min=1, max=9),
    ]
    ent = md_arrival(W)
    out = {}
    for ch in range(2, 15):
        w = writers(W, ent, ch, {0x34, 0x35, 0x66, 0x67, 0x68, 0x69})
        if 0x66 not in w:
            continue
        g = out[ch] = {"wake": (w[0x67],), "bed": (w[0x66],), "min_weight": ((w[0x68][0], "hi3"), w[0x68])}
        if ch == 1:
            del g["wake"], g["bed"]
        g.update(
            hunger16=((0x0600 + ch, "lo"),),
            stomach=((0x0610 + ch, "bcd"),),
            energy=((0x0620 + ch, "bcd"),),
            doses=((0x0500 + ch, "lo"),),
        )
    return (F, out)


ADD = {"doses": 1, "ill": 1}  # shown = stored + 1


def _cells_get(W, cells, key=""):
    v = 0
    for c in cells:
        v = v * 10 + cell_get(W, c)  # several cells: decimal digits, tens first
    return v + ADD.get(key, 0)


def _cells_put(W, cells, v, key=""):
    v -= ADD.get(key, 0)
    for c in reversed(cells):
        if len(cells) > 1:
            cell_set(W, c, v % 10)
            v //= 10
        else:
            cell_set(W, c, v)


# ---------------------------------------------------------------------------------------------------- playing a rule
# A scenario sets the pet up one step below a rule's number (nothing may happen) and at it (it must), then lets the game
# run. Each returns [(what it shows, happened, expected)].
T0 = 430  # a while after the hatch (about 340 s), 10:0x in the morning


def _md_play(pm, rom, pokes, secs=75, presses=()):
    from . import emu

    fix = [
        f"{T0}:00B=3",
        f"{T0}:076=0",
        f"{T0}:005=0",
        f"{T0}:007=0",
        f"{T0}:036=0",
        f"{T0}:037=0",
        f"{T0}:03E=4",
        f"{T0}:03D=4",
        f"{T0}:062=0",
    ]
    return emu.run(rom, T0 + secs, list(presses), pokes=fix + pokes, boot=pm.BOOT)["ram"]


def _n(line, a):
    return int(line[a], 16)


def _dead(R):
    return any(_n(r, 0x005) & 2 and _n(r, 0x009) == 0xB for r in R[T0 + 2 :])


def md_scenario(pm, rom, key, v, rules):
    """play one rule of the built ROM: [(what, happened, expected)]"""
    p = lambda **k: [f"{T0}:{a[1:]}={x:X}" for a, x in k.items()]
    ph = rules["poop_hours"]
    out = []
    due = p(x080=9, x081=5, x082=ph - 1)
    last = lambda R: R[-1]
    if key == "poop_hours":
        for w in ([v - 2] if v > 1 else []) + [v - 1]:
            R = _md_play(pm, rom, p(x080=9, x081=5, x082=w))
            out.append((f"{w} h 59 min after the last", _n(last(R), 7) == 1, w == v - 1))
    elif key == "poops_sick":
        for w in ([v - 2] if v > 1 else []) + [v - 1]:
            R = _md_play(pm, rom, due + p(x007=w))
            out.append((f"dropping number {w + 1}", bool(_n(last(R), 5) & 1), w == v - 1))
    elif key == "sick_hours":
        for w in ([v - 2] if v > 1 else []) + [v - 1]:
            R = _md_play(pm, rom, p(x005=1, x038=9, x039=5, x03A=w))
            out.append((f"ill for {w + 1} h", _dead(R), w == v - 1))
    elif key in ("sicknesses", "injuries"):
        for w in ([v - 2] if v > 1 else []) + [v - 1]:
            R = _md_play(pm, rom, due + p(x007=rules["poops_sick"] - 1) + p(x036=9, x037=w))
            out.append((f"number {10 * w + 10}", _dead(R), w == v - 1))
    elif key == "mistake_wait":
        for w in ([v - 2] if v > 1 else []) + [v - 1]:
            R = _md_play(pm, rom, p(x03E=0, x03F=0, x006=1, x040=9, x041=w, x042=0, x043=0, x031=0))
            out.append((f"{10 * w + 10} minutes", _n(last(R), 0x31) == 1, w == v - 1))
    elif key in ("hunger_call", "happy_call"):
        heart, clock, call = (0x03E, 0x083, 0x07A) if key == "hunger_call" else (0x03D, 0x086, 0x07C)
        q = [
            f"{T0}:{heart:03X}=1",
            f"{T0}:{clock:03X}=0",
            f"{T0}:{clock + 1:03X}=0",
            f"{T0}:037=0",
            f"{T0}:065=0",
            f"{T0}:006=0",
        ]
        q += [f"{T0}:{a:03X}=F" for a in range(0x07A, 0x080)]
        R = _md_play(pm, rom, q, secs=60 * min(v, 40) + 130)
        t = next((i for i in range(T0, len(R)) if _n(R[i], heart) == 0), None)
        m = next((i for i in range(T0, len(R)) if _n(R[i], 0x037) == 1), None)
        out.append(
            (
                f"the mistake after {v} minutes",
                bool(t and m and (v * 60 <= m - t <= v * 60 + 62))
                if v <= 40
                else bool(t and _n(R[t + 1], call) + 16 * _n(R[t + 1], call + 1) == v),
                True,
            )
        )
    elif key in ("snack_limit", "protein_limit"):
        t = T0 + 2
        pr = [f"{t}:L", f"{t + 0.8}:L", f"{t + 1.6}:M", f"{t + 2.6}:L", f"{t + 3.6}:M"]
        for w in ([v - 2] if v > 1 else []) + [v - 1]:
            R = _md_play(pm, rom, p(x03C=w, x03D=1), secs=15, presses=pr)
            out.append((f"number {w + 1}", _n(last(R), 0x62) == 1, w == v - 1))
    elif key in ("game_wins", "game_perfect", "game_perfect_hearts"):
        t = T0 + 2
        pr = [f"{t + 0.8 * i:.1f}:L" for i in range(3)] + [f"{t + 2.4:.1f}:M", f"{t + 9}:M"]
        need, best, hearts = (rules["game_wins"], rules["game_perfect"], rules["game_perfect_hearts"])
        for w in sorted({max(0, need - 2), need - 1, need, max(0, best - 2), best - 1, best} - {5}):
            R = _md_play(pm, rom, p(x03D=0) + [f"{t + 8}:09A={w:X}", f"{t + 8}:09B=0"], secs=30, presses=pr)
            won = max((_n(r, 0x09A) for r in R[T0 + 11 :]))
            got = _n(last(R), 0x3D)
            out.append(
                (
                    f"{won} of 5 won: {got} hearts",
                    got == (hearts if won >= best and won >= need else 1 if won >= need else 0),
                    True,
                )
            )
    elif key.startswith("game_odds_") or key == "train_high":
        out.append(md_odds(bases.words(open(rom, "rb").read()), key, v))
    elif key == "battle_from":
        for ch in ([v - 1] if v > 1 else []) + [v]:
            R, t = _md_battle(pm, rom, ch, scene=False)
            out.append((f"number {ch} may battle", _n(R[t + 5], 0x00A) == 2, ch == v))
    elif key == "battle_weight":
        R, t = _md_battle(pm, rom, 5)
        w = 50 - (10 * _n(last(R), 0x57) + _n(last(R), 0x56))
        out.append(
            (f"a battle takes {w} g and {5 - _n(last(R), 0x8C)} energy", w == v and _n(last(R), 0x8C) == 4, True)
        )
    elif key.startswith("battle_"):
        W = bases.words(open(rom, "rb").read())
        _, _, us, them = next((b for b in BATTLE if key == "battle_" + b[0]))
        n = {battle_losses(W, a, b) for a in us for b in them}
        out.append(
            (
                f"the game's own decision, all {len(us) * len(them)} pairings: loses on {'/'.join(map(str, sorted(n)))} of the 16 random digits",
                n == {v},
                True,
            )
        )
    elif key.startswith("record_"):
        W = bases.words(open(rom, "rb").read())
        r = {"record_low": range(0, 5), "record_mid": range(5, 9), "record_high": range(9, 16)}[key]
        n = {record_passes(W, a) for a in r}
        out.append(
            (
                f"passes on {'/'.join(map(str, sorted(n)))} of the 16 random digits after 15 battles, {max((record_passes(W, a, 14) for a in r))} after 14",
                n == {v} and (not any((record_passes(W, a, 14) for a in r))),
                True,
            )
        )
    elif key == "train_wins":
        t = T0 + 2
        pr = [f"{t + 0.8 * i:.1f}:L" for i in range(3)] + [f"{t + 2.4:.1f}:M", f"{t + 4.4:.1f}:M"]
        for w in sorted({max(0, v - 2), v - 1, v} - {5}):
            R = _md_play(
                pm, rom, p(x03D=0, x08C=0, x08D=2) + [f"{t + 4}:09A={w:X}", f"{t + 4}:09B=0"], secs=25, presses=pr
            )
            won = max((_n(r, 0x09A) for r in R[T0 + 7 :]))
            got = _n(last(R), 0x3D)
            out.append((f"{won} of 5 won: {got} strength", got == (1 if won >= v else 0), True))
    elif key == "train_bar":
        W = bases.words(open(rom, "rb").read())
        at = shape(W, ANCHORS[36])
        hits = []
        for n in range(100):
            c = Cpu(W)
            c.sp = 0xE0
            c.m[0x0B6], c.m[0x0B7] = (n % 10, n // 10)
            c.pc = at
            c.np = at >> 8
            for _ in range(30):
                c.step()
                if c.m[0x034] or (c.pc >> 8 != at >> 8 and c.pc >> 8 != 0):
                    break
            if c.m[0x034]:
                hits.append(n)
        out.append(
            (f"the bar hits at {(hits[0] if hits else 'nothing')} to 99", hits == list(range(90 + v, 100)), True)
        )
    elif key.startswith("train_speed_"):
        from . import emu

        t = T0 + 2
        pr = [f"{t + 0.8 * i:.1f}:L" for i in range(3)] + [f"{t + 2.4:.1f}:M"]
        ch = 3 if key == "train_speed_child" else 5
        R = emu.run(
            rom,
            T0 + 14,
            pr,
            pokes=[
                f"{T0}:{a}={x:X}"
                for a, x in (("00B", ch), ("076", 0), ("005", 0), ("007", 0), ("03E", 4), ("03D", 4), ("062", 0))
            ],
            boot=pm.BOOT,
            shotstep=512,
        )["ram"]
        m = [_n(r, 0x051) + 10 * _n(r, 0x052) for r in R[int((t + 3.4) * 64) : int((t + 11.4) * 64)]]
        n = sum(((b - a) % 11 for a, b in zip(m, m[1:]) if a != b))
        want = 8 / (-(-16 // v) * 0.02594)
        out.append((f"the meter moves {n} steps in 8 seconds", abs(n - want) <= want * 0.04 + 1.5, True))
    elif key in ("train_presses_child", "train_presses_adult", "train_seconds"):
        t = T0 + 2
        pr = [f"{t + 0.8 * i:.1f}:L" for i in range(3)] + [f"{t + 2.4:.1f}:M"]
        go = lambda ch, n: _md_play(
            pm,
            rom,
            [f"{T0 + 0.1}:00B={ch}"] + p(x034=0, x03D=0, x08C=0, x08D=2),
            secs=22,
            presses=pr + [f"{t + 3.6 + 0.16 * i:.2f}:M:0.08" for i in range(n)],
        )
        if key == "train_seconds":
            R = go(3, 90)
            n = max((int(r[0x0B7] + r[0x0B6]) for r in R[T0 + 4 : T0 + 6 + v] if (r[0x0B7] + r[0x0B6]).isdigit()))
            out.append((f"{n} presses 0.16 s apart are counted", (v - 1.3) / 0.16 <= n <= (v + 0.7) / 0.16, True))
        else:
            ch = 3 if key == "train_presses_child" else 5
            most = int((rules["train_seconds"] - 0.8) / 0.16)
            for n in (v - 1, v):
                if 0 < n <= most:
                    R = go(ch, n)
                    out.append((f"{n} presses", _n(last(R), 0x034) == 1, n == v))
    return out


def md_odds(W, key, v):
    """the game's own guess code, run on the kit's CPU for each value of its random digit"""
    at = shape(W, ANCHORS[37]) if key != "train_high" else shape(W, ANCHORS[38])
    wins = {}
    choices = {"game_odds_0": [0], "game_odds_1": [1, 2], "game_odds_3": [3, 4], "train_high": [0, 1]}[key]
    for ch in choices:
        wins[ch] = 0
        for r in range(16):
            c = Cpu(W)
            c.sp = 0xE0
            c.m[0x0A2] = r
            c.pc = at
            c.np = at >> 8
            c.x = 0x00A
            c.y = 0x0A2
            if key == "train_high":
                c.m[0x00A] = ch
            else:
                c.m[0x03B] = ch
            for _ in range(40):
                w = W[c.pc]
                c.step()
                if w == 0xC21 and c.x & 0xFF == 0x9A:
                    break  # a round won is counted
                if c.pc >> 8 not in (at >> 8,):
                    break
            wins[ch] += c.m[0x09A]
    want = {ch: v for ch in choices} if key != "train_high" else None
    if want:
        return (f"{v} of the 16 random digits win", wins == want, True)
    return (
        f"blocking low / high wins on {wins[0]} / {wins[1]} of the 16 random digits",
        sorted(wins.values()) == sorted([v, 16 - v]),
        True,
    )


def md_char_scenario(pm, rom, ch, vals):
    """the character made to arrive by the game's own evolution, then: [(what, happened, expected)] for its values"""
    from . import emu, petrules as PR

    W = bases.words(open(rom, "rb").read())
    out = []
    t = next(
        (
            t
            for t in PR.rule_tests(pm, PR.evolution(pm, W))
            if t["reachable"] and t["becomes"] == ch and ("battle" not in t["inputs"])
        ),
        None,
    )
    pokes = pm.test_pokes(W, t["character"], t["inputs"], T0) if t else None
    light = [f"{T0}:056=1", f"{T0}:057=0"] if t and "weight10" not in t["inputs"] else []

    def arrive(more=(), secs=0):
        R = emu.run(rom, T0 + 400 + secs, [], pokes=pokes + light + list(more), boot=pm.BOOT)["ram"]
        return (R, next((i for i in range(T0 + 5, len(R)) if pm.read_char(R[i]) == ch), None))

    if t:
        R, at = arrive()
        if at is None:
            out.append(("arrives", False, True))
            return out
        r = R[min(at + 2, len(R) - 1)]
        if "wake" in vals:
            out.append(
                (
                    f"carries wake {_n(r, 0x67)}, sleep {_n(r, 0x66)}",
                    (_n(r, 0x67), _n(r, 0x66)) == (vals["wake"], vals["bed"]),
                    True,
                )
            )
        got = (_n(r, 0x69) & 7) * 10 + _n(r, 0x68)
        out.append((f"least weight {got}", got == vals["min_weight"], True))
        if light and vals["min_weight"] > 1:
            w = _n(r, 0x57) * 10 + _n(r, 0x56)
            out.append((f"arrives lighter than that and is raised to {w}", w == vals["min_weight"], True))
        if "energy" in vals:
            en = [_n(r, a + 1) * 10 + _n(r, a) for a in (0x8C, 0x8E)]
            out.append((f"arrives with energy {en[0]} of {en[1]}", en[0] == en[1] == vals["energy"], True))
        if "attacks" in vals:
            out.append(
                (
                    f"{_n(r, 0x34)} tower attacks, {_n(r, 0x35)} h apart",
                    (_n(r, 0x34), _n(r, 0x35)) == (vals["attacks"], vals["attack_gap"]),
                    True,
                )
            )
        if "wake" in vals and vals["bed"] < 12 and (vals["wake"] < 12):
            for hour, pmf, want, what in ((vals["bed"], 1, True, "asleep"), (vals["wake"], 0, False, "awake")):
                h0 = hour - 1 or 12
                q = [
                    f"{at + 20}:{a:03X}={x:X}"
                    for a, x in (
                        (0x01A, 0),
                        (0x01B, 0),
                        (0x01C, 9),
                        (0x01D, 5),
                        (0x01E, h0),
                        (0x01F, pmf),
                        (0x005, 0 if pmf else 4),
                        (0x003, 0),
                        (0x006, 0),
                        (0x00B, ch),
                        (0x063, 0),
                    )
                ]
                R, _ = arrive(q, 120)
                before = bool(_n(R[at + 60], 5) & 4)
                after = bool(_n(R[min(at + 230, len(R) - 1)], 5) & 4)
                out.append(
                    (
                        f"{what} at {hour} {('pm' if pmf else 'am')}, not a minute before",
                        before != want and after == want,
                        True,
                    )
                )
    q = [f"{T0}:00B={ch:X}", f"{T0}:076=0", f"{T0}:005=0", f"{T0}:006=0", f"{T0}:03E=4", f"{T0}:03D=4"] + [
        f"{T0}:{a:03X}=0" for a in (0x083, 0x084, 0x086, 0x087)
    ]
    R = emu.run(rom, T0 + 260, [], pokes=q, boot=pm.BOOT)["ram"]

    def reload(heart, clock):
        i = next((i for i in range(T0 + 1, len(R) - 2) if _n(R[i], heart) == 3), None)
        return (0, 0) if i is None else (_n(R[i + 1], clock), _n(R[i + 1], clock + 1))

    h, y = (reload(0x3E, 0x83), reload(0x3D, 0x86))
    out.append(
        (
            f"the next hunger drop is {h[0] + 16 * h[1]} min off, strength {y[0] + 16 * y[1]}",
            h[1] == y[1] == vals["hunger16"],
            True,
        )
    )
    if "doses" in vals and ch > 1:
        rv = {r["key"]: cell_get(W, r["cells"][0]) + r["add"] for r in md_rules(pm, W)}
        icon = 7
        t0 = T0 + 75
        pr = [f"{t0 + 0.8 * i:.1f}:L" for i in range(icon)] + [
            f"{t0 + 0.8 * icon + 1 + 9 * i:.1f}:M" for i in range(vals["doses"])
        ]
        q = [
            f"{T0}:{a:03X}={x:X}"
            for a, x in (
                (0x00B, ch),
                (0x076, 0),
                (0x005, 0),
                (0x036, 0),
                (0x037, 0),
                (0x03E, 4),
                (0x03D, 4),
                (0x080, 9),
                (0x081, 5),
                (0x082, rv["poop_hours"] - 1),
                (0x007, rv["poops_sick"] - 1),
                (0x083, 0xF),
                (0x086, 0xF),
            )
        ]
        R = emu.run(rom, int(t0 + 0.8 * icon + 1 + 9 * vals["doses"] + 1), pr, pokes=q, boot=pm.BOOT)["ram"]
        well = next(
            (
                i
                for i in range(T0 + 62, len(R))
                if not _n(R[i], 5) & 1 and any((_n(R[k], 5) & 1 for k in range(T0, i)))
            ),
            None,
        )
        n = 0 if well is None else sum((1 for i in range(vals["doses"]) if t0 + 0.8 * icon + 1 + 9 * i <= well))
        out.append((f"well again after {n} dose{('s' if n != 1 else '')}", n == vals["doses"], True))
    if "ill" in vals:
        at = shape(W, ANCHORS[39])
        n = 0
        for d in range(16):
            c = Cpu(W)
            c.sp = 0xE0
            c.m[0x06B] = vals["ill"] - 1
            c.m[0x0A3] = d
            c.pc = at
            c.np = at >> 8
            for _ in range(20):
                c.step()
                if c.pc >> 8 != at >> 8:
                    n += 1
                    break
                if W[c.pc] == 0xB33:
                    break
        out.append((f"falls ill on {n} of the 16 random digits", n == min(vals["ill"], 15), True))
    if "stomach" in vals and ch > 2:
        m = vals["stomach"] - 1
        t0 = T0 + 2
        pr = []
        for k in range(2):
            pr += ([f"{t0}:L", f"{t0 + 0.8}:L"] if k == 0 else []) + [
                f"{t0 + 1.6 + 10 * k}:M",
                f"{t0 + 3 + 10 * k}:M",
            ]
        q = [
            f"{T0}:{a:03X}={x:X}"
            for a, x in (
                (0x00B, ch),
                (0x076, 0),
                (0x005, 0),
                (0x03E, m % 10),
                (0x03F, m // 10),
                (0x03D, 4),
                (0x083, 0xF),
                (0x084, 3),
                (0x086, 0xF),
                (0x087, 3),
            )
        ]
        R = emu.run(rom, T0 + 28, pr, pokes=q, boot=pm.BOOT)["ram"]
        got = [_n(R[T0 + k], 0x3F) * 10 + _n(R[T0 + k], 0x3E) for k in (10, 26)]
        out.append((f"two meals at {m}: holds {got[0]}, then {got[1]}", got == [m + 1, m + 1], True))
    return out


class _E:
    def __init__(self, rules, chars, scenario, char_scenario):
        self.rules, self.chars, self.scenario, self.char_scenario = rules, chars, scenario, char_scenario


_MD = _E(md_rules, md_chars, md_scenario, md_char_scenario)


def engine(pm):
    return _MD if _md_kind(pm) else None


def find(data):
    from . import petmaps

    return petmaps.find(data)


def _name(pm, ch):
    n = (getattr(pm, "NAMES", None) or {}).get(ch)
    return n or f"Character {ch}"


def _rule_values(E, pm, W):
    return {r["key"]: cell_get(W, r["cells"][0]) + r["add"] for r in E.rules(pm, W)}


def survey(pm, W):
    """dict(rules=[{key, label, value, min, max, unit, about}], fields=[...], rows=[{key, label, values, shared}]) or None.
    shared {field: [characters]}: the others that read the same word, so change with it"""
    E = engine(pm)
    if E is None:
        return None
    rules = [
        dict(
            key=r["key"],
            label=r["label"],
            value=cell_get(W, r["cells"][0]) + r["add"],
            min=r["min"],
            max=r["max"],
            unit=r["unit"],
            about=r["about"],
        )
        for r in E.rules(pm, W)
    ]
    F, C = E.chars(pm, W)
    by = {}
    for ch, g in C.items():
        for f, cells in g.items():
            by.setdefault((f, tuple(cells)), []).append(ch)
    rows = [
        dict(
            key=str(ch),
            label=_name(pm, ch),
            values={f: _cells_get(W, c, f) for f, c in g.items()},
            shared={
                f: [o for o in by[(f, tuple(c))] if o != ch] for f, c in g.items() if len(by[(f, tuple(c))]) > 1
            },
        )
        for ch, g in C.items()
    ]
    return dict(rules=rules, fields=F, rows=rows)


def write(pm, W, edits):
    """edits {'rules': {key: value}, 'chars': {character: {field: value}}} -> (W2, log). Only the named nibbles change."""
    E = engine(pm)
    if E is None:
        raise CareError("care is not mapped for this pet yet")
    W2 = list(W)
    why = {}
    done = {}

    def num(v, lo, hi, what):
        try:
            n = int(v)
        except (TypeError, ValueError):
            raise CareError(f"{what}: a whole number, {lo}-{hi}")
        if not lo <= n <= hi:
            raise CareError(f"{what} is {lo}-{hi}")
        return n

    def put(cells, v, key, what):
        t = tuple(cells)
        if done.get(t, (v,))[0] != v:
            raise CareError(f"{what}: shares its value with {done[t][1]}; give them the same number")
        done[t] = (v, what)

    R = {r["key"]: r for r in E.rules(pm, W)}
    for k, v in (edits.get("rules") or {}).items():
        if k not in R:
            raise CareError(f"{k}: not a rule of this pet")
        r = R[k]
        n = num(v, r["min"], r["max"], r["label"])
        for c in r["cells"]:
            cell_set(W2, c, n - r["add"])
            why[c[0]] = f"{r['label']}: {n} {r['unit']}".strip()
    now = _rule_values(E, pm, W2)
    for need, have in (
        ("game_wins", "game_rounds"),
        ("train_fixes", "train_rounds"),
    ):  # a number no session could reach
        if (
            (need in (edits.get("rules") or {}) or have in (edits.get("rules") or {}))
            and need in now
            and have in now
            and now[need] > now[have]
        ):
            raise CareError(f"{R[need]['label']} is {now[need]}, but there are only {now[have]} {R[have]['unit']}")
    F, C = E.chars(pm, W)
    lim = {f["key"]: f for f in F}
    for ch, fs in (edits.get("chars") or {}).items():
        g = C.get(int(ch))
        if g is None:
            raise CareError(f"character {ch} has no care values to edit")
        for f, v in fs.items():
            if f not in g:
                raise CareError(f"{_name(pm, int(ch))}: no {f} to edit")
            what = f"{_name(pm, int(ch))}, {lim[f]['label']}"
            n = num(v, lim[f]["min"], lim[f]["max"], what)
            if f == "ill" and n == 15 and lim[f]["max"] < 100:
                raise CareError(f"{what}: 15 is the one number the game reads as never; use 14 or 16")
            put(g[f], n, f, what)
            _cells_put(W2, g[f], n, f)
            for c in g[f]:
                why[c[0]] = (why[c[0]] + "; " if c[0] in why else "") + f"{what}: {n}"
    log = [
        f"word {a:04X} byte {2 * a:04X}: {W[a]:03X} -> {W2[a]:03X}  {why.get(a, 'care')}"
        for a in range(len(W))
        if W2[a] != W[a]
    ]
    want, got = (
        {**_rule_values(E, pm, W), **{k: int(v) for k, v in (edits.get("rules") or {}).items()}},
        _rule_values(E, pm, W2),
    )
    if got != want:
        raise CareError("the rules did not read back as written")
    return W2, log


def checks(pm, orig_path, out_path, edits):
    """[(ok, note)]: every edited value read back from the built ROM through the game's code, and each edited rule and
    character played in the emulator on a copy of the original with only the care edits (so another edit in the same
    build, a rule that changes who arrives, cannot hide them)"""
    import os, tempfile

    E = engine(pm)
    Wb = bases.words(open(out_path, "rb").read())
    Wo, _ = write(pm, bases.words(open(orig_path, "rb").read()), edits)
    res = []
    sb = survey(pm, Wb)
    vals = {r["key"]: r["value"] for r in sb["rules"]}
    rows = {r["key"]: r for r in sb["rows"]}
    lab = {r["key"]: r for r in sb["rules"]}
    fd, tmp = tempfile.mkstemp(suffix=".bin")
    os.write(fd, bytes(b for w in Wo for b in (w >> 8, w & 0xFF)))
    os.close(fd)
    pt = find(open(orig_path, "rb").read()) or pm
    say = lambda out: "; ".join(
        f"{what}: {'yes' if h else 'no'}" if w is not True or not h else what for what, h, w in out
    )
    try:
        for k, v in (edits.get("rules") or {}).items():
            if vals.get(k) != int(v):
                res.append((False, f"care, {k}: did not read back from the built ROM."))
                continue
            out = E.scenario(pt, tmp, k, int(v), _rule_values(E, pm, Wo))
            ok = all(h == w for _, h, w in out)
            res.append(
                (
                    ok,
                    f"care, {lab[k]['label']}: {v} {lab[k]['unit']}".rstrip()
                    + (
                        f" ({'played' if ok else 'the emulator gave'}: {say(out)})."
                        if out
                        else " (read back; this number is past what the check can play)."
                    ),
                )
            )
        for ch, fs in (edits.get("chars") or {}).items():
            r = rows.get(str(ch), {})
            bad = [f for f, v in fs.items() if r.get("values", {}).get(f) != int(v)]
            if bad:
                res.append(
                    (False, f"care, {r.get('label', ch)}: {', '.join(bad)} did not read back from the built ROM.")
                )
                continue
            out = E.char_scenario(pt, tmp, int(ch), r["values"])
            ok = all(h == w for _, h, w in out)
            res.append(
                (
                    ok,
                    f"care, {r['label']}: read back"
                    + (f"; {'played' if ok else 'the emulator gave'}: {say(out)}." if out else "."),
                )
            )
    finally:
        os.remove(tmp)
    return res
