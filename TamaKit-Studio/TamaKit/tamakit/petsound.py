"""Jingles of other pets whose sequencer reads the P1's entry format from another page, edited in place
(docs/SOUND.md for the format).

An entry is "LBPX dd ; RETD tt" (dd + 1 ticks, tone tt: bits 0-2 the pitch, bit 3 a rest) or "LBPX dd ; LBPX tt ;
RETD pp" (the same, then go on at pp). A pet's map gives the page, the silence entry and the jingles' start offsets.
In place means the same entries: a jingle keeps its number of notes; each note's pitch (or a rest) and length (1-256
ticks) can change. Entries two jingles share change for both (refused when the two edits disagree).
Nothing here comes from a ROM: the notes are read from the user's dump."""

from . import sound as S


class PetSoundError(Exception):
    pass


def entries(W, cfg, start):
    """[(address of the length word, address of the tone word)] in the order the sequencer plays them from start
    (one round of a loop)"""
    ptr, out, seen = start, [], set()
    while ptr != cfg["silence"] and ptr not in seen and len(out) < 200:
        seen.add(ptr)
        a = cfg["page"] << 8 | ptr
        ws = []
        while True:
            w = W[a + len(ws)]
            ws.append(w)
            if w & 0xF00 == 0x100:
                break
            if w & 0xF00 != 0x900 or len(ws) > 3:
                raise PetSoundError(f"0x{a:04X}: not a sound entry")
        out.append((a, a + 1))
        ptr = (ptr + 2) & 0xFF if len(ws) == 2 else ws[2] & 0xFF
    return out


def notes(W, cfg, start):
    return [(None if W[t] & 8 else W[t] & 7, (W[d] & 0xFF) + 1) for d, t in entries(W, cfg, start)]


def survey(W, cfg):
    """[dict(at, name, heard, notes, count)] for the pet's jingles"""
    out = []
    for at, (name, heard) in sorted(cfg["jingles"].items()):
        ns = notes(W, cfg, at)
        out.append(dict(at=at, name=name, heard=heard, notes=S.text(ns), count=len(ns)))
    return out


def write(W, cfg, edits):
    """edits {start offset: 'C7:4 -:2 ...'} -> (words, log); each jingle keeps its number of notes"""
    W2 = list(W)
    log = []
    want = {}
    for at, txt in edits.items():
        at = int(at)
        if at not in cfg["jingles"]:
            raise PetSoundError(f"no jingle at {at:02X}")
        name = cfg["jingles"][at][0]
        import re

        if any(int(n) > 256 for n in re.findall(r":(\d+)", txt)):
            raise PetSoundError(f"{name}: a note is at most 256 ticks in place")
        try:
            ns = S.parse(txt)
        except S.SoundError as e:
            raise PetSoundError(f"{name}: {e}")
        es = entries(W, cfg, at)
        if len(ns) != len(es):
            raise PetSoundError(f"{name}: it has {len(es)} notes in place; this has {len(ns)}")
        for (d, t), (p, n) in zip(es, ns):
            if n > 256:
                raise PetSoundError(f"{name}: a note is at most 256 ticks")
            v = ((W[d] & 0xF00) | (n - 1), (W[t] & 0xFF0) | (8 if p is None else p))
            if want.get(d, v) != v:
                raise PetSoundError(f"{name}: a note it shares with another jingle is edited two ways")
            want[d] = v
    for d, (dw, tw) in sorted(want.items()):
        for a, w in ((d, dw), (d + 1, tw)):
            if W2[a] != w:
                log.append(f"word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  sound")
                W2[a] = w
    return W2, log


def play_pokes(cfg, at, t):
    """pokes that make the sequencer start the jingle at `at` once, at second t (as the pet's play routine would)"""
    return [f"{t}:{a:03X}={v:X}" for a, v in cfg["play"](at)]


def heard(rom, cfg, at, t=None, boot=None):
    """[(pitch or None, ticks)] the emulator's buzzer plays for the jingle, started by pokes"""
    from . import emu

    t = t or cfg["test_t"]
    secs = (
        t
        + 2
        + sum(
            n
            for _, n in notes(
                __import__("tamakit.bases", fromlist=["words"]).words(open(rom, "rb").read()), cfg, at
            )
        )
        * S.TICK
    )
    r = emu.run(
        rom,
        int(secs) + 2,
        [],
        pokes=play_pokes(cfg, at, t),
        sound=True,
        boot=boot if boot is not None else cfg.get("boot"),
    )
    return S.heard(r["sound"], t, secs + 1)


def check(rom, cfg, ats=None, boot=None):
    """{start offset: (ok, heard, expected)}: each jingle as the emulator plays it against its notes in the ROM
    (neighbouring notes of one pitch merged: the buzzer cannot tell them apart)"""
    from . import bases

    W = bases.words(open(rom, "rb").read())
    out = {}
    for at in ats if ats is not None else sorted(cfg["jingles"]):
        want = S.merge(notes(W, cfg, at))
        while want and want[0][0] is None:
            want.pop(0)
        while want and want[-1][0] is None:
            want.pop()
        got = S.merge(heard(rom, cfg, at, boot=boot))
        # a looping jingle (played in the game with a repeat count) goes round until stopped here: its first round counts
        ok = len(got) >= len(want) and all(
            g[0] == w[0] and (abs(g[1] - w[1]) <= 1 or (k == len(want) - 1 and g[1] >= w[1]))
            for k, (g, w) in enumerate(zip(got, want))
        )
        out[at] = (ok, S.text(got), S.text(want))
    return out


# ---------------------------------------------------------------------------------------------------- nibble jingles

# nibble per note with immediates (LBPX: two notes, low nibble first; RETD likewise; LDPX MX,#n: one), sometimes through
# a shared run it calls, then jumps to the player. A note nibble: bits 0-2 the buzzer pitch (1-7 = G#7 ... D6, the P1's
# numbers; 0 = a rest), bit 3 long. The kit runs each routine on its CPU interpreter to see which word writes which
# note, and edits those immediates in place: a jingle keeps its number of notes; each note takes a pitch (C8 is not
# available: 0 is the rest) and is short or long.

# The Digital Monster's format (cfg fmt 'onbit'): bit 3 sounds pitch n & 7 (0 = C8 here), a nibble without it is a
# rest; every note lasts the jingle's tempo, a timer value the code after the end call sets (0x00AC: A, B), which the
# trace follows to read.


def nib_tempo(W, cfg, entry):
    """the ticks a note of this jingle lasts ('onbit' engines)"""
    return nib_trace(W, cfg, entry, tempo=True)


def nib_trace(W, cfg, entry, tempo=False):
    """[(word address, nibble 0 / 1)] in the order the routine at entry writes its notes"""
    from .cpu6200 import Cpu, CpuError

    c = Cpu(W)
    c.sp = 0xE0
    sent = 0x0FFE | (entry & 0x1000)
    c.m[(c.sp - 1) & 0xFF] = sent >> 8 & 0xF
    c.m[(c.sp - 2) & 0xFF] = sent >> 4 & 0xF
    c.m[(c.sp - 3) & 0xFF] = sent & 0xF
    c.sp = (c.sp - 3) & 0xFF
    c.pc = entry
    c.np = entry >> 8 & 0x1F
    out = []
    done = False
    for _ in range(20000):
        if c.pc in cfg["play_at"] and not done:
            if not tempo:
                return out
            done = True
        if tempo and done and c.pc == cfg["tempo_at"]:
            v = c.a | c.b << 4
            if v not in cfg["tempo_ticks"]:
                raise PetSoundError(f"jingle {entry:04X}: tempo value {v:02X} is not one the map knows")
            return cfg["tempo_ticks"][v]
        if done:
            c.step()
            continue
        pc = c.pc
        w = W[pc]
        x = c.x
        try:
            c.step()
        except CpuError as e:
            raise PetSoundError(f"jingle {entry:04X}: {e}")
        lo, hi = cfg["buffer"]
        if w >> 8 in (9, 1):
            out += [
                (pc, k) for k in (0, 1) if lo <= ((x & 0xF00) | ((x + k) & 0xFF)) < hi
            ]  # notes land in the buffer only
        elif w & 0xFF0 == 0xE60 and lo <= x < hi:
            out.append((pc, 0))
        if c.pc == sent:
            break
    raise PetSoundError(f"jingle {entry:04X} does not reach the player")


def nib_notes(W, cfg, entry):
    """the notes the routine writes: [(pitch or None, ticks)]"""
    out = []
    if cfg.get("fmt") == "onbit":
        t = nib_tempo(W, cfg, entry)
        for a, k in nib_trace(W, cfg, entry):
            v = W[a] >> 4 * k & 0xF
            out.append((v & 7 if v & 8 else None, t))
        return out
    for a, k in nib_trace(W, cfg, entry):
        v = W[a] >> 4 * k & 0xF
        out.append((None if v & 7 == 0 else v & 7, cfg["long"] if v & 8 else cfg["short"]))
    return out


def nib_survey(W, cfg):
    out = []
    for at, (name, where) in sorted(cfg["jingles"].items()):
        ns = nib_notes(W, cfg, at)
        out.append(dict(at=at, name=name, heard=where, notes=S.text(ns), count=len(ns)))
    return out


def nib_write(W, cfg, edits):
    """edits {entry: 'D7:15 G#7:2 -:2 ...'} (lengths: the short or the long one only) -> (words, log)"""
    W2 = list(W)
    log = []
    want = {}
    for at, txt in edits.items():
        at = int(at)
        if at not in cfg["jingles"]:
            raise PetSoundError(f"no jingle at {at:04X}")
        name = cfg["jingles"][at][0]
        onbit = cfg.get("fmt") == "onbit"
        if onbit:  # every note lasts the jingle's tempo: a length may be left out
            t = nib_tempo(W, cfg, at)
            txt = " ".join(x if ":" in x else f"{x}:{t}" for x in txt.replace(",", " ").replace("|", " ").split())
        try:
            ns = S.parse(txt)
        except S.SoundError as e:
            raise PetSoundError(f"{name}: {e}")
        tr = nib_trace(W, cfg, at)
        if len(ns) != len(tr):
            raise PetSoundError(f"{name}: it has {len(tr)} notes in place; this has {len(ns)}")
        for (a, k), (p, n) in zip(tr, ns):
            if onbit:
                if n != t:
                    raise PetSoundError(f"{name}: every note of this jingle lasts {t} ticks (its tempo)")
                v = 0 if p is None else 8 | p
                if want.get((a, k), v) != v:
                    raise PetSoundError(
                        f"{name}: a note written by a shared or repeated word (0x{a:04X}) is edited two ways"
                    )
                want[(a, k)] = v
                continue
            if p == 0:
                raise PetSoundError(f"{name}: C8 is not available here (pitch 0 is the rest)")
            if n not in (cfg["short"], cfg["long"]):
                raise PetSoundError(f"{name}: a note is short ({cfg['short']} ticks) or long ({cfg['long']})")
            v = (0 if p is None else p) | (8 if n == cfg["long"] else 0)
            key = (a, k)
            if want.get(key, v) != v:
                raise PetSoundError(
                    f"{name}: a note written by a shared or repeated word (0x{a:04X}) is edited two ways"
                )
            want[key] = v
    for (a, k), v in sorted(want.items()):
        w = (W2[a] & ~(0xF << 4 * k)) | v << 4 * k
        if W2[a] != w:
            log.append(f"word {a:04X} byte {2 * a:04X}: {W2[a]:03X} -> {w:03X}  sound")
            W2[a] = w
    return W2, log


def nib_heard(rom, cfg, at, boot=None):
    """the jingle at `at` as the emulator plays it: a copy whose hook entry (a jingle the game plays by itself at
    cfg['test_t']) jumps to it; no key press, so no menu or timeout gets in the way"""
    from . import emu, bases
    import tempfile, os

    W = bases.words(open(rom, "rb").read())
    hook = cfg["hook"]
    if at != hook:
        if at >> 8 == hook >> 8:
            W[hook] = at & 0xFF  # JP within the page
        else:
            W[hook] = 0xE40 | (at >> 8 & 0x1F)
            W[hook + 1] = at & 0xFF  # PSET ; JP
    for a in cfg.get("mute", ()):
        W[a] = 0xFFB  # NOP5: the game's own repeats of the hook
    f = tempfile.mktemp(suffix=".bin")
    open(f, "wb").write(bytes(b for w in W for b in (w >> 8, w & 0xFF)))
    t = cfg["test_t"]
    secs = t + cfg["window"]
    try:
        r = emu.run(f, int(secs) + 2, [], sound=True, boot=boot if boot is not None else cfg.get("boot"))
        return S.heard(r["sound"], t - 0.2, secs)
    finally:
        os.remove(f)


def nib_check(rom, cfg, ats=None):
    from . import bases

    W = bases.words(open(rom, "rb").read())
    out = {}
    for at in ats if ats is not None else sorted(cfg["jingles"]):
        ns, left, cut = (
            [],
            (cfg["window"] - 0.5) / S.TICK,
            False,
        )  # the part that fits the window before the game's next sound
        for p, n in nib_notes(W, cfg, at):
            if n > left:
                cut = True
                break
            ns.append((p, n))
            left -= n
        want = S.merge(ns)
        while want and want[0][0] is None:
            want.pop(0)
        while want and want[-1][0] is None:
            want.pop()
        got = S.merge(nib_heard(rom, cfg, at))
        # every note heard as written; a jingle that repeats (its end flag) goes round again after it, which is fine
        ok = len(got) >= len(want) and all(
            g[0] == w[0] and (abs(g[1] - w[1]) <= max(1, w[1] // 8) or (k == len(want) - 1 and g[1] >= w[1]))
            for k, (g, w) in enumerate(zip(got, want))
        )
        out[at] = (ok, S.text(got), S.text(want))
    return out
