"""Route Digital Monster's screen buffer to the P1 LCD used by Studio."""

from . import rommap

# First icon writer of the two rows, with lengths of the single and
# triple icon groups. The right-hand half already has the P1 pin order.
LAYOUT = {
    "digi-v1": (0x19C7, 2, 0x19DE, 3),
    "digi-v1ja": (0x19C7, 2, 0x19DE, 3),
    "digi-v1es": (0x19C7, 2, 0x19DE, 3),
    "digi-v2": (0x19BD, 2, 0x19D4, 3),
    "digi-v3": (0x19C2, 1, 0x19D8, 1),
    "digi-v4": (0x19C4, 1, 0x19DA, 1),
}


def adapt(key, stock, words, cells):
    """For exact images authenticated by stock_pack. Preserve loop trip counts."""
    top, first, bottom, blanks = LAYOUT[key]
    targets = list(rommap.targets(words))
    for start, one, three, band in [(top, first, 6, 1), (bottom, 1, blanks, 5)]:
        left = start + one
        right = left + 4 + three
        end = right + 4
        # Firmware sends icon, 8 columns, three icons, 8 columns.
        # P1 needs 8 columns, icon, 8 columns, three icons.
        if words[start:end] != stock[start:end] or any(
            cells[i][0] not in ("stock", "candidate") for i in range(start, end)
        ):
            raise ValueError("Another edit uses the Digimon LCD transfer.")
        if any(start <= dst < end and src not in (left + 3, right + 3) for src, dst in targets):
            raise ValueError("Unexpected jump into the LCD transfer.")
        output = []
        for addr, group, n, stop in [(left, start, one, band), (right, left + 4, three, band + 1)]:
            loop = stock[addr : addr + 4]
            if _site_hash(loop[:2]) != '34daf710ecc3b03d719dcdc6a486e2200223fd6d8545440514efb42f5813d948' or loop[2] != 0xA60 | stop or loop[3] != 0x700 | (addr & 255):
                raise ValueError("Unexpected LCD copy loop.")
            loop[-1] = 0x700 | ((start + len(output)) & 255)
            output.extend(loop)
            output.extend(stock[group : group + n])
        words[start:end] = output
        cells[start:end] = [("held", "P1 LCD column routing")] * len(output)


def standalone(raw, edited, budget):
    """Apply the wiring change alone or after an unlinked installation."""
    import hashlib
    from . import bases, variants

    digest = hashlib.sha256(raw).hexdigest()
    key = next((name for name in LAYOUT if variants.HASHES[name] == digest), None)
    if not key or len(edited) != 8192:
        raise ValueError("Choose a supported Digimon ROM to change LCD routing.")
    stock = bases.words(raw)
    cells = [(kind, title) for _, n, kind, title in budget["rom_map"] for _ in range(n)]
    words = list(edited)
    adapt(key, stock, words, cells)
    budget["rom_map"] = rommap.pack(cells)
    budget["p1_lcd"] = True
    budget["banks"][1]["changed"] = sum(v != w for v, w in zip(stock[4096:], words[4096:]))
    log = [
        f"word {i:04X} byte {2*i:04X}: {old:03X} -> {new:03X}  P1 LCD column routing"
        for i, (old, new) in enumerate(zip(edited, words))
        if old != new
    ]
    return words, log

from .sites import fingerprint as _site_hash
