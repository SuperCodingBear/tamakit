"""Selection and measurement use the same templates as export."""
import json
from pathlib import Path
from . import duo, five, graphics, room, scene, vintage_slots


def selection(body):
    project = five.select(body['project'],body['games'])
    for module in project['modules']:
        if module['use'] == 'fish_stack':
            for field in ('floors','catches'):
                if field in body:
                    value = body[field]
                    if type(value) is not int or not 3 <= value <= 8:
                        raise ValueError('Choose a goal from 3 to 8.')
                    module['params'][field] = value
    return project


def measure(body,roms,workspace):
    try:
        project = selection(body)
    except ValueError as exc:
        return dict(ok=False,error=str(exc))
    result = room.report(project,roms,workspace,check_static=True)
    if not result['ok']:
        return dict(ok=False,error=result['problem']['what'])
    return dict(ok=True, areas=result['areas'], roster=result['roster_notes'],
                tiles=result.get('tiles'), packing=result['packing'])


def native(model):
    if not isinstance(model,str) or model not in vintage_slots.MENUS:
        raise ValueError('Unsupported ROM')
    bolt = json.loads((Path(scene.__file__).resolve().parents[1]/'games/scenes/bolt.json').read_text())
    packs = []
    for names,game in [(['SLOTS','21'],graphics.source()), (['BEAM','BOLT'],duo.source()),
                       (['BEAM'],scene.source()), (['BOLT'],bolt)]:
        try:
            blocks,_ = vintage_slots.assemble(model,game)
            packs.append(dict(names=names,game=game,words=sum(map(len,blocks.values()))))
        except ValueError as exc:
            packs.append(dict(names=names,error=str(exc)))
    return packs
