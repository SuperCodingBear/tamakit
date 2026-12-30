"""Selectable games in one standard 16 KiB P1 or P2 image."""
import argparse
import json
import struct
from pathlib import Path
from . import arcade, bases, compiler, graphics, mod, scene, validate

NAMES = ('GUESS', 'SLOTS', '21', 'BEAM', 'BOLT')


def programs(seven=False):
    scenes = Path(bases.REPO) / 'games' / 'scenes'
    slots, twenty = graphics.lower(graphics.source()).portable()
    if seven:
        slots = json.loads((scenes.parent / 'slots.json').read_text())
        for side in ('l','r'):
            rows = slots['pictures']['frame_'+side]['rows']
            rows[:] = ['####' if i in (0,15) else
                       ('#'+row[1:] if side == 'l' else row[:-1]+'#')
                       for i,row in enumerate(rows)]
    return [slots, twenty, scene.arcade_beam(),
            scene.portable(json.loads((scenes / 'bolt.json').read_text()))]


def project(key, seven=False, eight=False):
    seven = seven or eight
    if not key.startswith(('P1', 'P2')):
        raise ValueError('The arcade preset requires P1 or P2')
    games = programs(seven)
    if tuple(g['title'] for g in games) != NAMES[1:]:
        raise ValueError('Unexpected arcade game order')
    p = arcade.project(key, games)
    menu = next(m for m in p['modules'] if m['use'] == 'game_menu')
    menu['params']['names'][0] = 'HI-LO' if key.startswith('P2') else NAMES[0]
    p['name'] = key[:2] + ' Five'
    if seven:
        menu['params']['games'].extend(['MG_fish','MG_stack'])
        menu['params']['names'].extend(['FISH','STACK'])
        p['modules'].append(dict(use='fish_stack', params=dict(floors=6, catches=5)))
        p['name'] = key[:2] + ' Seven'
    if eight:
        menu['params']['games'].append('MG_rush')
        menu['params']['names'].append('RUSH')
        p['modules'][-1]['params']['games'] = ['fish','stack','rush']
        p['name'] = key[:2] + ' Eight'
    if seven or key.startswith('P2'):
        p['compact_games'] = True
    return p


def select(source, titles):
    """Install individual arcade games into a copy of a one-egg project."""
    from copy import deepcopy
    from .fit import _insert
    p = deepcopy(source)
    menu = next((m for m in p['modules'] if m['use']=='game_menu'), None)
    preset = project(p['inputs']['base'], eight=True)
    settings = next(m['params'] for m in preset['modules'] if m['use']=='game_menu')
    catalog = dict(zip(settings['names'][1:], settings['games'][1:]))
    if p['inputs']['base'].startswith('P1'):
        catalog['HI-LO'] = 'MG_hilo'
        if 'HI-LO' in titles:
            hilo = json.loads((Path(bases.REPO) / 'games/hilo.json').read_text())
            preset['modules'].append(dict(use='minigame', params=dict(program=hilo)))
    if len(set(titles)) > 7:
        raise ValueError('Keep up to seven extras alongside the original game.')
    if set(titles) - catalog.keys():
        raise ValueError('Unknown arcade game')
    old = menu.get('params', {}) if menu else {}
    if menu and (not old.get('games') or old['games'][0] != 'stock' or
                 set(old['games'][1:]) - set(catalog.values())):
        raise ValueError('This project has a custom game menu. Edit it in Advanced to keep its entries.')
    mods = {m['use'] for m in p['modules']}
    if mods & {'two_eggs','p2_two_eggs'}:
        raise ValueError('The arcade picker supports single-egg builds.')
    wanted = {code for title,code in catalog.items() if title in titles}
    saved = {}
    native = {}
    keep = []
    for m in p['modules']:
        if m['use']=='minigame':
            prog = m['params']['program']
            code = 'MG_'+prog['name'] if isinstance(prog,dict) else None
            if code in catalog.values():
                if code not in old.get('games',[]):
                    raise ValueError('An existing game outside the menu uses this name. Edit it in Advanced.')
                saved[code] = m['params']
                continue
        if m['use']=='fish_stack':
            native = m.get('params',{})
            continue
        if m is not menu:
            keep.append(m)
    p['modules'] = keep
    p.pop('placement',None)
    if not wanted:
        # Keep the table layout needed by user-added characters.
        from .modules import get
        if menu and not any('helpers' in get(m['use']).requires for m in keep):
            p['modules'] = [m for m in keep if m['use']!='helpers']
        return p
    p.update(target='emulator16',compact_games=True)
    for use in ('no_lcd_test','overlay_repack','bank1_tables','overlays_bank1','helpers'):
        if use not in mods:
            _insert(p,use)
    selected = [(name,code) for name,code in catalog.items() if code in wanted]
    _insert(p,'game_menu',dict(games=['stock']+[code for _,code in selected],
                              names=[settings['names'][0]]+[name for name,_ in selected]))
    for m in preset['modules']:
        if m['use']=='minigame':
            code = 'MG_'+m['params']['program']['name']
            if code in wanted:
                _insert(p,'minigame',saved.get(code,m['params']))
    games = [name.lower() for name,_ in selected if name in ('FISH','STACK','RUSH')]
    if games:
        _insert(p,'fish_stack',dict(native,games=games))
    return p


def build(roms, key, seven=False, eight=False, *, destination=None):
    seven = seven or eight
    p = project(key, seven, eight)
    c = compiler.Compiler(p, str(roms)).build()
    findings = validate.static(c)
    if validate.summary(findings)['error']:
        raise compiler.ValidationError(findings)
    base = c.inputs['base']
    p2 = c.base_info['family'] == 'P2'
    if p2:
        if (c.out[0x606:0x6a6] != list(base[0x606:0x6a6]) or
                c.out[0x6a7:0x6de] != list(base[0x6a7:0x6de]) or
                c.out[0x6a6] != (0x600 | (c.labels['game_menu.hlEnd'] & 255))):
            raise ValueError('Unexpected stock HI-LO code or return path')
    elif c.out[0x624:0x6c4] != list(base[0x624:0x6c4]) or c.out[0x6c4] != 0x6fe:
        raise ValueError('Unexpected stock GUESS code or return path')
    entries = [0x606 if p2 else 0x624] + [c.labels['MG_' + m['params']['program']['name']]
                         for m in p['modules'] if m['use'] == 'minigame']
    if seven:
        entries.extend([c.labels['MG_fish'], c.labels['MG_stack']])
    if eight: entries.append(c.labels["MG_rush"])
    titles = [name for name, _ in c.shared['game_menu']]
    if len(c.out) != 8192 or len(set(entries)) != len(titles):
        raise ValueError('Invalid arcade image')
    info = dict(base=key, target=c.target, games=dict(zip(titles, entries)),
                stock_return=c.labels['game_menu.hlEnd'] if p2 else 0x6fe,
                free=[c.ledger.state[i:i+4096].count('free') for i in (0, 4096)],
                largest_page_gap=[max((end-start+1 for start, end in c.ledger.free_runs(i, i+4095)),
                                      default=0) for i in (0, 4096)],
                packing=c.report()['packing'])
    bundle = mod.reference(key, "eight" if eight else "seven" if seven else "five")
    if destination is not None:
        from .provenance import record
        info['origin'] = record(destination,c.rom_bytes(),c.origin)
    return c.rom_bytes(), info, bundle


def menu_state(path, count=5):
    """Reach the menu with regular buttons and convert harness time to live ticks."""
    from . import emu
    state = path.with_suffix('.st')
    run = emu.run(path, 354, emu.menu(350, 3), save_state=state, shotstep=4096, fetched=True)
    if 0x706 not in run['fetched'] or run['ram'][-1][0x76] != str(count):
        raise ValueError('Did not reach the game menu')
    return state.read_bytes()[:-4] + struct.pack('<Q', 354 * 32768)


