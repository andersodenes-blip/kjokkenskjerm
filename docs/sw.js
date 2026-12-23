// Gjor at handlelista kan aapnes uten dekning i butikken.
self.addEventListener("install", function (e) { self.skipWaiting(); e.waitUntil(caches.open("v1").then(function (c) { return c.add("./"); })); });
self.addEventListener("activate", function (e) { e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch", function (e) {
  if (e.request.mode !== "navigate") return;
  e.respondWith(fetch(e.request).then(function (r) {
    if (r.ok) { var k = r.clone(); caches.open("v1").then(function (c) { c.put("./", k); }); }
    return r;
  }).catch(function () { return caches.match("./"); }));
});
