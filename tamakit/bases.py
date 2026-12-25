# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Known base ROMs and ROM identification.

The original size (E0C6S46 mask ROM, as dumped): 6,144 twelve-bit words = 12 KB (2 bytes per word). The toys' ROM is
burnt at the factory and can't be rewritten: every build is for emulators; 12 KB keeps the dump's size.
Emulator-only builds may use the full 13-bit address space: 8,192 words = 16 KB.
"""
import hashlib, json, os
WORDS_HW = 6144          # real chip
WORDS_EMU = 8192         # 13-bit program counter limit (tamalib / TamaTool)
EMPTY = 0xFFF            # unused word (NOP7) in our builds and in the stock ROMs' gaps

_ALL = {   # sha256 -> description
 'efd0eb757a052e109ec65e3e695653b63bbcd76506e9cdf17e3dd6bab2eb609a': dict(id='P1J', family='P1', language='Japanese', source='original dump'),
 '7ee70ec703f390e17f6a3a4c817ba6e6f6ea97a718969aefd8641b7e2e1aa6c8': dict(id='P2J', family='P2', language='Japanese', source='original dump'),
 '67b6388f26e2e3f15674932baf2fc2fb1c6f388cc0f16ea1aa0f441db1a4f43c': dict(id='P1-EN-retail', family='P1', language='English', source='Bandai retail English P1 (1997)', layout='P1-EN'),
}
from . import policy
BASES = {k: v for k, v in _ALL.items() if not policy.PUBLIC or v['source'] in policy.BANDAI_SOURCES}

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def words(data):
    if len(data) % 2: raise ValueError('odd file size: not a 12-bit-word ROM image')
    w = [data[2 * i] << 8 | data[2 * i + 1] for i in range(len(data) // 2)]
    bad = [i for i, x in enumerate(w) if x > 0xFFF]
    if bad: raise ValueError(f'word 0x{bad[0]:04X} has its top nibble set: not a P1/P2 ROM image')
    return w

def layouts(data):
    """the same ROM as other tools store it, each turned into the kit's layout (12-bit words, 2 bytes each, high
    byte first): as is; bytes swapped (low byte first); padded to 16 KB with blank words after 12 KB; packed (two
    words in three bytes, either nibble order). Yields (name, bytes). Only an exact known dump counts as a match."""
    yield 'as is', data
    if len(data) % 2 == 0: yield 'bytes swapped (low byte first)', bytes(b for i in range(0, len(data), 2) for b in (data[i + 1], data[i]))
    if len(data) == 2 * WORDS_EMU:
        for name, d in (('padded to 16 KB', data), ('padded to 16 KB, bytes swapped', bytes(b for i in range(0, len(data), 2) for b in (data[i + 1], data[i])))):
            yield name, d[:2 * WORDS_HW]
    if len(data) == 3 * WORDS_HW // 2:
        a, b = bytearray(), bytearray()
        for i in range(0, len(data), 3):
            x, y, z = data[i], data[i + 1], data[i + 2]
            for w in ((x << 4 | y >> 4), ((y & 0xF) << 8 | z)): a += bytes((w >> 8, w & 0xFF))
            for w in ((y & 0xF) << 8 | x, z << 4 | y >> 4): b += bytes((w >> 8, w & 0xFF))
        yield 'packed 12-bit', bytes(a); yield 'packed 12-bit (low nibble first)', bytes(b)

def recognise(data):
    """(canonical bytes, sha256, layout name) for a known dump in any layout above, else None"""
    for name, d in layouts(data):
        sha = hashlib.sha256(d).hexdigest()
        if sha in BASES: return d, sha, name
    return None

def why_not(data):
    """in words, why a file is not a ROM the kit can use"""
    n = len(data)
    if n not in (2 * WORDS_HW, 2 * WORDS_EMU, 3 * WORDS_HW // 2):
        return f'{n:,} bytes: a P1 / P2 dump is 12,288 bytes (or 16,384 padded, or 9,216 packed)'
    from . import policy
    if policy.PUBLIC:
        return (f'{n:,} bytes, SHA-256 {hashlib.sha256(data).hexdigest()[:12]}…: the right size, but not one of Bandai\'s own dumps. '
                'TamaKit uses only original Bandai ROMs (Japanese P1, Japanese P2, retail English P1), not translations '
                'or modified ROMs (also tried with bytes swapped and packed).')
    return (f'{n:,} bytes, SHA-256 {hashlib.sha256(data).hexdigest()[:12]}…: the right size, but not one of the dumps the kit knows '
            '(also tried with bytes swapped and packed). It may be a different dump, a modified ROM, or a save state.')

def size_report(w):
    """Which targets this image fits. The original size (12 KB) needs everything inside the first 6,144 words."""
    used_hi = [i for i in range(WORDS_HW, len(w)) if w[i] != EMPTY]
    fits_hw = len(w) <= WORDS_HW or not used_hi
    return dict(words=len(w), fits_real_hardware=fits_hw, fits_emulator=len(w) <= WORDS_EMU,
                words_above_12k=len(used_hi), first_word_above_12k=(f'0x{used_hi[0]:04X}' if used_hi else None))

def identify(path):
    data = open(path, 'rb').read(); sha = hashlib.sha256(data).hexdigest()
    rep = dict(file=os.path.basename(path), bytes=len(data), sha256=sha)
    r = recognise(data)
    if r and r[1] != sha:
        d, s2, how = r; w = words(d)
        return dict(rep, **size_report(w), kind='base', stored_as=how, **BASES[s2])
    try: w = words(data)
    except ValueError as e: return dict(rep, kind='invalid', problem=str(e))
    rep.update(size_report(w))
    if sha in BASES: return dict(rep, kind='base', **BASES[sha])
    gp = os.path.join(REPO, 'goldens', 'manifest.json')
    if os.path.exists(gp):
        for name, h in json.load(open(gp)).items():
            if h == sha: return dict(rep, kind='known build', build=name)
    return dict(rep, kind='unknown')
