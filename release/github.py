"""GitHub rules and checked publication for the public TamaKit repository."""

import argparse
import base64
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guard as g
from guard import require

REPO = "SuperCodingBear/tamakit"
ACTIONS = 15368
CONTEXT = {
    "main": "public-scope",
    "gh-pages": "public-site",
    "downloads": "public-download",
    "tags": "public-release",
}


def ruleset(ref):
    tags = ref == "tags"
    checks = {
        "strict_required_status_checks_policy": ref == "main",
        "do_not_enforce_on_create": False,
        "required_status_checks": [{"context": CONTEXT[ref], "integration_id": ACTIONS}],
    }
    rules = [{"type": "deletion"}, {"type": "update" if tags else "non_fast_forward"}]
    if ref == "main":
        rules.append(
            {
                "type": "pull_request",
                "parameters": {
                    "required_approving_review_count": 0,
                    "dismiss_stale_reviews_on_push": False,
                    "require_code_owner_review": False,
                    "require_last_push_approval": False,
                    "required_review_thread_resolution": False,
                },
            }
        )
    rules.append({"type": "required_status_checks", "parameters": checks})
    return {
        "name": "TamaKit checked " + ("merges" if ref == "main" else ref),
        "enforcement": "active",
        "target": "tag" if tags else "branch",
        "bypass_actors": [],
        "conditions": {
            "ref_name": {"include": ["~ALL" if tags else "refs/heads/" + ref], "exclude": []}
        },
        "rules": rules,
    }


def api(path, body=None, method="POST"):
    args = ["gh", "api", f"repos/{REPO}/{path}"]
    data = None
    if body is not None:
        args.extend(["--method", method, "--input", "-"])
        data = json.dumps(body).encode()
    output = subprocess.check_output(args, input=data)
    return json.loads(output) if output else None


def verify(rule, expected, admin):
    for key in ("name", "target", "conditions", "enforcement"):
        require(rule.get(key) == expected[key], "wrong " + key + " for " + expected["name"])
    # GitHub omits bypass_actors for read-only callers.
    if admin or "bypass_actors" in rule:
        require(rule.get("bypass_actors") == [], "unexpected bypass permission")
    actual = {r["type"]: r.get("parameters", {}) for r in rule["rules"]}
    for r in expected["rules"]:
        kind = r["type"]
        require(kind in actual, "missing " + kind)
        for key, value in r.get("parameters", {}).items():
            if key == "do_not_enforce_on_create" and key not in actual[kind]:
                continue  # GitHub defaults to enforcing on creation
            require(actual[kind].get(key) == value, "incorrect " + key + " for " + expected["name"])


def protections(install=False):
    existing = api("rulesets?includes_parents=false&per_page=100")
    require(len(existing) < 100, "too many rulesets to check safely")
    for ref in CONTEXT:
        desired = ruleset(ref)
        matches = [r for r in existing if r["name"] == desired["name"]]
        if not matches and install:
            matches = [api("rulesets", desired)]
        require(len(matches) == 1, "missing or ambiguous ruleset: " + desired["name"])
        verify(api("rulesets/" + str(matches[0]["id"])), desired, install)
        print("Verified", desired["name"])


def package(files):
    studio, review = g.source(files)
    v = review["version"]
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", v), "invalid version")
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        for name, data in sorted(studio.items()):
            entry = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data, compress_type=ZIP_DEFLATED)
    filename = f"TamaKit-Studio-{v}.zip"
    key = v + "/" + filename
    downloads = {
        key: buf.getvalue(),
        key + ".sha256": (review["archive"] + "  " + filename + "\n").encode(),
    }
    web = {k[len(g.SITE) :]: data for k, data in studio.items() if k.startswith(g.SITE)}
    web[".nojekyll"] = b""
    artifacts = {"downloads": downloads, "gh-pages": web}
    for branch, tree in artifacts.items():
        g.distribution(branch, tree, studio, review)
    print("Verified site and ZIP", review["archive"])
    return v, artifacts


def notes(files, v, commit):
    section = files["CHANGELOG.md"].decode().split("\n## ")[1]
    heading, changes = section.split("\n", 1)
    require(
        heading == f"[TamaKit Studio {v}](https://github.com/{REPO}/releases/tag/{v})"
        and changes.strip(),
        "missing change notes",
    )
    notice = next(
        line for line in files["README.md"].decode().splitlines() if line.startswith("> I’m Skrunkly")
    )
    url = f"https://raw.githubusercontent.com/{REPO}/{commit}/{v}/TamaKit-Studio-{v}.zip"
    link = f"https://github.com/{REPO}/tree/{v}/"
    changes = changes.replace("](docs/", "](" + link + "docs/").replace(
        "](TamaKit-Studio/", "](" + link + "TamaKit-Studio/"
    )
    body = (
        f"[Open Studio](https://supercodingbear.github.io/tamakit/) · [Download {v}]({url}) · [SHA-256]({url}.sha256)\n\n"
        + changes.strip()
        + "\n\n"
        + notice
        + "\n"
    )
    g.check_text(body.encode(), "release notes")
    return body


def blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def verify_tree(tree, files):
    require(not tree["truncated"], "truncated Git tree")
    actual = {}
    for item in tree["tree"]:
        if item["type"] == "tree":
            continue
        require(item["type"] == "blob" and item["mode"] in ("100644", "100755"), "unsafe Git entry")
        actual[item["path"]] = item["sha"]
    require(actual == {k: blob_id(v) for k, v in files.items()}, "unexpected distribution contents")


def head(branch):
    return api("git/ref/heads/" + branch)["object"]["sha"]


def prepare(branch, files, version):
    parent = head(branch)
    if branch == "gh-pages":
        site = g.git("rev-parse", "HEAD:" + g.SITE.rstrip("/")).decode().strip()
        payload = {
            "base_tree": site,
            "tree": [{"path": ".nojekyll", "mode": "100644", "type": "blob", "content": ""}],
        }
    else:
        entries = []
        for name, data in files.items():
            blob = api("git/blobs", {"content": base64.b64encode(data).decode(), "encoding": "base64"})
            require(blob["sha"] == blob_id(data), "uploaded blob differs")
            entries.append({"path": name, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        payload = {"tree": entries}
    tree = api("git/trees", payload)["sha"]
    verify_tree(api(f"git/trees/{tree}?recursive=1"), files)
    result = api(
        "git/commits",
        {"tree": tree, "parents": [parent], "message": f"TamaKit Studio {version} {branch}"},
    )
    require(
        result["tree"]["sha"] == tree and [p["sha"] for p in result["parents"]] == [parent],
        "wrong commit",
    )
    return parent, result["sha"]


def approve(branch, sha):
    api(
        "statuses/" + sha,
        {
            "state": "success",
            "context": CONTEXT[branch],
            "description": "Verified public Studio distribution",
        },
    )


def publish(version, files, artifacts):
    sha = g.git("rev-parse", "HEAD").decode().strip()
    require(
        os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.environ.get("GITHUB_REPOSITORY") == REPO
        and os.environ.get("GITHUB_REF") == "refs/heads/main"
        and os.environ.get("GITHUB_SHA") == sha
        and os.environ.get("CONFIRM_VERSION") == version,
        "requires a manual main run with the reviewed version",
    )
    protections()
    require(head("main") == sha, "main changed")
    require(not api("git/matching-refs/tags/" + version), "release tag already exists or overlaps")
    commits = {branch: prepare(branch, fileset, version) for branch, fileset in artifacts.items()}
    body = notes(files, version, commits["downloads"][1])
    require(
        head("main") == sha and all(head(b) == old for b, (old, new) in commits.items()),
        "branch changed",
    )
    for branch, (_, new) in commits.items():
        approve(branch, new)
        api("git/refs/heads/" + branch, {"sha": new, "force": False}, "PATCH")
        require(head(branch) == new, "unexpected remote commit")
    # Pushes using the Actions token do not automatically rebuild branch-based Pages.
    api("pages/builds", {})
    require(head("main") == sha, "main changed")
    approve("tags", sha)
    tag = api("git/refs", {"ref": "refs/tags/" + version, "sha": sha})
    require(tag["object"]["sha"] == sha, "wrong release target")
    result = api(
        "releases",
        {
            "tag_name": version,
            "target_commitish": sha,
            "name": "TamaKit Studio " + version,
            "body": body,
        },
    )
    print(result["html_url"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["verify", "install", "status", "export", "publish"])
    args = parser.parse_args()
    if args.action == "export":
        for ref in CONTEXT:
            Path("tamakit-" + ref + ".json").write_text(json.dumps(ruleset(ref), indent=2) + "\n")
    elif args.action in ("install", "status"):
        protections(args.action == "install")
    else:
        files = g.snapshot("HEAD")
        version, artifacts = package(files)
        notes(files, version, "0" * 40)
        if args.action == "publish":
            publish(version, files, artifacts)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, subprocess.CalledProcessError) as e:
        sys.exit("Blocked: " + str(e))
