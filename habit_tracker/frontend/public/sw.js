// Minimal pass-through Service Worker for PWA installability.
// Avoids intercepting auth/API traffic so Supabase OAuth and live data stay fresh.
self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", () => {
  // Intentionally pass through to the network without caching API/auth responses.
});
