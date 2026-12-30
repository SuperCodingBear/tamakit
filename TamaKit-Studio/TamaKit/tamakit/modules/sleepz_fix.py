from . import Module


class SleepZFix(Module):
    title = 'Sleep Z fix'
    description = ('With the lights off the stock ROM draws the sleeping Z one display block left of where it draws them '
                   'with the lights on, so they jump when the light is switched. One word: 0x0417 LD X,#20 -> LD X,#30.')

    def plan(self, b, p):
        b.expect(0x0425, _Hook(2, "cfb319ce619e4aa1612b2ef297c43dd7c318f29c36f4476ddbef6c00cc296dc2"), 'lights-on Z code')
        b.write(0x0417, [0xB30], 'lights-off Z position', expect=_Hook(1, "1d8854d34e64094c70bb039dc82a931e36dfa77919e8958760f0a5279cf2482d"))

from ..compiler import Sealed as _Hook
