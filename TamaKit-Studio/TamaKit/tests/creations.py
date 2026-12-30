"""Validate the Workshop boundary, then compile its output against private local inputs."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json,sys,tempfile,time
from tamakit import artcheck, creations as c, otherpets, scene, studio_lab
from tamakit.gui.server import App,route
from tools.semantic import Index,orientations,chunks


def reject(fn,*args):
    try:fn(*args)
    except ValueError:return
    raise AssertionError('An invalid creation passed')


def test():
    rows=['..#..#..','.#.##.#.','#..#.#.#','.#..#.#.','..##.#..','...##...','...#....','..##....']
    art=dict(format=c.FORMAT,kind='art',name='VANE',frames=[rows])
    char=dict(art,kind='character',frames=[rows,rows[::-1]])
    g=json.loads(Path('games/scenes/sync.json').read_text())
    game=dict(format=c.FORMAT,kind='game',game=g)
    for design in [art,char,game,dict(game,game=dict(g,pictures=dict(ship=rows)))]:
        raw=c.request(dict(draft=json.dumps(design),rights=True))['file']
        assert c.encode(c.open_file(raw))==raw and 'dial' not in raw
        for altered in [raw+' ',raw+'PRIVATE',raw.replace('{','{"kind":"art",',1),
                        raw.replace('"kind"', '"private":1,"kind"'),raw.rstrip(),'['*2000, ' '*8193]:
            reject(c.open_file,altered)
        for rights in [False,None,1,'true']:
            reject(c.request,dict(draft=json.dumps(design),rights=rights))
        reject(c.request,dict(draft=json.dumps(design),rights=True,project={}))
        assert route(None,'POST','creation',{},dict(file=raw))[0]==200
    for field in ['project','rom','module','metadata','private','patch','author','settings','copy_of','sound','save']:
        reject(c.encode,{**char,field:'PRIVATE'})
    for bad in [dict(name='../'),dict(name=''),dict(frames=[rows]*5),dict(frames=[[]]),
                dict(frames=[['#'*9]*8]),dict(frames=[['01234567']*8]),dict(frames=[['.'*8]*8])]:
        reject(c.encode,dict(char,**bad))
    for bad in [dict(about='PRIVATE'),dict(vars=dict(dial=True)),dict(init=dict(pin=1.0)),
                dict(pictures=dict(skull=rows)),dict(A=[['call',42]]),dict(B=[['inc','dial']]*65),
                dict(tick=[['set','dial',False]]),dict(draw=[['digit',2,0,'top','extra']])]:
        reject(c.encode,dict(game,game=dict(g,**bad)))
    print('Round trips, canonical import, consent and malformed designs passed')
    return c.open_file(c.encode(game))['game'],rows


def private(root,g,rows):
    index=Index(root)
    for key,w in index.source.items():
        col=next(t for p in otherpets.pictures(w) for t in chunks(p['cols'],8)
                 if len(set(t))>=5 and 16<=sum(x.bit_count() for x in t)<=48)
        variants=orientations(col)
        for tile in variants:
            assert artcheck.fingerprint(bytes(tile))==artcheck.fingerprint(bytes(col))
            for mask in (0,1,255):
                tile2=[v^(mask if not i or mask==255 else 0) for i,v in enumerate(tile)]
                pixels=otherpets.rows(tile2)
                reject(c.encode,dict(format=c.FORMAT,kind='character',name='BAD',frames=[rows,pixels]))
                reject(c.encode,dict(format=c.FORMAT,kind='game',game=dict(g,pictures=dict(ship=pixels))))
    print('Rejected known artwork, including reflections, rotations, negatives and changed pixels for',len(index.source),'inputs')

    def verify(item):
        k,m=item
        with tempfile.TemporaryDirectory() as ws:
            app=App(ws,root)
            if k.startswith('P'):
                def mod(use,**params):return dict(use=use,params=params)
                frame=['.'*16]*4+['....'+r+'....' for r in rows]+['.'*16]*4
                program=scene.portable(g)
                p=dict(format='tamakit-project/1',name='',inputs=dict(base=k),target='emulator16',scene=g,
                       modules=[mod('overlay_repack'),mod('bank1_tables'),mod('overlays_bank1'),mod('helpers'),
                                mod('game_menu',games=['stock','MG_'+program['name']],names=['GAME' if k.startswith('P2') else 'GUESS',g['title']]),
                                mod('minigame',program=program),mod('roster',characters=dict(C=dict(name='VANE',copy_of=7,
                                    frames=[frame]*len(app.roster(k)['characters'][7]['frames']))))])
                assert app.room(p)['ok'],k
                p['compact_games']=True
                req=app.build(p)
            else:
                raw=next(r for r in app.pets()['pets'] if r['sha256']==m['original'])
                req=app.pet_build(raw['file'],{},sha256=m['original'],slots=g,relocate=True)
            job=req['job']
            while app.job(job)['status']=='running':time.sleep(.15)
            state=app.jobs[job]
            result=state.get('result') or {}
            assert state['status']=='done' and result.get('ok',True) and result.get('runs',True) and not result.get('bad'),(k,state.get('error'),result.get('bad'))
            assert len(route(app,'GET','rom',dict(job=job),{})[1])==16384
            print(k,'SYNC passed',flush=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(verify,studio_lab.catalog()['models'].items()))


if __name__=='__main__':
    g,rows=test()
    if len(sys.argv)>1:private(sys.argv[1],g,rows)
