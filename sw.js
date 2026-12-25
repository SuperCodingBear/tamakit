/* Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE). */
// TamaKit in the browser: the app page asks /api/... as it does on the desktop; this service worker answers those
// requests (downloads included) by asking the page's bridge (bridge.js), which runs the kit. Everything else is the
// site's own files, fetched as usual.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  const i = u.pathname.indexOf('/api/');
  if (u.origin !== self.location.origin || i < 0) return;
  e.respondWith(answer(e, u.pathname.slice(i + 5), u.search.slice(1)));
});
async function answer(e, path, query) {
  let client = e.clientId && await self.clients.get(e.clientId);
  if (!client) client = (await self.clients.matchAll({ type: 'window', includeUncontrolled: true }))[0];   // a download: no client id
  if (!client) return new Response(JSON.stringify({ error: 'TamaKit is not open' }), { status: 503, headers: { 'Content-Type': 'application/json' } });
  const body = e.request.method === 'POST' ? await e.request.text() : null;
  const ch = new MessageChannel();
  const r = await new Promise(res => { ch.port1.onmessage = m => res(m.data); client.postMessage({ tk: 'api', method: e.request.method, path, query, body }, [ch.port2]); });
  return new Response(r.body, { status: r.status, headers: r.headers });
}
