# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""E0C6200 instruction set (Tamagotchi P1/P2 CPU): one table drives the encoder, the decoder and the assembler.

Instructions are tuples, e.g. ('LDX', 0x48), ('FAN', 'MX', 8), ('JPNZ', 'loop'), ('label', 'loop').
Registers: A B MX MY (MX = M(X), MY = M(Y)).  Immediates are 4-bit unless the operand kind says otherwise.
The table follows tamalib's opcode table (emu/cpu.c) entry for entry and in the same order, so decoding a word picks
the same instruction tamalib executes; tests/test_isa.py checks this for all 4,096 words.

Mnemonics are the ones the existing build scripts use (LDI, ADDI, FAN, LDM, PUSHF, ...); a few extra aliases are
accepted when encoding (see ALIASES).
"""
R = {'A': 0, 'B': 1, 'MX': 2, 'MY': 3}
RN = {v: k for k, v in R.items()}

# (mnemonic, code, mask, operand kinds)   kinds: t8 = branch target (low 8 bits), n8 = 8-bit value, p5 = page,
#   i4 = 4-bit immediate, r@s = register in bits s..s+1, q@s = second register, rs = register in bits 4-5 (r,i forms)
TABLE = [
    ('PSET', 0xE40, 0xFE0, ['p5']),
    ('JP', 0x000, 0xF00, ['t8']), ('JPC', 0x200, 0xF00, ['t8']), ('JPNC', 0x300, 0xF00, ['t8']),
    ('JPZ', 0x600, 0xF00, ['t8']), ('JPNZ', 0x700, 0xF00, ['t8']),
    ('JPBA', 0xFE8, 0xFFF, []), ('CALL', 0x400, 0xF00, ['t8']), ('CALZ', 0x500, 0xF00, ['n8']),
    ('RET', 0xFDF, 0xFFF, []), ('RETS', 0xFDE, 0xFFF, []), ('RETD', 0x100, 0xF00, ['n8']),
    ('NOP5', 0xFFB, 0xFFF, []), ('NOP7', 0xFFF, 0xFFF, []), ('HALT', 0xFF8, 0xFFF, []),
    ('INCX', 0xEE0, 0xFFF, []), ('INCY', 0xEF0, 0xFFF, []),
    ('LDX', 0xB00, 0xF00, ['n8']), ('LDY', 0x800, 0xF00, ['n8']),
    ('LDXP', 0xE80, 0xFFC, ['r@0']), ('LDXH', 0xE84, 0xFFC, ['r@0']), ('LDXL', 0xE88, 0xFFC, ['r@0']),
    ('LDYP', 0xE90, 0xFFC, ['r@0']), ('LDYH', 0xE94, 0xFFC, ['r@0']), ('LDYL', 0xE98, 0xFFC, ['r@0']),
    ('LDRXP', 0xEA0, 0xFFC, ['r@0']), ('LDRXH', 0xEA4, 0xFFC, ['r@0']), ('LDRXL', 0xEA8, 0xFFC, ['r@0']),
    ('LDRYP', 0xEB0, 0xFFC, ['r@0']), ('LDRYH', 0xEB4, 0xFFC, ['r@0']), ('LDRYL', 0xEB8, 0xFFC, ['r@0']),
    ('ADCXH', 0xA00, 0xFF0, ['i4']), ('ADCXL', 0xA10, 0xFF0, ['i4']), ('ADCYH', 0xA20, 0xFF0, ['i4']), ('ADCYL', 0xA30, 0xFF0, ['i4']),
    ('CPXH', 0xA40, 0xFF0, ['i4']), ('CPXL', 0xA50, 0xFF0, ['i4']), ('CPYH', 0xA60, 0xFF0, ['i4']), ('CPYL', 0xA70, 0xFF0, ['i4']),
    ('LDI', 0xE00, 0xFC0, ['rs', 'i4']), ('LD', 0xEC0, 0xFF0, ['r@2', 'q@0']),
    ('LDM', 0xFA0, 0xFF0, ['A', 'i4']), ('LDM', 0xFB0, 0xFF0, ['B', 'i4']),          # LD A/B, M(n)  (RAM 0x00-0x0F)
    ('STM', 0xF80, 0xFF0, ['i4', 'A']), ('STM', 0xF90, 0xFF0, ['i4', 'B']),          # LD M(n), A/B
    ('LDPXI', 0xE60, 0xFF0, ['i4']), ('LDPX', 0xEE0, 0xFF0, ['r@2', 'q@0']),
    ('LDPYI', 0xE70, 0xFF0, ['i4']), ('LDPY', 0xEF0, 0xFF0, ['r@2', 'q@0']),
    ('LBPX', 0x900, 0xF00, ['n8']),
    ('SET', 0xF40, 0xFF0, ['i4']), ('RST', 0xF50, 0xFF0, ['i4']),
    ('SCF', 0xF41, 0xFFF, []), ('RSTC', 0xF5E, 0xFFF, []), ('SZF', 0xF42, 0xFFF, []), ('RZF', 0xF5D, 0xFFF, []),
    ('SETD', 0xF44, 0xFFF, []), ('RSTD', 0xF5B, 0xFFF, []), ('EI', 0xF48, 0xFFF, []), ('DI', 0xF57, 0xFFF, []),
    ('INCSP', 0xFDB, 0xFFF, []), ('DECSP', 0xFCB, 0xFFF, []),
    ('PUSH', 0xFC0, 0xFFC, ['r@0']), ('PUSHXP', 0xFC4, 0xFFF, []), ('PUSHXH', 0xFC5, 0xFFF, []), ('PUSHXL', 0xFC6, 0xFFF, []),
    ('PUSHYP', 0xFC7, 0xFFF, []), ('PUSHYH', 0xFC8, 0xFFF, []), ('PUSHYL', 0xFC9, 0xFFF, []), ('PUSHF', 0xFCA, 0xFFF, []),
    ('POP', 0xFD0, 0xFFC, ['r@0']), ('POPXP', 0xFD4, 0xFFF, []), ('POPXH', 0xFD5, 0xFFF, []), ('POPXL', 0xFD6, 0xFFF, []),
    ('POPYP', 0xFD7, 0xFFF, []), ('POPYH', 0xFD8, 0xFFF, []), ('POPYL', 0xFD9, 0xFFF, []), ('POPF', 0xFDA, 0xFFF, []),
    ('LDSPH', 0xFE0, 0xFFC, ['r@0']), ('LDSPL', 0xFF0, 0xFFC, ['r@0']), ('LDRSPH', 0xFE4, 0xFFC, ['r@0']), ('LDRSPL', 0xFF4, 0xFFC, ['r@0']),
    ('ADDI', 0xC00, 0xFC0, ['rs', 'i4']), ('ADD', 0xA80, 0xFF0, ['r@2', 'q@0']),
    ('ADCI', 0xC40, 0xFC0, ['rs', 'i4']), ('ADC', 0xA90, 0xFF0, ['r@2', 'q@0']),
    ('SUB', 0xAA0, 0xFF0, ['r@2', 'q@0']),
    ('SBCI', 0xD40, 0xFC0, ['rs', 'i4']), ('SBC', 0xAB0, 0xFF0, ['r@2', 'q@0']),
    ('ANDI', 0xC80, 0xFC0, ['rs', 'i4']), ('AND', 0xAC0, 0xFF0, ['r@2', 'q@0']),
    ('ORI', 0xCC0, 0xFC0, ['rs', 'i4']), ('OR', 0xAD0, 0xFF0, ['r@2', 'q@0']),
    ('XORI', 0xD00, 0xFC0, ['rs', 'i4']), ('XOR', 0xAE0, 0xFF0, ['r@2', 'q@0']),
    ('CPI', 0xDC0, 0xFC0, ['rs', 'i4']), ('CP', 0xF00, 0xFF0, ['r@2', 'q@0']),
    ('FAN', 0xD80, 0xFC0, ['rs', 'i4']), ('FANR', 0xF10, 0xFF0, ['r@2', 'q@0']),
    ('RLC', 0xAF0, 0xFF0, ['r@0x']), ('RRC', 0xE8C, 0xFFC, ['r@0']),
    ('INCM', 0xF60, 0xFF0, ['i4']), ('DECM', 0xF70, 0xFF0, ['i4']),
    ('ACPX', 0xF28, 0xFFC, ['r@0']), ('ACPY', 0xF2C, 0xFFC, ['r@0']), ('SCPX', 0xF38, 0xFFC, ['r@0']), ('SCPY', 0xF3C, 0xFFC, ['r@0']),
    ('NOT', 0xD0F, 0xFCF, ['rs']),
]
BRANCHES = ('JP', 'JPC', 'JPNC', 'JPZ', 'JPNZ', 'CALL')
ALIASES = {'PUSHA': ('PUSH', 'A'), 'POPA': ('POP', 'A'), 'RCF': ('RSTC',), 'SDF': ('SETD',), 'RDF': ('RSTD',)}
BY_NAME = {}
for _e in TABLE: BY_NAME.setdefault(_e[0], []).append(_e)

def _fields(kinds, args, labels):
    v = 0
    for k, a in zip(kinds, args):
        if k == 't8': v |= (labels[a] if isinstance(a, str) else a) & 0xFF
        elif k == 'n8': v |= a & 0xFF
        elif k == 'p5': v |= a & 0x1F
        elif k == 'i4': v |= a & 0xF
        elif k == 'rs': v |= R[a] << 4
        elif k in ('r@0', 'q@0'): v |= R[a]
        elif k == 'r@2': v |= R[a] << 2
        elif k == 'r@0x': v |= R[a] << 2 | R[a]          # RLC r: both register fields hold r
        elif k in ('A', 'B'):
            if a != k: return None
        else: raise ValueError(k)
    return v

def encode(op, args=(), labels=None):
    """one instruction -> 12-bit word.  FAN/CP accept a register or an immediate as second operand."""
    labels = labels or {}
    if op == 'WORD': return args[0] & 0xFFF
    if op in ALIASES: op, args = ALIASES[op][0], tuple(ALIASES[op][1:]) + tuple(args)
    if op in ('FAN', 'CP') and len(args) == 2 and isinstance(args[1], str): op = 'FANR' if op == 'FAN' else 'CP'
    elif op == 'CP' and len(args) == 2: op = 'CPI'
    if op not in BY_NAME: raise ValueError(f'unknown instruction {op}')
    for name, code, mask, kinds in BY_NAME[op]:
        if len(kinds) != len(args): continue
        f = _fields(kinds, args, labels)
        if f is not None: return code | f
    raise ValueError(f'bad operands for {op}: {args}')

def decode(w):
    """12-bit word -> instruction tuple (the same instruction tamalib executes); never fails (unknown -> WORD)"""
    for name, code, mask, kinds in TABLE:
        if w & mask != code: continue
        args = []
        for k in kinds:
            if k in ('t8', 'n8'): args.append(w & 0xFF)
            elif k == 'p5': args.append(w & 0x1F)
            elif k == 'i4': args.append(w & 0xF)
            elif k == 'rs': args.append(RN[w >> 4 & 3])
            elif k in ('r@0', 'q@0'): args.append(RN[w & 3])
            elif k == 'r@2': args.append(RN[w >> 2 & 3])
            elif k == 'r@0x': args.append(RN[w >> 2 & 3])
            elif k in ('A', 'B'): args.append(k)
        return (name, *args)
    return ('WORD', w)

def fmt(ins):
    op, *a = ins
    return op + (' ' + ', '.join(f'0x{x:02X}' if isinstance(x, int) else str(x) for x in a) if a else '')

def assemble(prog, org):
    """two-pass, one page: labels must be in the same page as branches to them (use the linker across pages).
    returns (words, labels, listing lines)"""
    labels = {}; a = org
    for ln in prog:
        if ln[0] == 'label': labels[ln[1]] = a
        else: a += 1
    words = []; a = org; listing = []
    for ln in prog:
        if ln[0] == 'label': listing.append(f'{ln[1]}:'); continue
        if ln[0] in BRANCHES and isinstance(ln[1], str) and labels[ln[1]] >> 8 != a >> 8:
            raise ValueError(f'label {ln[1]} (0x{labels[ln[1]]:04X}) is not in the page of 0x{a:04X}')
        w = encode(ln[0], ln[1:], labels)
        words.append(w); listing.append(f'  {a:04X} {w:03X}  {fmt(decode(w)):<22s} ; {" ".join(str(x) for x in ln)}'); a += 1
    return words, labels, listing

def load(path):
    d = open(path, 'rb').read(); return [d[i] << 8 | d[i + 1] for i in range(0, len(d), 2)]
def save(path, words):
    open(path, 'wb').write(bytes(b for w in words for b in (w >> 8, w & 0xFF)))

def enc(op, args, labels, here=None):
    """linker interface (op, args, labels, address)"""
    return encode(op, tuple(args), labels)
