/* 지금당직 (Duty Now) 관리 앱 — 오프라인 캐시 (앱 화면·라이브러리만; 당직 데이터는 Firestore 자체 캐시) */
const C='oncall-v4';
const CORE=['./','./index.html','./style.css','./app01.js','./app02.js','./app03.js','./app04.js','./app05.js','./app06.js','./app07.js','./app08.js','./app09.js','./app10.js','./app11.js','./app12.js','./app13.js','./app14.js','./app15.js','./app16.js','./app17.js','./app18.js','./app19.js','./app20.js','./app21.js','./app22.js','./app23.js','./app24.js','./app25.js','./app26.js','./app27.js','./app28.js','./app29.js','./app30.js','./firebase-config.js','./qrcode.js','./manifest.webmanifest','./icons/icon192.png','./icons/icon512.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='GET')return;
  const lib=u.hostname==='www.gstatic.com'||u.hostname==='cdnjs.cloudflare.com';
  if(u.origin===location.origin){ // 화면: 인터넷 먼저, 끊기면 캐시
    e.respondWith(fetch(e.request).then(r=>{if(r.ok){const cp=r.clone();caches.open(C).then(c=>c.put(e.request,cp))}return r}).catch(()=>caches.match(e.request,{ignoreSearch:true}).then(r=>r||caches.match('./index.html'))))}
  else if(lib){e.respondWith(caches.match(e.request).then(r=>r||fetch(e.request).then(x=>{const cp=x.clone();caches.open(C).then(c=>c.put(e.request,cp));return x})))}});
self.addEventListener('notificationclick',e=>{e.notification.close();e.waitUntil(self.clients.matchAll({type:'window'}).then(cs=>{for(const c of cs)if('focus' in c)return c.focus();return self.clients.openWindow(e.notification.data?.url||'./')}))});
