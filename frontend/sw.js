/* Monster Vault — Service Worker (PWA)
 * Strategia: network-first per pagina, asset e API di lettura (così gli
 * aggiornamenti arrivano subito quando sei online), cache come fallback offline.
 * Foto: cache-first (nomi uuid immutabili). Мутazioni API: solo rete.
 */
const VERSION = "monster-vault-v1";
const SHELL = [
  "/",
  "/manifest.webmanifest",
  "/assets/zxing.min.js",
  "/assets/favicon.svg",
  "/assets/favicon-32.png",
  "/assets/favicon-180.png",
  "/assets/icon-192.png",
  "/assets/icon-512.png",
  "/assets/icon-maskable-512.png"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(VERSION).then(cache => cache.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

async function networkFirst(request) {
  const cache = await caches.open(VERSION);
  try {
    const response = await fetch(request);
    if (response.ok) cache.put(request, response.clone());
    return response;
  } catch (err) {
    const cached = await cache.match(request);
    if (cached) return cached;
    // offline: solo le navigazioni "di pagina" tornano alla shell; le API devono
    // fallire esplicitamente, non devono restituire l'index (evita confusione in diagnosi)
    if (request.mode === "navigate" && !new URL(request.url).pathname.startsWith("/api/")) {
      const shell = await cache.match("/");
      if (shell) return shell;
    }
    throw err;
  }
}

self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET") return; // aggiunta/modifica/eliminazione: solo rete
  const url = new URL(request.url);
  if (url.origin !== location.origin) return;

  if (url.pathname.startsWith("/foto/")) {
    // foto immutabili: cache-first
    event.respondWith(
      caches.open(VERSION).then(async cache => {
        const cached = await cache.match(request);
        if (cached) return cached;
        const response = await fetch(request);
        if (response.ok) cache.put(request, response.clone());
        return response;
      })
    );
    return;
  }
  event.respondWith(networkFirst(request));
});
