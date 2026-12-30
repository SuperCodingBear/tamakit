"""No original files needed for the invalid-field and support-report tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib,io,json,os,sys,zipfile
from tamakit import mod,studio_lab,bases,compiler
from tamakit.gui.server import App, route

def test_closed():
    with TemporaryDirectory() as tmp:
        app=App(tmp,tmp)
        for name in ('old.zip', 'project.json'):
            Path(tmp,'reports',name).write_bytes(b'PRIVATE')
            assert route(app,'GET','reportfile',dict(f=name),{})[0]==400
        attack=dict(project={'unknown':'PRIVATE'},note='PRIVATE',page={'step':'PRIVATE'},job='a')
        app.jobs['a']=dict(status='PRIVATE',trace='PRIVATE',log=['PRIVATE'],result={'ok':True,'counts':{'info':1,'error':'PRIVATE','note':-1,'extra':'PRIVATE'}})
        res=route(app,'POST','report',{},attack)[1]
        with zipfile.ZipFile(io.BytesIO(route(app,'GET','reportfile',dict(f=res['path']),{})[1]))as z:
            assert z.namelist()==['summary.json']
            assert json.loads(z.read('summary.json'))==dict(format='tamakit-support/3',version='2.15.1',browser=False,status='unknown')
        for field in ('project','code','placement','author','data','art','state','description','title','model','sha256','preset','format'):
            t=mod.reference('P1J','friends')
            t[field]='PRIVATE'
            assert route(app,'POST','mod/open',{},dict(mod=t))[0]==400
        assert not app._can_resolve('P1J')
        for v in studio_lab.catalog()['models'].values():
            for m in v.get('project',{}).get('modules',[]):
                if m['use']=='tables':assert set(m['params'])=={'prepend_friends'}
                if m['use']=='roster':
                    for roster in m['params'].values():
                        assert all('settings' not in x and set(x['overrides'])<={'weight_min'} for x in roster.values())
    print('Private reports, forged references and local-only presets verified.')

def test_presets(roms):
    with TemporaryDirectory() as tmp:
        app=App(tmp,roms)
        assert len(app.found())==3
        for key,(W,info) in app.found().items():
            for preset in ('friends','five','seven','eight'):
                token=mod.reference(key,preset)
                p=app.mod_open(token)['project']
                assert mod.make(p,W,'PRIVATE','PRIVATE','PRIVATE')==token
                assert set(token)=={'format','model','sha256','preset'}
                assert token['sha256']==info['sha256']
                data=compiler.Compiler(p,roms).build().rom_bytes()
                assert len(data)==16384
                if preset=='friends':
                    assert hashlib.sha256(data).hexdigest()==studio_lab.catalog()['models'][key]['sha256']
                    p['modules'].append(dict(use='raw_words',params=dict(words=['PRIVATE'])))
                    try:mod.make(p,W)
                    except mod.ModError:pass
                    else:raise AssertionError("Unknown module shared")
                print(key,preset,hashlib.sha256(data).hexdigest()[:12],flush=True)
if __name__=='__main__':
    test_closed()
    if len(sys.argv)>1:test_presets(sys.argv[1])
