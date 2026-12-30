"""Read-only source inventory. Verify against a trusted approved.json before use."""
from pathlib import Path
import ast
import json
import re
import sys
from tools.release_check import files,sha


def component(key):
    k=key.removeprefix('TamaKit-Studio/').replace('site/kit.zip!','TamaKit/')
    if k.startswith('site/pyodide/'):return 'Pyodide and Python standard library'
    if k.startswith('site/wasi/'):return 'browser_wasi_shim'
    if k.startswith('site/licenses/') or Path(k).name in ('CREDITS.md','THIRD_PARTY.md','LICENSE'):
        return 'notices and licenses'
    if k.endswith('faicons.js'):return 'Font Awesome Free'
    if k.startswith(('TamaKit/tools/tamatool_ref/','TamaKit/emu/')) or k.endswith('.wasm'):
        return 'tamalib and emulator integration'
    if k.startswith('References/'):return 'canonical preset reference'
    if k.startswith('TamaKit/games/'):return 'TamaKit game or artwork recipe'
    if k.startswith('TamaKit/tamakit/data/'):return 'compatibility metadata'
    if k.endswith('.json') and '/tamakit/' in k:return 'TamaKit profiles and observations'
    if k.startswith('TamaKit/legacy/'):return 'TamaKit legacy compiler'
    if k.startswith(('TamaKit/tools/','TamaKit/tests/')):return 'TamaKit verification tools'
    if k.startswith('TamaKit/tamakit/'):return 'TamaKit Studio and compiler'
    if k.startswith('site/'):return 'Studio browser distribution'
    if k in ('Start-Native.py','Start-TamaKit.py','README.md'):return 'Studio launcher or guide'
    raise ValueError('Unclassified package member')


def symbols(key,data):
    if key.startswith(('TamaKit-Studio/site/pyodide/','TamaKit-Studio/site/wasi/')):return []
    if key.endswith('.py'):
        return sorted(f'{n.name}@{n.lineno}' for n in ast.walk(ast.parse(data))
                      if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)))
    if key.endswith(('.js','.mjs')):
        return sorted(set(re.findall(r'\bfunction\s+(\w+)\s*\(',data.decode())))
    if key.endswith(('.c','.h')):
        return sorted(set(re.findall(r'(?m)^[\w *]+\s+([a-zA-Z_]\w*)\s*\([^;{}]*?\)\s*\{',data.decode())))
    return []


def inventory(archive):
    path=Path(__file__).with_name('approved.json')
    expected=json.loads(path.read_bytes())
    expected['TamaKit-Studio/TamaKit/tools/approved.json']=sha(path.read_bytes())
    rows={}
    for key,data in files(Path(archive).read_bytes()):
        if key in rows or sha(data)!=expected.pop(key,None):
            raise ValueError('Unapproved member')
        rows[key]=dict(component=component(key),sha256=sha(data),symbols=symbols(key,data))
    if expected:raise ValueError('Missing files')
    return rows


if __name__=='__main__':
    print(json.dumps(inventory(sys.argv[1]),indent=1))
