function swapLogHtml(){const L=swLog().slice(-20).reverse();if(!L.length)return '';const nm=id=>pName(id)?.name||id,fd=d=>(+d.slice(5,7))+'/'+(+d.slice(8));
  return '<div class="panel" id="swLogBox"><h3 style="margin-top:0">🔁 맞교환 기록 <span class="hint">최근 '+L.length+'건</span></h3><table class="agtab swlog"><thead><tr><th>처리</th><th>내용</th><th>결과</th></tr></thead><tbody>'+L.map(x=>'<tr><td>'+esc(fmtStamp(x.at))+'</td><td>'+esc(fd(x.p.a.d))+' '+esc(nm(x.p.a.p))+' ↔ '+esc(nm(x.p.to))+(x.p.b?' ('+esc(fd(x.p.b.d))+')':'')+'</td><td class="'+(x.st==='승인'?'good':'bad')+'">'+esc(x.st)+(x.why?' · '+esc(x.why):'')+'</td></tr>').join('')+'</tbody></table></div>'}
function ghH(){return{'Authorization':'Bearer '+pubTok(),'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}}
async function ghGetFile(path){const c=pubCfg();if(!c.repo||!pubTok())throw new Error('이 기기에 GitHub 열쇠가 없습니다. 「올리기 설정 · GitHub 열쇠 · 보안 QR」에서 먼저 넣으세요.');const api='https://api.github.com/repos/'+c.repo+'/contents/'+path+'?ref='+c.branch;
  const r=await fetch(api,{headers:ghH(),cache:'no-store'});if(r.status===404)return null;if(!r.ok)throw ghE(r);const j=await r.json();let txt;
  if(j.content&&j.encoding==='base64')txt=new TextDecoder().decode(b64d(String(j.content).replace(/\s/g,'')));else{const r2=await fetch(api,{headers:{...ghH(),'Accept':'application/vnd.github.raw+json'},cache:'no-store'});if(!r2.ok)throw ghE(r2);txt=await r2.text()}
  return{sha:j.sha,data:JSON.parse(txt)}}
async function ghPutFile(path,obj,sha,msg){const c=pubCfg();const api='https://api.github.com/repos/'+c.repo+'/contents/'+path;
  const r=await fetch(api,{method:'PUT',headers:ghH(),body:JSON.stringify({message:msg,content:b64e(new TextEncoder().encode(JSON.stringify(obj))),branch:c.branch,...(sha?{sha}:{})})});
  if(r.status===409||r.status===422){const e=new Error('다른 PC가 방금 저장했습니다.');e.conflict=true;throw e}if(!r.ok)throw ghE(r);return (await r.json()).content?.sha}
async function syncSave(force){const pw=syncPw();if(pw.length<10)throw new Error('공유 비밀번호(10자 이상)를 먼저 정하세요.');const rem=await ghGetFile(SYNC_PATH);
  if(rem&&!force&&rem.sha!==LSg('ocSyncSha')){const e=new Error('다른 PC가 먼저 저장했습니다.');e.conflict=true;e.meta=rem.data;throw e}
  const data={};for(const k of bkKeys())if(!SYNC_LOCAL.has(k))data[k]=localStorage.getItem(k);
  const meta={made:new Date().toISOString(),by:pcName()||'이름 없는 PC',user:S.me?.name||S.me?.id||''};const pack={type:'oncall-store',v:1,...meta,sealed:await pubSeal(data,[pw])};
  const sha=await ghPutFile(SYNC_PATH,pack,rem?.sha,'관리 앱 자료 저장 ('+meta.by+')');LSs('ocSyncSha',sha||'');LSs('ocSyncMeta',JSON.stringify(meta));S.syncNewer=null;S.syncConflict=null;logAct('여러 PC 저장 ('+meta.by+')');return meta}
async function syncLoad(){const pw=syncPw();if(pw.length<10)throw new Error('공유 비밀번호(10자 이상)를 먼저 넣으세요.');const rem=await ghGetFile(SYNC_PATH);if(!rem)throw new Error('아직 GitHub에 저장된 관리 자료가 없습니다. 먼저 자료가 있는 PC에서 「지금 저장」을 누르세요.');
  const data=await bkOpen(rem.data.sealed,pw);if(!data)throw new Error('공유 비밀번호가 맞지 않습니다.');
  for(const k of bkKeys())if(!SYNC_LOCAL.has(k))localStorage.removeItem(k);for(const[k,v]of Object.entries(data))if(!SYNC_LOCAL.has(k))localStorage.setItem(k,v);
  LSs('ocSyncSha',rem.sha);LSs('ocSyncMeta',JSON.stringify({made:rem.data.made,by:rem.data.by,user:rem.data.user}));return rem.data}
async function syncCheck(){if(syncPw().length<10||!pubTok())return;try{const rem=await ghGetFile(SYNC_PATH);if(rem&&rem.sha!==LSg('ocSyncSha')){S.syncNewer={made:rem.data.made,by:rem.data.by};render()}}catch{}}
async function syncAuto(){if(syncPw().length<10||LSg('ocSyncAuto')==='0')return;try{await syncSave(false)}catch(x){if(x.conflict){S.syncConflict={made:x.meta?.made,by:x.meta?.by};render()}}}
function syncBannerHtml(){const n=S.syncConflict||S.syncNewer;if(!n)return '';const when=n.made?fmtStamp(Date.parse(n.made)):'';
  return '<div class="panel syncban" role="alert"><b>☁ '+(S.syncConflict?'다른 PC가 먼저 저장해서 이 PC 내용을 올리지 못했습니다.':'다른 PC에서 새로 저장한 관리 자료가 있습니다.')+'</b> <span class="hint">'+esc(n.by||'')+(when?' · '+esc(when):'')+'</span><div class="row" style="margin-top:8px"><button class="pri" data-sync="load">새 내용 불러오기</button>'+(S.syncConflict?'<button data-sync="force">내 것으로 덮기</button>':'')+'<button data-sync="later">나중에</button></div></div>'}
function syncHtml(){const m=syncMeta(),pw=syncPw(),ok=pw.length>=10;
  return '<div class="panel" id="syncCfg"><h3 style="margin-top:0">☁ 여러 PC에서 함께 쓰기</h3><p class="hint" style="margin:0 0 10px">명단·설정·당직표를 <b>공유 비밀번호로 잠가</b> 팀 저장소에 올려 둡니다. 다른 PC에서도 GitHub 열쇠와 공유 비밀번호만 넣으면 같은 자료로 일할 수 있습니다. (잠근 파일은 공개 저장소에 있으므로 비밀번호는 10자 이상, 남이 짐작하기 어렵게 정하세요.)</p>'+
   '<table class="agtab sytab"><tbody><tr><th scope="row">공유 비밀번호</th><td><input type="password" id="syPw" autocomplete="new-password" placeholder="'+(ok?'저장됨 — 바꿀 때만 입력':'10자 이상')+'" style="width:220px;min-height:40px" aria-label="공유 비밀번호"></td></tr>'+
   '<tr><th scope="row">이 PC 이름</th><td><input id="syPc" value="'+esc(pcName())+'" placeholder="예: 수련교육부 PC1" style="width:220px;min-height:40px" aria-label="이 PC 이름"></td></tr>'+
   '<tr><th scope="row">자동 저장</th><td><label class="chk"><input type="checkbox" id="syAuto"'+(LSg('ocSyncAuto')==='0'?'':' checked')+'> 병동에 올릴 때마다 함께 저장</label></td></tr>'+
   '<tr><th scope="row">마지막 저장</th><td>'+(m?'<b>'+esc(fmtStamp(Date.parse(m.made)))+'</b> · '+esc(m.by||'')+(m.user?' · '+esc(m.user):''):'<span class="hint">아직 없음</span>')+'</td></tr></tbody></table>'+
   '<div class="row" style="margin-top:12px"><button class="pri" data-sync="save">☁ 지금 저장</button><button data-sync="load">☁ 불러오기</button></div><p id="syMsg" role="status" style="margin:8px 0 0">'+(S.syMsg||'')+'</p></div>'}
/* 화면 밝기: 자동(기기 설정) → 어둡게 → 밝게 */
function themeLabel(){const t=document.documentElement.dataset.theme||'auto';const b=document.getElementById('themeBtn');if(b)b.textContent={auto:'🌓 자동',dark:'🌙 어둡게',light:'☀️ 밝게'}[t]}
/* 응급실 인턴: Day → 다음 날 Night → 쉼 (3명 순환) */
function erFill(ym,a,ONLY,keep){const sl=slots(ym),D0=sl.find(s=>s.code==='D'&&isErShift(s)&&ONLY.has(s.id)),N0=sl.find(s=>s.code==='N'&&isErShift(s)&&ONLY.has(s.id));if(!D0||!N0)return 0;
  const ppl=people(ym),ps=pool(N0,ppl).map(p=>p.id).sort();if(ps.length<3)return 0;const L=leaveMap(ym),days=mDays(ym);
  for(const d of days)for(const s of sl)if(isErShift(s)&&ONLY.has(s.id)&&!(keep&&S.sched[ym]?.a?.[d]?.[s.id]))delete a[d]?.[s.id];
  const prev=S.sched[shiftYm(ym,-1)]?.a||{},pd0=mDays(shiftYm(ym,-1)).slice(-3).map(d=>prev[d]?.[N0.id]).filter(v=>ps.includes(v));
  let cyc=ps.slice(0,3);if(pd0.length===3&&new Set(pd0).size===3)cyc=pd0;else if(pd0.length){const last=pd0[pd0.length-1];const i=ps.indexOf(last);cyc=[...ps.slice(i),...ps.slice(0,i)].slice(0,3);cyc.push(cyc.shift());cyc.unshift(cyc.pop())}
  let st=pd0.length===3&&new Set(pd0).size===3?0:0,n=0;
  days.forEach((d,k)=>{a[d]??={};const N=cyc[(st+k+1)%3],Dp=cyc[(st+k+2)%3];
    if(!(keep&&a[d][N0.id])&&!L[N]?.has(d)){a[d][N0.id]=N;n++}if(!(keep&&a[d][D0.id])&&!L[Dp]?.has(d)){a[d][D0.id]=Dp;n++}});return n}
/* 공평 배분: 같은 당직 그룹 안에서 많이 선 사람 → 적게 선 사람으로 옮기기 (법 기준을 해치지 않는 경우만) */
function fairBalance(ym,a,ONLY){const vh=()=>{const is=validate(ym,a).issues;return is.filter(x=>x.hard).length*1000+is.filter(x=>x.rule).length};let base=vh();const days=mDays(ym),H=holSet(),all=slots(ym),ppl=people(ym),L=leaveMap(ym),P=prefMap(ym),hol=d=>isHol(d,H),r=cfg().rules;let moves=0;
  const busy=(pid,d)=>{const i=di(d);for(const k of [-1,0,1]){const dd=days.find(x=>di(x)===i+k);const row=dd?a[dd]:(k<0?S.sched[shiftYm(ym,-1)]?.a?.[addDay(d,-1)]:S.sched[shiftYm(ym,1)]?.a?.[addDay(d,1)]);if(row&&Object.values(row).includes(pid))return true}return false};
  const wkCnt=(pid,d)=>{const w=weekKey(d);let n=0;for(const x of days)if(weekKey(x)===w&&a[x]&&Object.values(a[x]).includes(pid))n++;return n};
  for(const s of all){if(!ONLY.has(s.id)||isErShift(s)||isOptSlot(s))continue;const ps=pool(s,ppl).map(p=>p.id);if(ps.length<2)continue;
    const rej=new Set();for(let it=0;it<200;it++){const cnt=Object.fromEntries(ps.map(id=>[id,0])),hc=Object.fromEntries(ps.map(id=>[id,0]));for(const d of days){const v=a[d]?.[s.id];if(v in cnt){cnt[v]++;if(hol(d))hc[v]++}}
      const avail=id=>days.length-(L[id]?.size||0);const sc=id=>cnt[id]/Math.max(1,avail(id));
      const byC=[...ps].sort((x,y)=>sc(y)-sc(x)),hi=byC[0],lo=byC[byC.length-1];const byH=[...ps].sort((x,y)=>hc[y]-hc[x]),hh=byH[0],hl=byH[byH.length-1];
      let mv=null;const tryMove=(from,to,onlyHol)=>{for(const d of days){if(a[d]?.[s.id]!==from||rej.has(d+'|'+to))continue;if(onlyHol!==undefined&&hol(d)!==onlyHol)continue;if(L[to]?.has(d)||P.off[to]?.has(d))continue;
          const row=a[d];if(Object.values(row).includes(to))continue;delete row[s.id];const bad=busy(to,d)||wkCnt(to,d)>=Math.max(1,Math.floor((+r.weekMax||80)/24));row[s.id]=from;if(bad)continue;return d}return null};
      if(hc[hh]-hc[hl]>1){const d=tryMove(hh,hl,true);if(d)mv=[d,hl]}
      if(!mv&&cnt[hi]-cnt[lo]>1){const d=tryMove(hi,lo,hc[hi]-hc[lo]>0?true:false)||tryMove(hi,lo);if(d)mv=[d,lo]}
      if(!mv)break;const old=a[mv[0]][s.id];a[mv[0]][s.id]=mv[1];const nv=vh();if(nv>base){a[mv[0]][s.id]=old;rej.add(mv[0]+'|'+mv[1]);continue}base=nv;moves++}}
  return moves}
function grpSlots(ym,gs){return slots(ym).filter(s=>s.mode!=='turn'&&gs.includes(grpOf(s)))}
function deptRuleHtml(){const ym=shiftYm(curYm(),1),ppl=people(ym),sl=slots(ym).filter(s=>s.mode!=='turn'&&!isErShift(s)&&!isOptSlot(s));const depts=[...new Set(sl.map(s=>s.dept))];if(!depts.length)return '';
  return '<div class="panel" id="drCfg"><h3 style="margin-top:0">과별 당직 규칙 <span class="hint">자동 초안·규칙 검사에 쓰입니다</span></h3><table class="agtab drtab"><thead><tr><th>과</th><th class="n">인원</th><th>당직 사이 최소 간격</th><th>한 주말에 한 번만</th></tr></thead><tbody>'+depts.map(d=>{const R=hr(d),n=Math.min(...sl.filter(s=>s.dept===d).map(s=>pool(s,ppl).length));
    return '<tr><th scope="row">'+esc(d)+'</th><td class="n">'+n+'명</td><td><select data-drk="minGap" data-drd="'+esc(d)+'" aria-label="'+esc(d)+' 당직 간격">'+[0,1,2,3,4].map(v=>'<option value="'+v+'"'+((+R.minGap||0)===v?' selected':'')+'>'+(v?v+'일 이상':'제한 없음')+'</option>').join('')+'</select>'+((+R.minGap||0)+1>=n&&n?' <span class="hint">인원상 어려움</span>':'')+'</td><td><label class="chk"><input type="checkbox" data-drk="wkendOnce" data-drd="'+esc(d)+'"'+(R.wkendOnce?' checked':'')+'> 지키기</label></td></tr>'}).join('')+'</tbody></table><p id="drMsg" class="hint" role="status" style="margin:6px 0 0">'+(S.drMsg||'')+'</p></div>'}
function telCfgHtml(){const on=cfg().showTel;return '<div class="panel" id="telCfg"><h3 style="margin-top:0">병동 화면에 보일 정보</h3><table class="agtab"><tbody><tr><th scope="row">전공의·인턴 연락처(휴대폰·내선)</th><td><div class="seg" role="group" aria-label="전공의 연락처 표시"><button type="button" data-showtel="1" aria-pressed="'+on+'" class="'+(on?'pri':'')+'">보임</button><button type="button" data-showtel="0" aria-pressed="'+!on+'" class="'+(!on?'pri':'')+'">안 보임</button></div></td><td class="hint">기본값은 「안 보임」입니다. 바꾼 뒤 「병동에 다시 올리기」를 눌러야 병동 화면에 반영됩니다.</td></tr><tr><th scope="row">공용폰 번호 <span class="hint">(과 공용 스케줄폰·당직폰)</span></th><td><div class="seg" role="group" aria-label="공용폰 번호 표시"><button type="button" data-showshared="1" aria-pressed="'+(cfg().showShared!==false)+'" class="'+(cfg().showShared!==false?'pri':'')+'">보임</button><button type="button" data-showshared="0" aria-pressed="'+(cfg().showShared===false)+'" class="'+(cfg().showShared===false?'pri':'')+'">안 보임</button></div></td><td class="hint">개인 연락처와 따로 정합니다. 기본값은 「보임」 — 당직진료운영계획에 「공용」「스케줄폰」「당직폰」으로 적힌 번호만 해당합니다.</td></tr></tbody></table>'+
  '<div class="telstrip"><button type="button" id="telStrip" class="hot">📵 지금 병동 화면에서 연락처 지우기</button><span class="hint">당직표를 올린 PC가 아니어도 됩니다. 병동에 올라가 있는 자료에서 <b>전화번호만</b> 빼고 당직표는 그대로 둡니다. (이 기기에 GitHub 열쇠와 보안 QR 열쇠가 있어야 합니다)</span></div><p id="telStripMsg" role="status" style="margin:8px 0 0">'+(S.telStripMsg||'')+'</p></div>'}
/* 올린 PC가 아니어도: 병동에 올라간 자료를 열어 전화번호만 지우고 다시 잠가 올리기 */
async function stripLiveTel(){const c=pubCfg(),tok=pubTok(),key=pubQrKey();
  if(!c.repo||!tok)throw new Error('이 기기에 GitHub 열쇠가 없습니다. 「올리기 설정 · GitHub 열쇠 · 보안 QR」에서 열쇠를 먼저 넣으세요.');
  if(!key)throw new Error('이 기기에 보안 QR 열쇠가 없습니다. 병동 QR 열쇠 맞춤 링크(#setqr=…)를 이 기기에서 한 번 연 뒤 다시 누르세요.');
  const api='https://api.github.com/repos/'+c.repo+'/contents/'+c.path,H={'Authorization':'Bearer '+tok,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'};
  const r=await fetch(api+'?ref='+c.branch,{headers:H,cache:'no-store'});if(r.status===404)throw new Error('병동에 올라간 자료가 없습니다.');if(!r.ok)throw ghE(r);
  const j=await r.json();const data=JSON.parse(new TextDecoder().decode(b64d(String(j.content||'').replace(/\s/g,''))));const sd=data.sealed;if(!sd?.wraps)throw new Error('잠긴 자료가 아닙니다.');
  let K=null;for(const w of sd.wraps){try{const wk=await pubKey(key,b64d(w.salt));K=new Uint8Array(await crypto.subtle.decrypt({name:'AES-GCM',iv:b64d(w.iv)},wk,b64d(w.ct)));break}catch{}}
  if(!K)throw new Error('이 기기의 보안 QR 열쇠로는 병동 자료가 열리지 않습니다. 병동에 붙인 QR과 같은 열쇠인지 확인하세요.');
  const ck=await crypto.subtle.importKey('raw',K,'AES-GCM',false,['encrypt','decrypt']);const inner=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:b64d(sd.iv)},ck,b64d(sd.ct))));
  const n=Object.keys(inner.tel?.p||{}).length+Object.keys(inner.tel?.m||{}).length+Object.keys(inner.ext||{}).length;
  inner.tel={p:{},m:{}};inner.ext={};const iv=crypto.getRandomValues(new Uint8Array(12));
  data.sealed={...sd,iv:b64e(iv),ct:b64e(await crypto.subtle.encrypt({name:'AES-GCM',iv},ck,new TextEncoder().encode(JSON.stringify(inner))))};data.made=new Date().toISOString();
  await ghPut(data);logAct('병동 자료에서 연락처 지움 ('+n+'건)');return n}
function autoCfgHtml(){const g=autoGrp(),ym=shiftYm(curYm(),1);
  return '<div class="panel" id="autoCfg"><h3 style="margin-top:0">근무표 자동 초안</h3><p class="hint" style="margin:0 0 10px">켜 둔 근무표는 「당직표 올리기 → ② 근무표」에서 <b>앱이 한 달 초안을 만들어 줍니다.</b> 꺼 두면 지금처럼 다 짠 엑셀·사진만 올립니다.</p>'+
   '<table class="agtab"><thead><tr><th>근무표</th><th class="n">당직 그룹</th><th>자동 초안</th></tr></thead><tbody>'+AGRP.map(([k,n])=>{const c=grpSlots(ym,[k]).length,on=g[k];
     return '<tr><th scope="row">'+n+'</th><td class="n">'+c+'개</td><td><div class="seg" role="group" aria-label="'+n+' 자동 초안"><button type="button" data-agrp="'+k+'" data-on="1" aria-pressed="'+on+'" class="'+(on?'pri':'')+'">켬</button><button type="button" data-agrp="'+k+'" data-on="0" aria-pressed="'+!on+'" class="'+(!on?'pri':'')+'">끔</button></div>'+(on&&!c?' <span class="hint">당직 그룹이 없어 지금은 만들 것이 없습니다</span>':'')+'</td></tr>'}).join('')+'</tbody></table></div>'}
function autoBoxHtml(){const g=autoGrp(),cur=curYm(),yms=[cur,shiftYm(cur,1),shiftYm(cur,2)],sel=S.agYm||shiftYm(cur,1),on=AGRP.filter(([k])=>g[k]);const pick=S.agPick||on.map(([k])=>k);
  return '<div class="panel qbox stepbox autobox"><h3>② 🪄 앱이 초안 만들기</h3><p class="hint" style="margin:0 0 10px">명단·휴가·전공의법 기준(연속 당직 금지, 주당 상한)과 병원 규칙을 지키면서 <b>횟수와 주말·휴일을 고르게</b> 나눕니다. 만든 뒤 ③에서 칸을 눌러 고칠 수 있습니다.</p>'+
   '<div class="agrow"><label>달 <select id="agYm">'+yms.map(y=>'<option value="'+y+'"'+(y===sel?' selected':'')+'>'+y.slice(0,4)+'년 '+(+y.slice(5))+'월</option>').join('')+'</select></label>'+
   on.map(([k,n])=>'<label class="chk"><input type="checkbox" data-agpick="'+k+'"'+(pick.includes(k)?' checked':'')+'> '+n+'</label>').join('')+
   '<label class="chk"><input type="checkbox" id="agKeep"'+(S.agKeep===false?'':' checked')+'> 이미 넣은 칸은 그대로 두기</label></div>'+
   '<div class="row" style="margin-top:12px"><button class="hot" id="agGo">초안 만들기</button><span id="agMsg" class="hint" role="status"></span></div></div>'}
