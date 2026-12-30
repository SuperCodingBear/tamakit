"""Raise all four custom adults on the Studio two-egg presets with button input.

Each egg shares a single life up to the late teen care choice. The forks
copy the entire emulator state. No timers or counters are written.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import tempfile

from tamakit import emu, studio_lab
from tools.care_paths import digest
from tools.nursery import plan

FORK = 270750
NIGHT = 295950
DECISION = 349950


def choose(k, t, row, target):
    """The caregiver samples at five-minute intervals. Skip discipline after ID 2."""
    mistakes = int(row[66], 16)
    skip = set()
    if t >= 4350:
        skip.add("discipline")
        if mistakes < 3:
            skip.add("snack")
    if target == 4 and t >= NIGHT:
        skip.discard("discipline")
        if mistakes < 4:
            skip.add("dark")
    if target >= 5 and t >= FORK and mistakes < target:
        skip.add("snack")
        if mistakes < target - 1:
            skip.add("meal")
    return [item for item in plan(k, row) if item[0] not in skip]


def advance(rom, egg, state, t, row, until, target):
    steps = []
    while t < until:
        if t == 0:
            keys = ((emu.EGG_B if egg == "B" else "") + emu.BOOT).split(",")
            dt = 450
        else:
            keys = []
            for i, (_, _, _, buttons) in enumerate(choose(rom.stem, t, row, target)):
                keys.extend(buttons(2 + 28 * i))
            dt = 300
        res = emu.run(
            rom, dt, keys, boot="", shotstep=65536, load_state=state if t else None, save_state=state
        )
        if len(res["ram"]) != dt // 2:
            raise RuntimeError("Incomplete run")
        row = res["ram"][-1]
        t += dt
        steps.append([t, keys])
        expected = (
            "1" if t < 4350 else "2" if t < 180750 else "4" if t < DECISION else format(target + 9, "X")
        )
        if row[10] != ("2" if egg == "B" else "0") or row[93] != expected:
            raise ValueError((rom.stem, egg, target, t, row[93], expected))
    return steps, row


def finish(rom, egg, output, at_fork, first, row):
    k = rom.stem
    with tempfile.TemporaryDirectory() as d:
        state = Path(d) / "live"
        state.write_bytes(at_fork)
        shared, night = advance(rom, egg, state, FORK, row, NIGHT, 3)
        night_state = state.read_bytes()
        for count in (3, 4, 5, 6):
            late = count <= 4
            state.write_bytes(night_state if late else at_fork)
            start = NIGHT if late else FORK
            steps, before = advance(
                rom, egg, state, start, night if late else row, DECISION - 300, count
            )
            record = output / f"{k}-{egg}-{count+9}"
            record.with_suffix(".before").write_bytes(state.read_bytes())
            last, end = advance(rom, egg, state, DECISION - 300, before, DECISION, count)
            if (
                int(before[66], 16) != count
                or int(before[81], 16) < 7
                or before[80] != "5"
                or end[80] != "F"
            ):
                raise ValueError((record, before[66], before[80:82], end[80]))
            record.with_suffix(".sav").write_bytes(state.read_bytes())
            record.with_suffix(".json").write_text(
                json.dumps(
                    dict(
                        steps=first + (shared if late else []) + steps + last,
                        sha256=digest(rom.read_bytes()),
                        row=end,
                        care=count,
                        discipline=int(before[81], 16),
                    )
                )
            )
            print(k, egg, count + 9, count, int(before[81], 16), flush=True)


def raise_egg(rom, egg, output):
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp) / "live"
        first, row = advance(rom, egg, state, 0, None, FORK, 3)
        finish(rom, egg, output, state.read_bytes(), first, row)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("images", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--model")
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    if any(os.getenv(v) for v in ("POKE", "FUZZ", "LOADSTATE", "TK_STOP", "LINK", "SAVESTATE")):
        p.error("Clear external emulator inputs")
    a.output.mkdir(exist_ok=True, parents=True)
    tasks = []
    for k, m in studio_lab.catalog()["models"].items():
        if not k.startswith("P") or (a.model and k != a.model):
            continue
        rom = a.images / (k + ".bin")
        if digest(rom.read_bytes()) != m["sha256"]:
            p.error(f"Wrong export for {k}")
        tasks.extend((rom, e, a.output) for e in "AB")
    if not tasks:
        p.error("Select a P1 or P2 model")
    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(lambda arg: raise_egg(*arg), tasks))


if __name__ == "__main__":
    main()
