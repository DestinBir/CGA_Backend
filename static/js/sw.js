const CACHE = 'cga-v1';
const PRECACHE_URLS = [
  '/',
  '/static/css/public-site.css',
  '/static/css/ui-fixes.css',
  '/static/css/messages-toast.css',
  '/static/js/public-site.js',
  '/static/js/messages-toast.js',
  '/static/images/logo.svg',
];

self.addEventListener('install', (event) => {
  self.skipWaiting();
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(PRECACHE_URLS))
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;
  event.respondWith(
    caches.match(request).then((cached) => cached || fetch(request).then((response) => {
      const copy = response.clone();
      if (response.ok && request.url.startsWith(self.location.origin) &&
          !request.url.includes('/dashboard/')) {
        caches.open(CACHE).then((cache) => cache.put(request, copy));
      }
      return response;
    }))
  );
});
