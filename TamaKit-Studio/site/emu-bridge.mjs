// The emulator (emu/, compiled to WebAssembly) for TamaKit running in Pyodide: tamakit/emu.py calls tamakitEmu(argv,
// env) instead of starting a program. The ROM is read from Pyodide's file system, the emulator runs on an in-memory
// file system, and the files it writes (frames or RAM, PC histogram, sound log) are copied back where argv / env say.
import { WASI, File, OpenFile, ConsoleStdout, PreopenDirectory } from './wasi/index.js';
const OUTS = ['TK_FETCH', 'PCHIST', 'SNDLOG', 'COV', 'WHIST'];
export function makeEmu(module, pyodide) {
  return function tamakitEmu(argvJson, envJson) {
    const argv = JSON.parse(argvJson), env = JSON.parse(envJson), FS = pyodide.FS;
    const dir = new Map([['rom.bin', new File(FS.readFile(argv[0]))]]), back = [];
    const out = (path, name) => { dir.set(name, new File([])); back.push([path, name]); return '/w/' + name; };
    const args = ['tamacov', '/w/rom.bin', argv[1], argv[2], argv[3], out(argv[4], 'out')];
    for (const k of OUTS) if (env[k]) env[k] = out(env[k], k.toLowerCase());
    let err = '';
    const fds = [new OpenFile(new File([])), ConsoleStdout.lineBuffered(() => {}), ConsoleStdout.lineBuffered(l => { err += l + '\n'; }), new PreopenDirectory('/w', dir)];
    const wasi = new WASI(args, Object.entries(env).map(([k, v]) => `${k}=${v}`), fds);
    const inst = new WebAssembly.Instance(module, { wasi_snapshot_preview1: wasi.wasiImport });
    try { wasi.start(inst); } catch (e) { if (!String(e).includes('exit')) throw e; }
    for (const [path, name] of back) { const f = dir.get(name); if (f && f.data.length) FS.writeFile(path, f.data); }
    return err;
  };
}
