"""P2 bank relocation and shared table addresses."""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import _paths as _P
import combo_p1 as CP                       # assembler extras (LDM, PUSHF, ...), place()
from game_cards2 import load, assemble, place
import asm6200 as AS
_old = AS.enc
def _enc(op, a, labels, here):
    if op == 'LDM': return (0xFA0 if a[0] == 'A' else 0xFB0) | a[1]
    if op == 'JPBA': return 0xFE8
    if op == 'WORD': return a[0]
    if op == 'PUSHA': return 0xFC0
    if op == 'POPA': return 0xFD0
    if op == 'PUSHF': return 0xFCA
    if op == 'POPF': return 0xFDA
    if op == 'DI': return 0xF57
    if op == 'ADD': return 0xA80 | AS.R[a[0]] << 2 | AS.R[a[1]]
    return _old(op, a, labels, here)
D = _P.ROMS + '/'
VAR = 0x0A
HIPAGE = 0x18F0
TABLES = {0x09: (0x098B, 0x09FF, 0x1F), 0x0A: (0x0A00, 0x0ABC, 0x1D), 0x0B: (0x0B00, 0x0BE7, 0x1E),
          0x0C: (0x0C00, 0x0C75, 0x1F), 0x0D: (0x0D00, 0x0D79, 0x1C)}
RF = {0x09: 0x098B, 0x0A: 0x0A00, 0x0B: 0x0B00, 0x0C: 0x0C00, 0x0D: 0x0D00}
BK = 0x0A04
SITES = {0x0480: 0x0B, 0x0482: 0x09, 0x0484: 0x0B, 0x04E3: 0x0B, 0x04E5: 0x09}
SINGLE = ((0x0ABD, 0x0A), (0x0C76, 0x0C), (0x0D7A, 0x0D))
# alternate pages for egg B rows (rows used elsewhere: 0x18 rows 8-D glyphs, row F handler; 0x1C rows A-F slot reels/icons)
ALT_FREE = {0x18: set(range(16)), 0x19: set(range(16)), 0x1A: set(range(16)), 0x1B: set(range(16)), 0x1C: set(range(0xA, 0x10))}

class Bank1:
    """tracks free words of bank 1 for code blocks"""
    def __init__(self, out): self.out = out
    def alloc(self, n, lo=0x1800, hi=0x2000):
        a = lo
        while a + n <= hi:
            if all(self.out[a + i] == 0xFFF for i in range(n)) and (a >> 8) == ((a + n - 1) >> 8): return a
            a += 1
        raise RuntimeError(f'no room for {n} words in bank 1')

