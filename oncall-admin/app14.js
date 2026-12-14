/* 전공의 「내 당직」: 다음 달 달력에서 눌러 신청 */
function myReqHtml(){const me=S.me;if(me?.role!=='res')return '';const p=pName(me.pid);if(!p)return '';const ym=S.rqYm||(S.rqYm=shiftYm(ymOf(ymd(NOW())),1));const[y,m]=ym.split('-');
  const st=winState(ym,p.dept),pub=!!S.sched[ym]?.pub,lock=pub||st.st==='before'||st.st==='closed';const P=prefOf(p.id,ym),Lv=leaveOf(p.id,ym);
  const D=S.rqDraft?.[ym]||(S.rqDraft={...(S.rqDraft||{}),[ym]:{off:new Set(P.off),want:new Set(P.want),dirty:false}})[ym];const max=offMaxOf(p),H=holSet();const U=unmetFor(ym,p.id);
  const days=mDays(ym),first=pd(days[0]).getDay();let h='<thead><tr>'+[...'일월화수목금토'].map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody><tr>'+'<td></td>'.repeat(first);
  days.forEach((d,i)=>{const lv=Lv.ok.has(d)?'휴가':Lv.wait.has(d)?'휴가 신청':'',k=D.off.has(d)?'off':D.want.has(d)?'want':'';const un=U[d];
    h+='<td class="rqd '+dayCls(d,H)+(k?' rq-'+k:'')+(lv?' rq-lv':'')+'"><button class="rqbtn" data-rqday="'+d+'"'+(lock||lv?' disabled':'')+' aria-label="'+esc(fmtD(d)+' '+(lv||(k==='off'?'당직 불가':k==='want'?'당직 희망':'신청 없음')))+'"><span class="num">'+(+d.slice(8))+'</span><small>'+(lv||(k==='off'?'불가':k==='want'?'희망':''))+'</small>'+(un?'<small class="bad">반영 못 함</small>':'')+'</button></td>';
    if((first+i)%7===6&&i<days.length-1)h+='</tr><tr>'});
  h+='</tr></tbody>';
  const msg=pub?'확정된 달입니다. 바꿀 일이 있으면 의국장(인턴은 수련교육부)에게 말씀하세요.':st.st==='before'?'신청 기간이 아직 시작되지 않았습니다.':st.st==='closed'?'신청이 마감되었습니다. 바꿀 일이 있으면 의국장(인턴은 수련교육부)에게 말씀하세요.':'날짜를 누를 때마다 <b class="rq-offt">불가</b> → <b class="rq-wantt">희망</b> → 지움 순서로 바뀝니다. 다 고른 뒤 「신청 저장」을 누르세요.';
  return '<div class="panel" id="myReqBox"><div class="row" style="margin:0 0 6px"><h3 style="margin:0;flex:1">당직 신청 <span class="hint">— '+esc(p.dept==='인턴'?'인턴':p.dept)+'</span></h3><button class="sm" id="rqPrev" aria-label="이전 달">◀</button><b class="num" style="min-width:90px;text-align:center">'+y+'. '+m+'.</b><button class="sm" id="rqNext" aria-label="다음 달">▶</button></div>'+
   '<p style="margin:0 0 4px"><b>'+esc(winTxt(ym,p.dept))+'</b>'+(P.done?' · <span class="good">제출함 '+esc(fmtT(P.done.at))+'</span>':' · <span class="rulec">아직 제출 안 함</span>')+'</p>'+
   '<p class="hint" style="margin:0 0 8px">'+msg+' 불가는 한 달 <b>'+max+'일</b>까지(지금 <b class="num'+(D.off.size>max?' bad':'')+'">'+D.off.size+'</b>일) · 희망 <b class="num">'+D.want.size+'</b>일. 휴가는 아래 「휴가·연차·공가」로 따로 신청합니다.</p>'+
   '<div class="scroll"><table class="cal rqcal">'+h+'</table></div>'+
   (lock?'':'<div class="row" style="margin-top:8px"><button class="pri" id="rqSave"'+(D.off.size>max?' disabled':'')+'>신청 저장'+(D.dirty?' (바뀐 내용 있음)':'')+'</button><button id="rqNone">이달은 신청할 것 없음</button><span class="hint" id="rqSaveMsg"></span></div>')+
   (Object.keys(U).length?'<ul class="issues" style="margin-top:8px">'+Object.entries(U).map(([d,x])=>'<li><b class="num">'+esc(fmtD(d))+'</b> '+esc(x.kind)+' 반영 못 함 — '+esc(x.why)+'</li>').join('')+'</ul>':'')+'</div>'}
/* 의국장(과 당직 담당)·수련교육부: 우리 과 신청 현황 */
function reqDept(){return isDept()?S.me.ward:staff()&&S.grp&&S.grp!=='전체'?S.grp:''}
function deptPeople(ym,dept){const sl=slots(ym).filter(s=>s.dept===dept&&s.mode==='auto');const ids=new Set(sl.flatMap(s=>pool(s,people(ym)).map(p=>p.id)));return people(ym).filter(p=>p.dept===dept&&(ids.has(p.id)||!sl.length)).sort((a,b)=>(+yr(b)||0)-(+yr(a)||0)||(rot(a)+a.name).localeCompare(rot(b)+b.name,'ko'))}
function reqBoardHtml(ym){const dept=reqDept();if(!dept||planA())return '';if(!(isDept()||staff()))return '';const ppl=deptPeople(ym,dept);if(!ppl.length)return '';
  const days=mDays(ym),H=holSet(),pub=!!S.sched[ym]?.pub,w=winOf(ym,dept),st=winState(ym,dept);const need=slots(ym).filter(s=>s.dept===dept&&s.mode==='auto').length||1;const U=unmetAll(ym);
  const rows=ppl.map(p=>({p,P:prefOf(p.id,ym),L:leaveOf(p.id,ym),max:offMaxOf(p)}));const sub=rows.filter(r=>r.P.done).length;
  let h='<thead><tr><th>이름</th><th class="n">제출</th><th class="n">불가</th>'+days.map(d=>'<th class="'+dayCls(d,H)+' pd">'+(+d.slice(8))+'<br><span class="hint">'+'일월화수목금토'[pd(d).getDay()]+'</span></th>').join('')+'</tr></thead><tbody>';
  for(const r of rows){const{p,P,L}=r;h+='<tr><td><b>'+esc(p.name)+'</b><div class="hint">'+esc(p.dept==='인턴'?rot(p):(yr(p)?p.year+'년차':''))+'</div></td><td class="n">'+(P.done?'<span class="good">✓</span>':'<span class="rulec">—</span>')+'</td><td class="n'+(P.off.size>r.max?' bad':'')+'">'+P.off.size+'/'+r.max+'</td>'+
    days.map(d=>{const lv=L.ok.has(d)?'휴':L.wait.has(d)?'휴?':'',k=P.off.has(d)?'불':P.want.has(d)?'희':'';const un=U[p.id+'|'+d];
      return '<td class="pd '+dayCls(d,H)+(lv?' rq-lv':k==='불'?' rq-off':k==='희'?' rq-want':'')+(un?' rq-un':'')+'">'+(pub||lv?(lv||k):'<button class="rqcell" data-rqp="'+esc(p.id)+'" data-rqd="'+d+'" aria-label="'+esc(p.name+' '+fmtD(d)+' '+(k||'신청 없음'))+'"'+(un?' title="'+esc(un.kind+' 반영 못 함 — '+un.why)+'"':'')+'>'+(k||'·')+'</button>')+'</td>'}).join('')+'</tr>'}
  const avail=days.map(d=>ppl.length-rows.filter(r=>r.L.ok.has(d)||r.P.off.has(d)).length);
  h+='<tr class="rqsum"><td><b>가능 인원</b></td><td></td><td></td>'+avail.map((n,i)=>'<td class="pd n'+(n<need?' bad':n<need*2?' rulec':'')+'" title="'+esc(fmtD(days[i])+' 당직 가능 '+n+'명')+'"><b>'+n+'</b></td>').join('')+'</tr>';
  const crowd=days.filter((d,i)=>avail[i]<need*2);const miss=rows.filter(r=>!r.P.done).map(r=>r.p.name);const url=location.origin+location.pathname;const[y,m]=ym.split('-');
  const ann='['+dept+'] '+y+'년 '+(+m)+'월 당직 신청'+(w?': '+fmtD(w.s)+' ~ '+fmtD(w.e)+'까지':'')+' 앱 「내 당직·신청」에서 날짜를 눌러 당직 불가·희망일을 신청해 주세요. 휴가는 같은 화면에서 따로 신청합니다. '+url;
  return '<details class="panel" id="rqBoard"'+(S.rqbOpen!==false?' open':'')+'><summary><b>'+esc(dept)+' 당직 신청 현황</b> <span class="hint">제출 '+sub+'/'+rows.length+'명 · '+esc(winTxt(ym,dept))+'</span></summary>'+
   '<div class="row" style="margin:8px 0"><span>신청 기간</span><input id="rwS" class="num" value="'+esc(w?w.s.replace(/-/g,''):'')+'" placeholder="시작 20261210" style="width:130px;min-height:36px" aria-label="신청 시작일"><span>~</span><input id="rwE" class="num" value="'+esc(w?w.e.replace(/-/g,''):'')+'" placeholder="마감 20261215" style="width:130px;min-height:36px" aria-label="신청 마감일"><button class="sm pri" id="rwSave">'+(w?'기간 바꾸기':'신청 받기 시작')+'</button>'+(w?'<button class="sm" id="rwDel">기간 없애기</button>':'')+'<button class="sm" id="rwCopy">안내 문구 복사</button></div>'+
   '<p class="hint" style="margin:0 0 8px">안내 문구를 과 단체방에 붙여 넣으세요. 전공의가 앱에서 고른 날은 바로 이 표에 들어옵니다. 카톡·말로 받은 신청은 칸을 눌러 <b>불</b> → <b>희</b> → 지움으로 대신 넣습니다. 숫자가 주황·빨강인 날은 가능 인원이 모자랍니다.</p>'+
   (miss.length?'<p style="margin:0 0 6px"><span class="rulec">미제출 '+miss.length+'명:</span> '+esc(miss.join(', '))+'</p>':'<p class="good" style="margin:0 0 6px">모두 제출했습니다.</p>')+
   (crowd.length?'<p style="margin:0 0 6px"><span class="bad">불가·휴가가 몰린 날:</span> '+esc(crowd.map(fmtD).join(', '))+'</p>':'')+
   '<textarea id="rwAnn" hidden>'+esc(ann)+'</textarea><div class="scroll"><table class="ptab rqtab">'+h+'</tbody></table></div><p class="hint" style="margin:6px 0 0">휴 = 승인된 휴가 · 휴? = 승인 대기 휴가 · 빨간 테두리 = 편성에 반영하지 못한 신청 (칸에 손을 대면 이유가 보입니다)</p></details>'}
/* ---------- 편성 뒤 반영하지 못한 신청과 이유 ---------- */
function unmetAll(ym){const a=S.sched[ym]?.a;if(!a)return {};const out={},all=slots(ym),ppl=people(ym),byId=Object.fromEntries(ppl.map(p=>[p.id,p])),L=leaveMap(ym),P=prefMap(ym),G=gapsOf(ym);
  const on=(pid,d)=>DV(a[d]||S.sched[ymOf(d)]?.a?.[d]||{}).includes(pid);const slotOf=(pid,d)=>Object.entries(a[d]||{}).find(([k,v])=>v===pid&&!isTurnId(k))?.[0];
  for(const[pid,ds]of Object.entries(P.off))for(const d of ds){const sid=slotOf(pid,d);if(!sid)continue;const s=all.find(x=>x.id===sid);if(!s||s.mode!=='auto')continue;
    const W=dutyWin(s,d);const alt=pool(s,ppl).filter(q=>q.id!==pid&&!L[q.id]?.has(d)&&!P.off[q.id]?.has(d)&&!on(q.id,add(d,-1))&&!on(q.id,add(d,1))&&!on(q.id,d)&&!gapPersonal(G,q,W[0],W[1]).length);
    out[pid+'|'+d]={kind:'당직 불가',why:alt.length?'대신 설 수 있는 '+alt.length+'명도 주 횟수·간격·형평 규칙에 걸려 배정했습니다':'그날 대신 설 사람이 없습니다 (휴가·불가·앞뒤 당직)'}}
  for(const[pid,ds]of Object.entries(P.want))for(const d of ds){if(on(pid,d))continue;const p=byId[pid];if(!p)continue;let why;
    const sls=all.filter(s=>s.mode==='auto'&&pool(s,ppl).some(q=>q.id===pid));const takers=sls.map(s=>a[d]?.[s.id]).filter(v=>v&&P.want[v]?.has(d));
    if(L[pid]?.has(d))why='휴가인 날입니다';else if(on(pid,add(d,-1))||on(pid,add(d,1)))why='앞뒤 날 당직과 붙어 휴식 규칙(10시간)에 걸립니다';else if(takers.length)why='같은 날 희망한 '+takers.map(v=>byId[v]?.name||v).join('·')+'에게 배정했습니다';else why='한 달 당직 횟수·형평을 맞추느라 다른 사람에게 배정했습니다';
    out[pid+'|'+d]={kind:'당직 희망',why}}
  return out}
function unmetFor(ym,pid){const A=unmetAll(ym),o={};for(const[k,v]of Object.entries(A)){const[p,d]=k.split('|');if(p===pid)o[d]=v}return o}
function unmetHtml(ym){if(planA())return '';const dept=reqDept();const A=unmetAll(ym);const ppl=Object.fromEntries(people(ym).map(p=>[p.id,p]));
  const L=Object.entries(A).filter(([k])=>{const p=ppl[k.split('|')[0]];return p&&(!dept||p.dept===dept||(S.grp==='전체'&&staff()))}).sort((x,y)=>x[0].split('|')[1]<y[0].split('|')[1]?-1:1);if(!L.length)return '';
  return '<div class="panel"><h3 style="margin:0 0 6px">반영하지 못한 신청 <span class="hint">'+L.length+'건 — 바꾸려면 칸을 직접 고치거나 당직 교환으로</span></h3><ul class="issues">'+L.map(([k,v])=>{const[pid,d]=k.split('|');return '<li><b>'+esc(ppl[pid].name)+'</b> <span class="num">'+esc(fmtD(d))+'</span> '+esc(v.kind)+' — '+esc(v.why)+'</li>'}).join('')+'</ul></div>'}
function confirmOnce(btn,txt){if(btn.dataset.arm==='1')return true;btn.dataset.arm='1';btn.textContent='!';btn.title=txt;alertMsg(txt.replace(' — 한 번 더','')+'. 넣으려면 한 번 더 누르세요.');return false}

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
    const TW=structuredClone(S.sched[ym]?.tw||{});for(const h of I.heads){if(!h.map||h.map==='skip'||h.map==='new')continue;const s=all.find(x=>x.id===h.map);for(const d of mDays(ym)){(a[d]??={});delete a[d][h.map];if(TW[d])delete TW[d][h.map];const v=I.byDate[d]?.[h.c];if(v==null)continue;const m=matchName(v,s,ppl);if(m.skip)continue;{const tw=String(v).match(/\((\d{2})~(\d{2})\)/);if(tw)(TW[d]??={})[h.map]=[tw[1]+':00',tw[2]+':00']}a[d][h.map]=(s?.mode==='auto'||s?.mode==='turn')&&m.id?m.id:(m.id&&s?.mode!=='auto'?(m.text||m.name):m.text);n++}}
    if(opt.dry)return{a,n};
    try{const MEM=JSON.parse(localStorage.getItem('ocImpMap')||'{}');for(const h of I.heads)if(h.map)MEM[normH(h.head)]=h.map;localStorage.setItem('ocImpMap',JSON.stringify(MEM))}catch{}
    await setSched(ym,a,opt.pub?{pub:true,appr:{st:'승인',okBy:S.me.id,okName:S.me.name||S.me.id,okAt:Date.now(),note:'게시용 당직표 올리기'}}:undefined);
    {const X=I.extra,patch={tw:TW};if(X){patch.gaps=[...(S.sched[ym]?.gaps||[]).filter(g=>g.src!=='imp'),...X.gaps.filter(g=>g.s.startsWith(ym))];const cur=S.sched[ym]?.notice||'';const add2n=X.notes.filter(n=>!cur.includes(n));if(add2n.length)patch.notice=(cur?cur.trim()+'\n':'')+add2n.join('\n')}await schedMerge(ym,patch)}logAct(ym+' 확정 당직표 엑셀 불러오기 ('+n+'칸'+(add2.length?', 새 당직 그룹 '+add2.length+'개':'')+')');return{n,add2}}
function ymHint(rows){const now=ymOf(ymd(NOW()));for(const r of rows.slice(0,8))for(const v of r){const t=String(v??'');let m=t.match(/(20\d\d)\s*[년.\-/]\s*(\d{1,2})\s*월?/);if(m&&+m[2]>=1&&+m[2]<=12)return m[1]+'-'+pad(+m[2]);m=t.match(/(^|[^\d])(\d{1,2})\s*월/);if(m&&+m[2]>=1&&+m[2]<=12){const c=[shiftYm(now,-1),now,shiftYm(now,1),shiftYm(now,2)].find(x=>+x.slice(5)===+m[2]);if(c)return c}}return null}
function pickYm(sheets){const now=ymOf(ymd(NOW()));let best=null;for(const rows of sheets){const h=ymHint(rows);const C=[...new Set([h,S.month,shiftYm(now,1),now,shiftYm(now,-1),shiftYm(now,2)].filter(Boolean))];
    for(let i=0;i<C.length;i++){const g=parseGrid(rows,C[i]);const k=g?Object.keys(g.byDate).length:0;const sc=k*10-i;if(k>=3&&(!best||sc>best.sc))best={ym:C[i],rows,sc}}}return best}
