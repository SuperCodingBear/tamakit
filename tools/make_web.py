#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Build TamaKit's web version: the whole app as a static site (GitHub Pages or any web server), running in the browser.

usage: python3 tools/make_web.py SRC OUTDIR [--source URL]   (URL: where the source is published, named in THIRD_PARTY.md)
  SRC     a TamaKit tree to build from: the public export (tools/make_public.py) for the public site
  OUTDIR  the site, ready to publish as it is

How it works (docs/WEB.md):
- Python (Pyodide, run in the page's worker) runs the kit itself, unchanged: SRC's tamakit/, legacy/, games/,
  projects/ and emu/ (the disassembler reads emu/cpu.c) packed as kit.zip.
- The emulators are the same C code compiled to WebAssembly with Zig (pip install ziglang):
  tamacov.wasm is emu/ (the checks; tamakit/emu.py calls it through the page's tamakitEmu), live.wasm is
  web/live.c on TamaTool's own tamalib (live play).
- Pyodide and the WASI shim come from npm (MPL-2.0 and MIT / Apache-2.0); the site hosts its own copy.
- The page is the desktop app's own page (tamakit/gui/static); web/bridge.js loads its scripts once the kit is ready.
  web/sw.js (a service worker) answers the page's /api/... requests by asking the bridge: play/... runs live.wasm in
  the page, everything else runs tamakit.gui.server.route() in Pyodide (web/worker.js), as the desktop server does.
- Nothing is uploaded: the visitor's ROM files and projects are kept in their browser (IndexedDB)."""
import os, re, shutil, subprocess, sys, zipfile, json
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEPS = os.path.join(REPO, 'build', 'webdeps')
WEBFILES = ['bridge.js', 'sw.js', 'worker.js', 'emu-bridge.mjs']
PYODIDE = ['pyodide.mjs', 'pyodide.asm.mjs', 'pyodide.asm.wasm', 'python_stdlib.zip', 'pyodide-lock.json']


def sh(*a, **k): subprocess.run(a, check=True, **k)


def deps():
    if not os.path.exists(os.path.join(DEPS, 'node_modules', 'pyodide')):
        os.makedirs(DEPS, exist_ok=True)
        if not os.path.exists(os.path.join(DEPS, 'package.json')): open(os.path.join(DEPS, 'package.json'), 'w').write('{"private": true}\n')
        sh('npm', 'install', '--silent', '--no-audit', '--no-fund', 'pyodide@314.0.8', '@bjorn3/browser_wasi_shim@0.4', cwd=DEPS)
    return os.path.join(DEPS, 'node_modules')


def cc(out, srcs, *flags):
    sh(sys.executable, '-m', 'ziglang', 'cc', '-target', 'wasm32-wasi', '-O2', '-s', *flags, '-o', out, *srcs)


def pack(src, out):
    n = 0
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for top in ('tamakit', 'legacy', 'games', 'projects', 'emu'):
            for d, _, fs in os.walk(os.path.join(src, top)):
                if '__pycache__' in d or os.sep + 'gui' + os.sep + 'static' in d + os.sep: continue
                for f in fs:
                    if not f.endswith('.pyc'): z.write(os.path.join(d, f), os.path.relpath(os.path.join(d, f), src)); n += 1
    return n


def main():
    args = sys.argv[1:]; source = ''
    if '--source' in args: i = args.index('--source'); source = args[i + 1]; del args[i:i + 2]   # where the site's source is published
    if len(args) != 2: print(__doc__); sys.exit(2)
    src, out = map(os.path.abspath, args)
    if os.path.exists(out): shutil.rmtree(out)
    os.makedirs(os.path.join(out, 'pyodide')); nm = deps()
    static = os.path.join(src, 'tamakit', 'gui', 'static')
    for f in os.listdir(static):                                   # the app's own page
        if os.path.isfile(os.path.join(static, f)): shutil.copy(os.path.join(static, f), out)
    for f in WEBFILES: shutil.copy(os.path.join(src, 'web', f), out)
    html = open(os.path.join(out, 'index.html')).read()
    scripts = re.findall(r'<script src="([^"]+)"></script>\n?', html)
    if not scripts or 'app.js' not in scripts: sys.exit('make_web: no app scripts found in index.html')
    for sc in scripts: html = html.replace(f'<script src="{sc}"></script>\n', '', 1).replace(f'<script src="{sc}"></script>', '', 1)
    html = html.replace('</body>', f'<script src="bridge.js" data-app="{",".join(scripts)}"></script>\n</body>')
    open(os.path.join(out, 'index.html'), 'w').write(html)
    for f in PYODIDE: shutil.copy(os.path.join(nm, 'pyodide', f), os.path.join(out, 'pyodide'))
    shutil.copytree(os.path.join(nm, '@bjorn3', 'browser_wasi_shim', 'dist'), os.path.join(out, 'wasi'), ignore=shutil.ignore_patterns('*.tsbuildinfo', '*.d.ts', '*.map'))
    open(os.path.join(out, 'wasi', 'package.json'), 'w').write('{"type": "module"}\n')
    E = os.path.join(src, 'emu'); R = os.path.join(src, 'tools', 'tamatool_ref')
    cc(os.path.join(out, 'tamacov.wasm'), [os.path.join(E, f) for f in ('main.c', 'tamalib.c', 'cpu.c', 'hw.c')], '-DCOV')
    cc(os.path.join(out, 'live.wasm'), [os.path.join(src, 'web', 'live.c')] + [os.path.join(R, 'lib', f) for f in ('tamalib.c', 'cpu.c', 'hw.c')],
       '-mexec-model=reactor', '-I' + R, '-I' + os.path.join(R, 'lib'))
    n = pack(src, os.path.join(out, 'kit.zip'))
    for f in ('LICENSE', 'CREDITS.md'):
        if os.path.exists(os.path.join(src, f)): shutil.copy(os.path.join(src, f), out)
    # the licence texts that go with the copies this site hands out (licenses/), and where each source is
    import ziglang
    lic = os.path.join(out, 'licenses'); os.makedirs(lic, exist_ok=True)
    zl = os.path.join(os.path.dirname(ziglang.__file__), 'lib', 'libc')
    for f, to in ((os.path.join(nm, '@bjorn3', 'browser_wasi_shim', 'LICENSE-MIT'), 'browser_wasi_shim-LICENSE-MIT.txt'),
                  (os.path.join(nm, '@bjorn3', 'browser_wasi_shim', 'LICENSE-APACHE'), 'browser_wasi_shim-LICENSE-APACHE.txt'),
                  ('/usr/share/common-licenses/MPL-2.0', 'pyodide-MPL-2.0.txt'),
                  (os.path.join(src, 'emu', 'LICENSE'), 'tamalib-LICENSE.txt'),
                  (os.path.join(zl, 'wasi', 'LICENSE'), 'wasi-libc-LICENSE.txt'), (os.path.join(zl, 'wasi', 'LICENSE-MIT'), 'wasi-libc-LICENSE-MIT.txt'),
                  (os.path.join(zl, 'wasi', 'LICENSE-APACHE'), 'wasi-libc-LICENSE-APACHE.txt'), (os.path.join(zl, 'wasi', 'LICENSE-APACHE-LLVM'), 'wasi-libc-LICENSE-APACHE-LLVM.txt'),
                  (os.path.join(zl, 'musl', 'COPYRIGHT'), 'musl-COPYRIGHT.txt')):
        if not os.path.exists(f): sys.exit(f'licence text missing: {f}')
        shutil.copy(f, os.path.join(lic, to))
    where = f'the TamaKit source this site was built from: {source}' if source else 'the TamaKit source this site was built from'
    open(os.path.join(out, 'THIRD_PARTY.md'), 'w').write(
        '# Third-party software in this site\n\n'
        'Licence texts are in `licenses/`. TamaKit itself: LICENSE (GPL-3.0-or-later) and CREDITS.md.\n\n'
        '- **Pyodide** (`pyodide/`, unchanged): Python for the browser, Mozilla Public License 2.0 (`licenses/pyodide-MPL-2.0.txt`). Source: https://github.com/pyodide/pyodide\n'
        '- **browser_wasi_shim** (`wasi/`, unchanged): MIT or Apache-2.0 (`licenses/browser_wasi_shim-*`). https://github.com/bjorn3/browser_wasi_shim\n'
        f'- **tamalib** (inside `tamacov.wasm` and `live.wasm`): by Jean-Christophe Rona, GPL-2.0-or-later (`licenses/tamalib-LICENSE.txt`). Its source, and the source of both .wasm files, is in {where} (`emu/`, `tools/tamatool_ref/lib/`, `web/live.c`).\n'
        '- **wasi-libc** and the **musl** parts it includes (inside both .wasm files, from Zig): `licenses/wasi-libc-*`, `licenses/musl-COPYRIGHT.txt`.\n'
        '- **Font Awesome Free** icons (`faicons.js`, the live player\'s care-menu icons): by Fonticons, Inc., CC BY 4.0. https://fontawesome.com\n')
    open(os.path.join(out, '.nojekyll'), 'w').write('')               # GitHub Pages: serve every file as it is
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
    print(f'web site in {out}: kit {n} files, {size / 1e6:.1f} MB in all')


if __name__ == '__main__':
    main()
