"""Link minigame programs in verified, model-specific replacement windows."""

from . import link


def compile_windows(windows, *, share=True, banks=1):
    """Fold identical closed handlers with absolute destinations into a tail jump.

    The first word at every external entry stays at its original address.
    Only bank-zero, page-independent instructions qualify. A call or a local
    branch may depend on the current page or its return PC.
    """
    chunks, programs = {}, []
    for start, stop, program in windows:
        if not 0 <= start < stop <= 0x1000 * banks or start >> 8 != (stop - 1) >> 8:
            raise ValueError("Expected a single permitted page per game window")
        if any(lo < stop and start <= hi for lo, hi in chunks.values()):
            raise ValueError("Overlapping game windows")
        chunks[start] = (start, stop - 1)
        programs.append((start, program))
    owners = {op[1]: a for a, p in programs for op in p if op[0] == "label"}
    for a, p in programs:
        for op in p:
            if op[0] == "CALL":
                t = owners.get(op[1], op[1])
                if isinstance(t, int) and t > 255 and t >> 12 != a >> 12:
                    raise ValueError("CALL cannot switch banks")
    if share and banks == 1:
        for i, (a, p) in enumerate(programs):
            if not p or p[-1][0] != "JP" or not isinstance(p[-1][1], int) or not 0x100 <= p[-1][1] < 0x1000:
                continue
            if any(
                op[0] in (*link.BR, "label", "PSET", "WORD", "JPBA", "RETS", "RET", "RETD", "CALZ")
                for op in p[:-1]
            ):
                continue
            # Keep the entry on the destination page when possible.
            twins = [b for b, q in programs if q == p]
            best = min(twins, key=lambda b: (b >> 8 != p[-1][1] >> 8, b))
            if best != a and len(p) > 2:
                programs[i] = (a, [("JP", best)])
    try:
        words, labels, _, used = link.link(chunks, programs)
    except link.LinkError as e:
        raise ValueError(str(e)) from None
    return {a: [words[i] for i in range(a, a + n)] for a, n in used.items()}, labels


def scoring(mode, digits):
    """Common arcade payout routine. X and Y pages set by the caller, A returns hearts."""
    return [
        ("label", "score"),
        ("LDY", mode),
        ("LDX", digits),
        ("LDPX", "A", "MX"),
        ("LDPX", "B", "MX"),
        ("CPI", "MY", 1),
        ("JPZ", "bank"),
        ("CP", "A", "B"),
        ("JPZ", "match"),
        ("CP", "A", "MX"),
        ("JPZ", "pair"),
        ("CP", "B", "MX"),
        ("JPZ", "pair"),
        ("JP", "lose"),
        ("label", "match"),
        ("CP", "A", "MX"),
        ("JPNZ", "pair"),
        ("CPI", "A", 7),
        ("JPZ", "jackpot"),
        ("JP", "big"),
        ("label", "bank"),
        ("CPI", "A", 1),
        ("JPC", "lose"),
        ("JPNZ", "twenty"),
        ("CPI", "B", 7),
        ("JPC", "lose"),
        ("JP", "pair"),
        ("label", "twenty"),
        ("CPI", "B", 1),
        ("JPZ", "jackpot"),
        ("JPC", "big"),
        ("label", "lose"),
        ("LDI", "A", 0),
        ("JP", "pay"),
        ("label", "jackpot"),
        ("LDI", "A", 4),
        ("JP", "pay"),
        ("label", "big"),
        ("LDI", "A", 2),
        ("JP", "pay"),
        ("label", "pair"),
        ("LDI", "A", 1),
        ("label", "pay"),
    ]


def prize(game, digits):
    a, b, c = digits
    if game == "21":
        return {17: 1, 18: 1, 19: 1, 20: 2, 21: 4}.get(10 * a + b, 0)
    return 4 if a == b == c == 7 else 2 if a == b == c else int(len(set(digits)) == 2)


def pack_closed(fixed, fragments, holes):
    """Exhaustive placement for small sets of closed fragments in audited holes.

    Rank by emitted length, then bank transfers, then largest surviving run.
    Link every candidate since the page of a target affects its callers.
    """
    from itertools import permutations

    if not 0 < len(fragments) <= len(holes) <= 7 or not all(link.ends_closed(f) for f in fragments):
        raise ValueError("Expected closed fragments in up to seven verified runs")
    best = None
    for positions in permutations(holes, len(fragments)):
        try:
            blocks, labels = compile_windows(
                fixed + [(a, b, f) for (a, b), f in zip(positions, fragments)], banks=2
            )
        except ValueError:
            continue
        transfers = sum(
            (w & 0xFE0) == 0xE40 and (w & 16) != (a >> 8 & 16) for a, words in blocks.items() for w in words
        )
        rank = (
            sum(map(len, blocks.values())),
            transfers,
            -max(b - a - len(blocks.get(a, ())) for a, b in holes),
        )
        if best is None or rank < best[0]:
            best = rank, blocks, labels
    if best is None:
        raise ValueError("No safe placement for these fragments")
    return best[1:]
