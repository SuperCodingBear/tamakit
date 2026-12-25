#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Instruction-set checks over all 4,096 words:
 1. tamakit.isa decodes every word to the same table entry tamalib (emu/cpu.c) executes;
 2. encode(decode(w)) == w, except words that are a second spelling of the same instruction (listed);
 3. every encoding the legacy scripts rely on is unchanged (they all go through tamakit.isa now)."""
import os, re, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit import isa
M = {'MASK_4B': 0xF00, 'MASK_6B': 0xFC0, 'MASK_7B': 0xFE0, 'MASK_8B': 0xFF0, 'MASK_10B': 0xFFC, 'MASK_12B': 0xFFF}
ops = []
for line in open(os.path.join(REPO, 'emu', 'cpu.c')):
    m = re.search(r'\{"(.*?)"\s*,\s*(0x[0-9A-F]+)\s*,\s*(\w+)\s*,', line)
    if m: ops.append((m.group(1).strip(), int(m.group(2), 16), int(m.group(3), 16) if m.group(3).startswith('0x') else M[m.group(3)]))
assert len(ops) == len(isa.TABLE) == 108, (len(ops), len(isa.TABLE))
# LDM/STM split one tamalib entry (A and B) into two: align by (code, mask)
def first(tab, w): return next(((c, k) for _, c, k, *r in tab if w & k == c), None)
bad = [w for w in range(4096) if first([(n, c, k) for n, c, k in ops], w) != first([(e[0], e[1], e[2]) for e in isa.TABLE], w)]
print(f'1. decoder agrees with tamalib on {4096 - len(bad)} / 4096 words'); assert not bad, [hex(w) for w in bad[:10]]
odd = [w for w in range(4096) if isa.encode(isa.decode(w)[0], isa.decode(w)[1:]) != w]
kinds = sorted({isa.decode(w)[0] for w in odd})
print(f'2. round trip exact on {4096 - len(odd)} words; {len(odd)} words are second spellings ({", ".join(kinds)})')
assert set(kinds) <= {'RLC', 'NOP5'} or not odd, kinds
known = {('LD', 'B', 'MX'): 0xEC6, ('LDPX', 'MX', 'A'): 0xEE8, ('CPI', 'MY', 0): 0xDF0, ('FAN', 'B', 6): 0xD96, ('ADDI', 'MX', 0xF): 0xC2F,
         ('ADCI', 'MX', 0xF): 0xC6F, ('ANDI', 'A', 3): 0xC83, ('XORI', 'B', 8): 0xD18, ('CP', 'B', 'MY'): 0xF07, ('LDXP', 'B'): 0xE81,
         ('LDPXI', 5): 0xE65, ('ORI', 'A', 8): 0xCC8, ('PUSH', 'B'): 0xFC1, ('LDPY', 'B', 'MY'): 0xEF7, ('LDYL', 'A'): 0xE98,
         ('CPYL', 3): 0xA73, ('ADCXL', 2): 0xA12, ('ADCXH', 7): 0xA07, ('LDM', 'A', 0xC): 0xFAC, ('LDM', 'B', 1): 0xFB1, ('JPBA',): 0xFE8,
         ('PUSHA',): 0xFC0, ('POPA',): 0xFD0, ('PUSHF',): 0xFCA, ('POPF',): 0xFDA, ('DI',): 0xF57, ('RSTC',): 0xF5E, ('SETD',): 0xF44,
         ('RSTD',): 0xF5B, ('ADD', 'B', 'A'): 0xA84, ('SUB', 'A', 'B'): 0xAA1, ('LDXL', 'A'): 0xE88, ('INCX',): 0xEE0, ('INCY',): 0xEF0}
for ins, want in known.items(): assert isa.encode(ins[0], ins[1:]) == want, (ins, hex(isa.encode(ins[0], ins[1:])), hex(want))
print(f'3. {len(known)} legacy encodings unchanged'); print('ISA OK')
