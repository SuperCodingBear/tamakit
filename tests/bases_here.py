# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""The ROMs a test can use here. The private kit has the fan translations too; the public one (tamakit/policy.py) loads
only Bandai's own dumps, and its English P1 is the retail dump, which has the P1-EN code layout. Tests name bases
through these, so the same test runs in both:
  b(id)          the id to use here: 'P1-EN' is 'P1-EN-retail' in the public kit
  bases(*ids)    those usable here, in order, each once
  has(id)        whether it is usable here
  files(*ids)    {id: file name in roms/} for those usable here, found by contents (any file name works)
  PUBLIC         True in the public kit"""
import hashlib, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit import policy, bases as _B
PUBLIC = policy.PUBLIC
ROMS = os.path.join(REPO, 'roms')


def b(i): return 'P1-EN-retail' if PUBLIC and i == 'P1-EN' else i


def has(i): return any(v['id'] == b(i) for v in _B.BASES.values()) and b(i) in _found()


def bases(*ids):
    out = []
    for i in ids:
        if has(i) and b(i) not in out: out.append(b(i))
    return out


_F = None
def _found():
    """{id: file name} of the dumps in roms/ stored as dumped (the tests read some files directly)"""
    global _F
    if _F is None:
        _F = {}
        for f in sorted(os.listdir(ROMS)) if os.path.isdir(ROMS) else []:
            p = os.path.join(ROMS, f)
            if not os.path.isfile(p): continue
            s = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            if s in _B.BASES: _F.setdefault(_B.BASES[s]['id'], f)
    return _F


def files(*ids): return {b(i): _found()[b(i)] for i in bases(*ids)}
