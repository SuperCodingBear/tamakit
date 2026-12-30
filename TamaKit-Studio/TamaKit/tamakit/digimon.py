"""Digital Monster Ver. 1-3 (and any later version on the same engine): characters and evolution rules
(docs/DIGIMON_MAP.md). The kit ships no dump.

The three versions share one engine with the Mothra Tamagotchi (bank 0 pages 00-02, 08, 0A, 0B, 0F are 87-99 % the
same at the same addresses; bank 1, the pictures and data, differs). RAM (confirmed on Ver. 1): 0x00B the character,
0x031 care mistakes, 0x032 overfeeds, 0x033 sleep disturbances, 0x034 + 16 x 0x035 training, 0x048-0x04B / 0x04C-0x04F
time since the last evolution / time to evolve at (as on the Mothra). The rules are code at 0x0D00 (a table by
character, entry 0x0D10, store 0x0D18); the kit reads them from each dump's own code (petrules.decompile), so an
edited copy and a version the kit has not seen read the same way. The adults' step to Perfect also needs the battle
record (15+ battles, enough won): a CALL at 0x0D67 sets bit 0 of 0x076, which the rules test; the kit shows it as a
fixed condition. The screen is wired upside down: previews are turned the right way up."""
import hashlib
from . import petrules as PR, bases

TABLE, ENTRY, STORE = 0x0D00, 0x0D10, 0x0D18
CHAR_RAM = 0x00B
SLOTS = 16
INPUTS = {'care': dict(label='care mistakes', ram=[0x031], max=15),
          'overfeed': dict(label='overfeeds', ram=[0x032], max=15),
          'sleep': dict(label='sleep disturbances', ram=[0x033], max=15),
          'train1': dict(label='training (ones, 0-15)', ram=[0x034], max=15),
          'train16': dict(label='training (sixteens)', ram=[0x035], max=15),
          'battle': dict(label='battle record good enough for Perfect (15+ battles, enough won)', ram=[], max=1)}
RAM_INPUTS = {0x031: 'care', 0x032: 'overfeed', 0x033: 'sleep', 0x034: 'train1', 0x035: 'train16'}
FLAG = (0x076, 'battle')
ENTRY_SHAPE = '31feaf348d9b8aca26877ba61a8089b84c0ad11dcb45e60a73c434188b5cd981'

# names from the published version lists (Botamon ... Monzaemon etc.), placed by slot as Ver. 1's chart confirms
# (Koromon's rule = 0-3 care mistakes -> Agumon, else Betamon; Agumon 0-3 / train 32+ -> Greymon, ...)
VERSIONS = {
    'Ver. 1': ['Digitama (egg)', 'Botamon', 'Koromon', 'Agumon', 'Betamon', 'Greymon', 'Tyranomon', 'Devimon', 'Meramon', 'Airdramon',
               'Seadramon', 'Numemon', 'Metal Greymon', 'Mamemon', 'Monzaemon'],
    'Ver. 2': ['Digitama (egg)', 'Punimon', 'Tsunomon', 'Gabumon', 'Elecmon', 'Kabuterimon', 'Garurumon', 'Angemon', 'Yukidarumon',
               'Birdramon', 'Whamon', 'Vegiemon', 'Skull Greymon', 'Metal Mamemon', 'Vademon'],
    'Ver. 4': ['Digitama (egg)', 'Yuramon', 'Tanemon', 'Piyomon', 'Palmon', 'Monochromon', 'Cockatrimon', 'Leomon', 'Kuwagamon',
               'Coelamon', 'Mojamon', 'Nanimon', 'Megadramon', 'Piccolomon', 'Digitamamon'],
    'Ver. 3': ['Digitama (egg)', 'Poyomon', 'Tokomon', 'Patamon', 'Kunemon', 'Unimon', 'Kentarumon', 'Ogremon', 'Bakemon', 'Shellmon',
               'Drimogemon', 'Sukamon', 'Andromon', 'Giromon', 'Etemon'],
}
BANK1 = {'3260b6ad8b989125': 'Ver. 1', '2bf56e6517abe80b': 'Ver. 2', 'f24bb046f892b305': 'Ver. 3', '18f782c7dabfd59d': 'Ver. 4',
         '1483aabfc7fbdc90': 'Ver. 1 (another Japanese release)', '7ac60d330245d24f': 'Ver. 1 (the "ES" dump)'}      # bank-1 hash -> version (text-only ES edits validated below)
STAGES = {0: 'egg', 1: 'baby I', 2: 'baby II', 3: 'child', 4: 'child', 5: 'adult', 6: 'adult', 7: 'adult', 8: 'adult', 9: 'adult',
          10: 'adult', 11: 'adult', 12: 'perfect', 13: 'perfect', 14: 'perfect'}


def engine(W):
    return fingerprint(W[ENTRY:ENTRY + 5]) == ENTRY_SHAPE and W[STORE] in (0xF8B, 0xF57, 0xB1E) and W[0x0D16] == 0xFE8   # 0xF57, 0xB1E: a clock secret's entry (tamakit/mdsecret.py)


def bank1_key(W):
    key = fingerprint(W[0x1000:0x2000])[:16]
    if key not in BANK1:
        # Reopen an ES text edit only if the remaining bank and opcodes match.
        editable = {a+i for _,parts in TEXT['Ver. 1 ES'] for _,a,n in parts for i in range(n)}
        if fingerprint(W[a]&0xF00 if a in editable else W[a] for a in range(4096,8192)) == '7e5096be6dbb2f90bd141b671cfb59c3911e26c7e4e8089daab7a91506ed8a77':
            return '7ac60d330245d24f'
    return key


class DigiMap:
    """one Digital Monster version, its rules read from the dump's own code"""
    OUTCOME = 'imm'
    BOOT = None
    CHAR_RAM = CHAR_RAM
    SLOTS = SLOTS
    INPUTS = INPUTS
    TEST_T0, TEST_GAP, TEST_READ = 420, 100, 95
    FLIP = True
    DOC = 'docs/DIGIMON_MAP.md'
    ABOUT = ('Care mistakes are calls left unanswered; training counts successful sessions (shown as sixteens and ones, as the '
             'game keeps it); overfeeds are meals given when full; sleep disturbances are wakings at night. The step to '
             'Perfect also needs the battle record: 15 battles, then a chance that grows with the wins (Care and game rules).')

    def __init__(self, version, W):
        self.version = version
        self.KEY = 'digimon' + ''.join(ch for ch in version.split(' (')[0] if ch.isdigit()) + ('ja' if 'Japanese' in version else 'es' if 'ES' in version else '')
        self.TITLE = f'Digital Monster {version}'
        names = VERSIONS.get(version) or VERSIONS.get(version.split(' (')[0])          # other releases of a version: its names
        self.NAMES = {k: n for k, n in enumerate(names)} if names else {0: 'Digitama (egg)'}
        self.NAMES.setdefault(15, 'Grave')
        self.STAGES = STAGES
        paths = PR.decompile(W, TABLE, ENTRY, STORE, RAM_INPUTS, flag_ram=FLAG)
        self.RULES = {s: PR.rules_from_paths(ps) for s, ps in paths.items()
                      if any(r['then'] is not None for r in ps) and s not in (0,) and not any(p.get('unknown') for p in ps)}
        outs = {W[r['then']] & 0xF for rs in self.RULES.values() for r in rs if r['then'] is not None}
        self.OUTCOMES = [c for c in range(1, 15)]

    def looks_like(self, W):
        try: return engine(W) and {s: PR.rules_from_paths(ps) for s, ps in PR.decompile(W, TABLE, ENTRY, STORE, RAM_INPUTS, flag_ram=FLAG).items()
                                    if s in self.RULES} == self.RULES
        except (PR.RulesError, KeyError, IndexError): return False

    def outcomes_text(self):
        return 'characters 1-14'

    CPU_INPUTS = ('battle',)          # rules with the battle record are checked on the kit's CPU (a random digit decides)

    def cpu_test(self, W, t):
        """the game's rule code (0x0D10) run on the kit's CPU interpreter with this test's inputs: -> the character stored.
        The battle check reads a random digit (RAM 0x0A3, stepped about twice a second by 0x0E7B) against a threshold
        from 0x098; for a test the digit is set to F and 0x098 to F (the easiest threshold), so the record decides."""
        from .cpu6200 import Cpu
        c = Cpu(W); c.sp = 0xF0
        c.m[CHAR_RAM] = t['character']
        for k, v in t['inputs'].items():
            if k != 'battle': c.m[INPUTS[k]['ram'][0]] = v - INPUTS[k].get('offset', 0)
        c.m[0x076] = 0; c.m[0x098] = 0xF; c.m[0x0A3] = 0xF; c.m[0x099] = 0xF if t['inputs'].get('battle') else 0
        c.call(ENTRY)
        return c.m[CHAR_RAM]

    def read_char(self, r):
        return int(r[CHAR_RAM], 16)

    def test_pokes(self, W, ch, inputs, s, hour=None, **kw):
        p = [f'{s}:{a:03X}=0' for a in (0x029, 0x02A, 0x02B, 0x060, 0x061, 0x063, 0x076)]       # nothing under way; not final
        p += [f'{s}:{CHAR_RAM:03X}={ch:X}'] + PR.poke_inputs(self, {k: v for k, v in inputs.items() if k != 'battle'}, s)
        if 'battle' in inputs:          # the battle record the CALL at 0x0D67 reads: 15 battles (0x099 = F), all won (0x0A3 = F)
            # 0x0A3 is recomputed by the battle code, so it is set again every 2 s while the test runs
            for t in range(s, s + self.TEST_READ, 2):
                p += [f'{t}:099=F', f'{t}:098=0', f'{t}:0A3=F'] if inputs['battle'] else [f'{t}:099=0', f'{t}:098=0', f'{t}:0A3=0']
        p += [f'{s}:{a:03X}=0' for a in range(0x048, 0x050)] + [f'{s}:04C=1']
        return p


_CACHE = {}


def find(data):
    """a DigiMap for a Digital Monster dump (its version from bank 1, with an ES text mask), or None"""
    if len(data) != 2 * bases.WORDS_EMU: return None
    W = bases.words(data)
    if not engine(W): return None
    k1 = bank1_key(W)
    if k1 not in _CACHE:
        try: _CACHE[k1] = DigiMap(BANK1.get(k1, f'(version not known to the kit, {k1[:6]})'), W)
        except PR.RulesError: return None
    m = _CACHE[k1]
    return m if m.looks_like(W) else None


# ---------------------------------------------------------------------------------------------------- text and sound
# Words are pictures (tamakit/pictext.py), one routine each (LD X, a run of LBPX columns), drawn on a screen the toy
# shows turned round (rot). Mapped for Ver. 1 (Japanese versions share addresses; 28 Dec 2026); the
# "ES" input has English labels with separate spans from Japanese V1.
# Each word's columns as (screen x, first address, count) runs: found by marking every LBPX/RETD word and reading which
# one draws each column of the word's screen in the emulator (docs/DIGIMON_MAP.md). Ver. 2-4 pack their words: a column
# or two comes from a helper that pictures of the pets use too, and hunger and the two lights words share their last eight
# columns. PREP unpacks a word before it is typed (own columns instead of the call), so nothing outside it changes;
# hunger, effort, protein and Ver. 3-4's win ratio lose the columns there is no room for. Drawing column c (LD X, 2c or
# 0x40 + 2c) is screen column c + 1 for 0-6, c + 3 for 8-12, c for 16-31; 7 and 13-15 are not on the screen.
TEXT = {
    'Ver. 1 ES': [
        ('Status: age unit', [(1, 0x0FF7, 7)]),
        ('Status: hunger', [(11, 0x1E53, 5), (16, 0x1E5B, 16)]),
        ('Status: strength', [(1, 0x1FB5, 7), (11, 0x1FBD, 5), (16, 0x1FC5, 8), (24, 0x1EE5, 8)]),
        ('Status: effort', [(11, 0x138E, 5), (16, 0x1396, 16)]),
        ('Status: win ratio', [(3, 0x1F94, 5), (11, 0x1F9A, 5), (16, 0x1FA2, 16)]),
        ('Food: meat', [(14, 0x0FCB, 2), (16, 0x0FD0, 11)]),
        ('Food: protein', [(3, 0x18CD, 5), (11, 0x18D3, 5), (16, 0x18DB, 12)]),
        ('Lights: off', [(16, 0x1DA0, 12)]),
        ('Lights: on', [(19, 0x1DAD, 9)]),
    ],
    'Ver. 1': [
        ('Status: age unit', [(1, 0x0FF6, 7)]),
        ('Status: hunger', [(13, 0x1E53, 3), (16, 0x1E59, 15)]),
        ('Status: strength', [(2, 0x1FB5, 6), (11, 0x1FBC, 5), (16, 0x1FC4, 9), (25, 0x1EE2, 6)]),
        ('Status: effort', [(4, 0x138E, 4), (11, 0x1393, 5), (16, 0x139B, 15)]),
        ('Status: win ratio', [(2, 0x1F94, 6), (11, 0x1F9B, 5), (16, 0x1FA3, 15)]),
        ('Food: meat', [(14, 0x0FCD, 2), (16, 0x0FD2, 8)]),
        ('Food: protein', [(1, 0x18D4, 7), (11, 0x18DC, 5), (16, 0x18E4, 8)]),
        ('Lights: off', [(13, 0x1D9A, 3), (16, 0x1DA0, 8)]),
        ('Lights: on', [(13, 0x1DA9, 3), (16, 0x1DAF, 8)]),
    ],
    'Ver. 2': [
        ('Status: age unit', [(2, 0x0FF6, 6)]),
        ('Status: hunger', [(16, 0x1E53, 15)]),
        ('Status: strength', [(2, 0x1FB0, 6), (11, 0x1FB7, 5), (16, 0x1FBF, 9), (25, 0x1EDC, 6)]),
        ('Status: effort', [(4, 0x1395, 4), (11, 0x139A, 5), (16, 0x13A2, 12), (28, 0x0490, 2)]),
        ('Status: win ratio', [(2, 0x1F8F, 6), (11, 0x1F96, 5), (16, 0x1F9E, 15)]),
        ('Food: meat', [(14, 0x0FCD, 2), (16, 0x0FD2, 8)]),
        ('Food: protein', [(1, 0x18D0, 7), (11, 0x18D8, 5), (16, 0x18E0, 7)]),
        ('Lights: off', [(13, 0x1DB3, 3), (16, 0x1DB9, 8)]),
        ('Lights: on', [(16, 0x1DC2, 8)]),
    ],
    'Ver. 3': [
        ('Status: age unit', [(2, 0x0FF6, 6)]),
        ('Status: hunger', [(16, 0x1E53, 15)]),
        ('Status: strength', [(2, 0x1F9F, 6), (11, 0x1FA6, 5), (16, 0x1FAE, 9), (25, 0x1EE4, 6)]),
        ('Status: effort', [(4, 0x139C, 4), (11, 0x13A1, 5), (16, 0x13A9, 11), (27, 0x048F, 2)]),
        ('Status: win ratio', [(2, 0x1F80, 6), (11, 0x1F87, 5), (16, 0x1F8F, 13)]),
        ('Food: meat', [(14, 0x0FCD, 2), (16, 0x0FD2, 8)]),
        ('Food: protein', [(1, 0x18D8, 7), (11, 0x18E0, 5), (16, 0x18E8, 7)]),
        ('Lights: off', [(13, 0x1DBD, 3), (16, 0x1DC3, 8)]),
        ('Lights: on', [(16, 0x1DCC, 8)]),
    ],
    'Ver. 4': [
        ('Status: age unit', [(2, 0x0FF6, 6)]),
        ('Status: hunger', [(16, 0x1E55, 15)]),
        ('Status: strength', [(2, 0x1FC3, 6), (11, 0x1FCA, 5), (16, 0x1FD2, 9), (25, 0x1EDA, 6)]),
        ('Status: effort', [(4, 0x1396, 4), (11, 0x139B, 5), (16, 0x13A3, 11), (27, 0x0492, 2)]),
        ('Status: win ratio', [(2, 0x1FA4, 6), (11, 0x1FAB, 5), (16, 0x1FB3, 13)]),
        ('Food: meat', [(14, 0x0FCD, 2), (16, 0x0FD2, 8)]),
        ('Food: protein', [(1, 0x18D9, 7), (11, 0x18E1, 5), (16, 0x18E9, 7)]),
        ('Lights: off', [(13, 0x1DBD, 3), (16, 0x1DC3, 8)]),
        ('Lights: on', [(16, 0x1DCC, 8)]),
    ],
}

# per word: 'x' = its LD X, now to screen column 16 (row 0 or 0x40); 'cols' = the calls that become columns of its own;
# 'pair' = the lights routine (26 words with the tail only these three words call): rewritten as LD X, 14 columns (three
# of them off the screen), LD X, 8 columns, out. Neither old picture has room left, so both lights words are typed together
PREP = {
    'Ver. 2': {'Status: hunger': dict(x=0x1E52, cols=[0x1E60, 0x1E61]), 'Status: effort': dict(cols=[0x13A8]), 'Food: protein': dict(cols=[0x18DF]),
               'Lights: off': dict(pair=0x1DB2), 'Lights: on': dict(pair=0x1DB2)},
    'Ver. 3': {'Status: hunger': dict(x=0x1E52, cols=[0x1E60, 0x1E61]), 'Status: effort': dict(cols=[0x13AF, 0x13B3]), 'Food: protein': dict(cols=[0x18E7]),
               'Status: win ratio': dict(cols=[0x1F9A]), 'Lights: off': dict(pair=0x1DBC), 'Lights: on': dict(pair=0x1DBC)},
    'Ver. 4': {'Status: hunger': dict(x=0x1E54, cols=[0x1E62, 0x1E63]), 'Status: effort': dict(cols=[0x13A9, 0x13AD]), 'Food: protein': dict(cols=[0x18DB]),
               'Status: win ratio': dict(cols=[0x1FBE]), 'Lights: off': dict(pair=0x1DBC), 'Lights: on': dict(pair=0x1DBC)},
}


def prepare(version, W, names):
    """-> (W2, log): the named words unpacked (PREP), ready for pictext. A word already unpacked is left as it is."""
    W2 = list(W); log = []; done = set(); P = PREP.get(version.split(' (')[0], {})
    def put(a, w, why):
        if W2[a] != w: log.append(f'word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  text room: {why}'); W2[a] = w
    from .pictext import PicTextError
    for n in names:
        p = P.get(n)
        if p is None: continue
        for a in p.get('cols', ()):
            if W[a] >> 8 not in (9, 5, 4) and W[a] & 0xFE0 != 0xE40: raise PicTextError(f'{n}: word {a:04X} is not what the map expects')
            if W[a] >> 8 != 9: put(a, 0x900, n)
        if 'x' in p:
            if W[p['x']] & 0xF9F not in (0xB14, 0xB00): raise PicTextError(f'{n}: word {p["x"]:04X} is not what the map expects')
            put(p['x'], 0xB60, n)
        b = p.get('pair')
        if b is None or b in done: continue
        done.add(b)
        if W[b] == 0xB14 and W[b + 15] == 0xB60: continue
        col = lambda a: W[a] >> 8 == 9
        if not (W[b] == 0xB14 and W[b + 8] == 0xB54 and W[b + 7] == W[b + 15] == 0x400 | (b + 18 & 0xFF) and W[b + 16] == 0xE44 and W[b + 17] >> 8 == 0 and
                all(col(b + i) for i in (*range(1, 7), *range(9, 15), *range(18, 25))) and W[b + 25] >> 8 == 1):
            raise PicTextError(f'{n}: the lights words are not where the map says')
        for i, w in enumerate([0xB14] + [0x900] * 14 + [0xB60] + [0x900] * 8 + [0xE44, W[b + 17]]): put(b + i, w, 'the lights words')
    return W2, log


def complete(version, texts):
    """the typed words with a missing partner of a pair (the lights) filled in from the English set"""
    P = PREP.get(version.split(' (')[0], {}); out = dict(texts)
    pairs = {P[n]['pair'] for n in texts if 'pair' in P.get(n, {})}
    for n, p in P.items():
        if p.get('pair') in pairs and n not in out: out[n] = ENGLISH[n]
    return out


def words(version):
    """the pictext words (tamakit/pictext.py 'cols', rot) of a version, or [] (unknown versions)"""
    key = 'Ver. 1 ES' if version == BANK1['7ac60d330245d24f'] else version.split(' (')[0]
    runs = TEXT.get(key, [])
    return [dict(name=n, cols=[(x + i, a + i) for x, a, k in rs for i in range(k)], rot=True) for n, rs in runs]


def english(version):
    """the ready English set for a version's words (Ver. 2-4 have one column fewer for the age unit: Y)"""
    ws = {w['name'] for w in words(version)}
    e = {n: t for n, t in ENGLISH.items() if n in ws}
    if not version.startswith('Ver. 1') and 'Status: age unit' in e: e['Status: age unit'] = 'Y'
    return e


# the English release's words where they fit (Energy, Victories -> WINS, Food, Vitamin -> PILL), else short ones
ENGLISH = {'Status: age unit': 'YR', 'Status: hunger': 'FOOD', 'Status: strength': 'FORCE', 'Status: effort': 'WORK',
           'Status: win ratio': 'WINS', 'Food: meat': 'MT', 'Food: protein': 'VIT', 'Lights: off': 'OFF', 'Lights: on': 'ON'}


def sound_cfg(path):
    """the jingle map of this dump (tamakit/petsound.py nibble jingles, fmt 'onbit'): the routines that call the buffer
    setup (CALZ, bank 1's page 0 is page 0x10), the end calls, the tempo the code after them sets, and for the check the
    call beep the game plays by itself (its repeats silenced in the test copy). Read from the dump, not stored."""
    from . import bases, petsound as PS, emu
    W = bases.words(open(path, 'rb').read())
    # Compare the locally decoded setup at its relative offsets.
    hits = [a for a in range(0x1000, 0x2000 - 11)
            if fingerprint(W[a+k] for k in (0, 1, 2, 3, 10)) == 'f69e57af218eab646bc8fb574732fc6010a4a6163e9a9a6e5b20e2fdd6b85d9c']
    if len(hits) != 1: raise PS.PetSoundError('the sound buffer setup is not the shape the map expects')
    buf = hits[0]; end = buf + 8
    base = dict(fmt='onbit', play_at=(end - 4, end - 2), tempo_at=0x00AC, tempo_ticks={0x0D: 2, 0x19: 4}, buffer=(0x290, 0x300), boot=None, window=60)
    ents = {}
    for e in (a for a in range(0x1000, 0x2000) if W[a] == 0x500 | (buf & 0xFF)):
        try: PS.nib_trace(W, base, e); PS.nib_tempo(W, base, e); ents[e] = (f'jingle {e:04X}', '')
        except PS.PetSoundError: pass
    beep = next(e for e in ents if fingerprint((W[a] >> (4*k)) & 15 for a,k in PS.nib_trace(W,base,e)) == 'd1658da8a00b85e4298f9d962124e9ce04655392a383e7c09630fdaa6a8a1e3f')
    wrap = [a for a in range(0x1000) if W[a] == 0xE40 | (beep >> 8 & 0x1F) and W[a + 1] == beep & 0xFF]
    sites = [a + 1 for a in range(0x1000) if wrap and W[a] == 0xE40 | (wrap[0] >> 8 & 0x1F) and W[a + 1] == 0x400 | (wrap[0] & 0xFF)]
    return dict(base, jingles=ents, hook=beep, mute=tuple(sites[1:]), test_t=315.4)

from .sites import matches, fingerprint
