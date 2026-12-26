/* YOULO Service Worker – PWA-Grundschutz (Phase 1)
   Wichtig: API-Aufrufe und Uploads werden NICHT gecacht. */
const CACHE_NAME = 'youlo-shell-v3';
const SHELL = [
  '/',
  '/static/styles.css',
  '/static/js/core.js',
  '/static/js/social.js',
  '/static/js/chat-live.js',
  '/static/js/community.js',
  '/static/js/staff.js',
  '/static/js/actions.js',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  '/static/icons/favicon.svg',
  '/static/assets/youlo-logo.svg',
  '/static/assets/youlo-mark.svg',
  '/manifest.webmanifest'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Niemals API-Antworten, Beweise, Uploads oder das Service-Worker-Skript cachen.
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/uploads/') || url.pathname === '/sw.js') {
    return;
  }

  // Navigation: Netzwerk zuerst, bei Offline die gecachte Hülle.
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request).catch(() => caches.match('/'))
    );
    return;
  }

  // Statische Dateien: Cache zuerst, im Hintergrund aktualisieren.
  if (url.pathname.startsWith('/static/') || url.pathname === '/manifest.webmanifest') {
    event.respondWith(
      caches.match(request).then((cached) => {
        const network = fetch(request).then((response) => {
          if (response && response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        }).catch(() => cached);
        return cached || network;
      })
    );
  }
});
