const PRE='restraint-cg-',C=PRE+'2.0.0',F=['./','manifest.webmanifest','icon-192.png','icon-512.png','icon-maskable.png','apple-touch-icon.png','vendor/qrcode.js','vendor/jsQR.js'];
addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.addAll(F.map(u=>new Request(u,{cache:'reload'})))).then(()=>skipWaiting())));
addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(n=>n.startsWith(PRE)&&n!==C).map(n=>caches.delete(n)))).then(()=>clients.claim())));
addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET'||!r.url.startsWith(registration.scope))return;
if(r.mode==='navigate'){const t=new AbortController(),id=setTimeout(()=>t.abort(),4000);e.respondWith(fetch(r.url,{signal:t.signal,cache:'no-cache'}).then(async p=>{clearTimeout(id);if(!p.ok)throw 0;const c=await caches.open(C);await c.put('./',p.clone());F.slice(1).forEach(u=>c.match(u).then(m=>m||c.add(u)).catch(()=>{}));return p}).catch(()=>caches.open(C).then(c=>c.match('./'))));return}
e.respondWith(caches.open(C).then(c=>c.match(r,{ignoreSearch:true})).then(m=>m||fetch(r)))});
addEventListener('notificationclick',e=>{e.notification.close();e.waitUntil(clients.matchAll({type:'window',includeUncontrolled:true}).then(l=>{const c=l.find(x=>x.url.startsWith(registration.scope));if(e.action==='snz'){c&&c.postMessage('snz');return}return c?c.focus():clients.openWindow('./')}))});
/* 서버가 보낸 알림: 내용 없이 시각만 알려 줌 */
addEventListener('push',e=>e.waitUntil(registration.showNotification('살펴볼 시각입니다 · 到观察时间了',{body:'보호대를 한 환자를 살펴보세요. 请观察患者。',tag:'due',renotify:true,requireInteraction:true,vibrate:[300,150,300,150,300],icon:'icon-192.png'})));
