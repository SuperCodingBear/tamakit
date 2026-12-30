"""Private output inspection. Reports counts only. Compare emitted code with every local input."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import sys

from tools.semantic import Index, chunks
from tamakit import bases, provenance


class Audit:
    def __init__(self,root):
        self.index = Index(root)
        self.windows = {part for w in self.index.source.values() for part in chunks(w,6)
                        if len(set(part))>=3}
        self.by_hash = {provenance.fingerprint(provenance.encoded(v)):v for v in self.index.source.values()}

    def compare(self,doc,data):
        provenance.validate(doc)
        if doc['output']!=provenance.fingerprint(data) or doc['words']*2!=len(data):
            raise ValueError('Mismatched build')
        sources=[self.by_hash[h] for h in doc['inputs']]
        w=bases.words(data)
        writers=[]
        for lo,hi,kind,writer,source,addr in doc['ranges']:
            if kind in ('direct','copied'):
                if w[lo:hi]!=sources[source][addr:addr+hi-lo]:
                    raise ValueError('Wrong local source range')
                if kind=='direct' and (source!=0 or addr!=lo):
                    raise ValueError('Wrong in-place attribution')
            if kind=='padding' and (lo<len(sources[0]) or any(x!=bases.EMPTY for x in w[lo:hi])):
                raise ValueError('Invalid padding')
            writers.extend([writer if kind=='derived' else None]*(hi-lo))
        # A private derived match can be a decoded table, relocation, repeated
        # calling convention or synthesized code. It is never cleared for sharing.
        found=Counter()
        for i,run in enumerate(chunks(w,6)):
            if writers[i] and all(writers[i:i+6]) and run in self.windows:
                found[writers[i]]+=1
        return dict(doc['counts'],derived_matches=sum(found.values())),found


@lru_cache(maxsize=1)
def local(root):
    return Audit(root)


if __name__=='__main__':
    audit=Audit(sys.argv[1])
    for f in Path(sys.argv[2]).glob('*/rom.origin.json'):
        counts,_=audit.compare(json.loads(f.read_text()), f.with_name('rom.bin').read_bytes())
        print(counts)
