/* 의료분쟁 대응 및 교육앱 — 오프라인 캐시 */
var C="dispute-v11";
var PRE=["./","index.html","ck/checklist.js","ck/checklist.css","ck/modern.css","ck/guard.js","ck/guard.css","ck/voice.js","ck/fit.js","ck/ux.js","ck/ux.css","manifest.webmanifest","icon-192.png","icon-512.png","ck/hosp.js"];
self.addEventListener("install",function(e){e.waitUntil(caches.open(C).then(function(c){return Promise.all(PRE.map(function(u){return c.add(u).catch(function(){})}))}).then(function(){return self.skipWaiting()}))});
self.addEventListener("activate",function(e){e.waitUntil(caches.keys().then(function(k){return Promise.all(k.filter(function(n){return n!==C}).map(function(n){return caches.delete(n)}))}).then(function(){return self.clients.claim()}))});
self.addEventListener("fetch",function(e){var r=e.request;if(r.method!=="GET")return;var u=new URL(r.url);if(u.origin!==location.origin)return;
 var page=r.mode==="navigate"||/\/(index\.html)?$/.test(u.pathname);
 if(page){e.respondWith(fetch(r).then(function(res){var cp=res.clone();caches.open(C).then(function(c){c.put(r,cp)});return res}).catch(function(){return caches.match(r).then(function(m){return m||caches.match("index.html")})}));return}
 e.respondWith(caches.match(r).then(function(m){var net=fetch(r).then(function(res){if(res&&res.ok){var cp=res.clone();caches.open(C).then(function(c){c.put(r,cp)})}return res}).catch(function(){return m});return m||net}))});
