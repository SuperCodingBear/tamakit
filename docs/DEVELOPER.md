# Working on Studio

The [Studio folder](../TamaKit-Studio/) mirrors the offline distribution. Use [the launcher](USER_GUIDE.md) for a browser session or [the native backend](../TamaKit-Studio/README.md#optional-native-backend) for source changes. Run Python tests from `TamaKit-Studio/TamaKit`. Keep all original files and workspaces outside the checkout.

| Location under TamaKit-Studio | Purpose |
| --- | --- |
| `TamaKit/tamakit/policy.py` | Supported original editions |
| `TamaKit/tamakit/gui/` | Native routes, help and web interface |
| `TamaKit/tamakit/compiler.py` | P1/P2 project compilation |
| `TamaKit/tamakit/digimon.py` | Digital Monster layout and rules |
| `TamaKit/tests/` | Local and browser regression tests |
| `site/` | Self-contained browser distribution |
| `References/` | Preset identifiers |

Browser source changes need a matching packaged copy. Editing a Python file in the source tree alone leaves the copy inside `site/kit.zip` unchanged. The reviewed inventory covers nested files. Repacking rejects unreviewed changes.

## Verify or rebuild the archive privately

The following commands use a POSIX shell in the TamaKit source folder. Set the two paths to a directory with all seven exact inputs as .bin files and to the original ZIP. Tests work on temporary copies. An optional second output directory for verify_local.py retains private ROMs.

```sh
export PYTHONPATH=.:tests
export TAMAKIT_ROMS=/path/to/private/inputs
export ARCHIVE=/path/to/TamaKit-Studio-2.15.2.zip
make -C emu
python3 -m tools.release_check "$TAMAKIT_ROMS" "$ARCHIVE"
python3 tests/contamination.py "$TAMAKIT_ROMS"
python3 tests/sharing.py "$TAMAKIT_ROMS"
python3 tests/public.py "$TAMAKIT_ROMS"
python3 tests/creations.py "$TAMAKIT_ROMS"
python3 tests/boundary.py "$TAMAKIT_ROMS"
TAMAKIT_AUDIT=1 python3 tests/verify_local.py "$TAMAKIT_ROMS"
python3 tests/isolated.py "$TAMAKIT_ROMS"
python3 -m tools.inventory "$ARCHIVE"
python3 -m tools.repack "$TAMAKIT_ROMS" /path/to/new-copy.zip
```

Browser tests use Node, Playwright and Chromium on a disposable local profile. Run tests/browser.cjs and tests/branches.cjs with the browser launcher's local URL as their argument. Run tests/workshop.cjs against either launcher. Run tests/share_ui.cjs and tests/studio.cjs against a disposable native workspace with all seven inputs. Growth Lab distinguishes recorded decisions from controlled probes.

The checks verify package integrity and screen for known matches. They cannot establish authorship or detect every possible transformation.

See the [public release checklist](RELEASE.md) before packaging or pushing a release.
