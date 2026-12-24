const CACHE_NAME = "avante-v3";
const STATIC_URLS = [
  "/avante.entregas/",
  "/avante.entregas/index.html",
  "/avante.entregas/icons/icon-192x192.png",
  "/avante.entregas/icons/icon-512x512.png",
  "/avante.entregas/icons/maskable-icon-192x192.png",
  "/avante.entregas/icons/maskable-icon-512x512.png",
  "/avante.entregas/manifest.json"
];

function isSupabase(url) {
  return url.hostname.endsWith(".supabase.co");
}

function isGoogleAuth(url) {
  return url.hostname.endsWith("accounts.google.com");
}

function shouldNeverCache(url) {
  return isSupabase(url) || isGoogleAuth(url);
}

function hasQueryOrHash(url) {
  return url.search.length > 0 || url.hash.length > 0;
}

self.addEventListener("install", (event) => {
  self.skipWaiting();
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      const promises = STATIC_URLS.map((url) =>
        cache.add(url).catch((err) => {
          console.warn("Falha ao cachear " + url + ":", err);
        })
      );
      return Promise.allSettled(promises);
    })
  );
});

self.addEventListener("activate", (event) => {
  self.clients.claim();
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      )
    )
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);

  if (shouldNeverCache(url)) {
    return;
  }

  if (event.request.mode === "navigate") {
    if (hasQueryOrHash(url)) {
      return;
    }
    event.respondWith(
      fetch(event.request)
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put("/avante.entregas/index.html", copy));
          }
          return response;
        })
        .catch(() =>
          caches.match("/avante.entregas/index.html")
        )
    );
    return;
  }

  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) {
        return cached;
      }
      return fetch(event.request);
    })
  );
});
