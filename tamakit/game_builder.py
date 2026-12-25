# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Game builder: a game from pieces and their roles, compiled to the minigame language (docs/GAME_BUILDER.md).

A runner: things come from the right along the ground (or in the air), one per round; B jumps (the player is in the
air for 3 steps). What each piece does when it reaches the player is its role:
  "jump"   on the ground; jump over it (+1 score), or it hits you (+1 hit)
  "catch"  on the ground; stay down to catch it (+1 score); jumping lets it pass (nothing)
  "grab"   in the air; jump to grab it (+1 score); else it flies past (nothing)
  "dodge"  in the air; stay down (+1 score), or it hits you when you jump (+1 hit)
The game ends after "rounds" (1-15) or at "hits" hits; you win with "win" points or more (+1 happy heart).
Pieces (1-2 kinds) are 8 x 8 pictures; each kind is drawn at 8 places (32 x 8 pictures, made here), as STOP does.

"shape": "pattern": a memory game. The pet shows a sequence of marks, one more each round (A's mark on the left,
B's in the middle, C's on the right, each with a beep); the player repeats it with A, B and C. A wrong key, or none
for a while, ends the game. "rounds" (2-6) is the longest sequence; you win with "win" rounds done. "marks": three
8 x 8 pictures (A, B, C), or the ones made here. No pieces or roles.

"together": 2 puts two pieces in flight in each round, the second "gap" (2-6) steps behind the first.

"shape": "fall": things fall down one of three lanes (three steps: top, middle, at the player); the player stands at
the bottom and moves between the lanes with A (left) and B (right). Roles:
  "catch"  be in its lane when it lands (+1 score); else it is missed (nothing)
  "dodge"  be out of its lane (+1 score), or it hits you (+1 hit)
Each kind is drawn at 9 places (three lanes x three heights; 32 x 16 pictures; blank parts are not drawn). A fall
round is three steps, so its "speed" (ticks a step) is 6 unless given.
"""


class BuildError(Exception):
    pass


ROLES = {'jump': 'bottom', 'catch': 'bottom', 'grab': 'top', 'dodge': 'top'}
FALL_ROLES = ('catch', 'dodge')
LANES = (0, 12, 24)                 # the three lanes' columns (multiples of 4, so the lanes share their pieces)
DEFAULT_PLAYER = ['..####..', '.#....#.', '#.#..#.#', '#......#', '#.#..#.#', '#..##..#', '.#....#.', '..####..']


def _pic8(rows):
    if not (isinstance(rows, list) and len(rows) == 8 and all(isinstance(r, str) and len(r) == 8 and not set(r) - set('#.') for r in rows)):
        raise BuildError('pictures are 8 rows of 8 # / .')
    return rows


MARKS = [['...#....', '..##....', '.#######', '########', '.#######', '..##....', '...#....', '........'],     # A: left
         ['..####..', '.######.', '########', '########', '########', '.######.', '..####..', '........'],     # B: a dot
         ['....#...', '....##..', '#######.', '########', '#######.', '....##..', '....#...', '........']]     # C: right
MARK_X = (4, 12, 20)


def _pattern(spec, nm):
    rounds, win, speed = spec.get('rounds', 5), spec.get('win', 3), spec.get('speed', 12)
    if not (2 <= rounds <= 6 and 0 <= win <= rounds and 4 <= speed <= 40): raise BuildError('pattern: rounds 2-6 (the longest sequence), win 0-rounds, speed 4-40 (ticks a mark is shown)')
    marks = spec.get('marks') or MARKS
    if not (isinstance(marks, list) and len(marks) == 3): raise BuildError('pattern: "marks" are three 8 x 8 pictures (A, B, C)')
    pics, names = {}, []
    for k, m in enumerate(marks):
        _pic8(m)
        rows = ['.' * 32] * 16
        for y, r in enumerate(m): rows[4 + y] = ('.' * MARK_X[k] + r + '.' * 32)[:32]
        pics[f'm{k}'] = {'rows': rows}; names.append(f'm{k}')
    S = [f's{j}' for j in range(rounds)]
    cur_from_i = [['if', ['==', 'i', j], [['set', 'cur', S[j]]]] for j in range(rounds)]          # cur = the i-th mark
    show = [['set', 'i', 0], ['set', 'ph', 0],
            ['while', ['<', 'i', 'len'], cur_from_i + [
                ['clear'], ['picture_n', names, 'cur', 0, 'top'], ['present'], ['beep'], ['wait', speed],
                ['clear'], ['present'], ['wait', max(2, speed // 3)], ['add', 'i', 1]]]]
    ask = [['set', 'i', 0], ['set', 'ph', 1],
           ['while', ['<', 'i', 'len'], [
               ['clear'], ['present'], ['idle_reset'], ['set', 'k', 3],
               ['loop', [['wait', 1], ['read_keys'],
                         ['if', ['key', 'A'], [['set', 'k', 0], ['break']]],
                         ['if', ['key', 'B'], [['set', 'k', 1], ['break']]],
                         ['if', ['key', 'C'], [['set', 'k', 2], ['break']]],
                         ['if', ['idle_over'], [['break']]]]],
               ['if', ['==', 'k', 3], [['set', 'bad', 1], ['break']]]] + cur_from_i + [
               ['clear'], ['picture_n', names, 'k', 0, 'top'], ['present'], ['beep'], ['wait', max(4, speed // 2)],
               ['if', ['!=', 'k', 'cur'], [['set', 'bad', 1], ['break']]],
               ['add', 'i', 1]]], ['set', 'ph', 0]]
    start = [['start_checks'], ['pet', 'state', 5], ['pet', 'draw'], ['intro'],
             ['set', 'score', 0], ['set', 'len', 0], ['set', 'bad', 0]] + [['set', v, ['random', 3]] for v in S] + [
             ['while', ['and', ['<', 'len', rounds], ['==', 'bad', 0]], [['add', 'len', 1]] + show + ask + [
                 ['if', ['==', 'bad', 0], [['add', 'score', 1], ['wait', speed]]]]],
             ['score', 'score', rounds],
             ['if', ['>=', 'score', win], [['reward', 'happy'], ['react', 'win']], [['react', 'lose']]],
             ['weight_down'], ['end']]
    return {'name': nm, 'title': spec.get('title', nm.upper())[:5], 'about': spec.get('about', f'built game {nm}'),
            'vars': ['score', 'len', 'i', 'cur', 'k', 'bad', 'ph'] + S, 'pictures': pics, 'start': start, 'blank_pieces': 'skip',
            'prefer': 'fewest_words'}      # the marks straddle the two bands: one piece at a time shares far more (11 pieces, not 36)


def program(spec):
    nm = spec.get('name')
    if not (isinstance(nm, str) and nm.isidentifier() and len(nm) <= 10): raise BuildError('a game "name": letters, digits, _ (at most 10)')
    if spec.get('shape') == 'pattern': return _pattern(spec, nm)
    pieces = spec.get('pieces') or []
    if not 1 <= len(pieces) <= 2: raise BuildError('1 or 2 kinds of piece')
    shape = spec.get('shape', 'runner')
    if shape not in ('runner', 'fall'): raise BuildError('"shape": "runner" (things come from the right), "fall" (things fall down three lanes) or "pattern" (repeat the marks)')
    roles = ROLES if shape == 'runner' else FALL_ROLES
    for p in pieces:
        if p.get('role') not in roles: raise BuildError(f'piece {p.get("name", "?")}: in a {shape} game the role is one of {", ".join(roles)}')
        _pic8(p.get('rows'))
    together, gap = spec.get('together', 1), spec.get('gap', 4)
    if together not in (1, 2) or not 2 <= gap <= 6: raise BuildError('"together": 1 or 2 pieces in flight at once; "gap": 2-6 steps between them')
    if shape == 'fall' or together == 2: return _program2(spec, nm, pieces, shape, together, gap)
    rounds, win, hits, speed = spec.get('rounds', 8), spec.get('win', 5), spec.get('hits', 3), spec.get('speed', 3)
    if not (1 <= rounds <= 15 and 0 <= win <= rounds and 1 <= hits <= 15 and 1 <= speed <= 15): raise BuildError('rounds 1-15, win 0-rounds, hits 1-15, speed 1-15 (ticks a step)')
    player = _pic8(spec.get('player') or DEFAULT_PLAYER)
    pics = {'pl': {'rows': [r + '.' * 4 for r in player]}}     # 12 wide (a multiple of 4)
    names = []
    for k, p in enumerate(pieces):
        for pos in range(8):                    # the piece at columns 4*pos .. 4*pos+7 of a 32 x 8 strip
            rows = [('.' * (4 * pos) + r + '.' * 32)[:32] for r in p['rows']]
            pics[f'k{k}p{pos}'] = {'rows': rows}; names.append(f'k{k}p{pos}')
    kinds = len(pieces)
    def role_at(k):                             # what happens when kind k reaches the player (pos 1)
        r = pieces[k]['role']
        if r == 'jump': return [['if', ['==', 'jump', 0], [['add', 'hits', 1], ['beep']], [['add', 'score', 1]]]]
        if r == 'catch': return [['if', ['==', 'jump', 0], [['add', 'score', 1], ['beep']]]]
        if r == 'grab': return [['if', ['>', 'jump', 0], [['add', 'score', 1], ['beep']]]]
        return [['if', ['>', 'jump', 0], [['add', 'hits', 1], ['beep']], [['add', 'score', 1]]]]
    draw_piece = []
    for k in range(kinds):
        band = ROLES[pieces[k]['role']]
        draw_piece.append(['if', ['==', 'kind', k], [['picture_n', names[8 * k:8 * k + 8], 'pos', 0, band]]])
    step = [['clear'],
            ['if', ['>', 'jump', 0], [['picture', 'pl', 4, 'top']], [['picture', 'pl', 4, 'bottom']]]] + draw_piece + [
            ['present'], ['wait', speed], ['read_keys'],
            ['if', ['key', 'C'], [['quit']]],
            ['if', ['and', ['key', 'B'], ['==', 'jump', 0]], [['set', 'jump', 4]]],
            ['if', ['>', 'jump', 0], [['sub', 'jump', 1]]],
            ['if', ['==', 'pos', 1], [['set', 'met', 1]] + [['if', ['==', 'kind', k], role_at(k)] for k in range(kinds)]],
            ['if', ['==', 'pos', 0], [['break']]],
            ['sub', 'pos', 1]]
    seq = spec.get('sequence')                 # the piece of each round, set by dragging them onto the rounds (else random)
    if seq is not None:
        if not (isinstance(seq, list) and len(seq) == rounds and all(k in range(kinds) for k in seq)): raise BuildError(f'"sequence": one piece kind (0-{kinds - 1}) for each of the {rounds} rounds')
        pick_kind = [['if', ['==', 'left', rounds - i], [['set', 'kind', k]]] for i, k in enumerate(seq) if k]   # kind 0 unless set
        pick_kind = [['set', 'kind', 0]] + pick_kind
    else: pick_kind = [['set', 'kind', ['random', kinds] if kinds > 1 else 0]]
    start = [['start_checks'], ['pet', 'state', 5], ['pet', 'draw'], ['intro'],
             ['set', 'score', 0], ['set', 'hits', 0], ['set', 'left', rounds],
             ['while', ['>', 'left', 0], [
                 ['set', 'pos', 7], ['set', 'jump', 0], ['set', 'met', 0]] + pick_kind + [
                 ['loop', step],
                 ['sub', 'left', 1],
                 ['if', ['>=', 'hits', hits], [['set', 'left', 0]]]]],
             ['score', 'score', rounds],
             ['if', ['>=', 'score', win], [['reward', 'happy'], ['react', 'win']], [['react', 'lose']]],
             ['weight_down'], ['end']]
    # the round counter is 'left', not 'rounds': a built game may end early on hits (the play checks expect all rounds of a 'rounds')
    return {'name': nm, 'title': spec.get('title', nm.upper())[:5], 'about': spec.get('about', f'built game {nm}'),
            'vars': ['score', 'hits', 'left', 'pos', 'jump', 'kind', 'met'], 'pictures': pics, 'start': start}


def _kinds(spec, kinds, rounds, together):
    """statements setting k0 (and k1) for this round: from "sequence" (one kind a piece, in order) or at random"""
    seq = spec.get('sequence')
    if seq is None: return [['set', f'k{s}', ['random', kinds] if kinds > 1 else 0] for s in range(together)]
    if not (isinstance(seq, list) and len(seq) == rounds * together and all(k in range(kinds) for k in seq)):
        raise BuildError(f'"sequence": one piece kind (0-{kinds - 1}) for each of the {rounds * together} pieces ({rounds} rounds x {together})')
    out = [['set', f'k{s}', 0] for s in range(together)]
    for i in range(rounds):
        for s in range(together):
            if seq[i * together + s]: out.append(['if', ['==', 'left', rounds - i], [['set', f'k{s}', seq[i * together + s]]]])
    return out


def _program2(spec, nm, pieces, shape, together, gap):
    """two pieces in flight (runner), or the fall shape (one or two pieces). A slot s has its place p<s> (counting down
    to the player; 15 = gone) and kind k<s> (and lane l<s> in fall)."""
    rounds, win, hits, speed = spec.get('rounds', 8), spec.get('win', 5), spec.get('hits', 3), spec.get('speed', 3 if shape == 'runner' else 6)
    if not (1 <= rounds <= 15 and 0 <= win <= rounds * together and 1 <= hits <= 15 and 1 <= speed <= 15):
        raise BuildError(f'rounds 1-15, win 0-{rounds * together} (points: one a piece), hits 1-15, speed 1-15 (ticks a step)')
    player = _pic8(spec.get('player') or DEFAULT_PLAYER)
    kinds, slots, pics, names = len(pieces), range(together), {}, {}
    hit = [['add', 'hits', 1], ['beep']]
    if shape == 'runner':
        pics['pl'] = {'rows': [r + '.' * 4 for r in player]}
        for k, p in enumerate(pieces):
            names[k] = []
            for pos in range(8):
                pics[f'k{k}p{pos}'] = {'rows': [('.' * (4 * pos) + r + '.' * 32)[:32] for r in p['rows']]}; names[k].append(f'k{k}p{pos}')
        start_p = [7, 7 + gap]; meet = 1
        def role(k, s):
            r = pieces[k]['role']
            if r == 'jump': return [['if', ['==', 'jump', 0], hit, [['add', 'score', 1]]]]
            if r == 'catch': return [['if', ['==', 'jump', 0], [['add', 'score', 1], ['beep']]]]
            if r == 'grab': return [['if', ['>', 'jump', 0], [['add', 'score', 1], ['beep']]]]
            return [['if', ['>', 'jump', 0], hit, [['add', 'score', 1]]]]
        def draw(s):
            return [['if', ['<', f'p{s}', 8], [['if', ['==', f'k{s}', k], [['picture_n', names[k], f'p{s}', 0, ROLES[pieces[k]['role']]]]] for k in range(kinds)]]]
        draw_player = [['if', ['>', 'jump', 0], [['picture', 'pl', 4, 'top']], [['picture', 'pl', 4, 'bottom']]]]
        keys = [['if', ['and', ['key', 'B'], ['==', 'jump', 0]], [['set', 'jump', 4]]], ['if', ['>', 'jump', 0], [['sub', 'jump', 1]]]]
        setup = [['set', 'jump', 0]]
        vars_ = ['score', 'hits', 'left', 'jump', 'p0', 'k0', 'p1', 'k1']
    else:
        pics['pl'] = {'rows': player}
        for k, p in enumerate(pieces):
            names[k] = []
            for lane, x in enumerate(LANES):
                for step, y in enumerate((0, 4, 8)):        # top band, between the bands, the bottom band (at the player)
                    rows = ['.' * 32] * 16
                    for yy, r in enumerate(p['rows']): rows[y + yy] = ('.' * x + r + '.' * 32)[:32]
                    pics[f'k{k}l{lane}s{step}'] = {'rows': rows}; names[k].append(f'k{k}l{lane}s{step}')
        start_p = [2, 2 + gap]; meet = 0
        def role(k, s):
            if pieces[k]['role'] == 'catch': return [['if', ['==', 'lane', f'l{s}'], [['add', 'score', 1], ['beep']]]]
            return [['if', ['==', 'lane', f'l{s}'], hit, [['add', 'score', 1]]]]
        def draw(s):           # picture index: lane * 3 + (2 - place)
            return [['if', ['<', f'p{s}', 3], [['set', 'ix', f'l{s}'], ['add', 'ix', f'l{s}'], ['add', 'ix', f'l{s}'], ['add', 'ix', 2], ['sub', 'ix', f'p{s}']] +
                     [['if', ['==', f'k{s}', k], [['picture_n', names[k], 'ix', 0, 'top']]] for k in range(kinds)]]]
        draw_player = [['if', ['==', 'lane', i], [['picture', 'pl', x, 'bottom']]] for i, x in enumerate(LANES)]
        keys = [['if', ['and', ['key', 'A'], ['>', 'lane', 0]], [['sub', 'lane', 1]]], ['if', ['and', ['key', 'B'], ['<', 'lane', 2]], [['add', 'lane', 1]]]]
        setup = [['set', f'l{s}', ['random', 3]] for s in slots]
        vars_ = ['score', 'hits', 'left', 'lane', 'ix', 'p0', 'k0', 'l0', 'p1', 'k1', 'l1']
    step = [['clear']] + [x for s in slots for x in draw(s)] + draw_player + [
        ['present'], ['wait', speed], ['read_keys'], ['if', ['key', 'C'], [['quit']]]] + keys
    for s in slots:            # a piece at the player: its role, then it is gone; the others move on
        step.append(['if', ['==', f'p{s}', meet], [['if', ['==', f'k{s}', k], role(k, s)] for k in range(kinds)] + [['set', f'p{s}', 15]],
                     [['if', ['<', f'p{s}', 15], [['sub', f'p{s}', 1]]]]])
    step.append(['if', ['==', f'p{together - 1}', 15], [['break']]])
    start = [['start_checks'], ['pet', 'state', 5], ['pet', 'draw'], ['intro'],
             ['set', 'score', 0], ['set', 'hits', 0], ['set', 'left', rounds]] + ([['set', 'lane', 1]] if shape == 'fall' else []) + [
             ['while', ['>', 'left', 0], [['set', f'p{s}', start_p[s]] for s in slots] + setup + _kinds(spec, kinds, rounds, together) + [
                 ['loop', step], ['sub', 'left', 1], ['if', ['>=', 'hits', hits], [['set', 'left', 0]]]]],
             ['score', 'score', min(15, rounds * together)],
             ['if', ['>=', 'score', win], [['reward', 'happy'], ['react', 'win']], [['react', 'lose']]],
             ['weight_down'], ['end']]
    return {'name': nm, 'title': spec.get('title', nm.upper())[:5], 'about': spec.get('about', f'built game {nm}'),
            'vars': vars_, 'pictures': pics, 'start': start, 'blank_pieces': 'skip'}
