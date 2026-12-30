"""Continue a reference adult with buttons or a pair of linked native emulators."""

import argparse, hashlib, json
from pathlib import Path
from zipfile import ZipFile
from tamakit import emu, studio_lab
from tools.nursery import run, menu, snapshot
from tools.caregiver import buttons


def battles(k, rom, a, b, progress=None):
    def advance(keys, t=30):
        return emu.run(rom, t, keys, boot="", load_state=a, save_state=a)["ram"][-1]

    row = advance([], 5)
    if row[153] != "0":
        raise ValueError("Start with an adult with no previous battles")
    trace = []
    for i in range(27):
        if progress:
            progress(i, int(row[153], 16))
        if int(row[5], 16) & 4:
            row = advance([], 6000 if k in ("DIGI-V1", "DIGI-V3") else 3600)
            continue
        b.write_bytes(a.read_bytes())

        def player(f, t):
            keys = (
                [f"{t + j * 0.8}:L" for j in range(4)] + [f"{t + 3.2}:M"] + (["8:M"] if f == a else [])
            )
            return dict(rom=str(rom), load_state=f, save_state=f, presses=keys, boot="")

        z = emu.run_link(player(a, 2), player(b, 3), 45)
        row = z["a"]["ram"][-1]
        trace.append(dict(attempt=i, edges=len(z["wire"]), meter=row[152:154]))
        if row[153] == "F":
            if sum(t["edges"] > 0 for t in trace) < 15:
                raise RuntimeError("Incomplete link trace")
            return trace
        if row[5] == "1":
            row = advance(menu(7, 2, "M"))
        if row[140:142] == "00":
            row = advance(buttons(k, 2, True, 2))
    raise RuntimeError("Did not register 15 battles")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("images", type=Path)
    p.add_argument("adults", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("name", help="Reference key, append + for second egg")
    p.add_argument("--link", action="store_true")
    p.add_argument("--hours", type=int)
    args = p.parse_args()
    name = args.name
    k = name.removesuffix("+")
    model = studio_lab.catalog()["models"][k]
    if args.link and not k.startswith("DIGI-"):
        p.error("Link requires a Digimon build")
    rom = args.images / (k + ".bin")
    if hashlib.sha256(rom.read_bytes()).hexdigest() != model["sha256"]:
        p.error("Wrong cartridge for this test")
    d = args.output
    d.mkdir(exist_ok=True, parents=True)
    a = d / (name + ".sav")
    with ZipFile(args.adults) as z:
        a.write_bytes(z.read(name + ".sav"))
    trace = battles(k, rom, a, d / (name + ".opponent.sav")) if args.link else []
    row = emu.run(rom, 3 if args.link else 2, boot="", load_state=a)["ram"][0]
    prev = None

    def cb(t, r, f):
        nonlocal prev
        i = snapshot(k, r)[0]
        if i != prev or t % 3600 == 0:
            prev = i
            (d / f"{name}.{t}.sav").write_bytes(f.read_bytes())
        return args.link and i in "CDE"

    with open(d / (name + ".log"), "w") as log:
        res = run(
            rom,
            args.hours or (160 if args.link else 100),
            name.endswith("+"),
            log=log,
            resume=(0, row, a.read_bytes()),
            checkpoint=cb,
        )
    res["link"] = trace
    (d / (name + ".json")).write_text(json.dumps(res))
    print(name, res["stages"], res["seconds"])


if __name__ == "__main__":
    main()
