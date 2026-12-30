"""Mothra Tamagotchi: characters and evolution rules (docs/MOTHRA_MAP.md). The kit ships no dump.

The P1 start-up (clock set) works; the egg hatches about five minutes later. RAM (confirmed): 0x00B the character,
0x037 care mistakes, 0x03B Justice (quarters: 4 = full), 0x057 the weight's tens digit, 0x016 a counter Mothra Leo's
rule raises before testing it, 0x048-0x04B time since the last evolution and 0x04C-0x04F the time to evolve at (BCD:
minutes ones, tens, hours ones, tens). When they are equal, 0x0D10 jumps through the table at 0x0D00 by the character;
each branch is code: CP with constants on care and Justice (the flags of one "Justice < 2" test at 0x0D15 are read by
two branches) and LD A,#n outcomes, stored at 0x0D18. Several rules share one outcome load. Names: Tamagotchi Wiki
and rhubarbtart's Mothra notes, matched to the rules (27 Dec 2026)."""
from . import petrules as PR

DOC = 'docs/MOTHRA_MAP.md'
ABOUT = ('The rules run when the time since the last evolution reaches the time to evolve at. Care mistakes are empty hunger '
         'or happiness hearts left too long; Justice rises a quarter each time you discipline a tower attack; teens become a '
         'cocoon first, which then becomes the chosen adult. When a rule ends in "stays", the character is final.')

KEY, TITLE = 'mothra', 'Mothra Tamagotchi'
MOTHRA_SHA = 'd90e8e2081e1fe44'
BOOT = None                      # the kit's P1 start-up sets its clock
CHAR_RAM = 0x00B
SLOTS = 16
NAMES = {0: 'Egg', 1: 'Baby Mothra', 2: 'Mothra Larva', 3: 'Mothra Grub', 4: 'Batora Grub', 5: 'Cocoon scene', 6: 'Cocoon scene (2)',
         7: 'Mothra Leo', 8: 'Fairy', 9: 'Batora', 10: 'Mayura', 11: 'Ghogo', 12: 'Godzilla', 13: 'Moll & Lora', 14: 'Lucky Haka-Kun', 15: 'Grave'}
STAGES = {0: 'egg', 1: 'baby', 2: 'child', 3: 'teen', 4: 'teen', 5: 'cocoon scene (twins)', 6: 'cocoon scene (twins)', 7: 'adult', 8: 'adult', 9: 'adult', 10: 'adult (cocoon)',
          11: 'special', 12: 'special', 13: 'secret', 14: 'secret', 15: 'death'}
INPUTS = {'care': dict(label='care mistakes', ram=[0x037], max=15),
          'justice': dict(label='Justice (quarters)', ram=[0x03B], max=4),
          'weight10': dict(label='weight tens digit', ram=[0x057], max=9, samples=(7,)),
          'count': dict(label='times Leo has met the twins\' conditions', ram=[0x016], max=15, offset=1, min=1)}
OUTCOME = 'imm'
OUTCOMES = [c for c in range(1, 16) if c not in (5, 6)]
RULES = {
    1: [dict(cond=[], then=0x0D1C)],
    2: [dict(cond=[('care', '<', (0x0D1F,))], then=0x0D1E),
        dict(cond=[], then=0x0D21)],
    3: [dict(cond=[('justice', '<', (0x0D15,)), ('care', '<', (0x0D2E,))], then=0x0D2F),
        dict(cond=[('justice', '<', (0x0D15,))], then=0x0D2C),
        dict(cond=[('justice', '<', (0x0D24,)), ('care', '<', (0x0D29,))], then=0x0D2A),
        dict(cond=[('justice', '<', (0x0D24,))], then=0x0D2C),
        dict(cond=[('care', '==', (0x0D26,))], then=0x0D27),
        dict(cond=[('care', '<', (0x0D29,))], then=0x0D2A),
        dict(cond=[], then=0x0D2C)],
    4: [dict(cond=[('justice', '<', (0x0D15,)), ('care', '>=', (0x0D3C,))], then=0x0D2C),
        dict(cond=[('justice', '<', (0x0D15,))], then=0x0D3A),
        dict(cond=[('justice', '<', (0x0D33,)), ('care', '>=', (0x0D38,))], then=0x0D2C),
        dict(cond=[('justice', '<', (0x0D33,))], then=0x0D3A),
        dict(cond=[('care', '<', (0x0D35,))], then=0x0D36),
        dict(cond=[('care', '>=', (0x0D38,))], then=0x0D2C),
        dict(cond=[], then=0x0D3A)],
    7: [dict(cond=[('care', '==', (0x0D50,)), ('weight10', '==', (0x0D53,)), ('count', '<', (0x0D57,))], then=None),
        dict(cond=[('care', '==', (0x0D50,)), ('weight10', '==', (0x0D53,)), ('count', '!=', (0x0D5A,))], then=0x0D59),
        dict(cond=[('care', '==', (0x0D50,)), ('weight10', '==', (0x0D53,))], then=0x0D5C),
        dict(cond=[], then=None)],
    8: [dict(cond=[('justice', '>=', (0x0D48,)), ('care', '==', (0x0D4A,))], then=0x0D47),
        dict(cond=[], then=None)],
    10: [dict(cond=[('justice', '>=', (0x0D48,)), ('care', '==', (0x0D4A,))], then=0x0D4D),
         dict(cond=[], then=None)],
}
SHAPE = ([3344, 3345, 3347, 3348, 3350, 3352, 1464, 1465], '63924e93ef68e686873fda916f097cf6bb28b8f2c9828fa2eb37c7edda8a3b64')
HOOKED = ([3344, 3345, 3347, 3348, 3350, 3352, 1464, 1465], 'cb391b47e9b5026052e26ab7091b71691a84b0908baa8cbce0936f9b2e80264d')
TABLE = ([3328, 3329, 3330, 3331, 3332, 3335, 3336, 3338], '0eb9312d98988f913682be257a2e486a28172a9f1d9c96db6722e7f6b4ef83cc')
TEST_T0, TEST_GAP, TEST_READ = 420, 100, 95     # after the hatch (about 340 s) at 10:0x; the rules run about a minute after the pokes


def looks_like(W):
    # 0x0D18 reads 0xF57 (DI) when a clock secret is in (tamakit/mdsecret.py)
    return (matches(W,SHAPE) or matches(W,HOOKED)) and matches(W,TABLE) and \
        all((W[a] & 0xF00) == 0xD00 for rs in RULES.values() for r in rs for _, _, ads in r['cond'] for a in ads) and \
        all((W[r['then']] & 0xFF0) == 0xE00 for rs in RULES.values() for r in rs if r['then'] is not None)


def outcomes_text():
    return 'characters 1-4 or 7-15 (5 and 6 are the cocoon scene the game shows for teens)'


def is_mothra(data):
    from . import otherpets as OP
    return OP.identify(data).get('sha256', '')[:16] == MOTHRA_SHA


COCOONS = (5, 6)


def read_char(r):
    """the character the rules chose: a teen becomes a cocoon (5) first, which later becomes RAM 0x063"""
    c = int(r[CHAR_RAM], 16)
    return int(r[0x063], 16) if c in COCOONS else c


def test_pokes(W, ch, inputs, s, hour=None, **kw):
    """make ch the character with these inputs at second s, and the evolution due a minute later (time since the last
    evolution 0, time to evolve at 0:01)"""
    p = [f'{s}:{a:03X}=0' for a in (0x029, 0x02A, 0x02B, 0x060, 0x061, 0x063, 0x076)]   # no cocoon under way; 0x076 bit 1 = final form (set when a rule stays)
    p += [f'{s}:{CHAR_RAM:03X}={ch:X}'] + PR.poke_inputs(__import__(__name__, fromlist=['x']), inputs, s)
    p += [f'{s}:{a:03X}=0' for a in range(0x048, 0x050)] + [f'{s}:04C=1']
    return p


# ---------------------------------------------------------------------------------------------------- text and sound
# Words are pictures (tamakit/pictext.py): runs of LBPX columns the code draws at a screen column, found by matching the
# menu tour's screens to the ROM (28 Dec 2026). CALZ 0x95 draws two blank columns between some parts.
def _r(a, b): return list(range(a, b + 1))
WORDS = [dict(name='Status: age unit', parts=[(26, _r(0x046F, 0x0473))]),
         dict(name='Status: hunger', parts=[(1, _r(0x0B04, 0x0B11)), (17, _r(0x0B13, 0x0B18))]),
         dict(name='Status: happy', parts=[(1, _r(0x0B1A, 0x0B35))]),
         dict(name='Status: justice', parts=[(1, _r(0x0B37, 0x0B41)), (16, _r(0x0B43, 0x0B4B))]),
         dict(name='Food: meal', parts=[(8, _r(0x0FCD, 0x0FE2))]),
         dict(name='Food: snack', parts=[(8, _r(0x0B4D, 0x0B5A)), (24, _r(0x0B5C, 0x0B60))]),
         dict(name='Lights: on', parts=[(9, _r(0x0B62, 0x0B6F))]),
         dict(name='Lights: off', parts=[(9, _r(0x0B71, 0x0B7E))])]
ENGLISH = {'Status: age unit': 'D', 'Status: hunger': 'FOOD', 'Status: happy': 'HAPPY', 'Status: justice': 'AID',
           'Food: meal': 'MEAL', 'Food: snack': 'PIE', 'Lights: on': 'ON', 'Lights: off': 'OFF'}


def tour_frames(rom):
    """every screen of a tour through the menu icons (the P1 start-up; each icon, its pages, out again)"""
    from . import emu
    t = 400.0; pr = []
    for k in range(0, 9):
        for i in range(k): pr.append(f'{t:.1f}:L'); t += 0.8
        pr.append(f'{t:.1f}:M'); t += 2.5
        for j in range(3): pr.append(f'{t:.1f}:M'); t += 2.5
        for j in range(2): pr.append(f'{t:.1f}:L'); t += 2
        pr.append(f'{t:.1f}:R'); t += 2; pr.append(f'{t:.1f}:R'); t += 2
    return emu.run(rom, int(t) + 3, pr, frames=True, shotstep=8192)['ram'][400 * 4:]


# Sound (tamakit/petsound.py, nibble jingles): page 0x0E routines fill RAM 0x290- (CALZ 0x89) and jump to the player
# (0x0E08 / 0x0E09). Checked by pointing the tune the game plays by itself at 309.5 s (0x0E41) at each jingle.
SOUND = dict(play_at=(0x0E08, 0x0E09), short=2, long=15, hook=0x0E41, test_t=309.5, window=28.5, boot=None, buffer=(0x290, 0x300),
             jingles={0x0E00: ('jingle 0E00', 'started at 0x013E and 0x0181'), 0x0E05: ('key click', 'every key press (0x02E4)'),
                      0x0E1C: ('jingle 0E1C', 'started at 0x035B'), 0x0E37: ('jingle 0E37', 'started at 0x03C9'),
                      0x0E3C: ('jingle 0E3C', 'started at 0x03CC'), 0x0E41: ('long tune 0E41', 'started at 0x083D; plays at 309.5 s'),
                      0x0E65: ('jingle 0E65', 'started at 0x05D9'), 0x0E87: ('jingle 0E87', 'started at 0x0DE1'),
                      0x0E9B: ('jingle 0E9B (repeats)', 'started at 0x0DFB'), 0x0EA8: ('jingle 0EA8', 'started at 0x0DCB'),
                      0x0EBB: ('jingle 0EBB', 'started at 0x0386 and 0x0D73'), 0x0EC5: ('jingle 0EC5', 'started at 0x0389 and 0x0D77'),
                      0x0ED1: ('jingle 0ED1', 'started at 0x039E')})

from .sites import matches, fingerprint
