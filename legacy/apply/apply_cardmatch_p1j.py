#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Card Match minigame v4 for Tamagotchi P1 (Japanese original ROM, 12 KB, SHA-256 efd0eb757a052e10...).
Replaces the stock left/right game. Two face-down cards, the arrow between them points at your pick (A flips it,
B confirms, C quits). The CPU picks one of the two at random; your card is shown on the left, the CPU card on the
right, then flipped. Same shape = round won. The pet reacts after every round (stock happy/angry reaction and jingle).
5 rounds, 3 wins needed, stock score screen and reward. Idle 15 s = silent exit.
Variants: baby (default) - Babytchi sits under the arrow, looks left/right (half a second each way) while you choose, looks at your card,
           then at the CPU card;  nobaby - same game without the baby.
usage:  python3 apply_cardmatch_p1j.py INPUT.bin OUTPUT.bin [--nobaby] [--force]
The input file is never modified. Every place it changes is checked against the original first (by hash: the script carries none of the ROM's words); --force skips that
check (only for ROMs you know are P1J with unrelated edits elsewhere)."""
import sys, hashlib, re
ORIG_SHA256 = "efd0eb757a052e109ec65e3e695653b63bbcd76506e9cdf17e3dd6bab2eb609a"
# (start address, original words, new words) as 3-hex-digit 12-bit words; file stores each word as 2 bytes, high first
BABY_SHA256 = "7e2952ef14564488b131fc9cbe42da6cfd8e93a5e8a2a6f14cee226d1114e800"
BABY = [
  (0x0417, "#1:1d8854d34e64094c", "B30"),                # lights off: sleep Z at 0x130 like lights on
  (0x02FC, "#4:63f6070d1f2dd1dd", "B46F44E4B0FC"),
  (0x062D, "#176:e1eb417fb954ccb3", "B82E65E60E604B55EFB90E4E452<0640:9>4B55EFB57E2FE0FE80B21EC24C1556521D917A7B57DE06FED946555BBB84D2103FD926435BBB5AEC2B85EC8CA1E49400EC6A85B10A86B80EC9A82B81EC85405EFB844DCB044D0B2C4CEE004C95EFB854DCB2C4D0E084C95EFB84EC2B85F02783B83C214A90844AEB82C2F73FB83EC2E15AA4E4C4F5<06A6:9>29CB41E4C4E54A909D4AEE424FCF5B4E5B29DA17A7<06C2:4>0FE<06C8:4>0B2<06CD:7>540B044CEB2C4CE5EFB84EC2C06E12B184D7B98D88E0EE106D7E08E120D74C1556B2053CFDFE07E11FC04D7FD0F5EA07C09E13FC05F5FD0E470A5EC2"),
  (0x06DE, "#7:a9895ab37ab00eb7", "E88EC2C83C0CE13FDFFFF"),
  (0x06FE, "#2:5e7d07579be646e6", "E45017"),
  (0x0900, "#5:c5fec34b4af8bfc7", "B10EE2A82C0D203"),
  (0x0BFC, "#4:63f6070d1f2dd1dd", "C29EE0C69FDF"),
  (0x0CF5, "#11:8118026146bf6e4c", "B90<0CF5:4>EE8E6090FEE9E601FF"),
  (0x0E01, "#12:2e0369d3b07fdded", "10E11111A11F11F12410E12913413D14614D"),
  (0x0E11, "#13:dfa0b75f43fb45ad", "<0E16:8>115<0E1F:4>"),
  (0x0E1F, "#1:5df4ac6452f90d7b", "962"),
  (0x0E21, "#2:91d4d92b374b24d0", "97F950"),
  (0x0E24, "#4:7298155417a5ff10", "<0E29:4>"),
  (0x0E29, "#49:0342ba86bfe7c69a", "<0E31:10>131<0E3C:8>13A<0E45:20>14F<0638:7>1FF"),
  (0x1670, "#7:6e5c986dce5403c3", "<1084:7>"),
  (0x16B8, "#8:a95df7520197829e", "9F89AC9549AC9549AC9541F8"),
  (0x1742, "#5:4745a8eb0f853953", "97E97A97A96E92C"),
  (0x1780, "#8:c9f9b913cf499ccf", "91F92A93592A93592A93511F"),
  (0x17A8, "#32:cf4aa287bcd70173", "91F92092392392392392011F91F92092192392392192011F91F92092192792792192011F91F92092092392392092011F"),
  (0x17E0, "#32:c71547c27f95488c", "9F89049C49C49C49C49041F89F89049849C49C49849041F89F89049849E49E49849041F89F89049049C49C49049041F8"),
]
NOBABY_SHA256 = "1191087e01a54b473d252a8b81dadd15051fb6e2e69a30102db7b33b0f7b1675"
NOBABY = [
  (0x0417, "#1:1d8854d34e64094c", "B30"),                # lights off: sleep Z at 0x130 like lights on
  (0x02FC, "#4:63f6070d1f2dd1dd", "B46F44E4B0FC"),
  (0x062D, "#43:a34fd76355d32ad1", "B82E65E60E604B25EFB90E4E452<0640:9>4B25565EFB57E2F521D917A4B57DE06FED946505BBB84D2103FD926445BBB5AEC2B85EC8CA1"),
  (0x065A, "#77:f64ae92444eef6cf", "EC6A85B10A86B80EC9A82B81EC85405EFB844CCB044C0B2C4BE556B2053C5EFB854CCB2C4C0556B2053C5EFB84EC2B85F02780B83C214A60814ABB82C2F73FB83EC2E15AA4E4C4F5<06A6:9>299B41E4C4E54A609A4ABE424FCF5B4E5B29DA17A4<06C2:4>0FE883"),
  (0x06A8, "#61:b8d8bbcd5b7c7e51", "E078060AF<06CD:7>540B044BEB2C4BE5EFB84EC2C06E12B180C7E07E11FC04C7FD0F5EA07C09E13FC05F5FD0E470A5EC2B80E88EC2C83C0CE13<02FB:5><1024:12>FFF"),
  (0x06FE, "#2:5e7d07579be646e6", "E45017"),
  (0x0900, "#5:c5fec34b4af8bfc7", "B10EE2A82C0D203"),
  (0x0BFC, "#4:63f6070d1f2dd1dd", "C29EE0C69FDF"),
  (0x0CF5, "#11:8118026146bf6e4c", "B90<0CF5:4>EE8E6090FEE9E601FF"),
  (0x0E01, "#12:2e0369d3b07fdded", "10E11111A11F11F12410E12913413D14614D"),
  (0x0E11, "#13:dfa0b75f43fb45ad", "<0E16:8>115<0E1F:4>"),
  (0x0E1F, "#1:5df4ac6452f90d7b", "962"),
  (0x0E21, "#2:91d4d92b374b24d0", "97F950"),
  (0x0E24, "#4:7298155417a5ff10", "<0E29:4>"),
  (0x0E29, "#49:0342ba86bfe7c69a", "<0E31:10>131<0E3C:8>13A<0E45:20>14F<0638:7>1FF"),
  (0x16B8, "#8:a95df7520197829e", "9F89AC9549AC9549AC9541F8"),
  (0x1780, "#8:c9f9b913cf499ccf", "91F92A93592A93592A93511F"),
  (0x17A8, "#32:cf4aa287bcd70173", "91F92092392392392392011F91F92092192392392192011F91F92092192792792192011F91F92092092392392092011F"),
  (0x17E0, "#32:c71547c27f95488c", "9F89049C49C49C49C49041F89F89049849C49C49849041F89F89049849E49E49849041F89F89049049C49C49049041F8"),
]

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
def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    if len(args) != 2: sys.exit(__doc__)
    src, dst = args
    if src == dst: sys.exit('refusing to overwrite the input; give a different output file')
    data = open(src, 'rb').read()
    if len(data) != 12288: sys.exit(f'{src}: {len(data)} bytes, expected 12288 (P1 ROM)')
    sha = hashlib.sha256(data).hexdigest()
    patch, want = (NOBABY, NOBABY_SHA256) if '--nobaby' in flags else (BABY, BABY_SHA256)
    W = [data[2 * i] << 8 | data[2 * i + 1] for i in range(6144)]
    bad = [(a, None) for a, oh, nh in patch if not sealed_ok(W, a, oh)]
    if sha != ORIG_SHA256:
        print(f'note: input is not the stock P1J dump (sha256 {sha[:16]}...)')
    if bad and '--force' not in flags:
        print(f'{len(bad)} of the places this patch changes are not as expected, first at ' + ', '.join(f'0x{a:04X}' for a, _ in bad[:8]))
        sys.exit('not applied (this ROM is not P1J, or it already has edits in the game, overlay or glyph areas)')
    W0 = list(W)
    for a, oh, nh in patch:
        for i, n in enumerate(new_words(nh, W0)): W[a + i] = n
    out = bytes(b for w in W for b in (w >> 8, w & 0xFF))
    open(dst, 'wb').write(out)
    osha = hashlib.sha256(out).hexdigest()
    print(f'wrote {dst}  sha256 {osha}')
    if sha == ORIG_SHA256:
        print('verified: identical to the tested build' if osha == want else 'WARNING: output differs from the tested build')
if __name__ == '__main__': main()
