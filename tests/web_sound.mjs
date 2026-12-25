// Run live.wasm (the web player) in Node with the same button script as the native emulator's BOOT, in small slices,
// and print every buzzer change it logs with its absolute time in ticks: "tick kind value" (kind F = frequency, E = on/off).
// usage: node tests/web_sound.mjs live.wasm ROM SECS SCRIPT
import fs from 'fs'; import { WASI } from 'wasi';
const [wasmFile, romFile, secs, script] = process.argv.slice(2);
const wasi = new WASI({ version: 'preview1', args: [], env: {} });
const { instance } = await WebAssembly.instantiate(fs.readFileSync(wasmFile), { wasi_snapshot_preview1: wasi.wasiImport });
wasi.initialize(instance); const ex = instance.exports;
const rom = fs.readFileSync(romFile); const rp = ex.live_rom(rom.length); new Uint8Array(ex.memory.buffer, rp, rom.length).set(rom);   // after the malloc: memory may have grown
if (!ex.live_init(rom.length)) { console.error('init failed'); process.exit(1); }
const presses = script.split(',').map(t => { const [s, b, d] = t.split(':'); return { t: +s, m: [...b].reduce((m, c) => m | ({ L: 1, M: 2, R: 4 }[c] || 0), 0), d: d ? +d : 0.3 }; });
const SLICE = 32;                                  // ticks per slice (about 1 ms): presses land within a slice of the script's time
let out = [];
for (let at = 0; at < secs * 32768; at += SLICE) {
  const s = at / 32768; let m = 0; for (const p of presses) if (s >= p.t && s < p.t + p.d) m |= p.m;
  ex.live_buttons(m);
  const start = Math.round(ex.live_seconds() * 32768);
  ex.live_run(SLICE);
  const n = ex.live_sound_n(), a = new Int32Array(ex.memory.buffer, ex.live_sound(), n * 3);
  for (let i = 0; i < n; i++) out.push(`${start + a[3 * i]} ${a[3 * i + 1] ? 'E' : 'F'} ${a[3 * i + 2]}`);
  ex.live_sound_clear();
}
fs.writeSync(1, out.join('\n') + '\n');
