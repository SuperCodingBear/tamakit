"""Closed-loop care with the cartridge's buttons. No state edits."""

from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib, json, os
from tamakit import emu
from tools.caregiver import buttons, PROFILES

MODELS = set(PROFILES) | {
    "DIGI-V1",
    "DIGI-V1ES",
    "DIGI-V1JA",
    "DIGI-V2",
    "DIGI-V3",
    "DIGI-V4",
    "P1J",
    "P1-JPtoEN",
    "P1-EN",
    "P1-EN-retail",
    "P2J",
    "P2-A-JPtoEN",
    "P2-B-JPtoEN",
    "P2-EN",
}


def snapshot(k, row):
    """Return sampled identity, care mistakes and the virtual stage marker."""
    if k.startswith("DIGI-") or k == "MOTHRA":
        return row[11], int(row[55 if k == "MOTHRA" else 49], 16), row[11] == "3" and row[103] in "AB"
    if k == "UMINO":
        return row[39], int(row[357], 16), False
    if k == "TAMAOTCH":
        return row[472], int(row[503], 16), False
    return row[93], (None if k == "MORINO" else int(row[66], 16)), False


def menu(icon, start, after="", step=1):
    keys = [f"{start + i * step}:L:0.3" for i in range(icon)]
    confirm = start + icon * step
    keys.append(f"{confirm}:M:0.3")
    keys.extend(f"{confirm + 2 + i}:{v}:0.3" for i, v in enumerate(after))
    return keys + [f"{start + 20}:R:0.3", f"{start + 22}:R:0.3"]


def play(k, t):
    # Short B on Game enters the original activity. Keep tapping through the rounds.
    icon = 3 if k == "ANGEL" else 4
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


def water_start(row):
    # The decision row is two seconds old. Allow seven seconds for the menu.
    return 60 * int(row[330:332][::-1], 16) - int(row[17:19][::-1]) - 9


def plan(k, row):
    n = lambda a: int(row[a], 16)
    common = k.startswith(("P1", "P2"))
    md = k.startswith("DIGI-") or k == "MOTHRA"
    actions = []

    # Each action identifies its result nibble, bit mask and timed key sequence.
    def do(name, i, cell, mask=15, after="", step=1):
        actions.append((name, cell, mask, lambda t: menu(i, t, after, step)))

    if k == "MORINO" and row[93] == "D":
        if (n(67) <= 4 and n(534) == 0) or (n(67) >= 10 and n(534) == 2):
            actions.append(
                (
                    "warm" if n(534) == 0 else "cool",
                    534,
                    15,
                    lambda t: [f"{t + i}:{key}:0.3" for i, key in enumerate("LLMLM")],
                )
            )
        return actions
    if common or k in ("ANGEL", "MORINO"):
        sleep = bool(n(74) & 8)
        if sleep == bool(n(75)):
            do("dark" if sleep else "light", 2 if common else 7, 75, 15, "LM")
        if sleep:
            return actions
        if n(72) & 8:
            do("medicine", 4 if common else 6, 72, 8, "M")
        if n(77):
            do("clean", 4 if k == "ANGEL" else 5, 77)
        if (common or k == "ANGEL") and n(521):
            do("discipline", 7 if common else 5, 521)
        cursor = bool(n(115)) if common or k == "ANGEL" else False
        if n(64) < 9:
            actions.append(
                (
                    "meal",
                    64,
                    15,
                    lambda t: buttons(k, 1 if common else 2 if k == "ANGEL" else 3, cursor, t),
                )
            )
        if common and n(65) < 9:
            actions.append(("snack", 65, 15, lambda t: buttons(k, 1, n(64) < 9 or not cursor, t)))
        if k == "ANGEL" and n(70) < 4:
            actions.append(("candy", 70, 15, lambda t: buttons(k, 2, n(64) < 9 or not cursor, t)))
        if k in ("MORINO", "ANGEL") and n(65) < 8 and not n(72) & 8:
            actions.append(("play", 65, 15, lambda t: play(k, t)))
    if md:
        moth = k == "MOTHRA"
        sleep = bool(n(5) & 4)
        if sleep != bool(n(8) & 8):
            do("dark" if sleep else "light", 7 if moth else 6, 8, 8, "LM")
        if sleep:
            return actions
        if n(5) & 1:
            do("medicine", 6 if moth else 7, 5, 1)
        if n(7):
            do("clean", 4 if moth else 5, 7)
        if n(62) < 4:
            actions.append(("meal", 62, 15, lambda t: buttons(k, 2, moth and bool(n(14)), t)))
        # Each third snack increases Mothra's illness risk. Use stock
        # Guess during the long teen stage to avoid a fourth illness.
        if moth and row[11] in "34" and n(61) < 3:
            actions.append(("play", 61, 15, guess))
        elif n(61) < 3:
            actions.append(
                ("snack", 61, 15, lambda t: buttons(k, 2, not moth or n(62) < 4 or not n(14), t))
            )
    if k == "UMINO":
        # First A wakes the display. Count following presses from the active cursor.
        if n(112) & 8:
            if n(495) & 8:
                do("dark", 8, 495, 8, "LM", 0.8)
            return actions
        # In the last survivable illness, time a water change
        # across the next roll. The decision sample is two seconds old.
        if n(39) == 2 and n(356) == 4 and n(330) == 2 and not n(112) & 4:
            at = water_start(row)
            if 76 < at <= 90:
                return [("status", 112, 4, lambda t: menu(1, t, "", 0.8)[:2])]
            if 2 <= at <= 76:
                return [("water-change", 128, 15, lambda t: menu(4, t, "", 0.8))]
        if n(113) & 1:
            do("discipline", 7, 113, 1, "", 0.8)
        elif n(112) & 4:
            # If the first treatment failed, the menu can already accept
            # a selection on the first press. Retry with one fewer A.
            do("medicine", 6 if n(39) >= 2 and n(350) < 7 else 7, 112, 4, "", 0.8)
        if n(128):
            do("clean", 5, 128, 15, "", 0.8)
        # The baby has time for one action. Give the lower meter priority.
        cursor = bool(n(116))
        if n(126) < 4 and (n(39) != 0 or n(126) <= n(127)):
            do("meal", 2, 126, 15, "LM" if cursor else "M", 0.8)
        if n(127) < 4:
            do("snack", 2, 127, 15, "LM" if n(126) < 4 or not cursor else "M", 0.8)
    if k == "TAMAOTCH":
        if n(506) & 1:
            if n(312):
                actions.append(
                    (
                        "dark",
                        312,
                        15,
                        lambda t: (
                            [f"{t + 0.8 * i:.1f}:L" for i in range(8)]
                            + [f"{t + 6.8}:M", f"{t + 9}:L", f"{t + 10}:M", f"{t + 20}:R"]
                        ),
                    )
                )
            return actions
        if n(506) & 8:
            do("medicine", 8, 506, 8, "LM", 0.8)
        if n(493):
            actions.append(
                (
                    "coach",
                    493,
                    15,
                    lambda t: (
                        menu(7, t)[:8] + [f"{t + d}:M:0.65" for d in (8, 11, 14)] + [f"{t + 20}:R:0.3"]
                    ),
                )
            )
        if n(499):
            do("clean", 6, 499, 15, "M")
        if n(480) < 4:
            actions.append(("meal", 480, 15, lambda t: buttons(k, 3, False, t)))
        if n(481) < 4:
            actions.append(("snack", 481, 15, lambda t: buttons(k, 3, True, t)))
        if n(511) & 2 and not actions:
            actions.append(("greeting", 511, 2, lambda t: [f"{t}:L:0.25", f"{t + 2}:R:0.25"]))
    return actions


def run(path, hours, second=False, log=None, *, checkpoint=None, policy=None, resume=None):
    path = Path(path)
    k = path.stem
    common = k.startswith(("P1", "P2"))
    if common:
        ch, boot, start = 93, emu.BOOT, 450
    else:
        _, _, _, ch, boot, start = PROFILES["MOTHRA" if k.startswith("DIGI-") else k]
    # Begin immediately after the Ocean hatch. The first calls expire quickly.
    if k == "UMINO":
        start = 420
    if second:
        if common:
            boot = emu.EGG_B + boot
        elif k == "MORINO":
            boot = boot.replace("16:M", "14:L:0.3,16:M")
        else:
            raise ValueError("No second egg")
    if any(os.getenv(v) for v in ("POKE", "FUZZ", "LOADSTATE", "TK_STOP", "LINK", "SAVESTATE")):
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
            if (
                common
                and row[93] == "0"
                or k in ("ANGEL", "MORINO")
                and row[94] == "C"
                or ch == 11
                and row[11] == "F"
                or k == "UMINO"
                and int(row[112], 16) & 1
                or k == "TAMAOTCH"
                and int(row[506], 16) & 4
            ):
                break
            dt = min(
                40
                if k == "UMINO" and row[39] == "0"
                else 100
                if k == "UMINO"
                else 150
                if k in ("TAMAOTCH", "ANGEL", "MORINO", "MOTHRA")
                else 300,
                end - t,
            )
            commands = []
            batch = []
            for name, cell, mask, make in policy(k, t, row) if policy else plan(k, row):
                at = 2 + (34 if k == "UMINO" else 28) * len(batch)
                if name in ("water-change", "status"):
                    at = water_start(row) - (5 if name == "status" else 0)
                if at + (38 if name == "play" else 10 if name == "status" else 24) > dt:
                    break
                keys = make(at)
                if k == "TAMAOTCH" and name in ("meal", "snack"):
                    keys = keys[:-1]
                if k == "MOTHRA":
                    keys = [key for key in keys if ":R:" not in key]
                commands += keys
                batch.append((name, cell, mask, at, keys))
            rows = advance(dt, commands)
            for name, cell, mask, at, keys in batch:
                before = int(rows[at // 2 - 1][cell], 16) & mask
                after = int(rows[min(dt, at + 24) // 2 - 1][cell], 16) & mask
                if name == "training":
                    before = int(rows[at // 2 - 1][52:54][::-1], 16)
                    after = int(rows[(at + 24) // 2 - 1][52:54][::-1], 16)
                elif name == "ad-lib":
                    after = int(rows[(at + 95) // 2][cell], 16)
                elif name == "play":
                    after = max(int(q[cell], 16) & mask for q in rows[at // 2 : (at + 36) // 2])
                elif k == "MOTHRA" and name in ("meal", "snack"):
                    after = max(int(q[cell], 16) & mask for q in rows[at // 2 : (at + 20) // 2])
                increasing = name in (
                    "meal",
                    "snack",
                    "candy",
                    "light",
                    "play",
                    "warm",
                    "second-food",
                    "training",
                    "ad-lib",
                )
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
        if args.eggs != "first" and (path.stem.startswith(("P1", "P2")) or path.stem == "MORINO"):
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
