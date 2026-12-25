/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* Emulator icon sets: the menu icons emulators draw beside the screen (food, lights, game, medicine, toilet, status,
   discipline, attention ...), as pictures you load, edit and save as a sheet for your emulator. The kit ships none:
   load your own sheet (one row of icons), as with ROMs. Kept in the project (key "icons": {"size": 16, "icons":
   [{"name", "rows"}]}); the live emulator in the app shows them instead of its symbols. */
const ICN = { sel: 0 };
const ICON_NAMES = ['food', 'lights', 'game', 'medicine', 'toilet', 'status', 'discipline', 'attention', 'extra 1', 'extra 2'];
const iconSet = () => S.project?.icons || null;
function iconSheetRows(img, n, size) {       // one row of n icons, each sampled to size x size dots
  const cw = img.width / n, dark = gfxPixels(img);
  return Array.from({ length: n }, (_, k) => Array.from({ length: size }, (_, y) => Array.from({ length: size }, (_, x) =>
    dark(Math.floor(k * cw + (x + 0.5) * cw / size), Math.floor((y + 0.5) * img.height / size)) ? '#' : '.').join('')));
}
function iconsPanel() {
  const set = iconSet();
  const file = h('input', { type: 'file', accept: 'image/*', id: 'icn-file', onchange: async e => {
    const f = e.target.files[0]; if (!f) return; let img; try { img = await gfxLoad(f); } catch (err) { toast(err.message); return; }
    const guess = Math.max(1, Math.round(img.width / img.height));
    const n = Number(prompt(`How many icons are in this row? (it looks like ${guess})`, guess)); if (!(n >= 1 && n <= 16)) return;
    const size = Number(prompt('How many dots each (8-32)?', 16)); if (!(size >= 8 && size <= 32)) return;
    const rows = iconSheetRows(img, n, size);
    commit(p => { p.icons = { size, icons: rows.map((r, k) => ({ name: ICON_NAMES[k] || `icon ${k + 1}`, rows: r })) }; }); ICN.sel = 0; } });
  const out = [h('h3', {}, 'Emulator icons'),
    h('p', { class: 'muted' }, 'The menu icons emulators show beside the screen. Load your own icon sheet (one row of icons), change them to match your menus, and save the sheet for your emulator. The app\'s live screen uses them too.'),
    h('div', { class: 'tools' }, h('label', { class: 'button' }, 'Load an icon sheet … ', file),
      h('button', { onclick: () => { const size = 16; commit(p => { p.icons = { size, icons: ICON_NAMES.slice(0, 8).map(nm => ({ name: nm, rows: Array.from({ length: size }, () => '.'.repeat(size)) })) }; }); } }, 'Start from blank icons'),
      set ? h('button', { id: 'icn-save', onclick: () => iconsExport(set) }, '⤓ Save the sheet (.png)') : null,
      set ? h('button', { onclick: () => { if (confirm('Remove the icon set from this project?')) commit(p => { delete p.icons; }); } }, 'Remove') : null)];
  if (!set) return out;
  ICN.sel = Math.min(ICN.sel, set.icons.length - 1);
  out.push(h('div', { class: 'tools', id: 'icn-row' }, set.icons.map((ic, k) => h('span', { class: 'gl' + (k === ICN.sel ? ' on' : ''), title: ic.name, onclick: () => { ICN.sel = k; render(); } }, lcdCanvas(ic.rows, 3), h('small', {}, ' ' + ic.name)))));
  const ic = set.icons[ICN.sel];
  out.push(h('div', { class: 'tools' }, h('label', {}, 'Name ', h('input', { value: ic.name, style: 'width:10em', onchange: e => commit(p => { p.icons.icons[ICN.sel].name = e.target.value; }, true) })),
    h('button', { class: 'small', disabled: ICN.sel === 0, onclick: () => { commit(p => { const a = p.icons.icons; [a[ICN.sel - 1], a[ICN.sel]] = [a[ICN.sel], a[ICN.sel - 1]]; }); ICN.sel--; } }, '◀ move'),
    h('button', { class: 'small', disabled: ICN.sel === set.icons.length - 1, onclick: () => { commit(p => { const a = p.icons.icons; [a[ICN.sel + 1], a[ICN.sel]] = [a[ICN.sel], a[ICN.sel + 1]]; }); ICN.sel++; } }, 'move ▶'),
    h('button', { class: 'small', onclick: () => commit(p => { p.icons.icons.splice(ICN.sel + 1, 0, { name: 'new icon', rows: Array.from({ length: set.size }, () => '.'.repeat(set.size)) }); }) }, '+ icon'),
    set.icons.length > 1 ? h('button', { class: 'small', onclick: () => { commit(p => { p.icons.icons.splice(ICN.sel, 1); }); ICN.sel = Math.max(0, ICN.sel - 1); } }, 'remove icon') : null));
  out.push(scnPixelEditor(ic.rows, rows => commit(p => { p.icons.icons[ICN.sel].rows = rows.map(r => r.slice(0, set.size).padEnd(set.size, '.')).slice(0, set.size); })));
  return out;
}
function iconsCanvas(set, scale = 4) {      // the sheet: one row, black dots on transparent, 1 icon-width gap free
  const n = set.icons.length, s = set.size, c = document.createElement('canvas'); c.width = n * s * scale; c.height = s * scale;
  const g = c.getContext('2d'); g.fillStyle = '#000';
  set.icons.forEach((ic, k) => ic.rows.forEach((r, y) => [...r].forEach((ch, x) => { if (ch === '#') g.fillRect((k * s + x) * scale, y * scale, scale, scale); })));
  return c;
}
function iconsExport(set) {
  iconsCanvas(set).toBlob(b => { const a = h('a', { href: URL.createObjectURL(b), download: (S.name || 'icons') + '_icons.png' }); document.body.append(a); a.click(); a.remove(); });
}
// the live emulator: the project's icons in place of the symbols (the toy's 8 icons, in order)
function liveIcon(i) {
  const set = iconSet(); const ic = set?.icons?.[i];
  return ic ? lcdCanvas(ic.rows, Math.max(1, Math.round(28 / set.size))) : (faIcon(i) || ICONS[i]);   // a project's own set, else Font Awesome's outlines (faicons.js)
}
