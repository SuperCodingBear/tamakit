"""The pets mapped with the shared rule engine (tamakit/petrules.py). The Umino and the Angel have their own modules
and pages; these share one Characters / Evolution page."""
from . import bases, mothra, digimon, morino, tamaotch

MAPS = [mothra, tamaotch]          # one map each
FINDERS = [digimon, morino]      # modules that make or set up a map from the dump


def find(data):
    """the pet map whose code this dump has (an edited copy too), or None"""
    if len(data) != 2 * bases.WORDS_EMU: return None
    W = bases.words(data)
    for m in MAPS:
        try:
            if m.looks_like(W): return m
        except IndexError: pass
    for f in FINDERS:
        m = f.find(data)
        if m: return m
    return None
