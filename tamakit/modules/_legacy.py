# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Access to program text kept in legacy/ (instruction lists and graphics generators that shipped builds were made
from). Modules import them from here so the code that went into tested ROMs is reused, not retyped.
legacy/dis.py shadows Python's own dis module, so it is swapped in only while legacy files are imported."""
import importlib, importlib.util, os, sys
LEGACY = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'legacy')


def get(name):
    if name in sys.modules and getattr(sys.modules[name], '__file__', '').startswith(LEGACY): return sys.modules[name]
    std = sys.modules.get('dis')
    spec = importlib.util.spec_from_file_location('dis', os.path.join(LEGACY, 'dis.py'))
    ldis = importlib.util.module_from_spec(spec); spec.loader.exec_module(ldis)
    sys.modules['dis'] = ldis
    added = LEGACY not in sys.path
    if added: sys.path.insert(0, LEGACY)
    try: return importlib.import_module(name)
    finally:
        if std is not None: sys.modules['dis'] = std
        else: sys.modules.pop('dis', None)
        if added: sys.path.remove(LEGACY)


import contextlib
P2_CG = dict(NO=0x0600, BACK=0x0604, EXIT=0x0517, HUNGER=0x0CE2, WCLAMP=0x06C5, HEARTS=0x0E52,
             SOUNDSTART=0x01C5, KEYSOUND=0x02CD, GAMES=[0x0B24, 0x0606, 'Card', 'Slots'])


P1J_CG = dict(KEYSOUND=0x02CC)


@contextlib.contextmanager
def cg(**over):
    """run combo_games' generators with other constants (they read module globals); restores them afterwards"""
    CG = get('combo_games')
    if 'CP' in over and over['CP'] is None: over.pop('CP')
    old = {k: getattr(CG, k) for k in over}
    for k, v in over.items(): setattr(CG, k, v)
    try: yield CG
    finally:
        for k, v in old.items(): setattr(CG, k, v)


def cg_for(b, **extra):
    """combo_games constants for this build's family (P1 = the module defaults)"""
    if b.family == 'P1':
        # P1J: the key-sound routine sits 9 words later than in P1-EN / P1-JPtoEN (the translation shortened
        # the code at 0x0264-0x02FB); found by diffing P1J against P1-JPtoEN, checked by the game-menu run checks
        return cg(**dict(P1J_CG if b.layout == 'P1J' else {}, **extra))
    lay = b.shared['p2_layout']
    vals = dict(P2_CG, SLOT_ROW0=lay['slot'][1], GLYPH0=0x40 + 2 * lay['glyph'][1], CP=get('combo_p2'))
    if 'rfs_entry' in b.shared: vals['ENTRY_S'] = b.shared['rfs_entry']
    vals.update(extra)
    return cg(**vals)
