"""Package only an existing reviewed inventory. Never refresh the inventory from a working directory."""
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from tools.release_check import main as check, sha

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = 'TamaKit-Studio/TamaKit/tools/approved.json'


def repack(roms, target):
    dest = Path(target)
    if dest.exists():
        raise FileExistsError('Choose a new output path.')
    inventory = Path(__file__).with_name('approved.json').read_bytes()
    reviewed = json.loads(inventory)
    reviewed[INVENTORY] = sha(inventory)
    with tempfile.TemporaryDirectory() as tmp:
        candidate = Path(tmp, 'review.zip')
        with ZipFile(candidate, 'w') as z:
            for name, digest in sorted(reviewed.items()):
                if '!' in name:
                    continue  # checked recursively inside the approved ZIP
                if not name.startswith('TamaKit-Studio/'):
                    raise ValueError('Unexpected package root')
                file = ROOT / name[len('TamaKit-Studio/'):]
                if file.resolve() != file or ROOT not in file.parents:
                    raise ValueError('Invalid input path')
                data = file.read_bytes()
                if sha(data) != digest:
                    raise ValueError('Changed file requires review '+name)
                entry = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                entry.external_attr = 0o100644 << 16
                z.writestr(entry, data, compress_type=ZIP_DEFLATED)
        if check(roms, candidate):
            raise ValueError('Review failed')
        data = candidate.read_bytes()
        with dest.open('xb') as out:
            out.write(data)
        print('SHA-256', sha(data))


if __name__ == '__main__':
    repack(*sys.argv[1:])
