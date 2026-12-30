"""Negative tests use synthetic data only. No private files are required."""

import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guard as g


def packed(entries):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return buffer.getvalue()


class Boundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = g.checkout()
        cls.studio, cls.review = g.source(cls.files)

    def test_reject_extra_file_even_when_named_like_data(self):
        for name in ("local.bin", "notes.json", "docs/extra.md", "TamaKit-Studio/site/cache.dat"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                g.source({**self.files, name: bytes(16384)})

    def test_policy_and_catalogue_are_independent(self):
        with self.assertRaisesRegex(ValueError, "registry"):
            g.check_studio({**self.studio, g.KIT + "tamakit/policy.py": b"PUBLIC = False"}, self.review)
        key = g.KIT + "tamakit/studio_catalog.json"
        data = g.decode(self.studio[key])
        data["models"]["unknown"] = {}
        with self.assertRaisesRegex(ValueError, "Growth Lab"):
            g.check_studio({**self.studio, key: json.dumps(data).encode()}, self.review)

    def test_reference_cannot_swap_input(self):
        key = g.STUDIO + "References/P1J-friends.tkmod"
        data = dict(g.decode(self.studio[key]), sha256="0" * 64)
        with self.assertRaisesRegex(ValueError, "preset reference"):
            g.check_studio({**self.studio, key: json.dumps(data).encode()}, self.review)

    def test_nested_browser_even_with_refreshed_inventory(self):
        content = g.unzip(self.studio[g.BROWSER])
        content["local.bin"] = bytes(12288)
        altered = dict(self.studio)
        altered[g.BROWSER] = packed(content)
        inventory = g.decode(altered[g.INDEX])
        inventory[g.BROWSER] = g.digest(altered[g.BROWSER])
        inventory[g.BROWSER + "!local.bin"] = g.digest(content["local.bin"])
        altered[g.INDEX] = json.dumps(inventory).encode()
        with self.assertRaisesRegex(ValueError, "independent review"):
            g.check_studio(altered, self.review)
        with self.assertRaisesRegex(ValueError, "browser source"):
            g.check_studio(altered, dict(self.review, inventory=g.digest(altered[g.INDEX])))

    def test_release_notes_cannot_carry_encoded_images(self):
        with self.assertRaisesRegex(ValueError, "embedded binary"):
            g.check_text(b"A" * 16384, "release notes")

    def test_runtime_cannot_be_replaced_by_an_inventory_edit(self):
        altered = dict(self.studio)
        key = g.SITE + "live.wasm"
        altered[key] = bytes(16384)
        inventory = g.decode(altered[g.INDEX])
        inventory[key] = g.digest(altered[key])
        altered[g.INDEX] = json.dumps(inventory).encode()
        with self.assertRaisesRegex(ValueError, "runtime"):
            g.check_studio(altered, dict(self.review, inventory=g.digest(altered[g.INDEX])))

    def test_notes_and_guides(self):
        with patch.object(g, "DENIED", {g.digest(b"testedition")}):
            with self.assertRaisesRegex(ValueError, "excluded edition"):
                g.check_text(b"New TestEdition!", "release notes")
            with self.assertRaisesRegex(ValueError, "excluded edition"):
                g.source({**self.files, "docs/test.md": b"TestEdition"})

    def test_unreviewed_archive_or_site(self):
        with self.assertRaisesRegex(ValueError, "hosted"):
            g.distribution("gh-pages", {"kit.zip": packed({"test": b""})}, self.studio, self.review)
        with self.assertRaisesRegex(ValueError, "downloads"):
            g.distribution("downloads", {"extra.zip": b""}, self.studio, self.review)
        data = packed({"test": b""})
        with self.assertRaisesRegex(ValueError, "offline ZIP"):
            g.archive(data, self.studio, self.review)
        with self.assertRaisesRegex(ValueError, "differs"):
            g.archive(data, self.studio, dict(self.review, archive=g.digest(data)))

    def test_intermediate_commit_is_checked(self):
        bad = {**self.files, "private.bin": b"sample"}

        def git(*cmd):
            return {"rev-parse": b"good", "rev-list": b"good\nbad\n", "log": b"", "cat-file": b"commit"}[
                cmd[0]
            ]

        with (
            patch.object(g, "git", git),
            patch.object(g, "snapshot", lambda ref: bad if ref == "bad" else self.files),
            patch.object(sys, "stdin", io.StringIO("HEAD good refs/heads/main old\n")),
            self.assertRaisesRegex(ValueError, "repository path"),
        ):
            g.pre_push()


if __name__ == "__main__":
    unittest.main()
