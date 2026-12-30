"""Check public fingerprints against the full, digest-pinned exclusion list.
Requires the native emulator. Never save intermediate pixel data."""

import json
from hashlib import sha256
from pathlib import Path
from tamakit import artcheck, petmaps, petrules, sprites
from tools.semantic import Index


def generate(index, root):
    paths = {sha256(p.read_bytes()).digest(): str(p) for p in Path(root).glob("*.bin")}
    from tamakit import otherpets

    tiles = set(map(bytes, index.tiles))
    for key, w in index.source.items():
        if key.startswith(("P1", "P2")):
            images = [sprites.frame(w, *p) for seq in sprites.poses(w).values() for p in seq]
        else:
            data = otherpets.to_bytes(w)
            path = paths[sha256(data).digest()]
            clips = petrules.character_pictures(petmaps.find(data), path)
            images = [screen for seq in clips.values() for screen in seq]
        for image in images:
            tiles.update(artcheck.windows(image))
    ids = {
        artcheck.fingerprint(t)
        for t in tiles
        if 12 <= int.from_bytes(t, "little").bit_count() <= 52 and len(set(t)) >= 4
    }
    return (json.dumps(sorted(ids), separators=(",", ":")) + "\n").encode()


if __name__ == "__main__":
    import sys

    raw = generate(Index(sys.argv[1]), sys.argv[1])
    print(len(json.loads(raw)), sha256(raw).hexdigest())
    with Path(sys.argv[2]).open("xb") as f:
        f.write(raw)
