"""ROM-native access to the picture arcades during ordinary care."""

from . import emu, graphics, morino, tamaotch, power_arcade, twin_arcade, picture_arcade

MODELS = {"angel", "morino", "tamaotch", *power_arcade.DIGI}


def assemble(model, rules=None):
    if model in power_arcade.DIGI:
        return twin_arcade.digital(model, power_arcade.DIGI[model], menu=True, rules=rules)
    if model == "tamaotch":
        return picture_arcade.assemble(model, menu=True, rules=rules)
    return twin_arcade.assemble(model, menu=True, rules=rules)


def route(model):
    """Hatch normally and open SLOTS through the original icon handler."""
    if model in power_arcade.DIGI:
        return None, 360, "LLLR", 6, 8
    if model == "tamaotch":
        return tamaotch.BOOT, 300, "LLLLLLM-L-L-L", 13, 10
    if model == "angel":
        return None, 424, "LLLM", 8, 12
    if model == "morino":
        return morino.BOOT, 262, "LLLLM", 8, 12
    raise ValueError("Unknown arcade")


def buttons(model, offset=0):
    seq = route(model)[2]
    return [
        f"{offset+1+i*.8:.2f}:{c}" + (":3" if c == "M" and model in ("angel", "morino") else "")
        for i, c in enumerate(seq)
        if c != "-"
    ]


def check(path, model, goal=21):
    boot, t, _, delay, r = route(model)
    # One continuous run through both games, followed by C and ordinary care.
    actions = buttons(model, t)
    seq = "MMML" + "M" * max(16, goal) + "R"
    actions += [f"{t+delay+i*1.2:.2f}:{c}:0.45" for i, c in enumerate(seq)]
    ram = emu.run(path, t + delay + int(len(seq) * 1.2) + 12, actions, boot=boot, shotstep=8192)["ram"]
    modes = [x[r + 3] for x in ram[4 * t :]]
    draw = 8 if r == 12 else r + 4
    return (
        all(f"{i:X}" in modes for i in range(r, r + 4))
        and f"{draw:X}" in modes
        and any(x[r + 3] == f"{draw+1:X}" and graphics.terminal(x[r : r + 2], goal) for x in ram[4 * t :])
        and (r != 8 or ram[-1][8:12] == ram[4 * t][8:12])
    )
