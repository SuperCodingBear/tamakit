#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Package the app for THIS computer's system (run it on Windows, macOS or Linux; it builds for the system it runs on).

    python3 tools/build_desktop.py          -> dist/TamaKit/ (a folder with the TamaKit program; zip it to share)

Needs: Python 3.10+, `pip install pyinstaller` (and `pip install pywebview` for a native window; without it the app
opens in a Chrome / Edge app window), and a C compiler for the emulator (Windows: MinGW-w64 `gcc`; macOS: Xcode
command-line tools; Linux: gcc). The package holds no ROMs: users put theirs in ~/TamaKit/roms.
"""
import os, shutil, subprocess, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXE = '.exe' if os.name == 'nt' else ''


def main():
    emu = os.path.join(REPO, 'build', 'emu', 'tamacov' + EXE)
    live = os.path.join(REPO, 'build', 'emu', 'tamalive' + EXE)          # live play in the app (TamaTool's tamalib)
    if not os.path.exists(emu) or not os.path.exists(live):
        print('building the emulator ...')
        if shutil.which('make'): subprocess.check_call(['make', '-C', os.path.join(REPO, 'emu')])
        else:
            os.makedirs(os.path.dirname(emu), exist_ok=True)
            src = [os.path.join(REPO, 'emu', f) for f in os.listdir(os.path.join(REPO, 'emu')) if f.endswith('.c')]
            subprocess.check_call(['gcc', '-O2', '-DCOV', '-o', emu] + src)
            ref = os.path.join(REPO, 'tools', 'tamatool_ref')
            subprocess.check_call(['gcc', '-O2', '-I' + ref, '-I' + os.path.join(ref, 'lib'), '-o', live, os.path.join(ref, 'live.c')]
                                  + [os.path.join(ref, 'lib', f) for f in ('tamalib.c', 'cpu.c', 'hw.c')])
    sep = os.pathsep
    data = [('tamakit/gui/static', 'tamakit/gui/static'), ('tamakit/data', 'tamakit/data'), ('legacy', 'legacy'),
            ('games', 'games'), ('projects', 'projects'), ('docs', 'docs'),
            ('emu/cpu.c', 'emu')]                                  # legacy/dis.py reads the opcode table from it
    args = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--name', 'TamaKit', '--onedir',
            '--distpath', os.path.join(REPO, 'dist'), '--workpath', os.path.join(REPO, 'build', 'pyinstaller'),
            '--specpath', os.path.join(REPO, 'build', 'pyinstaller'), '--collect-submodules', 'tamakit',
            '--add-binary', f'{emu}{sep}build/emu', '--add-binary', f'{live}{sep}build/emu']
    for s, d in data: args += ['--add-data', f'{os.path.join(REPO, s)}{sep}{d}']
    if sys.platform == 'darwin': args.append('--windowed')
    args.append(os.path.join(REPO, 'tools', 'tamakit_app.py'))
    subprocess.check_call(args, cwd=REPO)
    print('done:', os.path.join(REPO, 'dist', 'TamaKit'))


if __name__ == '__main__':
    main()
