"""A small E0C6200 interpreter (the Tamagotchi CPU), following tamalib (emu/cpu.c) instruction by instruction: flags,
decimal mode, the page register reset after every instruction but PSET. No timers, interrupts or I/O: it is for
running a ROM's own routines on chosen inputs (for example Angel's picture decoder, tamakit/angel.py), so the kit
reads data the way the game does instead of reimplementing each format. tests/test_cpu6200.py checks it against
tamalib, instruction by instruction, on real routines."""
from . import isa


_REG = {'A': 0, 'B': 1, 'MX': 2, 'MY': 3}


class CpuError(Exception):
    pass


class Cpu:
    def __init__(self, words):
        self.W = list(words); self.m = [0] * 4096
        self.a = self.b = 0; self.x = self.y = 0; self.sp = 0xF0; self.c = self.z = self.d = self.i = 0
        self.pc = 0x100; self.np = 1; self.steps = 0
        self._dec = {}

    # registers and memory -------------------------------------------------------------------------------------
    def M(self, n): return self.m[n & 0xFFF]
    def setM(self, n, v): self.m[n & 0xFFF] = v & 0xF
    def rq(self, r):
        return (self.a, self.b, self.m[self.x], self.m[self.y])[r]
    def set_rq(self, r, v):
        v &= 0xF
        if r == 0: self.a = v
        elif r == 1: self.b = v
        elif r == 2: self.m[self.x] = v
        else: self.m[self.y] = v
    @property
    def flags(self): return self.c | self.z << 1 | self.d << 2 | self.i << 3
    @flags.setter
    def flags(self, f): self.c, self.z, self.d, self.i = f & 1, f >> 1 & 1, f >> 2 & 1, f >> 3 & 1
    def _xinc(self, n=1): self.x = (self.x & 0xF00) | ((self.x + n) & 0xFF)
    def _yinc(self, n=1): self.y = (self.y & 0xF00) | ((self.y + n) & 0xFF)

    # arithmetic as tamalib ------------------------------------------------------------------------------------
    def _add(self, r, v, carry):
        t = self.rq(r) + v + (self.c if carry else 0)
        if self.d:
            if t >= 10: self.set_rq(r, t - 10); self.c = 1
            else: self.set_rq(r, t); self.c = 0
        else: self.set_rq(r, t); self.c = 1 if t >> 4 else 0
        self.z = 1 if self.rq(r) == 0 else 0
    def _sub(self, r, v, carry):
        t = (self.rq(r) - v - (self.c if carry else 0)) & 0xFF
        if self.d and t >> 4: self.set_rq(r, t - 6)
        else: self.set_rq(r, t)
        self.c = 1 if t >> 4 else 0; self.z = 1 if self.rq(r) == 0 else 0
    def _cp(self, a, b): self.c = 1 if a < b else 0; self.z = 1 if a == b else 0

    def _push(self, v): self.sp = (self.sp - 1) & 0xFF; self.m[self.sp] = v & 0xF
    def _pop(self):
        v = self.m[self.sp]; self.sp = (self.sp + 1) & 0xFF; return v
    def _call(self, nxt):
        ret = (self.pc + 1) & 0x1FFF
        self.m[(self.sp - 1) & 0xFF] = ret >> 8 & 0xF; self.m[(self.sp - 2) & 0xFF] = ret >> 4 & 0xF; self.m[(self.sp - 3) & 0xFF] = ret & 0xF
        self.sp = (self.sp - 3) & 0xFF; return nxt
    def _ret(self):
        n = self.m[self.sp] | self.m[(self.sp + 1) & 0xFF] << 4 | self.m[(self.sp + 2) & 0xFF] << 8 | (self.pc >> 12 & 1) << 12
        self.sp = (self.sp + 3) & 0xFF; return n

    # one instruction ------------------------------------------------------------------------------------------
    def step(self):
        w = self.W[self.pc]; d = self._dec.get(w)
        if d is None:
            raw = isa.decode(w); d = self._dec[w] = tuple([raw[0]] + [_REG.get(v, v) if isinstance(v, str) else v for v in raw[1:]])
        op = d[0]; nxt = (self.pc + 1) & 0x1FFF; pset = False
        pcb = self.pc >> 12 & 1
        if op == 'PSET': self.np = d[1]; pset = True
        elif op == 'JP': nxt = d[1] | self.np << 8
        elif op == 'JPC': nxt = d[1] | self.np << 8 if self.c else nxt
        elif op == 'JPNC': nxt = d[1] | self.np << 8 if not self.c else nxt
        elif op == 'JPZ': nxt = d[1] | self.np << 8 if self.z else nxt
        elif op == 'JPNZ': nxt = d[1] | self.np << 8 if not self.z else nxt
        elif op == 'JPBA': nxt = self.a | self.b << 4 | self.np << 8
        elif op == 'CALL': nxt = self._call(d[1] | (self.np & 0xF) << 8 | pcb << 12)
        elif op == 'CALZ': nxt = self._call(d[1] | pcb << 12)
        elif op == 'RET': nxt = self._ret()
        elif op == 'RETS': nxt = (self._ret() + 1) & 0x1FFF
        elif op in ('RETD', 'LBPX'):
            if op == 'RETD': nxt = self._ret()
            v = d[1]; self.m[self.x] = v & 0xF; self.m[(self.x & 0xF00) | ((self.x + 1) & 0xFF)] = v >> 4; self._xinc(2)
        elif op in ('NOP5', 'NOP7'): pass
        elif op == 'HALT': raise CpuError(f'HALT at {self.pc:04X}')
        elif op == 'INCX': self._xinc()
        elif op == 'INCY': self._yinc()
        elif op == 'LDX': self.x = (self.x & 0xF00) | d[1]
        elif op == 'LDY': self.y = (self.y & 0xF00) | d[1]
        elif op in ('LDXP', 'LDXH', 'LDXL', 'LDYP', 'LDYH', 'LDYL'):
            v = self.rq(d[1]); reg = 'x' if op[2] == 'X' else 'y'; cur = getattr(self, reg); part = op[3]
            sh = {'P': 8, 'H': 4, 'L': 0}[part]; setattr(self, reg, (cur & ~(0xF << sh)) | v << sh)
        elif op in ('LDRXP', 'LDRXH', 'LDRXL', 'LDRYP', 'LDRYH', 'LDRYL'):
            reg = self.x if op[3] == 'X' else self.y; sh = {'P': 8, 'H': 4, 'L': 0}[op[4]]; self.set_rq(d[1], reg >> sh & 0xF)
        elif op in ('ADCXH', 'ADCXL', 'ADCYH', 'ADCYL'):
            reg = 'x' if op[3] == 'X' else 'y'; sh = 4 if op[4] == 'H' else 0; cur = getattr(self, reg)
            t = (cur >> sh & 0xF) + d[1] + self.c
            setattr(self, reg, (cur & ~(0xF << sh)) | (t & 0xF) << sh); self.c = 1 if t >> 4 else 0; self.z = 1 if not t & 0xF else 0
        elif op in ('CPXH', 'CPXL', 'CPYH', 'CPYL'):
            reg = self.x if op[2] == 'X' else self.y; self._cp(reg >> (4 if op[3] == 'H' else 0) & 0xF, d[1])
        elif op == 'LDI': self.set_rq(d[1], d[2])
        elif op == 'LD': self.set_rq(d[1], self.rq(d[2]))
        elif op == 'LDM':
            v = self.m[d[2]]
            if d[1] == 'A' or d[1] == 0: self.a = v
            else: self.b = v
        elif op == 'STM': self.m[d[1]] = self.a if d[2] in ('A', 0) else self.b
        elif op == 'LDPXI': self.m[self.x] = d[1]; self._xinc()
        elif op == 'LDPX': self.set_rq(d[1], self.rq(d[2])); self._xinc()
        elif op == 'LDPYI': self.m[self.y] = d[1]; self._yinc()
        elif op == 'LDPY': self.set_rq(d[1], self.rq(d[2])); self._yinc()
        elif op in ('SET', 'SCF', 'SZF', 'SETD', 'EI'):
            v = d[1] if op == 'SET' else {'SCF': 1, 'SZF': 2, 'SETD': 4, 'EI': 8}[op]; self.flags = self.flags | v
        elif op in ('RST', 'RSTC', 'RZF', 'RSTD', 'DI'):
            v = d[1] if op == 'RST' else {'RSTC': 0xE, 'RZF': 0xD, 'RSTD': 0xB, 'DI': 7}[op]; self.flags = self.flags & v
        elif op == 'INCSP': self.sp = (self.sp + 1) & 0xFF
        elif op == 'DECSP': self.sp = (self.sp - 1) & 0xFF
        elif op == 'PUSH': self._push(self.rq(d[1]))
        elif op in ('PUSHXP', 'PUSHXH', 'PUSHXL', 'PUSHYP', 'PUSHYH', 'PUSHYL'):
            reg = self.x if op[4] == 'X' else self.y; self._push(reg >> {'P': 8, 'H': 4, 'L': 0}[op[5]] & 0xF)
        elif op == 'PUSHF': self._push(self.flags)
        elif op == 'POP': self.set_rq(d[1], self._pop())
        elif op in ('POPXP', 'POPXH', 'POPXL', 'POPYP', 'POPYH', 'POPYL'):
            r = 'x' if op[3] == 'X' else 'y'; sh = {'P': 8, 'H': 4, 'L': 0}[op[4]]; cur = getattr(self, r)
            setattr(self, r, (cur & ~(0xF << sh)) | self._pop() << sh)
        elif op == 'POPF': self.flags = self._pop()
        elif op == 'LDSPH': self.sp = (self.sp & 0x0F) | self.rq(d[1]) << 4
        elif op == 'LDSPL': self.sp = (self.sp & 0xF0) | self.rq(d[1])
        elif op == 'LDRSPH': self.set_rq(d[1], self.sp >> 4)
        elif op == 'LDRSPL': self.set_rq(d[1], self.sp & 0xF)
        elif op == 'ADDI': self._add(d[1], d[2], False)
        elif op == 'ADD': self._add(d[1], self.rq(d[2]), False)
        elif op == 'ADCI': self._add(d[1], d[2], True)
        elif op == 'ADC': self._add(d[1], self.rq(d[2]), True)
        elif op == 'SUB': self._sub(d[1], self.rq(d[2]), False)
        elif op == 'SBCI': self._sub(d[1], d[2], True)
        elif op == 'SBC': self._sub(d[1], self.rq(d[2]), True)
        elif op in ('ANDI', 'AND', 'ORI', 'OR', 'XORI', 'XOR'):
            v = d[2] if op.endswith('I') else self.rq(d[2]); cur = self.rq(d[1])
            r = cur & v if op.startswith('AND') else cur | v if op.startswith('OR') else cur ^ v
            self.set_rq(d[1], r); self.z = 1 if r == 0 else 0
        elif op == 'CPI': self._cp(self.rq(d[1]), d[2])
        elif op == 'CP': self._cp(self.rq(d[1]), self.rq(d[2]))
        elif op == 'FAN': self.z = 1 if not self.rq(d[1]) & d[2] else 0
        elif op == 'FANR': self.z = 1 if not self.rq(d[1]) & self.rq(d[2]) else 0
        elif op == 'RLC':
            v = self.rq(d[1]); self.set_rq(d[1], v << 1 | self.c); self.c = v >> 3 & 1
        elif op == 'RRC':
            v = self.rq(d[1]); self.set_rq(d[1], v >> 1 | self.c << 3); self.c = v & 1
        elif op in ('INCM', 'DECM'):
            t = (self.m[d[1]] + (1 if op == 'INCM' else -1)) & 0xFF; self.m[d[1]] = t & 0xF
            self.c = 1 if t >> 4 else 0; self.z = 1 if not t & 0xF else 0
        elif op in ('ACPX', 'ACPY', 'SCPX', 'SCPY'):
            addr = self.x if op[3] == 'X' else self.y
            if op[0] == 'A':
                t = self.m[addr] + self.rq(d[1]) + self.c
                if self.d:
                    if t >= 10: self.m[addr] = t - 10; self.c = 1
                    else: self.m[addr] = t; self.c = 0
                else: self.m[addr] = t & 0xF; self.c = 1 if t >> 4 else 0
            else:
                t = (self.m[addr] - self.rq(d[1]) - self.c) & 0xFF
                self.m[addr] = (t - 6) & 0xF if self.d and t >> 4 else t & 0xF; self.c = 1 if t >> 4 else 0
            self.z = 1 if self.m[addr] == 0 else 0
            if op[3] == 'X': self._xinc()
            else: self._yinc()
        elif op == 'NOT':
            self.set_rq(d[1], ~self.rq(d[1])); self.z = 1 if self.rq(d[1]) == 0 else 0
        else:
            raise CpuError(f'instruction {op} ({w:03X}) at {self.pc:04X} is not handled')
        self.pc = nxt & 0x1FFF; self.steps += 1
        if not pset: self.np = self.pc >> 8 & 0x1F

    def call(self, addr, limit=200000, **regs):
        """run the routine at addr as if CALLed (a sentinel return address), until it returns"""
        for k, v in regs.items(): setattr(self, k, v)
        sentinel = 0x0FFE | (addr & 0x1000)
        self.m[(self.sp - 1) & 0xFF] = sentinel >> 8 & 0xF; self.m[(self.sp - 2) & 0xFF] = sentinel >> 4 & 0xF; self.m[(self.sp - 3) & 0xFF] = sentinel & 0xF
        self.sp = (self.sp - 3) & 0xFF; self.pc = addr; self.np = addr >> 8 & 0x1F
        for _ in range(limit):
            if self.pc == sentinel: return self
            self.step()
        raise CpuError(f'routine {addr:04X} did not return within {limit} instructions')
