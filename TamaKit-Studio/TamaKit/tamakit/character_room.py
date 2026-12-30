"""Vintage character placement and preview. All sizes are E0C6200 words."""
from pathlib import Path
import json
from . import angel,bases,duo,garden,otherpets,rommap,umino,variants,vintage_slots


class Writes(list):
    def __init__(self, source):
        super().__init__(source)
        self.used=set()

    def __setitem__(self,index,value):
        if isinstance(index,slice):
            self.used.update(range(*index.indices(len(self))))
        else:
            self.used.add(index)
        super().__setitem__(index,value)


def starter(key,words):
    art=json.loads((Path(bases.REPO)/'games/garden.json').read_text())[key]
    if key=='umino':
        settings=umino.settings(words)
        for form,d in zip(art['forms'],variants.DONORS):
            form['settings']=settings[d]
    return art


def validate(key,art):
    def bitmap(rows,width,height):
        if not isinstance(rows,list) or len(rows)!=height or any(not isinstance(r,str) or len(r)!=width or set(r)-set('#.') for r in rows):
            raise ValueError(f'Expected a {width} × {height} drawing.')
    if key in ('angel','morino'):
        bitmap(art,16,16)
        n=len(angel.record_words(angel.encode_stream(angel.nibbles(art))))
        cap=26 if key=='angel' else 19
        if n>cap:raise ValueError(f'Drawing needs {n} of {cap} words. Simplify it or repeat more pixels.')
        return n,cap
    if key=='tamaotch':
        if not isinstance(art,list) or len(art)!=4:raise ValueError('Choose four TamaOtch faces.')
        for face in art:bitmap(face,8,8)
        return 32,32
    if key=='umino':
        if not isinstance(art,dict) or not isinstance(art.get('forms'),list) or len(art['forms'])!=5 or not isinstance(art.get('fins'),list) or len(art['fins'])!=2:
            raise ValueError('Choose five Umino forms and two fin frames.')
        for form in art['forms']:
            if not isinstance(form,dict) or not isinstance(form.get('settings',{}),dict):raise ValueError('Invalid Umino form.')
            bitmap(form.get('art'),16,8)
            for field,value in form.get('settings',{}).items():
                if field not in ('wake','sleep','weight','evolve_hours') or type(value)!=int or not (int(field=='evolve_hours')<=value<=(23 if field in ('wake','sleep') else 99)):raise ValueError('Invalid Umino setting.')
        for rows in art['fins']:bitmap(rows,16,8)
        return 112,112
    if key=='mothra':
        bitmap(art,12,16)
        return 24,24
    bitmap(art,8,8)
    return 8,8


def place(raw,edited,art,slots,*,relocate=False):
    key=otherpets.identify(raw)['id'].lower()
    from . import independent,virtual
    profile=art if (key in independent.DEFAULTS or key in variants.XP) and isinstance(art,dict) else None
    if profile is not None:
        art=profile['drawing']
    size=validate(key,art)
    if profile is not None and key=='tamaotch':
        validate('mask',profile['face'])
        size=(40,40)
    stock=bases.words(raw)
    if relocate:
        from .relocate import validate_helpers
        validate_helpers(key,stock,edited)
    from . import scene
    paired=slots==duo.source() or (relocate and scene.is_scene(slots))
    if slots and not paired:
        raise ValueError('Choose stock activities, BEAM + BOLT or enable relocation for a custom scene.')
    start=vintage_slots.patch(raw,preserve=slots,relocate=relocate)[0] if paired else stock
    target=Writes(start)
    # Angel returns a fresh image after redraw, other writers may edit in place.
    result=garden.build(raw,{key:art},target=target,relocate=paired and not relocate,as_words=True)
    if profile is not None:
        result=Writes(result)
        if key in variants.XP:
            virtual.apply(key,result,profile['settings'])
            target.used.update(range(0xd00,0xd47 if key=='mothra' else 0xd63 if key.startswith('digi-v1') else 0xd67))
        else:
            independent.extend(key,result,stock,profile['settings'],profile.get('face'))
        target.used.update(result.used)
        if key=='morino':
            # Branch offsets refer to the original rule order.
            target.used.update(range(0xeb9,0xef9))
            if any(edited[i]&15==profile['settings'][0] for i in range(0xc0e,0xc86,10)):
                raise ValueError('Another character uses this wake hour. Choose a different hour for the leaf beetle.')
        if key=='tamaotch':
            target.used.update(range(0xa10,0xac1))
    owned=target.used|{i for i,(a,b) in enumerate(zip(stock,result)) if a!=b}
    if key=='angel':
        owned.update(range(0x11c5,0x11df))
        for a,n in [(0x378,3),(0x1cf5,11),(0x1ffb,5),(0xcf6,2),(0xbfb,5),(0x5fc,3)]:
            owned.update(range(a,a+n))
    if paired:
        for a,block in vintage_slots.assemble(key,slots,relocate=relocate,original_words=stock)[0].items():
            if relocate and result[a:a+len(block)]!=block:
                raise ValueError("Arcade overlaps character code")
            owned.update(range(a,a+len(block)))
    log=[]
    out=list(edited)
    for i in sorted(owned):
        if edited[i]!=stock[i]:
            raise ValueError(f'Another edit uses word 0x{i:04X} reserved by custom forms. Undo that edit or remove the forms.')
        if result[i]!=edited[i]:
            log.append(f'word {i:04X} byte {2*i:04X}: {edited[i]:03X} -> {result[i]:03X}  custom forms')
            out[i]=result[i]
    return out,log,owned,size


def report(stock,words,key,slots,variant,owned,size,*,relocate=False):
    ranges=rommap.vintage(stock,words,key if slots else None,preserve=variant,relocate=relocate)
    cells=[(kind,title) for _,n,kind,title in ranges for i in range(n)]
    if size:
        for i in owned:
            if cells[i][0]!='game':cells[i]=('held','Character artwork and supporting code')
        if key=='angel' and slots and not relocate:
            cells[0x1cf5:0x1cfa]=[('held','Clock evolution')]*5
            cells[0x1efb:0x1f00]=[('game','BEAM + BOLT')]*5
    # Intersect candidate gaps with untouched stock. Do not count generated filler as allocatable.
    banks=[]
    for start in (0,4096):
        bank=range(start,start+4096)
        runs=list(rommap.runs(i for i in bank if cells[i][0]=='candidate'))
        banks.append(dict(changed=sum(words[i]!=stock[i] for i in bank),candidate=sum(n for a,n in runs),largest=max((n for a,n in runs),default=0)))
    extra={}
    if relocate and isinstance(variant,dict):
        from .relocate import measure
        extra['packing']=measure(key,stock,words,owned,variant)
        for a,n in extra['packing']['gaps']:
            cells[a:a+n]=[('free','Unused arcade window')]*n
    return dict(**extra,banks=banks,art=size,game=sum(k=='game' for k,t in cells),rom_map=rommap.pack(cells))
