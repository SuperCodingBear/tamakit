from . import Module


class Scenes(Module):
    title = 'Scenes (screens designed in layers)'
    description = ('Screens you design in layers in the app (docs/SCENES.md): each frame is merged into a whole-screen '
                   'picture and shown by the minigame engine until a key is pressed. params: {"scenes": [{"name": "ocean", '
                   '"frames": 4, "hold": 8, "layers": [{"name": "sea", "rows": ["#..."], "x": 0, "y": 8, "frames": [...], '
                   '"move": [1, 0], "wrap": true, "opaque": false}]}], "budget": {"small": 16, "medium": 8, "large": 4}}. '
                   'Each scene is exported as MG_<name>, so game_menu can list it like a game ("games": ["MG_ocean"]). '
                   'Needs helpers; put it before game_menu. "backgrounds": [{"scene": "night", "hours": [20, 6]}, '
                   '{"scene": "party", "special_day": "christmas", "pet": false}] are drawn on the main screen behind the pet '
                   '(the first that holds wins; "pet": false hides the pet). '
                   'Backgrounds need rules (and calendar for special days) after this module.')
    families = ('P1', 'P2')
    requires = ('helpers',)
    params = {'scenes': [], 'budget': None, 'backgrounds': [], 'tiles': None, 'clock': None}     # clock: a scene behind the clock face     # tiles: the editor's tile set (not built)

    def plan(self, b, p):
        from .. import scenes as SC
        from .minigame import place
        scenes = p['scenes'] or []
        if any(g.get('egg') for g in p.get('backgrounds') or []) and any(e['use'] == 'p2_two_eggs' for e in b.c.p['modules']):
            raise ValueError('scenes: egg pictures do not fit beside p2_two_eggs: the two P2 editions fill the second half of the ROM '
                             '(a P2 build with the eggs module has room for them)')
        if not scenes: raise ValueError('scenes: no scenes to add')
        names = [s.get('name') for s in scenes]
        if len(set(names)) != len(names): raise ValueError('scenes: two scenes have the same name')
        # the project's tile budget: how many small / medium / large pictures its layers may use (distinct pictures)
        used = {k: set() for k in SC.SIZES}
        for s in scenes:
            for L in s.get('layers') or []:
                for pic in (L.get('frames') or [L.get('rows')]):
                    k = SC.size_of(pic or ['.'])
                    if k: used[k].add(tuple(pic))
        bud = p.get('budget') or {}
        over = [f'{len(used[k])} {k} (budget {bud[k]})' for k in SC.SIZES if k in bud and len(used[k]) > bud[k]]
        if over: raise ValueError(f'scenes: more pictures than the project\'s tile budget: {", ".join(over)}. Raise the budget or reuse pictures')
        for s in scenes:
            try: prog = SC.program(s); c = SC.cost(s, b.family, b.input('base'))
            except SC.SceneError as e: raise ValueError(f'scenes: {e}') from None
            place(b, prog)
            b.note(f'scene {s["name"]}: {c["frames"]} frames, {c["pieces"]} distinct pieces (about {c["words"]} words)')
        if p.get('backgrounds'): _main_screen(b, p, scenes)
        if p.get('clock'): _clock(b, p, scenes)
        b.note('tile budget used: ' + ', '.join(f'{len(used[k])} {k}' for k in SC.SIZES))


MAIN_DRAW = 0x0052          # main screen: PSET 04; CALL 86 (DRAWCHAR), then the overlays (P1 and P2; docs/ROM_NOTES.md "Screens")


def _main_screen(b, p, scenes):
    """backgrounds and the egg scene: the main screen's pet drawing goes through a hook that first draws the chosen
    scene's next frame. The choice is a RAM nibble the rules set every tick (0 = none)"""
    from .rules import spare_ram
    from .. import scenes as SC
    if _site_hash(b.out[MAIN_DRAW:MAIN_DRAW + 2]) != 'c072839e9b465840f8282cad588f30225f2eb6cd9ea3375e393e5bd4ea9ea418': raise ValueError('scenes: the main screen\'s pet drawing (0x0052) is not as expected on this ROM')
    by = {s['name']: i for i, s in enumerate(scenes)}
    bgs = p.get('backgrounds') or []
    for g in bgs:
        if g.get('scene') not in by: raise ValueError(f'scenes: background / egg: no scene {g.get("scene")!r}')
        if g.get('egg') not in (None, False, True, 'A', 'B', 'C', 'D'): raise ValueError('scenes: "egg" is true (every egg) or the egg it is for, "A"-"D"')
    mods = [e['use'] for e in b.c.p['modules']]
    if bgs and ('rules' not in mods or mods.index('rules') < mods.index(self_id(b))):
        raise ValueError('scenes: backgrounds are chosen by rules: add the rules module after scenes')
    free = [a for a in spare_ram(b.layout) if a not in b.c.ledger.ram]
    SEL, FC = free[:2]
    b.ram(SEL, 'rule variable scn_bg'); b.ram(FC, 'scenes: frame counter')
    nfr = {s['name']: len(SC.frames(s)) for s in scenes}
    used = []                                      # scene names in hook order: index 1.. in the nibble
    def idx(nm):
        if nm not in used: used.append(nm)
        return used.index(nm) + 1
    hide = {}                                      # background index -> the pet is hidden
    for g in bgs:                                  # an egg background hides the egg unless "pet": true
        k = idx(g['scene']); hide[k] = hide.get(k, False) or (g.get('pet') is False) or (g.get('egg') and g.get('pet') is not True)
    egg = None          # the egg is a background with "egg": true (the egg screen draws through 0x0052 too)
    if len(used) > 15: raise ValueError('scenes: at most 15 scenes as backgrounds')
    # rules: nibble = the first background whose time / day holds
    if bgs:
        X = b.shared.setdefault('rules_extra', {'vars': {}, 'rules': []})
        X['vars']['scn_bg'] = {'at': [f'0x{SEL:03X}']}
        cal = b.shared.get('calendar')
        R = [{'name': 'backgrounds: none', 'when': 'tick', 'if': [], 'then': [{'set': 'var:scn_bg', 'value': 0}]}]
        for g in reversed(bgs):                    # later rules win: the first in the list is written last
            alts = [[]]
            if 'hours' in g:
                a, z = g['hours']
                ge = {'ram': ['0x014', '0x015'], 'op': '>=', 'value': a}; lt = {'ram': ['0x014', '0x015'], 'op': '<', 'value': z}
                alts = [[ge, lt]] if a < z else [[ge], [lt]]
            if 'special_day' in g:
                if not cal or g['special_day'] not in cal['events']: raise ValueError(f'scenes: special day {g["special_day"]!r}: add it to the calendar module (before scenes)')
                alts = [x + [{'ram': f'0x{cal["event"]:03X}', 'op': '==', 'value': cal['events'].index(g['special_day']) + 1}] for x in alts]
            if g.get('egg'):                       # only while it is an egg (character 0); "A"-"D": only the egg chosen (M0A, eggs / two_eggs)
                alts = [x + [{'ram': '0x05D', 'op': '==', 'value': 0}] + ([{'ram': '0x00A', 'op': '==', 'value': 2 * 'ABCD'.index(g['egg'])}] if isinstance(g['egg'], str) else []) for x in alts]
            if g.get('hint_for'):                  # once a secret's egg-time conditions hold (its code on the egg, ...)
                alts = [x + hint for x in alts for hint in [_hint(b, g['hint_for'])]]
            for alt in alts:
                R.append({'name': f'background {g["scene"]}', 'when': 'tick', 'if': alt, 'then': [{'set': 'var:scn_bg', 'value': idx(g['scene'])}]})
        X['rules'] += R
    # the hook (bank 0): XP 0, pick the scene, advance the frame counter, draw that frame, then the pet (or not)
    H = [('label', 'ScnHook'), ('CALZ', 0xEF)]
    if egg:
        H += [('LDX', 0x5D), ('LD', 'A', 'MX'), ('CPI', 'A', 0), ('JPNZ', 'scn_noegg'), ('LDI', 'A', egg), ('JP', 'scn_have'), ('label', 'scn_noegg')]
    if bgs: H += [('LDX', SEL & 0xFF), ('LD', 'A', 'MX'), ('CPI', 'A', 0), ('JPZ', 'scn_pet')]
    else: H += [('JP', 'scn_pet')]
    H += [('label', 'scn_have'), ('LDX', FC & 0xFF), ('LD', 'B', 'MX'), ('ADDI', 'B', 1), ('LD', 'MX', 'B')]
    for k, nm in enumerate(used, 1): H += [('CPI', 'A', k), ('JPZ', f'scn_s{k}')]
    H += [('JP', 'scn_pet')]
    blocks = []
    for k, nm in enumerate(used, 1):              # frame = counter mod frames, in B; the scene's own drawing entry
        n = nfr[nm]; pet = not (hide.get(k) or k == egg)
        B = [('label', f'scn_s{k}')]
        if n > 1:
            B += [('LD', 'A', 'B'), ('label', f'scn_m{k}'), ('CPI', 'A', n), ('JPC', f'scn_f{k}'), ('ADDI', 'A', (16 - n) & 15), ('JP', f'scn_m{k}'),
                  ('label', f'scn_f{k}'), ('LD', 'B', 'A'), ('CALZ', 0xF5), ('LDX', 0x00), ('CALL', f'{nm}_draw_n0')]
        else: B += [('CALZ', 0xF5), ('LDX', 0x00), ('CALL', f'{nm}_draw_f0')]
        B += [('JP', 'scn_pet')] if pet else [('RET',)]
        blocks.append(B)
    H += [('label', 'scn_pet'), ('JP', 0x0486)]
    b.block('ScnHook', H, bank=0)
    # the egg screen (eggs module): no rules run there, so the scene is picked here from the egg chosen (M0A): the first
    # egg background for that egg or for every egg (hours, days and hints are not looked at on the egg screen)
    eggs_bg = [g for g in bgs if g.get('egg') and not g.get('hint_for')]
    if eggs_bg:
        E = [('label', 'ScnEgg'), ('CALZ', 0xEF), ('LDM', 'A', 0x0A)]
        for g in eggs_bg:
            k = idx(g['scene'])
            if isinstance(g['egg'], str): E += [('CPI', 'A', 2 * 'ABCD'.index(g['egg'])), ('JPNZ', f'scn_e{k}x{"ABCD".index(g["egg"])}'), ('LDI', 'A', k), ('JP', 'scn_have'), ('label', f'scn_e{k}x{"ABCD".index(g["egg"])}')]
            else: E += [('LDI', 'A', k), ('JP', 'scn_have')]; break
        E += [('JP', 0x0486)]
        b.block('ScnEgg', E, bank=0); b.export('ScnEgg')
    for k, B in enumerate(blocks, 1): b.block(f'ScnBg{k}', B, bank=0)
    b.write_later(MAIN_DRAW, 2, lambda L: [0xE40 | L['ScnHook'] >> 8 & 0x1F, 0x400 | L['ScnHook'] & 0xFF], 'scenes: the main screen draws the background first', expect=_Hook(2, "c072839e9b465840f8282cad588f30225f2eb6cd9ea3375e393e5bd4ea9ea418"))
    b.note(f'scenes: main screen hook at 0x{MAIN_DRAW:04X}; background choice 0x{SEL:03X}' )


def self_id(b): return 'scenes'


def egg_draw(project):
    """what an egg screen calls to draw the egg: the scenes module's ScnEgg (it picks the chosen egg's own picture,
    or the stock egg) when the project has egg backgrounds, else the stock egg drawing at 0x0486"""
    sc = next((m for m in project['modules'] if m['use'] == 'scenes'), None)
    bgs = ((sc or {}).get('params') or {}).get('backgrounds') or []
    return 'ScnEgg' if any(g.get('egg') and not g.get('hint_for') for g in bgs) else 0x0486


EGG_TIME = ('button_code', 'previous_pet', 'generations_reached', 'streak', 'egg')


def _hint(b, name):
    """the rule conditions under which secret `name` is already on its way while the pet is an egg: its button codes
    pressed on the egg, the previous pet, earlier generations, which egg. Its other conditions come later in life"""
    from .. import secret_engine as SE
    design = next((e.get('params') or {} for e in b.c.p['modules'] if e['use'] == 'secrets'), None)
    if not design: raise ValueError('scenes: "hint_for" needs the secrets module (after scenes)')
    sec = next((s for s in design.get('secrets') or [] if s.get('name') == name), None)
    if sec is None: raise ValueError(f'scenes: "hint_for": no secret named {name!r}')
    conds = [c for c in sec.get('conditions') or [] if c['type'] in EGG_TIME and (c['type'] != 'button_code' or c.get('during', 'egg') == 'egg')]
    if not conds: raise ValueError(f'scenes: secret {name!r} has nothing that can hold while it is an egg (a code on the egg, the previous pet, generations, the egg)')
    SE.compile_design(design)                      # the engine's numbering of the codes (_conds reads it)
    return SE._conds(conds, 'this_stage')


CLOCK_CLEAR = 0x05A7        # the clock face: LDX 0x2E; CALZ 12 (flags), then the time is drawn (P1 and P2)
CLOCK_VRAM = 0x40           # the clock screen is the right half of the 64-column buffer, shown scrolled (its caller
                            # clears 0x40-0x7F and 0xC0-0xFF with 0x080D before drawing it)


def _clock(b, p, scenes):
    """a scene behind the clock face: at the face's start, the scene's next frame into the clock screen's half of
    the buffer; the time is drawn over it"""
    from .rules import spare_ram
    from .. import scenes as SC
    nm = p['clock']; sc = next((s for s in scenes if s['name'] == nm), None)
    if sc is None: raise ValueError(f'scenes: clock: no scene {nm!r}')
    if _site_hash(b.out[CLOCK_CLEAR:CLOCK_CLEAR + 2]) != '3b9cca119b73e7159f107f9ba1ab60455cd113ad85628490e11890d6dff07d6b': raise ValueError('scenes: the clock face (0x05A7) is not as expected on this ROM')
    n = len(SC.frames(sc))
    FC = next(a for a in spare_ram(b.layout) if a not in b.c.ledger.ram and a < 0x100); b.ram(FC, 'scenes: clock frame counter')
    H = [('label', 'ScnClock'), ('LDX', 0x2E), ('CALZ', 0x12),
         ('PUSHXP',), ('PUSHXH',), ('PUSHXL',), ('PUSH', 'A'), ('PUSH', 'B'), ('CALZ', 0xEF), ('LDX', FC & 0xFF), ('LD', 'B', 'MX'), ('ADDI', 'B', 1), ('LD', 'MX', 'B')]
    if n > 1:
        H += [('LD', 'A', 'B'), ('label', 'scc_m'), ('CPI', 'A', n), ('JPC', 'scc_f'), ('ADDI', 'A', (16 - n) & 15), ('JP', 'scc_m'),
              ('label', 'scc_f'), ('LD', 'B', 'A'), ('CALZ', 0xF5), ('LDX', CLOCK_VRAM), ('CALL', f'{nm}_draw_n0')]
    else: H += [('CALZ', 0xF5), ('LDX', CLOCK_VRAM), ('CALL', f'{nm}_draw_f0')]
    H += [('POP', 'B'), ('POP', 'A'), ('POPXL',), ('POPXH',), ('POPXP',), ('RET',)]
    b.block('ScnClock', H, bank=0)
    b.write_later(CLOCK_CLEAR, 2, lambda L: [0xE40 | L['ScnClock'] >> 8 & 0x1F, 0x400 | L['ScnClock'] & 0xFF], f'scenes: scene {nm} behind the clock', expect=_Hook(2, "3b9cca119b73e7159f107f9ba1ab60455cd113ad85628490e11890d6dff07d6b"))
    b.note(f'scenes: {nm} behind the clock face')

from ..compiler import Sealed as _Hook

from tamakit.sites import fingerprint as _site_hash
