// 원내 전화번호 검색(보기 전용) - 서비스 워커: 페이지는 최신 우선, 끊기면 저장본
const CACHE = 'phone-view-v23';
const CORE = ['./', './index.html', './data.enc', './manifest.webmanifest', './icon-192.png', './icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const req = e.request; if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (req.mode === 'navigate' || url.pathname.endsWith('/index.html')) {
    e.respondWith(fetch(req).then(r => { const cp = r.clone(); caches.open(CACHE).then(c => c.put('./index.html', cp)); return r; }).catch(() => caches.match('./index.html')));
    return;
  }
  if (url.pathname.endsWith('/data.enc')) {   // 자료 파일도 최신 우선, 끊기면 저장본
    e.respondWith(fetch(req, { cache: 'no-cache' }).then(r => { const cp = r.clone(); caches.open(CACHE).then(c => c.put('./data.enc', cp)); return r; }).catch(() => caches.match('./data.enc')));
    return;
  }
  e.respondWith(caches.match(req).then(hit => hit || fetch(req)));
});
