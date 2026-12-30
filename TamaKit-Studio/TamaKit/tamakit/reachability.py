"""Conservative reachability for P1/P2 first-match evolution tables.

Each decision can increase either lifetime counter up to 15. We deliberately
ignore the timing and survival constraints that may prevent those increases.
A missing path is a table conflict. A surviving path still needs play testing.
"""

from collections import deque

FINAL = 15


def entries(evolution):
    rows = {b["branch"]: b for b in evolution["branches"]}
    return {h: rows.get(b.get("same_as", h), {}).get("entries", []) for h, b in rows.items()}


def egg_starts(evolution, modules):
    """Use the same default hatch branch as modules.eggs.Eggs.plan."""
    if "eggs" not in modules:
        return {"A": 0, "B": 0} if {"two_eggs", "p2_two_eggs"} & modules.keys() else {"A": 0}
    first = {}
    for b in evolution["branches"]:
        for rule in b.get("entries", []):
            first.setdefault(rule["character"], rule["next_branch"])
    starts = {}
    for letter, e in zip("ABCD", modules["eggs"].get("eggs", [])):
        baby = e.get("baby", 1)
        starts[letter] = e.get("branch", 0 if baby == 1 else first.get(baby, FINAL))
    return starts


def paths(table, start):
    """Propagate non-dominated (care, discipline) pairs to a fixed point.

    To test a rule from a given pair we only need its smallest possible
    matching pair. If an earlier rule already wins there, it wins at every
    larger pair too. Separate pairs matter when two branches converge.
    """
    incoming = {h: set() for h in table}
    won = set()
    queue = deque([(start, 0, 0)])
    while queue:
        h, c, d = queue.popleft()
        if h == FINAL or h not in table:
            continue
        floors = incoming[h]
        if any(a <= c and b <= d for a, b in floors):
            continue
        floors.difference_update({(a, b) for a, b in floors if c <= a and d <= b})
        floors.add((c, d))
        prior = []
        for i, rule in enumerate(table[h]):
            a, b = rule["min_care_mistakes"], rule["min_discipline_mistakes"]
            x, y = max(c, a), max(d, b)
            if x <= 15 and y <= 15 and not any(m <= x and n <= y for m, n in prior):
                won.add((h, i))
                queue.append((rule["next_branch"], x, y))
            prior.append((a, b))
    return incoming, won


def reason(floors, rows, i):
    if not floors:
        return "No route from hatch reaches this branch. Check the starting branch and incoming rules."
    rule = rows[i]
    c, d = rule["min_care_mistakes"], rule["min_discipline_mistakes"]
    if any(r["min_care_mistakes"] <= c and r["min_discipline_mistakes"] <= d for r in rows[:i]):
        return "An earlier rule always wins. Move the more specific rule above it."
    limits = " or ".join(f"{a} care and {b} discipline" for a, b in sorted(floors))
    # An earlier row can impose a strict upper bound on one counter,
    # even when the current row itself lists only minimums.
    max_care = min(
        (r["min_care_mistakes"] - 1 for r in rows[:i] if r["min_discipline_mistakes"] <= d), default=15
    )
    max_disc = min(
        (r["min_discipline_mistakes"] - 1 for r in rows[:i] if r["min_care_mistakes"] <= c), default=15
    )
    if all(a > max_care for a, b in floors):
        conflict = f"this rule needs at most {max_care} care."
    elif all(b > max_disc for a, b in floors):
        conflict = f"this rule needs at most {max_disc} discipline."
    else:
        conflict = "an earlier rule wins for every possible pair."
    return (
        f"Entry requires at least {limits} mistakes. These carry forward. {conflict.capitalize()} "
        "Adjust the thresholds or the incoming route."
    )


def analyze(evolution, modules, stock=None):
    """Group identical issues across eggs. Keep inherited stock quirks separate."""
    table = entries(evolution)
    original = entries(stock) if stock else {}
    native_floors, native_hits = paths(original, 0)
    starts = egg_starts(evolution, modules)
    grouped = {}
    for egg, start in starts.items():
        floors, hits = paths(table, start)
        for h, rows in table.items():
            if not floors[h]:
                grouped.setdefault((h, None, None, False, reason(set(), rows, None)), []).append(egg)
                continue
            for i, r in enumerate(rows):
                if (h, i) in hits:
                    continue
                inherited = (
                    original.get(h) == rows
                    and (h, i) not in native_hits
                    and native_floors.get(h) == floors[h]
                )
                key = (h, i, r["character"], inherited, reason(floors[h], rows, i))
                grouped.setdefault(key, []).append(egg)
    issues = []
    for (h, i, ch, stock_only, why), eggs in grouped.items():
        label = "Branch " + str(h)
        if i is not None:
            label += f", rule {i+1} → ID {ch}"
        if len(starts) > 1:
            label += (" on egg " if len(eggs) == 1 else " on eggs ") + ", ".join(eggs)
        msg = label + " is unreachable through the care table. " + why
        if stock_only:
            msg += " This rule is unchanged from the original."
        issues.append(
            dict(
                branch=h,
                rule=None if i is None else i + 1,
                character=ch,
                eggs=eggs,
                stock=stock_only,
                message=msg,
            )
        )
    return issues


def project_issues(project, words):
    from .tables import CODECS

    mods = {m["use"]: m.get("params") or {} for m in project["modules"]}
    evo = mods.get("tables", {}).get("evolution")
    if not evo and "eggs" not in mods:
        return []
    stock = CODECS["evolution"].decode(words)
    return analyze(evo or stock, mods, stock)
