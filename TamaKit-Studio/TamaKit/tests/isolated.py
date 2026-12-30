"""Open every supplied preset with only its own exact local input installed."""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from tamakit import studio_lab
from tamakit.gui.server import App
from verify_local import verify


def main(root):
    sources = {}
    for f in Path(root).glob('*.bin'):
        if f.stat().st_size in (12288, 16384):
            sources[hashlib.sha256(f.read_bytes()).hexdigest()] = f
    models = studio_lab.catalog()['models']
    seen = set()
    for f in sorted(Path('../References').glob('*.tkmod')):
        token = json.loads(f.read_text())
        key = token['model']
        assert key not in seen
        seen.add(key)
        with TemporaryDirectory() as inputs, TemporaryDirectory() as ws:
            Path(inputs,'local.bin').write_bytes(sources[token['sha256']].read_bytes())
            app = App(ws,inputs)
            model = models[key].copy()
            if 'project' in model:
                assert list(app.found()) == [key]
                model['project'] = app.mod_open(token)['project']
            else:
                assert token == dict(format='tamakit-vintage-reference/2', model=key,
                                     sha256=model['original'], preset='trio' if 'trio' in model else 'standard')
            verify(key,model,inputs,None)
    assert seen == set(models) and len(seen) == 7


if __name__ == '__main__':
    main(sys.argv[1])
