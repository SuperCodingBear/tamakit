#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Card Match minigame v4 for Tamagotchi P2 builds: the Japanese original and the English Tamagotchi-P2-EN,
Tamagotchi-P2-A-JPtoEN and Tamagotchi-P2-B-JPtoEN (12 KB). Replaces P2's higher/lower game.
Same game as the P1 builds (arrow between the cards, A flips it, B confirms, C quits, pet reacts every round,
5 rounds / 3 wins, silent exit after 15 s idle). Variants: baby (default; uses P2's own baby) or --nobaby.

usage:  python3 apply_cardmatch_p2.py INPUT.bin OUTPUT.bin [--nobaby] [--tiles CARDMATCH_P1J.bin] [--force]

--tiles takes the card graphics from a P1J Card Match ROM (edit them there with TamaTool or card_tiles.py):
card tops = glyphs 3C-3F, card bottoms = 35-38, card back = 17 / 30. The baby always comes from the P2 ROM itself.
Where things go: game code in P2's game area 0x0606-0x06C4 and the free words 0x06DE-0x06FF; every card tile split
into two 4-column halves in the never-read state 0xB-0xF entries of the character tables (pages 0x0A/0x0B; the pet
state only takes values 0-0xA); the baby looking right as a full tile in the free words at 0x01F7.
The input is never modified. Every word the patch replaces is checked first; --force skips that check."""
import sys, hashlib, re
BABY = [
  (0x0417, "#1:1d8854d34e64094c", "B30"),                # lights off: sleep Z at 0x130 like lights on
  (0x060F, "#55:38334a7f97814074", "B82E65E60E604955EFB90E4E452<0622:9>4955EFB57E2FE0FE80B21EC24A3556521D91787B57DE06F6D946375BBB84D21021D926255BBB5AEC2B85EC8CA1E49400EC6A85B10A86B80"),
  (0x0647, "#21:2d783c64cae24ba2", "A82B81EC85405EFB844BCB044E2B2C4DEE004AB5EFB854BCB2C4E2E084AB5EF"),
  (0x065D, "#104:f5ea27f52f95587b", "EC2B85F02765B83C2148906648EB82C2F721B83EC2E15AA4E4C4F2<0688:9>27EB41E4C4E248907F48E5EF4F8B29DA1787<06A4:4>0F6<06AA:4>092<06AF:7>540B044DEB2C4DE5EFB84DE05F5B1A7A24B00A34B6D885F5B987A9E180ECE410F74A3556B2053CFDF90891C93E97F91C11C91C91C97F93E91C108EC2B80E88<02FB:5>FFF"),
  (0x06DE, "#33:d58eb6bef600e4f3", "E184F1E1A0E9C83A80EC45F5FC14ECFD1F5EA070F1E0B4EFC11E4AFE8E0B4F4C11E4BFE8E45017<0699:6>0C5"),
  (0x0900, "#5:c5fec34b4af8bfc7", "B10EE2A82C0D203"),
  (0x0CF2, "#5:635bbfd8c0bf3194", "B90<0CF2:4>"),
  (0x0CF8, "#1:a2c4aed1cf757cd9", "E60"),
  (0x0CFA, "#3:4f0ff703ab2d3d42", "EE9E601FF"),
  (0x0E01, "#12:2e0369d3b07fdded", "10E11111A11F11F12410E12913413D14614D"),
  (0x0E11, "#13:dfa0b75f43fb45ad", "<0E16:8>115<0E1F:4>"),
  (0x0E1F, "#1:5df4ac6452f90d7b", "962"),
  (0x0E21, "#2:91d4d92b374b24d0", "97F950"),
  (0x0E24, "#4:7298155417a5ff10", "<0E29:4>"),
  (0x0E29, "#49:0342ba86bfe7c69a", "<0E31:10>131<0E3C:8>13A<0E45:20>14F<061A:7>1FF"),
]
NOBABY = [
  (0x0417, "#1:1d8854d34e64094c", "B30"),                # lights off: sleep Z at 0x130 like lights on
  (0x060F, "#52:9c3bcd09ceed9d1f", "B82E65E60E604925EFB90E4E452<0622:9>4925565EFB57E2F521D91784B57DE06F6D946325BBB84D21021D926265BBB5AEC2B85EC8CA1E49400EC6A85B10A86B80EC9A82"),
  (0x0644, "#129:65a02e32f434abd2", "EC85405EFB844A9B044E2B2C4DE556B2053C5EFB854A9B2C4E2556B2053C5EFB84EC2B85F02762B83C2148606348BB82C2F721B83EC2E15AA4E4C4F2<0688:9>27BB41E4C4E248607C48B5EF4F8B29DA1784<06A4:4>0F6<06AA:4>08F<06AF:7>540B044DEB2C4DE5EFB84DE05F5B1A7A390891C93E97F91C11C91C91C97F93E91C108EC2B80E88<02FB:5><06DE:20>"),
  (0x06DE, "#33:d58eb6bef600e4f3", "E184F1E1A0E9C83A80EC45F5FC14ECFD1F5EA070F1E0B4EFC11E4AFE8E0B4F4C11E4BFE8E45017<0699:6>0C5"),
  (0x0900, "#5:c5fec34b4af8bfc7", "B10EE2A82C0D203"),
  (0x0CF2, "#5:635bbfd8c0bf3194", "B90<0CF2:4>"),
  (0x0CF8, "#1:a2c4aed1cf757cd9", "E60"),
  (0x0CFA, "#3:4f0ff703ab2d3d42", "EE9E601FF"),
  (0x0E01, "#12:2e0369d3b07fdded", "10E11111A11F11F12410E12913413D14614D"),
  (0x0E11, "#13:dfa0b75f43fb45ad", "<0E16:8>115<0E1F:4>"),
  (0x0E1F, "#1:5df4ac6452f90d7b", "962"),
  (0x0E21, "#2:91d4d92b374b24d0", "97F950"),
  (0x0E24, "#4:7298155417a5ff10", "<0E29:4>"),
  (0x0E29, "#49:0342ba86bfe7c69a", "<0E31:10>131<0E3C:8>13A<0E45:20>14F<061A:7>1FF"),
]
BASES = {"7ee70ec703f390e17f6a3a4c817ba6e6f6ea97a718969aefd8641b7e2e1aa6c8": "P2J"}
NAMES = {'P2J': 'Tamagotchi P2 (Japanese original)', 'P2EN': 'Tamagotchi-P2-EN', 'P2A': 'Tamagotchi-P2-A-JPtoEN', 'P2B': 'Tamagotchi-P2-B-JPtoEN'}
TESTED = {'baby': {'P2J': '632204902ead4bfa0b3f47168e6ddc90ffbf1b7ac5ac2569bccbf27608889e5c', 'P2EN': 'd830b2d71aa25a1ebea23f57325c1c66e2fa5ba41c93024a5c85bc6a23573888', 'P2A': 'ea6c2079eb8bb1199edefbda3b6f885eacb7fa96cd0b8bbc34fd6147ef5cac09', 'P2B': '21178c69cc070d3be72a51456e2ef1a29f76c5422e73c07d52ec5b64e903a368'}, 'nobaby': {'P2J': '1d14e80d46cc2d66527fad445131a62a5d283ff20d7064356c0dd33f620cf3d6', 'P2EN': 'e86810d1c9ccb06e7b1e816d5c03f513768d7c6d9e7b5cd51abc41d0a62c7986', 'P2A': '6d2b54d7fc9393001e03be9ab008f384ebfbef344d2768174c4f6b81c760e0a1', 'P2B': '228ab6f174ffa9b0cc0a97d4b8586b88bc6acccf8027acb85173d9c48411e958'}}
TILES = {  # card glyph id (as in the P1J Card Match ROM): 8 columns, bit 0 = top row
  0x3C: [0xF8, 0x04, 0xC4, 0xC4, 0xC4, 0xC4, 0x04, 0xF8],
  0x3D: [0xF8, 0x04, 0x84, 0xC4, 0xC4, 0x84, 0x04, 0xF8],
  0x3E: [0xF8, 0x04, 0x84, 0xE4, 0xE4, 0x84, 0x04, 0xF8],
  0x3F: [0xF8, 0x04, 0x04, 0xC4, 0xC4, 0x04, 0x04, 0xF8],
  0x35: [0x1F, 0x20, 0x23, 0x23, 0x23, 0x23, 0x20, 0x1F],
  0x36: [0x1F, 0x20, 0x21, 0x23, 0x23, 0x21, 0x20, 0x1F],
  0x37: [0x1F, 0x20, 0x21, 0x27, 0x27, 0x21, 0x20, 0x1F],
  0x38: [0x1F, 0x20, 0x20, 0x23, 0x23, 0x20, 0x20, 0x1F],
  0x17: [0xF8, 0xAC, 0x54, 0xAC, 0x54, 0xAC, 0x54, 0xF8],
  0x30: [0x1F, 0x2A, 0x35, 0x2A, 0x35, 0x2A, 0x35, 0x1F],
}

def sealed_ok(W, a, oh):
    """the words this patch replaces, checked by hash ("#n:hash") so the script carries none of the ROM's words"""
    n, hh = oh[1:].split(':'); n = int(n)
    return hashlib.sha256(bytes(b for w in W[a:a + n] for b in (w >> 8, w & 0xFF))).hexdigest()[:len(hh)] == hh
def new_words(nh, W0):
    """replacement words: 3-hex-digit words, and <AAAA:n> = n words copied from the input ROM at AAAA"""
    out = []
    for lit, src, n in re.findall(r'([0-9A-F]+)|<([0-9A-F]{4}):(\d+)>', nh):
        if lit: out += [int(lit[i:i + 3], 16) for i in range(0, len(lit), 3)]
        else: out += W0[int(src, 16):int(src, 16) + int(n)]
    return out
def words(h): return [int(h[i:i + 3], 16) for i in range(0, len(h), 3)]
def layout(baby):
    """(address, glyph id or 'babyL'/'babyR', part) for every tile half / full tile."""
    out = []
    for s in range(4):
        for page, g in ((0x0A, 0x3C + s), (0x0B, 0x35 + s)):
            out += [(page << 8 | (2 * s) << 4 | 0xB, g, 'left'), (page << 8 | (2 * s + 1) << 4 | 0xB, g, 'right')]
    for row, g in ((8, 0x17), (0xA, 0x30)):
        out += [(0x0B00 | row << 4 | 0xB, g, 'left'), (0x0B00 | (row + 1) << 4 | 0xB, g, 'right')]
    if baby:
        out += [(0x0A8B, 'babyL', 'left'), (0x0A9B, 'babyL', 'right'), (0x01F7, 'babyR', 'full')]
    return out
def main():
    args, flags, tiles_rom = [], set(), None
    it = iter(sys.argv[1:])
    for a in it:
        if a == '--tiles': tiles_rom = next(it, None)
        elif a.startswith('--'): flags.add(a)
        else: args.append(a)
    if len(args) != 2: sys.exit(__doc__)
    src, dst = args
    if src == dst: sys.exit('refusing to overwrite the input; give a different output file')
    data = open(src, 'rb').read()
    if len(data) != 12288: sys.exit(f'{src}: {len(data)} bytes, expected 12288 (P2 ROM)')
    sha = hashlib.sha256(data).hexdigest()
    if sha in BASES: print('input:', NAMES[BASES[sha]])
    else:
        print(f'input is not one of the known P2 builds (sha256 {sha[:16]}...)')
        if '--force' not in flags: sys.exit('not applied (use --force for a modified P2 build that passes the word checks)')
    variant = 'nobaby' if '--nobaby' in flags else 'baby'
    patch = NOBABY if variant == 'nobaby' else BABY
    W = [data[2 * i] << 8 | data[2 * i + 1] for i in range(6144)]
    tiles = dict(TILES)
    if tiles_rom:
        t = open(tiles_rom, 'rb').read(); T = [t[2 * i] << 8 | t[2 * i + 1] for i in range(len(t) // 2)]
        for g in tiles:
            a = 0x1600 + 8 * g
            if not all(T[a + k] >> 8 == (9 if k < 7 else 1) for k in range(8)): sys.exit(f'{tiles_rom}: glyph {g:02X} is not a graphic')
            tiles[g] = [T[a + k] & 0xFF for k in range(8)]
    baby = [W[0x1030 + k] & 0xFF for k in range(4, 12)]          # P2 baby, pose 0 (its 'no' pose), looking left
    tiles['babyL'] = baby; tiles['babyR'] = baby[::-1]
    bad = [a for a, oh, nh in patch if not sealed_ok(W, a, oh)]
    if W[0x0CF7] >> 8 != 9: bad.append(0x0CF7)
    if not all(W[0x1030 + k] >> 8 == (9 if k < 15 else 1) for k in range(16)): bad.append(0x1030)
    for a, g, part in layout(variant == 'baby'):
        if part == 'full': bad += [a + k for k in range(8) if W[a + k] != 0xFFF]
        else: bad += [a + k for k in range(4) if W[a + k] >> 8 != 1]
    if bad and '--force' not in flags:
        print(f'{len(bad)} places this patch changes are not as expected, first at ' + ', '.join(f'0x{a:04X}' for a in bad[:8]))
        sys.exit('not applied (not a P2 build this patch knows, or it already has edits in the areas this patch uses)')
    vs = W[0x0CF7] & 0xFF                                         # the ROM's own "VS" glyph for the score screen
    W0 = list(W)
    for a, oh, nh in patch:
        for i, n in enumerate(new_words(nh, W0)): W[a + i] = n
    W[0x0CF7] = 0xEE8                                             # score helper word 6: LDPX MX,A (wins digit)
    W[0x0CF9] = 0x900 | vs                                        # score helper word 8: LBPX <this ROM's VS glyph>
    for a, g, part in layout(variant == 'baby'):
        c = tiles[g]
        if part == 'full':
            for k in range(8): W[a + k] = (0x900 if k < 7 else 0x100) | c[k]
        else:
            h = c[:4] if part == 'left' else c[4:]
            for k in range(4): W[a + k] = (0x900 if k < 3 else 0x100) | h[k]
    out = bytes(b for w in W for b in (w >> 8, w & 0xFF))
    open(dst, 'wb').write(out)
    osha = hashlib.sha256(out).hexdigest()
    print(f'wrote {dst} ({variant})  sha256 {osha}')
    if sha in BASES and not tiles_rom:
        print('verified: identical to the tested build' if osha == TESTED[variant][BASES[sha]] else 'WARNING: output differs from the tested build')
if __name__ == '__main__': main()
