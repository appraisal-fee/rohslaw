/* 연간 통계 */
function renderStats(){const ty=tyOf(curYm());const ys=[...new Set([ty,ty+1,ty-1,...Object.keys(S.rosters).map(k=>tyOf(k))])].sort((a,b)=>b-a);
  const yy=+($('#stYear').value||ty);$('#stYear').innerHTML=ys.map(y=>'<option value="'+y+'"'+(y===yy?' selected':'')+'>'+y+' 수련연도 ('+y+'.3~'+(y+1)+'.2)</option>').join('');const MS=tyMonths(yy);for(const k of MS){watch('sched/'+k);watch('leave/'+k)}
  const lastK=MS.filter(k=>people(k).length).pop()||curYm();const ppl=people(lastK);const groups=['전체','인턴',...new Set(ppl.filter(p=>p.dept!=='인턴').map(p=>p.dept))];const g=$('#stGrp').value||'전체';
  $('#stGrp').innerHTML=groups.map(x=>'<option'+(x===g?' selected':'')+'>'+esc(x)+'</option>').join('');
  const H=holSet(),data={};const ids=new Set();const mk=()=>({m:{},tot:0,hol:0,lv:0,miss:0,calls:0,no:0});const from=MS[0]+'-01',to=MS[11]+'-31';
  MS.forEach((k,mi)=>{for(const[d,row]of Object.entries(S.sched[k]?.a||{}))for(const v of DV(row)){if(!pName(v)||pName(v).prof)continue;ids.add(v);const o=data[v]??=mk();o.m[mi]??=[0,0];o.m[mi][0]++;o.tot++;if(isHol(d,H)){o.m[mi][1]++;o.hol++}}
    const L=leaveMap(k);for(const[pid,st]of Object.entries(L)){ids.add(pid);(data[pid]??=mk()).lv+=st.size}
    for(const it of S.leave[k]?.items||[])if(!TRAINING_LEAVE.test(it.reason||'')){ids.add(it.pid);(data[it.pid]??=mk()).miss+=it.dates.filter(d=>d>=from&&d<=to).length}});
  const birth={};for(const q of S.reqs.filter(q=>q.status==='승인'&&LEAVE_T.includes(q.type)&&!TRAINING_LEAVE.test(q.type)).sort((a,b)=>a.dates[0]<b.dates[0]?-1:1)){
    if(q.type==='출산전후휴가'&&!birth[q.pid]){birth[q.pid]=1;continue}const n=q.dates.filter(d=>d>=from&&d<=to).length;if(n){ids.add(q.pid);(data[q.pid]??=mk()).miss+=n}}
  for(const c of S.calls)if(c.date>=from&&c.date<=to&&c.pid){const o=data[c.pid]??=mk();ids.add(c.pid);o.calls++;if(c.status==='무응답')o.no++}
  const list=[...ids].map(id=>({id,p:pName(id),o:data[id]||mk()})).filter(x=>x.p&&!x.p.prof&&(g==='전체'||x.p.dept===g)).sort((a,b)=>(a.p.dept+a.p.name).localeCompare(b.p.dept+b.p.name,'ko'));
  S._stats={yy,list,MS};
  $('#yearTable').innerHTML='<thead><tr><th>성명</th><th>소속</th>'+MS.map(k=>'<th class="n">'+(+k.slice(5))+'월</th>').join('')+'<th class="n">합계</th><th class="n">주말·공휴일</th><th class="n">당직 제외일</th><th class="n">미수련 휴가</th><th class="n">추가수련</th><th class="n">받은 콜</th><th class="n">무응답</th></tr></thead><tbody>'+
   (list.map(x=>{const ex=Math.max(0,x.o.miss-30);return '<tr><td>'+esc(x.p.name)+'</td><td>'+esc(x.p.dept)+'</td>'+MS.map((_,i)=>{const v=x.o.m[i];return '<td class="n">'+(v?v[0]+(v[1]?'<span class="hint"> ('+v[1]+')</span>':''):'')+'</td>'}).join('')+'<td class="n"><b>'+x.o.tot+'</b></td><td class="n">'+x.o.hol+'</td><td class="n">'+x.o.lv+'</td><td class="n'+(x.o.miss>=25?' rulec':'')+'">'+x.o.miss+'일</td><td class="n'+(ex?' bad':'')+'">'+(ex?ex+'일':'')+'</td><td class="n">'+x.o.calls+'</td><td class="n'+(x.o.no?' bad':'')+'">'+x.o.no+'</td></tr>'}).join('')||'<tr><td colspan="23" class="hint">이 수련연도 당직 기록이 없습니다.</td></tr>')+'</tbody>'+
   '<caption class="hint" style="caption-side:bottom;text-align:start;padding-top:6px">미수련 휴가: 수련연도 안의 휴가·휴직 일수(학회·파견·교육은 수련 인정이라 빼고, 첫 출산전후휴가 1회도 뺌). 1개월(30일)을 넘으면 넘은 만큼 「추가수련」 — 수련규정 제20조⑦.</caption>'}
function shiftSegments(s,date,sh){const r=cfg().rules,ds=toMin(r.dayStart),ns=toMin(r.nightStart);const a=di(date)*1440+toMin(sh.start);let b=di(date)*1440+toMin(sh.end);if(b<=a)b+=1440;
  const out=[];for(let X=add(date,-1);X<=add(date,1);X=add(X,1)){const x=di(X)*1440;const blocks=isHol(X)?[{f:x+ds,t:x+1440+ds,date:X}]:[{f:x+ds,t:x+toMin(nsOf(X)),regular:true},{f:x+toMin(nsOf(X)),t:x+1440+ds,date:X}];
    for(const k of blocks){const f=Math.max(a,k.f),t=Math.min(b,k.t);if(t>f)out.push({...k,f,t})}}
  out.sort((x,y)=>x.f-y.f);const base=di(date)*1440;const lab=m=>(m>=base+1440?'익일 ':'')+hm(m);
  return out.map(k=>k.regular?{regular:true,label:lab(k.f)+' ~ '+lab(k.t)+' 정규 근무'}:{date:k.date,label:lab(k.f)+' ~ '+lab(k.t)+' 당직'})}
function nowSlotsFor(ym){const sl=slots(ym),ws=wards(ym);const q=$('#q').value.trim();let list=S.ward==='전체'?sl:sl.filter(s=>(ws.find(w=>w.name===S.ward)?.slots||[]).includes(s.id));return{sl,list,q}}


/* ===== 이달 당직표 (한 장) ===== */
function renderTable(){const ym=S.tMonth||(S.tMonth=curYm());watch('sched/'+ym);const[y,m]=ym.split('-');$('#tLabel').textContent=y+'. '+m+'.';
  const sc=S.sched[ym],sl=slots(ym),ws=wards(ym),H=holSet();const cur=$('#tWard').value||(S.me?.ward&&ws.some(w=>w.name===S.me.ward)?S.me.ward:'전체');
  $('#tWard').innerHTML=['전체',...ws.map(w=>w.name)].map(n=>'<option value="'+esc(n)+'"'+(n===cur?' selected':'')+'>'+esc(n==='전체'?'전체 인턴·전공의':n)+'</option>').join('');
  const WS=ws.find(w=>w.name===cur)?.slots||[];const cols=(cur==='전체'?sl:sl.filter(s=>WS.includes(s.id)||(s.mode==='turn'&&WS.includes(s.parent)))).sort((a,b)=>(a.dept==='인턴'?0:1)-(b.dept==='인턴'?0:1));
  const cm=chgMap(ym);const hist=histOf(ym).filter(h=>cols.some(c=>c.id===h.s));
  $('#tTitle').textContent=y+'년 '+(+m)+'월 인턴·전공의 당직표'+(cur==='전체'?'':' — '+cur);
  $('#tInfo').innerHTML=!sc?'아직 편성된 당직표가 없습니다.':(sc.pub?'<span class="good">확정</span>':'<span class="draft" style="margin:0">임시</span> 수련교육부 확정 전')+' · 평일 '+cfg().rules.nightStart+'~익일 '+cfg().rules.dayStart+', 주말·공휴일 '+cfg().rules.dayStart+'~익일 '+cfg().rules.dayStart+(hist.length?' · <b style="color:#7c3aed">확정 후 수정 '+hist.length+'건</b> (마지막 '+fmtT(hist[hist.length-1].at)+') — <span class="chg">수정</span> 표시 칸':'');
  let h='<thead><tr><th>날짜</th>'+cols.map(s=>'<th title="'+esc(s.name)+'">'+esc(s.name.replace(/ 당직$/,'').replace('마취통증의학과','마취통증').replace('이비인후과','이비인후').replace('재활의학과','재활의학').replace('영상의학과','영상의학').replace('응급의학과','응급의학').replace('비뇨의학과','비뇨의학'))+'</th>').join('')+'</tr></thead><tbody>';
  for(const d of mDays(ym)){h+='<tr class="'+dayCls(d,H)+'"><td class="num">'+fmtD(d)+subHtml(d)+'</td>';for(const s of cols){if(s.mode==='turn'&&!turnOn(s,d)){h+='<td class="hint">·</td>';continue}const v=sc?.a?.[d]?.[s.id]||'';const p=v?pName(v):null;const ch=cm[d+'|'+s.id];
      h+='<td'+(ch?' class="cellchg" title="'+esc(ch.map(histTxt).join('\n'))+'"':'')+'>'+esc(p?p.name:v)+(ch?'<span class="chg">수정</span>':'')+'</td>'}h+='</tr>'}
  {const G=(sc?.gaps||[]);$('#tNotice').innerHTML=(sc?.ver?'<p class="tver"><b>ver.'+sc.ver+'</b> · '+esc(fmtStamp(sc.verAt))+' 기준'+(sc.verMemo?' ('+esc(sc.verMemo)+')':'')+'</p>':'')+(sc?.notice?'<div class="tntc">'+esc(sc.notice)+'</div>':'')+(G.length?'<ul class="tgap">'+G.map(g=>'<li>※ '+esc(gapLine(g))+'</li>').join('')+'</ul>':'')}
  if($('#tMode').value==='person')h=personTableHtml(ym,cur);
  $('#tTable').classList.toggle('ptab',$('#tMode').value==='person');$('#tTable').innerHTML=h+($('#tMode').value==='person'?'':'</tbody>');$('#tAppr').innerHTML=sc&&cfg().approval?apprBox(sc):'';
  const live=staff()&&sc?compliance(ym):null;$('#tReport').innerHTML=reportHtml(live||sc?.report,ym);
  $('#tHistH').hidden=!hist.length;$('#tHist').parentElement.hidden=!hist.length;
  $('#tHist').innerHTML=[...hist].reverse().map(x=>'<li><b class="num">'+esc(fmtD(x.d))+'</b> '+esc(sl.find(s=>s.id===x.s)?.name||x.s)+' — '+esc(histTxt(x))+'</li>').join('')}
/* 전공의 월 달력 */
function renderMyCal(){const me=S.me;const ym=S.myMonth||(S.myMonth=ymOf(ymd(NOW())));watch('sched/'+ym);const[y,m]=ym.split('-');$('#myLabel').textContent=y+'. '+m+'.';
  const sc=S.sched[ym],sl=slots(ym),H=holSet(),L=leaveMap(ym),cm=chgMap(ym);const days=mDays(ym);let cnt=0,hc=0;
  const first=pd(days[0]).getDay();let h='<thead><tr>'+[...'일월화수목금토'].map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody><tr>'+'<td></td>'.repeat(first);
  days.forEach((d,i)=>{const s=sl.find(x=>sc?.a?.[d]?.[x.id]===me.pid);if(s){cnt++;if(isHol(d,H))hc++}const ch=s&&cm[d+'|'+s.id];const lost=Object.entries(cm).some(([k,v])=>k.startsWith(d+'|')&&v.some(x=>x.from===me.pid));
    h+='<td class="'+dayCls(d,H)+'"><span class="dn">'+(+d.slice(8))+'</span>'+subHtml(d)+(s?'<span class="duty" title="'+esc(s.name)+'">'+(isHol(d,H)?'당직 24h':'당직')+'</span>'+(ch?'<span class="chg" style="margin:3px 0 0;display:inline-block">수정</span>':''):'')+(L[me.pid]?.has(d)?'<span class="lvday">휴가</span>':'')+(lost&&!s?'<span class="hint" style="display:block;font-size:11px">당직 빠짐</span>':'')+'</td>';
    if((first+i)%7===6&&i<days.length-1)h+='</tr><tr>'});
  $('#myCal').innerHTML=h+'</tr></tbody>';const sn=[...new Set(days.map(d=>sl.find(x=>sc?.a?.[d]?.[x.id]===me.pid)?.name).filter(Boolean))];$('#myInfo').textContent=' 당직 '+cnt+'회 (주말·공휴일 '+hc+'회)'+(sn.length?' · '+sn.join(', '):'')+(sc&&!sc.pub?' · 임시':'');
  const mine=histOf(ym).filter(x=>x.from===me.pid||x.to===me.pid);$('#myChg').hidden=!mine.length;
  $('#myChg').innerHTML='<b style="color:#7c3aed">이달 확정 후 내 당직이 바뀌었습니다</b><ul class="issues">'+[...mine].reverse().map(x=>'<li>'+esc(fmtD(x.d))+' '+esc(sl.find(s=>s.id===x.s)?.name||'')+' — '+(x.to===me.pid?'<b>추가됨</b>':'빠짐')+' · '+esc(histTxt(x))+'</li>').join('')+'</ul>'}

/* ===== 당직 검색 ===== */
function searchRange(kind){const t=ymd(NOW());const w=(pd(t).getDay()+6)%7;
  return {today:[t,t],tomorrow:[add(t,1),add(t,1)],week:[add(t,-w),add(t,6-w)],next:[add(t,7-w),add(t,13-w)],month:[ymOf(t)+'-01',mDays(ymOf(t)).slice(-1)[0]]}[kind]}
function renderSearch(){const t=ymd(NOW());let f=normDate($('#sFrom').value)||t,to=normDate($('#sTo').value)||f;if(to<f)[f,to]=[to,f];
  if(di(to)-di(f)>62)to=add(f,62);if(!$('#sFrom').contains(document.activeElement))$('#sFrom').value=f.replaceAll('-','');if(document.activeElement!==$('#sTo'))$('#sTo').value=to.replaceAll('-','');
  const ws=wards(ymOf(f));const cur=$('#sWard').value||(S.me?.ward&&ws.some(w=>w.name===S.me.ward)?S.me.ward:'전체');
  $('#sWard').innerHTML=['전체',...ws.map(w=>w.name)].map(n=>'<option value="'+esc(n)+'"'+(n===cur?' selected':'')+'>'+esc(n==='전체'?'전체 당직':n+' 당직만')+'</option>').join('');
  const q=$('#sQ').value.trim();const r=cfg().rules;const rows=[];let n=0;
  for(let d=f;d<=to;d=add(d,1)){const ym=ymOf(d);watch('sched/'+ym);const sc=S.sched[ym];const wsl=cur==='전체'?null:(wards(ym).find(w=>w.name===cur)?.slots||[]);
    for(const s of slots(ym)){if(wsl&&!wsl.includes(s.id))continue;const v=sc?.a?.[d]?.[s.id]||'';const p=v?pName(v):null;
      if(q&&!(s.name+s.dept+(p?p.name+p.dept+(p.sub||''):v)).includes(q))continue;n++;
      rows.push('<tr'+(isHol(d)?' class="hol"':'')+'><td class="num">'+esc(fmtD(d))+'</td><td>'+esc(s.name)+(sc&&!sc.pub?' <span class="draft">임시</span>':'')+'</td><td class="num">'+(isHol(d)?r.dayStart:nsOf(d))+' ~ 익일 '+r.dayStart+'</td><td><b>'+esc(p?p.name:v||'미배정')+'</b></td><td>'+(p?personLine(p):'')+'</td><td class="num">'+(p?.tel?'<a href="tel:'+esc(p.tel.replace(/[^\d+]/g,''))+'">'+esc(p.tel)+'</a>':'')+'</td></tr>')}}
  $('#sInfo').textContent=fmtD(f)+(to!==f?' ~ '+fmtD(to):'')+' · '+n+'건'+(q?' · "'+q+'"':'')+' — 평일 당직은 '+r.nightStart+'부터, 주말·공휴일은 '+r.dayStart+'부터 다음 날 '+r.dayStart+'까지입니다.';
  $('#sTable').innerHTML='<thead><tr><th>날짜</th><th>당직</th><th>시간</th><th>당직 의사</th><th>소속</th><th>연락처</th></tr></thead><tbody>'+(rows.join('')||'<tr><td colspan="6" class="hint">찾은 당직이 없습니다.</td></tr>')+'</tbody>'}
function curRosterKey(){const ks=Object.keys(S.rosters).sort().reverse();const v=$('#rSel').value;return v&&ks.includes(v)?v:ks[0]}
function regForm(){const f=$('#pForm');if(!REG.edit){f.hidden=true;return}f.hidden=false;const k=curRosterKey();const p=REG.edit.p||{};const isI=REG.kind==='인턴';const tel=REG.edit.p?S.phones[k]?.tel?.[p.id]||'':'';
  const depts=[...new Set((S.rosters[k]?.people||[]).filter(x=>x.dept!=='인턴').map(x=>x.dept))];
  const rotv=isI?rot(p):'',rest=isI?String(p.note||'').split(/\s+/).slice(1).join(' '):p.note||'';
  f.innerHTML='<b>'+(REG.edit.p?esc(p.name)+' 수정':(isI?'인턴':'전공의')+' 등록')+'</b> <span class="hint">— '+esc(S.rosters[k]?.base||k||'')+' 명단</span><div class="form2" style="margin-top:10px">'+
   (isI?'':'<label>진료과<input id="fDept" list="fDeptL" value="'+esc(p.dept||'')+'"><datalist id="fDeptL">'+depts.map(d=>'<option value="'+esc(d)+'">').join('')+'</datalist></label><label>분과 <span class="hint">(내과 등)</span><input id="fSub" value="'+esc(p.sub||'')+'"></label>')+
   '<label>성명<input id="fName" value="'+esc(p.name||'')+'"></label><label>사번<input id="fId" inputmode="numeric" value="'+esc(p.id||'')+'"'+(REG.edit.p?' readonly':'')+'></label>'+
   (isI?'<label>이번 달 순환과<input id="fRot" list="fRotL" value="'+esc(rotv)+'" placeholder="예: MD"><datalist id="fRotL">'+ROT_CODES.map(c=>'<option value="'+c+'">').join('')+'</datalist></label>':'<label>연차<select id="fYear">'+['1','2','3','4','임상강사'].map(y=>'<option'+(String(p.year)===y?' selected':'')+'>'+y+'</option>').join('')+'</select></label>')+
   '<label>연락처<input id="fTel" inputmode="tel" value="'+esc(tel)+'" placeholder="010-0000-0000"></label><label>비고 <span class="hint">('+(isI?'예: 남자 인턴장':'예: 의국장')+')</span><input id="fNote" value="'+esc(rest)+'"></label></div>'+
   (REG.edit.p?'':'<label class="row" style="gap:8px;margin-top:10px"><input type="checkbox" id="fAcc" checked style="min-height:auto"> 로그인 계정도 만들기 <span class="hint">(아이디: 사번, 처음 비밀번호: 휴대폰 번호 뒤 8자리)</span></label>')+
   '<div class="row" style="margin-top:12px"><button class="pri" id="fSave">저장</button><button id="fCancel">닫기</button>'+(REG.edit.p?'<span style="flex:1"></span><button id="fDel">명단에서 빼기</button>':'')+'</div><p class="bad" id="fErr" style="margin:6px 0 0"></p>'}
function renderRoster(){const ks=Object.keys(S.rosters).sort().reverse();const sel=$('#rSel');const cur=curRosterKey();
  sel.innerHTML=ks.map(k=>'<option value="'+k+'"'+(k===cur?' selected':'')+'>'+esc(k.replace('-','년 ')+'월 — '+(S.rosters[k].base||''))+'</option>').join('')||'<option value="">명단 없음</option>';
  const all=S.rosters[cur]?.people||[];const ni=all.filter(p=>p.dept==='인턴').length;
  $('#rKind').innerHTML=['인턴','전공의'].map(k=>'<button class="chip" data-rkind="'+k+'" aria-pressed="'+(k===REG.kind)+'">'+k+' '+(k==='인턴'?ni:all.length-ni)+'명</button>').join('');
  $('#rAdd').textContent=REG.kind+' 등록';if(!$('#pForm').contains(document.activeElement))regForm();
  const st=$('#showTel').checked,tel=S.phones[cur]?.tel||{};const isI=REG.kind==='인턴';const loginIds=new Set(S.logins.map(x=>x.id));
  const list=all.map((p,i)=>({p,i})).filter(x=>(x.p.dept==='인턴')===isI).sort((a,b)=>isI?(rot(a.p)+a.p.name).localeCompare(rot(b.p)+b.p.name,'ko'):(a.p.dept+a.p.sub+String(a.p.year)+a.p.name).localeCompare(b.p.dept+b.p.sub+String(b.p.year)+b.p.name,'ko'));
  const telc=p=>esc(st?tel[p.id]||'':String(tel[p.id]||'').replace(/\d{4}$/,'****'));
  const tail=(p,i)=>'<td class="num">'+telc(p)+'</td><td>'+(p.acc||loginIds.has(p.id)?'<span class="good">있음</span>':'<span class="hint">없음</span>')+'</td><td><label class="row" style="gap:6px"><input type="checkbox" data-nn="'+i+'"'+(p.noNight?' checked':'')+' style="min-height:auto"> 제외</label></td><td><input data-dow="dowOff" data-i="'+i+'" value="'+esc(p.dowOff||'')+'" placeholder="예: 화목" style="width:80px"></td><td><input data-dow="dowFix" data-i="'+i+'" value="'+esc(p.dowFix||'')+'" placeholder="예: 수" style="width:80px"></td><td><button class="sm" data-redit="'+i+'">수정</button></td>';
  const tailH='<th>연락처</th><th>계정</th><th>야간·휴일 제외 <span class="hint">(임신·출산 등)</span></th><th>불가 요일</th><th>고정 요일</th><th></th>';
  $('#rTable').innerHTML=(isI?'<thead><tr><th>성명</th><th>사번</th><th>순환과</th><th>비고</th>'+tailH+'</tr></thead><tbody>'+list.map(({p,i})=>'<tr><td><b>'+esc(p.name)+'</b></td><td class="num">'+esc(p.id)+'</td><td>'+esc(rot(p))+'</td><td>'+esc(String(p.note||'').split(/\s+/).slice(1).join(' '))+'</td>'+tail(p,i)+'</tr>').join(''):
    '<thead><tr><th>진료과</th><th>분과</th><th>성명</th><th>연차</th><th>사번</th><th>비고</th>'+tailH+'</tr></thead><tbody>'+list.map(({p,i})=>'<tr><td>'+esc(p.dept)+'</td><td>'+esc(p.sub||'')+'</td><td><b>'+esc(p.name)+'</b></td><td>'+esc(p.year)+'</td><td class="num">'+esc(p.id)+'</td><td>'+esc(p.note||'')+'</td>'+tail(p,i)+'</tr>').join(''))+(list.length?'':'<tr><td colspan="10" class="hint">등록된 사람이 없습니다.</td></tr>')+'</tbody>'}
