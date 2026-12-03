// 근무 신청 미리 쓰기 — 한 번 연 뒤에는 인터넷 없이도 열리도록 이 폴더 파일만 보관
const C='duty-draft-v1';const F=['./','./index.html','./manifest.webmanifest','./icon-192.png','./icon-512.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(F)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('duty-draft-')&&x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET'||new URL(r.url).origin!==location.origin)return;
 e.respondWith(fetch(r).then(res=>{if(res.ok){const cp=res.clone();caches.open(C).then(c=>c.put(r.url.split('#')[0].replace(/\?.*$/,''),cp))}return res}).catch(()=>caches.match(r.url.split('#')[0].replace(/\?.*$/,''),{ignoreSearch:true}).then(m=>m||caches.match('./index.html'))))});
