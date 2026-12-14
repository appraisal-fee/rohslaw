/* =====================================================================
   플랜 A: 확정 당직표 엑셀 불러오기 (날짜가 줄, 당직 그룹이 열)
   ===================================================================== */
function dayOf(v,ym){if(v==null||v==='')return null;const[y,m]=ym.split('-').map(Number);
  if(typeof v==='number'){if(v>30000&&v<80000){const d=new Date(Math.round((v-25569)*864e5));const s=d.getUTCFullYear()+'-'+pad(d.getUTCMonth()+1)+'-'+pad(d.getUTCDate());return ymOf(s)===ym?s:null}if(v>=1&&v<=31&&Number.isInteger(v))return dOk(y,m,v)}
  if(v instanceof Date){const s=v.getFullYear()+'-'+pad(v.getMonth()+1)+'-'+pad(v.getDate());return ymOf(s)===ym?s:null}
  const t=String(v).trim();let r=t.match(/^(\d{4})[.\-/년\s]+(\d{1,2})[.\-/월\s]+(\d{1,2})/);if(r)return +r[1]===y&&+r[2]===m?dOk(y,m,+r[3]):null;
  r=t.match(/^(\d{1,2})\s*[./월]\s*(\d{1,2})\s*일?(\s*\(.\))?\s*$/);if(r)return +r[1]===m?dOk(y,m,+r[2]):null;
  r=t.match(/^(\d{1,2})\s*일?\s*(\(.\)|[월화수목금토일])?\s*$/);if(r)return dOk(y,m,+r[1]);return null}
function guessSlot(head,sl){const h=normH(head);if(!h)return '';const toks=String(head).toLowerCase().replace(/당직|인턴|전공의|레지던트/g,' ').split(/[^0-9a-z가-힣]+/).filter(t=>t.length>=2);let best='',sc=0;
  for(const s of sl){const n=normH(s.name).replace(/[^0-9a-z가-힣]/g,''),hh=h.replace(/[^0-9a-z가-힣]/g,''),dp=normH(s.dept||'');let v=0;
    if(n===hh)v=100;else if(dp&&hh===dp)v=50;else{let m=0;for(const t of toks)if(n.includes(t))m++;v=m*15+(toks.length&&m===toks.length?15:0);
      const codes=String(s.incRot||'').toLowerCase().split(/[,\s]+/).filter(Boolean);v+=toks.filter(t=>codes.includes(t)).length*10}
    if(v>sc){sc=v;best=s.id}}return sc>=25?best:'new'}
function parseGrid(rows,ym){let dateCol=-1,best=0;const W=Math.max(...rows.map(r=>r.length),0);
  for(let c=0;c<Math.min(W,4);c++){const n=rows.filter(r=>dayOf(r[c],ym)).length;if(n>best){best=n;dateCol=c}}if(best<3)return null;
  const first=rows.findIndex(r=>dayOf(r[dateCol],ym));let hr=-1;for(let i=first-1;i>=0;i--)if(rows[i].filter(v=>v!=null&&String(v).trim()!=='').length>=2){hr=i;break}
  const heads=[];for(let c=0;c<W;c++){if(c===dateCol)continue;const head=hr>=0?String(rows[hr][c]??'').trim():'';const vals=rows.filter(r=>dayOf(r[dateCol],ym)).map(r=>r[c]).filter(v=>v!=null&&String(v).trim()!=='');
    if(!vals.length)continue;if(vals.every(v=>/^\s*\(?[월화수목금토일]\)?\s*$/.test(String(v))))continue;heads.push({c,head:head||'열 '+(c+1)})}
  const byDate={};for(const r of rows){const d=dayOf(r[dateCol],ym);if(!d)continue;byDate[d]??={};for(const h of heads){const v=r[h.c];if(v!=null&&String(v).trim()!=='')byDate[d][h.c]=String(v).trim()}}
  return{dateCol,heads,byDate}}
function matchName(raw,s,ppl){const t=String(raw).trim();if(/^[-–—x×\/]+$/i.test(t))return{skip:true};const nm=(t.match(/[가-힣]{2,5}/)||[])[0];if(!nm)return{text:t};
  const pl=s&&s.mode==='auto'?pool(s,ppl):[];const hit=pl.filter(p=>p.name===nm);const all=ppl.filter(p=>p.name===nm);const p=hit.length===1?hit[0]:all.length===1?all[0]:null;return p?{id:p.id,name:p.name,text:t}:{text:t,unknown:nm}}
async function applyImp(I,opt={}){const ym=I.ym;const ppl=people(ym);let sl=(cfg().slots||defaultSlots(ppl)).filter(s=>s.mode!=='turn');const add2=[];
    for(const h of I.heads)if(h.map==='new'&&!opt.dry){const id='imp-'+Date.now().toString(36)+h.c;const dept=[...new Set(ppl.map(p=>p.dept))].find(d=>normH(h.head).includes(normH(d)))||'기타';add2.push({id,name:h.head,dept,sub:'',years:'',mode:'manual',level:1});h.map=id}
    if(add2.length){sl=[...sl,...add2];await BE.merge('app/config',{slots:sl,at:Date.now()});ED.slots=null}
    const all=[...sl,...turnSlots(sl)];const a=structuredClone(S.sched[ym]?.a||{});let n=0;
    for(const h of I.heads){if(!h.map||h.map==='skip'||h.map==='new')continue;const s=all.find(x=>x.id===h.map);for(const d of mDays(ym)){(a[d]??={});delete a[d][h.map];const v=I.byDate[d]?.[h.c];if(v==null)continue;const m=matchName(v,s,ppl);if(m.skip)continue;a[d][h.map]=s?.mode==='auto'&&m.id?m.id:(m.id&&s?.mode!=='auto'?(m.text||m.name):m.text);n++}}
    if(opt.dry)return{a,n};
    try{const MEM=JSON.parse(localStorage.getItem('ocImpMap')||'{}');for(const h of I.heads)if(h.map)MEM[normH(h.head)]=h.map;localStorage.setItem('ocImpMap',JSON.stringify(MEM))}catch{}
    await setSched(ym,a,opt.pub?{pub:true,appr:{st:'승인',okBy:S.me.id,okName:S.me.name||S.me.id,okAt:Date.now(),note:'게시용 당직표 올리기'}}:undefined);logAct(ym+' 확정 당직표 엑셀 불러오기 ('+n+'칸'+(add2.length?', 새 당직 그룹 '+add2.length+'개':'')+')');return{n,add2}}
function ymHint(rows){const now=ymOf(ymd(NOW()));for(const r of rows.slice(0,8))for(const v of r){const t=String(v??'');let m=t.match(/(20\d\d)\s*[년.\-/]\s*(\d{1,2})\s*월?/);if(m&&+m[2]>=1&&+m[2]<=12)return m[1]+'-'+pad(+m[2]);m=t.match(/(^|[^\d])(\d{1,2})\s*월/);if(m&&+m[2]>=1&&+m[2]<=12){const c=[shiftYm(now,-1),now,shiftYm(now,1),shiftYm(now,2)].find(x=>+x.slice(5)===+m[2]);if(c)return c}}return null}
function pickYm(sheets){const now=ymOf(ymd(NOW()));let best=null;for(const rows of sheets){const h=ymHint(rows);const C=[...new Set([h,S.month,shiftYm(now,1),now,shiftYm(now,-1),shiftYm(now,2)].filter(Boolean))];
    for(let i=0;i<C.length;i++){const g=parseGrid(rows,C[i]);const k=g?Object.keys(g.byDate).length:0;const sc=k*10-i;if(k>=3&&(!best||sc>best.sc))best={ym:C[i],rows,sc}}}return best}
async function impRead(src,file){let ym=S.month||curYm();let rows,sheets=[];
  if(src==='grid'){sheets=[file]}
  else if(src==='paste'||src==='text'){const t=src==='text'?file:$('#impPaste').value;if(!t.trim()){$('#impPaste')?.focus();return}sheets=[t.split(/\r?\n/).map(l=>l.split('\t'))]}
  else{const f=file||$('#impFile').files[0];if(!f)return;if(isImg(f)){$('#impFile')&&($('#impFile').value='');return ocrTable(f)}S.impName=f.name;if(/\.csv$/i.test(f.name)){const t=await f.text();sheets=[t.split(/\r?\n/).map(l=>l.split(','))]}else{if(!window.XLSX)await loadScript('https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js');const wb=XLSX.read(await f.arrayBuffer());
    sheets=wb.SheetNames.map(n=>XLSX.utils.sheet_to_json(wb.Sheets[n],{header:1,defval:null,raw:true}))}}
  const pk=pickYm(sheets);if(pk){ym=pk.ym;rows=pk.rows}else rows=sheets[0]||[];
  const g=parseGrid(rows,ym);if(!g){S.imp={ym,any:1,err:'이 파일에서 당직표 날짜 줄을 찾지 못했습니다. 첫 열에 날짜(1, 1일, 12/1, 2026-12-01 등)가 있고, 위쪽 한 줄에 당직 그룹 이름이 있는 「날짜별(전체 게시용)」 표여야 합니다. 월이 맞는지도 확인하세요.'};render();return}
  const sl=slots(ym).filter(s=>s.mode!=='turn');let MEM={};try{MEM=JSON.parse(localStorage.getItem('ocImpMap')||'{}')}catch{}g.heads.forEach(h=>{const k=normH(h.head),m=MEM[k];h.map=m&&(m==='skip'||sl.some(s=>s.id===m))?m:guessSlot(h.head,sl)});S.imp={ym,any:1,...g};S.month=ym;render();impCheck()}
function changeNotice(ym,A,B,wasPub){const sl=slots(ym),nm=v=>v?(pName(v)?.name||String(v)):'—',L=[];const first=!wasPub||!Object.values(A).some(r=>Object.keys(r||{}).some(k=>!isTurnId(k)));
  if(!first)for(const d of mDays(ym))for(const s of sl){if(s.mode==='turn')continue;const a=A[d]?.[s.id]||'',b=B[d]?.[s.id]||'';if(a!==b)L.push(fmtD(d)+' '+s.name.replace(/^인턴\s*/,'인턴 ')+': '+nm(a)+' → '+nm(b))}
  const y=ym.slice(0,4),m=+ym.slice(5),ver=S.sched[ym]?.ver;const url=pubCfg().url;
  const txt=first?'[수련교육부] '+y+'년 '+m+'월 당직표를 올렸습니다.\n병동에서는 간호스테이션 보안 QR로, 전공의·인턴은 앱에서 내 이름을 등록하면 내 당직을 바로 볼 수 있습니다.\n'+url
    :L.length?'[수련교육부] '+y+'년 '+m+'월 당직표 변경 안내'+(ver?' (ver.'+ver+')':'')+'\n'+L.slice(0,40).map(x=>'- '+x).join('\n')+(L.length>40?'\n- 외 '+(L.length-40)+'건':'')+'\n앱에서 바로 확인하세요. '+url:'';
  if(!txt)return '<p class="hint">이전에 올린 당직표와 달라진 칸이 없습니다.</p>';
  S.ntcTxt=txt;return '<div class="qntc"><div class="row" style="justify-content:space-between;align-items:center"><b>'+(first?'단체방 안내 문구':'바뀐 당직 '+L.length+'건 — 단체방 안내 문구')+'</b><button class="sm pri" id="ntcCopy">📋 복사</button></div><pre>'+esc(txt)+'</pre><p class="hint" style="margin:0">복사해서 수련교육부·병동 단체방에 붙여 넣으세요. 앱에 내 이름을 등록한 전공의는 앱을 열면 바뀐 자기 당직이 맨 위에 뜹니다.</p></div>'}
function quickHtml(){if(S.ocr?.kind==='table')return ocrTableHtml();const I=S.imp,Q=S.qRes;const drop='<label class="drop" for="impFile" id="qDrop"><b>📂 당직표 올리기 — 엑셀 · 사진 · 캡처</b><span>여기를 누르거나 엑셀 파일·당직표 사진을 끌어다 놓으세요</span><span class="hint">엑셀 표를 복사(Ctrl+C)하거나 화면을 캡처(Win+Shift+S)한 뒤 이 화면에서 Ctrl+V 해도 됩니다</span></label><input type="file" id="impFile" accept=".xlsx,.xls,.csv,image/*" hidden>';
  if(Q)return '<div class="panel qbox"><h3>당직표 올리기</h3><ul class="qprog">'+Q.steps.map(x=>'<li class="'+(x[0]?'good':'bad')+'">'+(x[0]?'✓ ':'✕ ')+esc(x[1])+'</li>').join('')+'</ul>'+(Q.extra||'')+'<div class="row" style="margin-top:8px"><button id="qDone">다른 달 올리기</button><a class="btnlink" href="'+esc(pubCfg().url)+'" target="_blank" rel="noopener">병동 화면 열어 보기</a></div></div>';
  if(!I)return '<div class="panel qbox"><h3>당직표 올리기 <span class="hint">— 수련교육부 게시용 엑셀 그대로</span></h3>'+drop+'</div>';
  if(I.err)return '<div class="panel qbox"><h3>당직표 올리기</h3><p class="bad">'+esc(I.err)+'</p>'+drop+'</div>';
  const ym=I.ym,sl=slots(ym),ppl=people(ym),dates=Object.keys(I.byDate).sort();let ok=0,tx=0,unk=new Set();
  for(const h of I.heads){if(!h.map||h.map==='skip')continue;const s=sl.find(x=>x.id===h.map);for(const d of dates){const v=I.byDate[d][h.c];if(v==null)continue;const m=matchName(v,s,ppl);if(m.skip)continue;if(m.id)ok++;else{tx++;if(m.unknown)unk.add(m.unknown)}}}
  const used=I.heads.filter(h=>h.map&&h.map!=='skip'),need=I.heads.filter(h=>h.map==='new');const[y,mo]=ym.split('-');const pub=!!S.sched[ym]?.pub;
  const opt=h=>'<select data-impmap="'+h.c+'" aria-label="'+esc(h.head)+' 연결"><option value="skip"'+(h.map==='skip'?' selected':'')+'>올리지 않음</option><option value="new"'+(h.map==='new'?' selected':'')+'>새 당직 그룹으로</option>'+sl.filter(s=>s.mode!=='turn').map(s=>'<option value="'+esc(s.id)+'"'+(s.id===h.map?' selected':'')+'>'+esc(s.name)+'</option>').join('')+'</select>';
  const cols=used.slice(0,6);const prev='<div class="scroll"><table class="stack qprev"><thead><tr><th>날짜</th>'+cols.map(h=>'<th>'+esc(sl.find(s=>s.id===h.map)?.name||h.head)+'</th>').join('')+'</tr></thead><tbody>'+dates.slice(0,3).map(d=>'<tr><td>'+esc(fmtD(d))+'</td>'+cols.map(h=>'<td>'+esc(I.byDate[d][h.c]||'')+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  return '<div class="panel qbox"><h3>당직표 올리기 <span class="hint">'+esc(S.impName||'붙여넣은 표')+'</span></h3>'+
   '<div class="qsum"><div class="qym"><b>'+y+'년 '+(+mo)+'월</b><span class="hint">자동으로 알아낸 달'+(pub?' · 이미 확정된 달 — 새 내용으로 바뀝니다':'')+'</span></div><ul>'+
   '<li class="good">✓ 날짜 '+dates.length+'일</li><li class="good">✓ 당직 그룹 '+used.length+'개 인식</li><li class="good">✓ 명단과 맞은 이름 '+ok+'칸</li>'+(tx?'<li>· 글자 그대로 넣을 칸 '+tx+(unk.size?' <span class="hint">(명단에 없음: '+esc([...unk].slice(0,6).join(', '))+(unk.size>6?' 외':'')+')</span>':'')+'</li>':'')+(need.length?'<li class="rulec">⚠ 처음 보는 열 '+need.length+'개 — 아래에서 확인</li>':'')+(I.warn?(I.warn.hard+I.warn.rule?'<li class="'+(I.warn.hard?'bad':'rulec')+'">⚠ 참고 점검: 전공의법 의심 '+I.warn.hard+'가지 · 병원 규칙 '+I.warn.rule+'가지 <span class="hint">(막지 않음)</span></li>':'<li class="good">✓ 연속 근무·휴식 규칙 위반 의심 없음</li>'):'<li class="hint">규칙 점검 중…</li>')+'</ul></div>'+(I.warn&&I.warn.list.length?'<details class="qwarn"><summary class="hint">의심 내용 보기</summary><ul class="issues">'+I.warn.list.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul></details>':'')+
   (need.length?'<div class="qneed">'+need.map(h=>'<div class="row"><b style="min-width:9em">「'+esc(h.head)+'」</b>'+opt(h)+'</div>').join('')+'<p class="hint" style="margin:4px 0 0">한 번 정하면 다음 달부터는 묻지 않습니다.</p></div>':'')+prev+
   '<div class="row" style="margin-top:10px"><button class="hot" id="qGo">병동에 올리기</button><button id="impClear">다른 파일</button><span class="hint">저장 → 확정 → 병동 화면 올리기를 한 번에 합니다</span></div>'+
   '<details style="margin-top:8px"><summary class="hint">열 짝 전체 보기·고치기</summary><div class="scroll"><table class="stack imptab"><thead><tr><th>엑셀 열</th><th>앱의 당직 그룹</th></tr></thead><tbody>'+I.heads.map(h=>'<tr><td>'+esc(h.head)+'</td><td>'+opt(h)+'</td></tr>').join('')+'</tbody></table></div></details></div>'}
function impHtml(){if(planA()&&staff())return setupHtml()+liveHtml()+remindHtml()+(S.imp?'':pendingHtml())+quickHtml();if(!planA()||!staff())return '';const ym=S.month||curYm();const I=S.imp?.ym===ym?S.imp:null;const sl=slots(ym);
  let body='';if(I?.err)body='<p class="bad">'+esc(I.err)+'</p>';
  else if(I){const ppl=people(ym);let ok=0,unk=new Set(),tx=0;const dates=Object.keys(I.byDate).sort();
    for(const h of I.heads){if(!h.map||h.map==='skip')continue;const s=sl.find(x=>x.id===h.map);for(const d of dates){const v=I.byDate[d][h.c];if(v==null)continue;const m=matchName(v,s,ppl);if(m.skip)continue;if(m.id)ok++;else if(m.unknown){unk.add(m.unknown);tx++}else tx++}}
    const opt=h=>'<select data-impmap="'+h.c+'" aria-label="'+esc(h.head)+' 연결"><option value="skip"'+(h.map==='skip'?' selected':'')+'>불러오지 않음</option><option value="new"'+(h.map==='new'?' selected':'')+'>새 당직 그룹 만들기</option>'+sl.filter(s=>s.mode!=='turn').map(s=>'<option value="'+esc(s.id)+'"'+(s.id===h.map?' selected':'')+'>'+esc(s.name)+'</option>').join('')+'</select>';
    body='<p style="margin:0 0 6px">날짜 <b>'+dates.length+'</b>일 · 당직 그룹 열 <b>'+I.heads.length+'</b>개 · 명단과 맞은 이름 <b class="good">'+ok+'</b>칸 · 글자 그대로 넣을 칸 <b>'+tx+'</b>'+(unk.size?' <span class="rulec">(명단에 없는 이름: '+esc([...unk].slice(0,12).join(', '))+(unk.size>12?' 외 '+(unk.size-12)+'명':'')+')</span>':'')+'</p>'+
      '<div class="scroll"><table class="stack imptab"><thead><tr><th>엑셀 열 이름</th><th>앱의 당직 그룹</th><th>첫 날짜 예시</th></tr></thead><tbody>'+I.heads.map(h=>'<tr><td><b>'+esc(h.head)+'</b></td><td>'+opt(h)+'</td><td class="hint">'+esc(dates.slice(0,3).map(d=>I.byDate[d][h.c]||'—').join(' · '))+'</td></tr>').join('')+'</tbody></table></div>'+
      '<div class="row" style="margin-top:8px"><button class="pri" id="impApply">'+esc(ym.replace('-','년 '))+'월 당직표로 저장</button><button id="impClear">취소</button><span class="hint">연결한 당직 그룹의 이 달 칸은 엑셀 내용으로 바뀝니다 (다른 그룹은 그대로).</span></div>'}
  return '<div class="panel" id="impBox"><h3 style="margin:0 0 6px">확정 당직표 올리기 <span class="hint">— 수련교육부가 게시하는 엑셀 그대로</span></h3>'+
   '<div class="row"><input type="file" id="impFile" accept=".xlsx,.xls,.csv,image/*" aria-label="당직표 엑셀 파일 또는 사진"><span class="hint">또는</span><textarea id="impPaste" rows="2" placeholder="엑셀에서 표를 복사해 여기에 붙여넣기 (Ctrl+V)" style="flex:1 1 260px"></textarea><button id="impPasteGo">붙여넣은 표 읽기</button></div>'+
   '<p class="hint" style="margin:6px 0 8px">날짜가 줄(1일~말일), 당직 그룹이 열인 「전체 게시용」 표를 읽습니다. 이름은 명단과 맞춰 연결하고, 명단에 없으면 글자 그대로 넣습니다. 위에서 고른 달('+esc(ym)+')로 들어갑니다.</p>'+body+'</div>'}
function planHtml(){const A=planA();return '<div class="panel" id="planBox"><h3 style="margin-top:0">운영 방식</h3><div class="row">'+
  '<button class="'+(A?'pri':'')+'" data-plan="A" aria-pressed="'+A+'">플랜 A — 확정 당직표만 올려 병동에서 보기</button><button class="'+(!A?'pri':'')+'" data-plan="B" aria-pressed="'+!A+'">플랜 B — 신청·자동 편성·과별 작성·점검까지</button></div>'+
  '<p class="hint" style="margin:8px 0 0">'+(A?'<b>플랜 A</b>: 수련교육부가 매달 확정 당직표 엑셀을 「월 당직표」에서 올리고 확정하면 병동·전공의가 봅니다. 자동 편성·신청·편성 규칙·통계 화면은 숨깁니다(자료는 지워지지 않음). 규칙 검사는 참고 경고로만 보입니다.':'<b>플랜 B</b>: 전공의 신청 → 과(레지던트)·수련교육부(인턴) 자동 편성 → 수련교육부 점검·확정까지 앱에서 합니다.')+'</p></div>'}
async function pubKey(pw,salt){const base=await crypto.subtle.importKey('raw',new TextEncoder().encode(pw),'PBKDF2',false,['deriveKey']);return crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:250000,hash:'SHA-256'},base,{name:'AES-GCM',length:256},false,['encrypt','decrypt'])}
async function pubEncrypt(obj,pw){const salt=crypto.getRandomValues(new Uint8Array(16)),iv=crypto.getRandomValues(new Uint8Array(12));const key=await pubKey(pw,salt);
  const ct=await crypto.subtle.encrypt({name:'AES-GCM',iv},key,new TextEncoder().encode(JSON.stringify(obj)));return{alg:'AES-GCM',kdf:'PBKDF2-SHA256',iter:250000,salt:b64e(salt),iv:b64e(iv),ct:b64e(ct)}}
