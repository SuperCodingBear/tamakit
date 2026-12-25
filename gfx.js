/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* Paste or drop a picture into whatever graphic editor is on screen. Each editor registers what it takes while it
   renders (gfxTarget({sizes: [{w, h, label, apply(rows)}], sheet(frames)})); render() clears it first. A picture is
   read at a whole scale when it has one (drawn here, or saved with "Save as image"), otherwise sampled cell by cell
   when its proportions match; dark = alpha > 50% and brightness < 50%. A row of 16 x 16 poses with 1-dot gaps (the
   "Save as image" layout) fills every pose of a character at once: upper and lower halves together. */
const GFX = { target: null };
function gfxTarget(t) { GFX.target = t; }
function gfxPixels(img) {
  const c = document.createElement('canvas'); c.width = img.width; c.height = img.height; const g = c.getContext('2d'); g.drawImage(img, 0, 0);
  const d = g.getImageData(0, 0, img.width, img.height).data;
  return (x, y) => { const i = (Math.min(img.height - 1, y) * img.width + Math.min(img.width - 1, x)) * 4; return d[i + 3] > 127 && d[i] + d[i + 1] + d[i + 2] < 384; };
}
function gfxRows(img, w, hgt) {              // null when the proportions do not match
  if (Math.abs(img.width / img.height - w / hgt) > 0.02 * (w / hgt)) return null;
  const sx = img.width / w, sy = img.height / hgt, dark = gfxPixels(img);
  return Array.from({ length: hgt }, (_, y) => Array.from({ length: w }, (_, x) => dark(Math.floor((x + 0.5) * sx), Math.floor((y + 0.5) * sy)) ? '#' : '.').join(''));
}
function gfxSheet(img) {                     // a row of n 16 x 16 poses with 1-dot gaps, at a whole scale
  const s = img.height / 16, n = (img.width / s + 1) / 17;
  if (!Number.isInteger(s) || s < 1 || !Number.isInteger(n) || n < 2 || n > 16) return null;
  const dark = gfxPixels(img);
  return Array.from({ length: n }, (_, k) => Array.from({ length: 16 }, (_, y) => Array.from({ length: 16 }, (_, x) => dark((k * 17 + x) * s + (s >> 1), y * s + (s >> 1)) ? '#' : '.').join('')));
}
function gfxLoad(file) {
  return new Promise((res, rej) => { const img = new Image(); img.onload = () => res(img); img.onerror = () => rej(new Error('that is not a picture this app can read')); img.src = URL.createObjectURL(file); });
}
async function gfxApply(file) {
  const t = GFX.target; if (!t || !file) return false;
  let img; try { img = await gfxLoad(file); } catch (e) { toast(e.message); return true; }
  if (t.sheet) { const fr = gfxSheet(img); if (fr) { t.sheet(fr); return true; } }
  for (const s of t.sizes || []) { const rows = gfxRows(img, s.w, s.h); if (rows) { s.apply(rows); toast(`picture placed: ${s.label}`); return true; } }
  toast(`this picture is ${img.width} × ${img.height}; here it takes ` + (t.sizes || []).map(s => `${s.w} × ${s.h} (${s.label})`).join(' or ') + (t.sheet ? ', or a row of 16 × 16 poses with 1-dot gaps' : '') + ', at any scale');
  return true;
}
document.addEventListener('paste', e => {
  if (!GFX.target || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '')) return;
  const item = [...(e.clipboardData?.items || [])].find(i => i.type.startsWith('image/')); if (!item) return;
  e.preventDefault(); gfxApply(item.getAsFile());
});
document.addEventListener('dragover', e => { if (GFX.target && [...(e.dataTransfer?.types || [])].includes('Files')) { e.preventDefault(); document.body.classList.add('dropping'); } });
document.addEventListener('dragleave', e => { if (!e.relatedTarget) document.body.classList.remove('dropping'); });
document.addEventListener('drop', e => {
  document.body.classList.remove('dropping');
  const f = [...(e.dataTransfer?.files || [])].find(x => x.type.startsWith('image/')); if (!GFX.target || !f) return;
  e.preventDefault(); gfxApply(f);
});
