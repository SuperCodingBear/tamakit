"""Offline rejection of known LCD details. A match is a reason to review,
and absence of a match cannot attest authorship."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json

FILE = Path(__file__).with_name('data') / 'art_guard.json'
EXPECTED = 'c2c75b606214bfb4cb8a0f076188bfbe28d8f1c314392347b249f208eef3d125'
REV = bytes(int(f'{i:08b}'[::-1], 2) for i in range(256))
NEG = bytes(reversed(range(256)))


def windows(rows):
    for y in range(len(rows)-7):
        cols = bytes(sum(1 << i for i, r in enumerate(rows[y:y+8]) if r[x]=='#')
                     for x in range(len(rows[0])))
        for x in range(len(cols)-7):
            yield cols[x:x+8]


def fingerprint(tile):
    # Reflect across diagonal, then canonicalize axes and polarity.
    n = int.from_bytes(tile, 'little')
    for shift, mask in ((7,0x00AA00AA00AA00AA),(14,0x0000CCCC0000CCCC),(28,0x00000000F0F0F0F0)):
        t = (n ^ (n >> shift)) & mask
        n ^= t ^ (t << shift)
    other = n.to_bytes(8,'little')
    a = min(min(v, v[::-1], v.translate(NEG), v[::-1].translate(NEG))
            for v in (tile, other, tile.translate(REV), other.translate(REV)))
    return sha256(b'TK-art-v1/'+a).hexdigest()[:32]


@lru_cache(maxsize=1)
def guard():
    raw = FILE.read_bytes()
    if sha256(raw).hexdigest() != EXPECTED:
        raise ValueError('The artwork check is damaged. Reinstall Studio.')
    return frozenset(json.loads(raw))


def check(rows):
    blocked = guard()
    for tile in set(windows(rows)):
        n = int.from_bytes(tile, 'little')
        if fingerprint(tile) in blocked or (11 <= n.bit_count() <= 53 and any(
                fingerprint((n ^ (1 << i)).to_bytes(8,'little')) in blocked for i in range(64))):
            raise ValueError('Drawing resembles a known LCD detail. Redraw that area with your own design.')
