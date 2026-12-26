/* Shows push notifications. It caches nothing: private pages must not stay on the device. */
self.addEventListener('install', () => self.skipWaiting());

self.addEventListener('activate', (event) => {
  event.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((key) => key.startsWith('cga-')).map((key) => caches.delete(key))))
    .then(() => self.clients.claim()));
});

self.addEventListener('push', (event) => {
  let data = {};
  try { data = event.data.json(); } catch (e) { /* the browser requires a notification anyway */ }
  event.waitUntil(self.registration.showNotification(data.title || 'CGA Enterprise', {
    body: data.body || 'Vous avez une nouvelle notification.',
    icon: '/static/images/icon-192.png',
    badge: '/static/images/badge-96.png',
    lang: 'fr',
    data: { url: data.url || '/dashboard/notifications/' },
  }));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const url = new URL(event.notification.data.url, self.location.origin);
  if (url.origin !== self.location.origin) return;
  event.waitUntil(self.clients.matchAll({ type: 'window' }).then((windows) => {
    const open = windows.find((client) => new URL(client.url).pathname === url.pathname);
    return open ? open.focus() : self.clients.openWindow(url.href);
  }));
});
