"""Raise a Virtual cartridge to adulthood or fork a saved care checkpoint."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.nursery import MODELS, menu, plan, run, snapshot
from tools.caregiver import buttons


def adult(k, i):
    if k.startswith("P"):
        return 5 <= i <= 15
    if k.startswith("DIGI"):
        return 5 <= i <= 14
    raise ValueError("Unknown edition")


def train(t):
    return [f"{t + offset}:{key}" for offset, key in [(0, "L"), (0.8, "L"), (1.6, "L"), (2.4, "M")]] + [
        f"{t + 3 + 0.18 * i:.2f}:M:.1" for i in range(66)
    ]


def strategy(mode):

    def choose(k, t, r):
        actions = plan(k, r)
        stage, care, _ = snapshot(k, r)
        if mode in ("trained", "untrained"):
            if k != "DIGI-V3":
                raise ValueError(mode)
            if stage == "2" and care == 0:
                return [a for a in actions if a[0] != "snack"]
            if mode == "trained" and stage in "34" and (int(r[52:54][::-1], 16) < 48) and (not int(r[5], 16) & 4):
                actions.append(("training", 52, 15, train))
        if mode == "late-care":
            if not k.startswith("P"):
                raise ValueError(mode)
            return [a for a in actions if a[0] != "discipline" and (care >= 4 or a[0] != "snack")]
        return actions

    return choose


def checkpoint_hash(row, state):
    return hashlib.sha256(row.encode() + state).hexdigest()


def job(folder, out, name, mode="regular", fork=None):
    k = name.removesuffix("+")
    if k not in MODELS:
        raise ValueError(k)
    prefix = out / name
    path = folder / (k + ".bin")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if path.stat().st_size != 16384:
        raise ValueError("Expected 16 KiB Virtual image")
    resume = None
    checkpoints = {}
    if fork:
        source, sec = fork
        base = json.loads((source / (name + ".json")).read_text())
        if base["sha256"] != digest or base["second_egg"] != name.endswith("+"):
            raise ValueError("Different source image or egg")
        row = next(
            line.split()[1]
            for line in (source / (name + ".log")).read_text().splitlines()
            if line.split()[0] == str(sec)
        )
        resume = sec, row, (source / f"{name}.{sec}.sav").read_bytes()
        if checkpoint_hash(row, resume[2]) != base["checkpoints"][str(sec)]:
            raise ValueError("Checkpoint or log mismatch")
    last = None
    hits = 0
    saved = None

    def cb(t, r, f):
        nonlocal hits, last, saved
        i = int(snapshot(k, r)[0], 16)
        if adult(k, i) or i != last or t - saved >= 3600:
            saved = t
            data = f.read_bytes()
            checkpoints[t] = checkpoint_hash(r, data)
            (out / f"{name}.{t}.sav").write_bytes(data)
        hits = (hits + 1 if last == i else 1) if adult(k, i) else 0
        last = i
        return hits >= 3

    with prefix.with_suffix(".log").open("x") as f:
        result = run(path, 220, name.endswith("+"), f, checkpoint=cb, policy=strategy(mode), resume=resume)
    result.update(
        checkpoints=checkpoints, adult=hits >= 3, policy=mode, fork_seconds=resume[0] if resume else None
    )
    prefix.with_suffix(".json").write_text(json.dumps(result))
    print(name, hits >= 3, result["seconds"], result["stages"][-7:], flush=True)
    return hits >= 3


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("names", nargs="*")
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--policy", choices=["regular", "trained", "untrained", "late-care"], default="regular")
    p.add_argument("--fork", nargs=2, metavar=("DIRECTORY", "SECOND"))
    args = p.parse_args()
    names = args.names or sorted(MODELS | {k + "+" for k in MODELS if k.startswith("P")})
    if args.workers < 1 or len(set(names)) != len(names):
        p.error("use unique names and at least one worker")
    if args.fork and len(names) != 1:
        p.error("choose one cartridge for a fork")
    args.out.mkdir(parents=True, exist_ok=True)
    fork = (Path(args.fork[0]), int(args.fork[1])) if args.fork else None
    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(lambda n: job(args.folder, args.out, n, args.policy, fork), names))
    if not all(results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
