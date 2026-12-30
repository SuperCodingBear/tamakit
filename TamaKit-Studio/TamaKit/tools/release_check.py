"""Private release gate. Inspect bytes and provenance. Do not print or write cartridge material.
Run from TamaKit with PYTHONPATH=. and pass the local input directory and candidate ZIP.
"""
import zlib
import ast,base64,collections,hashlib,io,json,re,sys,zipfile
from pathlib import Path,PurePosixPath
from tamakit import bases,otherpets,studio_lab,compiler,sharing
from tools.semantic import Index

def sha(data):
    return hashlib.sha256(data).hexdigest()

def inputs(root):
    bag={v[1]['sha256']:v[0] for v in compiler._scan_roms(str(root)).values()}
    need={v.get("original") for v in studio_lab.catalog()["models"].values()}-{None}
    for p in Path(root).glob("*.bin"):
        data=p.read_bytes()
        if sha(data) in need:bag[sha(data)]=bases.words(data)
    if len(bag)!=7 or set(bag)!=need|set(bases.BASES):raise ValueError("All seven exact local inputs are required")
    return list(bag.values())

def files(data,prefix='',depth=0):
    if depth>4:raise ValueError('archive depth')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names=set()
        if sum(f.file_size for f in z.infolist())>150_000_000:raise ValueError('archive size')
        for f in z.infolist():
            name=f.filename
            if '!' in name or name in names or '..' in PurePosixPath(name).parts or name.startswith('/') or '\\' in name:raise ValueError('unexpected path')
            names.add(name)
            if f.is_dir():continue
            b=z.read(f)
            key=prefix+name
            yield key,b
            if b.startswith(b'PK\x03\x04') or name.endswith('.zip'):
                yield from files(b,key+'!',depth+1)

def windows(x,n):
    for i in range(len(x)-n+1):yield x[i:i+n]

class Check:
    def __init__(self,originals,semantic=None):
        self.semantic = semantic
        self.asm = collections.Counter()
        self.originals=originals
        self.issues=set()
        self.code={tuple(v) for w in originals for v in windows(w,6) if len(set(v))>=3}
        self.short={tuple(v) for w in originals for v in windows(w,3) if len(set(v))>=3}
        self.art=set()
        for w in originals:
            for v in windows(w,8):
                if all(x>>8==9 for x in v[:7]) and v[-1]>>8 in (1,9) and len(set(v))>=4:
                    self.art.update(otherpets._variants([x&255 for x in v]))
        if semantic:
            self.art.update(semantic.tiles)
        self.binary=set()
        for w in originals:
            block=b''.join(x.to_bytes(2,'big') for x in w)
            self.binary.update((block,bytes(b for x in w for b in (x&255,x>>8))))
            for offset in (0,1):
                words=w[offset:len(w)-offset]
                self.binary.add(bytes.fromhex(''.join('%03x'%v for v in words)))
                self.binary.add(bytes(t for a,b in zip(words[::2],words[1::2])
                                      for t in (a&255,(a>>8)|((b&15)<<4),b>>4)))
        # Key candidate prefixes for raw, swapped and packed binary streams.
        self.signatures={x[i:i+30] for x in self.binary for i in range(0,len(x)-29,1) if len(set(x[i:i+30]))>=7}
        self.prefix={x[:4]for x in self.signatures}
    def hit(self,why):
        self.issues.add((self.name,why))
    def raw(self,b,depth=0):
        if b.startswith((b'\x89PNG',b'GIF87a',b'GIF89a',b'RIFF',b'BM\x00\x00',b'OggS',b'ID3')):
            self.hit('embedded media')
        if b.startswith((b'\x1f\x8b',b'x\x9c',b'x\xda',b'x\x01')):
            try:
                if depth>=2: self.hit('unreviewed compressed layer')
                else:
                    obj=zlib.decompressobj(47)
                    inflated=obj.decompress(b,2_000_000)
                    if not obj.eof:self.hit('unreviewed compressed layer')
                    else:self.raw(inflated,depth+1)
            except zlib.error:pass
        if b[:4]==b'PET1':self.hit('machine snapshot')
        if len(b)>=9000 and any(x in b for x in self.binary):self.hit('full image')
        for i in range(len(b)-29):
            if b[i:i+4] in self.prefix and b[i:i+30] in self.signatures:
                self.hit('binary sequence');break
    def nums(self,v):
        if any(tuple(x) in self.code for x in windows(v,6)):self.hit('word run')
        if any(tuple(x) in self.art for x in windows(v,8)):self.hit('graphic columns')
    def walk(self,v):
        if isinstance(v,dict):
            if 'min_care_mistakes' in v and v.get('character',16)<12:self.hit('stock evolution record')
            if v.get('format') in ('tamakit-mod/1','tamakit-patch/1','tamakit-pet/1'):self.hit('unsafe container')
            for x in v.values():self.walk(x)
        if isinstance(v,(list,tuple)):
            if all(type(t)==int for t in v):self.nums(v)
            if len(v)>=8 and all(isinstance(x,str) and len(x)>=8 and set(x)<=set('.#01')for x in v):
                for rows in windows(v,8):
                    cols=[sum(1<<k for k,t in enumerate(col) if t in '#1')for col in zip(*rows)]
                    if any(tuple(x)in self.art for x in windows(cols,8)):self.hit('graphic rows')
            for x in v:self.walk(x)
    def scan(self,key,b):
        self.name=key
        suffix=Path(key).suffix.lower()
        if suffix in ('.rom','.bin','.sav','.tkpet','.patch','.ips','.lst','.wav','.png','.gif','.bmp','.raw','.bps','.dmp','.private','.state','.jpg','.jpeg','.webp','.mp3','.ogg','.flac','.mid') or key.endswith(('patch.json','.origin.json','.report.json','.diagnostics.json')):
            self.hit('private file')
        if b.startswith(b'PK\x03\x04'):return
        self.raw(b)
        if suffix in ('.wasm','.pyc', '.so') or 'python_stdlib.zip!' in key:return
        try:t=b.decode('utf-8')
        except UnicodeDecodeError:
            self.hit('unreviewed binary');return
        if suffix in ('.json','.tkmod'):
            obj=json.loads(t);self.walk(obj)
            if self.semantic:self.semantic.compare(obj,self.hit)
            if suffix=='.tkmod':
                try:
                    expected=sharing.checked_reference(obj)
                    if b!=sharing.reference_file(expected['model']+'-'+expected['preset']+'.tkmod'):
                        self.hit('invalid reference')
                except (ValueError,KeyError,TypeError):
                    self.hit('invalid reference')
        if suffix=='.py':
            for n in ast.walk(ast.parse(t)):
                if isinstance(n,ast.Constant) and isinstance(n.value,bytes) and len(n.value)>=8:
                    self.raw(n.value)
                    self.nums(n.value)
                if isinstance(n,ast.Call) and any(a.arg=='expect' and isinstance(a.value,ast.List) and all(isinstance(v,ast.Constant) for v in a.value.elts)for a in n.keywords):
                    self.hit('literal hook check')
                if isinstance(n,(ast.List,ast.Tuple)):
                    if self.semantic:
                        def emit(vals):
                            if any(tuple(x) in self.code for x in windows(vals,6)):
                                self.hit('literal assembly at '+str(n.lineno))
                            self.nums([v&255 for v in vals if type(v)==int and v>>8 in (1,9)])
                        self.semantic.assembly(n,emit,self.hit,self.asm)
                    xs=[e.value if isinstance(e,ast.Constant) else None for e in n.elts]
                    if any(tuple(x) in self.short for x in windows(xs,3)):self.hit('short word list at '+str(n.lineno))
                    self.walk(xs)
                    if self.semantic and len(n.elts)>=3:
                        try:items=ast.literal_eval(n)
                        except (ValueError,TypeError):continue
                        self.semantic.compare(items,self.hit)
                        if all(isinstance(x,(tuple,list)) and len(x)==2 and all(type(i)==int for i in x) for x in items):
                            for side in (0,1):
                                seq=[x[side] for x in items]
                                # A vector of sequential RAM offsets with nibble values is a test input.
                                if side==0 and seq==list(range(seq[0],seq[0]+len(seq))) and all(0<=v<16 for _,v in items):
                                    continue
                                if any(tuple(x) in self.short for x in windows(seq,3)):
                                    self.hit('paired instructions at '+str(n.lineno))
                if isinstance(n,ast.Dict) and n.keys:
                    try:d=ast.literal_eval(n)
                    except (ValueError,TypeError):continue
                    if self.semantic:
                        self.semantic.compare(d,self.hit)
                        if self.semantic.relative(d):self.hit('relative instructions at '+str(n.lineno))
                    if len(d)>=3 and all(type(k)==type(x)==int for k,x in d.items()) and any(sum(0<=k<len(w) and w[k]==a for k,a in d.items())>=3 for w in self.originals):
                        self.hit('address literals')
        if 'site/pyodide/' in key:return
        if self.semantic:
            for m in re.finditer(r'(?i)(?:(?:[a-g](?:#|b)?[6-8]|p[0-7]|-):[0-9]{1,3}[ ,|]+){3,}(?:[a-g](?:#|b)?[6-8]|p[0-7]|-):[0-9]{1,3}',t):
                if self.semantic.sound_match(m[0]):self.hit('stock note timing')
            for m in re.finditer(r'(?i)(?<![0-9a-f])(?:[0-9a-f]{3}[ \t]+){5,}[0-9a-f]{3}(?![0-9a-f])',t):
                self.nums([int(v,16) for v in m[0].split()])
        for m in re.finditer(r'(?<![\w])(?:[A-F0-9.]{3} ){3,}[A-F0-9.]{3}(?!\w)',t):
            if '.' in m[0]:
                if not key.endswith('/faicons.js'):self.hit('masked word pattern')
            else:self.nums([int(x,16) for x in m[0].split()])
        for m in re.finditer(r'(?:(?:0[xX][0-9A-Fa-f]{1,3}|\b\d{1,4})\b\s*,\s*){5,}(?:0[xX][0-9A-Fa-f]{1,3}|\d{1,4})',t):
            self.nums([int(x,16 if x.strip().lower().startswith('0x') else 10) for x in m[0].split(',')])
        for x in re.findall(r'[a-fA-F0-9]{18,}',t):
            for off in range(3):
                self.nums([int(x[i:i+3],16)for i in range(off,len(x)-2,3)])
            if len(x)%2==0:
                decoded=bytes.fromhex(x)
                self.raw(decoded)
                self.nums(decoded)
        for x in re.findall(r'[A-Za-z0-9+/]{40,}={0,2}',t):
            try:d=base64.b64decode(x,validate=True)
            except ValueError:continue
            self.raw(d)
            self.nums(d)
        for r in re.findall(r'''(?:["'][.#01]{8,}["']\s*,?\s*){8,}''',t):
            self.walk(re.findall(r'[.#01]{8,}',r))
def verify_container(raw):
    # Detect extra members, duplicate names, archive/member comments, trailers,
    # unlisted local headers, prefix data or arbitrary bytes in metadata.
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        end=raw.rfind(b'PK\x05\x06')
        if (end!=len(raw)-22 or z.comment or z.start_dir+sum(46+len(f.filename.encode()) for f in z.infolist())!=end):
            raise ValueError('Unexpected archive metadata')
        cursor=0
        for f in z.infolist():
            if (f.header_offset!=cursor or f.date_time!=(2026,1,1,0,0,0) or f.flag_bits or
                f.extra or f.comment or f.is_dir() or f.external_attr!=0o100644<<16 or
                f.compress_type!=zipfile.ZIP_DEFLATED or f.internal_attr):
                raise ValueError('Unexpected member metadata')
            header=f.FileHeader()
            if raw[cursor:cursor+len(header)]!=header:raise ValueError('Noncanonical local header')
            cursor += len(header)+f.compress_size
        if cursor!=z.start_dir:raise ValueError('Unlisted data')


def main(root,archive):
    semantic=Index(root)
    from tools.art_guard import generate
    from tamakit import artcheck
    artcheck.guard()
    if not set(json.loads(generate(semantic,root))).issubset(artcheck.guard()):
        raise ValueError("Artwork exclusion list is missing public reference entries")
    index=Check(inputs(root),semantic)
    print('Models',len(semantic.stats),'decoded totals',dict(sum((collections.Counter(v) for v in semantic.stats.values()),collections.Counter())))
    manifest=json.loads(Path(__file__).with_name('approved.json').read_text())
    manifest["TamaKit-Studio/TamaKit/tools/approved.json"]=sha(Path(__file__).with_name("approved.json").read_bytes())
    all_files={}
    raw=Path(archive).read_bytes()
    for key,b in files(raw):
        if key in all_files:raise ValueError('duplicate name')
        all_files[key]=sha(b)
        index.scan(key,b)
    for k in sorted(set(manifest)|set(all_files)):
        if k=="TamaKit-Studio/TamaKit/tools/approved.json":
            if all_files.get(k)!=sha(Path(__file__).with_name('approved.json').read_bytes()):
                index.issues.add((k,'wrong inventory'))
        elif manifest.get(k)!=all_files.get(k):
            index.issues.add((k,'not approved or missing'))
    for name,payload in sharing.references().items():
        # Validate every allowed token, including presets absent from the sample folder.
        index.scan('runtime/'+name,payload)
    for payload in sharing.reports().values():
        members=list(files(payload))
        if [k for k,_ in members]!=['summary.json']:
            index.issues.add(('support','unexpected attachment'))
        for k,b in members:index.scan('support/'+k,b)
    if not index.issues:
        verify_container(raw)
    print('Static assembly checks',dict(index.asm))
    print(len(all_files),'files including nested archives, 7 local sources,',len(index.issues),'findings')
    for row in sorted(index.issues):print(*row)
    return int(bool(index.issues))
if __name__=='__main__':sys.exit(main(*sys.argv[1:]))
