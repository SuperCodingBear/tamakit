# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Prompt builder for writing a minigame with an LLM, and the reference the docs and the prompt share.

python3 -m tamakit minigame prompt "a reaction game: press B when the heart appears" > prompt.txt
    -> a complete, self-contained prompt: the language, what each statement does on the device, the limits, a
       worked example, and the idea. Paste it into any LLM; save the JSON it answers with as games/<name>.json.
python3 -m tamakit minigame check games/<name>.json [--base P1-EN]
    -> the checker's problems in plain words, or the compiled size (bank 0 / bank 1) and drawing warnings.
"""
import json, os
from . import minigame as MG

STATEMENT_DOC = {
    'start_checks': '["start_checks"] - first statement of every game: a sleeping pet goes back to the menu, a sick pet or one waiting for discipline says "no".',
    'intro': '["intro", [statements]?] - the stock game opening: hearts screen with the game jingle, then the stock wipe into the game screen. Give the statements that draw the first game screen (no "present"), so the wipe reveals it.',
    'set': '["set", var, value] - value: 0-15, another variable, or ["random", n] (0 .. n-1, n = 1-16).',
    'add': '["add", var, value] - var + value, kept to 4 bits (15 + 1 = 0).',
    'sub': '["sub", var, value] - var - value, kept to 4 bits (0 - 1 = 15).',
    'clear': '["clear"] - blank the screen buffer (nothing shows until "present").',
    'present': '["present"] - show the screen buffer. A redraw takes about 0.35 s on the device.',
    'wait': '["wait", ticks] - pause 1-255 ticks (32 ticks = about 1 s); the pet\'s life goes on meanwhile.',
    'glyph': '["glyph", id, x, band] - a stock 8 x 8 glyph (0-255; 38 = arrow left, 39 = arrow right) at column x (0-28), band "top" or "bottom".',
    'digit': '["digit", var_or_0-9, x, band] - a digit 0-9 (a variable or a number) as an 8 x 8 glyph.',
    'picture': '["picture", name, x, band] - one of the program\'s pictures at column x; 16-row pictures only at band "top".',
    'picture_n': '["picture_n", [name0, name1, ...], var, x, band] - the picture chosen by var (0 = the first); 1-16 names.',
    'text': '["text", [8 glyph ids]] - two rows of four glyphs from the font (255 = blank), shown at once.',
    'pet': '["pet", what] - "show" (clear, pet, status icons, present), "draw" (clear and pet, no present), "overlays" (status icons + present), "look_left" / "look_right" (the pet turns; draw glyphs, then "overlays" to show it), or ["pet", "state", n] (stock pet state n; 5 = ready to play).',
    'sound': '["sound", "0xNN" or name] - play a stock sound by its id (0x97 = waiting ticks, 0x83 = win, 0x9E = lose, 0xAE = jackpot, 0xBF = alarm), or a jingle of the project\'s sounds module by name. ["sound", id, n]: a repeating jingle plays n + 1 times (0 = once).',
    'beep': '["beep"] - the key beep.',
    'react': '["react", "win" | "lose", jingle?] - the pet\'s stock happy / angry reaction with a jingle (default 0x83 / 0x9E).',
    'reward': '["reward", "happy" | "hunger"] - +1 heart (the stock reward).',
    'penalty': '["penalty", "happy"] - -1 happy heart (not below empty).',
    'weight_down': '["weight_down"] - the stock -1 weight after a game (not below the minimum).',
    'score': '["score", wins_var, rounds] - the stock score screen: the pet\'s face, wins VS losses (rounds = a number or a variable).',
    'read_keys': '["read_keys"] - read the keys pressed since the last read; then use the conditions ["key", "A" | "B" | "C"].',
    'idle_reset': '["idle_reset"] - start the 15-second idle timer again (see ["idle_over"]).',
    'if': '["if", condition, [then...], [else...]] - the else list is optional.',
    'loop': '["loop", [statements]] - repeat until "break" (or the game ends).',
    'while': '["while", condition, [statements]] - repeat while the condition holds.',
    'repeat': '["repeat", n_or_var, [statements]] - repeat n times (uses one hidden variable).',
    'break': '["break"] - leave the innermost loop.',
    'end': '["end"] - the normal ending: back to the game menu (or to an alarm the pet raised meanwhile); C held = leave with a beep.',
    'quit': '["quit"] - leave at once with a beep (use it for the C key).',
    'exit': '["exit"] - leave at once, silently (use it when ["idle_over"]).',
    'no': '["no"] - the pet\'s stock "no" and back to the main screen.',
    'do': '["do", name] - run one of the program\'s "routines" ({"routines": {name: [statements]}}) and come back; saves space when the same drawing is needed twice.',
    'goto': '["goto", label_or_"0xADDR", A?] - leave for other code (another game\'s MG_<name>, a stock routine); A = a value it expects.',
}
CONDITION_DOC = {
    '==': '["==", a, b] (also "!=", "<", "<=", ">", ">=") - a and b: variables or 0-15 (not two numbers); comparisons are unsigned 0-15.',
    'key': '["key", "A" | "B" | "C"] - the key was pressed (after "read_keys").',
    'idle_over': '["idle_over"] - 15 s without "idle_reset".',
    'round_win': '["round_win"] - the stock left / right game\'s decision for this round, with the character\'s own odds (P1).',
    'odd': '["odd", var] - the variable is odd (e.g. ["odd", "seconds"] alternates every second).',
    'asleep': '["asleep"] - the pet is asleep.',
    'event_due': '["event_due"] - runs the pet\'s life scheduler; true when it has something to show (an attention call, a time-out): leave then.',
    'not': '["not", condition]',
    'and': '["and", c1, c2, ...]',
    'or': '["or", c1, c2, ...]',
}
for _op in ('!=', '<', '<=', '>', '>='): CONDITION_DOC.setdefault(_op, None)

PICTURE_DOC = '''Pictures (in "pictures", by name):
  {"rows": ["#..#", ...]}  - 8 or 16 rows of "#" (dark) and "." (light), all the same width, a multiple of 4 columns (4-32).
  {"pose_of": c, "pose": k, "mirror": true/false}  - a 16 x 16 frame of character c's pose k from the ROM
      (character 1 = the baby); add "crop": [x0, x1] (multiples of 4) and "band": "top"/"bottom" to keep a part.
The screen is 32 x 16: two bands of 8 rows (top, bottom). A picture's columns are drawn exactly (light pixels erase).'''

LIMITS = f'''Limits (the checker enforces them):
  - at most {MG.NVARS} variables, each 4 bits (0-15); built-in variables you may read or set: {", ".join(MG.BUILTIN)}
    (happy / hunger: 0-15 where 4 = one heart; idle: seconds left of the idle timer; odds / suspense_*: the
    character's settings, P1).
  - every loop must show a frame ("present", "pet show" / "overlays") or "wait": otherwise the pet's clock and the
    keys stop while it spins.
  - the game must start with "start_checks" and must end ("end", "quit", "exit" or "no").
  - keep the C key as "quit" and an idle timeout as "exit", like the stock games.
  - space: about 150-250 words of program space is typical for a game; every statement costs 1-8 words, pictures
    cost 4 words per 4 x 8 piece. A redraw (present) of more than about 24 pieces and glyphs gets slow.'''


def reference():
    """the language reference as plain text (statements, conditions, pictures, limits)"""
    missing = [s for s in MG.STATEMENTS if s not in STATEMENT_DOC] + [c for c in MG.CONDITIONS if c not in CONDITION_DOC]
    if missing: raise RuntimeError(f'undocumented: {missing}')           # the reference must cover the whole language
    out = ['Program: {"name": identifier, "title": "UP TO 5 LETTERS", "about": "one paragraph", "vars": [names],',
           '          "pictures": {name: picture}, "routines": {name: [statements]} (optional), "start": [statements]}', '', 'Statements:']
    out += ['  ' + STATEMENT_DOC[s] for s in MG.STATEMENTS]
    out += ['', 'Conditions:'] + ['  ' + d for c, d in CONDITION_DOC.items() if d]
    out += ['', PICTURE_DOC, '', LIMITS]
    return '\n'.join(out)


def example(name='hilo'):
    p = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'games', name + '.json')))
    return json.dumps(p, separators=(',', ':'))


def prompt(idea):
    return f'''You are writing a minigame for a 1996 Tamagotchi (P1 / P2) in a small JSON language that compiles to the
device's 4-bit CPU. The pet is on screen in a 32 x 16 pixel LCD with three keys: A (left), B (middle), C (right).
Games in the original style: a short intro, a few rounds the player plays with A / B, the pet reacts after each
round, a score screen, a happy heart as a reward for winning, one weight point lost, then back to the menu.

THE LANGUAGE
{reference()}

A WORKED EXAMPLE (the HI-LO game; A = the next number is lower, B = higher):
{example('hilo')}

THE GAME TO WRITE
{idea}

Answer with the JSON program only (no comments, no prose). Use only the statements and conditions above; check
that every loop shows a frame or waits, that C quits and an idle timeout exits, and that every variable you use is in
"vars" or built in. Prefer few, simple pictures.'''


def check_file(path, base=None, roms=None):
    """-> (ok, lines): the checker's problems, or the compiled size and warnings"""
    from .compiler import _scan_roms
    from . import bases
    prog = json.load(open(path))
    named = set()
    def names(x):                              # jingle names are resolved in a project build; check with a stand-in
        if isinstance(x, list):
            if len(x) in (2, 3) and x[0] == 'sound' and isinstance(x[1], str) and not x[1].lower().startswith('0x'):
                named.add(x[1]); return ['sound', '0x7D'] + x[2:]
            return [names(y) for y in x]
        if isinstance(x, dict): return {k: names(v) for k, v in x.items()}
        return x
    prog = dict(prog, start=names(prog.get('start', [])), routines=names(prog.get('routines', {})))
    probs = MG.check(prog)
    if probs: return False, ['problems:'] + ['  - ' + p for p in probs]
    found = _scan_roms(roms or os.path.join(bases.REPO, 'roms'))
    if base is None: base = next((k for k in ('P1-EN', 'P1-EN-retail', 'P1J') if k in found), 'P1-EN')
    if base in found: W, info = found[base]
    else:                                      # an edition ("P1-EN/ja") or a known ROM built from the user's
        from . import editions
        try: W, info = editions.resolve(base, found)
        except Exception: return False, [f'no {base} ROM to compile against']
    fam = info.get('family') or ('P2' if base.startswith('P2') else 'P1')
    try: code, pieces, warn, b1 = MG.compile_game(prog, fam, W, with_bank1=True)
    except MG.GameError as e: return False, [f'does not compile: {e}']
    n0 = sum(1 for l in code if l[0] != 'label'); n1 = sum(1 for l in b1 if l[0] != 'label')
    out = [f'{prog["name"]}: compiles for {base}: {n0} words of bank-0 code, {n1} words of bank-1 drawing code, '
           f'{len(pieces)} picture pieces ({4 * len(pieces)} words), plus {sum(1 for l in MG.common_code(fam, 0) if l[0] != "label")} '
           f'words shared by all compiled games (once per ROM)']
    out += ['warning: ' + w for w in warn]
    if named: out.append(f'jingles by name ({", ".join(sorted(named))}): resolved when a project with the sounds module is built')
    return True, out
