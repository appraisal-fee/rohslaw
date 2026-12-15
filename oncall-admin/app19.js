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
async function ghPutV(d){await ghPut(d);verifyLive(d.made);syncAuto()}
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
function swPlan(P){const ymA=P.a.d.slice(0,7),ymB=P.b?P.b.d.slice(0,7):ymA,yms=[...new Set([ymA,ymB])];const A={};for(const ym of yms)A[ym]=structuredClone(S.sched[ym]?.a||{});
  const curA=A[ymA][P.a.d]?.[P.a.s],curB=P.b?A[ymB][P.b.d]?.[P.a.s]:null;const okNow=curA===P.a.p&&(!P.b||curB===P.to);
  if(okNow){A[ymA][P.a.d][P.a.s]=P.to;if(P.b)A[ymB][P.b.d][P.a.s]=P.a.p}
  const key=i=>(i.d||'')+'|'+(i.pid||'')+'|'+i.msg;const newIss=[];for(const ym of yms){const who=new Set([P.a.p,P.to]);const bef=new Set(validate(ym).issues.filter(i=>who.has(i.pid)).map(key));for(const i of validate(ym,A[ym]).issues)if(who.has(i.pid)&&!bef.has(key(i)))newIss.push(i)}
  return{yms,A,okNow,newIss}}
function swapReviewHtml(){const P=S.swapIn;if(!P)return '';const nm=id=>pName(id)?.name||id,sn=id=>slots(P.a.d.slice(0,7)).find(x=>x.id===id)?.name||id,fd=d=>(+d.slice(5,7))+'/'+(+d.slice(8))+'('+'일월화수목금토'[pd(d).getDay()]+')';
  const X=swPlan(P);let h='<div class="panel swrev" role="region" aria-label="맞교환 검토"><h3 style="margin-top:0">🔁 맞교환 신청 검토</h3><table class="agtab"><tbody>'+
   '<tr><th scope="row">'+esc(fd(P.a.d))+' '+esc(sn(P.a.s))+'</th><td>'+esc(nm(P.a.p))+' → <b>'+esc(nm(P.to))+'</b></td></tr>'+(P.b?'<tr><th scope="row">'+esc(fd(P.b.d))+' '+esc(sn(P.a.s))+'</th><td>'+esc(nm(P.to))+' → <b>'+esc(nm(P.a.p))+'</b></td></tr>':'<tr><th scope="row">대신 받는 당직</th><td class="hint">없음 (대신 서 주기)</td></tr>')+
   '<tr><th scope="row">사유</th><td>'+esc(P.why||'—')+'</td></tr><tr><th scope="row">상대 동의</th><td>'+(P.ok?'<span class="good">✓ 동의함</span> <span class="hint">'+esc(fmtStamp(P.okAt))+'</span>':'<span class="bad">동의 표시 없음</span>')+'</td></tr></tbody></table>';
  if(!X.okNow)h+='<p class="bad">지금 당직표와 맞지 않습니다(그 사이 바뀜). 승인할 수 없습니다.</p>';
  else h+=X.newIss.length?'<div class="rulec" style="margin:8px 0"><b>바꾸면 새로 생기는 문제 '+X.newIss.length+'건</b><ul>'+X.newIss.slice(0,10).map(i=>'<li class="'+(i.hard?'bad':'')+'">'+(i.d?esc(fd(i.d))+' ':'')+esc(nm(i.pid))+' — '+esc(i.msg)+'</li>').join('')+'</ul></div>':'<p class="good" style="margin:8px 0">✓ 바꿔도 전공의법·병원 규칙 문제가 새로 생기지 않습니다.</p>';
  h+='<p class="hint" style="margin:4px 0 8px">링크는 누구나 만들 수 있으므로, 두 사람에게 직접 확인한 뒤 승인하세요.</p><div class="row"><button class="hot" data-swap="ok"'+(X.okNow?'':' disabled')+'>승인하고 병동에 올리기</button><input id="swWhy" placeholder="반려 사유" style="width:200px;min-height:40px" aria-label="반려 사유"><button data-swap="no">반려</button><button data-swap="close">닫기</button></div><p id="swMsg" role="status" style="margin:8px 0 0">'+(S.swMsg||'')+'</p></div>';return h}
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
