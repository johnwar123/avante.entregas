const CACHE_NAME = "avante-entregas-v1";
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

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_URLS))
  );
});

self.addEventListener("activate", (event) => {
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
