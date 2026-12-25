# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Hash-checked patches: apply a tamakit-patch/1 file to a base ROM, or write it as a standalone Python script."""
import hashlib, json


class PatchError(Exception):
    pass


def apply(patch, data):
    if hashlib.sha256(data).hexdigest() != patch['base']['sha256']:
        raise PatchError(f'this patch is for {patch["base"]["id"]} (SHA-256 {patch["base"]["sha256"][:16]}...); the given ROM is different')
    w = [data[2 * i] << 8 | data[2 * i + 1] for i in range(len(data) // 2)]
    w += [0xFFF] * (patch['output']['words'] - len(w))
    for a, old, new in patch['changes']:
        a = int(a, 16); old = [int(x, 16) for x in old.split()]; new = [int(x, 16) for x in new.split()]
        if w[a:a + len(old)] != old: raise PatchError(f'0x{a:04X}: the ROM does not contain the words this patch replaces')
        w[a:a + len(new)] = new
    out = bytes(b for x in w for b in (x >> 8, x & 0xFF))
    if hashlib.sha256(out).hexdigest() != patch['output']['sha256']: raise PatchError('result does not match the expected output hash')
    return out


SCRIPT = '''#!/usr/bin/env python3
"""{title}
Applies to: {base_id} (SHA-256 {base_sha}). Output SHA-256 {out_sha}.
usage: python3 {{script}} BASE.bin OUTPUT.bin      (the base ROM is never modified)
Made with tamakit; needs only Python 3."""
import hashlib, json, sys
PATCH = json.loads({blob!r})
{apply_src}
if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__.replace('{{script}}', sys.argv[0]))
    src, dst = sys.argv[1:]
    if src == dst: sys.exit('refusing to overwrite the base ROM; give a different output file')
    try: out = apply(PATCH, open(src, 'rb').read())
    except PatchError as e: sys.exit('not applied: ' + str(e))
    open(dst, 'wb').write(out); print('wrote', dst)
'''


def script(patch):
    import inspect
    src = inspect.getsource(PatchError) + '\n\n' + inspect.getsource(apply)
    return SCRIPT.format(title=patch.get('project') or 'tamakit patch', base_id=patch['base']['id'], base_sha=patch['base']['sha256'],
                         out_sha=patch['output']['sha256'], blob=json.dumps(patch, separators=(',', ':')), apply_src=src)
