# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
from . import Module


class SleepZFix(Module):
    title = 'Sleep Z fix'
    description = ('With the lights off the stock ROM draws the sleeping Z one display block left of where it draws them '
                   'with the lights on, so they jump when the light is switched. One word: 0x0417 LD X,#20 -> LD X,#30.')

    def plan(self, b, p):
        b.expect(0x0425, [0xE13, 0xB30], 'lights-on Z code')
        b.write(0x0417, [0xB30], 'lights-off Z position', expect=[0xB20])
