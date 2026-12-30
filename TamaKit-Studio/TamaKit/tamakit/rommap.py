"""Word ownership from compiler ledgers, and conservative vintage filler scans."""

import itertools


def runs(pcs):
    for _, r in itertools.groupby(enumerate(sorted(pcs)), lambda x: x[1] - x[0]):
        a = [x[1] for x in r]
        yield a[0], len(a)


def targets(w):
    for i, x in enumerate(w):
        if x >> 8 in (0, 2, 3, 4, 5, 6, 7):
            p = i >> 8
            if x >> 8 == 5:
                p &= 16
            elif i and w[i - 1] & 0xFE0 == 0xE40:
                p = w[i - 1] & 31
                if x >> 8 == 4:  # CALL inherits its bank even after a PSET
                    p = (p & 15) | ((i >> 8) & 16)
            yield i, (p << 8) | (x & 255)


def gaps(w):
    dest = {b for a, b in targets(w)}
    for a, n in runs(i for i, v in enumerate(w) if v in (0xFFF, 0xFFB)):
        if not a or a >> 8 != (a + n - 1) >> 8 or dest.intersection(range(a, a + n)):
            continue
        if w[a - 1] in (0xFDF, 0xFDE, 0xFE8) or w[a - 1] >> 8 in (0, 1):
            yield a, n


def pack(words):
    result = []
    start = 0
    for (kind, name), group in itertools.groupby(words):
        n = sum(1 for _ in group)
        result.append([start, n, kind, name])
        start += n
    return result


def compiler(ledger):
    return pack((state, owner or state.title()) for state, owner in zip(ledger.state, ledger.owner))


def vintage(stock, edited=None, model=None, preserve=False, *, relocate=False):
    from . import vintage_slots as vs

    words = [("stock", "Original")] * len(stock)
    for start, n in gaps(stock):
        words[start : start + n] = [("candidate", "Possible filler")] * n
    if edited is not None:
        for i, (a, b) in enumerate(zip(stock, edited)):
            if a != b:
                words[i] = ("owned", "Other edits")
    if model:
        names = {
            0x1FA: "A held at power-on",
            0xEB2: "Arcade in LCD test space",
            0x213: "Ocean arcade and rewards",
            0x2C1: "Display, timeout and cancel",
            0x2B5: "A button",
            0x36E: "B button",
            0x374: "Game controls",
            0xD5E: "Selector, games and rewards",
            vs.TILES: "Reel artwork",
        }
        if vs.graphics.is_graphic(preserve): preserve = "menu"  # All variants occupy identical windows.
        if isinstance(preserve,dict): names = {a: preserve["title"] for a in vs.assemble(model,preserve,relocate=relocate)[0]}
        if model in vs.DIGITAL_SHA and not isinstance(preserve,dict):
            names.update({0x16E:"LCD test → arcade",0x1C0:"Stop and switch games",0x1CF:"Stock picture selector"})
        if model in ("angel","morino") and preserve is True:
            names.update({0x23C:"LCD test → arcade",0x24F:"LCD test → arcade",0xBFB:"Arcade keys",
                          0x1CF5:"21 addition",0x16FA:"21 units",0x1FFB:"21 carry",0xCFC:"21 comparison"})
        if model == "tamaotch" and not isinstance(preserve,dict):
            names.update({0xDFA:"Read arcade buttons",0x13F5:"21 addition",0x1CF9:"Check total",0x18FB:"Stop reel or hold total"})
        if preserve == "menu" and model == "umino":
            names = {0x126:"Bypass LCD test",0x224:"Chest menu",0xD2A:"Selector, reels and 21",
                     0x1F7:"21 addition",0x11F5:"Decimal carry and total",0x1DF9:"Hold result",0x1DFC:"Return to pet"}
        if preserve == "menu" and model == "mothra":
            names = {
                0x133: "Bypass former LCD test",
                0x181: "Game controls and reel drawing",
                0x3FD: "Stock controls",
                0xFFD: "Centre the seven",
                0x10F9: "21 addition",
                0x12FA: "21 carry",
                0x18F9: "Check tens",
                0x17F9: "Check units",
                0x11FB: "21 or ordinary triple",
                0x15FB: "Special triples",
                0x19FC: "Skulls and sevens",
                0x1FFC: "Miss or bust",
                0x1D9: "Skull and smile",
                0x1FE: "Return to scheduler",
                0x2B5: "A button",
                0x2F8: "Menu cycle",
                0x370: "B button",
                0x663: "Open menu",
                0xD5E: "Screen selector",
                0x13F5: "Compare reels",
                0x19F4: "Pair payout",
            }
        if preserve == "menu" and model in vs.care_arcade.MODELS:
            names.update({0x125:"Training icon C button",0x302:"Menu cancel",0x303:"Menu cancel",
                          0xBF3:"Restore character and flags",0x1F6:"Lesson cycle and arcade entry",0x734:"Fourth training choice",
                          0x223:"Startup and game button",0x239:"Startup and game button",0x66C:"Clouds intro",0x685:"Guess intro",
                          0x23C:"Picture reels and 21",0x24F:"Picture reels and 21",0x16E:"Picture reels and 21"})
        for a, block in vs.assemble(model, preserve,relocate=relocate)[0].items():
            words[a : a + len(block)] = [
                ("game", "SLOTS + 21 in LCD test" if preserve is True and model in ("umino","mothra") else names.get(a, "SLOTS"))
            ] * len(block)
    return pack(words)


def inspect_words(stock, edited=None, trace=None):
    """Local disassembly and direct edges. No indirect target is presumed dead."""
    from . import isa
    from collections import defaultdict

    w = stock if edited is None else edited
    words = [isa.fmt(isa.decode(i)) for i in range(4096)]
    signatures = defaultdict(list)
    for i in range(len(w) - 5):
        key = tuple(w[i : i + 6])
        if len(set(key)) >= 4 and i % 256 <= 250:
            signatures[key].append(i)
    duplicates = [items for items in signatures.values() if len(items) > 1]
    groups = [(a, n) for a, n in gaps(w)]
    return dict(
        code=[words[v] for v in w],
        edges=list(targets(w)),
        old={
            i: words[t] if i < len(stock) else "Expansion"
            for i, t in enumerate(list(stock) + [0xFFF] * max(0, len(w) - len(stock)))
            if i < len(w) and w[i] != t
        },
        ticks=trace or {},
        copies=duplicates,
        holes=groups,
        unmapped=unmapped(w, trace or ()),
        before=sum(n for _, n in gaps(stock)),
    )


def unmapped(w, trace=()):
    """Candidates only. Register-computed jumps, returns and vectors can add edges."""
    from . import isa

    direct = dict(targets(w))
    todo = list(range(0x100, 0x110)) + list(trace)
    seen = set()
    while todo:
        i = todo.pop()
        if i < 0 or i >= len(w) or i in seen:
            continue
        seen.add(i)
        op = isa.decode(w[i])[0]
        if i in direct:
            todo.append(direct[i])
        if op not in ("JP", "JPBA", "RET", "RETD", "RETS"):
            todo.append(i + 1)
        if op in ("CALL", "CALZ"):
            todo.append(i + 2)  # RETS
    return [(a, n) for a, n in runs(set(range(len(w))) - seen) if n >= 6]
