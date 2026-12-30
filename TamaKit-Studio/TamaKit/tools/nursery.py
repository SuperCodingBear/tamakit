"""Closed-loop care with the cartridge's buttons. No state edits."""

from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, json, os
from tamakit import emu
from tools.caregiver import buttons, PROFILES

MODELS = {"DIGI-V1", "DIGI-V2", "DIGI-V3", "DIGI-V4", "P1J", "retail P1", "P1-EN-retail", "P2J"}


def snapshot(k, row):
    """Return sampled identity, care mistakes and the virtual stage marker."""
    if k.startswith("DIGI-"):
        return (row[11], int(row[49], 16), row[11] == "3" and row[103] in "AB")
    return (row[93], int(row[66], 16), False)


def menu(icon, start, after="", step=1):
    keys = [f"{start + i * step}:L:0.3" for i in range(icon)]
    confirm = start + icon * step
    keys.append(f"{confirm}:M:0.3")
    keys.extend(f"{confirm + 2 + i}:{v}:0.3" for i, v in enumerate(after))
    return keys + [f"{start + 20}:R:0.3", f"{start + 22}:R:0.3"]


def play(k, t):
    icon = 4
    return (
        [f"{t + 0.8 * i:.2f}:L:0.2" for i in range(icon)]
        + [f"{t + 0.8 * icon:.2f}:M:0.2"]
        + [f"{t + 6 + 0.6 * i:.2f}:M:0.15" for i in range(43)]
        + [f"{t + 33}:R:0.3", f"{t + 35}:R:0.3"]
    )


def guess(t):
    return (
        [f"{t + j}:L" for j in range(3)]
        + [f"{t + 3}:M", f"{t + 5}:M"]
        + [f"{t + 8 + 0.6 * j:.1f}:M:.18" for j in range(47)]
    )


def plan(k, row):
    n = lambda a: int(row[a], 16)
    common = k.startswith(("P1", "P2"))
    md = k.startswith("DIGI-")
    actions = []

    def do(name, i, cell, mask=15, after="", step=1):
        actions.append((name, cell, mask, lambda t: menu(i, t, after, step)))

    if common:
        sleep = bool(n(74) & 8)
        if sleep == bool(n(75)):
            do("dark" if sleep else "light", 2 if common else 7, 75, 15, "LM")
        if sleep:
            return actions
        if n(72) & 8:
            do("medicine", 4 if common else 6, 72, 8, "M")
        if n(77):
            do("clean", 5, 77)
        if common and n(521):
            do("discipline", 7 if common else 5, 521)
        cursor = bool(n(115)) if common else False
        if n(64) < 9:
            actions.append(("meal", 64, 15, lambda t: buttons(k, 1 if common else 3, cursor, t)))
        if common and n(65) < 9:
            actions.append(("snack", 65, 15, lambda t: buttons(k, 1, n(64) < 9 or not cursor, t)))
    if md:
        sleep = bool(n(5) & 4)
        if sleep != bool(n(8) & 8):
            do("dark" if sleep else "light", 6, 8, 8, "LM")
        if sleep:
            return actions
        if n(5) & 1:
            do("medicine", 7, 5, 1)
        if n(7):
            do("clean", 5, 7)
        if n(62) < 4:
            actions.append(("meal", 62, 15, lambda t: buttons(k, 2, False, t)))
        if n(61) < 3:
            actions.append(("snack", 61, 15, lambda t: buttons(k, 2, True, t)))
    return actions


def run(path, hours, second=False, log=None, *, checkpoint=None, policy=None, resume=None):
    path = Path(path)
    k = path.stem
    common = k.startswith(("P1", "P2"))
    if common:
        ch, boot, start = (93, emu.BOOT, 450)
    else:
        _, _, _, ch, boot, start = PROFILES["DIGITAL" if k.startswith("DIGI-") else k]
    if second:
        if common:
            boot = emu.EGG_B + boot
        else:
            raise ValueError("No second egg")
    if any((os.getenv(v) for v in ("POKE", "FUZZ", "LOADSTATE", "TK_STOP", "LINK", "SAVESTATE"))):
        raise ValueError("Clear external emulator inputs before a button-only run")
    with TemporaryDirectory() as tmp:
        state = Path(tmp) / "state"

        def advance(dt, keys, first=False):
            rows = emu.run(
                path,
                dt,
                keys,
                boot=boot if first else "",
                load_state=None if first else state,
                save_state=state,
                shotstep=32768 * 2,
            )["ram"]
            if len(rows) != (dt + 1) // 2:
                raise RuntimeError("Incomplete emulator run")
            return rows

        if resume is None:
            row = advance(start, [], True)[-1]
            t = start
        else:
            t, row, data = resume
            state.write_bytes(data)
        end = t + int(hours * 3600)
        events = []
        changes = []
        attempts = {}
        confirmed = {}
        observations = []
        while True:
            observations.append([t, *snapshot(k, row)])
            if not changes or changes[-1][1] != row[ch]:
                changes.append([t, row[ch]])
            if log:
                print(t, row, file=log, flush=True)
            if checkpoint and checkpoint(t, row, state):
                break
            if t >= end:
                break
            if common and row[93] == "0" or (ch == 11 and row[11] == "F"):
                break
            dt = min(300, end - t)
            commands = []
            batch = []
            for name, cell, mask, make in policy(k, t, row) if policy else plan(k, row):
                at = 2 + 28 * len(batch)
                if at + (38 if name == "play" else 10 if name == "status" else 24) > dt:
                    break
                keys = make(at)
                commands += keys
                batch.append((name, cell, mask, at, keys))
            rows = advance(dt, commands)
            for name, cell, mask, at, keys in batch:
                before = int(rows[at // 2 - 1][cell], 16) & mask
                after = int(rows[min(dt, at + 24) // 2 - 1][cell], 16) & mask
                if name == "training":
                    before = int(rows[at // 2 - 1][52:54][::-1], 16)
                    after = int(rows[(at + 24) // 2 - 1][52:54][::-1], 16)
                elif name == "play":
                    after = max((int(q[cell], 16) & mask for q in rows[at // 2 : (at + 36) // 2]))
                increasing = name in ("meal", "snack", "candy", "light", "play", "training")
                if cell == 8 and name in ("light", "dark"):
                    increasing = not increasing
                ok = after > before if increasing else after < before
                attempts[name] = attempts.get(name, 0) + 1
                if ok:
                    confirmed[name] = confirmed.get(name, 0) + 1
                events.append([t + at, name, before, after, ok])
            t += dt
            row = rows[-1]
        return dict(
            name=k,
            second_egg=second,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            seconds=t,
            completed=t == end,
            observations=observations,
            stages=changes,
            attempts=attempts,
            responses=confirmed,
            events=events,
        )


def main():
    import argparse
    import math
    from concurrent.futures import ThreadPoolExecutor

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="Virtual cartridge or directory of cartridges")
    parser.add_argument("--hours", type=float, default=4, help="hours starting at first care checkpoint")
    parser.add_argument("--eggs", choices=("first", "second", "both"), default="both")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--out", type=Path, help="new directory for individual JSON results")
    args = parser.parse_args()
    if not math.isfinite(args.hours) or args.hours < 0.01 or args.workers < 1:
        parser.error("Choose at least 0.01 hours and one worker")
    files = [args.path] if args.path.is_file() else sorted(args.path.glob("*.bin"))
    jobs = []
    for path in files:
        if path.stem not in MODELS or path.stat().st_size != 16384:
            parser.error(f"Expected a named 16 KiB Virtual cartridge, got {path.name}")
        if args.eggs != "second":
            jobs.append((path, False))
        if args.eggs != "first" and path.stem.startswith(("P1", "P2")):
            jobs.append((path, True))
    if not jobs:
        parser.error("No matching cartridges")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)

    def task(item):
        path, second = item
        result = run(path, args.hours, second)
        if args.out:
            target = args.out / (path.stem + ("-second" if second else "") + ".json")
            target.write_text(json.dumps(result, indent=2))
        return result

    with ThreadPoolExecutor(args.workers) as pool:
        for result in pool.map(task, jobs):
            print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
