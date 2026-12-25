# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Tiny multi-chunk linker for E0C6200 programs (on top of asm6200.enc).
blocks: list of (chunk_name, program) ; chunks: {name: (org, last)}.  Blocks of one chunk are laid out in order.
Branches (JP/JPC/JPNC/JPZ/JPNZ/CALL) to a label or absolute address in another page get a PSET inserted automatically
(unless the previous line is already a PSET). A block must not fall through into a block of another chunk."""
import asm6200 as AS
BR = ('JP', 'JPC', 'JPNC', 'JPZ', 'JPNZ', 'CALL')

def link(chunks, blocks):
    lab_chunk = {}
    for ch, prog in blocks:
        for ln in prog:
            if ln[0] == 'label':
                assert ln[1] not in lab_chunk, 'duplicate label ' + ln[1]
                lab_chunk[ln[1]] = ch
    page = lambda ch: chunks[ch][0] >> 8
    per = {ch: [] for ch in chunks}
    for ch, prog in blocks:
        out = per[ch]
        for ln in prog:
            if ln[0] in BR:
                t = ln[1]
                tp = page(lab_chunk[t]) if isinstance(t, str) else (t >> 8 if t > 0xFF else None)
                prevpset = out and out[-1][0] == 'PSET'
                if tp is not None and tp != page(ch) and not prevpset:
                    out.append(('PSET', tp))
            out.append(ln)
    labels = {}; over = []
    for ch, lines in per.items():
        a = chunks[ch][0]
        for ln in lines:
            if ln[0] == 'label': labels[ln[1]] = a
            else: a += 1
        over.append(f'{ch}: {a - chunks[ch][0]} of {chunks[ch][1] - chunks[ch][0] + 1}' + (' OVER' if a - 1 > chunks[ch][1] else ''))
    assert not any('OVER' in o for o in over), '; '.join(over)
    words = {}; listing = []; used = {}
    from dis import dis
    for ch, lines in per.items():
        a = chunks[ch][0]; listing.append(f'; ---- chunk {ch} at {a:04X}')
        prev = None
        for ln in lines:
            if ln[0] == 'label': listing.append(f'{ln[1]}:'); continue
            w = AS.enc(ln[0], ln[1:], labels, a)
            if ln[0] in BR:
                t = ln[1]; tgt = labels[t] if isinstance(t, str) else t
                if tgt > 0xFF:
                    want = tgt >> 8
                    have = (prev[1] & 0x1F) if prev and prev[0] == 'PSET' else a >> 8
                    assert have & 0xF == want & 0xF, f'{ch} {a:04X}: {ln} target page {want:X}, have {have:X}'
            words[a] = w
            listing.append(f'  {a:04X} {w:03X}  {dis(w):22s} ; ' + ' '.join(str(x) for x in ln))
            prev = ln; a += 1
        used[ch] = a - chunks[ch][0]
    return words, labels, listing, used
