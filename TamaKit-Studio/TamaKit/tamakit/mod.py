"""Only canonical, bounded references cross the sharing boundary."""
import json
from . import bases

FORMAT = "tamakit-reference/2"
class ModError(ValueError):
    pass

def reference(key, preset):
    digest = next((h for h,v in bases.BASES.items() if v["id"]==key),None)
    if digest is None or preset not in ("friends","five","seven","eight"):
        raise ModError("Unsupported preset.")
    return dict(format=FORMAT, model=key, sha256=digest, preset=preset)

def materialize(key, preset, words):
    from . import studio_lab, five
    if preset == "friends":
        return studio_lab.expand(studio_lab.catalog()["models"][key]["project"],words)
    return five.project(key,seven=preset=="seven",eight=preset=="eight")

def normalized(project):
    # The local title and placement cache never go into a reference.
    return json.dumps({k:v for k,v in project.items() if k not in ("name","placement")},
                      sort_keys=True, allow_nan=False)

def make(project, words, *args, **kwargs):
    from .editions import resolve
    from .otherpets import to_bytes
    import hashlib
    key = bases.BASES.get(hashlib.sha256(to_bytes(words)).hexdigest(),{}).get('id')
    if not key or resolve(project['inputs']['base'],{key:(words,{})})[0]!=words:
        raise ModError("The local ROM does not match.")
    p = dict(project,inputs=dict(project['inputs'],base=key))
    for preset in ("friends","five","seven","eight"):
        if normalized(materialize(key,preset,words))==normalized(p):
            return reference(key,preset)
    raise ModError("Custom changes stay local. Share supports the unchanged Friends, Five, Seven and Eight presets. Save this project privately.")

def open_mod(mod, words):
    import hashlib
    from .otherpets import to_bytes
    key=bases.BASES.get(hashlib.sha256(to_bytes(words)).hexdigest(),{}).get('id')
    if type(mod) is not dict or mod!=reference(key,mod.get('preset')):
        raise ModError("Unrecognized recipe or wrong input ROM.")
    return materialize(key,mod['preset'],words),[]

# Legacy reader, local only.
import copy
from . import sprites as S
def _stock_frames(W):
    ps = S.poses(W)
    return {c: [S.frame(W, t, b) for t, b in ps[c]] for c in ps}


def fill_stock(project, W):
    """the poses back from the opener's own ROM"""
    p = copy.deepcopy(project); stock = _stock_frames(W)
    for m in p['modules']:
        if m['use'] != 'sprites': continue
        for k, spec in (m.get('params') or {}).get('characters', {}).items():
            c = int(k, 16)
            if 'frames' not in spec: continue
            out = []
            for i, fr in enumerate(spec['frames']):
                if fr is None or isinstance(fr, dict):
                    if c not in stock or i >= len(stock[c]): raise ModError(f'the mod changes pose {i + 1} of character {c}, which this ROM does not have: it was made for another ROM')
                    rows = [list(r) for r in stock[c][i]]
                    for x, y in (fr or {}).get('toggle', []): rows[y][x] = '.' if rows[y][x] == '#' else '#'
                    out.append([''.join(r) for r in rows])
                else: out.append(fr)
            spec['frames'] = out
    return p


