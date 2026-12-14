function vqParse(text){let t=String(text||'').toUpperCase();const P={raw:text,level:0,date:null,ward:null,depts:[],intern:false,person:null,night:false,score:0};
  if(/(1|일)\s*차/.test(t))P.level=1;else if(/(2|이)\s*차/.test(t))P.level=2;else if(/(3|삼)\s*차|교수|전문의|스탭|스태프/.test(t))P.level=3;
  t=t.replace(/(1|2|3|일|이|삼)\s*차/g,' ');
  t=t.replace(/([일이삼사오육칠팔구십]+)\s*(월|일(?!요)|시|\s*병동)/g,(m,a,b)=>{const n=korNum(a);return n==null?m:' '+n+b.trim()});
  const c=t.replace(/\s+/g,'');const today=ymd(NOW());
  if(/모레/.test(c))P.date=add(today,2);else if(/내일/.test(c))P.date=add(today,1);else if(/어제/.test(c))P.date=add(today,-1);
  let m=t.match(/(\d{1,2})\s*월\s*(\d{1,2})\s*일/);if(m){let x=normDate(today.slice(0,4)+'-'+m[1]+'-'+m[2]);if(x&&x<add(today,-90))x=normDate((+today.slice(0,4)+1)+'-'+m[1]+'-'+m[2]);if(x)P.date=x}
  else if(m=t.match(/(\d{1,2})\s*일(?!요)/)){const n=+m[1];let x=ymOf(today)+'-'+pad(n);if(n<+today.slice(8)-7)x=shiftYm(ymOf(today),1)+'-'+pad(n);if(n>=1&&n<=31&&mDays(ymOf(x)).includes(x))P.date=x}
  m=c.match(/(다음주|담주|이번주)?(월|화|수|목|금|토|일)요일/);if(m&&!P.date){const w='일월화수목금토'.indexOf(m[2]);P.date=m[1]&&/다음|담/.test(m[1])?add(weekKey(today),7+(w+6)%7):add(today,(w-pd(today).getDay()+7)%7)}
  if(/밤|야간|저녁|당직시작/.test(c))P.night=true;
  if(P.date)P.score+=2;
  const ym=ymOf(P.date||dutyNow().date);
  const ws=wards(ym);const wn=n=>n.replace(/\(.*?\)|\s/g,'').toUpperCase();
  P.ward=ws.find(w=>wn(w.name)&&c.includes(wn(w.name)))?.name||null;
  if(!P.ward&&(m=c.match(/(\d+)병동/)))P.ward=ws.find(w=>wn(w.name).includes(m[1]+'병동'))?.name||null;
  if(!P.ward&&/중환자실|ICU/.test(c))P.ward=ws.find(w=>/중환자|ICU/i.test(w.name))?.name||null;
  if(P.ward)P.score+=3;
  let rest=P.ward?c.replace(wn(P.ward),''):c;
  if(/인턴/.test(rest)){P.intern=true;P.score+=2}
  const depts=[...new Set(slots(ym).map(s=>s.dept).filter(d=>d&&d!=='인턴'))];
  const al=[];for(const d of depts){const keys=new Set([d,d.replace(/(의학과|과)$/,''),...(DEPT_ALIAS[d]||[])]);for(const k of keys)if(k.length>=2||/^[A-Z]{2,}$/.test(k))al.push([k.toUpperCase(),d])}
  for(const k0 of Object.keys(DEPT_ALIAS))if(!depts.includes(k0))for(const k of DEPT_ALIAS[k0])if(k.length>=2)al.push([k.toUpperCase(),'?'+k0]);
  al.sort((a,b)=>b[0].length-a[0].length);
  for(const[k,d]of al){if(rest.includes(k)){if(d[0]==='?'){P.unknownDept=d.slice(1)}else if(!P.depts.includes(d))P.depts.push(d);rest=rest.split(k).join('·');P.score+=3}}
  const ppl=people(ym),names=[...ppl.map(p=>({id:p.id,name:p.name})),...(S.profs||[]).map(p=>({id:p.name,name:p.name,prof:true}))].filter(x=>x.name&&x.name.length>=2).sort((a,b)=>b.name.length-a.name.length);
  const hit=names.find(x=>rest.includes(x.name.toUpperCase()));if(hit){P.person=hit;P.score+=4}
  if(/누구|당직|연락|찾아|전화/.test(c))P.score+=1;return P}
function vqRun(text){const P=vqParse(text);if(!S.me)return null;const r=cfg().rules,today=ymd(NOW());
  /* 사람 이름: 다음 당직 */
  if(P.person&&!P.depts.length&&!P.ward){const out=[];for(const m of [ymOf(today),shiftYm(ymOf(today),1)]){watch('sched/'+m);const a=S.sched[m]?.a||{};for(const d of mDays(m))if(d>=(P.date||today))for(const s of slots(m))if(a[d]?.[s.id]===P.person.id)out.push({d,s})}
    const p=pName(P.person.id);return{...P,kind:'person',p,list:out.slice(0,6)}}
  const now=!P.date,{date:nd,phase}=dutyNow();const date=P.date||nd;const ym=ymOf(date);watch('sched/'+ym);
  let cand=slots(ym);const ws=wards(ym);const myWard=S.ward&&S.ward!=='전체'?S.ward:S.me.ward;
  if(P.ward)cand=cand.filter(s=>(ws.find(w=>w.name===P.ward)?.slots||[]).includes(s.id));
  if(P.intern&&P.depts.length){const d=P.depts[0];const k=/산부|소아/.test(d)?'산부':d==='내과'?'내과':'외과';cand=cand.filter(s=>s.dept==='인턴'&&s.name.includes(k));if(!cand.length)cand=slots(ym).filter(s=>s.dept==='인턴')}
  else if(P.intern)cand=cand.filter(s=>s.dept==='인턴');
  else if(P.depts.length)cand=cand.filter(s=>P.depts.includes(s.dept));
  else if(!P.ward&&myWard)cand=cand.filter(s=>(ws.find(w=>w.name===myWard)?.slots||[]).includes(s.id));
  else if(!P.ward)return{...P,kind:'ask',msg:P.unknownDept?P.unknownDept+'는 당직표에 없는 진료과입니다. 다른 과나 병동을 말해 주세요.':'어느 진료과나 병동의 당직을 찾을까요? 예: 「지금 내과 당직」, 「5병동 오늘 밤」'};
  let note='';if(P.level){const f=cand.filter(s=>+s.level===P.level);if(f.length)cand=f;else note=['','1차','2차','교수'][P.level]+' 당직은 따로 없어 해당 당직을 모두 보여 드립니다.'}
  cand=cand.sort((a,b)=>(a.dept==='인턴'?0:1)-(b.dept==='인턴'?0:1)||a.dept.localeCompare(b.dept,'ko')||a.level-b.level).slice(0,14);
  if(!cand.length)return{...P,kind:'ask',msg:'조건에 맞는 당직 그룹이 없습니다. 진료과나 병동을 다시 말해 주세요.'};
  const items=cand.map(s=>{const v=dutyOf(date,s.id);const p=v?pName(v):null;return{s,v,p}});
  const st=isHol(date)?r.dayStart:nsOf(date);
  const when=(now?(phase==='day'?'오늘 밤 당직':'지금 당직'):fmtD(date)+' 당직')+' · '+fmtD(date)+' '+st+' ~ 다음 날 '+r.dayStart;
  return{...P,kind:'duty',date,now,phase,when,items,note,loaded:!!S.sched[ym]}}
function vqSpeech(R){if(!R)return '';if(R.kind==='ask')return R.msg;
  if(R.kind==='person'){const n=R.p?.name||R.person.name;if(!R.list.length)return n+' 선생님은 앞으로 잡힌 당직이 없습니다.';const d=R.list[0];return n+' 선생님 다음 당직은 '+(+d.d.slice(5,7))+'월 '+(+d.d.slice(8))+'일 '+'일월화수목금토'[pd(d.d).getDay()]+'요일, '+d.s.name+'입니다.'+(R.list.length>1?' 그 뒤로 '+(R.list.length-1)+'번 더 있습니다.':'')}
  const head=R.now&&R.phase==='day'?'지금은 정규 근무 시간이라 주치의에게 먼저 연락하세요. 오늘 밤 당직은 ':R.now?'지금 당직은 ':(+R.date.slice(5,7))+'월 '+(+R.date.slice(8))+'일 당직은 ';
  const said=R.items.slice(0,3).map(x=>x.s.name.replace(/ 당직$/,'')+' '+(x.p?x.p.name+' 선생님'+(x.p.tel?', '+telSay(x.p.tel):''):x.v?x.v:'미배정'));
  return (R.note?R.note+' ':'')+head+said.join('. ')+'.'+(R.items.length>3?' 나머지 '+(R.items.length-3)+'건은 화면을 보세요.':'')}
function vcShow(text,R,again){const o=$('#vcOut');if(!R){vcMsg('로그인한 뒤 쓸 수 있습니다.');return}
  if(R.kind==='duty'&&!R.loaded&&!again){o.innerHTML='<p class="hint">당직표를 불러오는 중…</p>';setTimeout(()=>vcShow(text,vqRun(text),true),900);return}
  let h='';if(R.kind==='ask')h='<p class="banner">'+esc(R.msg)+'</p>';
  else if(R.kind==='person'){h='<h3 style="margin:6px 0">'+esc((R.p?.name||R.person.name)+' 선생님 앞으로의 당직')+'</h3>'+(R.list.length?'<div class="board">'+R.list.map(x=>'<div class="tag"><div class="slot"><span>'+esc(x.s.name)+'</span><span class="lv">'+(isHol(x.d)?'24시간':'평일 야간')+'</span></div><div class="who-n num">'+esc(fmtD(x.d))+'</div><div class="meta">'+(isHol(x.d)?cfg().rules.dayStart:nsOf(x.d))+' ~ 다음 날 '+cfg().rules.dayStart+'</div></div>').join('')+'</div>':'<p class="banner">앞으로 잡힌 당직이 없습니다.</p>')+(R.p?.tel?telHtml(R.p.tel):'')}
  else h='<h3 style="margin:6px 0">'+esc(R.when)+(R.ward?' · '+esc(R.ward):'')+'</h3>'+(R.note?'<p class="hint" style="margin:0 0 8px">'+esc(R.note)+'</p>':'')+(R.now&&R.phase==='day'?'<p class="hint" style="margin:0 0 8px">지금은 평일 정규 근무시간입니다. 우선 담당 주치의·의국으로 연락하세요.</p>':'')+'<div class="board">'+R.items.map(x=>'<div class="tag'+(+x.s.level>1?' l2':'')+(x.v?'':' empty')+'"><div class="slot"><span>'+esc(x.s.name)+'</span><span class="lv">'+LV(x.s.level)+'</span></div><div class="who-n">'+esc(x.p?x.p.name:x.v||'미배정')+'</div><div class="meta">'+(x.p?personLine(x.p):'')+'</div>'+telHtml(x.p?.tel||'')+'</div>').join('')+'</div>';
  o.innerHTML=h;if(VC.speak)vcSay(vqSpeech(R))}
function vcSay(t){if(!t)return;if(VC.tts){VC.tts.speak(t,{language:'ko'}).catch(()=>{});return}
  if(window.speechSynthesis){try{speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(t);u.lang='ko-KR';const v=speechSynthesis.getVoices().find(v=>/^ko/i.test(v.lang));if(v)u.voice=v;u.rate=1;speechSynthesis.speak(u)}catch(e){}}}
function stopSpeak(){try{VC.tts?.stop().catch(()=>{})}catch(e){}try{window.speechSynthesis?.cancel()}catch(e){}}
function vcOpen(){const b=$('#vcBox');b.hidden=false;$('#vcSpeak').checked=VC.speak;vcMicUI();
  const p=people(curYm())[0];const ex=['지금 당직 누구야','오늘 밤 내과 1차','내일 정형외과 당직','토요일 외과 당직',(wards(curYm())[0]?.name||'').replace(/\(.*?\)/,'')+' 지금 당직',p?p.name+' 다음 당직':''].filter(x=>x.trim());
  $('#vcEx').innerHTML=ex.map(x=>'<button class="chip" data-vcex="'+esc(x)+'">'+esc(x)+'</button>').join('')}
function vcClose(){$('#vcBox').hidden=true;stopSpeak();if(VC.on){if(VC.dict)VC.dict.stop().catch(()=>{});else VC.rec?.abort?.()}}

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
