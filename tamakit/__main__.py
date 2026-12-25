# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""tamakit command line.
  python3 -m tamakit identify ROM...                 what each file is (base, known build, unknown) and its size target
  python3 -m tamakit build PROJECT.json [--roms DIR] [--out DIR] [--name NAME] [--lock | --no-lock]
                                                     compile a project: ROM, report, patch (.json + standalone .py), listing
                                                     --lock writes the placement used back into the project file
                                                     --no-lock ignores the project's placement (the allocator places everything)
                                                     the validator runs on every build; errors stop it (--force writes the ROM anyway)
  python3 -m tamakit check PROJECT.json [--roms DIR] [--out DIR] [--no-lock] [--quick]
                                                     build, then play it in the emulator: static + run checks,
                                                     NAME.diagnostics.json (no ROM content, safe to share)
  python3 -m tamakit apply PATCH.json BASE.bin OUT.bin
  python3 -m tamakit modules                         list the available modules
  python3 -m tamakit sprites list BASE_ID             characters, poses (with the states that use them), tile use
  python3 -m tamakit sprites export BASE_ID CHARS OUT.png [--scale N]   e.g. CHARS = 5 or 2,3,4 (one row per character)
  python3 -m tamakit sprites preview IMAGE FRAMES OUT.png [--row N --scale N --spacing N --margin N --threshold N --invert]
  python3 -m tamakit tables list
  python3 -m tamakit tables glyphsheet BASE_ID OUT.png   all 64 small graphics (to make a charmap or edit glyphs)
  python3 -m tamakit tables dump BASE_ID [TABLE] [--roms DIR]   editable JSON of one table (or all) of a base ROM
  python3 -m tamakit minigame prompt "IDEA"          a complete prompt for writing the game with an LLM (docs/MINIGAMES.md)
  python3 -m tamakit minigame check GAME.json [--base BASE_ID]   problems in plain words, or the compiled size
  python3 -m tamakit minigame reference              the language reference (statements, conditions, limits)
  python3 -m tamakit gui [--port N] [--workspace DIR] [--no-open]   the app, in your browser (docs/GUI.md)
  python3 -m tamakit app [--workspace DIR]           the app in its own window
  python3 -m tamakit sound list BASE_ID              the stock jingles: event, where the game plays it, notes
  python3 -m tamakit sound wav BASE_ID OUT_DIR       every stock jingle as a WAV preview (square wave, as the buzzer)
  python3 -m tamakit sound wav PROJECT.json OUT_DIR  the project's own jingles as WAV previews
  python3 -m tamakit sound play "C7:4 F7:3 -:2 G#7:8" OUT.wav   one jingle as a WAV (check the notes before building)"""
import json, os, sys
from . import bases


def main(argv):
    if not argv or argv[0] in ('-h', '--help'): print(__doc__); return 0
    cmd, args = argv[0], argv[1:]
    if cmd == 'identify':
        for p in args: print(json.dumps(bases.identify(p)))
        return 0
    if cmd == 'sprites':
        from . import sprites as S
        from .compiler import _scan_roms
        def opt(k, d, f=int):
            return f(args[args.index(k) + 1]) if k in args else d
        roms = opt('--roms', os.path.join(bases.REPO, 'roms'), str)
        try:
            if args[0] == 'list':
                W = _scan_roms(roms)[args[1]][0]; br = S.browse(W)
                for c, v in br['characters'].items():
                    print(f'character {c:X}: {len(v["poses"])} poses, {v["own_tiles"]} tiles of its own, shares {", ".join(v["shared_tiles"]) or "none"}')
                    for p_ in v['poses']: print(f'   pose {p_["index"]:2d}  codes {p_["top"]} {p_["bottom"]}  states {", ".join(p_["states"]) or "-"}')
                print('unused tile slots:', ', '.join(br['unused_tile_slots']) or 'none'); return 0
            if args[0] == 'export':
                W = _scan_roms(roms)[args[1]][0]; chars = [int(x, 16) for x in args[2].split(',')]
                lay = S.export_png(W, chars, args[3], opt('--scale', 1)); print(json.dumps(lay)); return 0
            if args[0] == 'preview':
                fr = S.load_frames(args[1], int(args[2]), row=opt('--row', 0), scale=opt('--scale', 1), spacing=opt('--spacing', 1),
                                   margin=opt('--margin', 0), threshold=opt('--threshold', None), invert='--invert' in args)
                S.preview_png({opt('--row', 0): fr}, args[3]); print(f'{len(fr)} frames read; preview in {args[3]}'); return 0
        except S.SpriteError as e: print('not imported:', e); return 1
    if cmd == 'tables':
        from . import tables as T
        if not args or args[0] == 'list':
            for k, c in T.CODECS.items(): print(f'{k:14s} {c.title}')
            return 0
        if args[0] == 'glyphsheet':
            from .compiler import _scan_roms
            from .sprites import export_glyphs_png
            W = _scan_roms(os.path.join(bases.REPO, 'roms'))[args[1]][0]; print(json.dumps(export_glyphs_png(W, args[2]))); return 0
        if args[0] == 'dump':
            from .compiler import _scan_roms
            roms = args[args.index('--roms') + 1] if '--roms' in args else os.path.join(bases.REPO, 'roms')
            found = _scan_roms(roms); bid = args[1]
            if bid not in found: print(f'no {bid} ROM in {roms}'); return 1
            W = found[bid][0]; names = [a for a in args[2:] if not a.startswith('--') and a != roms] or list(T.CODECS)
            out = {n: T.CODECS[n].decode(W) for n in names}
            print(json.dumps(out[names[0]] if len(names) == 1 else out, indent=1)); return 0
    if cmd == 'minigame':
        from . import minigame_prompt as MP
        sub = args[0] if args else ''
        if sub == 'prompt' and len(args) > 1: print(MP.prompt(' '.join(args[1:]))); return 0
        if sub == 'reference': print(MP.reference()); return 0
        if sub == 'check' and len(args) > 1:
            base = args[args.index('--base') + 1] if '--base' in args else 'P1-EN'
            ok, lines = MP.check_file(args[1], base); print('\n'.join(lines)); return 0 if ok else 1
        print(__doc__); return 2
    if cmd in ('gui', 'app'):
        def opt(k, d):
            return args[args.index(k) + 1] if k in args else d
        port = int(opt('--port', 0)); ws = opt('--workspace', None); roms = opt('--roms', None)
        if cmd == 'app':
            from .gui import desktop
            return desktop.run(port, ws, roms, fullscreen='--window' not in args)
        from .gui import server
        import webbrowser
        server.serve(port or 8765, ws, roms, None if '--no-open' in args else webbrowser.open)   # Ctrl+C stops it
        return 0
    if cmd == 'sound':
        from . import sound as S
        from .compiler import _scan_roms
        sub = args[0] if args else ''
        try:
            if sub == 'play' and len(args) > 2:
                n = S.parse(args[1]); secs = S.wav(n, args[2]); print(f'{args[2]}: {S.text(n)} ({secs - 0.15:.2f} s)'); return 0
            if sub in ('list', 'wav') and len(args) > 1:
                if args[1].endswith('.json'):
                    p = json.load(open(args[1])); m = [e for e in p['modules'] if e['use'] == 'sounds']
                    js = (m[0].get('params', {}).get('jingles') or {}) if m else {}
                    os.makedirs(args[2], exist_ok=True)
                    for k, t in js.items():
                        secs = S.wav(S.parse(t), os.path.join(args[2], k + '.wav')); print(f'{k}.wav  {secs - 0.15:.2f} s  {t}')
                    return 0
                found = _scan_roms(os.path.join(bases.REPO, 'roms'))
                if args[1] not in found: print(f'no {args[1]} ROM'); return 1
                W = found[args[1]][0]; st = S.sites(W); rp = S.repeats(W)
                if sub == 'wav': os.makedirs(args[2], exist_ok=True)
                for off, ev in sorted(S.STOCK.items(), key=lambda kv: kv[0]):
                    notes = S.decode(W, off, rp.get(ev, 0xF0))
                    line = f'{ev:11s} 0x{off:02X}  {S.EVENT_DOC[ev]:48s} ' + ', '.join(f'0x{a:04X}' for a, _ in st.get(ev, [])) + ('  (repeated)' if ev in rp else '')
                    if sub == 'wav':
                        secs = S.wav(notes, os.path.join(args[2], f'{off:02X}_{ev}.wav')); print(f'{off:02X}_{ev}.wav  {secs - 0.15:.2f} s')
                    else: print(line + '\n            ' + S.text(S.merge(notes) if ev not in rp else notes)[:100])
                return 0
        except S.SoundError as e: print('sound:', e); return 1
        print(__doc__); return 2
    if cmd == 'modules':
        from .modules import all_modules
        for k, m in sorted(all_modules().items()): print(f'{k:22s} {"/".join(m.families):6s} {m.title}' + (f'  [only {", ".join(m.bases)}]' if m.bases else ''))
        return 0
    if cmd == 'apply':
        from .patchfile import apply, PatchError
        try: out = apply(json.load(open(args[0])), open(args[1], 'rb').read())
        except PatchError as e: print('not applied:', e); return 1
        open(args[2], 'wb').write(out); print('wrote', args[2]); return 0
    if cmd == 'check':
        from .compiler import build, BuildError
        from . import checks, validate
        def opt(k, d):
            return args[args.index(k) + 1] if k in args else d
        proj = args[0]; roms = opt('--roms', os.path.join(bases.REPO, 'roms')); out = opt('--out', os.path.join(bases.REPO, 'build', 'projects'))
        p = json.load(open(proj)); name = opt('--name', p.get('output', os.path.splitext(os.path.basename(proj))[0]))
        try: c = build(proj, roms, out, name, ignore_lock='--no-lock' in args)
        except BuildError as e: print('build failed:', e); return 1
        F = c.findings + checks.run_all(c, os.path.join(out, name + '.bin'), quick='--quick' in args)
        dp = os.path.join(out, name + '.diagnostics.json')
        json.dump(dict(project=p.get('name', ''), base=c.base_info['id'], counts=validate.summary(F), findings=F), open(dp, 'w'), indent=1)
        print(validate.text(F)); print('report:', dp)
        return 1 if validate.summary(F)['error'] else 0
    if cmd == 'build':
        from .compiler import build, BuildError
        from .patchfile import script
        def opt(k, d):
            return args[args.index(k) + 1] if k in args else d
        proj = args[0]; roms = opt('--roms', os.path.join(bases.REPO, 'roms')); out = opt('--out', os.path.join(bases.REPO, 'build', 'projects'))
        p = json.load(open(proj)); name = opt('--name', p.get('output', os.path.splitext(os.path.basename(proj))[0]))
        try: c = build(proj, roms, out, name, ignore_lock='--no-lock' in args, force='--force' in args)
        except BuildError as e: print('build failed:', e); return 1
        open(os.path.join(out, name + '_patch.py'), 'w').write(script(c.patch()))
        if '--lock' in args:
            p['placement'] = c.placement_lock(); json.dump(p, open(proj, 'w'), indent=1); print('placement locked in', proj)
        from .validate import summary, text
        n = summary(c.findings)
        if n['error'] or n['warning'] or n['info']: print(text(c.findings))
        r = c.report(); s = r['size']
        print(f'{name}: {r["words_changed"]} words changed, output {r["output_sha256"][:16]}  '
              f'{"original size (12 KB)" if s["fits_real_hardware"] else "16 KB: uses words above 12 KB"}  '
              f'free: bank 0 {r["free_words"]["bank0"]}, bank 1 {r["free_words"]["bank1_below_12k"]}'
              + (f', above 12 KB {r["free_words"]["above_12k"]}' if c.size > bases.WORDS_HW else ''))
        return 0
    print(__doc__); return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
