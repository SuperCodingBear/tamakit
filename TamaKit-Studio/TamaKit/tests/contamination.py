"""Negative controls. All source material is supplied by the tester in memory."""
import base64
from io import BytesIO
import json
import sys
import zipfile

from tools.release_check import Check, files, inputs
from tamakit import mod


def test_scanner(root):
    from tools.semantic import Index, transpose
    from tamakit import sound, isa
    semantic = Index(root)
    scanner = Check(inputs(root),semantic)
    cases = []
    def detect(name, data, issue):
        scanner.issues.clear()
        scanner.scan(name, data)
        if (name, issue) not in scanner.issues:
            raise AssertionError((name, issue))
        cases.append(name)
    words = scanner.originals[0][:128]
    raw = b''.join(n.to_bytes(2, 'big') for n in words)
    swapped = b''.join(n.to_bytes(2,'little') for n in words)
    packed = bytes.fromhex(''.join('%03x'%n for n in words))
    for data in (raw, swapped, packed):
        detect('opaque.wasm', b'pad'+data, 'binary sequence')
        detect('text.txt', base64.b64encode(data), 'binary sequence')
    detect('fragment.py', repr(words).encode(), 'word run')
    detect('encoded.json', json.dumps(words).encode(), 'word run')
    detect('table.json', json.dumps(dict(character=0,min_care_mistakes=0)).encode(), 'stock evolution record')
    detect('resume.dat',b'PET1', 'machine snapshot')
    detect('out.patch.json',b'{}','private file')
    detect('asset.rom',b'', 'private file')
    detect('embedded.py', b'check(expect=[0])', 'literal hook check')
    detect('forged.tkmod',json.dumps(dict(mod.reference('P1J','friends'),extra=True)).encode(),'invalid reference')
    cols = next(iter(scanner.art))[::-1]
    detect('tile.json',json.dumps(cols).encode(),'graphic columns')
    rows = [''.join('#' if n & (1<<j) else '.' for n in cols) for j in range(8)]
    detect('picture.json',json.dumps(rows).encode(),'graphic rows')
    def archive(name,data):
        stream = BytesIO()
        with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr(name,data)
        return stream.getvalue()
    nested = archive('site/kit.zip',archive('module.txt',raw))
    for name, data in files(nested):
        if '!' in name:
            detect(name,data,'binary sequence')
    assert cases[-1]=='site/kit.zip!module.txt'
    alt=bytes(b for a,c in zip(words[::2],words[1::2]) for b in (a&255,(a>>8)|((c&15)<<4),c>>4))
    detect('other.wasm',alt,'binary sequence')
    detect('rotated.json',json.dumps(transpose(cols)).encode(),'graphic columns')
    record=next(x for x in semantic.records if 'conditions' in x)
    detect('rule.json',record.encode(),'decoded stock record')
    label=next(iter(semantic.labels))
    detect('letters.json',json.dumps(['%02X'%i for i in label]).encode(),'stock glyph string')
    tune=next(seq for seq in semantic.notes if len(seq)>=5)
    detect('jingle.json',json.dumps(dict(notes=sound.text(tune))).encode(),'stock note timing')
    detect('timing.json',json.dumps(tune).encode(),'stock note timing')
    seq=next(iter(scanner.code))
    detect('mask.py',repr([(x,4095) for x in seq]).encode(),'paired instructions at 1')
    detect('relative.py',repr(dict(enumerate(seq))).encode(),'relative instructions at 1')
    detect('generated.py',repr([('WORD',i) for i in seq]).encode(),'literal assembly at 1')
    print(len(cases),'contamination controls detected')


if __name__ == '__main__':
    test_scanner(sys.argv[1])
