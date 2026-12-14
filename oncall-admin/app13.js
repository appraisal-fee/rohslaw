function noticeHtml(ym){const sc=S.sched[ym]||{},G=sc.gaps||[];
  return '<details class="panel staffonly" id="ntcBox"'+((S.ntcOpen??planA())?' open':'')+'><summary><b>'+(planA()?'📢 공지 · 인턴 없는 날':'게시 공지 · 인턴 공백·교육 일정')+'</b> <span class="hint">'+(sc.ver?'ver.'+sc.ver+' · '+fmtT(sc.verAt):'버전 없음')+' · 공백 '+G.length+'건</span></summary>'+
   '<div class="row ocrpick" style="margin:8px 0 0"><label class="btnlike" for="ntcImg">📷 공지 사진·캡처로 채우기</label><input type="file" id="ntcImg" accept="image/*" hidden><span class="hint">수련교육부 공지 사진을 고르거나, 캡처(Win+Shift+S) 후 아래 공지 칸을 누르고 Ctrl+V · 이 칸에 끌어다 놓아도 됩니다</span></div>'+ocrNoticeHtml()+
   '<label style="display:grid;gap:4px;margin:8px 0">게시 공지 <span class="hint">당직표 위·인쇄·엑셀·이미지에 함께 나갑니다</span><textarea id="ntcText" rows="4" style="width:100%">'+esc(sc.notice||'')+'</textarea></label>'+
   '<div class="row"><button class="sm" id="ntcSave">공지 저장</button><input id="ntcMemo" placeholder="버전 메모 (예: 근무 변동 x, 오타 수정)" style="flex:1 1 240px;min-height:36px"><button class="sm pri" id="ntcVer">새 버전으로 게시 (ver.'+((+sc.ver||0)+1)+')</button></div>'+
   '<h4 style="margin:14px 0 6px">인턴 없는 날 (간단 등록)</h4><div class="row"><input id="gDay" class="num" inputmode="numeric" placeholder="날짜 20261225" style="width:150px;min-height:36px" aria-label="날짜"><select id="gDayKind" aria-label="시간"><option value="all">종일 (08:00~다음 날 08:00)</option><option value="day">낮 (08:00~17:30)</option><option value="night">밤 (17:30~다음 날 08:00)</option></select><input id="gDayWhy" placeholder="사유 (예: 인턴 수료식)" style="flex:1 1 160px;min-height:36px"><input id="gDayMsg" placeholder="대신 연락 (예: 각 과 1년차에게 직접)" style="flex:1 1 200px;min-height:36px"><button class="sm pri" id="gDayAdd">추가</button></div><p class="hint" style="margin:4px 0 0">등록한 시간 동안 병동 「지금 당직」 맨 위에 주황색으로 안내가 뜨고, 당직표·기간 보기에도 나옵니다. 고친 뒤에는 위 「병동에 다시 올리기」를 누르세요.</p>'+
   '<h4 style="margin:14px 0 6px">'+(planA()?'시간을 직접 정해 등록':'인턴 공백·교육 일정')+'</h4>'+
   '<div class="row"><input id="gS" class="num" placeholder="시작 202608251800" style="width:170px;min-height:36px" aria-label="시작"><input id="gE" class="num" placeholder="끝 202608252100" style="width:170px;min-height:36px" aria-label="끝">'+
   '<select id="gWho" aria-label="대상"><option value="intern">인턴 전체</option><option value="ids">해당 인턴만</option><option value="slots">이 당직 그룹 없음</option></select>'+
   '<input id="gIds" placeholder="이름: 안재나, 안정은" style="flex:1 1 200px;min-height:36px" aria-label="해당 인턴"><select id="gSlots" aria-label="당직 그룹">'+slots(ym).filter(s=>s.dept==='인턴'&&s.mode!=='turn').map(s=>'<option value="'+esc(s.id)+'">'+esc(s.name)+'</option>').join('')+'</select></div>'+
   '<div class="row" style="margin-top:6px"><input id="gTitle" placeholder="사유 (예: 인턴 송별회·수료식, 의료원 임상교육)" style="flex:1 1 240px;min-height:36px"><input id="gCover" placeholder="안내 (예: 야간 당직인턴은 21시 이후 복귀)" style="flex:1 1 240px;min-height:36px"><button class="sm pri" id="gAdd">추가</button></div>'+
   '<ul class="issues" style="margin-top:8px">'+(G.map((g,i)=>'<li>'+esc(gapLine(g))+' <button class="sm" data-gdel="'+i+'">삭제</button></li>').join('')||'<li class="hint">등록된 공백·교육 일정이 없습니다.</li>')+'</ul>'+
   '<p class="hint" style="margin:6px 0 0">인턴 전체 공백이 당직 시간 전체를 덮으면 그 칸은 비워 두고(빈칸 경고 없음), 해당 인턴만의 교육 일정과 겹치는 당직·턴에는 그 사람을 넣지 않습니다. 병동 「지금 당직」에는 공백 시간 동안 안내가 뜹니다.</p></details>'}
async function schedMerge(ym,patch){const sc=S.sched[ym]||{ym,a:{}};await BE.merge('sched/'+ym,{ym,a:sc.a||{},...patch});S.sched[ym]={...sc,...patch}}
function personTableHtml(ym,cur){const sl=slots(ym),ws=wards(ym),days=mDays(ym),H=holSet(),a=S.sched[ym]?.a||{};const cols=cur==='전체'?sl:sl.filter(s=>(ws.find(w=>w.name===cur)?.slots||[]).includes(s.id)||(s.mode==='turn'&&(ws.find(w=>w.name===cur)?.slots||[]).includes(s.parent)));
  const ids=new Set(cols.flatMap(s=>pool(s,people(ym)).map(p=>p.id)));const ppl=people(ym).filter(p=>ids.has(p.id)).sort((x,y)=>(x.dept==='인턴'?0:1)-(y.dept==='인턴'?0:1)||(x.dept+rot(x)+x.name).localeCompare(y.dept+rot(y)+y.name,'ko'));const L=leaveMap(ym);
  let h='<thead><tr><th>이름</th>'+days.map(d=>'<th class="'+dayCls(d,H)+' pd">'+(+d.slice(8))+'<br><span class="hint">'+'일월화수목금토'[pd(d).getDay()]+'</span></th>').join('')+'<th class="n">당직</th></tr></thead><tbody>';
  for(const p of ppl){let n=0;h+='<tr><td><b>'+esc(p.name)+'</b><div class="hint">'+esc(p.dept==='인턴'?rot(p):p.dept)+'</div></td>'+days.map(d=>{const hit=cols.filter(s=>a[d]?.[s.id]===p.id);if(hit.some(s=>s.mode!=='turn'))n++;const lv=L[p.id]?.has(d);
      return '<td class="'+dayCls(d,H)+' pd'+(hit.some(s=>s.mode!=='turn')?' pduty':'')+'">'+(hit.map(s=>esc(slotCode(s))).join('<br>')||(lv?'<span class="hint">휴</span>':''))+'</td>'}).join('')+'<td class="n"><b>'+n+'</b></td></tr>'}
  return h+'</tbody>'}
function winState(ym,dept){const w=winOf(ym,dept);if(!w)return{st:'none'};const t=ymd(NOW());if(t<w.s)return{st:'before',w};if(t>w.e)return{st:'closed',w};return{st:'open',w,left:di(w.e)-di(t)}}
/* 한 사람·한 달의 신청 상태: 불가·희망 날짜, 제출 여부 */
function prefOf(pid,ym){const off=new Set(),want=new Set();let done=null;
  for(const q of S.reqs){if(q.pid!==pid||q.status!=='접수')continue;if(q.type==='신청 완료'){if(q.ym===ym)done=q;continue}if(!PREF_T.includes(q.type))continue;for(const d of q.dates||[])if(ymOf(d)===ym)(q.type==='당직 희망'?want:off).add(d)}
  return{off,want,done}}
function leaveOf(pid,ym){const ok=new Set(),wait=new Set();for(const q of S.reqs){if(q.pid!==pid||!LEAVE_T.includes(q.type))continue;for(const d of q.dates||[])if(ymOf(d)===ym){if(q.status==='승인')ok.add(d);else if(q.status==='신청')wait.add(d)}}
  for(const d of leaveMap(ym)[pid]||[])ok.add(d);return{ok,wait}}
async function savePref(p,ym,off,want,by){const now=Date.now(),base={pid:p.id,name:p.name,dept:p.dept,ym,reason:'',at:now,by:by||p.id};
  for(const q of S.reqs.filter(q=>q.pid===p.id&&q.status==='접수'&&PREF_T.includes(q.type)&&!String(q.id).startsWith(PFX)&&(q.dates||[]).some(d=>ymOf(d)===ym))){
    const rest=q.dates.filter(d=>ymOf(d)!==ym);await BE.set('reqs/'+q.id,rest.length?{...q,dept:p.dept,dates:rest}:{...q,dept:p.dept,status:'취소',at2:now})}
  const put=async(k,type,dates)=>BE.set('reqs/'+PFX+p.id+'_'+ym+'_'+k,{...base,id:PFX+p.id+'_'+ym+'_'+k,type,dates:[...dates].sort(),status:dates.size||k==='done'?'접수':'취소'});
  await put('off','당직 불가 희망',off);await put('want','당직 희망',want);await put('done','신청 완료',new Set())}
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
