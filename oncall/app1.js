'use strict';
const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const LS={get:k=>{try{return localStorage.getItem('ocv_'+k)}catch{return null}},set:(k,v)=>{try{v==null?localStorage.removeItem('ocv_'+k):localStorage.setItem('ocv_'+k,v)}catch{}}};
const pad=n=>String(n).padStart(2,'0'),ymd=d=>d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate());
const pd=s=>new Date(+s.slice(0,4),+s.slice(5,7)-1,+s.slice(8,10));const addD=(s,n)=>{const d=pd(s);d.setDate(d.getDate()+n);return ymd(d)};
const T=s=>{const[a,b]=s.split('T');const d=pd(a);const[h,m]=b.split(':');d.setHours(+h,+m,0,0);return d};
const WD='일월화수목금토';const fmtD=s=>(+s.slice(5,7))+'/'+(+s.slice(8,10))+'('+WD[pd(s).getDay()]+')';const hhmm=s=>s.slice(11,16);
const QP=new URLSearchParams(location.search);const NOWQ=QP.get('t');const NOW=()=>NOWQ?T(NOWQ):new Date();
let D=null,PRIV=null,V=(['now','tl','days','table','search'].includes(QP.get('v'))?QP.get('v'):LS.get('view2'))||'tl',RANGE=LS.get('range')||'day',TM=null,Q='';
const B64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
async function dec(pack,pw){const base=await crypto.subtle.importKey('raw',new TextEncoder().encode(pw),'PBKDF2',false,['deriveKey']);const key=await crypto.subtle.deriveKey({name:'PBKDF2',salt:B64(pack.salt),iterations:pack.iter||250000,hash:'SHA-256'},base,{name:'AES-GCM',length:256},false,['decrypt']);
  return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:B64(pack.iv)},key,B64(pack.ct))))}
let RAW=null;
async function openSealed(pack,pw){for(const w of pack.wraps){try{const base=await crypto.subtle.importKey('raw',new TextEncoder().encode(pw),'PBKDF2',false,['deriveKey']);const wk=await crypto.subtle.deriveKey({name:'PBKDF2',salt:B64(w.salt),iterations:w.iter||250000,hash:'SHA-256'},base,{name:'AES-GCM',length:256},false,['decrypt']);
    const K=await crypto.subtle.decrypt({name:'AES-GCM',iv:B64(w.iv)},wk,B64(w.ct));const ck=await crypto.subtle.importKey('raw',K,'AES-GCM',false,['decrypt']);return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:B64(pack.iv)},ck,B64(pack.ct))))}catch{}}return null}
async function unlock(pw){if(!pw)return false;if(RAW?.sealed){const inner=await openSealed(RAW.sealed,pw);if(!inner)return false;const first=!D;D=inner;D.priv={};PRIV=inner.tel||{p:{},m:{}};if(first)initWard();return true}
  if(!D||!D.priv)return false;
  if(D.priv.wraps){for(const w of D.priv.wraps){try{const base=await crypto.subtle.importKey('raw',new TextEncoder().encode(pw),'PBKDF2',false,['deriveKey']);const wk=await crypto.subtle.deriveKey({name:'PBKDF2',salt:B64(w.salt),iterations:w.iter||250000,hash:'SHA-256'},base,{name:'AES-GCM',length:256},false,['decrypt']);
      const K=await crypto.subtle.decrypt({name:'AES-GCM',iv:B64(w.iv)},wk,B64(w.ct));const ck=await crypto.subtle.importKey('raw',K,'AES-GCM',false,['decrypt']);
      PRIV=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:B64(D.priv.iv)},ck,B64(D.priv.ct))));return true}catch{}}return false}
  try{await dec(D.check,pw);PRIV=await dec(D.priv,pw);return true}catch{return false}}
/* 보안 QR: 주소 # 뒤 열쇠를 이 기기에 저장하고 주소창에서는 지움 (# 뒤는 서버로 가지 않음) */
(()=>{const m=location.hash.match(/[#&]k=([^&]+)/);if(m){LS.set('pw',decodeURIComponent(m[1]));history.replaceState(null,'',location.pathname+location.search)}})();
let LAST=0,OFF=false;async function load(){try{const r=await fetch('data.json?'+Date.now(),{cache:'no-store'});if(!r.ok)throw 0;const d=await r.json();LAST=Date.now();OFF=false;if(RAW&&D&&RAW.made===d.made&&RAW.sealed){render();return}RAW=d;
    if(d.sealed){const pw=LS.get('pw');if(!pw||!(await unlock(pw))){if(pw)LS.set('pw',null);D=null;PRIV=null;lockScreen(pw?'이 기기의 열쇠가 바뀐 자료와 맞지 않습니다. 새로 붙인 보안 QR을 찍어 주세요.':'');return}render();return}
    const first=!D;D=d;const pw=LS.get('pw');if(pw&&!(await unlock(pw))){LS.set('pw',null);PRIV=null}
    if(first)initWard();render()}catch(e){OFF=true;if(D){render();return}if(!D)$('#main').innerHTML='<div class="card"><p class="err">당직표를 불러오지 못했습니다.</p><p class="hint">인터넷 연결을 확인하고 다시 여세요.</p><button class="pri" onclick="location.reload()">다시 불러오기</button></div>'}}
const slotOf=id=>D.slots.find(s=>s.id===id);
const monthOf=s=>D.months[s.slice(0,7)];
function cellsOn(date){return(monthOf(date)?.cells||[]).filter(c=>c[0]===date)}
let ALL=false;
let MDED=false,MDTMP=null;const mdKey=n=>'md:'+n;function mdMine(n){try{const v=JSON.parse(LS.get(mdKey(n))||'null');return Array.isArray(v)?v:null}catch{return null}}
function mainDefault(w){const q=QP.get('d');if(q&&QP.get('w')===w.name)return q.split(',').map(x=>x.trim()).filter(Boolean);return w.main||[]}
const myDeps=()=>{try{const v=JSON.parse(LS.get('mydepts')||'null');return Array.isArray(v)?v:null}catch{return null}};
function mainDepts(){const dv=myDeps();if(dv)return dv;const w=D.wards.find(x=>x.name===$('#ward').value);if(!w)return[];const my=mdMine(w.name);if(my)return my;const q=QP.get('d');if(q&&QP.get('w')===w.name)return q.split(',').map(x=>x.trim()).filter(Boolean);return w.main||[]}
function wardSlots(){const w=D.wards.find(x=>x.name===$('#ward').value);let ids=w?w.slots:D.slots.map(s=>s.id);const set=new Set(ids);for(const s of D.slots)if(s.turn&&set.has(s.parent))set.add(s.id);
  const M=mainDepts(),rank=s=>{const i=M.indexOf(s.dept);return i<0?99:i};if(w)for(const s of D.slots)if(M.includes(s.dept)||(ALL&&M.length&&!s.turn))set.add(s.id);
  let L=D.slots.filter(s=>set.has(s.id));if(M.length&&!ALL)L=L.filter(s=>M.includes(s.dept)||s.dept==='인턴');
  return L.sort((a,b)=>rank(a)-rank(b)||(a.dept==='인턴'?1:0)-(b.dept==='인턴'?1:0)||(a.prof?1:0)-(b.prof?1:0))}
function mainBar(){const w=D.wards.find(x=>x.name===$('#ward').value);const M=mainDepts();if(MDED)return mdEditHtml(w);if(!M.length)return '<div class="card setdev"><b>이 기기에서 볼 진료과를 고르세요</b><p class="hint" style="margin:4px 0 10px">고른 과의 당직과 인턴만 보입니다. 이 기기에만 저장되고, 언제든 「⋯ 진료과」에서 바꿀 수 있습니다.</p><button class="pri" data-mded>진료과 고르기</button></div>';const mine=!!myDeps()||!!(w&&mdMine(w.name));return '<div class="mbar"><div class="mtx">'+(mine?'<span class="mdmine">이 기기 설정</span>':'')+(w?.note?'<span class="wnote">'+esc(w.note)+'</span>':'')+''+M.map(d=>'<b class="nw">'+esc(d)+'</b>').join('<span>·</span>')+'<span class="nw">+ 인턴</span></div><details class="mmore"><summary aria-label="진료과 설정 열기">⋯ 진료과</summary><div class="mbtns"><button class="sm" data-mded>✏️ 진료과 바꾸기</button><button class="sm" id="findBtn">🔎 과로 찾기</button><button class="sm" data-all aria-pressed="'+ALL+'">'+(ALL?'주 진료과만':'모든 과')+'</button><a class="sm btnlike" href="?mode=quick'+($('#ward').value?'&w='+encodeURIComponent($('#ward').value):'')+'">📌 간단 화면</a></div></details></div>'}
function mdEditHtml(w){const T=MDTMP||mainDepts();const def=w?mainDefault(w):[];const all=[...new Set([...D.slots.filter(s=>!s.turn&&s.dept&&s.dept!=='인턴'&&!s.prof).map(s=>s.dept),...D.wards.flatMap(x=>x.main||[]),...def,...T])].filter(d=>d&&d!=='기타').sort((a,b)=>a.localeCompare(b,'ko'));
  return '<div class="card mded"><div class="myrow"><b>✏️ 이 기기에서 볼 진료과</b><span class="hint">이 기기에만 저장됩니다</span></div><p class="hint" style="margin:4px 0 8px">눌러서 켜고 끕니다. 켠 순서대로 위에 나옵니다.'+(def.length?' '+esc(w.name)+' 기본값: '+esc(def.join(' · ')):'')+'</p><div class="fchips">'+
   all.map(d=>{const i=T.indexOf(d);return '<button data-mdt="'+esc(d)+'" aria-pressed="'+(i>=0)+'">'+(i>=0?'<span class="mdno">'+(i+1)+'</span>':'')+esc(d)+'</button>'}).join('')+'</div><div class="row mdbtns"><button class="pri" data-mdsave>이대로 저장</button>'+(def.length?'<button data-mdreset>병동 기본값으로</button>':'')+'<button data-mdx>취소</button></div></div>'}
function mainBar_(){const M=mainDepts();if(!M.length)return '';const w=D.wards.find(x=>x.name===$('#ward').value);return '<div class="chips"><span class="hint" style="align-self:center">'+(w?.note?'<span class="wnote">'+esc(w.note)+'</span> ':'')+'<b style="color:var(--ink)">'+esc(M.join(' · '))+'</b> + 인턴</span><button data-all aria-pressed="'+ALL+'">'+(ALL?'주 진료과만 보기':'모든 과 보기')+'</button></div>'}
function initWard(){const sel=$('#ward');const ws=D.wards.map(w=>w.name);sel.innerHTML='<option value="">전체 병동</option>'+D.wards.map(w=>'<option value="'+esc(w.name)+'">'+esc(w.name+(w.label?' · '+w.label:''))+'</option>').join('');
  const q=QP.get('w');const v=q&&ws.includes(q)?q:LS.get('ward');if(v&&ws.includes(v))sel.value=v}
function who(c){if(!c)return null;if(c[2]){const p=D.people[c[2]]||{};const tel=PRIV?.p?.[c[2]]||'';return{name:p.n||'?',meta:[p.dp==='인턴'?('인턴'+(p.r?' · '+p.r:'')):p.dp,p.y&&/^\d+$/.test(p.y)&&p.dp!=='인턴'?p.y+'년차':''].filter(Boolean).join(' · '),tel}}
  return{name:c[3]||'—',meta:'',tel:PRIV?.m?.[c[0]+'|'+c[1]]||''}}
const noTel=()=>!!PRIV&&typeof PRIV==='object'&&!Object.keys(PRIV.p||{}).length&&!Object.keys(PRIV.m||{}).length;
function telBtn(w){if(!w)return '';if(!D.priv)return '';if(!PRIV)return '<button class="tel off" data-lock>번호 보기 🔒</button>';if(!w.tel)return noTel()?'':'<span class="tel off">번호 없음</span>';const t=String(w.tel).split(/[,\s]+/)[0];return '<a class="tel" href="tel:'+esc(t.replace(/[^\d+]/g,''))+'">📞 '+esc(t)+'</a>'}
function curFor(sid,now){for(const d of [ymd(now),addD(ymd(now),-1)]){const c=cellsOn(d).find(c=>c[1]===sid&&T(c[4])<=now&&now<T(c[5]));if(c)return c}return null}
function nextFor(sid,now){const L=[ymd(now),addD(ymd(now),1)].flatMap(cellsOn).filter(c=>c[1]===sid&&T(c[4])>now).sort((a,b)=>a[4]<b[4]?-1:1);return L[0]||null}
function gapsNow(now){const out=[];for(const m of Object.values(D.months))for(const g of m.gaps||[])if(T(g.s)<=now&&now<T(g.e))out.push(g);return out}
function routesNow(now,ids){const out=[];for(const d of [ymd(now),addD(ymd(now),-1)])for(const r of monthOf(d)?.routes||[]){if(!r[0].startsWith(d))continue;if(T(r[0])<=now&&now<T(r[1])&&(!r[6]||!$('#ward').value||ids.has(r[6])))out.push(r)}return out}
function callBtn(w){if(!w||!D.priv||!PRIV)return '';if(!w.tel)return noTel()?'':'<span class="call off">번호 없음</span>';const t=String(w.tel).split(/[,\s]+/)[0];return '<a class="call" href="tel:'+esc(t.replace(/[^\d+]/g,''))+'" aria-label="'+esc(w.name+' '+t+' 전화 걸기')+'">📞 전화<small>'+esc(t)+'</small></a>'}
const untilTxt=c=>'~'+(c[5].slice(0,10)!==ymd(NOW())?'내일 ':'')+hhmm(c[5])+'까지';
function rowHtml(s,now,H,night){const c=curFor(s.id,now),w=who(c),nx=nextFor(s.id,now);if(!c&&s.turn)return '';
  const label=s.dept==='인턴'?s.name.replace(/^인턴\s*/,''):s.name;const xl=s.dept!=='인턴'&&deptExt(s.dept)&&!WALL?' '+extLink('의국',deptExt(s.dept)):'';
  if(!w)return '<div class="r1 rest"><div class="w1"><div class="g">'+esc(label)+'</div><div class="n">'+(night?'배정된 당직 없음':'정규 근무 시간')+'</div><div class="m">'+(night?'당직표를 확인하거나 수련교육부에 문의':'과 담당 의사에게 연락')+(nx?' · 다음 당직 '+esc(who(nx).name)+' '+esc(hhmm(nx[4]))+'부터':'')+'</div></div></div>';
  const soon=nx&&(T(c[5])-now)/6e4<=H&&nx[2]!==c[2]?'<div class="next">곧 교대 → '+esc(who(nx).name)+' ('+esc(hhmm(nx[4]))+'부터)</div>':'';
  return '<div class="r1"><div class="w1"><div class="g">'+esc(label)+xl+'</div><div class="n">'+esc(w.name)+'</div><div class="m">'+[w.meta.replace(/^인턴 · /,'').split(' · ').filter(x=>x!==s.dept).join(' · '),untilTxt(c)].filter(Boolean).map(x=>'<span>'+esc(x)+'</span>').join(' · ')+'</div>'+soon+'</div><div class="cbox">'+callBtn(w)+actBtns(w,s)+'</div></div>'+(OPEN_ESC===s.id?escHtml(s,now):'')}
function skillsHtml(now){const K=D.skills,nm=sid=>{const c=curFor(sid,now),w=who(c);return w?w.name:''};
  const live=[['병동A','t-md-a'],['병동B','int-md'],['ICU','t-md-icu']].map(([l,id])=>{const n=slotOf(id)?nm(id):'';return n?'<span class="sk-now"><span class="hint">'+l+' 인턴</span> <b>'+esc(n)+'</b></span>':''}).join('');
  return '<details class="card skbox"><summary><b>🩺 술기 담당 · Back-up</b> <span class="hint">'+esc(K.title||'')+'</span></summary>'+(live?'<div class="sk-live">지금 '+live+'</div>':'')+
   '<div class="sk-list">'+K.rows.map(r=>'<div class="sk"><b class="sk-n">'+esc(r[0])+'</b><div class="sk-r"><span class="sk-l">담당</span><span>'+esc(r[1])+'</span></div><div class="sk-r"><span class="sk-l">Back-up</span><span>'+esc(r[2])+'</span></div></div>').join('')+'</div>'+
   (K.notes&&K.notes.length?'<ul class="sk-notes">'+K.notes.map(n=>'<li>'+esc(n)+'</li>').join('')+'</ul>':'')+'</details>'}
/* ===== A안: 지금 우리 병동에 연락할 사람 ===== */
const PLAIN=[[/\bMD\b/g,'내과'],[/\bGS\b/g,'외과'],[/\bPD\b/g,'소아청소년과'],[/\bGY\b/g,'산부인과'],[/\bOS\b/g,'정형외과'],[/\bNS\b/g,'신경외과'],[/\bER\b/g,'응급실'],[/\bOR\b/g,'수술실']];
const plain=t=>PLAIN.reduce((x,[a,b])=>x.replace(a,b),String(t||''));
function wardIn(label,ward){label=String(label||'');if(!ward)return false;if(ward==='중환자실')return /ICU|중환자/.test(label);if(ward==='응급실')return /\bER\b|응급/.test(label);
  const m=/^([가-힣])(\d{2})$/.exec(ward);if(!m)return label.includes(ward);const re=/([가-힣])(\d{2})(?:\s*~\s*([가-힣])?(\d{2}))?/g;let x;
  while((x=re.exec(label))){if(x[1]!==m[1])continue;const a=+x[2],b=x[4]?+x[4]:a;if((!x[3]||x[3]===m[1])&&+m[2]>=Math.min(a,b)&&+m[2]<=Math.max(a,b))return true}return false}
function wardIn2(label,ward){const m=/^([가-힣])(\d{2})$/.exec(ward);if(m&&new RegExp(m[1]+'병동').test(label))return true;return wardIn(label,ward)}
function rCat(label,ward){const L=String(label||''),isER=/\bER\b|응급/.test(L),isICU=/ICU|중환자/.test(L);
  if(ward==='응급실')return isER?(isICU?{k:'proc',lab:'복수천자'}:{k:'er',lab:'응급실 인턴'}):null;
  if(isICU)return ward==='중환자실'?(/복수천자/.test(L)?{k:'proc',lab:'복수천자'}:{k:'icu',lab:'중환자실 내과 환자'}):null;
  if(isER)return null;
  if(/MD\s*\/\s*GS\s*외/.test(L))return /병동/.test(L)?{k:'etc',lab:'그 외 과 환자'}:null;
  if(/수술/.test(L))return null;
  if(/\bMD\b/.test(L)){if(/[가-힣]\d{2}|[가-힣]병동/.test(L)&&!wardIn2(L,ward))return null;return ward==='중환자실'?{k:'icu',lab:'중환자실 내과 환자'}:{k:'md',lab:'내과 환자'}}
  if(/\bGS\b/.test(L))return{k:'gs',lab:'외과 환자'};return null}
const CATS=['er','icu','md','gs','etc','proc'];
function catNow(t,ward,k){const out=[];for(const d of [ymd(t),addD(ymd(t),-1)])for(const r of monthOf(d)?.routes||[]){if(!r[0].startsWith(d))continue;if(T(r[0])<=t&&t<T(r[1])){const c=rCat(r[2],ward);if(c&&c.k===k){const sid=r[3].find(id=>curFor(id,t));if(sid){const cc=curFor(sid,t);out.push({r,c,w:who(cc),lab:c.lab,pid:cc[2],sid})}}}}return out}
/* 근무 상태 칩: 지금 그 사람에게 연락해도 괜찮을지 */
function statusChips(pid,sid,endT,now,ward){if(!pid)return '';const out=[];const mins=Math.round((endT-now)/6e4),H=D.hand||30;
  if(mins>0&&mins<=H)out.push('<span class="stc warn">⏱ 교대 '+mins+'분 전</span>');
  const mine=[ymd(now),addD(ymd(now),-1)].flatMap(cellsOn).filter(c=>c[2]===pid&&T(c[4])<=now&&now<T(c[5])&&c[1]!==sid);
  if(mine.some(c=>{const s=slotOf(c[1]);return /수술실|^int-or/.test((s?.name||'')+' '+c[1])||String(s?.code||'')==='반'}))out.push('<span class="stc or">🩺 수술실 업무도 맡는 중</span>');
  let n=0;for(const d of [ymd(now),addD(ymd(now),-1)])for(const r of monthOf(d)?.routes||[]){if(!r[0].startsWith(d)||!(T(r[0])<=now&&now<T(r[1])))continue;const s2=r[3].find(id=>curFor(id,now));if(s2&&curFor(s2,now)[2]===pid)n++}
  if(n>=2)out.push('<span class="stc busy">📞 다른 콜도 '+(n-1)+'곳 함께</span>');
  return out.length?'<div class="stcs">'+out.join('')+'</div>':''}
function tTxt(iso){return (iso.slice(0,10)!==ymd(NOW())?'내일 ':'')+hhmm(iso)}
const isoOf=t=>ymd(t)+'T'+pad(t.getHours())+':'+pad(t.getMinutes());
function heroHtml(now,res){const ward=$('#ward').value;if(!ward||ALL)return '';let h='',rw='';
  for(const k of CATS){const cur=catNow(now,ward,k);if(!cur.length)continue;const names=[...new Set(cur.map(x=>x.w.name))];const first=cur[0];
    let end=new Date(Math.min(...cur.map(x=>+T(x.r[1])))),nxt=null;
    for(let hop=0;hop<4;hop++){const nn=catNow(new Date(end.getTime()+60000),ward,k);if(!nn.length)break;const nm=[...new Set(nn.map(x=>x.w.name))];if(nm.join()===names.join()){end=new Date(Math.min(...nn.map(x=>+T(x.r[1]))));continue}nxt={names:nm,at:end};break}
    rw+='<div class="hrow"><div class="hk">'+esc(first.lab)+'</div><div class="hname">'+(names.length>1?cur.filter((x,i,A)=>A.findIndex(y=>y.w.name===x.w.name)===i).map(x=>esc(x.w.name)+' <small>'+esc(plain(x.r[2]).replace(/\s*내과\s*/,' ').trim())+'</small>').join('<br>'):esc(names[0]))+'</div><div class="hmeta">'+esc(tTxt(isoOf(end)))+'까지'+(nxt?' → <b>'+nxt.names.map(esc).join(' · ')+'</b>':'')+'</div>'+(names.length===1?statusChips(first.pid,first.sid,+end,now,ward):'')+cur.map(x=>callBtn(x.w)).filter((v,i,a)=>v&&a.indexOf(v)===i).join('')+'</div>'}
  if(rw&&ward!=='응급실'&&ward!=='중환자실'&&!catNow(now,ward,'etc').length){let nx=null;for(let m=30;m<=16*60&&!nx;m+=30){const t2=new Date(now.getTime()+m*60000),c2=catNow(t2,ward,'etc');if(c2.length){const st=new Date(Math.max(...c2.map(x=>+T(x.r[0]))));nx={at:st,name:c2[0].w.name}}}
    rw+='<div class="hrow"><div class="hk">그 외 과 환자</div><div class="hname off">각 과 담당 의사</div><div class="hmeta">'+(nx?esc(tTxt(isoOf(nx.at)))+'부터 → <b>'+esc(nx.name)+'</b>':'')+'</div></div>'}
  if(rw)h+='<div class="hlab">지금 우리 병동 인턴</div>'+rw;
  const M=mainDepts(),rows=res.filter(s=>M.includes(s.dept)).sort((a,b)=>M.indexOf(a.dept)-M.indexOf(b.dept));
  if(rows.length){h+=(h?'<div class="hsep"></div>':'')+'<div class="hlab">우리 병동 진료과 당직</div><table class="htab"><tbody>'+rows.map(s=>{const c=curFor(s.id,now),w=who(c),nx=nextFor(s.id,now),lab=s.name.replace(/\s*당직$/,'');
      return '<tr><th scope="row">'+esc(lab)+'</th>'+(w?'<td class="hn">'+esc(w.name)+'</td><td class="ht">'+esc(tTxt(c[5]))+'까지'+(callBtn(w)?' '+callBtn(w):'')+'</td>':'<td class="hn off">낮에는 과 담당의</td><td class="ht">'+(nx?esc(tTxt(nx[4]))+'부터 '+esc(who(nx).name):'')+'</td>')+'</tr>'}).join('')+'</tbody></table>'}
  return h?'<section class="card hero" aria-label="지금 연락할 사람">'+h+'</section>':''}
const QUICK=QP.get('mode')==='quick';if(QUICK)document.documentElement.classList.add('quick');
function renderNow(){const now=NOW(),sl=wardSlots(),ids=new Set(sl.map(s=>s.id)),H=D.hand||30;const wo=D.wards.find(x=>x.name===$('#ward').value);let h=(WALL?'<div class="wallbar"><b>'+esc(($('#ward').value||'전체 병동')+(wo?.label?' · '+wo.label:''))+'</b><span class="wclock">'+pad(now.getHours())+':'+pad(now.getMinutes())+'</span><button class="sm" id="wallBtn">벽걸이 끄기</button></div>':'')+findPanel(now)+mainBar();
  const res=sl.filter(s=>s.dept!=='인턴'&&!s.prof),int=sl.filter(s=>s.dept==='인턴'),prof=sl.filter(s=>s.prof);
  const anyOn=res.some(s=>curFor(s.id,now));const hol=!!D.hol[ymd(now)]||[0,6].includes(now.getDay());
  h=(typeof swIncomingHtml==='function'?swIncomingHtml():'')+myCard()+h;h+='<div class="nowline"><b>'+esc(fmtD(ymd(now)))+' '+pad(now.getHours())+':'+pad(now.getMinutes())+'</b><span>'+(()=>{const hm=now.getHours()*60+now.getMinutes(),night=hm>=18*60||hm<7*60;if(res.length&&!int.length)return anyOn?(hol?'휴일 당직 시간':'야간 당직 시간'):'평일 정규 근무 시간';return hol?(night?'토·휴일 야간':'토·휴일 당직 시간'):(night?'평일 야간 당직 시간':'평일 정규 근무 시간 (07~18)')})()+'</span></div>'+(OFF?'<div class="banner">인터넷 연결이 끊겨 마지막으로 받은 당직표로 보여 줍니다.</div>':'')+'<p class="live"><span class="dot"></span>켜 두면 교대 시각에 맞춰 자동으로 바뀝니다 · '+(LAST?new Date(LAST).toTimeString().slice(0,5)+' 확인':'')+'</p>';
  for(const g of gapsNow(now))if(g.all!==false)h+='<div class="banner">지금 인턴 공백 · '+esc(g.line)+'</div>';
  if(D.priv&&!PRIV)h+='<div class="lockinfo"><span>🔒 <b>전화 버튼</b>은 간호스테이션의 <b>보안 QR</b>을 한 번 찍으면 나옵니다.</span><button data-lock>📷 QR 찍기</button></div>';
  const sec=(title,list,cls)=>{const rows=list.map(s=>rowHtml(s,now,H,anyOn)).join('');return rows?'<section class="card list '+(cls||'')+'"><h2>'+title+'</h2>'+rows+'</section>':''};
  const HERO=heroHtml(now,res);h+=HERO;if(WALL&&$('#ward').value){const b=new Date(now);if(now.getHours()<7)b.setDate(b.getDate()-1);b.setHours(7,0,0,0);h+=tlHtml({range:[b.getTime(),b.getTime()+864e5],compact:true})}const ST=h.length;
  h+=sec('레지던트 당직',res)+sec('인턴 당직',int)+sec('교수 당직 <span class="hint">필요할 때</span>',prof,'prof');
  const R=routesNow(now,ids);if(R.length)h+='<details class="card rtbox" open><summary><b>지금 콜 받는 인턴 (구역·시간대별)</b> <span class="hint">'+R.length+'건</span></summary>'+R.map(r=>'<div class="route"><div><b>'+esc(r[2])+'</b><div class="hint">'+esc(hhmm(r[0]))+'~'+esc(hhmm(r[1]))+(r[5]?' · '+esc(r[5]):'')+'</div></div><div class="who">'+(L=>L.length?L:r[3].slice(0,1))(r[3].filter(sid=>curFor(sid,now))).map((sid,i,A)=>{const c=curFor(sid,now),w=who(c),s=slotOf(sid);return '<div class="wr"><span><span class="hint">'+(A.length>1?(i+1)+'순위 ':'')+esc((s?.name||sid).replace(/^인턴 /,''))+'</span><br><b>'+esc(w?w.name:'근무 아님')+'</b></span>'+(w?callBtn(w):'')+'</div>'}).join('')+(r[4]?'<div class="wr"><b>'+esc(r[4])+'</b></div>':'')+'</div></div>').join('')+'</details>';
  if(D.skills&&D.skills.rows&&!WALL)h+=skillsHtml(now);
  if(HERO&&h.length>ST){const rest=h.slice(ST);h=h.slice(0,ST)+'<details class="card morebox"'+(LS.get('moreOpen')==='1'?' open':'')+'><summary>다른 과 · 인턴 전체 · 술기 담당 보기</summary>'+rest.replace(/<details class="card rtbox" open>/,'<details class="card rtbox">')+'</details>'}
  if(!Object.keys(D.months||{}).length)h+='<div class="card hint">아직 올라간 당직표가 없습니다. 수련교육부가 당직표를 올리면 여기에 나옵니다.</div>';else if(!res.length&&!int.length&&!prof.length)h+='<div class="card hint">이 병동에 연결된 당직이 없습니다.</div>';if(!ME())h+='<p class="mereg"><button class="linkish" data-mepick>전공의·인턴이신가요? 내 이름을 등록하면 내 당직과 바뀐 내용을 맨 위에 보여 드립니다</button></p>';$('#main').innerHTML=h}
/* ===== 실시간 타임라인 (당직 그룹별) ===== */
let TLR=LS.get('tlr')||'day',TLD=0,TLI='';
function tlRange(now){const H=3600e3;if(TLR==='12h')return[now.getTime()-H,now.getTime()+11*H];if(TLR==='24h')return[now.getTime()-2*H,now.getTime()+22*H];
  const b=new Date(now);if(now.getHours()<7)b.setDate(b.getDate()-1);b.setHours(7,0,0,0);b.setDate(b.getDate()+TLD);const t0=b.getTime();return[t0,t0+(TLR==='3d'?72:24)*H]}
function tlGroup(s){return s.prof?'교수':s.dept==='인턴'?'인턴':'전공의 · '+(s.dept||'기타')}
function tlHtml(opt={}){const now=NOW(),[t0,t1]=opt.range||tlRange(now),span=t1-t0,sl=opt.slots||wardSlots();const d0=ymd(new Date(t0-864e5)),d1=ymd(new Date(t1));const inR=+now>=t0&&+now<=t1;
  const cells=[];for(let d=d0;d<=d1;d=addD(d,1))cells.push(...cellsOn(d));const pct=t=>Math.max(0,Math.min(100,(t-t0)/span*100));
  const fin=c=>hhmm(c[5]);let lastG=null;
  const rows=sl.map(s=>{const bars=cells.filter(c=>c[1]===s.id&&+T(c[5])>t0&&+T(c[4])<t1).sort((a,b)=>a[4]<b[4]?-1:1);if(!bars.length)return '';const ty=slTy(s);
    const g=tlGroup(s);const gh=g!==lastG?'<div class="tlg">'+esc(g)+'</div>':'';lastG=g;
    const cur=inR?bars.find(c=>+T(c[4])<=+now&&+now<+T(c[5])):null,cw=cur?who(cur):null;const sn=plain(s.name.replace(/^인턴\s*/,''));
    const lab=opt.compact?esc(sn):(cw?'<b class="tln">'+esc(cw.name)+'</b><small>'+esc(sn)+'</small>':'<span class="tln off">'+(inR?'지금 없음':'')+'</span><small>'+esc(sn)+'</small>');
    return gh+'<div class="tlr'+(cur?' cur':'')+'"><div class="tll" title="'+esc(s.name)+'">'+lab+'</div><div class="tlt">'+bars.map(c=>{const a=pct(+T(c[4])),b=pct(+T(c[5])),w=who(c),nm=w?w.name:(c[3]||'—'),on=+T(c[4])<=+now&&+now<+T(c[5]),past=+T(c[5])<=+now;
      return '<button type="button" data-k="'+esc(c[0]+'|'+c[1])+'" class="tlb ty-'+ty+(on?' on':'')+(past?' past':'')+'" style="left:'+a.toFixed(2)+'%;width:'+Math.max(.6,b-a).toFixed(2)+'%" data-tli="'+esc(nm+' · '+s.name+' · '+fmtD(c[0])+' '+hhmm(c[4])+'~'+(c[5].slice(0,10)!==c[4].slice(0,10)?'익일 ':'')+hhmm(c[5]))+'" aria-label="'+esc(nm+' '+hhmm(c[4])+'부터 '+hhmm(c[5])+'까지')+'"><span>'+esc(nm)+(b-a>22?'<em>~'+esc(fin(c))+'</em>':'')+'</span></button>'}).join('')+'</div></div>'}).join('');
  const stepH=span<=13*3600e3?2:span<=25*3600e3?3:12,ticks=[],grid=[];const f=new Date(t0);f.setMinutes(0,0,0);if(f.getTime()<t0)f.setHours(f.getHours()+1);const h0=f.getHours();
  for(let t=f.getTime();t<t1-1800e3;t+=3600e3){const x=new Date(t);if((x.getHours()-h0+24)%stepH)continue;const lab=stepH===12?(x.getMonth()+1)+'/'+x.getDate()+' '+pad(x.getHours()):(x.getHours()===0?'<b>00</b>':pad(x.getHours()));ticks.push('<span style="left:'+pct(t).toFixed(2)+'%">'+lab+'</span>');grid.push('<i class="tlgl'+(x.getHours()===0?' mid':'')+'" style="left:'+pct(t).toFixed(2)+'%"></i>')}
  /* 밤 시간(18~07) 바탕색 */
  const sh=[];{const z=new Date(t0);z.setHours(0,0,0,0);z.setDate(z.getDate()-1);for(let k=0;k<6;k++){const a=new Date(z);a.setDate(a.getDate()+k);a.setHours(18,0,0,0);const b=new Date(a);b.setDate(b.getDate()+1);b.setHours(7,0,0,0);if(+b<=t0||+a>=t1)continue;const x=pct(+a),y=pct(+b);sh.push('<i class="tlnt" style="left:'+x.toFixed(2)+'%;width:'+(y-x).toFixed(2)+'%"></i>')}}
  const nowL=inR?'<div class="tlnow" style="left:'+pct(+now).toFixed(2)+'%"><i>'+pad(now.getHours())+':'+pad(now.getMinutes())+'</i></div>':'';
  if(!rows)return '<div class="card hint">이 시간대에 보여 줄 당직이 없습니다.</div>';
  return '<section class="card tl'+(opt.compact?' tlc':'')+'"><div class="tlr tlh"><div class="tll"></div><div class="tlt tlax">'+ticks.join('')+'</div></div><div class="tlbody"><div class="tlr tlbg" aria-hidden="true"><div class="tll"></div><div class="tlt">'+sh.join('')+grid.join('')+'</div></div>'+rows+'<div class="tlr tlov" aria-hidden="true"><div class="tll"></div><div class="tlt">'+nowL+'</div></div></div>'+(opt.compact?'':'<p class="tllg"><span><i class="tlnt"></i>밤 18~07시</span><span><i class="lgon"></i>지금 당직</span><span><i class="lgpast"></i>지난 당직</span></p><p class="tlinfo" role="status">'+(TLI?esc(TLI):'막대를 누르면 이름과 시간이 나옵니다.')+'</p>')+'</section>'}
/* 타임라인 맨 위: 지금 우리 병동 인턴 한 줄 요약 */
function tlNowStrip(now){const ward=$('#ward').value;if(!ward||ALL||TLD)return '';const L=[];for(const k of CATS){const cur=catNow(now,ward,k);if(!cur.length)continue;const names=[...new Set(cur.map(x=>x.w.name))];const end=new Date(Math.min(...cur.map(x=>+T(x.r[1]))));L.push('<div class="tns"><small>'+esc(cur[0].lab)+'</small><b>'+esc(names.join(' · '))+'</b><span>'+pad(end.getHours())+':'+pad(end.getMinutes())+'까지</span></div>')}
  return L.length?'<section class="card tnstrip" aria-label="지금 우리 병동 인턴"><h2>지금 우리 병동 인턴</h2><div class="tnsg">'+L.join('')+'</div></section>':''}
function renderTl(){const now=NOW(),[t0,t1]=tlRange(now);const lab={day:'07~익일 07',h12:'',['12h']:'지금 12시간',['24h']:'지금 24시간',['3d']:'3일'};
  let h=findPanel(now)+mainBar()+tlNowStrip(now)+'<div class="tlbar"><div class="seg" role="group" aria-label="타임라인 범위">'+['day','12h','24h','3d'].map(k=>'<button type="button" data-tlr="'+k+'" aria-pressed="'+(TLR===k)+'">'+lab[k]+'</button>').join('')+'</div>'+
   ((TLR==='day'||TLR==='3d')?'<div class="tlnav"><button type="button" class="sm" data-tld="-1" aria-label="하루 앞">◀</button><b>'+esc(fmtD(ymd(new Date(t0))))+' 07:00</b><button type="button" class="sm" data-tld="1" aria-label="하루 뒤">▶</button>'+(TLD?'<button type="button" class="sm" data-tld="0">오늘</button>':'')+'</div>':'')+'</div>';
  h+=tlHtml();$('#main').innerHTML=h}
function renderDays(){const now=NOW(),sl=wardSlots(),n={day:1,week:7,two:14,month:31}[RANGE]||1;const t0=ymd(now);
  let h=mainBar()+'<div class="chips">'+[['day','오늘'],['week','1주일'],['two','2주일'],['month','한 달']].map(([k,l])=>'<button data-r="'+k+'" aria-pressed="'+(k===RANGE)+'">'+l+'</button>').join('')+'</div><div class="card">';
  for(let i=0;i<n;i++){const d=addD(t0,i);if(!monthOf(d))break;const C=cellsOn(d);const L=sl.filter(s=>!s.turn).map(s=>{const c=C.find(c=>c[1]===s.id);return c?'<li><span>'+esc(s.name)+'</span><span><b>'+esc(who(c).name)+'</b> <span class="hint">'+esc(who(c).meta)+'</span></span></li>':''}).join('');
    h+='<div class="day'+(d===t0?' today':'')+(dc(d)?' we '+dc(d):'')+'"><div class="d '+dc(d)+'">'+esc(fmtD(d))+(D.hol[d]?'<div class="hint hol">'+esc(D.hol[d])+'</div>':'')+'</div><ul>'+(L||'<li class="hint">당직 없음</li>')+'</ul></div>'}
  $('#main').innerHTML=h+'</div>'}
const dc=d=>D.hol[d]?'hol':pd(d).getDay()===0?'sun':pd(d).getDay()===6?'sat':'';
/* ===== 당직표: 하루 · 한 주 · 사람별 · 원본 모양 ===== */
let TMODE=LS.get('tmode')||'day',TDAY=null,TPID=LS.get('tpid')||'',TCELL=null;
const DKO=[['MD','내과'],['IM','내과'],['GS','외과'],['GY','산부인과'],['OG','산부인과'],['PD','소아청소년과'],['OS','정형외과'],['NS','신경외과'],['NU','신경과'],['UR','비뇨의학과'],['GU','비뇨의학과'],['ENT','이비인후과'],['ET','이비인후과'],['OL','이비인후과'],['CS','흉부외과'],['RM','재활의학과'],['AN','마취통증의학과'],['PS','성형외과'],['EY','안과'],['DM','피부과'],['ER','응급실'],['EM','응급실']];
function slDept(s){if(!s)return '기타';if(s.dept&&s.dept!=='인턴')return s.dept;const n=String(s.name||'');for(const[k,v]of DKO)if(new RegExp('(^|[^A-Za-z])'+k+'(?![A-Za-z])').test(n))return v;for(const[,v]of DKO)if(n.includes(v))return v;if(/응급/.test(n))return '응급실';if(/ICU|중환자/.test(n))return '내과';return '기타'}
const slShort=s=>plain(String(s?.name||'').replace(/^인턴\s*/,''));
const tRange=c=>hhmm(c[4])+'~'+(c[5].slice(0,10)!==c[4].slice(0,10)?'익일 ':'')+hhmm(c[5]);
const cName=c=>{const w=who(c);return w?w.name:(c[3]||'—')};
function tGroups(sl){const G=new Map();for(const s of sl){const k=(s.prof?'교수':s.dept==='인턴'?'인턴':'전공의')+' · '+slDept(s);if(!G.has(k))G.set(k,[]);G.get(k).push(s)}return [...G.entries()]}
function gapsOnDay(M,d){return (M?.gaps||[]).filter(g=>T(g.s)<T(addD(d,1)+'T00:00')&&T(d+'T09:00')<T(g.e))}
function tDayHtml(ym,sl){const ds=[...new Set(D.months[ym].cells.map(c=>c[0]))].sort();const t0=ymd(NOW());let d=TDAY&&TDAY.startsWith(ym)?TDAY:(ds.includes(t0)?t0:ds[0]);TDAY=d;
  const C=cellsOn(d);let h='<div class="tdnav"><button class="sm" data-tday="-1" aria-label="전날">◀</button><b class="'+dc(d)+'">'+esc(fmtD(d))+(D.hol[d]?' <small>'+esc(D.hol[d])+'</small>':'')+'</b><button class="sm" data-tday="1" aria-label="다음 날">▶</button>'+(d!==t0&&monthOf(t0)?'<button class="sm" data-tday="0">오늘</button>':'')+'</div>';
  const gs=gapsOnDay(D.months[ym],d);if(gs.length)h+='<div class="tdgap">'+gs.map(g=>'<div>※ '+esc(g.line)+'</div>').join('')+'</div>';
  for(const[g,L]of tGroups(sl)){const rows=L.flatMap(s=>C.filter(c=>c[1]===s.id).map(c=>({s,c}))).sort((a,b)=>a.c[4]<b.c[4]?-1:a.c[4]>b.c[4]?1:0);if(!rows.length)continue;
    h+='<section class="card tdg"><h3>'+esc(g)+'</h3>'+rows.map(({s,c})=>'<div class="tdr"><span class="tdt">'+esc(tRange(c))+'</span><span class="tds">'+esc(slShort(s))+'</span><b class="tdn">'+esc(cName(c))+'</b></div>').join('')+'</section>'}
  return h}
function weekOf(d){const x=pd(d),wd=(x.getDay()+6)%7;const m=addD(d,-wd);return [0,1,2,3,4,5,6].map(i=>addD(m,i))}
function tWeekHtml(ym,sl){const ds=[...new Set(D.months[ym].cells.map(c=>c[0]))].sort();const t0=ymd(NOW());let d=TDAY&&TDAY.startsWith(ym)?TDAY:(ds.includes(t0)?t0:ds[0]);TDAY=d;const W=weekOf(d);
  let h='<div class="tdnav"><button class="sm" data-tday="-7" aria-label="앞 주">◀</button><b>'+esc(fmtD(W[0]))+' ~ '+esc(fmtD(W[6]))+'</b><button class="sm" data-tday="7" aria-label="다음 주">▶</button>'+(!W.includes(t0)&&monthOf(t0)?'<button class="sm" data-tday="0">이번 주</button>':'')+'</div>';
  h+='<div class="scroll wk"><table class="wkt"><thead><tr><th class="wkl">당직</th>'+W.map(x=>'<th class="'+[dc(x),x===t0?'today':''].join(' ')+'">'+esc(fmtD(x).replace(/^\d+\//,''))+'<br><small>'+(+x.slice(5,7))+'/'+(+x.slice(8))+'</small></th>').join('')+'</tr></thead><tbody>';
  for(const[g,L]of tGroups(sl)){const live=L.filter(s=>W.some(x=>cellsOn(x).some(c=>c[1]===s.id)));if(!live.length)continue;h+='<tr class="wkg"><th class="wkl">'+esc(g)+'</th><td colspan="7"></td></tr>';
    for(const s of live){const ref=W.flatMap(cellsOn).find(c=>c[1]===s.id);h+='<tr><th class="wkl">'+esc(slShort(s))+(ref?'<small>'+esc(tRange(ref))+'</small>':'')+'</th>'+W.map(x=>{const cs=cellsOn(x).filter(c=>c[1]===s.id);return '<td class="'+[dc(x)?'we '+dc(x):'',x===t0?'today':''].join(' ')+'" data-k="'+esc(x+'|'+s.id)+'">'+cs.map(c=>esc(cName(c))+(cs.length>1?'<small>'+esc(tRange(c))+'</small>':'')).join('<br>')+'</td>'}).join('')+'</tr>'}}
  return h+'</tbody></table></div><p class="hint">빨간 칸 = 일요일·공휴일 · 파란 칸 = 토요일 · 한 칸에 두 사람이면 시간을 나눠 섭니다.</p>'}
function tPersonHtml(ym){const P=Object.entries(D.people).filter(([id])=>D.months[ym].cells.some(c=>c[2]===id)).sort((a,b)=>((a[1].dp==='인턴'?'0':'1')+a[1].dp+a[1].n).localeCompare((b[1].dp==='인턴'?'0':'1')+b[1].dp+b[1].n,'ko'));
  if(!P.some(([id])=>id===TPID))TPID=(ME()&&P.some(([id])=>id===ME()))?ME():'';
  let h='<div class="tdnav"><select id="tPid" aria-label="사람 고르기" style="flex:1"><option value="">이름을 고르세요</option>'+P.map(([id,p])=>'<option value="'+esc(id)+'"'+(id===TPID?' selected':'')+'>'+esc(p.n+' · '+(p.dp==='인턴'?'인턴':p.dp+(p.y?' '+p.y+'년차':'')))+'</option>').join('')+'</select></div>';
  if(!TPID)return h+'<p class="hint">이름을 고르면 그 사람의 한 달 당직이 달력과 목록으로 나옵니다.</p>';
  const p=D.people[TPID];const L=D.months[ym].cells.filter(c=>c[2]===TPID).sort((a,b)=>a[4]<b[4]?-1:1);const y=+ym.slice(0,4),m=+ym.slice(5),first=new Date(y,m-1,1),nd=new Date(y,m,0).getDate();const t0=ymd(NOW());
  let cal='<div class="pcal">'+['일','월','화','수','목','금','토'].map((w,i)=>'<div class="pw'+(i===0?' sun':i===6?' sat':'')+'">'+w+'</div>').join('');for(let i=0;i<first.getDay();i++)cal+='<div></div>';
  for(let dd=1;dd<=nd;dd++){const d=ym+'-'+pad(dd),cs=L.filter(c=>c[0]===d);cal+='<div class="pd '+[cs.length?'on':'',dc(d),d===t0?'today':''].join(' ')+'"><b>'+dd+'</b>'+cs.map(c=>'<span>'+esc(slShort(slotOf(c[1])).replace(/\s*\(.*?\)/g,'').slice(0,8))+'</span>').join('')+'</div>'}
  cal+='</div>';
  return h+'<section class="card"><h3 style="margin:0 0 6px">'+esc(p.n)+' <small class="hint">'+(+ym.slice(5))+'월 당직 '+L.length+'번</small></h3>'+cal+'<ul class="plist">'+L.map(c=>'<li><span class="num '+dc(c[0])+'">'+esc(fmtD(c[0]))+'</span><span>'+esc(slShort(slotOf(c[1])))+'</span><b>'+esc(tRange(c))+'</b></li>').join('')+'</ul></section>'}
function tOrigHtml(ym,sl){const days=[...new Set(D.months[ym].cells.map(c=>c[0]))].sort();const t0=ymd(NOW());
  let h='<p class="hint" style="margin:0 0 6px">수련교육부 게시용 표와 같은 방향(줄 = 당직, 칸 = 날짜)입니다. <b>칸을 누르면</b> 시간과 뜻을 풀어 드립니다.</p><div id="tExp" class="texp" role="status">'+(TCELL?tExplain(TCELL):'')+'</div>';
  h+='<div class="scroll og"><table class="ogt"><thead><tr><th class="wkl">당직</th>'+days.map(d=>'<th class="'+[dc(d),d===t0?'today':''].join(' ')+'">'+(+d.slice(8))+'<br><small>'+WD[pd(d).getDay()]+'</small></th>').join('')+'</tr></thead><tbody>';
  for(const[g,L]of tGroups(sl)){const live=L.filter(s=>D.months[ym].cells.some(c=>c[1]===s.id));if(!live.length)continue;h+='<tr class="wkg"><th class="wkl">'+esc(g)+'</th><td colspan="'+days.length+'"></td></tr>';
    for(const s of live)h+='<tr><th class="wkl">'+esc(slShort(s))+'</th>'+days.map(d=>{const cs=cellsOn(d).filter(c=>c[1]===s.id);return '<td class="'+[dc(d)?'we '+dc(d):'',d===t0?'today':'',cs.length>1?'split':'',TCELL===d+'|'+s.id?'sel':''].join(' ')+'" data-k="'+esc(d+'|'+s.id)+'" data-texp="'+esc(d+'|'+s.id)+'">'+cs.map(c=>esc(cName(c))).join('<br>')+'</td>'}).join('')+'</tr>'}
  return h+'</tbody></table></div>'}
function tExplain(k){const[d,sid]=k.split('|');const s=slotOf(sid);const cs=cellsOn(d).filter(c=>c[1]===sid).sort((a,b)=>a[4]<b[4]?-1:1);const we=!!D.hol[d]||[0,6].includes(pd(d).getDay());
  if(!s)return '';let h='<b>'+esc(fmtD(d))+(D.hol[d]?' ('+esc(D.hol[d])+')':'')+' · '+esc(plain(s.name))+'</b>';
  if(!cs.length)return h+'<div>이날은 이 당직이 없습니다.</div>';
  h+='<ul>'+cs.map(c=>{const w=who(c);return '<li><b>'+esc(cName(c))+'</b>'+(w&&w.meta?' <small>'+esc(w.meta)+'</small>':'')+' — '+esc(tRange(c))+'</li>'}).join('')+'</ul>';
  const notes=[];if(cs.length>1)notes.push(we?'주말·공휴일이라 하루를 시간으로 나눠 섭니다.':'하루를 시간으로 나눠 섭니다.');if(cs.some(c=>c[5].slice(0,10)!==c[4].slice(0,10)))notes.push('「익일」은 다음 날 아침까지라는 뜻입니다.');
  const nms=cs.map(cName);const gs=gapsOnDay(monthOf(d),d).filter(g=>g.all!==false||nms.some(n=>String(g.line).includes(n)));if(gs.length)notes.push('이날 안내: '+gs.map(g=>g.line).join(' / '));
  return h+(notes.length?'<div class="hint">'+notes.map(esc).join('<br>')+'</div>':'')}
function renderTable(){const ms=Object.keys(D.months).sort();let ym=LS.get('tym');if(!ms.includes(ym))ym=ms.includes(ymd(NOW()).slice(0,7))?ymd(NOW()).slice(0,7):ms[0];const M=D.months[ym],sl=wardSlots();
  let h=mainBar()+'<div class="chips">'+ms.map(m=>'<button data-tm="'+m+'" aria-pressed="'+(m===ym)+'">'+(+m.slice(0,4))+'년 '+(+m.slice(5))+'월</button>').join('')+'</div>';
  h+='<div class="tlbar"><div class="seg" role="group" aria-label="보기 방식">'+[['day','하루'],['week','한 주'],['person','사람별'],['orig','원본 모양']].map(([k,l])=>'<button type="button" data-tmode="'+k+'" aria-pressed="'+(TMODE===k)+'">'+l+'</button>').join('')+'</div></div>';
  h+=(M.ver?'<p class="hint" style="margin:0 0 6px">제'+M.ver+'판'+(M.verAt?' · '+esc(new Date(M.verAt).toLocaleString('ko-KR'))+' 기준':'')+(M.verMemo?' ('+esc(M.verMemo)+')':'')+'</p>':'')+(M.notice?'<div class="ntc">'+esc(M.notice)+'</div>':'');
  if(TMODE!=='day')h+=(M.gaps||[]).filter(g=>g.all!==false).map(g=>'<p class="gap">※ '+esc(g.line)+'</p>').join('');
  h+=TMODE==='week'?tWeekHtml(ym,sl):TMODE==='person'?tPersonHtml(ym):TMODE==='orig'?tOrigHtml(ym,sl):tDayHtml(ym,sl);
  $('#main').innerHTML=h}
const KO={MD:'내과',IM:'내과',GS:'외과',GY:'산부인과',OG:'산부인과',PD:'소아청소년과',OS:'정형외과',NS:'신경외과',NU:'신경과',NR:'신경과',UR:'비뇨의학과',GU:'비뇨의학과',ET:'이비인후과',OL:'이비인후과',CS:'흉부외과',RM:'재활의학과',AN:'마취통증의학과',PS:'성형외과',EY:'안과',DM:'피부과',DE:'피부과',ER:'응급실 응급의학과',EM:'응급의학과',OR:'수술실',ICU:'중환자실',FM:'가정의학과',NP:'정신건강의학과',RO:'방사선종양학과'};
const expandKo=t=>{t=String(t||'');const add=[];t.replace(/[A-Za-z]{2,3}/g,m=>{const k=KO[m.toUpperCase()];if(k)add.push(k);return m});return t+' '+add.join(' ')};
const KOA={소아과:'소아청소년과',산과:'산부인과',부인과:'산부인과',비뇨기과:'비뇨의학과',재활과:'재활의학과',마취과:'마취통증의학과',응급실:'응급',중환자실:'ICU'};
const normQ=q=>{q=String(q||'').replace(/\s+/g,'');const up=q.toUpperCase();return KO[up]?KO[up].split(' ')[0]:KOA[q]||q};
function renderSearch(){const now=NOW(),t0=ymd(now);let h='<div class="card"><div style="display:flex;gap:8px"><input id="q" type="search" value="'+esc(Q)+'" placeholder="이름 또는 진료과 (예: 내과, 홍길동)" style="flex:1" aria-label="검색어"><button class="pri" id="qGo">찾기</button></div></div>';
  const q=normQ(Q.trim());if(q){const all=Object.values(D.months).flatMap(m=>m.cells).filter(c=>c[0]>=addD(t0,-1));const hit=all.filter(c=>{const w=who(c),s=slotOf(c[1]);return expandKo(w.name+' '+w.meta+' '+(s?.name||'')+' '+(s?.dept||'')).replace(/\s+/g,'').toUpperCase().includes(q.toUpperCase())}).sort((a,b)=>a[4]<b[4]?-1:1).slice(0,60);
    h+='<div class="card">'+(hit.length?hit.map(c=>{const w=who(c),s=slotOf(c[1]),on=T(c[4])<=now&&now<T(c[5]);return '<div class="res"><div><b>'+esc(w.name)+'</b> <span class="hint">'+esc(w.meta)+'</span>'+(on?' <span class="good">지금 당직</span>':'')+'</div><div class="hint"><span class="'+dc(c[0])+'">'+esc(fmtD(c[0]))+'</span> · '+esc(s?.name||'')+' · '+esc(hhmm(c[4]))+'~'+esc(hhmm(c[5]))+'</div>'+(on?callBtn(w):'')+'</div>'}).join(''):'<p class="hint">찾는 당직이 없습니다.</p>')+'</div>'}
  $('#main').innerHTML=h;const qi=$('#q');qi.addEventListener('keydown',e=>{if(e.key==='Enter'){Q=qi.value;renderSearch()}})}
