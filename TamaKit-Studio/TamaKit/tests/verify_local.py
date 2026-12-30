"""Private integration test, run from the source directory after make -C emu."""
import sys, tempfile, os, hashlib, time, json, io, zipfile
from pathlib import Path
from tamakit.gui.server import App,route
from tamakit import studio_lab,duo
from concurrent.futures import ThreadPoolExecutor
def verify(k,m,src,folder):
    with tempfile.TemporaryDirectory() as ws:
        app=App(ws,src)
        if k.startswith('P'):
            p=m['project']
            request=app.build(p)
        else:
            p={}
            raw=next(x for x in app.pets()['pets'] if x['sha256']==m['original'])
            settings=m.get('trio',dict(form_art=m['art'],slots=duo.source()))
            request=app.pet_build(raw['file'],{},sha256=m['original'],**settings)
        jid=request['job']
        while app.job(jid)['status']=='running':time.sleep(.1)
        job=app.jobs[jid]
        if job['status']!='done':raise ValueError((k,job.get("trace",job['error'])))
        r=job['result']
        assert r.get('ok',True) and not r.get('bad') and r.get('runs',True), (k,r.get('bad'))
        assert not any(f in r for f in ('patch','report'))
        assert not any(Path(ws,'builds',jid).glob('*.patch.json'))
        data=route(app,'GET','rom',dict(job=jid),{})[1]
        assert len(data)==16384
        expected=m.get('trio_test',m)['sha256']
        assert hashlib.sha256(data).hexdigest()==expected, k
        if folder: (folder/(k+'.bin')).write_bytes(data)
        from tamakit import provenance
        from tamakit import bases
        folder_job = Path(ws,'builds',jid)
        origin_path = folder_job/'rom.origin.json'
        manifest = origin_path.read_bytes()
        doc = json.loads(manifest)
        provenance.validate(doc)
        assert doc['output']==expected and doc['words']==8192 and r['origin']['private']
        assert r['origin']['counts']==doc['counts']
        source = next(f for f in Path(src).glob('*.bin') if hashlib.sha256(f.read_bytes()).hexdigest()==doc['inputs'][0])
        original=source.read_bytes()
        assert len(doc['inputs'])==1
        for a,b,kind,writer,index,offset in doc['ranges']:
            if kind in ('direct','copied'):
                assert index==0 and original[2*offset:2*(offset+b-a)]==data[2*a:2*b]
            if kind=='padding':
                assert all(x==4095 for x in bases.words(data[2*a:2*b]))
        if os.environ.get('TAMAKIT_AUDIT')=='1':
            from tools.output_audit import local
            counts, matches = local(src).compare(doc,data)
            print('Reviewed',k,counts['derived_matches'],dict(matches),flush=True)
        assert doc['counts'].get('direct') and doc['counts'].get('derived')
        origin_path.write_bytes(manifest+b' ')
        assert route(app,'GET','rom',dict(job=jid),{})[0]==400
        origin_path.write_bytes(manifest)
        (folder_job/'rom.bin').write_bytes(data[:-2])
        assert route(app,'GET','rom',dict(job=jid),{})[0]==400
        (folder_job/'rom.bin').write_bytes(data)
        assert route(app,'GET','rom',dict(job=jid),{})[1]==data
        # Never attach any project, job payload, old report or build output.
        marker="PRIVATE_PLACEHOLDER"
        job['log'].append(marker)
        a=app.report_problem(dict(p,secret=marker),jid,marker,dict(page=marker))
        blob=route(app,'GET','reportfile',dict(f=a["path"]),{})[1]
        with zipfile.ZipFile(io.BytesIO(blob))as z:
            assert z.namelist()==['summary.json']
            text=z.read('summary.json').decode()
            assert marker not in text and set(json.loads(text)) <= {'format','version','browser','status','ok','counts'}
        for file in ['rom.patch.json','rom.lst','rom.report.json','project.json','rom.bin']:
            assert route(app,'GET','file',dict(job=jid,f=file),{})[0]!=200
        assert route(app,'GET','reportfile',dict(f='previous.zip'),{})[0]!=200
        print(k, 'exact', json.dumps(doc['counts'],sort_keys=True), flush=True)
def main():
    src=sys.argv[1]
    dest=Path(sys.argv[2]) if len(sys.argv)>2 else None
    if dest:dest.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        models=studio_lab.catalog(App(tmp,src).found())['models']
    assert len(models)==7
    if os.environ.get('TAMAKIT_AUDIT')=='1':
        from tools.output_audit import local
        local(src)
    # Keep the P1/P2 compiler serial. Some historical generators have shared state.
    with ThreadPoolExecutor(3)as pool:
        jobs=[pool.submit(verify,k,m,src,dest) for k,m in models.items() if not k.startswith("P")]
        for k,m in models.items():
            if k.startswith("P"):verify(k,m,src,dest)
        for j in jobs:j.result()
if __name__=="__main__":main()
