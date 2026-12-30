"""Feedback feeding with real button presses. Usage: python -m tools.caregiver DIR [hours]"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse, json, hashlib, math
from tamakit import emu, umino, morino, tamaotch

# icon, meal meter, optional secondary meter, character, start script, first check
PROFILES = {
    "UMINO": (3, 126, 127, 39, umino.BOOT, 600),
    "MORINO": (3, 64, None, 93, morino.BOOT, 450),
    "ANGEL": (2, 64, 70, 93, None, 4500),  # candy affects angel power
    "TAMAOTCH": (3, 480, 481, 472, tamaotch.BOOT, 450),
    "MOTHRA": (2, 62, 61, 11, None, 450),
}


def buttons(key, icon, snack, t):
    keys = ["L"] * icon + ["M", None, "L" if snack else None, "M"]
    if key == "UMINO":
        keys[1:1] = [None] * 3
        keys.insert(icon + 3, None)
        return [f"{t + i}:{v}" if i < 7 else f"{t + i}:{v}:0.35" for i, v in enumerate(keys) if v] + [
            f"{t + 18}:R:0.35",
            f"{t + 20}:R:0.35",
        ]
    return [f"{t + i}:{v}:0.35" for i, v in enumerate(keys) if v] + [
        f"{t + 18}:R:0.35",
        f"{t + 20}:R:0.35",
    ]


def raise_pet(path, hours, second=False):
    k = path.stem
    icon, meal, sweet, ch, boot, t = (
        PROFILES["MOTHRA"]
        if k.startswith("DIGI-")
        else (1, 64, 65, 93, None, 450)
        if k.startswith(("P1", "P2"))
        else PROFILES[k]
    )
    if second:
        if k == "MORINO":
            boot = boot.replace("16:M", "14:L:0.3,16:M")
        elif k.startswith(("P1", "P2")):
            boot = emu.EGG_B + emu.BOOT
        else:
            raise ValueError(f"{k} has no supported second egg")
    with TemporaryDirectory() as tmp:
        state = Path(tmp) / "state"
        row = emu.run(path, t, boot=boot, save_state=state)["ram"][-1]
        events = []
        end = t + int(hours * 3600)
        while t < end:
            batch = []
            keys = []
            for snack, cell in enumerate((meal, sweet)):
                # After a meal the Ocean menu needs a longer pause and one fewer A tap.
                ocean_followup = k == "UMINO" and bool(batch)
                at = 91 if ocean_followup else 1 + len(batch) * 26
                if t + at + 22 > end or cell is None or int(row[cell], 16) >= 4:
                    continue
                keys += buttons(k, icon - int(ocean_followup), snack, at)
                batch.append((cell, at))
            dt = min(300, end - t)
            rows = emu.run(path, dt, keys, boot="", load_state=state, save_state=state)["ram"]
            accepted = [
                a
                for a, start in batch
                if any(int(r[a], 16) > int(rows[start - 1][a], 16) for r in rows[start : start + 22])
            ]
            events.append(
                dict(time=t, character=row[ch], attempts=[a for a, _ in batch], increased=accepted)
            )
            t += dt
            row = rows[-1]
        return dict(
            name=k,
            second_egg=second,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            seconds=t,
            final=row[ch],
            meals=sum(meal in e["increased"] for e in events),
            secondary=sum(sweet in e["increased"] for e in events),
            events=events,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("hours", type=float, nargs="?", default=2)
    parser.add_argument(
        "--second", action="store_true", help="Only run the second egg on Twins and Morino"
    )
    args = parser.parse_args()
    if not math.isfinite(args.hours) or args.hours * 3600 < 23:
        parser.error("Choose a duration of at least 23 seconds, in hours")
    paths = sorted(
        p
        for p in args.folder.glob("*.bin")
        if not args.second or p.stem.startswith(("P1", "P2")) or p.stem == "MORINO"
    )
    if not paths:
        parser.error("No matching cartridges found")
    with ThreadPoolExecutor(3) as pool:
        for result in pool.map(lambda p: raise_pet(p, args.hours, args.second), paths):
            print(json.dumps(result), flush=True)
