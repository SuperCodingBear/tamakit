# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""tamakit app: a local web server for the editor (docs/GUI.md).

python3 -m tamakit gui [--port N] [--workspace DIR] [--roms DIR] [--no-open]   open it in the browser
python3 -m tamakit app [...]                                                    the same in its own window

Everything runs on this computer: the server listens on 127.0.0.1 only; projects, backups and builds live in the
workspace folder (default ~/TamaKit). The page talks to it with the JSON API below.
"""
import base64, datetime, hashlib, io, json, os, platform, re, shutil, subprocess, sys, tempfile, threading, time, traceback, uuid, zipfile
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
WEB = sys.platform == 'emscripten'      # running in the browser (Pyodide, docs/WEB.md): no threads, no programs to start

from .. import bases

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')
VERSION = '1.1.1'
# slots by the evolution table (same shape on every base): 1 baby, 2 child, 3 good-care teen, 4 poor-care teen,
# 5-10 adults from top care to worst, 11 secret. Edition differences checked by comparing the art (20 Dec):
# P1J/P1-JPtoEN Oyajitchi, P1-EN Bill; P2J/P2-A Pochitchi + Sekitoritchi, P2-B Nyatchi + Charitchi (bicycle),
# P2-EN Pochitchi + a third secret (Zatchi, the international one)
NAMES_P1 = ['Egg', 'Babytchi', 'Marutchi', 'Tamatchi', 'Kuchitamatchi', 'Mametchi', 'Ginjirotchi', 'Maskutchi',
            'Kuchipatchi', 'Nyorotchi', 'Tarakotchi', 'Oyajitchi (secret)']
NAMES_P2 = ['Egg', 'Shirobabytchi', 'Tonmarutchi', 'Tongaritchi', 'Hashitamatchi', 'Mimitchi', 'Pochitchi', 'Zuccitchi',
            'Hashizoutchi', 'Kusatchi', 'Takotchi', 'Sekitoritchi (secret)']
NAMES_BY_EDITION = {'P1-EN': {11: 'Bill (secret)'}, 'P2-B': {6: 'Nyatchi', 11: 'Charitchi (secret)'}, 'P2-EN': {11: 'Zatchi (secret)'}}
LIVE = os.environ.get('TAMAKIT_LIVE', os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'build', 'emu', 'tamalive' + ('.exe' if os.name == 'nt' else '')))


class Live:
    """one live game: the emulator process, the latest screen, the buzzer events, the status RAM; closes itself
    when nobody has asked for the screen for a minute"""
    def __init__(self, rom):
        import subprocess, threading
        self.p = subprocess.Popen([LIVE, rom], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
                                  creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))       # no console window flashing up on Windows
        self.rom = rom; self.replies = []
        self.frame = '.' * 512; self.icons = '00000000'; self.v = 0; self.events = []; self.e0 = 0; self.ram = None
        self.cond = threading.Condition(); self.seen = time.time()
        threading.Thread(target=self._read, daemon=True).start(); threading.Thread(target=self._watch, daemon=True).start()
    def _read(self):
        for ln in self.p.stdout:
            with self.cond:
                k = ln[:1]
                if k == 'F': _, fr, ic = ln.split(); self.frame, self.icons = fr, ic
                elif k in ('S', 'E'): self.events.append(ln.strip())
                elif k == 'R': _, t, hx = ln.split(); self.ram = dict(t=float(t), hex=hx)
                elif k in ('V', 'L'): self.replies.append(ln.strip()); self.cond.notify_all(); continue
                else: continue
                if len(self.events) > 400: self.e0 += 200; self.events = self.events[200:]
                self.v += 1; self.cond.notify_all()
    def _watch(self):
        while self.p.poll() is None:
            time.sleep(5)
            if time.time() - self.seen > 60: self.close()
    def poll(self, v, e):
        self.seen = time.time()
        with self.cond:
            if self.v <= v: self.cond.wait(0.25)
            ev = self.events[max(0, e - self.e0):]
            return dict(v=self.v, frame=self.frame, icons=self.icons, events=ev, e=self.e0 + len(self.events), ram=self.ram, running=self.p.poll() is None)
    def send(self, cmd):
        try: self.p.stdin.write(cmd + '\n'); self.p.stdin.flush()
        except (BrokenPipeError, OSError, ValueError): pass
    def ask(self, cmd, answer, wait=5.0):
        """send a command and wait for its answer line (V ok / L fail ...)"""
        with self.cond: self.replies = [r for r in self.replies if not r.startswith(answer)]
        self.send(cmd); t = time.time()
        with self.cond:
            while time.time() - t < wait:
                got = next((r for r in self.replies if r.startswith(answer)), None)
                if got: self.replies.remove(got); return got.endswith('ok')
                self.cond.wait(0.1)
        return False
    def close(self):
        self.send('q')
        try: self.p.wait(2)
        except Exception: self.p.kill()


def ED_FAMILY(spec):
    return 'P2' if str(spec).startswith('P2') else 'P1'


def names_for(base_id, fam):
    names = list(NAMES_P1 if fam == 'P1' else NAMES_P2)
    for ed, over in NAMES_BY_EDITION.items():                   # P2-B-JPtoEN, P2-B/ja, P2-EN, P2-EN-ja, P2-EN/en ...
        if base_id == ed or base_id.startswith(ed + '-') or base_id.startswith(ed + '/'):
            for k, v in over.items(): names[k] = v
    return names
# settings a beginner sees, with a plain name, unit and range
FRIENDLY = [('hunger_interval_min', 'Gets hungry every', 'min', 1, 255), ('happy_interval_min', 'Gets bored every', 'min', 1, 255),
            ('wake_hour', 'Wakes up at', 'h', 0, 23), ('bed_hour', 'Goes to bed at', 'h', 0, 23),
            ('weight_min', 'Lightest weight', 'oz', 1, 99), ('weight_max', 'Heaviest weight', 'oz', 1, 99),
            ('evolution_or_lifespan_min', 'Evolves (or lives) after', 'min', 1, 9999),
            ('sickness_countdown_min', 'Gets sick after', 'min', 1, 9999),
            ('game_odds_P1', 'GUESS: chance to win (0-15)', '', 0, 15)]
# button scripts for the screen preview
PRESETS = {
    'hatch': dict(title='Hatch, then watch', secs=330, presses=[], pokes=[], start=300),
    'feed': dict(title='Hatch, then feed a meal', secs=360, presses=['345.0:L', '346.0:M', '348.0:M'], pokes=[], start=343),
    'game': dict(title='Hatch, then play a game', secs=390, presses=['345:L', '346:L', '347:L', '348:M'] + [f'{351 + 2 * i}:M' for i in range(16)], pokes=[], start=343),
    'status': dict(title='Hatch, then look at the status pages', secs=362, presses=['345:L', '346:L', '347:L', '348:L', '349:L', '350:L', '351:M', '353:M', '355:M', '357:M'], pokes=[], start=343),
    'evolve': dict(title='Hatch, then evolve now', secs=360, presses=[], pokes=['345:05C=5'], start=343),
}


class App:
    def __init__(self, workspace, roms):
        self.ws, self.roms = os.path.abspath(workspace), os.path.abspath(roms)
        for d in ('projects', 'backups', 'builds', 'reports'): os.makedirs(os.path.join(self.ws, d), exist_ok=True)
        self.jobs, self.lock = {}, threading.Lock()
        self._found = None; self.on_quit = None          # set by the desktop window: Quit closes it

    # ---------------------------------------------------------------- data
    def found(self):
        from ..compiler import _scan_roms
        if self._found is None:
            from .. import compiler
            self._found = _scan_roms(self.roms); self._skipped = list(compiler.SKIPPED)
        return self._found
    def rescan(self): self._found = None; return self.info()
    def web_roms(self, add, remove):
        """the browser has no roms folder to copy into: ROM files the visitor picks are written into the kit's roms
        folder in the page's storage (add: [{name, b64}], remove: [name]), then the kit looks again"""
        for f in add:
            name = os.path.basename(str(f.get('name', ''))).replace('/', '_')[:120]
            if not name or name.startswith('.'): raise UserError('a ROM file needs a name')
            data = base64.b64decode(f.get('b64', ''))
            if len(data) > 64 * 1024: raise UserError(f'{name}: {len(data):,} bytes is too big for a ROM dump')
            open(os.path.join(self.roms, name), 'wb').write(data)
        for name in remove:
            q = os.path.join(self.roms, os.path.basename(str(name)))
            if os.path.isfile(q): os.remove(q)
        return self.rescan()

    def info(self):
        from .. import modules as M
        mods = []
        for mid, m in sorted(M.all_modules().items()):
            mods.append(dict(id=mid, title=m.title, description=m.description, families=list(m.families or ()),
                             params=_jsonable(m.params), requires=list(m.requires)))
        roms = [dict(id=k, family=v[1]['family'], words=len(v[0]), sha256=v[1]['sha256'], name=v[1].get('name', k), file=os.path.basename(v[1].get('file') or ''))
                for k, v in sorted(self.found().items())]
        from .. import editions as ED
        import tamakit as _tk
        from .. import policy as _pol
        return dict(version=VERSION, author=_tk.AUTHOR, license=_tk.LICENSE, public=_pol.PUBLIC, web=WEB,
                    rom_files=sorted(f for f in os.listdir(self.roms) if not f.startswith('.')) if WEB and os.path.isdir(self.roms) else None, desktop=self.on_quit is not None, workspace=self.ws, roms_dir=self.roms, roms=roms, skipped=[dict(file=f, why=w) for f, w in getattr(self, '_skipped', [])], modules=mods, prefs=self.prefs(), editions=ED.buildable(self.found()),
                    presets={k: v['title'] for k, v in PRESETS.items()}, friendly=FRIENDLY)

    def roster(self, base):
        from .. import sprites as S, tables as T
        W, binfo = self.resolve(base); fam = binfo['family']
        ps = S.poses(W); st = T.CODECS['settings'].decode(W)['characters']
        cs = T.CODECS['char_state'].decode(W)['grid']              # the everyday pose (state 1, pose A): the growth chart's picture
        names = names_for(binfo.get('id', base) if isinstance(binfo, dict) else base, fam)
        out = []
        for c in range(12):
            rec = st[c]; shared = rec.get('same_as')
            idle = int(cs.get(f'{c:X}', {}).get('1', '00'), 16) & 0xF
            out.append(dict(id=c, name=names[c], frames=[S.frame(W, t, b) for t, b in ps[c]], idle=idle if idle < len(ps[c]) else 0,
                            settings=st[shared] if shared is not None else rec, shared_with=shared,
                            shares=[x['character'] for x in st if x.get('same_as') == c]))
        return dict(base=base, family=fam, characters=out)

    def resolve(self, base):
        """(words, info) of a base: a ROM the user owns, or an edition in a language built from their ROMs (M13)"""
        from .. import editions as ED
        if base in self.found(): return self.found()[base]
        try: return ED.resolve(base, self.found())
        except ED.EditionError as e: raise UserError(str(e)) from None

    def base(self, base):
        return self.resolve(base)[0]

    def secrets_check(self, base, design, new):
        """the secret engine's sanity bounds and one sentence per secret, in this base's names; new = {"12": "STAR"}"""
        from .. import secret_engine as SE
        W, binfo = self.resolve(base); fam = binfo['family']
        names = names_for(binfo.get('id', base) if isinstance(binfo, dict) else base, fam) + ['', '']
        for k, v in (new or {}).items(): names[int(k)] = v or f'new character {k}'
        chars = set(range(1, 12)) | {int(k) for k in (new or {})}
        names = [n.replace(' (secret)', '') for n in names]
        try: warn = SE.check(design, chars)
        except SE.DesignError as e: return dict(ok=False, problem=str(e), warnings=[], sentences=[])
        return dict(ok=True, problem=None, warnings=warn, sentences=[SE.describe(x, names) for x in design.get('secrets') or []])

    def death(self, base):
        """the death screens of a base, as the emulator shows them: the pet is made to die (event 6) once it has hatched,
        and every different screen until the end is kept, in order (cached per base)"""
        from .. import emu
        self._death = getattr(self, '_death', {})
        if base in self._death: return self._death[base]
        W = self.base(base)
        import hashlib
        key = hashlib.sha256(bytes(x for w in W for x in (w >> 8, w & 0xFF))).hexdigest()[:16]
        cache = os.path.join(self.ws, 'cache', f'death_{key}.json')        # once per ROM, kept between runs of the app
        try:
            self._death[base] = json.load(open(cache)); return self._death[base]
        except (OSError, ValueError): pass
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'rom.bin'); open(f, 'wb').write(bytes(x for w in W for x in (w >> 8, w & 0xFF)))
            fr = emu.run(f, 470, [], pokes=['345:05C=6'], frames=True, shotstep=8192)['ram']
        # after the screen-filling wipe (it ends with the screen fully dark), the screens that stay a while, in order
        full = next((t for t in range(4 * 345, len(fr)) if fr[t].count('#') == 512), 4 * 349)
        seen = {}
        for t in range(full + 1, len(fr)):
            if '#' in fr[t]: seen[fr[t]] = seen.get(fr[t], 0) + 1
        out = [k for k, n in seen.items() if n >= 3][:4]
        self._death[base] = dict(base=base, screens=out)
        try:
            os.makedirs(os.path.dirname(cache), exist_ok=True); json.dump(self._death[base], open(cache, 'w'))
        except OSError: pass
        return self._death[base]

    def table(self, base, name):
        from .. import tables as T
        if name not in T.CODECS: raise UserError(f'no table {name!r}')
        return T.CODECS[name].decode(self.base(base))

    def prefs(self):
        try: return json.load(open(os.path.join(self.ws, 'prefs.json')))
        except (OSError, ValueError): return {}

    def save_prefs(self, body):
        """app preferences (the theme) in the workspace, so the browser and the desktop window share them"""
        p = self.prefs()
        if 'theme' in body:
            if body['theme'] not in ('auto', 'light', 'grey', 'dark'): raise UserError('theme: auto, light, grey or dark')
            p['theme'] = body['theme']
        json.dump(p, open(os.path.join(self.ws, 'prefs.json'), 'w')); return p

    def editor(self, base):
        """what the visual editors need: the menu font, the base's small graphics and texts, the game language's
        argument kinds, the menu icons and the settings fields' ranges"""
        from .. import tables as T, minigame as MG, menus as MN
        from ..modules.font import FONT
        W, binfo = self.resolve(base); fam = binfo['family']
        glyphs = T.CODECS['glyphs'].decode(W)['glyphs']
        texts = T.CODECS['texts'].decode(W)['strings']
        fields = {nm: dict(max=99 if kind == 'bcd' else 16 ** cnt - 1) for nm, off, cnt, kind in T.FIELDS}
        from ..modules.behind_pet import BehindPet
        behind = [dict(site=f'0x{a:04X}', name=nm, glyphs=g) for a, (nm, g) in BehindPet.candidates(W).items()]
        return dict(base=base, family=fam, font=FONT, glyphs=glyphs, texts=texts, settings_fields=fields, reserved_glyphs=T.reserved_glyphs(W), behind=behind,
                    game=dict(statements=MG.ARGS, conditions=MG.COND_ARGS, builtins=sorted(MG.BUILTIN), bands=sorted(MG.BANDS)),
                    menu=dict(icons=list(MN.ICONS[1:]), fixed=['meal', 'snack', 'lights_on', 'lights_off', 'back']),
                    tables=[dict(name=k, title=c.title) for k, c in T.CODECS.items()])

    def table_check(self, base, name, data):
        """encode a table against the base without building: ok / the words that change / the encoder's message"""
        from .. import tables as T
        if name not in T.CODECS: raise UserError(f'no table {name!r}')
        W = self.base(base)
        if name == 'evolution':                  # the room report: rules / room, per-branch problems; moved when it does not fit
            try:
                nm = dict(enumerate(names_for(base, ED_FAMILY(base)) or []))
                L = T.CODECS['evolution'].layout(data, W, nm)
            except (KeyError, ValueError, TypeError) as e: return dict(ok=False, error=_msg(e) if isinstance(e, KeyError) else str(e))
            if L['problems']: return dict(ok=False, error='; '.join(L['problems']), layout=L)
            if not L['fits']: return dict(ok=True, changed=None, layout=L)
        try: out = T.CODECS[name].encode(data, W)
        except (T.TableError, T.TableFull, KeyError, ValueError, TypeError) as e: return dict(ok=False, error=_msg(e) if isinstance(e, KeyError) else str(e))
        return dict(ok=True, changed=sum(1 for a, w in out.items() if W[a] != w), **({'layout': L} if name == 'evolution' else {}))

    def fit(self, project):
        """make it fit: each one-change way out (and every room-maker at once) built for real, as a job"""
        from .. import fit as FIT
        def fn(job):
            r = FIT.options(project, self.roms, self.ws, progress=lambda k, n, label: job.__setitem__('progress', dict(done=k, of=n, now=label)))
            for o in r['options']: o['words'] = FIT.words(o)
            return r
        return self.start('fit', fn)

    def room(self, project):
        """before a build: room left in each part of the ROM, the evolution table, each character; or the problem in words"""
        from .. import room as RM
        proj = json.loads(json.dumps(project)); proj.pop('placement', None)
        return RM.report(proj, self.roms, self.ws)

    def menu_preview(self, base, spec):
        """the pages of a list menu as 32 x 16 screens, drawn with the menu engine's own line pictures (arrow on the
        first line), or the engine's message"""
        from .. import menus as MN, tables as T
        W = self.base(base)
        try:
            E = spec.get('entries', [])
            if not 1 <= len(E) <= 15: raise MN.MenuError('1-15 lines')
            rows = [MN.line_rows(e, W) for e in E]
        except (MN.MenuError, KeyError, ValueError, TypeError) as e: return dict(ok=False, error=_msg(e) if isinstance(e, KeyError) else str(e))
        arrow = T.CODECS['glyphs'].decode(W)['glyphs'][f'{MN.ARROW:02X}']
        pages = []
        for p in range(0, len(rows), 2):
            two = rows[p] + (rows[p + 1] if p + 1 < len(rows) else ['.' * 24] * 8)
            pages.append([(arrow[y] if y < 8 else '.' * 8) + two[y] for y in range(16)])
        return dict(ok=True, pages=pages)

    def sounds(self, base):
        from .. import sound as S
        W = self.base(base); rp = S.repeats(W)
        return dict(notes=S.NAMES, freq=S.FREQ, tick=S.TICK,
                    events=[dict(event=ev, offset=f'0x{off:02X}', doc=S.EVENT_DOC[ev], repeated=ev in rp,
                                 notes=S.text(S.decode(W, off, rp.get(ev, 0xF0)) if ev not in rp else S.decode(W, off)))
                            for off, ev in sorted(S.STOCK.items())])

    def parse_notes(self, text):
        from .. import sound as S
        try: n = S.parse(text); return dict(ok=True, notes=[[p, t] for p, t in n], loop=S.loop_point(text), words=S.size(n), seconds=sum(t for _, t in n) * S.TICK)
        except S.SoundError as e: return dict(ok=False, error=str(e))

    # ---------------------------------------------------------------- projects and backups
    def _pfile(self, name):
        if not re.fullmatch(r'[A-Za-z0-9 _\-.]{1,64}', name or '') or name.startswith('.'): raise UserError('project names: letters, digits, space, _ - . (up to 64)')
        return os.path.join(self.ws, 'projects', name + '.json')

    def projects(self):
        out = []
        for f in sorted(os.listdir(os.path.join(self.ws, 'projects'))):
            if f.endswith('.json'):
                p = os.path.join(self.ws, 'projects', f)
                try: j = json.load(open(p)); title = j.get('name', ''); base = j.get('inputs', {}).get('base', '')
                except Exception: title, base = '(unreadable)', ''
                out.append(dict(name=f[:-5], title=title, base=base, modified=os.path.getmtime(p)))
        ex = []                                                   # the kit's own example projects, read-only
        for d in ('projects', 'projects/examples', 'projects/minigames', 'projects/menus', 'projects/sound'):
            full = os.path.join(bases.REPO, d)
            if os.path.isdir(full):
                for f in sorted(os.listdir(full)):
                    if f.endswith('.json'): ex.append(dict(path=f'{d}/{f}', title=json.load(open(os.path.join(full, f))).get('name', '')))
        return dict(projects=out, examples=ex)

    def load(self, name=None, example=None):
        if example:
            p = os.path.normpath(os.path.join(bases.REPO, example))
            if not p.startswith(os.path.join(bases.REPO, 'projects')): raise UserError('examples are under projects/')
            proj = json.load(open(p)); _absolutise(proj, os.path.dirname(p)); return dict(project=proj)
        return dict(project=json.load(open(self._pfile(name))))

    def save(self, name, project):
        path = self._pfile(name); backed = os.path.exists(path)
        if backed:                                                # a backup of what is replaced
            bd = os.path.join(self.ws, 'backups', name); os.makedirs(bd, exist_ok=True)
            stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
            shutil.copy2(path, os.path.join(bd, stamp + '.json'))
            olds = sorted(os.listdir(bd))
            for f in olds[:-50]: os.remove(os.path.join(bd, f))  # keep the last 50
        tmp = path + '.tmp'; json.dump(project, open(tmp, 'w'), indent=1); os.replace(tmp, path)
        return dict(ok=True, path=path, backup=backed)

    def backups(self, name):
        bd = os.path.join(self.ws, 'backups', name)
        fs = sorted(os.listdir(bd), reverse=True) if os.path.isdir(bd) else []
        return dict(backups=[dict(id=f[:-5], when=datetime.datetime.strptime(f[:15], '%Y%m%d-%H%M%S').strftime('%d %b %Y %H:%M:%S')) for f in fs])

    def restore(self, name, bid):
        if not re.fullmatch(r'[0-9\-]+', bid): raise UserError('bad backup id')
        return dict(project=json.load(open(os.path.join(self.ws, 'backups', name, bid + '.json'))))

    # ---------------------------------------------------------------- jobs (build, check, preview)
    def start(self, kind, fn):
        jid = uuid.uuid4().hex[:12]
        job = dict(id=jid, kind=kind, status='running', log=[], result=None, error=None, started=time.time())
        with self.lock: self.jobs[jid] = job
        def run():
            try: job['result'] = fn(job); job['status'] = 'done'
            except UserError as e: job['error'] = str(e); job['status'] = 'failed'
            except Exception as e:
                from ..compiler import BuildError
                job['error'] = str(e) if isinstance(e, BuildError) else f'{type(e).__name__}: {e}'
                if getattr(e, 'problem', None): job['problem'] = e.problem
                job['trace'] = traceback.format_exc(); job['status'] = 'failed'
            job['seconds'] = round(time.time() - job['started'], 1)
        if WEB: run()                                            # the browser's worker has no threads: the job is done when this returns
        else: threading.Thread(target=run, daemon=True).start()
        return dict(job=jid)

    def job(self, jid):
        j = self.jobs.get(jid)
        if not j: raise UserError('no such job')
        return {k: v for k, v in j.items() if k != 'trace'}

    def build(self, project, check=False, quick=True):
        def fn(job):
            from ..compiler import build as cbuild, BuildError, ValidationError
            from .. import validate, checks
            d = os.path.join(self.ws, 'builds', job['id']); os.makedirs(d)
            proj = json.loads(json.dumps(project)); proj.pop('placement', None)   # edits move blocks: place afresh
            path = os.path.join(d, 'project.json'); json.dump(proj, open(path, 'w'), indent=1)
            job['log'].append('building ...')
            try: c = cbuild(path, self.roms, d, 'rom')
            except ValidationError as e:
                return dict(ok=False, findings=e.findings, counts=validate.summary(e.findings), message='the validator found errors')
            except BuildError as e:                     # a failed job, with the problem explained in plain words beside the error
                from .. import room as RM
                e.problem = RM.explain(e, proj); raise
            F = list(c.findings)
            if check:
                from .. import emu
                if not emu.WEB and not os.path.exists(emu.EMU): raise UserError('the play checks need the emulator: in the kit folder run  make -C emu  (needs a C compiler), or use the packaged app')
                job['log'].append('playing it in the emulator (checks) ...')
                F += checks.run_all(c, os.path.join(d, 'rom.bin'), quick=quick)
            rep = c.report()
            json.dump(dict(findings=F), open(os.path.join(d, 'findings.json'), 'w'), indent=1)
            return dict(ok=not validate.summary(F)['error'], counts=validate.summary(F), findings=F,
                        fits=rep['size']['fits_real_hardware'], free=rep['free_words'], words_changed=rep['words_changed'],
                        notes=rep['notes'], sha256=rep['output_sha256'], target=rep['target'],
                        rom=f'api/rom?job={job["id"]}', patch=f'api/file?job={job["id"]}&f=rom.patch.json',
                        report=f'api/file?job={job["id"]}&f=rom.report.json')
        return self.start('check' if check else 'build', fn)

    # ---------------------------------------------------------------- live play (build/emu/tamalive: TamaTool's tamalib, real time)
    def play_start(self, jid):
        src = self.jobs.get(jid)
        if not src or src['status'] != 'done' or not (src['result'] or {}).get('rom'): raise UserError('build first')
        rom = os.path.join(self.ws, 'builds', jid, 'rom.bin')
        if not os.path.exists(LIVE): raise UserError('the live emulator is not built here: in the kit folder run  make -C emu  (needs a C compiler), or use the packaged app')
        self.play_stop()
        sid = uuid.uuid4().hex[:12]; self.live = (sid, Live(rom)); return dict(sid=sid)
    def _live(self, sid):
        cur = getattr(self, 'live', None)
        if not cur or cur[0] != sid: raise UserError('that game is not running any more: press Play again')
        return cur[1]
    def play_poll(self, sid, v, e): return self._live(sid).poll(int(v or 0), int(e or 0))
    def play_cmd(self, sid, cmd): self._live(sid).send(cmd); return dict(ok=True)
    # ---------------------------------------------------------------- text screens (Translate tab: tamakit/textscreens.py)
    def text_screens(self, base):
        from .. import textscreens as TS, tables as T
        W, _ = self.resolve(base)
        def fn(job):
            job['log'].append('playing every menu in the emulator to find the text screens (once per ROM) …')
            sc = TS.screens(W, os.path.join(self.ws, 'cache'))
            return dict(base=base, screens=sc, reserved=T.reserved_glyphs(W))
        return self.start('texts', fn)
    def text_free(self, base):
        """the blank tiles nothing draws (emulator-checked), for fresh tiles in the Translate tab"""
        from .. import textscreens as TS
        W, _ = self.resolve(base)
        def fn(job):
            job['log'].append('checking which blank tiles the game never draws (about 1½ minutes, once per ROM) …')
            return dict(base=base, free=TS.free_tiles(W, os.path.join(self.ws, 'cache')))
        return self.start('textfree', fn)

    # ---------------------------------------------------------------- other pets (first step: tamakit/otherpets.py)
    def pets(self):
        from .. import otherpets as OP
        return dict(pets=OP.scan(self.roms))
    def _pet_path(self, f):
        f = os.path.basename(f or ''); p = os.path.join(self.roms, f)
        if not f or not os.path.isfile(p): raise UserError('that dump is not in the roms folder')
        return p
    def pet_survey(self, f):
        from .. import otherpets as OP
        p = self._pet_path(f)
        def fn(job):
            job['log'].append('running the dump for 10 minutes of pet time to see which pictures are drawn …')
            return OP.survey(p, os.path.join(self.ws, 'cache'))
        return self.start('pets', fn)
    def pet_build(self, f, edits, name=''):
        """edits {addr: 8 rows}: a patched copy (column bytes only), its patch log, and the on-screen check"""
        from .. import otherpets as OP
        p = self._pet_path(f)
        if not edits: raise UserError('redraw a picture first')
        def fn(job):
            W = bases.words(open(p, 'rb').read())
            try: W2, log = OP.patch(W, {int(a): r for a, r in edits.items()})
            except OP.PetError as e: raise UserError(str(e))
            d = os.path.join(self.ws, 'builds', job['id']); os.makedirs(d)
            out = os.path.join(d, 'rom.bin'); open(out, 'wb').write(OP.to_bytes(W2))
            info = OP.identify(open(p, 'rb').read())
            json.dump(dict(base=info['id'], base_sha256=info['sha256'], result_sha256=hashlib.sha256(open(out, 'rb').read()).hexdigest(),
                           words=log), open(os.path.join(d, 'rom.patch.json'), 'w'), indent=1)
            job['log'].append('running the original and the edited dump side by side …')
            c = OP.check(p, out, edits)
            return dict(rom=f'api/rom?job={job["id"]}&name={(name or info["id"]).replace(" ", "_")}', patch=f'api/file?job={job["id"]}&f=rom.patch.json&name={info["id"]}',
                        words=len(log), check=dict(differ=len(c['differ']), secs=c['secs'], shown={str(k): v for k, v in c['shown'].items()}))
        return self.start('petbuild', fn)
    def mod_export(self, project, title, author='', description=''):
        """a .tkmod of this project: no ROM content (poses as differences, the rest checked); it must build first"""
        from .. import mod as MD, room as RM
        from ..compiler import Compiler, BuildError
        base = (project.get('inputs') or {}).get('base')
        if not base: raise UserError('pick a Tamagotchi first')
        W = self.base(base)
        try: m = MD.make(project, W, title, author, description, kit=VERSION)
        except MD.ModError as e: raise UserError(str(e))
        try: Compiler(json.loads(json.dumps(project)), self.roms, self.ws).build()
        except BuildError as e: raise UserError(f'the mod must build before it is shared: {RM.explain(e, project).get("what") or e}')
        return dict(mod=m)
    def mod_open(self, mod):
        """a .tkmod -> the project for this computer's ROM (poses filled from it), a summary and a preview"""
        from .. import mod as MD
        if not isinstance(mod, dict) or mod.get('format') != MD.FORMAT: raise UserError('that is not a TamaKit mod (.tkmod)')
        need = (mod.get('needs') or {}).get('base')
        missing = [b for b in (mod.get('needs') or {}).values() if b and not self._can_resolve(b)]
        if missing: return dict(ok=False, missing=missing, title=mod.get('title'), author=mod.get('author'), description=mod.get('description'))
        try: p, pv = MD.open_mod(mod, self.base(need))
        except MD.ModError as e: raise UserError(str(e))
        return dict(ok=True, project=p, preview=pv, title=mod.get('title'), author=mod.get('author'), description=mod.get('description'),
                    made=mod.get('made'), size=mod.get('size'), base=need, modules=[m['use'] for m in p['modules']])
    def _can_resolve(self, base):
        try: self.resolve(base); return True
        except Exception: return False
    def play_save(self, sid):
        """the running pet as a file: the whole machine (registers, timers, memory) and the ROM it runs, by its hash"""
        lv = self._live(sid)
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'pet.bin')
            if not lv.ask(f'v {f}', 'V'): raise UserError('the pet could not be saved')
            state = open(f, 'rb').read()
        rom = open(lv.rom, 'rb').read(); ram = (lv.ram or {}).get('hex', '')
        nib = lambda a: int(ram[a], 16) if len(ram) > a else None
        return dict(pet=dict(format='tamakit-pet/1', rom_sha256=hashlib.sha256(rom).hexdigest(), saved=datetime.datetime.now().isoformat(timespec='seconds'),
                             pet_time=(lv.ram or {}).get('t'), character=nib(0x5D), state=base64.b64encode(state).decode()))
    def play_load(self, sid, pet):
        """put a saved pet back into the running game: only into the ROM it was saved from"""
        lv = self._live(sid)
        if not isinstance(pet, dict) or pet.get('format') != 'tamakit-pet/1': raise UserError('that is not a TamaKit pet file')
        if hashlib.sha256(open(lv.rom, 'rb').read()).hexdigest() != pet.get('rom_sha256'):
            raise UserError('this pet was saved from a different ROM: build the project it came from (unchanged), press Play, then load it')
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, 'pet.bin'); open(f, 'wb').write(base64.b64decode(pet['state']))
            if not lv.ask(f'l {f}', 'L'): raise UserError('the pet file could not be read (damaged?)')
        return dict(ok=True)
    def play_stop(self, sid=None):
        cur = getattr(self, 'live', None)
        if cur and (sid is None or cur[0] == sid): cur[1].close(); self.live = None
        return dict(ok=True)

    def preview(self, jid, preset=None, secs=None, presses=None, pokes=None, start=None, prefix=''):
        src = self.jobs.get(jid)
        if not src or src['status'] != 'done' or not (src['result'] or {}).get('rom'): raise UserError('build first')
        rom = os.path.join(self.ws, 'builds', jid, 'rom.bin')
        P = dict(PRESETS.get(preset or 'hatch', PRESETS['hatch']))
        if secs: P['secs'] = int(secs)
        if presses is not None: P['presses'] = presses
        if pokes is not None: P['pokes'] = pokes
        if start is not None: P['start'] = start
        if not 1 <= P['secs'] <= 3600: raise UserError('preview: 1-3600 seconds')
        def fn(job):
            from .. import emu
            if not emu.WEB and not os.path.exists(emu.EMU): raise UserError('the emulator is not built here: in the kit folder run  make -C emu  (needs a C compiler), or use the packaged app')
            job['log'].append(f'running the ROM for {P["secs"]} s of pet time ...')
            F = emu.run(rom, P['secs'] + 1, P['presses'], pokes=P['pokes'], prefix=prefix, frames=True, shotstep=8192)['ram']
            R = emu.run(rom, P['secs'] + 1, P['presses'], pokes=P['pokes'], prefix=prefix)['ram']
            s0 = int(P['start']) * 4
            frames = [f[:512] for f in F[s0:]]
            nib = lambda snap, a: int(snap[a], 16) if a < len(snap) else 0
            ram = [dict(t=t, hunger=nib(R[t], 0x40), happy=nib(R[t], 0x41), character=nib(R[t], 0x5D), state=nib(R[t], 0x5E),
                        weight=nib(R[t], 0x47) * 10 + nib(R[t], 0x46), care_mistakes=nib(R[t], 0x42), poops=nib(R[t], 0x4D),
                        sick=nib(R[t], 0x48) >> 3 & 1, discipline=nib(R[t], 0x43)) for t in range(int(P['start']), min(len(R), P['secs'] + 1))]
            return dict(start=P['start'], fps=4, frames=frames, ram=ram, presses=P['presses'], pokes=P['pokes'])
        return self.start('preview', fn)

    def game_build(self, spec):
        """a game from pieces and roles (tamakit/game_builder.py) as a program, checked"""
        from .. import game_builder as GB, minigame as MG
        try: prog = GB.program(spec)
        except GB.BuildError as e: return dict(ok=False, error=str(e))
        probs = MG.check(prog)
        return dict(ok=not probs, program=prog, error='; '.join(probs))

    def scene_cost(self, base, scene):
        """what a scene costs in the ROM, by the minigame engine's own count (tamakit/scenes.py)"""
        from .. import scenes as SC, bases as B
        fam = 'P2' if str(base).startswith('P2') else 'P1'
        try: return dict(ok=True, **SC.cost(scene, fam, base))
        except Exception as e: return dict(ok=False, error=str(e))

    def secret_watch(self, jid, index):
        """a scripted run that meets secret `index`'s conditions by itself (tamakit/secret_run.py), shown like a preview"""
        from .. import secret_run as SR, tables as T
        src = self.jobs.get(jid)
        if not src or src['status'] != 'done' or not (src['result'] or {}).get('rom'): raise UserError('build first')
        d = os.path.join(self.ws, 'builds', jid)
        proj = json.load(open(os.path.join(d, 'project.json'))); rep = json.load(open(os.path.join(d, 'rom.report.json')))
        design = next((m.get('params', {}) for m in proj['modules'] if m['use'] == 'secrets'), None)
        if not design: raise UserError('this build has no secrets')
        evo = next((m['params']['evolution'] for m in proj['modules'] if m['use'] == 'tables' and 'evolution' in m.get('params', {})), None)
        if evo is None: evo = self.table(proj['inputs']['base'], 'evolution')
        eggs = next(([e.get('baby', 1) for e in m['params'].get('eggs', [])] for m in proj['modules'] if m['use'] == 'eggs'), None)
        try: P = SR.plan(design, int(index), rep['notes'], evo, eggs=eggs)
        except SR.RunError as e: raise UserError(str(e)) from None
        r = self.preview(jid, secs=P['secs'], presses=P['presses'], pokes=P['pokes'], start=P['start'], prefix=P['prefix'])
        return dict(r, plan=P)

    # ---------------------------------------------------------------- minigames
    def gamefile(self, path):
        p = os.path.normpath(path if os.path.isabs(path) else os.path.join(bases.REPO, path))
        if not (p.startswith(os.path.join(bases.REPO, 'games')) or p.startswith(self.ws)) or not p.endswith('.json'): raise UserError('games are read from the kit\'s games folder or the workspace')
        return dict(program=json.load(open(p)))

    def minigame_check(self, program, base=None):
        from .. import minigame_prompt as MP
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f: json.dump(program, f); path = f.name
        try: ok, lines = MP.check_file(path, base, self.roms)
        finally: os.remove(path)
        return dict(ok=ok, lines=lines)

    def minigame_prompt(self, idea):
        from .. import minigame_prompt as MP
        return dict(prompt=MP.prompt(idea))

    # ---------------------------------------------------------------- problem report
    def report_problem(self, project, jid=None, note='', page_state=None):
        """a zip for the developer: project, build report and findings, versions, hashes. No ROM contents."""
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        path = os.path.join(self.ws, 'reports', f'tamakit-report-{stamp}.zip')
        try: commit = subprocess.run(['git', '-C', bases.REPO, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
        except Exception: commit = ''
        env = dict(tamakit=VERSION, commit=commit, python=sys.version, platform=platform.platform(), when=stamp,
                   roms={k: v[1]['sha256'] for k, v in self.found().items()}, note=note, page=page_state)
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('README.txt', 'tamakit problem report: the project, what the last build said, and the setup. It holds no ROM contents (only SHA-256 hashes).\n')
            z.writestr('environment.json', json.dumps(env, indent=1))
            z.writestr('project.json', json.dumps(project, indent=1))
            if jid and jid in self.jobs:
                j = self.jobs[jid]; z.writestr('job.json', json.dumps({k: v for k, v in j.items() if k not in ('result',)} | {'result_summary': _summary(j.get('result'))}, indent=1, default=str))
                d = os.path.join(self.ws, 'builds', jid)
                for f in ('rom.report.json', 'rom.diagnostics.json', 'findings.json', 'rom.patch.json'):
                    if os.path.exists(os.path.join(d, f)): z.write(os.path.join(d, f), f)
        return dict(path=path, download=f'api/reportfile?f={os.path.basename(path)}')


class UserError(Exception):
    pass


def _summary(r):
    if not isinstance(r, dict): return r
    return {k: v for k, v in r.items() if k not in ('frames', 'ram')}


def _jsonable(x):
    try: json.dumps(x); return x
    except TypeError: return str(x)


def _absolutise(proj, d):
    """example projects use paths relative to their folder; the app keeps them absolute"""
    for e in proj.get('modules', []):
        p = e.get('params', {})
        for k in ('program',):
            if isinstance(p.get(k), str) and not os.path.isabs(p[k]): p[k] = os.path.normpath(os.path.join(d, p[k]))
        for spec in (p.get('characters') or {}).values() if e['use'] == 'sprites' else ():
            if isinstance(spec.get('image'), str) and not os.path.isabs(spec['image']): spec['image'] = os.path.normpath(os.path.join(d, spec['image']))


def route(app, method, r, q, body):
    """one request of the app page: method GET or POST, r the path after /api/, q the query, body the JSON body.
    Returns (status, body, content type, headers): body a dict / list (JSON) or bytes. The HTTP handler serves it on
    this computer; in the browser (docs/WEB.md) the page's worker calls it the same way, so both answer alike."""
    try:
        if method == 'GET':
            if r == 'info': return (200, app.info())
            if r == 'roster': return (200, app.roster(q['base']))
            if r == 'table': return (200, app.table(q['base'], q['name']))
            if r == 'death': return (200, app.death(q['base']))
            if r == 'sounds': return (200, app.sounds(q['base']))
            if r == 'editor': return (200, app.editor(q['base']))
            if r == 'projects': return (200, app.projects())
            if r == 'pets': return (200, app.pets())
            if r == 'project': return (200, app.load(q.get('name'), q.get('example')))
            if r == 'backups': return (200, app.backups(q['name']))
            if r == 'gamefile': return (200, app.gamefile(q['path']))
            if r == 'job': return (200, app.job(q['id']))
            if r == 'play/poll': return (200, app.play_poll(q['sid'], q.get('v'), q.get('e')))
            if r in ('rom', 'file'):
                jid = re.sub(r'[^0-9a-f]', '', q.get('job', '')); f = 'rom.bin' if r == 'rom' else q.get('f', '')
                if f not in ('rom.bin', 'rom.patch.json', 'rom.report.json', 'rom.lst'): raise UserError('no such file')
                data = open(os.path.join(app.ws, 'builds', jid, f), 'rb').read()
                name = (q.get('name') or 'tamagotchi').replace('"', '') + ('.bin' if f == 'rom.bin' else '_' + f[4:])
                return (200, data, 'application/octet-stream', {'Content-Disposition': f'attachment; filename="{name}"'})
            if r == 'reportfile':
                f = os.path.basename(q.get('f', '')); data = open(os.path.join(app.ws, 'reports', f), 'rb').read()
                return (200, data, 'application/zip', {'Content-Disposition': f'attachment; filename="{f}"'})
            return (404, dict(error='unknown request'))
        if r == 'webroms' and WEB: return (200, app.web_roms(body.get('add') or [], body.get('remove') or []))
        if r == 'save': return (200, app.save(body['name'], body['project']))
        if r == 'restore': return (200, app.restore(body['name'], body['id']))
        if r == 'build': return (200, app.build(body['project'], check=bool(body.get('check')), quick=body.get('quick', True)))
        if r == 'rescan': return (200, app.rescan())
        if r == 'quit':
            app.play_stop()
            if app.on_quit: threading.Timer(0.3, app.on_quit).start()
            return (200, dict(ok=True))
        if r == 'play/start': return (200, app.play_start(body['job']))
        if r == 'play/keys': return (200, app.play_cmd(body['sid'], f"k {int(body['mask']) & 7}"))
        if r == 'play/speed': return (200, app.play_cmd(body['sid'], f"s {float(body['speed'])}"))
        if r == 'play/pause': return (200, app.play_cmd(body['sid'], f"p {1 if body.get('paused') else 0}"))
        if r == 'play/poke':                 # debug: write RAM nibbles in the running game (hex address < 0x300, value 0-F)
            ps = [(int(a), int(v)) for a, v in body['pokes']]
            if not ps or any(not 0 <= a < 0x300 or not 0 <= v <= 15 for a, v in ps): raise UserError('pokes: RAM 0x000-0x2FF, values 0-15')
            for a, v in ps: app.play_cmd(body['sid'], f'w {a:X} {v:X}')
            return (200, dict(ok=True))
        if r == 'play/stop': return (200, app.play_stop(body.get('sid')))
        if r == 'play/save': return (200, app.play_save(body['sid']))
        if r == 'mod/export': return (200, app.mod_export(body['project'], body.get('title', ''), body.get('author', ''), body.get('description', '')))
        if r == 'mod/open': return (200, app.mod_open(body.get('mod')))
        if r == 'texts/screens': return (200, app.text_screens(body['base']))
        if r == 'texts/free': return (200, app.text_free(body['base']))
        if r == 'pets/survey': return (200, app.pet_survey(body.get('file')))
        if r == 'pets/build': return (200, app.pet_build(body.get('file'), body.get('edits') or {}, body.get('name', '')))
        if r == 'play/load': return (200, app.play_load(body['sid'], body.get('pet')))
        if r == 'preview': return (200, app.preview(body['job'], body.get('preset'), body.get('secs'), body.get('presses'), body.get('pokes'), body.get('start')))
        if r == 'prefs': return (200, app.save_prefs(body))
        if r == 'notes': return (200, app.parse_notes(body['text']))
        if r == 'menus/preview': return (200, app.menu_preview(body['base'], body['spec']))
        if r == 'games/build': return (200, app.game_build(body['spec']))
        if r == 'scenes/cost': return (200, app.scene_cost(body['base'], body['scene']))
        if r == 'secrets/watch': return (200, app.secret_watch(body['job'], body['index']))
        if r == 'secrets/check': return (200, app.secrets_check(body['base'], body['design'], body.get('new', {})))
        if r == 'room': return (200, app.room(body['project']))
        if r == 'fit': return (200, app.fit(body['project']))
        if r == 'table/check': return (200, app.table_check(body['base'], body['name'], body['data']))
        if r == 'minigame/check': return (200, app.minigame_check(body['program'], body.get('base')))
        if r == 'minigame/prompt': return (200, app.minigame_prompt(body['idea']))
        if r == 'report': return (200, app.report_problem(body.get('project'), body.get('job'), body.get('note', ''), body.get('page')))
        return (404, dict(error='unknown request'))
        return (404, dict(error='unknown request'))
    except (UserError, KeyError, FileNotFoundError) as e: return (400, dict(error=_msg(e)))
    except Exception as e: return (500, dict(error=f'{type(e).__name__}: {e}'))


def handler(app):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def _send(self, code, body, ctype='application/json', extra=None):
            if isinstance(body, (dict, list)): body = json.dumps(body).encode()
            elif isinstance(body, str): body = body.encode()
            self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            for k, v in (extra or {}).items(): self.send_header(k, v)
            self.end_headers(); self.wfile.write(body)

        def _local(self):                                       # refuse other sites' pages talking to us
            o = self.headers.get('Origin')
            return not o or re.match(r'^https?://(127\.0\.0\.1|localhost)(:\d+)?$', o)

        def do_GET(self):
            u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if not u.path.startswith('/api/'): return self._static(u.path)
            return self._send(*route(app, 'GET', u.path[5:], q, None))

        def do_POST(self):
            if not self._local(): return self._send(403, dict(error='only this computer\'s pages may use the app'))
            u = urlparse(self.path)
            try:
                n = int(self.headers.get('Content-Length') or 0)
                if n > 20_000_000: raise UserError('request too large')
                body = json.loads(self.rfile.read(n) or b'{}')
            except UserError as e: return self._send(400, dict(error=_msg(e)))
            except Exception as e: return self._send(400, dict(error=f'bad request: {e}'))
            return self._send(*route(app, 'POST', u.path[5:], {}, body))

        def _static(self, path):
            if path in ('', '/'): path = '/index.html'
            f = os.path.normpath(os.path.join(STATIC, path.lstrip('/')))
            if not f.startswith(STATIC) or not os.path.isfile(f): return self._send(404, 'not found', 'text/plain')
            ct = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
                  '.svg': 'image/svg+xml', '.png': 'image/png'}.get(os.path.splitext(f)[1], 'application/octet-stream')
            return self._send(200, open(f, 'rb').read(), ct)
    return H


def _msg(e): return f'missing {e}' if isinstance(e, KeyError) else str(e)


def default_roms(ws):
    """the kit's roms/ folder when run from the source; the workspace's roms/ in a packaged app"""
    r = os.path.join(bases.REPO, 'roms')
    if getattr(sys, 'frozen', False) or not os.path.isdir(r):
        r = os.path.join(ws, 'roms'); os.makedirs(r, exist_ok=True)
    return r


def serve(port=0, workspace=None, roms=None, opened=None):
    ws = workspace or os.path.join(os.path.expanduser('~'), 'TamaKit')
    app = App(ws, roms or default_roms(ws))
    srv = ThreadingHTTPServer(('127.0.0.1', port), handler(app))
    url = f'http://127.0.0.1:{srv.server_address[1]}/'
    print(f'tamakit app: {url}  (workspace {app.ws})', flush=True)
    if opened: threading.Thread(target=opened, args=(url,), daemon=True).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    return srv
