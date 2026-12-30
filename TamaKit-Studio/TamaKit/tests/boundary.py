"""Finite output tests, including hostile fields, for both Studio launchers."""
import base64
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from tamakit import compiler, five, sharing, provenance, rules, __version__
from tamakit.gui.server import App, route


def closed(directory):
    app=App(directory,directory)
    refs=sharing.references()
    assert len(refs)==20 and len(sharing.reports())==8
    for name, data in refs.items():
        obj=json.loads(data)
        assert set(obj)=={'format','preset','model','sha256'}
        assert name == obj['model']+'-'+obj['preset']+'.tkmod'
        assert sharing.checked_reference(obj)==obj
        reply=route(app,'GET','reference',{'f':name},None)
        assert reply[0]==200 and reply[1]==data
        for field in (*obj,'project','title','extra','art','__proto__','notes','state','tags','word','report'):
            try:sharing.checked_reference(dict(obj,**{field:'PRIVATE'}))
            except (KeyError,ValueError):pass
            else:raise AssertionError('Accepted changed reference')
        assert route(app,'GET','reference',{'f':name,'extra':'PRIVATE'},None)[0]==400
    for path in Path('../References').glob('*.tkmod'):
        assert refs[path.name]==path.read_bytes()
    for name in ('rom.origin.json','rom.bin','../../project.json','anything.tkmod','old.zip','file\r\nxx'):
        for channel in ('reference','reportfile','file'):
            assert route(app,'GET',channel,{'f':name},None)[0]==400
    for (web,status),payload in sharing.reports().items():
        with ZipFile(io.BytesIO(payload)) as z:
            assert z.comment==b'' and z.namelist()==['summary.json']
            assert json.loads(z.read('summary.json'))==dict(format='tamakit-support/3',
                version=__version__,browser=web,status=status)
    for status in ('running','done','failed','private',None,{},[]):
        app.jobs['j']=dict(status=status,trace='PRIVATE',result=dict(counts={'info':32767},ok=True))
        summary=app.report_problem({'p':'PRIVATE'},'j','PRIVATE')
        reply=route(app,'GET','reportfile',{'f':summary['path']},None)
        expected=status if status in ('running','done','failed') else 'unknown'
        assert reply[1]==sharing.reports()[False,expected]
    print('20 references, 8 report templates and altered fields verified')


def sources(directory,roms):
    found=compiler._scan_roms(roms)
    assert len(found)==3
    for k,(w,info) in found.items():
        wc=compiler._data('word_class.json')[info.get('layout',k)]
        for hook in rules.SIGS: rules.find_site(w,hook,wc)
    print('18 local hook bindings verified')
    base=found['P1J'][0]
    aux=found['P2J'][0]
    trace=provenance.Trace(dict(base=base,donor=aux))
    out=list(trace.inputs['base'])
    out[2:4]=trace.inputs['donor'][10:12]
    out[6]=out[6]^1
    doc=trace.seal(out)
    assert doc['counts']==dict(copied=2,direct=len(base)-3,derived=1)
    assert doc['ranges'][1][4:]==[1,10]
    bad=dict(doc,ranges=doc['ranges'][1:])
    try:provenance.validate(bad)
    except ValueError:pass
    else:raise AssertionError('A gap in the private origin map was accepted')
    print('Secondary input, copy, transformation and missing-range checks passed')
    from time import sleep
    app=App(directory,roms)
    job=app.five_build('P1J',eight=True)['job']
    while app.job(job)['status']=='running':sleep(.1)
    result=app.job(job)['result']
    assert result and result['origin']['words']==8192
    private=route(app,'GET','rom',dict(job=job,name='PRIVATE.tkmod'),None)
    assert private[0]==200 and 'PRIVATE' not in private[3]['Content-Disposition']
    snap=app.local_pet({'job':job,'op':'save','pet':dict(format='tamakit-pet/1',
        rom_sha256=result['sha256'],state=base64.b64encode(b'PRIVATE').decode())})
    assert snap=={'ok':True}
    name=app.local_pet(dict(job=job,op='list'))['items'][0]['id']
    assert route(app,'GET','reportfile',dict(f=name+'.private'),None)[0]==400
    assert route(app,'GET','reference',dict(f=name+'.private'),None)[0]==400
    assert route(app,'POST','local-pets',{},dict(job=job,op='load',id='../'+name))[0]==400
    print('Eight-game shortcut, private ROM and local save separation verified')


if __name__=='__main__':
    with TemporaryDirectory() as d:
        closed(d)
        if len(sys.argv)>1:sources(d,sys.argv[1])
