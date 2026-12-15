function setupHtml(){if(!planA()||!staff())return '';const miss=setupMiss();if(!miss.length)return '';const ok=v=>v?'<span class="good">✓ 완료</span>':'<span class="bad">✗ 필요</span>';let k='';try{k=localStorage.getItem('ocQrKey')||''}catch{}
  return '<div class="panel setup"><h3 style="margin:0 0 6px">⚙ 처음 설정 — 이것을 마쳐야 병동 화면에 올라갑니다</h3><ol class="sulist">'+
   '<li><div class="surow"><b>GitHub 열쇠</b> '+ok(pubTok())+'</div>'+(pubTok()?'':'<p class="hint">GitHub → Settings → Developer settings → Fine-grained tokens에서 저장소 '+esc(pubCfg().repo||'rohslaw')+', Contents 「Read and write」로 만든 열쇠(github_pat_…)를 붙여 넣으세요. 이 기기에만 저장됩니다.</p><div class="row"><input id="suTok" type="password" placeholder="github_pat_…" style="flex:1 1 240px;min-height:38px"><button class="sm pri" id="suTokSave">열쇠 저장</button></div>')+'</li>'+
   (pubQrOn()?'<li><div class="surow"><b>보안 QR 열쇠</b> '+ok(k)+'</div>'+(k?'':'<p class="hint">병동에 붙인(또는 붙일) 보안 QR을 만든 열쇠입니다. 「먼저_읽어주세요.txt」의 열쇠를 넣으세요. 열쇠가 다르면 QR로 열리지 않습니다.</p><div class="row"><input id="suKey" type="password" placeholder="받은 보안 QR 열쇠" style="flex:1 1 240px;min-height:38px"><button class="sm pri" id="suKeySet">열쇠 넣기</button><button class="sm" id="suKeyNew">새 열쇠 만들기 (QR 새로 인쇄)</button></div>')+'</li>':'')+
   '<li><div class="surow"><b>저장소·보기 주소</b> '+ok(pubCfg().repo&&pubCfg().url)+'</div><p class="hint num">'+esc(pubCfg().repo||'-')+' · '+esc(pubCfg().url||'-')+'</p></li></ol></div>'}
function ghChkHtml(){if(!planA()||!staff())return '';const C=S.ghChk;return C&&!C.ok?'<div class="panel live late"><b>GitHub 열쇠 점검:</b> '+esc(C.msg)+(pubTok()?' <button class="sm" id="ghChk">다시 점검</button>':'')+'</div>':''}
function liveHtml(){const L=S.live;if(!L||!planA()||!staff())return ghChkHtml();const hm=t=>pad(new Date(t).getHours())+':'+pad(new Date(t).getMinutes());
  if(L.st==='wait')return '<div class="panel live wait">⏳ 병동 화면 반영 확인 중… <span class="hint">GitHub에 올린 자료가 병동 주소에 나타나기까지 보통 1~2분 걸립니다.</span></div>';
  if(L.st==='ok')return '<div class="panel live ok">✓ 병동 화면 반영 확인 '+hm(L.at)+' — 병동 휴대폰에서 ⟳를 누르거나 2분 안에 저절로 바뀝니다.</div>';
  return '<div class="panel live late">⚠ 올린 지 '+Math.round((Date.now()-L.start)/60000)+'분이 지나도 병동 주소에서 새 자료가 보이지 않습니다. GitHub 열쇠 권한(Contents 쓰기)과 저장소 Pages 설정을 확인하세요. <button class="sm" id="liveRe">다시 확인</button></div>'}
async function verifyLive(made){const start=Date.now();S.live={st:'wait',made,start};render();const url=pubCfg().url.replace(/\/?$/,'/')+'data.json';
  for(let i=0;i<14;i++){await new Promise(r=>setTimeout(r,i?20000:8000));if(S.live?.made!==made)return;try{const r=await fetch(url+'?ts='+Date.now(),{cache:'no-store'});if(r.ok){const j=await r.json();if(j.made===made){S.live={st:'ok',made,at:Date.now(),start};render();return}}}catch{}}
  S.live={st:'late',made,start};render()}
async function ghPutV(d){await ghPut(d);verifyLive(d.made)}
async function ocrLib(){if(!window.OCR)await loadScript('ocr/ocr.js');return window.OCR}
function ocrNames(){const ym=S.month||curYm(),set=new Set();for(const y of [shiftYm(ym,-1),ym,shiftYm(ym,1)])for(const p of people(y))if(p.name)set.add(p.name);return [...set]}
function ocrProg(t,p){if(!S.ocr)return;S.ocr.busy={t,p};const b=$('#ocrBar'),m=$('#ocrMsg');if(b)b.style.width=Math.round((p||0)*100)+'%';if(m)m.textContent=t}
function ocrBusyHtml(){const B=S.ocr.busy||{t:'준비 중',p:0};return '<div class="ocrbusy"><div class="ocrtrack"><div id="ocrBar" style="width:'+Math.round(B.p*100)+'%"></div></div><p class="hint" style="margin:6px 0 0"><span id="ocrMsg">'+esc(B.t)+'</span> · 사진은 이 PC 안에서만 읽고 밖으로 보내지 않습니다.</p></div>'}
async function ocrTable(file){S.qRes=null;S.imp=null;S.ocr={kind:'table',name:file.name||'붙여넣은 캡처',busy:{t:'준비 중',p:0}};render();
  try{const O=await ocrLib();const r=await O.readTable(file,{names:ocrNames(),onProgress:ocrProg});if(!S.ocr)return;
    if(!r.rows.length||r.rows.every(x=>x.every(v=>!v)))throw new Error('사진에서 글자를 찾지 못했습니다. 표가 화면에 크게 나오게 다시 찍거나 캡처해 주세요.');S.ocr.res=r;S.ocr.busy=null}
  catch(x){if(S.ocr){S.ocr.err=x.message||String(x);S.ocr.busy=null}}render()}
function ocrTableHtml(){const O=S.ocr;let h='<div class="panel qbox ocrbox"><h3>📷 사진으로 당직표 올리기 <span class="hint">'+esc(O.name)+'</span></h3>';
  if(O.busy)return h+ocrBusyHtml()+'<div class="row" style="margin-top:8px"><button id="ocrX">그만두기</button></div></div>';
  if(O.err)return h+'<p class="bad">'+esc(O.err)+'</p><div class="row"><button id="ocrX">닫기</button></div></div>';
  const R=O.res,names=new Set(ocrNames()),nc=Math.max(...R.rows.map(r=>r.length));let fx=0,low=0;
  const isD=r=>/^\s*\d{1,2}\s*(일|\(|$)/.test(r[0]||'')||/^\d{1,2}[./]\d{1,2}/.test(r[0]||'');
  const body=R.rows.map((r,i)=>(r[0]&&r.slice(1).every(v=>!v)&&!isD(r)&&i<2)?'<tr><td colspan="'+nc+'"><input data-oc="'+i+',0" value="'+esc(r[0])+'" style="text-align:left" aria-label="제목"></td><td><button class="sm" data-ocdel="'+i+'" title="이 줄 빼기" aria-label="제목 줄 빼기">✕</button></td></tr>':'<tr>'+Array.from({length:nc},(_,k)=>{const v=r[k]||'',f=R.fixed[i]?.[k],cf=R.conf[i]?.[k]??100;let cls='',tip='';
      if(f){cls='fix';tip='사진 글자 「'+f+'」 → 명단 이름으로 고침';fx++}
      else if(v&&(R.mode==='dense'?(k>=R.first&&r.filter(x=>/^\d{1,2}$/.test(x)).length<8):(isD(r)&&k>0))&&((cf<60)||/\?$/.test(v)||(names.size&&(v.match(/[가-힣]{2,4}/g)||[]).some(n=>!names.has(n)&&!/^(병동|당직|반당직|저녁|연차|오전|휴가|필기시험|익일)$/.test(n)))||(!/[가-힣]/.test(v)&&!/^(OFF|ICU|D|N|3N|N3|R)$/.test(v)))){cls='low';tip=names.size&&!names.has(v)?'명단에 없는 이름 — 사진과 비교해 주세요':'잘 안 보이는 칸 — 사진과 비교해 주세요';low++}
      return '<td><input data-oc="'+i+','+k+'" value="'+esc(v)+'" class="'+cls+'" title="'+esc(tip||v)+'"'+' aria-label="'+(i+1)+'행 '+(k+1)+'열"></td>'}).join('')+'<td><button class="sm" data-ocdel="'+i+'" title="이 줄 빼기" aria-label="'+(i+1)+'행 빼기">✕</button></td></tr>').join('');
  return h+'<p style="margin:0 0 8px">'+(R.mode==='dense'?'사진에서 <b>'+(R.personal?'개인용':'게시용')+' 근무표</b>(날짜가 가로)를 읽었습니다.':'사진에서 <b>'+R.rows.filter(isD).length+'일</b> × <b>'+(nc-1)+'개 당직 그룹</b>을 읽었습니다.')+' 사진과 비교해 <b>틀린 칸만 고친 뒤</b> 「이 표로 계속」을 누르세요.</p>'+
   '<div class="ocrleg"><span><i class="fix"></i>명단 이름으로 고친 칸 '+fx+'</span><span><i class="low"></i>확인이 필요한 칸 '+low+'</span><span class="hint">칸에 마우스를 올리면 이유가 보입니다</span></div>'+
   '<div class="ocrgrid'+(R.mode==='dense'?' dense':'')+'"><div class="ocrimg"><img src="'+R.img+'" alt="올린 당직표 사진"></div><div class="scroll ocrtab"><table><tbody>'+body+'</tbody></table></div></div>'+
   '<div class="row" style="margin-top:10px"><button class="hot" id="ocrGo">이 표로 계속</button><button id="ocrX">취소</button><span class="hint">다음 화면에서 달·당직 그룹을 확인한 뒤 병동에 올립니다.</span></div></div>'}
async function ocrNotice(file){try{setMore(true)}catch{}const ym=S.month||curYm();S.ntcOpen=true;S.ocr={kind:'notice',name:file.name||'붙여넣은 캡처',busy:{t:'준비 중',p:0}};render();
  try{const O=await ocrLib();const r=await O.readText(file,{onProgress:ocrProg});if(!S.ocr)return;if(!r.text.trim())throw new Error('사진에서 글자를 찾지 못했습니다. 글자가 크게 보이게 다시 캡처해 주세요.');
    S.ocr.res={text:r.text,cands:O.parseNotice(r.text,ym).map(g=>({...g,on:true}))};S.ocr.busy=null}
  catch(x){if(S.ocr){S.ocr.err=x.message||String(x);S.ocr.busy=null}}render()}
function ocrNoticeHtml(){const O=S.ocr;if(!O||O.kind!=='notice')return '';let h='<div class="ocrntc"><h4 style="margin:0 0 6px">📷 공지 사진에서 읽은 내용 <span class="hint">'+esc(O.name)+'</span></h4>';
  if(O.busy)return h+ocrBusyHtml()+'<div class="row" style="margin-top:6px"><button class="sm" id="ocrX">그만두기</button></div></div>';
  if(O.err)return h+'<p class="bad">'+esc(O.err)+'</p><button class="sm" id="ocrX">닫기</button></div>';
  const C=O.res.cands,kd={all:'종일 (08:00~다음 날 08:00)',day:'낮 (08:00~17:30)',night:'밤 (17:30~다음 날 08:00)'};
  const tm=g=>g.s.slice(11)+' ~ '+(g.e.slice(0,10)!==g.s.slice(0,10)?'다음 날 ':'')+g.e.slice(11);
  return h+'<textarea id="ocrTxt" rows="5" style="width:100%">'+esc(O.res.text)+'</textarea><p class="hint" style="margin:2px 0 6px">틀린 글자는 바로 고치세요.</p>'+
   '<div class="row"><button class="sm pri" id="ocrToNtc">게시 공지에 넣고 저장</button></div>'+
   (C.length?'<h4 style="margin:12px 0 6px">찾은 「인턴 없는 날」 '+C.length+'건</h4><div class="scroll"><table class="stack ocrcand"><thead><tr><th>넣기</th><th>날짜</th><th>시간</th><th>사유</th><th>대신 연락</th></tr></thead><tbody>'+
     C.map((g,i)=>'<tr><td><input type="checkbox" data-occ="'+i+'"'+(g.on?' checked':'')+' aria-label="넣기"></td><td><input class="num" data-ocd="'+i+'" value="'+g.day.replace(/-/g,'')+'" inputmode="numeric" aria-label="날짜"></td><td><select data-ock="'+i+'" aria-label="시간">'+(g.kind==='custom'?'<option value="custom" selected>글 그대로 ('+esc(tm(g))+')</option>':'')+Object.entries(kd).map(([k,v])=>'<option value="'+k+'"'+(g.kind===k?' selected':'')+'>'+v+'</option>').join('')+'</select></td><td><input data-ocw="'+i+'" value="'+esc(g.title)+'" aria-label="사유"></td><td><input data-ocv="'+i+'" value="'+esc(g.cover)+'" aria-label="대신 연락"></td></tr>').join('')+
     '</tbody></table></div><div class="row" style="margin-top:6px"><button class="sm pri" id="ocrGaps">고른 것을 인턴 없는 날로 추가</button><button class="sm" id="ocrX">닫기</button></div>'
   :'<p class="hint" style="margin:10px 0 0">글에서 날짜와 「인턴 없음·수료식·교육」 같은 말을 함께 찾지 못했습니다. 인턴 없는 날이 있으면 아래 칸에 직접 넣으세요.</p><button class="sm" id="ocrX" style="margin-top:6px">닫기</button>')+'</div>'}
function dayGap(d0,kind,g){const y=+d0.slice(0,4),m=+d0.slice(5,7),d=+d0.slice(8,10);const nx=ymd(new Date(y,m-1,d+1));
  if(kind==='custom'&&g){const sd=d0,sh=g.s.slice(11),ed=g.e.slice(0,10)!==g.s.slice(0,10)?nx:d0;return [sd+' '+sh,ed+' '+g.e.slice(11)]}
  return kind==='day'?[d0+' 08:00',d0+' 17:30']:kind==='night'?[d0+' 17:30',nx+' 08:00']:[d0+' 08:00',nx+' 08:00']}
/* 응급실 인턴: Day → 다음 날 Night → 쉼 (3명 순환) */
function erFill(ym,a,ONLY,keep){const sl=slots(ym),D0=sl.find(s=>s.code==='D'&&isErShift(s)&&ONLY.has(s.id)),N0=sl.find(s=>s.code==='N'&&isErShift(s)&&ONLY.has(s.id));if(!D0||!N0)return 0;
  const ppl=people(ym),ps=pool(N0,ppl).map(p=>p.id).sort();if(ps.length<3)return 0;const L=leaveMap(ym),days=mDays(ym);
  for(const d of days)for(const s of sl)if(isErShift(s)&&ONLY.has(s.id)&&!(keep&&S.sched[ym]?.a?.[d]?.[s.id]))delete a[d]?.[s.id];
  const prev=S.sched[shiftYm(ym,-1)]?.a||{},pd0=mDays(shiftYm(ym,-1)).slice(-3).map(d=>prev[d]?.[N0.id]).filter(v=>ps.includes(v));
  let cyc=ps.slice(0,3);if(pd0.length===3&&new Set(pd0).size===3)cyc=pd0;else if(pd0.length){const last=pd0[pd0.length-1];const i=ps.indexOf(last);cyc=[...ps.slice(i),...ps.slice(0,i)].slice(0,3);cyc.push(cyc.shift());cyc.unshift(cyc.pop())}
  let st=pd0.length===3&&new Set(pd0).size===3?0:0,n=0;
  days.forEach((d,k)=>{a[d]??={};const N=cyc[(st+k+1)%3],Dp=cyc[(st+k+2)%3];
    if(!(keep&&a[d][N0.id])&&!L[N]?.has(d)){a[d][N0.id]=N;n++}if(!(keep&&a[d][D0.id])&&!L[Dp]?.has(d)){a[d][D0.id]=Dp;n++}});return n}
function grpSlots(ym,gs){return slots(ym).filter(s=>s.mode!=='turn'&&gs.includes(grpOf(s)))}
function telCfgHtml(){const on=cfg().showTel;return '<div class="panel" id="telCfg"><h3 style="margin-top:0">병동 화면에 보일 정보</h3><table class="agtab"><tbody><tr><th scope="row">전공의·인턴 연락처(휴대폰·내선)</th><td><div class="seg" role="group" aria-label="전공의 연락처 표시"><button type="button" data-showtel="1" aria-pressed="'+on+'" class="'+(on?'pri':'')+'">보임</button><button type="button" data-showtel="0" aria-pressed="'+!on+'" class="'+(!on?'pri':'')+'">안 보임</button></div></td><td class="hint">기본값은 「안 보임」입니다. 바꾼 뒤 「병동에 다시 올리기」를 눌러야 병동 화면에 반영됩니다.</td></tr></tbody></table>'+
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
