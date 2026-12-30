# Public release checks

The public build accepts [seven originals](EDITIONS.md). The release checks live outside the editor package. They do not change how a separate development copy recognizes or builds pets.

## Before pushing

Run these commands from the main checkout with Python 3.10 or newer.

```sh
python3 -I release/guard.py
python3 -I release/test_guard.py
```

The first command checks the working tree, including new files that Git would add. Use `--ref HEAD` to check the last commit instead. To enable the pre-push check in a new clone, run the following from the main checkout and keep that checkout available to any linked worktrees. If you already use Git hooks, call the script from your existing pre-push hook instead.

```sh
git config --local core.hooksPath "$PWD/release/hooks"
```

The hook checks outgoing Git objects, including intermediate commits and force-added files, before upload. It also compares the `gh-pages` and `downloads` branches with the reviewed local `main` tree. Commit the reviewed source on main first. Git hooks are local and can be bypassed. Direct uploads, edits in the GitHub web interface and pushes from other clones do not run this hook.

## Preparing a release

1. Review the changes to the editor, documentation, library, help, Growth Lab, presets and site. Confirm the same edition list in each. The public policy in `release/scope.json` is independent of the application. It pins the input fingerprints and registry files. It also holds one-way checks for known incompatible names and identifiers. Never add private names or private examples to tests or documentation.
2. Build a candidate outside the checkout using the [private verification procedure](DEVELOPER.md). The package inventory is a reviewed list of file names and hashes. Never populate it by collecting an entire working folder.
3. For a changed package, review the expanded archive and inventory diff. Record the SHA-256 of `TamaKit-Studio/TamaKit/tools/approved.json`, the complete ZIP and its version in `release/review.json`. A change to a registry or the edition list requires a separate policy review. Review screenshots visually before updating their hashes.
4. From the main checkout, run the command below with a new output path. Keep input files, candidate files and notes outside Git. This requires Make, GCC and the original local inputs.

```sh
python3 -I release/guard.py --notes /path/to/notes.md --build /path/to/inputs /path/to/output.zip
```

The command builds the emulator in a temporary copy, tests input handling and all reference builds, runs the package and provenance checks, and verifies the finished ZIP against the reviewed source before writing the output. Missing inputs, changed fingerprints, unlisted files and stale browser code stop the build.

5. Stage the site and download in their own worktrees. The site must equal `TamaKit-Studio/site/` plus an empty `.nojekyll`. The download branch contains only the versioned ZIP and its SHA-256 file. Check both local branches and the exact release notes before pushing or creating a release.

```sh
python3 -I release/guard.py --ref main --distribution gh-pages --distribution downloads --zip /path/to/output.zip --notes /path/to/notes.md
```

The checks catch known identifiers and unexpected bytes. They cannot establish ownership, interpret arbitrary screenshots or replace review of changes to the policy itself.

## GitHub enforcement

Open a pull request to `main`. The `public-scope` job checks the proposed merge, rebuilds the offline ZIP from the reviewed files, compares its SHA-256, checks the browser files and validates the release notes. It needs no local cartridges. Keep the local hook enabled. A pull request or a new branch in a public repository is already visible before GitHub runs checks.

Repository rulesets enforce the following boundaries when active.

| Target | Required GitHub Actions status | Additional restrictions |
| --- | --- | --- |
| `main` | `public-scope` | Up-to-date pull request, no force push or deletion |
| `gh-pages` | `public-site` | Checked site commit, no force push or deletion |
| `downloads` | `public-download` | Checked ZIP and checksum commit, no force push or deletion |
| All tags | `public-release` | Check on creation, no moves or deletion |

Use `python3 -I release/github.py status` with GitHub CLI to inspect the server rules. A repository administrator can run `python3 -I release/github.py install` to create missing rules and verify the empty bypass lists. It stops on a conflicting definition. The `export` command writes four ruleset JSON files in the current directory for import in Settings → Rules → Rulesets. Run it outside the checkout. Review the bypass lists in Settings since read-only tokens may not see them.

### Publishing from main

1. Complete the local checks above. Put the new version first in the changelog using the existing heading format. The publisher uses that section and the creator notice in the README for the release notes.
2. Merge the checked pull request. In **Actions → Public release checks → Run workflow**, select `main`. A blank version runs verification only. Enter the exact new version from `release/review.json` to publish.
3. The write job runs only after verification. It rechecks the files and active rules, rejects an existing tag, verifies both remote trees, and approves only their exact commits before moving either branch. It requests a Pages build and creates a tag and release with a download link pinned to the verified commit.
4. Check the Pages deployment, release links and downloaded checksum. Update version-specific README links through a checked pull request. GitHub performs publication in separate operations. If interrupted, inspect the branch tips, Pages build and tag before retrying. Never move an existing tag.

Limit write access to trusted maintainers. GitHub rulesets govern Git references. They cannot inspect an attachment or text someone adds directly in the Releases interface, prevent administrators from changing rules, or guarantee that a proposed workflow change is safe. Review changes to the workflow and release policy carefully. Publish through the checked workflow and keep local input files off GitHub.
