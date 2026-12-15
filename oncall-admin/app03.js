function renderNow(){const{date,phase}=dutyNow(),r=cfg().rules,ym=ymOf(date);watch('sched/'+ym);const H2=handover();if(H2){watch('sched/'+ymOf(add(ymd(NOW()),-1)));watch('sched/'+ymOf(ymd(NOW())))}
  const sl=slots(ym),ws=wards(ym);if(!S.ward||(S.ward!=='전체'&&!ws.some(w=>w.name===S.ward)))S.ward=(ws.some(w=>w.name===S.me?.ward)?S.me.ward:null)||LS.get('ward')||ws[0]?.name||'전체';
  if(S.ward!=='전체'&&!ws.some(w=>w.name===S.ward))S.ward=ws[0]?.name||'전체';
  $('#wardChips').innerHTML=[...ws.map(w=>w.name),'전체'].map(n=>'<button class="chip" data-ward="'+esc(n)+'" aria-pressed="'+(n===S.ward)+'">'+esc(n)+'</button>').join('');
  const SH=shiftList();S.shift??=LS.get('shift')||'지금';if(S.shift!=='지금'&&!SH.some(x=>x.name===S.shift))S.shift='지금';
  $('#shiftChips').innerHTML=[{name:'지금'},...SH].map(x=>'<button class="chip" data-shift="'+esc(x.name)+'" aria-pressed="'+(x.name===S.shift)+'">'+esc(x.name)+(x.start?' <span class="num" style="font-weight:500">'+x.start+'~'+x.end+'</span>':'')+'</button>').join('');
  $('#shDate').hidden=S.shift==='지금';
  if(S.shift!=='지금'){const sh=SH.find(x=>x.name===S.shift);const dd=normDate($('#shDate').value)||ymd(NOW());if(document.activeElement!==$('#shDate'))$('#shDate').value=dd.replaceAll('-','');
    [add(dd,-1),dd,add(dd,1)].forEach(x=>watch('sched/'+ymOf(x)));const{sl,list:l0,q}=nowSlotsFor(ymOf(dd));let list=l0;if(q)list=sl.filter(s=>qHit(s.name+' '+s.dept+' '+s.sub,q));
    $('#nowTitle').textContent=fmtD(dd)+' '+sh.name+' 근무 ('+sh.start+' ~ '+(toMin(sh.end)<=toMin(sh.start)?'익일 ':'')+sh.end+') 동안의 당직';
    const groups={};for(const s of list)(groups[s.dept]??=[]).push(s);
    $('#nowBoard').innerHTML=list.length?Object.entries(groups).map(([d,ss])=>'<div class="grp"><h3 style="margin:0 0 8px">'+esc(d)+'</h3><div class="board">'+ss.sort((x,y)=>x.level-y.level).map(s=>'<div class="tag'+(+s.level>1?' l2':'')+'"><div class="slot"><span>'+esc(s.name)+'</span><span class="lv">'+LV(s.level)+'</span></div>'+shiftSegments(s,dd,sh).map(e=>blockHtml(s,e)).join('')+'</div>').join('')+'</div></div>').join(''):'<p class="banner">이 병동에 연결된 당직 그룹이 없습니다.</p>';
    $('#nowNote').textContent='근무조 시간 동안 연락할 당직 의사를 시간대 순서로 보여 줍니다. 「지금」을 누르면 현재 시각 기준으로 돌아갑니다.';return}
  $('#nowTitle').textContent=H2?'교대 시간 — '+fmtD(ymd(NOW()))+' '+H2.at+' 전후 '+r.handMin+'분':(phase==='day'?'오늘 밤 당직 ':'지금 당직 ')+fmtD(date)+' '+(isHol(date)?r.dayStart:nsOf(date))+' ~ '+fmtD(add(date,1))+' '+r.dayStart;
  const q=$('#q').value.trim();let list=S.ward==='전체'?sl:sl.filter(s=>(ws.find(w=>w.name===S.ward)?.slots||[]).includes(s.id));
  if(q)list=sl.filter(s=>qHit(s.name+' '+s.dept+' '+s.sub+' '+(pName(dutyOf(date,s.id))?.name||'')+' '+dutyOf(date,s.id),q));
  const groups={};for(const s of list)(groups[s.dept]??=[]).push(s);
  $('#nowTl').innerHTML=admTlHtml(Object.values(groups).flatMap(ss=>[...ss].sort((x,y)=>x.level-y.level)));
  $('#nowBoard').innerHTML=list.length?Object.entries(groups).map(([d,ss])=>'<div class="grp"><h3 style="margin:0 0 8px">'+esc(d)+'</h3><div class="board">'+ss.sort((x,y)=>x.level-y.level).map(s=>tagHtml(s,date,H2)).join('')+'</div></div>').join(''):'<p class="banner">이 병동에 연결된 당직 그룹이 없습니다. 관리자가 설정에서 연결합니다.</p>';
  $('#nowNote').textContent=H2?'교대 전후 '+r.handMin+'분 동안은 교대 전·후 의사를 함께 보여 줍니다. 인계가 끝났는지 모르면 교대 후 의사에게 먼저 연락하세요.':phase==='day'?'지금은 평일 정규 근무시간입니다. 우선 담당 주치의·의국으로 연락하고, '+r.nightStart+'부터는 위 당직 의사에게 연락합니다.':'연락한 뒤 「연락함」을 누르면 기록되고, '+r.escMin+'분 안에 응답이 없으면 다음 단계 연락처를 안내합니다. 당직은 '+r.dayStart+'에 교대합니다.'}
function myDuties(pid,from){const out=[];for(const m of [ymOf(from),shiftYm(ymOf(from),1)]){watch('sched/'+m);const a=S.sched[m]?.a||{};for(const d of mDays(m))if(d>=from)for(const s of slots(m))if(a[d]?.[s.id]===pid)out.push({d,s,pub:S.sched[m]?.pub})}return out}
function renderMine(){const me=S.me;if(me?.role!=='res')return;renderMyCal();$('#myReqWrap').innerHTML=myReqHtml();const today=ymd(NOW()),r=cfg().rules;$('#mineTitle').textContent=me.name+' 선생님 당직';
  const rows=myDuties(me.pid,today);
  $('#mineDuty').innerHTML=rows.length?rows.map(x=>'<div class="tag"><div class="slot"><span>'+esc(x.s.name)+(x.pub?'':'<span class="draft">임시</span>')+'</span><span class="lv">'+(isHol(x.d)?'주말·공휴일 24시간':'평일 야간')+'</span></div><div class="who-n num">'+esc(fmtD(x.d))+'</div><div class="meta">'+(isHol(x.d)?r.dayStart:nsOf(x.d))+' ~ 다음 날 '+r.dayStart+' · 다음 날 쉼</div><div class="tel"><button data-swapopen="'+x.d+'|'+esc(x.s.id)+'">교환·양도 신청</button></div></div>').join(''):'<p class="banner">앞으로 잡힌 당직이 없습니다.</p>';
  // 교환 폼
  const f=$('#swapForm');f.hidden=!S.swapFor;if(S.swapFor){const[d,sid]=S.swapFor.split('|');const s=slots(ymOf(d)).find(x=>x.id===sid);$('#swapTitle').textContent=fmtD(d)+' '+(s?.name||'')+' 교환·양도';
    const mates=s?pool(s,people(ymOf(d))).filter(p=>p.id!==me.pid):[];const cur=$('#swTo').value;
    $('#swTo').innerHTML=mates.map(p=>'<option value="'+esc(p.id)+'"'+(p.id===cur?' selected':'')+'>'+esc(p.name)+(yr(p)?' '+p.year+'년차':' '+rot(p))+'</option>').join('')||'<option value="">같은 당직 대상자가 없습니다</option>';
    const to=$('#swTo').value,kind=$('#swKind').value;$('#swDate2').hidden=kind!=='맞교환';
    const theirs=to?myDuties(to,today).filter(x=>x.s.id===sid):[];const c2=$('#swDate2').value;$('#swDate2').innerHTML=theirs.map(x=>'<option value="'+x.d+'"'+(x.d===c2?' selected':'')+'>'+esc(fmtD(x.d))+' (상대 당직)</option>').join('')||'<option value="">상대의 같은 당직이 없습니다</option>'}
  const sw=Object.values(S.swaps).filter(x=>x.from===me.pid||x.to===me.pid).sort((a,b)=>b.at-a.at);
  $('#mySwaps').innerHTML='<thead><tr><th>신청일</th><th>내용</th><th>상태</th><th></th></tr></thead><tbody>'+(sw.map(x=>{const mine=x.from===me.pid;const other=pName(mine?x.to:x.from);const sn=slots(ymOf(x.date)).find(s=>s.id===x.slotId)?.name||'';
    const txt=(mine?'보냄 → ':'받음 ← ')+(other?.name||'')+' · '+sn+' · '+fmtD(x.date)+(x.kind==='맞교환'&&x.date2?' ↔ '+fmtD(x.date2):' 대신 서기');
    const act=x.status==='상대 동의 대기'?(mine?'<button class="sm" data-swcancel="'+esc(x.id)+'">취소</button>':'<button class="sm pri" data-swagree="'+esc(x.id)+'">동의</button> <button class="sm" data-swrefuse="'+esc(x.id)+'">거절</button>'):(x.status==='승인 대기'&&mine?'<button class="sm" data-swcancel="'+esc(x.id)+'">취소</button>':'');
    return '<tr><td class="num">'+fmtT(x.at)+'</td><td>'+esc(txt)+'</td><td class="'+stCls(x.status)+'">'+esc(x.status)+'</td><td>'+act+'</td></tr>'}).join('')||'<tr><td colspan="4" class="hint">교환 신청이 없습니다.</td></tr>')+'</tbody>';
  const mine=S.reqs.filter(q=>q.pid===me.pid&&q.type!=='신청 완료'&&!(q.status==='취소'&&String(q.id).startsWith(PFX))).sort((a,b)=>b.at-a.at);const TY=tyOf(ymOf(today)),tyS=TY+'-03-01',tyE=(TY+1)+'-02-29';
  const used=mine.filter(q=>q.status==='승인'&&q.type==='연차').reduce((n,q)=>n+q.dates.filter(d=>d>=tyS&&d<=tyE).length,0);
  $('#rqMsg').innerHTML=TY+' 수련연도(3월~) 승인된 연차 <b class="num">'+used+'</b>일 · 「당직 불가 희망」은 한 달 '+r.prefOffMax+'일까지, 승인 없이 편성에 반영합니다(꼭 지켜지는 것은 아님). 날짜는 20261224처럼 숫자만 넣어도 됩니다.';
  $('#rqTable').innerHTML='<thead><tr><th>신청일</th><th>종류</th><th>날짜</th><th>사유</th><th>상태</th><th></th></tr></thead><tbody>'+(mine.map(q=>'<tr><td class="num">'+fmtT(q.at)+'</td><td>'+esc(q.type+(q.sub?' · '+q.sub:''))+'</td><td>'+esc(q.dates.map(fmtD).join(', '))+'</td><td>'+esc(q.reason||'')+'</td><td class="'+stCls(q.status)+'">'+esc(q.status)+'</td><td>'+(/신청|접수/.test(q.status)?'<button class="sm" data-rqcancel="'+esc(q.id)+'">취소</button>':'')+'</td></tr>').join('')||'<tr><td colspan="6" class="hint">신청 내역이 없습니다.</td></tr>')+'</tbody>'}

/* 월 당직표 */
function renderMonth(){const ym=S.month||(S.month=curYm());['sched/'+ym,'sched/'+shiftYm(ym,-1),'sched/'+shiftYm(ym,1),'leave/'+ym].forEach(watch);for(let m=1;m<=12;m++)watch('sched/'+ym.slice(0,4)+'-'+pad(m));
  const[y,m]=ym.split('-');$('#mLabel').textContent=y+'. '+m+'.';const sc=S.sched[ym],H=holSet(),ppl=people(ym),sl=slots(ym),byId=Object.fromEntries(ppl.map(p=>[p.id,p]));
  const grps=isDept()?[S.me.ward]:['인턴',...new Set(sl.filter(s=>s.dept!=='인턴').map(s=>s.dept)),'전체'];if(!grps.includes(S.grp))S.grp=grps[0];
  $('#grpChips').innerHTML=grps.map(g=>'<button class="chip" data-grp="'+esc(g)+'" aria-pressed="'+(g===S.grp)+'">'+esc(g)+'</button>').join('');
  {const f=feasibility(ym).filter(x=>x.st!=='ok');$('#feasSum').innerHTML=f.length?'<b class="rulec">편성 전 점검:</b> '+f.map(x=>'<span class="'+(x.st==='bad'?'bad':'rulec')+'">'+esc(x.s.name)+'</span>').join(', ')+' — 인원 대비 규칙이 빡빡합니다. <a href="#rules">편성 규칙</a>에서 자세히 보기':'<span class="good">편성 전 점검: 모든 당직 그룹이 규칙대로 편성 가능합니다.</span>'}
  renderAppr(ym,sc);renderNtf(ym);renderActual(ym);renderEquity(ym);renderDeptPanel(ym);if(document.activeElement?.id!=='impPaste')$('#impWrap').innerHTML=impHtml();if(!$('#pubWrap').contains(document.activeElement))$('#pubWrap').innerHTML=pubHtml();if(planA()&&staff()&&!S.pubMLoading){S.pubMLoading=1;pubMonths().then(L=>{S.pubM=L;S.pubMLoading=0;const el=$('#pubWrap');if(el&&!el.contains(document.activeElement))el.innerHTML=pubHtml()})}$('#reqWrap').innerHTML=reqBoardHtml(ym);$('#unmetWrap').innerHTML=unmetHtml(ym)+statAHtml(ym);if(!$('#ntcWrap').contains(document.activeElement))$('#ntcWrap').innerHTML=noticeHtml(ym);if(!document.activeElement?.closest?.('#spPanel'))renderSpecial(ym);
  const cols=S.grp==='전체'?sl:sl.filter(s=>s.dept===S.grp);const res=validate(ym);const bad=new Set(res.issues.filter(i=>i.d&&i.pid&&i.hard).map(i=>i.d+'|'+i.pid)),rul=new Set(res.issues.filter(i=>i.d&&i.pid&&i.rule).map(i=>i.d+'|'+i.pid)),prf=new Set(res.issues.filter(i=>i.pref).map(i=>i.d+'|'+i.pid));const L=leaveMap(ym),P=prefMap(ym);
  const CM=chgMap(ym);let h='<thead><tr><th>날짜</th>'+cols.map(s=>'<th class="thty ty-'+(s.dept==='인턴'?slotType(s):'duty')+'">'+esc(s.name)+'</th>').join('')+'</tr></thead><tbody>';
  for(const d of mDays(ym)){h+='<tr class="'+dayCls(d,H)+'"><td class="num">'+fmtD(d)+'</td>';
    for(const s of cols){const v=sc?.a?.[d]?.[s.id]||'';const chg=CM[d+'|'+s.id];const cls=chg&&!bad.has(d+'|'+v)?' class="cellchg" title="'+esc(chg.map(histTxt).join('\n'))+'"':bad.has(d+'|'+v)?' class="cellbad"':rul.has(d+'|'+v)?' class="cellrule"':prf.has(d+'|'+v)?' class="cellpref"':'';
      if(s.mode==='turn'&&!turnOn(s,d)){h+='<td class="hint" style="text-align:center">·</td>';continue}
      if(s.mode==='auto'||s.mode==='turn'){const pl=pool(s,ppl);const opts=pl.map(p=>'<option value="'+esc(p.id)+'"'+(p.id===v?' selected':'')+'>'+esc(p.name)+(yr(p)?' '+p.year:'')+(L[p.id]?.has(d)?' (휴가)':P.off[p.id]?.has(d)?' (불가희망)':P.want[p.id]?.has(d)?' (희망)':'')+'</option>').join('');
        const extra=v&&!pl.some(p=>p.id===v)?'<option value="'+esc(v)+'" selected>'+esc(byId[v]?.name||v)+'</option>':'';
        h+='<td'+cls+'><select data-d="'+d+'" data-s="'+esc(s.id)+'" aria-label="'+esc(fmtD(d)+' '+s.name)+'"><option value="">—</option>'+extra+opts+'</select></td>'}
      else h+='<td><input data-d="'+d+'" data-s="'+esc(s.id)+'" value="'+esc(v)+'" placeholder="이름 연락처" aria-label="'+esc(fmtD(d)+' '+s.name)+'"></td>'}
    h+='</tr>'}
  $('#grid').innerHTML=h+'</tbody>';
  const inG=id=>S.grp==='전체'||cols.some(s=>s.mode==='auto'&&pool(s,ppl).some(p=>p.id===id));
  let iss=res.issues.filter(i=>!i.pid||inG(i.pid)).sort((a,b)=>(b.hard?2:b.rule?1:0)-(a.hard?2:a.rule?1:0));
  {const c=compliance(ym);$('#genMsg').dataset.c=c.ok?'1':'0';}
  if(isDept()){const I=deptIssues(ym,S.me.ward,res);iss=[...I.hard,...I.rule]}
  $('#issueList').innerHTML=iss.length?iss.slice(0,300).map(i=>'<li class="'+(i.hard?'bad':i.rule?'rulec':'')+'">'+(i.d?esc(fmtD(i.d))+' ':'')+(i.pid?esc(res.byId[i.pid]?.name||'')+' — ':'')+esc(i.msg)+'</li>').join(''):'<li class="good">전공의법·병원 규칙 위반 없음</li>';
  const ids=[...new Set(cols.flatMap(s=>s.mode==='auto'?pool(s,ppl).map(p=>p.id):[]))];const YB=yearBase(ym,true);const r=cfg().rules;
  $('#stat').innerHTML='<thead><tr><th>성명</th><th>소속</th><th class="n">평일</th><th class="n">주말·공휴일</th><th class="n">합계</th><th class="n">올해 누적 (휴일)</th><th class="n">주 평균 시간</th><th class="n">28일 최대</th><th class="n">휴가일</th></tr></thead><tbody>'+
   ids.map(id=>{const p=res.byId[id],t=res.st[id]||{wn:0,hn:0,tot:0,avg:0,mx28:0,lv:0};return '<tr><td>'+esc(p.name)+'</td><td>'+personLine(p)+'</td><td class="n">'+t.wn+'</td><td class="n">'+t.hn+'</td><td class="n"><b>'+t.tot+'</b></td><td class="n">'+(YB.tot[id]||0)+' ('+(YB.hol[id]||0)+')</td><td class="n'+(t.avg>r.weekMax?' bad':'')+'">'+t.avg.toFixed(1)+'</td><td class="n'+(t.mx28>r.nightWkMax*4?' bad':'')+'">'+t.mx28+'</td><td class="n">'+t.lv+'</td></tr>'}).join('')+'</tbody>';
  $('#lvP').innerHTML=ppl.map(p=>'<option value="'+esc(p.id)+'">'+esc(p.name)+' · '+esc(p.dept)+'</option>').join('');
  $('#lvList').innerHTML=(S.leave[ym]?.items||[]).map((it,i)=>'<li>'+esc(res.byId[it.pid]?.name||it.pid)+' · '+esc(it.reason)+' · '+esc(it.dates.map(fmtD).join(', '))+' <button class="sm" data-lvdel="'+i+'">삭제</button></li>').join('')||'<li class="hint">직접 입력한 제외일이 없습니다. (전공의가 신청해 승인된 휴가는 「신청 처리」에 있습니다)</li>'}



/* ===== 법 준수 점검 · 인력 현황 ===== */
function payHours(ym,a){const r=cfg().rules,H=holSet(),days=mDays(ym),ppl=people(ym),L=leaveMap(ym);const per={};const duty={};
  for(const d of days)for(const v of DV(a[d]))(duty[v]??=new Set).add(d);
  for(const p of ppl){const m=duty[p.id];if(!m)continue;let night=0,hol=0,holOver=0;const wk={};
    for(const d of days){const k=weekKey(d);wk[k]??=0;if(L[p.id]?.has(d))continue;const dn=m.has(d),post=m.has(add(d,-1));
      if(dn){night+=8;if(isHol(d,H)){hol+=Math.min(8,r.holH);holOver+=Math.max(0,r.holH-8);wk[k]+=r.holH-r.breakDuty}else wk[k]+=r.dayH+r.nightH-r.breakDuty}
      else if(!post&&!isHol(d,H))wk[k]+=r.dayH-r.breakDay}
    let over=0;for(const[k,h]of Object.entries(wk))if(days.includes(k)&&days.includes(add(k,6)))over+=Math.max(0,h-40);per[p.id]={night,hol,holOver,over}}
  const sum=f=>Object.values(per).reduce((t,x)=>t+x[f],0);const n=Object.keys(per).length||1;
  return{night:sum('night'),hol:sum('hol'),holOver:sum('holOver'),over:sum('over'),people:Object.keys(per).length,avg:{night:sum('night')/n,hol:(sum('hol')+sum('holOver'))/n,over:sum('over')/n}}}
function compliance(ym,a){a=a||S.sched[ym]?.a||{};const res=validate(ym,a),r=cfg().rules;const iss=res.issues.filter(i=>i.hard);const nm=pid=>res.byId[pid]?.name||pid;
  const pick=re=>{const l=iss.filter(i=>re.test(i.msg));return{n:l.length,who:[...new Set(l.map(i=>i.pid&&nm(i.pid)).filter(Boolean))]}};
  const brk=(r.breakDay<1?1:0)+(r.breakDuty<Math.floor(r.holH/8)?1:0);
  const items=[
    {law:'전공의법 제7조',title:'연속 수련 '+r.contMax+'시간 이내 · 수련 간 '+r.restMin+'시간 이상 휴식 (당직 다음 날 쉼)',...pick(/연속 이틀|연속 수련 상한/)},
    {law:'전공의법 제7조',title:'4주 평균 주 '+r.weekMax+'시간 이내 (교육 목적 +'+r.weekEdu+'시간)',...pick(/주 평균 .*초과/)},
    {law:'수련규정 제27조④·제25조②',title:'4주 평균 야간당직 주 '+r.nightWkMax+'회 이하 (응급실 수련 과는 4회)',...pick(/28일 중/)},
    {law:'전공의법 제7조 · 근로기준법 제55조',title:'주 1일(24시간) 이상 휴일',...pick(/휴일 없음/)},
    {law:'근로기준법 제54조',title:'휴게: 정규 근무 '+r.breakDay+'시간 · 당직 중 '+r.breakDuty+'시간 (8시간마다 1시간 이상)',n:brk,who:brk?['설정값이 법정 최소보다 적음']:[]},
    {law:'근로기준법 제60조 · 수련규칙',title:'승인된 휴가·제외일에 당직 없음',...pick(/휴가·제외일/)},
    {law:'근로기준법 제70조·제74조 · 전공의법 제8조',title:'임신·출산 1년 이내 전공의 야간·휴일 근무 제외',...pick(/야간·휴일 근무 제한/)},
    {law:'편성',title:'자동 편성 당직에 빈칸 없음',...pick(/빈칸/)},
    {law:'편성',title:'같은 날 한 사람에게 두 당직 없음',...pick(/같은 날 두 당직 그룹/)}];
  items.push(...actualItems(ym));
  return{at:Date.now(),ok:items.every(x=>!x.n),items,pay:payHours(ym,a),staff:staffing(ym),rules:res.issues.filter(i=>i.rule).length}}
