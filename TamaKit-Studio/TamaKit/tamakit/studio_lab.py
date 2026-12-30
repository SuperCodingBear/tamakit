"""Measured profiles, plus tests confined to the selected completed Studio job."""

import os
import hashlib
import json
import tempfile
from pathlib import Path


def expand(project, words):
    """Materialize a Friends recipe only against its exact local cartridge."""
    from . import tables, bases
    import copy
    p = copy.deepcopy(project)
    mods = {m["use"]:m.get("params",{}) for m in p["modules"]}
    if "prepend_friends" not in mods.get("tables", {}):
        return p
    key = p["inputs"]["base"]
    digest = hashlib.sha256(b"".join(w.to_bytes(2,"big") for w in words)).hexdigest()
    if bases.BASES.get(digest,{}).get("id") != key:
        raise ValueError("This recipe needs the exact local edition.")
    evo = tables.CODECS["evolution"].decode(words)
    evo["branches"][5]["entries"][:0] = mods["tables"].pop("prepend_friends")
    mods["tables"]["evolution"] = evo
    records = tables.CODECS["settings"].decode(words)["characters"]
    for roster in mods["roster"].values():
        for item in roster.values():
            item["settings"] = dict(records[item["copy_of"]], **item.pop("overrides"))
    return p


def catalog(found=None):
    data = json.loads(Path(__file__).with_name("studio_catalog.json").read_text())
    from . import policy
    data["models"] = {k:data["models"][k] for k in policy.MODELS}
    for k, model in data["models"].items():
        if "project" in model and k in (found or {}):
            model["project"] = expand(model["project"],found[k][0])
    follow = json.loads(Path(__file__).with_name("studio_followup.json").read_text())
    for k, record in follow.items():
        model = data["models"].get(k)
        if model and record["sha256"] == model["sha256"]:
            model["later"] = " ".join(record["notes"])
    for k, record in json.loads(Path(__file__).with_name("relocation_results.json").read_text()).items():
        if k in data["models"]:
            data["models"][k]["relocation"] = record
    from . import stage_link

    linked = json.loads(Path(__file__).with_name("seven_results.json").read_text())
    branches = json.loads(Path(__file__).with_name("seven_branches.json").read_text())
    for key in stage_link.MODELS:
        if key.upper() not in data["models"]: continue
        model = data["models"][key.upper()]
        model["trio"] = stage_link.preset(key, model["art"])
        if key.upper() in linked:
            model["trio_test"] = linked[key.upper()]
            checks = branches.get(key.upper())
            if checks and checks["sha256"] == model["trio_test"]["sha256"]:
                model["trio_checks"] = checks
    references = json.loads(Path(__file__).with_name("twelve_branches.json").read_text())
    for key, checks in references.items():
        model = data["models"].get(key)
        if model and checks["sha256"] == model["sha256"]:
            model["branch_checks"] = checks
    paths = json.loads(Path(__file__).with_name("care_paths.json").read_text())
    for key, record in paths.items():
        model = data["models"].get(key, {})
        checks = model.get("trio_checks") or model.get("branch_checks")
        if checks and checks["sha256"] == record["sha256"]:
            model["care_paths"] = record
    return data


def test_build(app, body):
    from .gui.server import UserError, WEB
    from . import emu

    jid = body.get("job")
    item = app.jobs.get(jid)
    if (
        not item
        or item["status"] != "done"
        or item["kind"] not in ("build", "check", "petbuild", "five")
    ):
        raise UserError("Build a project first.")
    result = item["result"]
    model = result.get("lab_model")
    if model not in catalog()["models"] or not result.get("rom"):
        raise UserError("Select a supported build.")
    level = body.get("level")
    if level not in ("hatch", "adult", "care", "link") or (WEB and level != "hatch"):
        raise UserError("Long care tests require local Studio.")
    if level == "link" and (not model.startswith("DIGI-") or os.name != "posix"):
        raise UserError("Linked battles require a Digimon project on native Linux or macOS.")
    second = bool(body.get("second"))
    if second and not result.get("second_egg"):
        raise UserError("This project has no second egg.")

    def task(job):
        from tools.nursery import run, snapshot, PROFILES
        from tools.growth import adult

        data = (Path(app.ws) / "builds" / jid / "rom.bin").read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if result["sha256"] != digest or len(data) > 16384:
            raise UserError("The built image changed. Rebuild before testing.")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / (model + ".bin")
            path.write_bytes(data)
            if level == "hatch":
                boot = PROFILES.get(model, (None, None, None, None, emu.BOOT, 450))[4] or emu.BOOT
                if second:
                    boot = (
                        boot.replace("16:M", "14:L:0.3,16:M") if model == "MORINO" else emu.EGG_B + boot
                    )
                secs = 4510 if model == "ANGEL" else 450
                rows = emu.run(path, secs, boot=boot, shotstep=32768 * 2)["ram"]
                if len(rows) != secs // 2:
                    raise UserError("Incomplete emulator output.")
                row = rows[-1]
                want = (
                    "0"
                    if model == "UMINO"
                    else "2" if model == "ANGEL" or second and model == "MORINO" else "1"
                )
                got = snapshot(model, row)[0]
                ok = got == want and (not model.startswith("P") or row[10] == ("2" if second else "0"))
                return dict(sha256=digest, ok=ok, seconds=secs, stages=[[secs, got]], expected=want)
            streak = []

            def tick(t, row, state):
                if job.get("cancel"):
                    raise UserError("Test stopped.")
                ch = snapshot(model, row)[0]
                if not streak or streak[-1] != ch:
                    job["log"].append(f"{t / 3600:.1f} h · ID {int(ch, 16)}")
                    streak.clear()
                streak.append(ch)
                ready = level in ("adult", "link") and adult(model, int(ch, 16)) and len(streak) >= 3
                if ready and level == "link":
                    (path.parent / "adult.sav").write_bytes(state.read_bytes())
                return ready

            r = run(path, 220 if level in ("adult", "link") else 4, second, checkpoint=tick)
            ok = (
                r["completed"]
                if level == "care"
                else len(streak) >= 3 and adult(model, int(streak[-1], 16))
            )
            if level == "link" and ok:
                from tools.aftercare import battles

                def progress(i, n):
                    if job.get("cancel"):
                        raise UserError("Test stopped.")
                    job["log"].append(f"{n}/15 battles registered")

                save = path.parent / "adult.sav"
                trace = battles(model, path, save, path.parent / "opponent.sav", progress)
                job["log"].append("15 battles registered. Checking for Perfect.")
                row = emu.run(path, 3, boot="", load_state=save)["ram"][0]

                def late(t, row, state):
                    if job.get("cancel"):
                        raise UserError("Test stopped.")
                    if t % 36000 == 0:
                        job["log"].append(f"{t // 3600} h after battles")
                    return row[11] in "CDE"

                follow = run(path, 160, resume=(0, row, save.read_bytes()), checkpoint=late)
                return dict(
                    sha256=digest,
                    ok=True,
                    battles=15,
                    trace=trace,
                    perfect=follow["stages"][-1][1] in "CDE",
                    seconds=follow["seconds"],
                    stages=follow["stages"],
                )
            return dict(
                sha256=digest, ok=ok, seconds=r["seconds"], stages=r["stages"], responses=r["responses"]
            )

    return app.start("growth", task)
