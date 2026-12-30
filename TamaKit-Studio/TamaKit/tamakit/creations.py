"""Small, closed Workshop interchange. No project, compiler or ROM input."""
import json
import re
from . import artcheck, scene

FORMAT = 'tamakit-creation/1'
LIMIT = 8192
SIZES = {(8,8),(16,8),(12,16),(16,16)}


def require(test, reason='Invalid creation or unexpected fields.'):
    if not test:
        raise ValueError(reason)


def _game(g):
    require(type(g) is dict and 'about' not in g)
    # Scene validation checks every operand and rejects unknown instructions.
    # Only preserve the position of a variable, never its private spelling.
    names = {k:'v'+str(i) for i,k in enumerate(scene.validate(g))}
    used = {row[1] for row in g['draw'] if row[0]=='sprite'}
    pictures = g.get('pictures',{})
    require(pictures.keys() <= used, 'Remove unused pictures.')
    for rows in pictures.values():
        artcheck.check(rows)

    def val(x):
        return names.get(x,x)

    def actions(lines):
        out = []
        for op,*args in lines:
            if op == 'if':
                k,cmp,x,*arms = args
                out.append([op,names[k],cmp,val(x),*map(actions,arms)])
            else:
                out.append([op,*map(val,args)])
        return out

    result = dict(format=scene.FORMAT,title=g['title'],
                  draw=[[op,val(x) if op=='digit' else x,val(lane),band]
                        for op,x,lane,band in g['draw']],
                  pictures=pictures)
    for key in ('vars','init'):
        result[key] = {names[k]:x for k,x in g.get(key,{}).items()}
    for key in ('A','B','tick'):
        result[key] = actions(g.get(key,[]))
    scene.validate(result)
    return result


def validate(d):
    require(type(d) is dict and d.get('format')==FORMAT)
    kind = d.get('kind')
    if kind=='game':
        require(set(d)=={'format','kind','game'})
        return dict(format=FORMAT,kind=kind,game=_game(d['game']))
    require(kind in ('character','art') and set(d)=={'format','kind','name','frames'})
    require(type(d['name']) is str and re.fullmatch('[A-Z][A-Z0-9]{0,4}', d['name']),
            'Choose a name of 1–5 uppercase letters or digits starting with a letter.')
    frames = d['frames']
    require(type(frames) is list and 1<=len(frames)<=(4 if kind=='character' else 1))
    size = None
    for rows in frames:
        require(type(rows) is list and rows and type(rows[0]) is str)
        size = size or (len(rows[0]),len(rows))
        require(size in SIZES and len(rows)==size[1] and all(
            type(row) is str and len(row)==size[0] and not set(row)-set('#.') for row in rows))
        require(any('#' in row for row in rows), 'Draw something in every pose first.')
        artcheck.check(rows)
    return dict(format=FORMAT,kind=kind,name=d['name'],frames=frames)


def encode(d):
    raw = json.dumps(validate(d),sort_keys=True,separators=(',',':'))+'\n'
    require(len(raw)<=LIMIT)
    return raw


def parse(text):
    require(type(text) is str and len(text)<=LIMIT and text.isascii(), 'Expected a small Workshop file.')
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj)==len(pairs))
        return obj
    try:
        return json.loads(text,object_pairs_hook=unique)
    except (ValueError,RecursionError):
        raise ValueError('Invalid creation JSON or duplicate keys.') from None


def open_file(text):
    d = parse(text)
    require(text==encode(d), 'Expected an unchanged canonical Workshop file.')
    return d


def request(body):
    require(type(body) is dict)
    if set(body)=={'check'}:
        return dict(design=validate(parse(body['check'])))
    if set(body)=={'file'}:
        return dict(design=open_file(body['file']))
    require(set(body)=={'draft','rights'} and body['rights'] is True,
            'Confirm you have the rights to share this original work.')
    return dict(file=encode(parse(body['draft'])))
