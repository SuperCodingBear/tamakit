"""Compact DSL games using the existing interrupt-safe table return."""
from . import minigame as mg, reel_bank
from .compiler import prog_size


def prune(game):
    """Only named do calls can reach routines in a structured program."""
    if mg.check(game):
        return game
    routines = game.get('routines', {})
    flat = mg.json_flat(game['start'])
    live = {}
    for s in flat:  # newly appended statements are visited too
        if s[0] == 'goto':
            return game
        if s[0] == 'do' and s[1] in routines and s[1] not in live:
            live[s[1]] = routines[s[1]]
            flat.extend(mg.json_flat(live[s[1]]))
    used = {s[1] for s in flat if s[0] == 'picture'}
    for s in flat:
        if s[0] == 'picture_n':
            used.update(s[1])
    return dict(game, routines=live, pictures={k:v for k,v in game.get('pictures',{}).items() if k in used})


def move_logic(b, game, code):
    # Never disable interrupts around loops, stock services, waits or input.
    # Keep XP setup in the caller. Only move straight-line local arithmetic.
    for key, body in game.get('routines', {}).items():
        label = game['name'] + '_r_' + key
        if ('label', label) not in code or any(s[0] not in ('set','add','sub') for s in body):
            continue
        i = code.index(('label', label)) + 1
        j = next((x for x in range(i,len(code)) if code[x][0]=='RET'), len(code))
        if i < j and code[i] in [('CALZ',n) for n in mg.XP0]:
            i += 1
        part = code[i:j]
        if j == len(code) or not 9 <= len(part) <= 36 or any(
            ln[0] not in ('LDX','LD','LDI','ADDI','ADD','SUB','INCX','DECX','LBPX') for ln in part):
            continue
        target = label + '_bank1_body'
        b.block(target, [('label',target), *part, ('JP',b.shared['table_return'])], bank=1)
        code[i:j+1] = [('PUSHF',), ('DI',), ('JP',target)]
        b.shared['logic_moved'] = b.shared.get('logic_moved',0) + len(part)


def direct(b, game, base):
    """Compare direct column writes with the shared piece runner before reserving its page."""
    if not game.get('pictures') or game.get('blank_pieces') == 'skip':
        return False
    n = game['name']
    code, pieces, warnings, old = mg.compile_game(game,b.family,base,with_bank1=True)
    prefix = n + '_D_'
    first = next((i for i,x in enumerate(old) if x[0]=='label' and x[1].startswith(prefix)),None)
    if first is None:
        return False
    pool = b.shared.setdefault('direct_images',{})
    fresh, alias = {}, {}
    for op, *args in old[first:]:
        if op != 'label':
            continue
        name = args[0]
        rows = mg.picture_rows(game['pictures'][name[len(prefix):]],base)
        seq = reel_bank.columns(rows[:8])
        if len(rows)==16:
            d = 128 - 2*len(rows[0])
            seq.extend([('RSTC',),('ADCXL',d&15),('ADCXH',d>>4)])
            seq.extend(reel_bank.columns(rows[8:]))
        sig = tuple(seq)
        alias[name] = pool.get(sig) or fresh.setdefault(sig,name)
    back = ('JP',b.shared['table_return'])
    blocks = [[('label',name),*seq,back] for seq,name in fresh.items()]
    if sum(map(prog_size,blocks)) > 10 + len(pieces)*4 + prog_size(old[first:]):
        return False
    pool.update(fresh)
    def redirect(x):
        return (x[0],alias.get(x[1],x[1])) if x[0].startswith('JP') and len(x)==2 else x
    dispatch = []
    for ln in old[:first]:
        dispatch.append(redirect(ln))
        if ln[0]=='JP':
            blocks.append(dispatch)
            dispatch = []
    assert not dispatch
    for i,blk in enumerate(blocks):
        b.block(f'{n}_pixels{i}',blk,bank=1)
    for w in warnings:
        b.note(f'{n}: {w}')
    emit(b,game,list(map(redirect,code)))
    b.shared['shared_images'] = b.shared.get('shared_images',0)+len(alias)-len(fresh)
    b.shared['return_words_saved'] = b.shared.get('return_words_saved',0)+2
    return True


def emit(b,game,code):
    n = game['name']
    move_logic(b,game,code)
    for i,blk in enumerate(mg.split(code,f'{n}_part',60)):
        b.block(f'{n}_code{i}',blk,bank=0)
