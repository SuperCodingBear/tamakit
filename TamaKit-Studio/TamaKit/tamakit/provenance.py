"""Private lineage of compiler output. No lineage label ever grants export permission."""
from contextlib import contextmanager
from contextvars import ContextVar
from hashlib import sha256
from pathlib import Path
import json

_active = ContextVar("local_cartridge", default=None)


class InputWord(int):
    """Identity survives list/slice copies. Computed integers lose precise lineage."""
    def __new__(cls, value, source, address):
        w = int.__new__(cls, value)
        w.source, w.address = source, address
        return w

    def __reduce__(self):
        return InputWord, (int(self), self.source, self.address)

    def __and__(self, mask):
        # The assembler and deferred writes clamp all words to the machine width.
        if type(mask) is int and mask == 4095:
            return self
        return int.__and__(self, mask)


def encoded(words):
    return b''.join(w.to_bytes(2, 'big') for w in words)


def fingerprint(data):
    return sha256(data).hexdigest()


@contextmanager
def scope():
    token = _active.set(None)
    try:
        yield
    finally:
        _active.reset(token)


def local_decode(data, words):
    # Some vintage linkers reopen the original byte string partway through a build.
    trace = _active.get()
    if trace is not None and fingerprint(data) == trace.keys[0]:
        return list(trace.originals[0])
    return words


class Trace:
    def __init__(self, inputs):
        self.keys, self.originals = [], []
        self.inputs = {}
        for name in ['base'] + sorted(k for k in inputs if k != 'base'):
            words = inputs[name]
            digest = fingerprint(encoded(words))
            if digest not in self.keys:
                index = len(self.keys)
                self.keys.append(digest)
                self.originals.append(tuple(InputWord(x,index,a) for a,x in enumerate(words)))
            self.inputs[name] = list(self.originals[self.keys.index(digest)])
        self.previous = list(self.originals[0])
        self.writers = ['input'] * len(self.previous)

    def activate(self):
        _active.set(self)

    def checkpoint(self, words, writer):
        if len(words) != len(self.previous):
            raise ValueError('Unexpected vintage image size')
        for i, value in enumerate(words):
            if self.previous[i] is not value:
                self.writers[i] = writer
        self.previous = list(words)

    def seal(self, words, owners=None):
        """Half-open ranges. Each source index refers to a canonical input hash.
        With no exact input object, depend conservatively on every build input.
        """
        if len(words) not in (6144,8192):
            raise ValueError('Unaccounted image length')
        ranges, counts = [], {}
        base = self.originals[0]
        if owners is None:
            owners = self.writers
        if len(owners) != len(words):
            raise ValueError('Incomplete writer ledger')
        for i,w in enumerate(words):
            if not 0 <= w < 4096:
                raise ValueError('Invalid output word')
            writer = owners[i] or ('input' if i<len(base) else 'extension')
            source = offset = None
            if isinstance(w,InputWord):
                source,offset = w.source,w.address
                if w != self.originals[source][offset]:
                    raise ValueError('Source word changed')
                kind = 'direct' if source==0 and offset==i else 'copied'
            elif i >= len(base) and w == 4095 and writer=='extension':
                kind = 'padding'
            else:
                kind = 'derived'
            counts[kind] = counts.get(kind,0)+1
            if (ranges and ranges[-1][2:5]==[kind,writer,source] and
                    (offset is None or ranges[-1][5]+i-ranges[-1][0]==offset)):
                ranges[-1][1] += 1
            else:
                ranges.append([i,i+1,kind,writer,source,offset])
        doc = dict(format='tamakit-private-origin/1', private=True, inputs=self.keys,
                   output=fingerprint(encoded(words)), words=len(words), counts=counts, ranges=ranges)
        validate(doc)
        return doc


def validate(doc):
    at, tally = 0, {}
    if doc.get('private') is not True or not doc['inputs']:
        raise ValueError('Missing private source')
    for start,end,kind,writer,source,offset in doc['ranges']:
        if start!=at or end<=start or not writer:
            raise ValueError('Invalid word coverage')
        if kind in ('direct','copied'):
            if not 0 <= source < len(doc['inputs']) or offset < 0:
                raise ValueError('Invalid local source')
        elif kind not in ('derived','padding') or source is not None or offset is not None:
            raise ValueError('Unclassified word')
        tally[kind] = tally.get(kind,0) + end-start
        at = end
    if at!=doc['words'] or tally!=doc['counts']:
        raise ValueError('Missing or overlapping word range')


def record(path, data, doc):
    validate(doc)
    if len(data)!=doc['words']*2 or fingerprint(data)!=doc['output']:
        raise ValueError('Output does not match the private origin map')
    raw = json.dumps(doc, separators=(',',':')).encode()
    path = Path(path)
    path.with_suffix('.origin.json').write_bytes(raw)
    path.write_bytes(data)
    return dict(private=True, words=doc['words'], counts=doc['counts'], seal=fingerprint(raw))


def checked_read(path, result):
    path = Path(path)
    summary = result.get('origin') or {}
    if not summary.get('private'):
        raise ValueError('This private build has no origin map.')
    raw = path.with_suffix('.origin.json').read_bytes()
    if fingerprint(raw)!=summary['seal']:
        raise ValueError('The private origin map changed.')
    data = path.read_bytes()
    if fingerprint(data)!=result['sha256'] or result['sha256']!=json.loads(raw)['output']:
        raise ValueError('The private build changed. Rebuild it before saving.')
    return data
