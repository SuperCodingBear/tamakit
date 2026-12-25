# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Tiny multi-chunk linker for E0C6200 programs (on top of asm6200.enc).
blocks: list of (chunk_name, program) ; chunks: {name: (org, last)}.  Blocks of one chunk are laid out in order.
Branches (JP/JPC/JPNC/JPZ/JPNZ/CALL) to a label or absolute address in another page get a PSET inserted automatically
(unless the previous line is already a PSET). A block must not fall through into a block of another chunk.

Shared far stubs: when a block branches to the same target on another page 3 or more times and the block ends with a
jump or a return (nothing falls through its end), those branches go to one stub at the block's end instead,
`stub: PSET page; JP target`: 2 words instead of one PSET per branch. A CALL through the stub still returns to the
word after it (the stub only jumps). far_plan() decides it the same way for the allocator and here."""
from . import isa as AS
class LinkError(Exception): pass
BR = ('JP', 'JPC', 'JPNC', 'JPZ', 'JPNZ', 'CALL')
TERM = ('JP', 'RET', 'RETS', 'RETD', 'JPBA', 'JPFAR')
STUB_MIN = 3


def ends_closed(prog):
    """nothing runs past the block's last word: it is a jump or a return"""
    last = next((ln for ln in reversed(prog) if ln[0] != 'label'), None)
    if last is None: return False
    if last[0] == 'WORD':
        try: return AS.decode(last[1])[0] in TERM
        except Exception: return False
    return last[0] in TERM


def far_plan(prog, page, page_of):
    """(extra words, targets that get a shared stub) for prog on `page`. page_of(target) gives a target's page
    (-1 = not known: counted as another page). Branches right after an explicit PSET are the module's own."""
    own = {ln[1] for ln in prog if ln[0] == 'label'}; count = {}; prev = None
    for ln in prog:
        if ln[0] in BR and not (prev and prev[0] == 'PSET'):
            t = ln[1]
            if not (isinstance(t, str) and t in own):
                tp = page_of(t)
                if tp is not None and tp != page: count[t] = count.get(t, 0) + 1
        if ln[0] != 'label': prev = ln
    closed = ends_closed(prog); stubs = {t for t, k in count.items() if closed and k >= STUB_MIN}
    return sum(2 if t in stubs else k for t, k in count.items()), stubs

def link(chunks, blocks, stubs_for=None):
    """stubs_for: chunk names whose blocks may get shared far stubs (None = all); locked and fixed-address chunks keep
    one PSET per branch so their layout never changes"""
    lab_chunk = {}
    for ch, prog in blocks:
        for ln in prog:
            if ln[0] == 'label':
                if ln[1] in lab_chunk: raise LinkError('duplicate label ' + ln[1])
                lab_chunk[ln[1]] = ch
    page = lambda ch: chunks[ch][0] >> 8
    per = {ch: [] for ch in chunks}
    def tpage(t):
        if isinstance(t, str):
            if t not in lab_chunk: raise LinkError(f'unknown label {t!r}')
            return page(lab_chunk[t])
        return t >> 8 if t > 0xFF else None
    for bi, (ch, prog) in enumerate(blocks):
        out = per[ch]
        try: _, stubs = far_plan(prog, page(ch), tpage)
        except LinkError as e: raise LinkError(f'chunk {ch}: {e}') from None
        if stubs_for is not None and ch not in stubs_for: stubs = set()
        name = {t: f'~stub{bi}~{t}' for t in stubs}
        own = {ln[1] for ln in prog if ln[0] == 'label'}
        for ln in prog:
            if ln[0] in BR:
                t = ln[1]
                if isinstance(t, str) and t not in lab_chunk: raise LinkError(f'chunk {ch}: unknown label {t!r} in {ln}')
                tp = tpage(t)
                prevpset = out and out[-1][0] == 'PSET'
                if t in name and not prevpset and not (isinstance(t, str) and t in own):
                    out.append((ln[0], name[t]) + tuple(ln[2:])); continue
                if tp is not None and tp != page(ch) and not prevpset:
                    out.append(('PSET', tp))
            out.append(ln)
        for t, nm in name.items():                     # the shared stubs, after the block's last word
            out += [('label', nm), ('PSET', tpage(t)), ('JP', t)]
        for t, nm in name.items(): lab_chunk[nm] = ch
    labels = {}; over = []
    for ch, lines in per.items():
        a = chunks[ch][0]
        for ln in lines:
            if ln[0] == 'label': labels[ln[1]] = a
            else: a += 1
        over.append(f'{ch}: {a - chunks[ch][0]} of {chunks[ch][1] - chunks[ch][0] + 1}' + (' OVER' if a - 1 > chunks[ch][1] else ''))
    if any('OVER' in o for o in over): raise LinkError('chunk too small: ' + '; '.join(o for o in over if 'OVER' in o))
    words = {}; listing = []; used = {}
    dis = lambda w: AS.fmt(AS.decode(w))
    for ch, lines in per.items():
        a = chunks[ch][0]; listing.append(f'; ---- chunk {ch} at {a:04X}')
        prev = None
        for ln in lines:
            if ln[0] == 'label': listing.append(f'{ln[1]}:'); continue
            try: w = AS.enc(ln[0], ln[1:], labels, a)
            except KeyError as e: raise LinkError(f'{ch} {a:04X}: unknown label {e} in {ln}') from None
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
