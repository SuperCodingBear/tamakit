"""Vintage character placement and preview. All sizes are E0C6200 words."""

from pathlib import Path
import json
from . import bases, duo, garden, otherpets, rommap, variants, vintage_slots


class Writes(list):
    def __init__(self, source):
        super().__init__(source)
        self.used = set()

    def __setitem__(self, index, value):
        if isinstance(index, slice):
            self.used.update(range(*index.indices(len(self))))
        else:
            self.used.add(index)
        super().__setitem__(index, value)


def starter(key, words):
    art = json.loads((Path(bases.REPO) / "games/garden.json").read_text())[key]
    return art


def validate(key, art):

    def bitmap(rows, width, height):
        if (
            not isinstance(rows, list)
            or len(rows) != height
            or any((not isinstance(r, str) or len(r) != width or set(r) - set("#.") for r in rows))
        ):
            raise ValueError(f"Expected a {width} × {height} drawing.")

    bitmap(art, 8, 8)
    return (8, 8)


def place(raw, edited, art, slots, *, relocate=False):
    key = otherpets.identify(raw)["id"].lower()
    from . import virtual

    profile = art if key in variants.XP and isinstance(art, dict) else None
    if profile is not None:
        art = profile["drawing"]
    size = validate(key, art)
    stock = bases.words(raw)
    if relocate:
        from .relocate import validate_helpers

        validate_helpers(key, stock, edited)
    from . import scene

    paired = slots == duo.source() or (relocate and scene.is_scene(slots))
    if slots and (not paired):
        raise ValueError("Choose stock activities, BEAM + BOLT or enable relocation for a custom scene.")
    start = vintage_slots.patch(raw, preserve=slots, relocate=relocate)[0] if paired else stock
    target = Writes(start)
    result = garden.build(raw, {key: art}, target=target, relocate=paired and (not relocate), as_words=True)
    if profile is not None:
        result = Writes(result)
        if key in variants.XP:
            virtual.apply(key, result, profile["settings"])
            target.used.update(range(0xD00, 0xD63 if key.startswith("digi-v1") else 0xD67))
        target.used.update(result.used)
    owned = target.used | {i for i, (a, b) in enumerate(zip(stock, result)) if a != b}
    if paired:
        for a, block in vintage_slots.assemble(key, slots, relocate=relocate, original_words=stock)[0].items():
            if relocate and result[a : a + len(block)] != block:
                raise ValueError("Arcade overlaps character code")
            owned.update(range(a, a + len(block)))
    log = []
    out = list(edited)
    for i in sorted(owned):
        if edited[i] != stock[i]:
            raise ValueError(
                f"Another edit uses word 0x{i:04X} reserved by custom forms. Undo that edit or remove the forms."
            )
        if result[i] != edited[i]:
            log.append(f"word {i:04X} byte {2 * i:04X}: {edited[i]:03X} -> {result[i]:03X}  custom forms")
            out[i] = result[i]
    return (out, log, owned, size)


def report(stock, words, key, slots, variant, owned, size, *, relocate=False):
    ranges = rommap.vintage(stock, words, key if slots else None, preserve=variant, relocate=relocate)
    cells = [(kind, title) for _, n, kind, title in ranges for i in range(n)]
    if size:
        for i in owned:
            if cells[i][0] != "game":
                cells[i] = ("held", "Character artwork and supporting code")
    banks = []
    for start in (0, 4096):
        bank = range(start, start + 4096)
        runs = list(rommap.runs((i for i in bank if cells[i][0] == "candidate")))
        banks.append(
            dict(
                changed=sum((words[i] != stock[i] for i in bank)),
                candidate=sum((n for a, n in runs)),
                largest=max((n for a, n in runs), default=0),
            )
        )
    extra = {}
    if relocate and isinstance(variant, dict):
        from .relocate import measure

        extra["packing"] = measure(key, stock, words, owned, variant)
        for a, n in extra["packing"]["gaps"]:
            cells[a : a + n] = [("free", "Unused arcade window")] * n
    return dict(
        **extra, banks=banks, art=size, game=sum((k == "game" for k, t in cells)), rom_map=rommap.pack(cells)
    )
