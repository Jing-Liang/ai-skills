// Minimal pass-through Service Worker for clean PWA installation (never caches API responses)
self.addEventListener('install', (event) => {
  self.skipWaiting();
});
self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});
self.addEventListener('fetch', (event) => {
  // Network-first passthrough to guarantee fresh local data & zero stale auth state
  event.respondWith(fetch(event.request));
});
