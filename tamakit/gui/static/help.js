/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
'use strict';
/* Help: recipes (how to do the common things; "Take me there" opens the page and points at the control, "Do it for me"
   presses the same buttons you would) and the first-run tour (shown once; Help → Tour shows it again). */
const RECIPES = [
  { id: 'redraw', t: 'Redraw a character', what: 'Give any life stage a new look, pose by pose.',
    steps: ['Pick a Tamagotchi, then a character.', 'Click dots to draw; each pose is 16 × 16.', 'Room (left) says if the drawing fits; ✓ means it does.'],
    go: () => beginnerAt(S.project ? 'character' : 'base'), at: () => S.project ? '#view .cards' : '#view .cards' },
  { id: 'secret', t: 'Add a secret character', what: 'A character the pet only becomes when the player does something: plays 20 games, feeds at midnight …',
    steps: ['Pick a Tamagotchi.', 'Secret characters: pick the stage, then what the player must do.', '"Watch it happen" runs the emulator until the secret fires.'],
    go: () => beginnerAt('secrets'), at: () => '#view h2' },
  { id: 'eggs', t: 'Let the player pick from four eggs', what: 'Four eggs on the egg screen (A picks), each hatching its own baby; with egg pictures each can look different.',
    steps: ['Extras → Eggs → "+ Add an egg" up to four.', 'Pick each egg\'s baby; draw how each egg looks under Advanced → Scenes.', 'Build: press A on the egg screen to choose.'],
    go: () => beginnerAt('extras'), at: () => '#tree-eggs', doit: async () => { beginnerAt('extras'); for (let i = 0; i < 4 && document.getElementById('egg-add'); i++) { document.getElementById('egg-add').click(); await tick(); } } },
  { id: 'clock', t: 'Use a 24-hour clock', what: 'The time shows 0-23 with no AM / PM; you can also move it and change the bar.',
    steps: ['Extras → Clock → 24-hour.', 'Optionally: the row, a shift, your own bar marks.'],
    go: () => beginnerAt('extras'), at: () => '#extras-clock', doit: async () => { beginnerAt('extras'); await tick(); document.getElementById('clock-24')?.click(); } },
  { id: 'game', t: 'Add a ready-made game', what: 'A new game in the game menu: catch the drops, dodge, Simon …',
    steps: ['Extras → Ready-made games → press one.', 'Change it or make your own under Advanced → Games.'],
    go: () => beginnerAt('extras'), at: () => '#extras-games', doit: async () => { beginnerAt('extras'); await tick(); document.querySelector('.extras-game')?.click(); } },
  { id: 'translate', t: 'Translate the words on the screen', what: 'The words (MEAL / SNACK, ON / OFF, the status pages …) are 8 × 8 tiles. Redraw them in your language, dot by dot or from a picture.',
    steps: ['Advanced → Translate: the text screens, found in the emulator.', 'Click dots, or drop an 8 × 8 picture on a tile, a 32 × 16 one on a screen, or the edited text sheet for all of them.', 'A tile used on several screens changes on all of them; the tile row says where.', 'A word needs more letters: click a blank cell (dashed) and give it a fresh tile; or point a cell at the blank tile or at another tile.'],
    go: () => { if (!S.project) return beginnerAt('base'); S.pets = false; S.mode = 'advanced'; document.getElementById('mode-advanced')?.classList.add('on'); document.getElementById('mode-beginner')?.classList.remove('on'); S.tab = 'translate'; render(); }, at: () => '#tr-screens' },
  { id: 'anims', t: 'See every character\'s animations', what: 'Each character in each state (walk, eat, sleep, happy, sick …) as the game plays it, or as your project has it.',
    steps: ['Advanced → Tables → Animation steps (or Moves by state): Default animations, under the mockup.', 'Pick one character to see it bigger; switch to "this project" to see your changes marked.'],
    go: () => { if (!S.project) return beginnerAt('base'); S.pets = false; S.mode = 'advanced'; document.getElementById('mode-advanced')?.classList.add('on'); document.getElementById('mode-beginner')?.classList.remove('on'); S.tab = 'tables'; S.table = 'animation'; render(); }, at: () => '#gal' },
  { id: 'fit', t: 'When it does not fit', what: 'The Room box shows what is left. If a build is too big, "Make it fit" builds every way out and lists the ones that work.',
    steps: ['Look at Room on the left.', 'Press "Make it fit" there, then Apply one of the ways out.'],
    go: () => beginnerAt(S.project ? 'character' : 'base'), at: () => '#room-box' },
  { id: 'play', t: 'Play it, and keep a pet for later', what: 'Play runs the build here; Save pet keeps the running pet in a file to load again.',
    steps: ['Build and try it → Play.', 'Save pet / Load pet under the screen.'],
    go: () => beginnerAt('export'), at: () => '#btn-play' },
  { id: 'share', t: 'Share your mod', what: 'One .tkmod file for others with the same ROM. It holds no ROM content.',
    steps: ['Build it.', '"Share as a mod…": a title, your name, a few lines.', 'Others open it with Open → "Open a mod file".'],
    go: () => beginnerAt('export'), at: () => '#btn-share-mod' },
  { id: 'pets', t: 'Redraw pictures of another pet', what: 'Angel, Umino, Mothra, Digital Monster …: play them and redraw what they show on screen.',
    steps: ['Put your own 16 KB dump in the roms folder.', 'Open → "Other pets (first step)…", pick it, click a picture.'],
    go: () => openPets(), at: () => '#pets-list' },
];
const tick = () => new Promise(r => setTimeout(r, 60));
function beginnerAt(step) {
  if (S.pets) { S.pets = false; }
  if (!S.project && step !== 'base') step = 'base';
  S.mode = 'beginner'; document.getElementById('mode-beginner')?.classList.add('on'); document.getElementById('mode-advanced')?.classList.remove('on');
  S.step = step; render();
}
function pointAt(sel, text) {
  document.querySelectorAll('.tour-spot').forEach(e => e.classList.remove('tour-spot'));
  const el = sel && document.querySelector(sel); if (!el) return false;
  el.classList.add('tour-spot'); el.scrollIntoView({ block: 'center', behavior: 'smooth' });
  setTimeout(() => el.classList.remove('tour-spot'), 4000);
  if (text) toast(text, 4000);
  return true;
}
async function recipesDialog() {
  const body = h('div', { id: 'recipes' }, h('h3', {}, 'Recipes'),
    h('p', { class: 'muted' }, 'How to do the common things. "Take me there" opens the page and points at the control; "Do it for me" presses the same buttons you would (Undo takes it back).'),
    ...RECIPES.map(r => h('details', { class: 'recipe', 'data-recipe': r.id }, h('summary', {}, h('b', {}, r.t), ' — ', r.what),
      h('ol', {}, r.steps.map(s => h('li', {}, s))),
      h('div', { class: 'tools' },
        h('button', { class: 'recipe-go', onclick: async e => { e.preventDefault(); $('#dlg').close('x'); await r.go(); await tick(); pointAt(r.at(), r.t); } }, 'Take me there'),
        r.doit ? h('button', { class: 'recipe-do', disabled: !S.project, title: S.project ? '' : 'pick a Tamagotchi first',
          onclick: async e => { e.preventDefault(); $('#dlg').close('x'); await r.doit(); await tick(); render(); pointAt(r.at(), 'Done: ' + r.t); } }, 'Do it for me') : null))));
  await dialog(body, [['Close', 'x']]);
}

// ---- first-run tour
const TOUR = [
  ['#btn-open', 'Open', 'Your saved projects, examples, mod files from others, and other pets.'],
  ['#mode-beginner', 'Beginner and Advanced', 'Beginner walks you through it step by step. Advanced has every editor: tables, sound, games, menus, modules.'],
  ['#side', 'The steps', 'Pick a Tamagotchi, pick a character, draw it, change how it behaves, add secrets and extras, then build.'],
  ['#btn-play', 'Play', 'Builds if anything changed, then runs it here. Every build is a new ROM file for emulators; your original files are never changed.'],
  ['#btn-help', 'Help', 'Recipes for the common things, and this tour again.'],
];
async function tour(force) {
  try { if (!force && localStorage.getItem('tamakit.toured')) return; localStorage.setItem('tamakit.toured', '1'); } catch (e) { if (!force) return; }
  for (let i = 0; i < TOUR.length; i++) {
    const [sel, t, txt] = TOUR[i];
    const el = document.querySelector(sel); if (!el) continue;
    const v = await bubble(el, t, txt, i, TOUR.length);
    if (v !== 'next') break;
  }
  document.querySelectorAll('.tour-spot').forEach(e => e.classList.remove('tour-spot'));
}
function bubble(el, title, text, i, n) {
  return new Promise(res => {
    document.querySelectorAll('.tour-spot').forEach(e => e.classList.remove('tour-spot')); el.classList.add('tour-spot');
    const r = el.getBoundingClientRect();
    const b = h('div', { class: 'tour-bubble', id: 'tour-bubble', role: 'dialog' }, h('b', {}, title), h('p', {}, text),
      h('div', { class: 'tools' }, h('span', { class: 'muted' }, `${i + 1} / ${n}`),
        h('button', { id: 'tour-skip', onclick: () => { b.remove(); res('skip'); } }, 'Skip'),
        h('button', { class: 'primary', id: 'tour-next', onclick: () => { b.remove(); res('next'); } }, i + 1 < n ? 'Next' : 'Done')));
    document.body.append(b);
    const bw = b.offsetWidth, bh = b.offsetHeight;
    let x = Math.min(Math.max(8, r.left), window.innerWidth - bw - 8), y = r.bottom + 10;
    if (y + bh > window.innerHeight - 8) y = Math.max(8, r.top - bh - 10);
    if (r.height > window.innerHeight / 2) { x = Math.min(r.right + 12, window.innerWidth - bw - 8); y = 120; }
    b.style.left = x + 'px'; b.style.top = y + 'px';
  });
}
function helpMenu() {
  return dialog(h('div', {}, h('h3', {}, 'Help'),
    h('div', { class: 'tools' }, h('button', { id: 'help-recipes', onclick: e => { e.preventDefault(); $('#dlg').close('x'); recipesDialog(); } }, 'Recipes'),
      h('button', { id: 'help-tour', onclick: e => { e.preventDefault(); $('#dlg').close('x'); tour(true); } }, 'Show the tour again')),
    h('p', { class: 'muted' }, 'The guides are in the kit\'s docs folder: USER_GUIDE.md first.'),
    h('p', { id: 'about', class: 'muted' }, `TamaKit ${S.info?.version || ''}, made by ${S.info?.author || 'Skrunkly'}. Free software under the GNU GPL (${S.info?.license || 'GPL-3.0-or-later'}): see LICENSE and CREDITS.md. `,
      'It contains no Bandai ROM content; Tamagotchi is a trademark of Bandai, which has nothing to do with TamaKit.')), [['Close', 'x']]);
}
