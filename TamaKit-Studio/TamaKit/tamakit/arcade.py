"""Build one game collection across local dumps. Run python -m tamakit.arcade --help."""

import argparse, hashlib, json
from pathlib import Path
from . import duo, scene, graphics, bases, compiler, minigame, mod, otherpets, rommap, vintage_slots as vs

DEFAULT = ("reels", "twenty")
FORMAT = "tamakit-arcade/1"


def program(value):
    if isinstance(value, dict):
        g = value
    else:
        if not isinstance(value, str) or not value.isidentifier():
            raise ValueError("Use a game ID or an embedded program")
        g = json.loads((Path(bases.REPO) / "games" / "pack" / (value + ".json")).read_text())
    issues = minigame.check(g)
    if issues:
        raise ValueError(str(issues))
    return g


def project(base, games=DEFAULT, stock=True):
    """P1/P2 adapter. Keep all selected source programs in the mod."""
    gs = [program(v) for v in games]
    ids = [g["name"] for g in gs]
    limit = 5
    if not gs or len(set(ids)) != len(ids) or len(gs) + int(stock) > limit:
        raise ValueError(f"Choose distinct games for up to {limit} menu entries")
    menu = dict(
        games=(["stock"] if stock else []) + ["MG_" + v for v in ids],
        names=(["GAME"] if stock else []) + [g.get("title", g["name"].upper()) for g in gs],
    )
    modules = [
        dict(use=v) for v in ("no_lcd_test", "overlay_repack", "bank1_tables", "overlays_bank1", "helpers")
    ]
    modules.append(dict(use="game_menu", params=menu))
    modules.extend(dict(use="minigame", params=dict(program=g)) for g in gs)
    return dict(
        format=compiler.FORMAT, name="Arcade", target="emulator16", inputs=dict(base=base), modules=modules
    )


def selection(key, mode):
    if mode == "auto":
        return "menu" if key in vs.MENUS else "power"
    if mode == "menu" and key not in vs.MENUS:
        raise ValueError("This ROM has no in-care arcade")
    if mode == "replace" and key not in ("mothra", "umino", "angel", "morino"):
        raise ValueError("No replacement adapter")
    if mode not in ("menu", "replace", "power"):
        raise ValueError("Unknown mode")
    return mode


def native(raw, mode="auto"):
    key = otherpets.identify(raw)["id"].lower()
    if isinstance(mode, dict):
        preserve = mode
    else:
        mode = selection(key, mode)
        preserve = {"menu": "menu", "power": True, "replace": False}[mode]
    w, changes = vs.patch(raw, preserve=preserve)
    package = dict(
        format=FORMAT,
        sha256=hashlib.sha256(raw).hexdigest(),
        install=(
            mode
            if isinstance(mode, dict)
            or mode == "menu"
            or (mode != "replace" and key in ("mothra", "umino", "angel", "morino"))
            else True
        ),
    )
    ranges = rommap.vintage(bases.words(raw), w, key, preserve)
    return otherpets.to_bytes(w), package, ranges


