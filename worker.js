/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// TamaKit in the browser: the kit itself (Python, unchanged) in Pyodide, in this worker. The page's requests
// (/api/..., answered by the service worker through bridge.js) are served by tamakit.gui.server.route(), the same
// function that serves the desktop app, so both answer alike. The workspace (projects, backups, settings, your ROM
// files in /ws/roms) is kept in the browser's IndexedDB (Pyodide's IDBFS); nothing leaves the browser.
import { loadPyodide } from './pyodide/pyodide.mjs';
import { makeEmu } from './emu-bridge.mjs';
let py = null, ready = null, syncing = null, dirty = false;
const sync = populate => new Promise((res, rej) => py.FS.syncfs(populate, e => e ? rej(e) : res()));
async function save() {                    // write the workspace back to IndexedDB, one at a time
  if (syncing) { dirty = true; return syncing; }
  syncing = sync(false).catch(e => console.error('storage', e)).finally(() => { syncing = null; if (dirty) { dirty = false; save(); } });
  return syncing;
}
async function init() {
  const t = performance.now();
  py = await loadPyodide({ indexURL: new URL('./pyodide/', import.meta.url).href });
  const [kit, emu] = await Promise.all([fetch('kit.zip').then(r => r.arrayBuffer()), fetch('tamacov.wasm').then(r => r.arrayBuffer())]);
  py.unpackArchive(new Uint8Array(kit), 'zip', { extractDir: '/kit' });
  py.FS.mkdirTree('/ws'); py.FS.mount(py.FS.filesystems.IDBFS, {}, '/ws'); await sync(true);
  self.tamakitEmu = makeEmu(new WebAssembly.Module(emu), py);
  py.runPython(`
import sys, os, json, shutil; sys.path.insert(0, '/kit')
from urllib.parse import parse_qs
for d in ('builds', 'reports'): shutil.rmtree('/ws/' + d, ignore_errors=True)     # last visit's builds: not kept
os.makedirs('/ws/roms', exist_ok=True)
from tamakit.gui.server import App, route
app = App('/ws', '/ws/roms')
def web_route(method, path, qs, body):
    q = {k: v[0] for k, v in parse_qs(qs or '').items()}
    try: b = json.loads(body) if body else {}
    except Exception as e: return 400, json.dumps(dict(error=f'bad request: {e}')).encode(), 'application/json', '{}'
    out = route(app, method, path, q, b)
    code, payload = out[0], out[1]; ctype = out[2] if len(out) > 2 else 'application/json'; hdr = out[3] if len(out) > 3 else {}
    if isinstance(payload, (dict, list)): payload = json.dumps(payload).encode()
    elif isinstance(payload, str): payload = payload.encode()
    return code, payload, ctype, json.dumps(hdr)
`);
  await save();
  return { ms: Math.round(performance.now() - t) };
}
onmessage = async e => {
  const { id, op, method, path, query, body } = e.data;
  try {
    if (op === 'init') { ready = ready || init(); return postMessage({ id, ok: true, data: await ready }); }
    await ready;
    if (op === 'route') {
      const r = py.globals.get('web_route')(method, path, query || '', body || '');
      const [status, payload, ctype, hdr] = r.toJs(); r.destroy();
      const bytes = payload.slice ? payload.slice() : new Uint8Array(payload);
      if (method === 'POST') save();
      return postMessage({ id, ok: true, data: { status, body: bytes, headers: { 'Content-Type': ctype, 'Cache-Control': 'no-store', ...JSON.parse(hdr) } } }, [bytes.buffer]);
    }
    postMessage({ id, ok: false, data: 'unknown request ' + op });
  } catch (err) { postMessage({ id, ok: false, data: String(err.message || err).split('\n').filter(Boolean).slice(-4).join(' ') }); }
};
