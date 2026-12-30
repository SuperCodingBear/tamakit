"""Digital Monster labels, settings, sound and secrets."""

from . import bases


def kind(pm):
    key = getattr(pm, "KEY", "")
    if key.startswith("digimon"):
        return "digimon"
    return None


def _sound_cfg(pm, path):
    from . import digimon

    k = kind(pm)
    if k == "digimon":
        return ("nib", digimon.sound_cfg(path))
    return (None, None)


def survey(pm, path):
    """dict(text=dict(words=[names], english={...}, sizes={name: text}) or None, sound=[jingles] or None)"""
    from . import petsound as PS, pictext as PX, digimon

    W = bases.words(open(path, "rb").read())
    k = kind(pm)
    out = dict(text=None, sound=None)
    if k == "digimon" and digimon.words(pm.version):
        ws = digimon.words(pm.version)
        out["text"] = dict(
            words=[w["name"] for w in ws],
            english=digimon.english(pm.version),
            sizes={w["name"]: f"{len(w['cols'])} columns" for w in ws},
        )
        if any(("pair" in p for p in digimon.PREP.get(pm.version.split(" (")[0], {}).values())):
            out["text"]["note"] = (
                "The two lights words share their columns in this version: type one and the other takes the English word if left empty."
            )
    eng, cfg = _sound_cfg(pm, path)
    if eng == "nib":
        out["sound"] = [dict(j, at=j["at"]) for j in PS.nib_survey(W, cfg)]
    out["settings"] = settings_survey(pm, W)
    out["secret"] = secret_survey(pm, W)
    return out


def secret_survey(pm, W):
    """dict(current, chars) where a clock secret fits, else None"""
    from . import mdsecret

    k = kind(pm)
    if k in ("digimon",) and mdsecret.available(W):
        return dict(current=mdsecret.secret(W), chars=list(range(1, 16)))
    return None


def secret_write(pm, W, sec):
    from . import mdsecret

    k = kind(pm)
    try:
        if k in ("digimon",):
            return mdsecret.write(W, sec["becomes"], sec["hour"], sec["instead"])
    except mdsecret.SecretError as e:
        raise ExtrasError(str(e))
    except Exception as e:
        raise
    raise ExtrasError("no clock secret fits this pet")


def secret_cpu(pm, W, becomes, hour):
    """what the built store makes of character `becomes` with the clock at `hour`, on the kit's CPU"""
    from .cpu6200 import Cpu

    k = kind(pm)
    c = Cpu(W)
    sent = 0x0FFE
    c.m[0xEF] = sent >> 8
    c.m[0xEE] = sent >> 4 & 0xF
    c.m[0xED] = sent & 0xF
    c.sp = 0xED
    c.a = becomes
    c.m[0x01E] = hour % 12 or 12
    c.m[0x01F] = 1 if hour >= 12 else 0
    c.pc, c.np, stop, cell = (0x0D18, 0x0D, None, 0x00B)
    for _ in range(80):
        if stop is not None and c.pc == stop:
            break
        if stop is None and c.pc >> 8 == 0x0C and (c.pc < 0x1000):
            break
        c.step()
    return c.m[cell]


def _names(pm, chars):
    nm = getattr(pm, "NAMES", {}) or {}
    return ", ".join(nm.get(c) or f"character {c}" for c in chars)


def settings_survey(pm, W):
    """dict(fields=[{key, label, kind 'number' | 'time' | 'choice', min, max, options}], rows=[{key, label, values}],
    about) or None"""
    from . import evotime

    k = kind(pm)
    if k in ("digimon",):
        opts = [[n, f"{16 * n + 8}-{16 * n + 15} hours"] for n in range(16)]
        rows = [
            dict(key=str(g["word"]), label=_names(pm, g["chars"]), values=dict(n=g["n"]))
            for g in evotime.groups(W, range(1, 16))
        ]
        return dict(
            fields=[dict(key="n", label="evolves after", kind="choice", options=opts)],
            rows=rows,
            about="The time from arriving to the next evolution. The game adds a few varying hours and minutes; characters on one row share one setting.",
        )
    return None


def settings_write(pm, W, edits):
    from . import evotime

    k = kind(pm)
    try:
        if k in ("digimon",):
            return evotime.write(W, {int(r): v["n"] for r, v in edits.items()}, getattr(pm, "NAMES", {}))
    except evotime.EvoTimeError as e:
        raise ExtrasError(str(e))
    except Exception as e:
        raise
    raise ExtrasError("settings are not mapped for this pet yet")


def settings_checks(pm, out_path, edits, orig_path=None):
    """[(ok, note)]: each edited setting read back from the built ROM through the game's own code (the loader or the
    evolve-time path, run on the kit's CPU), and where the game shows it early, in the emulator"""
    from . import emu
    import tempfile, os

    W = bases.words(open(out_path, "rb").read())
    sv = settings_survey(pm, W)
    res = []
    tmp = None
    if orig_path:
        Wo, _ = settings_write(pm, bases.words(open(orig_path, "rb").read()), edits)
        tmp = tempfile.mktemp(suffix=".bin")
        open(tmp, "wb").write(bytes((b for w in Wo for b in (w >> 8, w & 0xFF))))
    rows = {r["key"]: r for r in sv["rows"]}
    for r, v in edits.items():
        got = rows.get(str(r), {}).get("values", {})
        bad = [
            f
            for f, x in v.items()
            if str(got.get(f)) != str(x) and (not (isinstance(got.get(f), int) and got.get(f) == int(x)))
        ]
        res.append(
            (
                not bad,
                f"settings, {rows.get(str(r), {}).get('label', r)}: "
                + (
                    "read back as set through the game's own code."
                    if not bad
                    else f"{', '.join(bad)} did not read back."
                ),
            )
        )
    k = kind(pm)
    if k in ("digimon",):
        from . import evotime

        g = next((g for g in evotime.groups(W, [2]) if 2 in g["chars"]), None)
        if g and str(g["word"]) in {str(r) for r in edits}:
            R = emu.run(tmp or out_path, 4700, [])["ram"][4600]
            hi = int(R[0x04F], 16)
            nm = _names(pm, [2])
            res.append(
                (
                    hi == g["n"] and R[0x00B] == "2",
                    f"settings: {nm} arrives and the game stores {16 * hi + 8}-{16 * hi + 15} hours to evolve (emulator).",
                )
            )
    if tmp:
        os.remove(tmp)
    return res


class ExtrasError(Exception):
    pass


def check_text(pm, W, texts):
    """raises ExtrasError when a typed word does not fit"""
    build(pm, W, texts=texts)


def build(pm, W, texts=None, sound=None, path=None, settings=None, secret=None):
    """-> (words, log): typed words, jingle edits, settings and a clock secret written in place"""
    from . import petsound as PS, pictext as PX, digimon

    k = kind(pm)
    W2 = list(W)
    log = []
    if settings:
        W2, lg = settings_write(pm, W2, settings)
        log += lg
    if secret:
        W2, lg = secret_write(pm, W2, secret)
        log += lg
    try:
        if texts:
            texts = {n: t for n, t in texts.items() if t}
            if k == "digimon" and digimon.words(pm.version):
                ws = digimon.words(pm.version)
                bad = [n for n in texts if n not in {w["name"] for w in ws}]
                if bad:
                    raise ExtrasError(f"{bad[0]}: not one of this version's mapped words")
                texts = digimon.complete(pm.version, texts)
                W2, lg = digimon.prepare(pm.version, W2, texts)
                log += lg
                W2, lg = PX.write(W2, ws, PX.translate(W2, ws, texts))
                log += lg
            else:
                raise ExtrasError("typed words are not mapped for this pet yet")
        if sound:
            eng, cfg = _sound_cfg(pm, path)
            ed = {int(a, 16) if isinstance(a, str) else int(a): v for a, v in sound.items()}
            if eng == "nib":
                W2, lg = PS.nib_write(W2, cfg, ed)
                log += lg
            else:
                raise ExtrasError("sound is not mapped for this pet yet")
    except (PX.PicTextError, PS.PetSoundError) as e:
        raise ExtrasError(str(e))
    return (W2, log)


def checks(pm, orig_path, out_path, texts=None, sound=None, settings=None, secret=None):
    """[(ok, note)] after a build: each typed word seen on screen in the emulator, each edited jingle played, each
    setting read back"""
    from . import petsound as PS, pictext as PX, digimon

    k = kind(pm)
    res = settings_checks(pm, out_path, settings, orig_path) if settings else []
    if secret:
        Wb = bases.words(open(out_path, "rb").read())
        c, h, x = (int(secret["becomes"]), int(secret["hour"]), int(secret["instead"]))
        at, other = (secret_cpu(pm, Wb, c, h), secret_cpu(pm, Wb, c, (h + 1) % 24))
        nm = lambda n: (getattr(pm, "NAMES", {}) or {}).get(n) or f"character {n}"
        ok = at == x and other == c
        res.append(
            (
                ok,
                f"clock secret: {nm(c)} at {h}:00 becomes {nm(at)}, at {(h + 1) % 24}:00 {nm(other)} (the built store run on the kit CPU).",
            )
        )
    W = bases.words(open(out_path, "rb").read())
    if texts:
        names = [n for n, t in texts.items() if t]
        if k == "digimon":
            seen = PX.check(
                W,
                digimon.words(pm.version),
                digimon.tour_frames(out_path),
                list(digimon.complete(pm.version, dict.fromkeys(names, "x"))),
            )
        else:
            raise ExtrasError("Missing text layout")
        for n, s in seen.items():
            res.append(
                (
                    s,
                    f'text "{n}": '
                    + (
                        "drawn on screen as typed (checked in the emulator, menu tour)."
                        if s
                        else "not seen on screen as typed in the menu tour."
                    ),
                )
            )
    if sound:
        eng, cfg = _sound_cfg(pm, orig_path)
        ats = sorted((int(a, 16) if isinstance(a, str) else int(a) for a in sound))
        r = PS.nib_check(out_path, cfg, ats) if eng == "nib" else PS.check(out_path, cfg, ats)
        for at, (ok, got, want) in r.items():
            nm = (
                cfg["jingles"][at][0]
                if "jingles" in cfg
                else cfg.get("names", {}).get(at, f"jingle {at}")
                if "count" in cfg
                else cfg.get("names", {}).get(at, f"jingle {at:04X}")
            )
            res.append(
                (
                    ok,
                    f'sound "{nm}": '
                    + (
                        f"plays {want} (checked in the emulator)."
                        if ok
                        else f"the emulator played {got}, expected {want}."
                    ),
                )
            )
    return res
