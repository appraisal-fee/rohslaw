/* ---------- QR로 연 병동: 그 병동 진료과별 당직일 ---------- */
function renderQrDays(){const box=$('#qrDays');const on=!!S.me?.qr;box.hidden=!on;$('#wardChips').hidden=on;if(!on)return;
  const RG=LS.get('qdRange')||'day';const today0=dutyNow().date;const N={day:1,week:7,two:14}[RG];
  const ym=N?ymOf(today0):(S.qrMonth||(S.qrMonth=ymOf(today0)));const dayList=N?Array.from({length:N},(_,i)=>add(today0,i)):mDays(ym);[...new Set(dayList.map(ymOf))].forEach(x=>watch('sched/'+x));const[y,m]=ym.split('-');const ws=wards(ym),w=ws.find(x=>x.name===S.me.ward);
  const sl=slots(ym).filter(s=>(w?.slots||[]).includes(s.id)).sort((a,b)=>(a.dept==='인턴'?0:1)-(b.dept==='인턴'?0:1)||a.dept.localeCompare(b.dept,'ko')||a.level-b.level);
  const sc=S.sched[ym],H=holSet(),today=today0,r=cfg().rules;
  const groups=[];for(const s of sl){const g=groups[groups.length-1];if(g&&g.dept===s.dept)g.n++;else groups.push({dept:s.dept,n:1})}
  const lab=s=>s.dept==='인턴'?s.name.replace(/^인턴 /,'').replace(/ 당직$/,''):+s.level===3?'교수':+s.level===2?'2차':sl.filter(x=>x.dept===s.dept).length>1?'1차':'당직';
  let h='<div class="row" style="margin:20px 0 8px"><h2 style="margin:0;flex:1">'+esc(S.me.ward.replace(/\(.*?\)/,''))+' 진료과별 당직일</h2><div class="chips" style="margin:0">'+[['day','오늘'],['week','1주일'],['two','2주일'],['month','한 달']].map(([k,l])=>'<button class="chip" data-qdr="'+k+'" aria-pressed="'+(k===RG)+'">'+l+'</button>').join('')+'</div>'+(N?'':'<button id="qdPrev" aria-label="이전 달">◀</button><b class="num" style="font-size:20px;min-width:100px;text-align:center">'+y+'. '+m+'.</b><button id="qdNext" aria-label="다음 달">▶</button>')+'</div>'+
    '<p class="hint" style="margin:0 0 8px">'+(!sc?'아직 편성된 당직표가 없습니다.':(sc.pub?'확정':'임시 (수련교육부 확정 전)')+' · 평일 '+r.nightStart+'~익일 '+r.dayStart+' · 주말·공휴일 '+r.dayStart+'~익일 '+r.dayStart+' · 이름을 누르면 전화')+'</p>';
  if(!sl.length)h+='<p class="banner">이 병동에 연결된 당직이 없습니다. 관리자가 「규칙·병동 설정」에서 연결합니다.</p>';
  else{h+='<div class="scroll"><table class="mt qd"><thead><tr><th rowspan="2">날짜</th>'+groups.map(g=>'<th colspan="'+g.n+'" class="qdg">'+esc(g.dept)+'</th>').join('')+'</tr><tr>'+sl.map(s=>'<th>'+esc(lab(s))+'</th>').join('')+'</tr></thead><tbody>';
    for(const d of dayList){const cm=chgMap(ymOf(d)),sc=S.sched[ymOf(d)];const cls=[dayCls(d,H),d===today?'qtoday':'',d<today?'qpast':''].filter(Boolean).join(' ');
      h+='<tr class="'+cls+'"'+(d===today?' id="qdToday"':'')+'><td class="num">'+fmtD(d)+(d===today?' <span class="qnow">오늘</span>':'')+subHtml(d)+'</td>'+sl.map(s=>{const v=sc?.a?.[d]?.[s.id]||'';const p=v?pName(v):null;const tel=String(p?.tel||'').replace(/[^\d+]/g,'');const ch=cm[d+'|'+s.id];
        return '<td'+(ch?' class="cellchg"':'')+'>'+(p?(tel?'<a href="tel:'+tel+'" title="'+esc(p.tel)+'">'+esc(p.name)+'</a>':esc(p.name)):esc(v))+(ch?'<span class="chg">수정</span>':'')+'</td>'}).join('')+'</tr>'}
    h+='</tbody></table></div>'}
  box.innerHTML=h;
}
function rqSubUI(){const t=$('#rqT').value,sub=LEAVE_SUB[t],s=$('#rqSub');s.hidden=!sub;if(sub)s.innerHTML='<option value="">세부 종류</option>'+sub.map(([n,d])=>'<option value="'+esc(n)+'" data-days="'+d+'">'+esc(n)+(d?' — '+d+'일':'')+'</option>').join('');$('#rqHint').textContent=LEAVE_HINT[t]||''}
function rqSubFill(){const o=$('#rqSub').selectedOptions[0];const n=+o?.dataset.days||0;if(!n)return;const ds=parseDates($('#rqD').value);if(!ds.length){$('#rqMsg2').textContent='시작일을 먼저 넣으면 '+n+'일이 자동으로 채워집니다.';return}const s=ds[0];$('#rqD').value=s.replace(/-/g,'')+'~'+add(s,n-1).replace(/-/g,'');$('#rqMsg2').textContent=fmtD(s)+'부터 '+n+'일 ('+fmtD(add(s,n-1))+'까지)'}
/* 당직 그룹 형평 (근무·휴게) */
function renderEquity(ym){const box=$('#eqPanel');if(!box)return;const res=validate(ym),days=mDays(ym),H=holSet(),a=S.sched[ym]?.a||{},prev=S.sched[shiftYm(ym,-1)]?.a||{},ppl=people(ym);
  const sl=slots(ym).filter(s=>s.mode==='auto');const grp=S.grp&&S.grp!=='전체'?sl.filter(s=>s.dept===S.grp):sl;if(!grp.length||!Object.keys(a).length){box.innerHTML='';return}
  const on=id=>{const s=new Set();for(const src of [prev,a])for(const[d,row]of Object.entries(src))if(DV(row).includes(id))s.add(d);return s};
  let h='';for(const s of grp){const pl=pool(s,ppl);if(pl.length<2)continue;const L=leaveMap(ym);
    const rows=pl.map(p=>{const o=on(p.id),st=res.st[p.id]||{wn:0,hn:0,tot:0,avg:0,lv:0};let off=0;for(const d of days){if(L[p.id]?.has(d)||o.has(d))continue;if(isHol(d,H)||o.has(add(d,-1)))off++}
      const av=days.length-(L[p.id]?.size||0);return{p,st,off,av,rate:av?st.tot/av*30:0}});
    const mm=f=>{const v=rows.map(f);return[Math.min(...v),Math.max(...v)]};const[r0,r1]=mm(x=>x.rate),[h0,h1]=mm(x=>x.st.hn),[o0,o1]=mm(x=>x.off),[a0,a1]=mm(x=>x.st.avg);
    const bad=(v,lo,hi,gap)=>hi-lo>gap&&(v===lo||v===hi)?' class="n rulec"':' class="n"';
    h+='<details class="panel" style="margin:6px 0"><summary><b>'+esc(s.name)+'</b> · '+pl.length+'명 · 당직 편차(가용일 30일 환산) '+(r1-r0).toFixed(1)+'회 · 주말·공휴일 편차 '+(h1-h0)+'회 · 쉬는 날 편차 '+(o1-o0)+'일'+((r1-r0)>2||(h1-h0)>1?' <span class="rulec">— 확인 필요</span>':' <span class="good">— 고름</span>')+'</summary>'+
      '<div class="scroll"><table class="stack"><thead><tr><th>성명</th><th class="n">가용일</th><th class="n">당직</th><th class="n">주말·공휴일</th><th class="n">30일 환산</th><th class="n">쉬는 날</th><th class="n">주 평균 수련(추정)</th></tr></thead><tbody>'+
      rows.sort((x,y)=>y.rate-x.rate).map(x=>'<tr><td>'+esc(x.p.name)+'</td><td class="n">'+x.av+'일</td><td class="n">'+x.st.tot+'회</td><td'+bad(x.st.hn,h0,h1,1)+'>'+x.st.hn+'회</td><td'+bad(x.rate,r0,r1,2)+'>'+x.rate.toFixed(1)+'</td><td'+bad(x.off,o0,o1,2)+'>'+x.off+'일</td><td class="n">'+x.st.avg.toFixed(1)+'시간</td></tr>').join('')+'</tbody></table></div></details>'}
  box.innerHTML=h?'<h3 style="margin:14px 0 4px">당직 그룹 근무·휴게 형평 <span class="hint">— 휴가로 빠진 날을 뺀 가용일 기준</span></h3>'+h:''}
function genOnly(ym){const sl=slots(ym).filter(s=>s.mode==='auto');if(isDept())return new Set(sl.filter(s=>s.dept===S.me.ward).map(s=>s.id));
  if(resByDept())return new Set(sl.filter(s=>s.dept==='인턴').map(s=>s.id));return null}
function deptIssues(ym,dept,res){const sl=slots(ym).filter(s=>s.dept===dept),names=sl.map(s=>s.name);const is=(res||validate(ym)).issues.filter(i=>(i.pid&&pName(i.pid)?.dept===dept)||(!i.pid&&names.some(n=>(i.msg||'').startsWith(n))));
  const a=S.sched[ym]?.a||{};const filled=mDays(ym).filter(d=>sl.some(s=>a[d]?.[s.id])).length;return{hard:is.filter(i=>i.hard),rule:is.filter(i=>i.rule),filled}}
function renderDeptPanel(ym){const box=$('#deptPanel');const sc=S.sched[ym],ds=sc?.deptSt||{};const res=validate(ym);
  if(isDept()){const d=S.me.ward,x=ds[d]||{st:'작성중'},I=deptIssues(ym,d,res);box.hidden=false;
    box.innerHTML='<h3 style="margin:0 0 6px">'+esc(d)+' 당직표 작성 <span class="'+DST[x.st]+'">— '+esc(x.st)+'</span></h3>'+
      (sc?.deptDue?'<p style="margin:0 0 6px"><b>작성 마감 '+esc(fmtD(sc.deptDue))+'</b> · '+(()=>{const n=di(sc.deptDue)-di(ymd(NOW()));return n>0?n+'일 남음':n===0?'오늘 마감':'<span class="bad">마감 지남</span>'})()+'</p>':'')+'<p class="hint" style="margin:0 0 8px">레지던트 당직은 과에서 짜고, 수련교육부가 수련규정 위반만 점검합니다. ◀ ▶로 다음 달 이후도 미리 짤 수 있습니다. 아래 표에서 직접 고르거나 「규칙대로 자동 편성」으로 '+esc(d)+'만 채운 뒤 고쳐 쓰세요.</p>'+
      '<p style="margin:0 0 8px">전공의법·수련규정 위반 <b class="'+(I.hard.length?'bad':'good')+'">'+I.hard.length+'건</b> · 병원 규칙 경고 <b>'+I.rule.length+'건</b> · 채운 날 '+I.filled+'/'+mDays(ym).length+'일'+(x.st==='보완요청'&&x.memo?' · <span class="bad">수련교육부 보완 요청: '+esc(x.memo)+'</span>':'')+'</p>'+
      (sc?.pub?'<p class="hint">확정된 달입니다. 바꿀 일이 있으면 수련교육부에 요청하세요.</p>':x.st==='점검완료'?'<p class="good">수련교육부 점검 완료 — 바꿀 일이 있으면 수련교육부에 요청하세요.</p>':x.st==='제출'?'<button data-dsub="cancel">제출 취소 (다시 고치기)</button>':'<button class="pri" data-dsub="send"'+(I.hard.length?' title="위반이 남아 있어도 제출은 됩니다"':'')+'>수련교육부에 점검 요청 (제출)</button>'+(I.hard.length?' <span class="rulec">위반이 남아 있습니다. 고친 뒤 제출하세요.</span>':''));return}
  if(!staff()){box.hidden=true;return}const L=resDepts(ym);box.hidden=!L.length||!resByDept();if(box.hidden)return;
  box.innerHTML='<h3 style="margin:0 0 6px">레지던트 당직표 — 과별 제출·점검 <span class="hint">(인턴은 수련교육부가 자동 편성)</span></h3><div class="scroll"><table class="stack"><thead><tr><th>진료과</th><th>당직 신청</th><th>상태</th><th class="n">채운 날</th><th class="n">법·규정 위반</th><th class="n">병원 규칙 경고</th><th>제출·점검</th><th></th></tr></thead><tbody>'+
    L.map(d=>{const x=ds[d]||{st:'작성중'},I=deptIssues(ym,d,res);const pp=deptPeople(ym,d),sb=pp.filter(p=>prefOf(p.id,ym).done).length,ws=winState(ym,d);return '<tr><td><b>'+esc(d)+'</b></td><td><span class="'+(sb===pp.length&&pp.length?'good':'')+'">제출 '+sb+'/'+pp.length+'</span><div class="hint">'+esc(ws.st==='none'?'기간 미정':ws.st==='open'?'신청 중 ~'+fmtD(ws.w.e):ws.st==='before'?fmtD(ws.w.s)+' 시작':'마감')+'</div></td><td class="'+DST[x.st]+'">'+esc(x.st)+'</td><td class="n">'+I.filled+'/'+mDays(ym).length+'</td><td class="n'+(I.hard.length?' bad':'')+'">'+I.hard.length+'</td><td class="n">'+I.rule.length+'</td><td class="hint">'+esc([x.subAt?'제출 '+fmtT(x.subAt):'',x.chkAt?(x.st==='보완요청'?'보완 요청 ':'점검 ')+fmtT(x.chkAt):'',x.memo||''].filter(Boolean).join(' · '))+'</td><td>'+
      (x.st==='제출'||x.st==='점검완료'||x.st==='보완요청'?'<button class="sm" data-dview="'+esc(d)+'">보기</button> ':'')+(x.st==='제출'?'<button class="sm pri" data-dok="'+esc(d)+'"'+(I.hard.length?' disabled title="위반을 먼저 고쳐야 합니다"':'')+'>점검 완료</button> <button class="sm" data-dno="'+esc(d)+'">보완 요청</button>':'')+'</td></tr>'}).join('')+'</tbody></table></div>'+
    deptAccHtml(ym)+'<div class="row" style="margin-top:6px"><input id="dMemo" placeholder="보완 요청 사유 (예: 12/24 연속 당직)" style="flex:1 1 280px" aria-label="보완 요청 사유"><label class="optck"><input type="checkbox" id="resByDeptChk"'+(resByDept()?' checked':'')+'> 레지던트는 과에서 작성 (자동 편성은 인턴만)</label></div>'}
async function setDeptSt(ym,dept,patch){const sc=S.sched[ym]||{ym,a:{}};const deptSt={...(sc.deptSt||{}),[dept]:{...((sc.deptSt||{})[dept]||{}),...patch}};await BE.merge('sched/'+ym,{ym,deptSt,a:sc.a||{}});S.sched[ym]={...sc,deptSt}}
async function saveDeptAcc(m){await BE.merge('app/hrules',{deptAcc:m});S.hr={...(S.hr||{}),deptAcc:m}}
async function grantDept(dept){const m={...deptAcc()},x=m[dept],person=($('[data-dperson="'+CSS.escape(dept)+'"]')?.value||'').trim(),pw=newPw(),now=Date.now();
  if(x){await BE.updateAccount(x.id,{off:false,name:person||x.person||dept+' 당직 담당'});await BE.reissue(x.id,pw);m[dept]={...x,person:person||x.person||'',off:false,at:now,by:S.me.id}}
  else{let n=1,id;for(;;){id='dept'+pad(n);if(!Object.values(m).some(v=>v.id===id)&&!(await BE.get('logins/'+id)))break;n++}
    await BE.createAccount({id,role:'dept',name:person||dept+' 당직 담당',ward:dept,pid:''},pw);m[dept]={id,person,off:false,at:now,by:S.me.id}}
  await saveDeptAcc(m);logAct(dept+' 당직표 작성 권한 부여 ('+m[dept].id+')');S.dAccOut={dept,id:m[dept].id,pw};render()}
async function revokeDept(dept){const m={...deptAcc()},x=m[dept];if(!x)return;await BE.updateAccount(x.id,{off:true});m[dept]={...x,off:true,offAt:Date.now(),by:S.me.id};await saveDeptAcc(m);logAct(dept+' 당직표 작성 권한 회수');S.dAccOut=null;render()}
function deptAccHtml(ym){const m=deptAcc(),L=resDepts(ym),sc=S.sched[ym];const due=sc?.deptDue||'';
  const out=S.dAccOut?'<p class="banner"><b>'+esc(S.dAccOut.dept)+'</b> 작성 권한을 주었습니다 — 아이디 <b class="num">'+esc(S.dAccOut.id)+'</b> · 비밀번호 <b class="num">'+esc(S.dAccOut.pw)+'</b> (지금만 보입니다. 담당 의국장에게 전해 주세요) <button class="sm" data-copy="아이디 '+esc(S.dAccOut.id)+' / 비밀번호 '+esc(S.dAccOut.pw)+'">복사</button></p>':'';
  return '<details id="dAccBox" class="panel" style="margin:10px 0 0"'+(Object.keys(m).length&&!S.dAccOut&&!S.dAccOpen?'':' open')+'><summary><b>과 작성 권한</b> <span class="hint">— 권한을 받은 과(의국장 등)는 다음 달 이후 당직표도 미리 짤 수 있습니다</span></summary>'+out+
    '<div class="row" style="margin:8px 0"><label class="optck">'+esc(ym.replace('-','년 '))+'월 작성 마감 <input id="dDue" class="num" value="'+esc(due.replace(/-/g,''))+'" placeholder="20261220" style="width:130px;min-height:36px" aria-label="작성 마감일"></label><button class="sm" id="dDueSave">마감일 저장</button><span class="hint">과 화면에 마감일과 남은 날이 보입니다.</span></div>'+
    '<div class="scroll"><table class="stack"><thead><tr><th>진료과</th><th>담당자</th><th>아이디</th><th>상태</th><th></th></tr></thead><tbody>'+
    L.map(d=>{const x=m[d];const st=!x?'<span class="hint">권한 없음</span>':x.off?'<span class="bad">회수됨</span>':'<span class="good">작성 가능</span>';
      return '<tr><td><b>'+esc(d)+'</b></td><td><input data-dperson="'+esc(d)+'" value="'+esc(x?.person||'')+'" placeholder="예: 의국장 홍길동" style="min-height:36px" aria-label="'+esc(d)+' 담당자"></td><td class="num">'+esc(x?.id||'—')+'</td><td>'+st+'</td><td>'+
        (!x||x.off?'<button class="sm pri" data-dgrant="'+esc(d)+'">'+(x?'다시 주기':'권한 주기')+'</button>':'<button class="sm" data-dgrant="'+esc(d)+'">비밀번호 다시 발급</button> <button class="sm" data-drevoke="'+esc(d)+'">권한 회수</button>')+'</td></tr>'}).join('')+'</tbody></table></div></details>'}
/* ---------- 근무 규칙 (수련규정 기준 한눈에) ---------- */
function ruleBookHtml(){const r=cfg().rules,c=hr('__common__');const er=Object.entries(hrDoc().byDept||{}).filter(([,o])=>o.er).map(([d])=>d);
  const law=[['연속 수련','당직 포함 '+r.contMax+'시간 이내 (휴게·인수인계 포함). 환자 위중·재해 등 응급·비상 시에만 28시간까지','제24조① · 전공의법 제7조'],
    ['수련 간 휴식','연속 수련 뒤 '+r.restMin+'시간 이상 휴식 → 당직 다음 날은 당직 없음. 휴식이 10시간 미만이면 앞뒤를 합쳐 연속 수련으로 계산','제24조② · 제26조'],
    ['주 수련시간','4주 평균 주 '+r.weekMax+'시간 이내 (교육 목적 +'+r.weekEdu+'시간). 휴가·휴직일은 4주에서 빼고 계산, 휴게시간은 빼고 인수인계(최대 1시간)는 넣음','제21조① · 별첨1'],
    ['야간 당직','22~06시 당직은 4주 평균 주 '+r.nightWkMax+'회 이하'+(er.length?' · 응급실 수련 과('+er.join(', ')+')는 주 4회':' · 응급실 수련 과는 주 4회'),'제27조④ · 제25조②'],
    ['휴일','1주 평균 1회 이상 24시간 유급휴일. 공휴일·근로자의 날(노동절)·병원 개원기념일 1일','제36조'],
    ['휴게','정규 수련 중 '+r.breakDay+'시간, 24시간 당직 중 '+r.breakDuty+'시간 이상 (근로기준법 제54조 범위)','제22조'],
    ['인수인계','실제 인수인계(최대 1시간)는 수련·연속시간에 넣되, 당직 1회와 합쳐 연속 '+r.contMax+'시간을 넘지 않게 자동으로 줄임 — 24시간 당직은 당직 시간 안에서, 12시간 시프트는 1시간까지 (설정 '+(+r.handover||0)+'분)','별첨1'],
    ['휴가','승인된 휴가·공가·경조사·병가 날에는 당직 없음. 휴가는 임상과장 경유 → 수련교육부 승인','제37~42조'],
    ['모성 보호','임신 중·산후 1년 이내는 본인 동의·인가 없이 야간·휴일 수련 없음','제43조③ · 근로기준법 제70조'],
    ['당직 변경','당직자를 바꿀 때는 임상과장에게 통보 (교환 승인 때 확인)','제27조③']];
  const hosp=[['당직 간격','당직 사이 최소 '+(c.minGap||1)+'일'+(c.weekMax?' · 한 주 최대 '+c.weekMax+'회':'')],['주말·공휴일',(c.wkendOnce?'한 주말(금·토·일) 1번만':'제한 없음')+(c.wkendMax?' · 월 최대 '+c.wkendMax+'회':'')+' · 수련연도 누적이 적은 사람부터'],['연차별 횟수','과별 예외에서 1~4년차·인턴 월 횟수 범위'+(c.chiefCut?' · 의국장·인턴장 '+c.chiefCut+'회 감면':'')],['공평 배분','휴가로 빠진 날을 뺀 가용일 기준으로 당직 수를 맞춤 (30일 환산 편차 2회 이내, 주말·공휴일 편차 1회 이내 목표)'],['희망·불가일','「당직 불가 희망」 한 달 '+r.prefOffMax+'일까지 가능하면 반영'],['조합',(c.sameSub?'같은 날 1·2차를 같은 분과가 맡지 않음':'')+(c.newbieDays?' · 새로 온 사람 첫 '+c.newbieDays+'일 제외':'')]];
  return '<div class="panel"><h3 style="margin-top:0">근무 규칙 <span class="hint">— 가톨릭중앙의료원 전공의 수련규정(2026. 5. 14.)·전공의법 기준</span></h3>'+
    '<p class="hint" style="margin:0 0 8px"><b class="bad">법정 규칙</b>은 자동 편성이 절대 어기지 않고, 손으로 고쳐 어기면 빨간색으로 막습니다. <b class="rulec">병원 편성 규칙</b>은 가능한 한 지키고, 못 지키면 주황색 경고만 냅니다. 레지던트는 각 과가, 인턴은 수련교육부가 같은 규칙으로 짭니다.</p>'+
    '<div class="scroll"><table class="stack"><thead><tr><th>구분</th><th>항목</th><th>기준</th><th>근거</th></tr></thead><tbody>'+law.map(x=>'<tr><td class="bad">법정</td><td><b>'+esc(x[0])+'</b></td><td>'+esc(x[1])+'</td><td class="hint">'+esc(x[2])+'</td></tr>').join('')+
    hosp.map(x=>'<tr><td class="rulec">병원</td><td><b>'+esc(x[0])+'</b></td><td>'+esc(x[1])+'</td><td class="hint">편성 규칙 (아래에서 바꿈)</td></tr>').join('')+'</tbody></table></div></div>'}
function turnSlots(base){const out=[];for(const t of OPS().turns||[]){const p=base.find(s=>s.id===t.parent);if(!p)continue;out.push({...t,dept:p.dept,sub:p.sub||'',years:p.years||'',incRot:p.incRot||'',exRot:p.exRot||'',mode:'turn',level:1})}return out}
function dutyWin(s,d){const r=cfg().rules,o=(OPS().times||{})[s.id]||{};let a,e;
  if(s.mode==='turn'){a=s.s;e=s.e}else if(isHol(d)){a=o.hoS||r.dayStart;e=o.hoE||r.dayStart}else{a=o.wdS||nsOf(d);e=o.wdE||r.dayStart}
  const b=di(d)*1440;let x=b+toMin(a),y=b+toMin(e);if(y<=x)y+=1440;return[x,y]}
