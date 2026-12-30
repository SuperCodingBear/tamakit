"""Check public sources and distribution artifacts without loading cartridge files.

Only the build command needs local inputs. Run with python3 -I from the repository.
"""

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from hashlib import sha256
from pathlib import Path
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
STUDIO = "TamaKit-Studio/"
KIT = STUDIO + "TamaKit/"
SITE = STUDIO + "site/"
INDEX = KIT + "tools/approved.json"
BROWSER = SITE + "kit.zip"
SCOPE = json.loads((ROOT / "release/scope.json").read_bytes())
DENIED = frozenset(SCOPE["excluded"])
CLASSIC = {"P1J", "P1-EN-retail", "P2J"}
DIGITAL = {f"DIGI-V{i}" for i in range(1, 5)}
PUBLIC = CLASSIC | DIGITAL
MAX_BYTES = 100_000_000


def digest(data):
    return sha256(data).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def decode(data):
    return json.loads(data, object_pairs_hook=unique)


def check_text(data, location):
    """Match normalized identifiers, aliases and input fingerprints without publishing their labels."""
    text = unicodedata.normalize("NFKC", data.decode("utf-8")).casefold()
    require("\0" not in text and not data.startswith(b"PK\x03\x04"), "binary data in " + location)
    require(digest(digest(data).encode()) not in DENIED, "unexpected input in " + location)
    # Match the entire supported retail ID before considering shorter edition codes.
    text = re.sub("p1[-_ ]en[-_ ]retail", "retail", text)
    # Match identifiers in filenames and JSON keys as well as ordinary prose.
    text = text.replace("_", " ")
    words = set(re.findall(r"[a-z0-9]+", text))
    # Base64 copies of a 12 or 16 KiB image should not appear in a guide.
    if location.endswith(".md") or location == "release notes":
        require(not re.search(r"[a-z0-9+/]{12288,}={0,2}", text), "embedded binary in " + location)
    words.update(
        re.sub("[^a-z0-9]", "", token)
        for token in re.findall(
            r"\bp[12][ _-]+(?:[ab][ _-]+)?(?:jp[ _-]*to[ _-]*en|en|[ab])\b"
            r"|(?:digi(?:mon)?[ _-]*)?v1[ _-]*[a-z]{2}\b|tama[ _-]+[a-z]{4,6}\b",
            text,
        )
    )
    require(not any(digest(w.encode()) in DENIED for w in words), "excluded edition in " + location)


def unzip(data):
    """Bound decompression and reject ambiguous members. Never extract a candidate."""
    require(len(data) <= MAX_BYTES, "archive too large")
    with ZipFile(io.BytesIO(data)) as z:
        entries = z.infolist()
        require(
            len(entries) <= 3000 and sum(i.file_size for i in entries) <= MAX_BYTES,
            "unpacked archive too large",
        )
        result = {}
        for entry in entries:
            name = entry.filename
            if entry.is_dir():
                require(entry.file_size == 0 and ".." not in name, "invalid directory")
                continue
            require(
                name == entry.orig_filename
                and name not in result
                and not entry.is_dir()
                and not set(name.split("/")) & {"", "..", "."}
                and "\\" not in name
                and "!" not in name
                and (entry.external_attr >> 16) & 0o170000 in (0, 0o100000),
                "unsafe or duplicate archive entry",
            )
            result[name] = z.read(entry)
        return result


def check_models(payload):
    originals = SCOPE["originals"]
    require(set(originals) == PUBLIC and len(set(originals.values())) == 7, "invalid public allowlist")
    for name, expected in SCOPE["registries"].items():
        require(digest(payload["tamakit/" + name]) == expected, "unreviewed registry " + name)
    models = decode(payload["tamakit/studio_catalog.json"])["models"]
    require(set(models) == PUBLIC, "unexpected Growth Lab editions")
    for key, entry in models.items():
        if key in CLASSIC:
            require(entry["project"]["inputs"] == {"base": key}, "unexpected preset input")
        else:
            require(entry["original"] == originals[key], "unexpected preset fingerprint")
    for name, expected in {
        "care_paths": PUBLIC,
        "seven_branches": DIGITAL,
        "seven_results": DIGITAL,
        "relocation_results": DIGITAL,
        "twelve_branches": CLASSIC,
    }.items():
        require(
            set(decode(payload["tamakit/" + name + ".json"])) == expected,
            "unexpected editions in " + name,
        )
    require(set(decode(payload["tamakit/studio_followup.json"])) <= PUBLIC, "unexpected follow-up")
    require(set(decode(payload["games/garden.json"])) == {m.lower() for m in DIGITAL}, "unexpected art")


def check_studio(studio, review):
    """Validate raw catalogues before any editor filtering, then verify every reviewed byte."""
    payload = {name[len(KIT) :]: data for name, data in studio.items() if name.startswith(KIT)}
    check_models(payload)
    refs = {k: v for k, v in studio.items() if k.endswith(".tkmod")}
    require(len(refs) == len(PUBLIC), "unexpected reference count")
    for key in PUBLIC:
        preset = "friends" if key in CLASSIC else "trio"
        fmt = "tamakit-reference/2" if key in CLASSIC else "tamakit-vintage-reference/2"
        token = decode(refs[STUDIO + f"References/{key}-{preset}.tkmod"])
        require(
            token == {"format": fmt, "model": key, "preset": preset, "sha256": SCOPE["originals"][key]},
            "invalid preset reference",
        )

    require(digest(studio[INDEX]) == review["inventory"], "inventory requires independent review")
    inventory = decode(studio[INDEX])
    expected = {k for k in inventory if "!" not in k} | {INDEX}
    require(set(studio) == expected, "missing or unreviewed Studio files")
    require(SCOPE["runtime"].keys() <= studio.keys(), "missing browser runtime")
    for key, data in studio.items():
        require(
            key.startswith(STUDIO)
            and not key.lower().endswith((".bin", ".rom", ".ips", ".tkpet", ".sav", ".patch.json")),
            "private file type",
        )
        if key != INDEX:
            require(digest(data) == inventory[key], "unreviewed contents in " + key)
        if key.endswith((".zip", ".wasm")):
            require(key == BROWSER or SCOPE["runtime"].get(key) == digest(data), "unreviewed runtime")
            continue
        check_text(data, key)
    browser = unzip(studio[BROWSER])
    check_models(browser)
    for name, data in browser.items():
        require(data == payload.get(name), "browser source differs from native source")
    for name, data in payload.items():
        if name.startswith("tamakit/gui/static/") and not name.endswith("/index.html"):
            require(
                data == studio[SITE + name.split("/")[-1]], "published interface differs from source"
            )
    # Both archives are pinned as complete files as well as by member.
    nested = {}
    for key in (BROWSER, SITE + "pyodide/python_stdlib.zip"):
        nested.update({key + "!" + name: digest(data) for name, data in unzip(studio[key]).items()})
    require(nested == {k: v for k, v in inventory.items() if "!" in k}, "nested inventory mismatch")


def source(files):
    review = decode(files["release/review.json"])
    require(decode(files["release/scope.json"]) == SCOPE, "unexpected release policy")
    studio = {}
    for key, data in files.items():
        check_text(key.encode(), "filename")
        if key.startswith(STUDIO):
            studio[key] = data
        elif key in review["files"]:
            require(
                key.endswith(".png") and digest(data) == review["files"][key], "unreviewed screenshot"
            )
        else:
            require(
                key
                in {
                    "LICENSE",
                    ".gitignore",
                    "README.md",
                    "CREDITS.md",
                    "CHANGELOG.md",
                    "release/guard.py",
                    "release/github.py",
                    "release/test_github.py",
                    "release/test_guard.py",
                    "release/hooks/pre-push",
                    "release/scope.json",
                    "release/review.json",
                    ".github/workflows/public.yml",
                }
                or (key.startswith("docs/") and key.endswith(".md")),
                "unreviewed repository path",
            )
            check_text(data, key)
    require(set(review["files"]) <= files.keys(), "missing documentation assets")
    check_studio(studio, review)
    return studio, review


def archive(data, studio, review):
    require(digest(data) == review["archive"], "unreviewed offline ZIP")
    require(unzip(data) == studio, "offline ZIP differs from source")


def distribution(ref, files, studio, review):
    if ref == "gh-pages":
        expected = {k[len(SITE) :]: v for k, v in studio.items() if k.startswith(SITE)}
        expected[".nojekyll"] = b""
        require(files == expected, "hosted files differ from reviewed site")
    elif ref == "downloads":
        v = review["version"]
        filename = f"TamaKit-Studio-{v}.zip"
        key = v + "/" + filename
        require(set(files) == {key, key + ".sha256"}, "unexpected downloads")
        archive(files[key], studio, review)
        require(
            files[key + ".sha256"] == (review["archive"] + "  " + filename + "\n").encode(),
            "checksum mismatch",
        )
    else:
        raise ValueError("unknown distribution branch")


def git(*args, **kwargs):
    return subprocess.check_output(["git", *args], cwd=ROOT, **kwargs)


def snapshot(ref):
    """Read Git objects directly, including ignored files that were force-added."""
    entries = git("ls-tree", "-rzl", ref).split(b"\0")[:-1]
    blobs = {}
    total = 0
    for line in entries:
        meta, path = line.split(b"\t", 1)
        mode, kind, oid, size = meta.split()
        require(mode in (b"100644", b"100755") and kind == b"blob", "link or submodule")
        total += int(size)
        require(total <= MAX_BYTES, "oversized tree")
        blobs[path.decode()] = oid
    stream = io.BytesIO(
        git("cat-file", "--batch", input=b"".join(oid + b"\n" for oid in blobs.values()))
    )
    files = {}
    for name, oid in blobs.items():
        actual, kind, size = stream.readline().split()
        require(actual == oid and kind == b"blob", "invalid Git object")
        files[name] = stream.read(int(size))
        require(stream.read(1) == b"\n", "truncated Git object")
    return files


def checkout():
    files = {}
    total = 0
    for raw in git("ls-files", "--cached", "--others", "--exclude-standard", "-z").split(b"\0")[:-1]:
        name = raw.decode()
        path = ROOT / name
        require(path.is_file() and path.resolve() == path, "missing file or symlink")
        total += path.stat().st_size
        require(total <= MAX_BYTES, "oversized checkout")
        files[name] = path.read_bytes()
    return files


def pre_push():
    baseline = None
    for line in sys.stdin:
        _, new, remote, old = line.split()
        if set(new) == {"0"}:
            continue
        check_text(remote.encode(), "ref name")
        if git("cat-file", "-t", new).strip() == b"tag":
            check_text(git("cat-file", "tag", new), "tag message")
        tip = git("rev-parse", new + "^{commit}").strip().decode()
        if set(old) == {"0"}:
            commits = git("rev-list", tip, "--not", "--remotes=origin")
        else:
            commits = git("rev-list", tip, "^" + old)
        for commit in dict.fromkeys([tip, *commits.decode().splitlines()]):
            check_text(git("log", "-1", "--format=%B", commit), "commit message")
            files = snapshot(commit)
            if remote in ("refs/heads/gh-pages", "refs/heads/downloads"):
                if baseline is None:
                    baseline = source(snapshot("refs/heads/main"))
                distribution(remote.split("/")[-1], files, *baseline)
            else:
                source(files)


def build(inputs, dest, studio, review):
    require(not dest.exists(), "destination already exists")
    with tempfile.TemporaryDirectory() as tmp:
        candidate = Path(tmp, "candidate.zip")
        # Use only the verified snapshot, even with an unrelated private tree nearby.
        for name, content in studio.items():
            path = Path(tmp, name)
            require(path.resolve() == path and Path(tmp) in path.parents, "unsafe build path")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        work = Path(tmp, KIT)
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([".", "tests"]), PYTHONNOUSERSITE="1")
        subprocess.run(["make", "-C", "emu"], cwd=work, env=env, check=True)
        runner = [sys.executable, "-B"]
        for test in ("public", "verify_local"):
            subprocess.run(
                [*runner, "tests/" + test + ".py", str(inputs.resolve())], cwd=work, env=env, check=True
            )
        subprocess.run(
            [*runner, "-m", "tools.repack", str(inputs.resolve()), str(candidate)],
            cwd=work,
            env=env,
            check=True,
        )
        data = candidate.read_bytes()
        archive(data, studio, review)
        with dest.open("xb") as out:
            out.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pre-push", action="store_true")
    parser.add_argument("--ref", help="verify a specific Git snapshot instead of the checkout")
    parser.add_argument("--notes", type=Path)
    parser.add_argument("--zip", type=Path)
    parser.add_argument("--build", nargs=2, type=Path, metavar=("INPUTS", "OUTPUT"))
    parser.add_argument("--distribution", choices=["downloads", "gh-pages"], action="append", default=[])
    args = parser.parse_args()
    if args.pre_push:
        pre_push()
    else:
        studio, review = source(snapshot(args.ref) if args.ref else checkout())
        if args.notes:
            check_text(args.notes.read_bytes(), "release notes")
        if args.zip:
            archive(args.zip.read_bytes(), studio, review)
        for ref in args.distribution:
            distribution(ref, snapshot("refs/heads/" + ref), studio, review)
        if args.build:
            build(*args.build, studio, review)
    print("Public release check passed", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, BadZipFile, subprocess.CalledProcessError) as error:
        sys.exit("Public release blocked: " + str(error))
