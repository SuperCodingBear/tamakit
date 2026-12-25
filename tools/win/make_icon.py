# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""tools/win/tamakit.ico: the app icon (a red egg on a pixel grid, like the app's logo), drawn here, no outside art."""
import os
from PIL import Image, ImageDraw
def egg(n):
    im = Image.new('RGBA', (n, n), (0, 0, 0, 0)); d = ImageDraw.Draw(im); g = n / 16
    rows = ['......####......', '....########....', '...##########...', '..############..', '..############..', '.##############.',
            '.##############.', '.######..######.', '.#####....#####.', '.######..######.', '.##############.', '.##############.',
            '..############..', '...##########...', '....########....', '................']
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch == '#': d.rectangle([x * g, y * g, (x + 1) * g - 1, (y + 1) * g - 1], fill=(214, 64, 58, 255))
    return im
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tamakit.ico')
egg(256).save(out, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]); print(out)
