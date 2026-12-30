"""Reproduce normal-care decisions with unmodified clocks, local Studio images and recorded inputs.

The checkpoint archive contains runtime states and button sequences. A
replay starts on the same save and uses the same observation boundaries as the
caregiver. The game sets its own counters and picks the result.
"""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile
from zipfile import ZipFile

from tamakit import emu, studio_lab
from tools.nursery import snapshot


def watch(k):
    if k.startswith("P"):
        return 0x354, [93, 80, 66, 81, 10]
    if k == "ANGEL":
        return 0x363, [93, 80, 66, 71, 20, 21]
    if k == "UMINO":
        return 0xBB6, [39, 357, 358, 123, 124, 128, 23, 24]
    if k == "MORINO":
        return 0x336, [93, 80, 71, 29, 26, 81, 67, 546]
    if k == "MOTHRA":
        return 0xD10, [11, 103, 55, 59, 87, 22]
    if k == "TAMAOTCH":
        return 0xA10, [472, 503, 489, 486, 487, 488]
    return 0xD10, [11, 103, 49, 50, 51, 52, 53, 153, 152, 163]


def identity(k, r):
    ch, _, v = snapshot(k, r)
    return 16 if v else int(ch, 16)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def trace_inputs(k, obs):
    """Turn RAM at dispatch into named quantities, keeping the individual skill counts."""
    if k.startswith("P"):
        _, h, c, d, tag = obs
        return h, dict(care=c, discipline=d)
    if k == "ANGEL":
        _, h, c, p, a, b = obs
        return h, dict(care=c, power=p, hour=a + 16 * b)
    if k == "MORINO":
        ch, h, a, b, c, d, temp, egg = obs
        return h, dict(candy=(c & 3) | d, temp=temp) if ch == 13 else dict(a=a, b=b)
    if k == "UMINO":
        ch, c, d, a, b, w, x, y = obs
        return ch, dict(care=c, disc=d, weight=a + 10 * b, m080=w, hour=x + 10 * y)
    if k == "TAMAOTCH":
        ch, c, p, *scores = obs
        return ch, dict(care=c, pop=p, skill=scores.index(max(scores)), scores=scores)
    ch = 16 if obs[0] == 3 and obs[1] == 10 else obs[0]
    if k == "MOTHRA":
        _, _, c, j, w, n = obs
        return ch, dict(care=c, justice=j, weight10=w, count=n + 1)
    _, _, c, o, s, a, b, n, r, v = obs
    return ch, dict(
        care=c,
        overfeed=o,
        sleep=s,
        train1=a,
        train16=b,
        battle=int(n == 15 and v >= (14 if r < 5 else 12 if r < 9 else 8)),
    )


def match(k, m, egg, src, dst, inputs, next_head, stock):
    """Join observations to first-match cases, never to an ID alone."""
    head, d = trace_inputs(k, inputs)
    from tamakit import petcare, petrules, tamaotch, mothra, umino, bases

    if "trio" in m or k == "MOTHRA":
        pm = tamaotch if k == "TAMAOTCH" else mothra if k == "MOTHRA" else petcare.find(stock)
        words = bases.words(stock)
        native = 3 if src == 16 else src
        tree = {b["character"]: b["rules"] for b in petrules.evolution(pm, words)}
        rules = tree[native]
        rule = petrules.first_match(rules, d)[0]
        if k != "MOTHRA":
            return next(
                i for i, x in enumerate(m["trio_checks"]["examples"]) if x[:3] == [src, dst, rule]
            )
    rows = m["branch_checks"]["examples"]
    group = [(i, x) for i, x in enumerate(rows) if x[0] == egg and x[1] == head]
    if k == "MOTHRA":
        return next(i for i, x in group if x[4] == dst and petrules.first_match(rules, x[5])[0] == rule)
    if k == "UMINO":
        rules = next(b["rules"] for b in umino.evolution(bases.words(stock)) if b["character"] == src)
        rule = umino.first_match(rules, d["care"], d["disc"], d["weight"], d["m080"])[0]
        return next(
            i
            for i, x in group
            if x[4] == dst and x[2] == rule + 1 and (x[2] != 1 or dst != 4 or x[5]["hour"] == d["hour"])
        )
    for i, x in group:
        limits = x[5]
        if any(d[a] < v for a, v in limits.items() if a != "hour"):
            continue
        if (
            k == "ANGEL"
            and limits["hour"] != d["hour"]
            and any(z[2] == x[2] and z[5]["hour"] == d["hour"] for _, z in group)
        ):
            continue
        if x[4] != dst or x[6] != next_head:
            raise ValueError((k, egg, head, d, dst, x))
        return i
    raise ValueError((k, head, d, dst))


def replay(archive, rom, k, case, full=False):
    # Authenticate the input before passing any saved state to the native harness.
    packed = archive.read(case["path"])
    if digest(packed) != case["digest"]:
        raise ValueError("Input record differs from Studio")

    record = json.loads(packed)
    pc, addrs = watch(k)
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp) / "pet"
        start = case["start"]
        t = 0
        if start and not full:
            t = start
            state.write_bytes(base64.b64decode(record["checkpoint"]))
        inputs = None
        for end, keys in record["steps"]:
            if end <= t:
                continue
            tracing = start <= t < case["at"]
            result = emu.run(
                rom,
                end - t,
                keys,
                boot="",
                load_state=state if t else None,
                save_state=state,
                shotstep=65536,
                pclog=pc if tracing else None,
                pcram=addrs if tracing else None,
            )
            if tracing and inputs is None and result["at_pc"]:
                inputs = [int(pair.split("=")[1], 16) for pair in result["at_pc"][0].split()[2:]]
            t = end
            if t == start and state.read_bytes() != base64.b64decode(record["checkpoint"]):
                raise ValueError(f"{case['path']} checkpoint mismatch at {t}s")
            if t == case["at"]:
                row = result["ram"][-1]
                if inputs != record["dispatch"] or digest(row.encode()) != record["ram_sha256"]:
                    raise ValueError(
                        f"{case['path']} evolution mismatch. Use tamacov with PC logging enabled."
                    )
                if trace_inputs(k, inputs) != (case["head"], case["inputs"]):
                    raise ValueError("Displayed counters differ from emulator")
                if case["next"] is not None and int(row[80], 16) != case["next"]:
                    raise ValueError("Next branch differs from emulator")
                if k.startswith("P") and int(row[10], 16) != (2 if case["egg"] == "B" else 0):
                    raise ValueError("Wrong roster")
                if k == "MORINO" and int(row[546], 16) != int(case["egg"] == "B"):
                    raise ValueError("Wrong egg")
        if t != case["end"] or identity(k, result["ram"][-1]) != case["dst"] or inputs is None:
            raise ValueError(f"{case['path']} final ID mismatch")
        raw = state.read_bytes()
        if digest(raw) != record["save_sha256"]:
            raise ValueError(f"{case['path']} final state mismatch")
        return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path, help="directory of reference exports named MODEL.bin")
    parser.add_argument("archive", type=Path, help="Growth Lab saves ZIP for this release")
    parser.add_argument(
        "--originals",
        type=Path,
        help="optional directory of originals named MODEL.bin, to recheck rule selection",
    )
    parser.add_argument("--model", choices=studio_lab.catalog()["models"])
    parser.add_argument("--egg", choices=["A", "B"])
    parser.add_argument("--target", type=int, help="destination ID")
    parser.add_argument(
        "--full", action="store_true", help="start at power-on for each route (much slower)"
    )
    args = parser.parse_args()
    if any(os.getenv(v) for v in ("POKE", "FUZZ", "LOADSTATE", "TK_STOP", "LINK", "SAVESTATE")):
        parser.error("Clear emulator state overrides")
    count = 0
    with ZipFile(args.archive) as archive:
        for k, m in studio_lab.catalog()["models"].items():
            if args.model and args.model != k:
                continue
            proof = m["care_paths"]
            rom = args.images / (k + ".bin")
            verified = False
            stock = None
            for case in proof["decisions"]:
                if (
                    args.egg
                    and case["egg"] != args.egg
                    or args.target is not None
                    and case["dst"] != args.target
                ):
                    continue
                if not verified and digest(rom.read_bytes()) != proof["sha256"]:
                    raise ValueError(f"{k} needs the exact Growth Lab export")
                if args.originals and not verified and "original" in m:
                    stock = (args.originals / (k + ".bin")).read_bytes()
                    if digest(stock) != m["original"]:
                        raise ValueError(f"{k} needs its matching original")
                verified = True
                replay(archive, rom, k, case, args.full)
                if stock is not None or k.startswith("P") or k in ("ANGEL", "MORINO"):
                    inputs = json.loads(archive.read(case["path"]))["dispatch"]
                    index = match(
                        k, m, case["egg"], case["src"], case["dst"], inputs, case["next"], stock
                    )
                    if index != case["index"]:
                        raise ValueError(f"{case['path']} selected a different rule")
                count += 1
                print(k, case["egg"], case["src"], "->", case["dst"], case["at"], flush=True)
    if not count:
        parser.error("No recorded route matches this selection")
    print(f"{count} decisions verified")


if __name__ == "__main__":
    main()
