"""Launch the native backend from an extracted Studio distribution."""

from pathlib import Path
import argparse
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roms", type=Path, default=root / "roms")
    parser.add_argument("--workspace", type=Path, default=root / "workspace")
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    src = root / "TamaKit"
    if not (src / "emu/Makefile").is_file():
        parser.error("Extract the whole Studio distribution first.")
    args.roms.mkdir(exist_ok=True, parents=True)
    args.workspace.mkdir(exist_ok=True, parents=True)
    try:
        subprocess.run(["make", "-C", "emu"], cwd=src, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        parser.error(
            "The native emulator needs Make and GCC. Start-TamaKit.py runs the browser edition."
        )
    import webbrowser

    sys.path.insert(0, str(src))
    from tamakit.gui import server

    server.serve(
        0,
        str(args.workspace.resolve()),
        str(args.roms.resolve()),
        None if args.no_open else webbrowser.open,
    )


if __name__ == "__main__":
    main()
