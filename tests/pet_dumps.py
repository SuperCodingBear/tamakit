# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Where the tests find dumps of other pets. The kit ships none: set TAMAKIT_PET_DUMPS to a folder of your own
16 KB dumps, or the tests look in the folders this machine keeps them in. Missing dumps mean the tests are skipped."""
import glob, os
def find():
    """{sha256 prefix: path} of the dumps found"""
    import hashlib
    dirs = [os.environ['TAMAKIT_PET_DUMPS']] if os.environ.get('TAMAKIT_PET_DUMPS') else sorted(glob.glob('/home/claude/rom*_in'))
    out = {}
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, '*'))):
            if os.path.isfile(f) and os.path.getsize(f) == 16384: out[hashlib.sha256(open(f, 'rb').read()).hexdigest()[:16]] = f
    return out
