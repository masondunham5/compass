const CACHE = "compass-v20";

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE)
      .then(cache => cache.addAll(["/", "/static/manifest.webmanifest", "/static/icon.svg", "/static/icon-192.png", "/static/apple-touch-icon.png"]))
      .then(() => self.skipWaiting())
  );
});

// Remove old app shells so an older HTML page can never be paired with a newer script.
self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys()
      .then(names => Promise.all(names.filter(name => (name.startsWith("health-hub-") || name.startsWith("compass-")) && name !== CACHE).map(name => caches.delete(name))))
      .then(() => self.clients.claim())
  );
});

function saveCopy(request, response) {
  if (response.ok) {
    const copy = response.clone();
    caches.open(CACHE).then(cache => cache.put(request, copy));
  }
  return response;
}

self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;  // data: always live (the page keeps its own copy)

  // Scripts and styles carry a version (?v=…), so a saved copy is always the right one: use it at once.
  if (url.pathname.startsWith("/static/") && url.search) {
    event.respondWith(caches.match(request).then(hit => hit || fetch(request).then(response => saveCopy(request, response))));
    return;
  }
  // The page itself: always the newest (it must match its scripts); the saved copy only when offline.
  if (request.mode === "navigate" && url.pathname === "/") {
    event.respondWith(fetch(request).then(response => saveCopy("/", response)).catch(() => caches.match("/")));
    return;
  }
  event.respondWith(fetch(request).catch(() => caches.match(request)));
});
