#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Make the Windows folder from a clean checkout, on Linux, with MinGW (apt install gcc-mingw-w64-x86-64):
TamaKit.exe (launcher, tools/win/launcher.c), build/emu/{tamacov,tamalive,tamaref}.exe, and the kit's sources, zipped as
dist/TamaKit-windows.zip. The app itself runs on the user's Python 3.10+ (or python\\ placed next to TamaKit.exe).
usage: python3 tools/win/build_windows.py [OUT.zip]"""
import os, shutil, subprocess, sys, tempfile, zipfile
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CC = ['x86_64-w64-mingw32-gcc', '-O2', '-static']
def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'dist', 'TamaKit-windows.zip'))
    tmp = tempfile.mkdtemp(prefix='tkwin_'); top = os.path.join(tmp, 'TamaKit')
    subprocess.check_call(['git', '-C', REPO, 'archive', '--format=tar', '--prefix=TamaKit/', '-o', os.path.join(tmp, 'src.tar'), 'HEAD'])
    shutil.unpack_archive(os.path.join(tmp, 'src.tar'), tmp)
    commit = subprocess.run(['git', '-C', REPO, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
    open(os.path.join(top, 'VERSION.txt'), 'w').write(f'TamaKit {commit}\n')
    emu, ref, win = os.path.join(top, 'emu'), os.path.join(top, 'tools', 'tamatool_ref'), os.path.join(top, 'tools', 'win')
    be = os.path.join(top, 'build', 'emu'); os.makedirs(be)
    subprocess.check_call(CC + ['-DCOV', '-o', os.path.join(be, 'tamacov.exe')] + [os.path.join(emu, f) for f in ('main.c', 'tamalib.c', 'cpu.c', 'hw.c')])
    lib = [os.path.join(ref, 'lib', f) for f in ('tamalib.c', 'cpu.c', 'hw.c')]
    for name, src in (('tamalive', 'live.c'), ('tamaref', 'ref.c')):
        subprocess.check_call(CC + ['-I' + ref, '-I' + os.path.join(ref, 'lib'), '-o', os.path.join(be, name + '.exe'), os.path.join(ref, src)] + lib)
    res = os.path.join(tmp, 'tamakit.res')
    subprocess.check_call(['x86_64-w64-mingw32-windres', os.path.join(win, 'tamakit.rc'), '-O', 'coff', '-o', res], cwd=win)
    subprocess.check_call(CC + ['-mwindows', '-o', os.path.join(top, 'TamaKit.exe'), os.path.join(win, 'launcher.c'), res, '-lurlmon'])
    shutil.copy(os.path.join(top, 'docs', 'WINDOWS.md'), os.path.join(top, 'HOW TO USE.md'))
    os.makedirs(os.path.join(top, 'roms'), exist_ok=True)
    open(os.path.join(top, 'roms', 'PUT YOUR ROMS HERE.txt'), 'w').write('Copy your own Tamagotchi P1 / P2 ROM dumps (.bin) into this folder, or open them from the app.\n')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out): os.remove(out)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for d, _, fs in os.walk(top):
            for f in fs:
                p = os.path.join(d, f); z.write(p, os.path.relpath(p, tmp))
    shutil.rmtree(tmp); print(out)
if __name__ == '__main__': main()
