# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module
from ..compiler import Sealed


def I(*x): return x
def L(n): return ('label', n)


class PoopSickness(Module):
    title = 'Eating with poop around can make the pet sick'
    description = ('After a meal or snack, if there is poop on screen and the pet is not sick, chance = poops / 32 (36 Hz '
                   'counter below the poop count, on an even second) to set the sickness timer 0x20D-0x20F to 0, so the '
                   'stock event check makes the pet sick. Hook: the shared end of the meal / snack code 0x0749-0x0750 '
                   'calls a bank-1 routine through RFS and carries on at 0x0752.')
    families = ('P1', 'P2')   # P2: needs a layout from bank1_tables (one egg) or p2_two_eggs
    requires = ('helpers',)

    def plan(self, b, p):
        within1 = (0x1000, 0x1FFF)
        rp = b.shared['rfs_entry'] >> 8                                            # reached through RFS's JPBA in its page
        b.block('E', [L('g0'), I('JP', 'g')], within=(rp << 8, rp << 8 | 0xFF))
        b.block('K1', [L('g'), I('LDI', 'A', 0), I('LDXP', 'A'), I('LDX', 0x48), I('FAN', 'MX', 8), I('JPNZ', 'd'),
                       I('LDX', 0x4D), I('LD', 'B', 'MX'), I('LDX', 0x5A), I('LD', 'A', 'MX'), I('JP', 'c')], within=within1)
        b.block('K2', [L('c'), I('CP', 'A', 'B'), I('JPNC', 'd'), I('LDX', 0x10), I('FAN', 'MX', 1), I('JPNZ', 'd'), I('JP', 's')], within=within1)
        b.block('K4', [L('s'), I('LDI', 'A', 2), I('LDXP', 'A'), I('LDX', 0x0D), I('LBPX', 0x00), I('JP', 's2')], within=within1)
        b.block('K5', [L('s2'), I('LDI', 'MX', 0), I('JP', 'd2')], within=within1)
        b.block('K3', [L('d'), I('LDI', 'A', 2), I('LDXP', 'A'),
                       L('d2'), I('LDX', 0x48), I('FAN', 'MX', 1), I('JPZ', 'e'), I('INCY'), L('e'), I('RET')], within=within1)
        stock = Sealed(8, 'cdf4c65a0aa692b2')      # the stock meal / snack end, by hash
        def hook(Lb):
            g0, rfs = Lb['g0'], Lb['RFS']
            if g0 >> 8 != rp: raise ValueError(f'poop_sickness entry must be in page {rp:02X}')
            return [0xE10 | g0 >> 4 & 0xF, 0xE00 | g0 & 0xF, 0xE40 | rfs >> 8, 0x400 | rfs & 0xFF, 0x052, 0xFFF, 0xFFF, 0xFFF]
        b.write_later(0x0749, 8, hook, 'meal / snack end: call the poop check (A,B = entry step for RFS)', expect=stock)
