"""Compact vintage arcade builds, restricted to known original images."""

import hashlib
from . import bases, isa, otherpets, vintage_games

from . import duo, graphics, care_arcade

from . import policy

DIGITAL_SHA = {key.lower(): sha for sha, key in policy.DIGITAL.items()}
MENUS = dict.fromkeys(DIGITAL_SHA, care_arcade)
SHA = {}


def assemble(model, preserve=False, *, relocate=False, original_words=None):
    from . import scene

    if preserve == duo.source() or scene.is_scene(preserve):
        return scene.assemble(model, preserve, relocate=relocate)
    if graphics.is_graphic(preserve):
        rules = graphics.lower(preserve)
        if model not in MENUS:
            raise ValueError("Unsupported graphical target")
        return care_arcade.assemble(model, rules) if model in care_arcade.MODELS else MENUS[model].assemble(rules)
    if isinstance(preserve, dict):
        from . import digit_game

        return digit_game.assemble(model, preserve)
    if preserve == "menu":
        if model not in MENUS:
            raise ValueError("No in-care menu for this model.")
        return care_arcade.assemble(model)
    from . import power_arcade

    return power_arcade.assemble(model)


def patch(original, edited=None, *, preserve=False, relocate=False):
    model = next((k for k, h in (SHA | DIGITAL_SHA).items() if h == hashlib.sha256(original).hexdigest()), None)
    if not model:
        raise ValueError("The arcade needs a supported source ROM with an exact SHA-256 match.")
    words = bases.words(original)
    out = list(words if edited is None else edited)
    if relocate:
        from .relocate import validate_helpers

        validate_helpers(model, words, out)
    blocks, _ = assemble(model, preserve, relocate=relocate, original_words=words)
    label = (
        "Graphical arcade"
        if graphics.is_graphic(preserve)
        else "Custom LCD game"
        if isinstance(preserve, dict)
        else "SLOTS"
    )
    log = []
    for a, block in blocks.items():
        if out[a : a + len(block)] != words[a : a + len(block)]:
            raise ValueError("Another edit uses the arcade space. Remove it before adding a game.")
        for i, v in enumerate(block, a):
            if out[i] != v:
                log.append(f"word {i:04X} byte {2 * i:04X}: {out[i]:03X} -> {v:03X}  {label}")
                out[i] = v
    return out, log


def check(path, model, *, preserve=False):
    from . import scene

    if preserve == duo.source():
        return duo.check(path, model)
    if scene.is_scene(preserve):
        return scene.check(path, model, preserve)
    if graphics.is_graphic(preserve):
        rules = graphics.lower(preserve)
        if model in care_arcade.MODELS:
            return care_arcade.check(path, model, rules.goal)
        return model in MENUS and MENUS[model].check(path, rules.goal)
    if isinstance(preserve, dict):
        from . import digit_game

        return digit_game.check(path, model, preserve)
    if preserve == "menu":
        if model in care_arcade.MODELS:
            return care_arcade.check(path, model)
        raise ValueError("Unsupported arcade")
    from . import power_arcade

    return power_arcade.check(path)
