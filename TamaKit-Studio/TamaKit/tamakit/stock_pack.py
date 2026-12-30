"""Final, opt-in pass over identified vintage dumps. Never infer space from padding."""

import hashlib
from . import bases, evotime, rommap, variants
from .cpu6200 import Cpu


def records(key, stock):
    """Exclusive ends and lower bounds of ordinary byte writers. JPBA entry
    points are page-local pose selectors, fixed-stride glyphs or explicit rows.
    Never scan arbitrary executable tables for apparent duplicates.
    """
    if key in ("angel", "morino"):
        for a in range(0x1D00, 0x1F00, 8):
            yield a, a + 8
    elif key == "tamaotch":
        for a in (0x1371, 0x1386, 0x16B9, 0x1BC7, 0x1D2C, 0x1D90):
            yield a, a + 3
    elif key.startswith("digi-") or key == "mothra":
        pages = list(range(0x13, 0x1D))
        if key.startswith("digi-"):
            pages.extend([0x1D, 0x1F])
        for p in pages:
            base = p << 8
            # ID dispatch through the first 15 words. Restrict sharing to
            # uninterrupted LBPX ... RETD suffixes within a single page.
            for last in range(base + 0x1A, base + 256):
                if stock[last] >> 8 != 1:
                    continue
                a = last
                while a > base + 0x18 and stock[a - 1] >> 8 == 9:
                    a -= 1
                yield a, last + 1


def fold(key, stock, w, cells):
    targets = {b for _, b in rommap.targets(w)} | {b for _, b in rommap.targets(stock)}
    groups = {}
    for a, end in records(key, stock):
        if w[end - 1] >> 8 != 1 or any(x >> 8 != 9 for x in w[a : end - 1]):
            continue
        if any(w[i] != stock[i] or cells[i][0] != "stock" for i in range(a, end)):
            continue
        for i in range(a, end - 2):
            if targets.isdisjoint(range(i + 1, end)) and w[i - 1] >> 5 != 0x72:
                groups.setdefault(tuple(w[i:end]), []).append(i)
    changed, retained, folds = set(), set(), []
    for tail, starts in sorted(groups.items(), key=lambda item: -len(item[0])):
        n = len(tail)
        for a in starts:
            src = range(a, a + n)
            if not changed.isdisjoint(src) or not retained.isdisjoint(src):
                continue
            candidates = [b for b in starts if a != b and changed.isdisjoint(range(b, b + n))]
            if not candidates:
                continue
            b = min(candidates, key=lambda b: (a >> 8 != b >> 8, b not in retained))
            jump = ([] if a >> 8 == b >> 8 else [0xE40 | (b >> 8)]) + [b & 255]
            saved = n - len(jump)
            changed.update(src)
            retained.update(range(b, b + n))
            w[a : a + n] = jump + [0xFFF] * saved
            cells[a : a + n] = [("held", f"Picture jump to {b:04X}")] * len(jump) + [
                ("free", "Shared picture tail")
            ] * saved
            folds.append((a, b, n, saved))
    return folds


def split(key, stock, w, cells, packing, times, *, keep=0):
    if not key.startswith("digi-") or not isinstance(times, dict) or set(times) != {"8", "9"}:
        raise ValueError("Independent timers require Digimon IDs 8 and 9.")
    if any(v is not None and (type(v) is not int or not 0 <= v <= 15) for v in times.values()):
        raise ValueError("Choose a timer step from 0 to 15.")
    words = w.copy()
    # Move the leaf routine. Keep its old CALL target as a two-word trampoline.
    h = 0xC65 if key.startswith("digi-v1") else 0xC69 if key == "digi-v4" else 0xC6B
    # The linked ship leaves eight consecutive words. Keep the two
    # straight-line loads at the original CALL target in that layout.
    if keep not in (0, 2) or keep and _site_hash(w[h:h + 2]) != '7b7768b68ed39810a8bff20ee7c3ab1d1efd9d0af856d78b13316027f87d6f23':
        raise ValueError("Unexpected evolution helper prefix.")
    width = 10 - keep
    gaps = packing.get("gaps", [])
    usable = [(n, a) for a, n in gaps if n >= width and a >> 8 == (a + width - 1) >> 8 and a < 4096]
    if not usable:
        raise ValueError(
            f"Timers need {width} adjacent bank 0 words. Enable relocation with BEAM + BOLT."
        )
    n, dst = min(usable)
    if (
        w[h : h + 10] != stock[h : h + 10]
        or w[dst : dst + width] != stock[dst : dst + width]
        or any(h < b < h + 10 for _, b in rommap.targets(w))
        or any(cells[i][0] != "free" for i in range(dst, dst + width))
    ):
        raise ValueError("Timer relocation conflicts with another edit.")
    w[dst : dst + width] = w[h + keep : h + 10]
    w[h + keep : h + keep + 2] = [0xE40 | (dst >> 8), dst & 255]
    cells[dst : dst + width] = [("held", "Moved evolution helper")] * width
    cells[h + keep : h + keep + 2] = [("held", "Evolution helper jump")] * 2
    result = {}
    for ch, new in ((8, h + keep + 2), (9, h + keep + 5)):
        path = 0xC00 + stock[0xC00 + ch]
        # ID 8 on V1-V3 jumps again after CALL. Follow the real path.
        old = evotime.word_of(stock, ch)
        if (
            w[path + 2] != stock[path + 2]
            or w[old] >> 4 != 0xE2
            or w[old + 1] >> 8 != 0
            or w[0xC00 + stock[path + 2]] != 0x400 | (h & 255)
        ):
            raise ValueError("Unexpected Digimon settings path.")
        step = times[str(ch)]
        if step is None:
            step = w[old] & 15
        w[path + 2] = new & 255
        w[new : new + 3] = [0x400 | (h & 255), 0xE20 | step, w[old + 1]]
        cells[path + 2] = ("held", f"ID {ch} timer jump")
        cells[new : new + 3] = [("held", f"ID {ch} timer")] * 3
        result[str(ch)] = step
    if not keep:
        w[h + 8 : h + 10] = [0xFFF] * 2
        cells[h + 8 : h + 10] = [("free", "Unused helper space")] * 2
    packing["gaps"] = [(a, l) for a, l in gaps if a != dst] + (
        [(dst + width, n - width)] if n > width else []
    )
    packing["largest"] = max((l for a, l in packing["gaps"]), default=0)
    for ch in range(1, 15):
        old, new = evotime.word_of(words, ch), evotime.word_of(w, ch)
        expected = result.get(str(ch), None if old is None else words[old] & 15)
        if (None if new is None else w[new] & 15) != expected:
            raise ValueError(f"Unexpected timing change for ID {ch}.")
    return result, None if keep else h + 8


def pack_reef(w, cells):
    """Rebuild the five generated JPBA destinations together, preserving edited loaders."""
    start, end = 0x168F, 0x16B7
    if not all(cells[i][0] == "held" for i in range(0x1689, end)):
        return []
    if w[0x1689] != 0xFE8 or w[0x168A:start] != list(range(0x8F, 0xB7, 8)):
        raise ValueError("Unexpected Umino form dispatcher.")
    if any(start <= b < end and not 0x168A <= a < start for a, b in rommap.targets(w)):
        raise ValueError("Unexpected reference to a Umino settings record.")
    old = w.copy()
    cursor = start
    for i, donor in enumerate((0x132A, 0x1342, 0x134A, 0x1352, 0x133A)):
        a = start + 8 * i
        row = old[a : a + 8]
        if row == old[donor : donor + 8]:
            row = [0xE53, donor & 255]
        w[0x168A + i] = cursor & 255
        w[cursor : cursor + len(row)] = row
        cells[cursor : cursor + len(row)] = [("held", f"ID {10+i} settings")] * len(row)
        cursor += len(row)
    w[cursor:end] = [0xFFF] * (end - cursor)
    cells[cursor:end] = [("free", "Shared form settings")] * (end - cursor)
    for ch in range(10, 15):

        def load(image):
            c = Cpu(image).call(0x1689, a=ch, b=8, x=0x81, limit=64)
            return c.m, c.x, c.y, c.a, c.b, c.sp, c.c, c.z, c.d, c.i

        if load(w) != load(old):
            raise ValueError(f"Umino settings mismatch for ID {ch}.")
    return [(cursor, end - cursor)] if cursor < end else []


def apply(raw, words, budget, *, graphics=True, times=None):
    digest = hashlib.sha256(raw).hexdigest()
    key = next((k for k, v in variants.HASHES.items() if v == digest), None)
    if not key or len(words) != 8192 or "stock_pack" in budget:
        raise ValueError("Stock packing requires a fresh, identified vintage build.")
    stock, w = bases.words(raw), list(words)
    cells = [(k, t) for _, n, k, t in budget["rom_map"] for _ in range(n)]
    folds = fold(key, stock, w, cells) if graphics else []
    gaps = [(a + n - s, s) for a, b, n, s in folds]
    if graphics and key == "umino":
        gaps.extend(pack_reef(w, cells))
    saved = sum(n for a, n in gaps)
    largest = max((n for a, n in gaps), default=0)
    timers = None
    packing = dict(budget.get("packing", {}))
    if times is not None:
        timers, spare = split(key, stock, w, cells, packing, times)
        gaps.append((spare, 2))
        budget["packing"] = packing

    def picture(image, a):
        c = Cpu(image).call(a, x=0x230, limit=256)
        return c.m, c.x, c.y, c.a, c.b, c.sp, c.c, c.z, c.d, c.i

    for a, b, n, s in folds:
        if picture(words, a) != picture(w, a):
            raise ValueError(f"Picture mismatch at {a:04X}.")
    budget["stock_pack"] = dict(
        saved=saved,
        largest=largest,
        folds=folds,
        gaps=sorted(gaps),
        timers=timers,
    )
    budget["rom_map"] = rommap.pack(cells)
    for bank, b in enumerate(budget["banks"]):
        b["changed"] = sum(stock[i] != w[i] for i in range(bank * 4096, (bank + 1) * 4096))
    return w, [
        f"word {i:04X} byte {2*i:04X}: {words[i]:03X} -> {x:03X}  stock packing"
        for i, x in enumerate(w)
        if x != words[i]
    ]

from tamakit.sites import fingerprint as _site_hash
