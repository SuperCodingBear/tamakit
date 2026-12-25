# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Minimal two-pass assembler for the E0C6200 (Tamagotchi P1/P2), enough for game templates.
Program = list of lines: ('label', name) or (mnemonic, args...).  Register names: A B MX MY (R0..R3 / Q0..Q3).
Branch targets are labels in the same page (or absolute ints); far calls use ('PSET', page) first.
Every encoding is checked by disassembling it back with dis.py."""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from dis import dis
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from tamakit import isa as _isa
R = {'A': 0, 'B': 1, 'MX': 2, 'MY': 3}
def enc(op, a, labels, here):
    """all encodings now come from tamakit.isa (one table, checked against tamalib by tests/test_isa.py)"""
    return _isa.encode(op, tuple(a), labels)
def assemble(prog, org):
    labels = {}; a = org
    for ln in prog:
        if ln[0] == 'label': labels[ln[1]] = a
        else: a += 1
    words = []; a = org; listing = []
    for ln in prog:
        if ln[0] == 'label': listing.append(f'{ln[1]}:'); continue
        w = enc(ln[0], ln[1:], labels, a)
        if ln[0] in ('JP', 'JPC', 'JPNC', 'CALL', 'JPZ', 'JPNZ') and isinstance(ln[1], str):
            assert (labels[ln[1]] >> 8) == (a >> 8), f'label {ln[1]} not in page of {a:04X}'
        words.append(w); listing.append(f'  {a:04X} {w:03X}  {dis(w):<22s} ; {" ".join(str(x) for x in ln)}'); a += 1
    return words, labels, listing
# self-check against known encodings from the ROM
for (op, args), want in [(('LD', ('B', 'MX')), 0xEC6), (('LDPX', ('MX', 'A')), 0xEE8), (('CPI', ('MY', 0)), 0xDF0), (('FAN', ('B', 6)), 0xD96),
                         (('ADDI', ('MX', 0xF)), 0xC2F), (('ADCI', ('MX', 0xF)), 0xC6F), (('ANDI', ('A', 3)), 0xC83), (('XORI', ('B', 8)), 0xD18),
                         (('CP', ('B', 'MY')), 0xF07), (('LDXP', ('B',)), 0xE81), (('LDPXI', (5,)), 0xE65), (('ORI', ('A', 8)), 0xCC8), (('PUSH', ('B',)), 0xFC1)]:
    got = enc(op, args, {}, 0); assert got == want, (op, hex(got), hex(want))
