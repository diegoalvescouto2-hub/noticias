// Busca sempre na internet; sem conexão, usa a última cópia guardada
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  const chave = url.origin + url.pathname;
  e.respondWith(fetch(e.request).then(r => {
    if (r.ok) { const copia = r.clone(); e.waitUntil(caches.open("noticias-v1").then(c => c.put(chave, copia))); }
    return r;
  }).catch(async () => (await caches.match(chave)) || Response.error()));
});
