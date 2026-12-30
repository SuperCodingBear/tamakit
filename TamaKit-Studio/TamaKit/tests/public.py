"""Verify the public model boundary with mixed local files, without writing any ROM to the release."""
import base64
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from tamakit import bases, policy, sharing, studio_lab
from tamakit.gui.server import App, route


def check(root):
    expected = {'P1J', 'P1-EN-retail', 'P2J', 'DIGI-V1', 'DIGI-V2', 'DIGI-V3', 'DIGI-V4'}
    assert set(policy.MODELS) == set(studio_lab.catalog()['models']) == expected
    assert {json.loads(v)['model'] for v in sharing.references().values()} == expected
    with TemporaryDirectory() as ws, TemporaryDirectory() as storage:
        app = App(ws, str(root))
        info = app.info()
        assert info['public'] and {r['id'] for r in info['roms'] + info['pets']} == expected
        assert {r['id'] for r in info['editions']} == set(policy.CLASSIC)
        for pet in info['pets']:
            project = dict(format='tamakit-vintage-project/1', inputs=dict(base=pet['id'],sha256=pet['sha256']))
            app.save('digital',project)
            assert app.load('digital')['project']==project
            project['inputs']['sha256']='0'*64
            assert route(app,'POST','save',{},dict(name='digital',project=project))[0]==400
        for model in ('other', 'digi-invalid', 'test-only', 'unknown'):
            for op in ('catalogue','graphics','digits','scene'):
                assert route(app,'POST','pets/'+op,{},dict(model=model))[0]==400
        for base in ('P1-x','P2-x','P1/en','P2-x/en','unknown'):
            for op in ('build','save','five/build'):
                assert route(app,'POST',op,{},dict(base=base,name='x',project=dict(inputs=dict(base=base))))[0]==400
        inputs = sorted(root.glob('*.bin'))
        digital = {p['file'] for p in info['pets']}
        for path in inputs:
            if path.name not in digital:
                for op in ('room','build','survey','text'):
                    assert route(app,'POST','pets/'+op,{},dict(file=path.name,slots=True))[0]==400
        classic = Path(app.found()['P1J'][1]['file']).read_bytes()
        assert bases.recognise(classic + bytes(4096))
        assert not bases.recognise(classic + bytes(4095) + b'X')
        def item(name,data):
            return dict(name=name,b64=base64.b64encode(data).decode())
        local = App(ws,storage)
        report = local.web_roms([item(p.name,p.read_bytes()) for p in inputs],[])
        valid = {p.name for p in inputs if p.name in digital or bases.recognise(p.read_bytes())}
        assert {p.name for p in Path(storage).iterdir()} == valid
        assert {r['file'] for r in report['rejected']} == {p.name for p in inputs} - valid
        for name in valid:
            p = Path(storage,name)
            raw = p.read_bytes()
            bad = raw[:-1] + bytes([raw[-1]^1])
            assert local.web_roms([item(name,bad)],[])['rejected']
            assert p.read_bytes() == raw
        print('Verified 7 public editions,',len(inputs)-len(valid),'unsupported files and',len(valid),'altered files')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
