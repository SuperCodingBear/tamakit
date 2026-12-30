from itertools import combinations


def route(free, length, first=None, last_min=1):
    """Group fragments by page. Cross a page once and end each group
    with its longest run, which can afford a two-word outgoing jump.
    """
    from .bank_link import spans

    runs = spans(free)
    pieces = [r for r in runs if r[1] >= 2 and r[0] != first]
    prefix = [] if first is None else [(first, dict(runs)[first])]
    maximum = 0
    best = None
    for count in range(int(not prefix), len(pieces) + 1):
        for subset in combinations(pieces, count):
            groups = {}
            for a, n in subset:
                groups.setdefault(a >> 8, []).append((a, n))
            pages = sorted(groups, key=lambda p: (first is None or p != first >> 8, max(n for a, n in groups[p])))
            order = prefix + [r for p in pages for r in sorted(groups[p], key=lambda r: (r[1], r[0]))]
            sizes = [n - (1 + (a >> 8 != b >> 8)) for (a, n), (b, _) in zip(order, order[1:])]
            # A two-word window cannot carry data as well as a far JP.
            if 0 in sizes:
                continue
            cap = sum(sizes) + order[-1][1]
            maximum = max(maximum, cap)
            if cap < length or length - sum(sizes) < last_min:
                continue
            overhead = sum(n for a, n in order) - cap
            rank = (overhead, len(order), cap, order)
            if best is None or rank < best[0]:
                best = rank, [(a, n) for (a, _), n in zip(order, sizes + [length - sum(sizes)])]
    return (best[1] if best else None), min(35, maximum)
