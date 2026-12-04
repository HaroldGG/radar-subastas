/* Service worker: guarda la app para abrirla rápido y sin conexión.
   Los datos (data/*.json) se piden primero a internet y, si no hay red,
   se usa la última copia guardada. */
const VERSION = 'radar-v2';
const APP = ['./', 'index.html', 'estilos.css', 'app.js', 'manifest.webmanifest',
  'iconos/icono-192.png', 'iconos/icono-512.png', 'iconos/favicon.png', 'iconos/apple-touch-icon.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(APP)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  const esDato = url.pathname.includes('/data/') && url.pathname.endsWith('.json');
  const esFoto = url.pathname.includes('/data/fotos/');
  if (esDato || !esFoto) {
    // Primero la red (datos y app siempre frescos); si falla, la copia guardada
    e.respondWith(fetch(e.request).then((r) => {
      if (r.ok) { const copia = r.clone(); caches.open(VERSION).then((c) => c.put(esDato ? url.pathname : e.request, copia)); }
      return r;
    }).catch(() => caches.match(esDato ? url.pathname : e.request).then((r) => r || caches.match('index.html'))));
  } else {
    // Fotos: primero la copia guardada
    e.respondWith(caches.match(e.request).then((r) => r || fetch(e.request).then((resp) => {
      if (resp.ok) { const copia = resp.clone(); caches.open(VERSION).then((c) => c.put(e.request, copia)); }
      return resp;
    })));
  }
});
