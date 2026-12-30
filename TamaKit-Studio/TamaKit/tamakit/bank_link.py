"""Place generated pictures and closed scene handlers in proven bank 1 windows."""

from itertools import combinations
from . import (
    compressed_link,
    bases,
    character_room,
    duo,
    garden,
    otherpets,
    rommap,
    scene,
    stage_link,
    stock_pack,
    variants,
)
from .cpu6200 import Cpu


def addresses(gaps):
    return {i for a, n in gaps for i in range(a, a + n)}


def spans(free):
    return [(a, n) for p in sorted({i >> 8 for i in free}) for a, n in rommap.runs(i for i in free if i >> 8 == p)]


def chain(free, length, *, first=None, preserve=False, atomic=False):
    """Pack a stream with a two-word jump allowance between pieces.
    By default prefer fewer transfers. In preserve mode also try extra
    fragments to leave a longer run for a closed game handler.
    """
    gaps = [(a, n) for a, n in spans(free) if n > 2 and a != first]
    prefix = [] if first is None else [(first, dict(spans(free))[first])]
    choices = []
    for count in range(int(not prefix), len(gaps) + 1):
        if atomic and count > 1:
            break
        if choices and (not preserve or count > (4 if first else 3)):
            break
        for items in combinations(gaps, count):
            runs = prefix + list(items)
            if sum(n - 2 for a, n in runs) + 2 < length:
                continue
            for last in items or prefix:
                order = [r for r in runs if r != last] + [last]
                left = length
                chunks = []
                for a, n in order:
                    take = min(left, n - 2 if a != last[0] else n)
                    chunks.append((a, take))
                    left -= take
                if left or chunks[-1][1] < 2:
                    continue
                used = [(a, n + 2 * int(i < len(chunks) - 1)) for i, (a, n) in enumerate(chunks)]
                remaining = free - addresses(used)
                choices.append(
                    (
                        -max((n for a, n in spans(remaining)), default=0),
                        len(chunks),
                        sum(n for a, n in runs),
                        chunks,
                        remaining,
                    )
                )
    if choices:
        _, _, _, chunks, remaining = min(choices, key=lambda x: x[:4])
        free.intersection_update(remaining)
        return chunks
    raise ValueError(
        f"Cannot place a {length}-word stream in the remaining bank 1 gaps. Simplify the scene or share more settings."
    )


class Pictures:
    """One entry per draw. A repeated bitmap can use one bank-local CALL target."""

    def __init__(self, gaps, pictures, game, preserve=False, compact=False):
        self.compact = compact
        self.preserve = preserve
        self.free = addresses(gaps)
        self.windows = []
        self.pictures = pictures
        self.calls = {}
        self.count = 0
        self.repeats = {}
        for op, x, *_ in game["draw"]:
            if op == "sprite" and x in pictures:
                cols = tuple(garden.columns(pictures[x]))
                self.repeats[cols] = self.repeats.get(cols, 0) + 1

    def stream(self, name, ops):
        # An ending JP to bank 0 always needs PSET, even for a small offset.
        size = len(ops) + int(ops[-1][0] == "JP")
        if self.compact and ops[0][0] != "PSET":
            chunks, _ = compressed_link.route(self.free, size, last_min=2 if ops[-1][0] == "JP" else 1)
            if not chunks:
                raise ValueError(
                    "No room for this arcade sprite alongside the character. Simplify the drawing or remove a sprite."
                )
        else:
            chunks = chain(self.free, size, preserve=self.preserve, atomic=ops[0][0] == "PSET")
        start = chunks[0][0]
        for i, (a, n) in enumerate(chunks):
            label = name if i == 0 else f"{name}_{i}"
            code = [("label", label)]
            if i + 1 < len(chunks):
                code += ops[:n] + [("JP", f"{name}_{i + 1}")]
                ops = ops[n:]
                n += 1 + int(a >> 8 != chunks[i + 1][0] >> 8)
            else:
                code += ops
            self.free.difference_update(range(a, a + n))
            self.windows.append((a, a + n, code))

        return start

    def draw(self, x):
        cols = tuple(garden.columns(self.pictures[x]))
        self.count += 1
        name = f"paint{self.count}"
        back = name + "_back"
        ops = [("LBPX", v) for v in cols]
        if self.repeats[cols] > 1:
            if cols not in self.calls:
                tile = "tile" + str(self.count)
                target = self.stream(tile, ops[:-1] + [("RETD", cols[-1])])
                self.calls[cols] = (tile, target)
            tile, target = self.calls[cols]
            ops = [("PSET", target >> 8), ("CALL", tile)]
        self.stream(name, ops + [("JP", back)])
        return [("JP", name), ("label", back)]


def build(raw, edited, art, game, ship=None, *, times=None, p1_lcd=True):
    key = otherpets.identify(raw)["id"].lower()
    if key not in (*stage_link.MODELS,) or (
        game and game not in (duo.source(), duo.trio()) and (not scene.is_scene(game))
    ):
        raise ValueError("Choose a supported vintage scene or BEAM + BOLT for linking.")
    stock = bases.words(raw)
    art, wide = (art, None)
    if key in stage_link.MODELS:
        art, expanded = stage_link.prepare(key, art)
    if art is None:
        words, owned, size = (list(edited), set(), None)
    else:
        words, _, owned, size = character_room.place(raw, edited, art, False, relocate=True)
    budget = character_room.report(stock, words, key, False, False, owned, size)
    w, _ = stock_pack.apply(raw, words, budget)
    cells = [(kind, label) for _, n, kind, label in budget["rom_map"] for _ in range(n)]
    if key in stage_link.MASK and p1_lcd:
        from . import digital_lcd

        digital_lcd.adapt(key, stock, w, cells)
        budget["p1_lcd"] = True
    pack = budget["stock_pack"]
    free = addresses(pack["gaps"])
    pool = pack["saved"]
    if key in stage_link.MODELS and expanded:
        pool += stage_link.place(key, w, stock, edited, cells, free, expanded, budget)
    available = set(free)
    labels = {}
    if game:
        from .relocate import validate_helpers

        validate_helpers(key, stock, edited)
        stats = {}
        if game in (duo.source(), duo.trio()) and ship is not None:
            character_room.validate("mask", ship)
        try:
            blocks, labels = scene.assemble(
                key, game, relocate=True, stats=stats, bank_gaps=spans(free), ship=ship
            )
        except ValueError:
            if key in stage_link.MODELS:
                raise
            spare = (0x11F5, 11)
            blocks, labels = scene.assemble(
                key, game, relocate=True, stats=stats, bank_gaps=spans(free) + [spare], ship=ship, preserve=True
            )
        for a, block in blocks.items():
            for i, v in enumerate(block, a):
                if i in free:
                    free.remove(i)
                elif i in owned or w[i] != stock[i] or cells[i][0] not in ("stock", "candidate"):
                    raise ValueError(f"Another edit uses arcade word {i:04X}.")
                w[i] = v
                cells[i] = ("game", "Linked " + game["title"])
        budget["game"] = sum(map(len, blocks.values()))
        budget["linked"] = {"labels": labels, "layouts": stats["layouts"]}
    if times is not None:
        if not game or key not in stage_link.MASK:
            raise ValueError("Separate timers need a linked Digimon arcade.")
        gaps = [(a, n) for a, n in stats["gaps"] if a < 4096]
        for i in addresses(gaps):
            if i in owned or w[i] != stock[i] or cells[i][0] not in ("stock", "candidate"):
                raise ValueError("Another edit uses the timer window.")
            cells[i] = ("free", "Unused arcade space")
        pack["timers"], _ = stock_pack.split(key, stock, w, cells, {"gaps": gaps}, times, keep=2)
    if any((b in free for a, b in rommap.targets(w))):
        raise ValueError("An instruction targets unused bank 1 space.")
    budget["rom_map"] = rommap.pack(cells)
    budget["bank_link"] = dict(
        recovered=budget.get("compressed", {}).get("pool", pool),
        art=budget.get("compressed", {}).get("words", pool - len(available)),
        game=len(available) - len(free),
        left=len(free),
    )
    pack.update(gaps=spans(free), largest=max((n for a, n in spans(free)), default=0))
    for j, bank in enumerate(budget["banks"]):
        bank["changed"] = sum((w[i] != stock[i] for i in range(4096 * j, 4096 * (j + 1))))
    log = [
        f"word {i:04X} byte {2 * i:04X}: {edited[i]:03X} -> {v:03X}  {cells[i][1]}"
        for i, v in enumerate(w)
        if edited[i] != v
    ]
    return (w, log, budget)
