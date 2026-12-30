"""Exercise GitHub release controls without making network requests."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import github as gh


class Controls(unittest.TestCase):
    def test_active_checks_from_actions_on_every_target(self):
        self.assertEqual(set(gh.CONTEXT), {"main", "downloads", "gh-pages", "tags"})
        for key in gh.CONTEXT:
            desired = gh.ruleset(key)
            gh.verify(desired, desired, True)
            for change in (
                {"enforcement": "disabled"},
                {"bypass_actors": [{"actor_id": 1}]},
                {"rules": []},
                {"conditions": {}},
            ):
                with self.subTest(key=key, change=change), self.assertRaises(ValueError):
                    gh.verify(dict(desired, **change), desired, True)
            for field in ("integration_id", "context"):
                bad = gh.ruleset(key)
                check = bad["rules"][-1]["parameters"]["required_status_checks"][0]
                check[field] = None
                with self.assertRaises(ValueError):
                    gh.verify(bad, desired, True)

    def test_unchecked_creation(self):
        actual = gh.ruleset("tags")
        actual["rules"][-1]["parameters"]["do_not_enforce_on_create"] = True
        with self.assertRaises(ValueError):
            gh.verify(actual, gh.ruleset("tags"), True)

    def test_remote_contents(self):
        blob = {"type": "blob", "mode": "100644", "sha": gh.blob_id(b"ok"), "path": "file"}
        files = {"file": b"ok"}
        gh.verify_tree({"truncated": False, "tree": [blob]}, files)
        for items in (
            [],
            [blob, dict(blob, path="extra")],
            [dict(blob, mode="120000")],
            [dict(blob, sha="wrong")],
        ):
            with self.assertRaises(ValueError):
                gh.verify_tree({"truncated": False, "tree": items}, files)
        with self.assertRaises(ValueError):
            gh.verify_tree({"truncated": True, "tree": [blob]}, files)

    @patch.object(gh, "api")
    def test_no_writes_if_not_authorized(self, api):
        env = {
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REPOSITORY": gh.REPO,
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_SHA": gh.g.git("rev-parse", "HEAD").decode().strip(),
            "CONFIRM_VERSION": "1.0.0",
        }
        for k in env:
            with patch.dict(os.environ, {**env, k: "wrong"}), self.assertRaises(ValueError):
                gh.publish("1.0.0", {}, {})
        api.assert_not_called()
        api.return_value = []
        with patch.dict(os.environ, env), self.assertRaisesRegex(ValueError, "missing"):
            gh.publish("1.0.0", {}, {})
        self.assertEqual(len(api.call_args_list), 1)
        self.assertEqual(len(api.call_args.args), 1)

    def test_publication_order(self):
        sha = gh.g.git("rev-parse", "HEAD").decode().strip()
        env = {
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REPOSITORY": gh.REPO,
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_SHA": sha,
            "CONFIRM_VERSION": "1.0.0",
        }
        events = []
        refs = dict(main=sha, downloads="old", **{"gh-pages": "old"})

        def mock_api(path, body=None, method="POST"):
            if path.startswith("git/ref/heads/"):
                return {"object": {"sha": refs[path.split("/")[-1]]}}
            if path.startswith("git/matching-refs/"):
                return []
            events.append(path)
            if path.startswith("git/refs/heads/"):
                self.assertIs(body["force"], False)
                refs[path.split("/")[-1]] = body["sha"]
            if path == "git/refs":
                return {"object": {"sha": body["sha"]}}
            if path == "releases":
                return {"html_url": "verified fixture"}

        with (
            patch.dict(os.environ, env),
            patch.object(gh, "protections"),
            patch.object(gh, "api", mock_api),
            patch.object(gh, "notes", return_value="checked"),
            patch.object(gh, "prepare") as prepare,
        ):
            artifacts = {"downloads": {}, "gh-pages": {}}
            prepare.side_effect = [("old", "download"), ValueError("invalid site")]
            with self.assertRaisesRegex(ValueError, "invalid site"):
                gh.publish("1.0.0", {}, artifacts)
            self.assertEqual(events, [])
            prepare.side_effect = [("old", "download"), ("old", "site")]
            gh.publish("1.0.0", {}, artifacts)
            self.assertEqual(
                events,
                [
                    "statuses/download",
                    "git/refs/heads/downloads",
                    "statuses/site",
                    "git/refs/heads/gh-pages",
                    "pages/builds",
                    "statuses/" + sha,
                    "git/refs",
                    "releases",
                ],
            )


if __name__ == "__main__":
    unittest.main()
