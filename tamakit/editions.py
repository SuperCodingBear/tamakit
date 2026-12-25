# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Editions and languages (M13). Five editions, each in Japanese or English, built from any ROM of the family the
user owns:

    P1      Japanese P1        ja: P1J (Bandai)             en: P1-JPtoEN (the kit's patch, the user's translation)
    P1-EN   English P1         en: P1-EN-retail (Bandai's own English P1) or P1-EN (the translation project's edit
                                   of it, with the Japanese ghost and tombstone): whichever the user owns
                                   ja: that ROM's art and tables, P1J's text system
    P2-A    P2 A               en: P2-A-JPtoEN (patch)      ja: P2J with the P2-A-JPtoEN egg / ghost
    P2-B    P2 B               en: P2-B-JPtoEN (patch)      ja: P2-B's art and tables, P2J's text system
    P2-EN   English P2         en: P2-EN (patch)            ja: P2-EN's art and tables, P2J's text system

Every known ROM is its family's Japanese ROM plus changed words (tamakit/data/editions.json, made by
tools/make_editions.py). The user's own work is stored as patches (the translations, the P2 hacks, P1-EN's lettering);
Bandai's words only as addresses, read from the user's own ROMs: English P1's art, and English P1's text code and
letters, which the translations reuse ("borrowed": any owned ROM that has them). A Japanese word is taken from any
owned ROM that has it at that address.
The Japanese builds of the B / English editions are composed with the kit's own modules (editions_ja below)."""
import hashlib, json, os

DATA = os.path.join(os.path.dirname(__file__), 'data', 'editions.json')
EDITIONS = {'P1': ('P1', 'Japanese P1'), 'P1-EN': ('P1', 'English P1'), 'P2-A': ('P2', 'P2 A'), 'P2-B': ('P2', 'P2 B'), 'P2-EN': ('P2', 'English P2')}
LANGS = {'ja': 'Japanese', 'en': 'English'}
# the known ROM for an (edition, language), when one exists; others are composed
EXACT = {('P1', 'ja'): 'P1J', ('P1', 'en'): 'P1-JPtoEN', ('P1-EN', 'en'): 'P1-EN',
         ('P2-A', 'en'): 'P2-A-JPtoEN', ('P2-B', 'en'): 'P2-B-JPtoEN', ('P2-EN', 'en'): 'P2-EN'}
# composed: id, the ROM whose code layout it shares (routine maps, word classes, per-base module constants)
COMPOSED = {('P1-EN', 'ja'): ('P1-EN-ja', 'P1J'), ('P2-A', 'ja'): ('P2-A-ja', 'P2J'),
            ('P2-B', 'ja'): ('P2-B-ja', 'P2J'), ('P2-EN', 'ja'): ('P2-EN-ja', 'P2J')}
# other known ROMs of the same edition and language, used when the user owns one of them and not the EXACT one
ALTERNATES = {'P1-EN': ['P1-EN-retail']}
from . import policy
if policy.PUBLIC:                       # Bandai's own dumps only, each exactly as dumped: no translations, nothing composed
    EDITIONS = {'P1': ('P1', 'Japanese P1'), 'P1-EN': ('P1', 'English P1'), 'P2': ('P2', 'Japanese P2')}
    EXACT = {('P1', 'ja'): 'P1J', ('P1-EN', 'en'): 'P1-EN-retail', ('P2', 'ja'): 'P2J'}
    COMPOSED, ALTERNATES = {}, {}
_D = None


def exact(key, owned):
    """the known ROM for (edition, language): the EXACT one, or an alternate the user owns"""
    rid = EXACT[key]
    if rid in owned: return rid
    return next((a for a in ALTERNATES.get(rid, []) if a in owned), rid)


class EditionError(Exception):
    pass


def data():
    global _D
    if _D is None: _D = json.load(open(DATA))
    return _D


def sha(W): return hashlib.sha256(bytes(b for w in W for b in (w >> 8, w & 0xFF))).hexdigest()


def changed(rid):
    """the addresses where a known ROM differs from its family's Japanese ROM"""
    e = data()['roms'][rid]
    out = {int(k, 16) + i for k, v in e.get('patch', {}).items() for i in range(len(v) // 3)}
    out |= {x for a, b in e.get('borrowed', {}).get('addresses', []) for x in range(int(a, 16), int(b, 16) + 1)}
    out |= {int(d, 16) + i for d, _, n in e.get('moved', []) for i in range(n)}
    return out | {x for a, b in e.get('addresses', []) for x in range(int(a, 16), int(b, 16) + 1)}


def patch_words(rid):
    e = data()['roms'][rid]
    return {int(k, 16) + i // 3: int(v[i:i + 3], 16) for k, v in e.get('patch', {}).items() for i in range(0, len(v), 3)}


def name(rid): return dict({v: f'{EDITIONS[k[0]][1]} in {LANGS[k[1]]}' for k, v in EXACT.items()}, **{'P1-EN-retail': 'English P1 in English (Bandai retail)'}).get(rid, rid)


def japanese(fam, owned, need):
    """the family's Japanese words at the addresses `need`, from any owned ROM that has them; raises naming the ROMs
    that would supply what is missing. owned: {rom id: words} of the user's ROMs (known ids only)"""
    out, missing = {}, set()
    srcs = [(rid, W, changed(rid)) for rid, W in owned.items() if data()['roms'].get(rid, {}).get('family') == fam]
    # a ROM that moved a Japanese word keeps it at the new address: {japanese address: (words, address there)}
    there = {}
    for rid, W, ch in srcs:
        for d, s_, k in data()['roms'][rid].get('moved', []):
            for i in range(k): there.setdefault(int(s_, 16) + i, (W, int(d, 16) + i))
    for a in need:
        s = next((W for rid, W, ch in srcs if a not in ch), None)
        if s is not None: out[a] = s[a]
        elif a in there: out[a] = there[a][0][there[a][1]]
        else: missing.add(a)
    if missing:
        could = sorted(rid for rid, e in data()['roms'].items() if e['family'] == fam and not (missing & changed(rid)))
        raise EditionError(f'{len(missing)} words of the original {fam} are in none of your ROMs; add one of: '
                           + ', '.join(f'{name(r)} ({r})' for r in could))
    return out


def rebuild(rid, owned):
    """a known ROM, byte for byte, from the user's ROMs (and the kit's patches)"""
    if rid in owned: return list(owned[rid])
    if policy.PUBLIC: raise EditionError(f'needs your own {name(rid)} ROM file')
    e = data()['roms'][rid]; fam = e['family']; n = e['words']
    if e['kind'] in ('bandai', 'retail'):
        raise EditionError(f'{name(rid)} contains Bandai character art the kit cannot ship: it needs your own {rid} ROM'
                           + ''.join(f' or {a}' for a in ALTERNATES.get(rid, [])))
    p = patch_words(rid)
    if e.get('moved'):                                           # Japanese words the ROM moved: copied from the Japanese ROM
        src = [int(s_, 16) + i for _, s_, k in e['moved'] for i in range(k)]
        Jm = japanese(fam, owned, src)
        for d, s_, k in e['moved']:
            for i in range(k): p[int(d, 16) + i] = Jm[int(s_, 16) + i]
    if 'borrowed' in e:                                          # Bandai's words, from one of the user's ROMs that has them
        src = next((owned[k] for k in e['borrowed']['from'] if k in owned), None)
        if src is None: raise EditionError(f'{name(rid)} uses Bandai\'s English {fam} text code: it needs one of your own ROMs that has it: '
                                           + ', '.join(e['borrowed']['from']))
        p.update({x: src[x] for a, b in e['borrowed']['addresses'] for x in range(int(a, 16), int(b, 16) + 1)})
    J = japanese(fam, owned, [a for a in range(n) if a not in p])
    W = [p[a] if a in p else J[a] for a in range(n)]
    if sha(W) != e['sha256']: raise EditionError(f'rebuilding {rid} did not give the known ROM (hash differs)')
    return W


def targets():
    if policy.PUBLIC: return list(EXACT)
    return [(ed, lang) for ed in EDITIONS for lang in LANGS]


def compose(edition, lang, owned):
    """(words, info) of an edition in a language, from the user's ROMs. Exact editions come byte for byte; composed
    ones are built by editions_ja (imported lazily: it uses the compiler)."""
    if edition not in EDITIONS or lang not in LANGS: raise EditionError(f'unknown edition {edition!r} / language {lang!r}')
    if (edition, lang) in EXACT:
        rid = exact((edition, lang), owned); W = rebuild(rid, owned)
        return W, dict(id=rid, family=EDITIONS[edition][0], edition=edition, language=lang, layout=rid, sha256=sha(W), derived=rid not in owned)
    from . import editions_ja
    cid, layout = COMPOSED[(edition, lang)]
    W = editions_ja.build(edition, owned)
    return W, dict(id=cid, family=EDITIONS[edition][0], edition=edition, language=lang, layout=layout, sha256=sha(W), derived=True)


def resolve(spec, found):
    """a project input: a ROM the user owns (by id), a known ROM rebuilt from what they own, or an edition in a
    language ("P2-B/ja", or the composed id "P2-B-ja"). found: _scan_roms() result. Returns (words, info)."""
    if spec in found: return found[spec]
    owned = {k: v[0] for k, v in found.items()}
    from . import bases
    if not policy.PUBLIC and spec in data()['roms']:             # a known ROM the user does not have as a file
        W = rebuild(spec, owned); info = dict(bases.BASES[sha(W)], sha256=sha(W), derived=True, layout=spec)
        return W, info
    by_id = {cid: key for key, (cid, _) in COMPOSED.items()}
    by_id.update({rid: key for key, rid in EXACT.items()})
    if '/' in spec: key = tuple(spec.split('/', 1))
    elif spec in by_id: key = by_id[spec]
    else: raise EditionError(f'{spec!r} is not a ROM id, nor an edition / language such as "P2-B/ja" '
                             f'(editions: {", ".join(EDITIONS)}; languages: ja, en)')
    if key in EXACT and exact(key, found) in found: return found[exact(key, found)]
    key_ = (key[0], key[1])
    if key_ not in EXACT and key_ not in COMPOSED: raise EditionError(f'no edition {key[0]!r} in {key[1]!r}')
    cache = _CACHE.get((key_, tuple(sorted(i['sha256'] for _, i in found.values()))))
    if cache: return cache
    W, info = compose(key_[0], key_[1], owned)
    if key_ in EXACT: info = dict(bases.BASES.get(sha(W), {}), **info)
    out = (W, dict(info, name=f'{EDITIONS[key_[0]][1]} in {LANGS[key_[1]]}'))
    _CACHE[(key_, tuple(sorted(i['sha256'] for _, i in found.values())))] = out
    return out


_CACHE = {}


def buildable(found):
    """every (edition, language) with whether it can be built from the user's ROMs, and why not"""
    out = []
    owned = {k: v[0] for k, v in found.items()}
    for ed, lang in targets():
        fam = EDITIONS[ed][0]
        need = None
        try:
            if (ed, lang) in EXACT: rebuild(exact((ed, lang), owned), owned)
            else:
                jid = data()['parents'][fam]
                if jid not in owned: raise EditionError(f'needs your Japanese {fam} ROM ({jid})')
                for r in {'P1-EN': [exact(('P1-EN', 'en'), owned), 'P1-JPtoEN'], 'P2-A': ['P2-A-JPtoEN'], 'P2-B': ['P2-B-JPtoEN', 'P2-A-JPtoEN'], 'P2-EN': ['P2-EN', 'P2-A-JPtoEN']}[ed]:
                    rebuild(r, owned)
        except EditionError as e: need = str(e)
        out.append(dict(edition=ed, language=lang, family=fam, title=EDITIONS[ed][1] if policy.PUBLIC else f'{EDITIONS[ed][1]} in {LANGS[lang]}', spec=f'{ed}/{lang}',
                        id=(exact((ed, lang), owned) if (ed, lang) in EXACT else COMPOSED[(ed, lang)][0]),
                        owned=(ed, lang) in EXACT and exact((ed, lang), owned) in found, ok=need is None, needs=need))
    return out
