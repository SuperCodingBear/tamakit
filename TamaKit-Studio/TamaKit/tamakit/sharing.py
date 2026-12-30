"""The only shareable byte strings. Never serialize an editor object, job or workspace."""
from functools import lru_cache
from io import BytesIO
import json
from types import MappingProxyType
from zipfile import ZipFile, ZipInfo
from . import mod, studio_lab, __version__


@lru_cache(maxsize=1)
def references():
    approved = {}
    for key, model in studio_lab.catalog()['models'].items():
        if 'project' in model:
            records = [mod.reference(key,p) for p in ('friends','five','seven','eight')]
        else:
            records = [dict(format='tamakit-vintage-reference/2',model=key,sha256=model['original'],
                            preset=p) for p in (('standard','trio') if 'trio' in model else ('standard',))]
        for r in records:
            name = key+'-'+r['preset']+'.tkmod'
            if name in approved:
                raise ValueError('Non-unique reference')
            approved[name] = json.dumps(r,separators=(',',':')).encode('ascii')
    return MappingProxyType(approved)


def reference_file(name):
    if type(name) is not str or name not in references():
        raise ValueError('Select a built-in reference.')
    return references()[name]


def checked_reference(obj):
    if type(obj) is not dict or any(type(x) is not str for x in obj.values()):
        raise ValueError('Invalid reference')
    name = obj['model']+'-'+obj['preset']+'.tkmod'
    trusted = json.loads(reference_file(name))
    if obj!=trusted:
        raise ValueError('Reference contains unsupported changes')
    return trusted


@lru_cache(maxsize=1)
def reports():
    # Fixed timestamp, fixed names, fixed status vocabulary. No serialized counts.
    approved = {}
    for browser in (True,False):
        for state in ('done','failed','running','unknown'):
            r = dict(format='tamakit-support/3',version=__version__,browser=browser,status=state)
            stream = BytesIO()
            with ZipFile(stream,'w') as z:
                z.writestr(ZipInfo('summary.json',(2026,1,1,0,0,0)),json.dumps(r,indent=2).encode('ascii'))
            approved[browser,state] = stream.getvalue()
    return MappingProxyType(approved)
