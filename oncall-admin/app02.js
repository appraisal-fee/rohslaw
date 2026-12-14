/* 2단계: 다 채운 뒤 같은 당직 그룹 안에서 맞바꾸기·교체로 규칙 위반을 줄임 (법 기준은 더 나빠지는 변경을 받지 않음) */
function repair(ym,a){const days=mDays(ym),H=holSet(),r=cfg().rules,all=slots(ym),sl=all.filter(s=>s.mode==='auto'&&(!GEN_ONLY||GEN_ONLY.has(s.id))),ppl=people(ym),L=leaveMap(ym),P=prefMap(ym),ctx=ruleCtx(ym),byId=Object.fromEntries(ppl.map(p=>[p.id,p]));
  const HC={};const isH=d=>HC[d]??=isHol(d,H);const prev=S.sched[shiftYm(ym,-1)]?.a||{},next=S.sched[shiftYm(ym,1)]?.a||{};
  const pools=Object.fromEntries(sl.map(s=>[s.id,pool(s,ppl)]));const slById=Object.fromEntries(all.map(s=>[s.id,s]));const RG=gapsOf(ym);
  const tgt={},htgt={};const nh=days.filter(isH).length;for(const s of sl){const n=pools[s.id].length;for(const p of pools[s.id]){tgt[p.id]=(tgt[p.id]||0)+days.length/n;htgt[p.id]=(htgt[p.id]||0)+nh/n}}
  const ext={};for(const src of [prev,next])for(const[d,row]of Object.entries(src))for(const v of DV(row))(ext[v]??=new Set).add(di(d));
  const dut={};for(const d of days)for(const[sid,v]of Object.entries(a[d]||{}))if(byId[v]&&!isTurnId(sid))(dut[v]??=new Map).set(d,sid);
  const wkFull=[...new Set(days.map(weekKey))].filter(k=>days.includes(k)&&days.includes(add(k,6)));
  const law=pid=>{const p=byId[pid];if(!p)return 0;const m=dut[pid]||new Map();const ds=[...m.keys()].sort();const idx=new Set([...ds.map(di),...(ext[pid]||[])]);let c=0,hours=0,lv=0;const wkc={},free={};
    for(const d of days){const i=di(d),k=weekKey(d);if(L[pid]?.has(d)){lv++;free[k]=1;if(m.has(d))c++;continue}const dn=m.has(d),post=idx.has(i-1);
      if(dn){if(RG.length){const W=dutyWin(slById[m.get(d)]||{},d);if(gapPersonal(RG,p,W[0],W[1]).length||gapSkip(RG,slById[m.get(d)]||{},d))c+=5}hours+=isH(d)?r.holH:r.dayH+r.nightH;wkc[k]=(wkc[k]||0)+1;if(p.noNight)c++;if(post)c++;let w=0;for(let t=0;t<28;t++)if(idx.has(i-t))w++;if(w>r.nightWkMax*4)c++}
      else if(post||isH(d))free[k]=1;else hours+=r.dayH}
    for(const v of Object.values(wkc))if(v>r.nightWkMax)c+=v-r.nightWkMax;for(const k of wkFull)if(!free[k])c++;
    const work=days.length-lv;if(work>0&&hours/(work/7)>r.weekMax+r.weekEdu)c++;return c};
  const soft=pid=>{const p=byId[pid];if(!p)return 0;const m=dut[pid]||new Map();const ds=[...m.keys()].sort();const idx=new Set([...ds.map(di),...(ext[pid]||[])]);let c=0;
    const wkc={},hcount=ds.filter(isH).length;for(const d of ds){const k=weekKey(d);wkc[k]=(wkc[k]||0)+1}
    for(const d of ds){if(P.off[pid]?.has(d))c+=60;if(P.want[pid]?.has(d))c-=10;if(dowList(p.dowFix).includes(pd(d).getDay()))c-=8;
      const o=new Set(idx);o.delete(di(d));const k=weekKey(d);const X={cnt:{[pid]:0},hc:{[pid]:ds.filter(x=>x!==d&&isH(x)).length},wk:{[pid+'|'+k]:(wkc[k]||1)-1},a,slots:all,byId,ctx,isHol:isH};
      c+=ruleBreaks(p,d,slById[m.get(d)],o,X).filter(x=>!x.startsWith('월 상한')).length*100}
    const q=quotaOf(p),n=ds.length;if(q)c+=Math.max(0,n-q[1])*100+Math.max(0,q[0]-n)*50;
    if(tgt[pid]!==undefined)c+=(n-tgt[pid])**2*6+(hcount-htgt[pid])**2*10;return c};
  // 법 위반이 한 사람이라도 늘면 거절, 아니면 병원 규칙·공정성 비용이 줄 때만 받음
  const tryMove=(ids,doIt,undo)=>{const l0=ids.map(law),s0=ids.reduce((t,x)=>t+soft(x),0);doIt();const l1=ids.map(law),s1=ids.reduce((t,x)=>t+soft(x),0);
    const lawSum0=l0.reduce((a,b)=>a+b,0),lawSum1=l1.reduce((a,b)=>a+b,0);
    if(l1.some((v,k)=>v>l0[k])||lawSum1>lawSum0||(lawSum1===lawSum0&&s1>=s0-1e-9)){undo();return false}return true};
  const busy=(pid,d)=>Object.values(a[d]||{}).includes(pid);
  const put=(d,sid,pid)=>{const old=a[d][sid];if(old)dut[old]?.delete(d);if(pid){a[d][sid]=pid;(dut[pid]??=new Map).set(d,sid)}else delete a[d][sid]};
  for(let pass=0;pass<6;pass++){let improved=0;
    for(const s of sl){const ds=days.filter(d=>a[d]?.[s.id]&&byId[a[d][s.id]]);
      for(const d1 of ds){const p1=a[d1][s.id];
        for(const d2 of ds){if(d2===d1)continue;const p2=a[d2][s.id];if(!p2||p2===p1||busy(p1,d2)||busy(p2,d1))continue;
          if(tryMove([p1,p2],()=>{put(d1,s.id,p2);put(d2,s.id,p1)},()=>{put(d1,s.id,p1);put(d2,s.id,p2)})){improved++;break}}
        const cur=a[d1][s.id];for(const q of pools[s.id]){if(q.id===cur||busy(q.id,d1)||L[q.id]?.has(d1))continue;
          if(tryMove([cur,q.id],()=>put(d1,s.id,q.id),()=>put(d1,s.id,cur))){improved++;break}}}}
    if(!improved)break}
  return a}

/* 확정된 당직표에서 병원 규칙 위반 찾기 */
function ruleIssues(ym,a,ppl,byId,duty){const out=[],ctx=ruleCtx(ym),H=holSet(),days=mDays(ym),all=slots(ym);const isH=d=>isHol(d,H);
  for(const p of ppl){const m=duty[p.id];const q=quotaOf(p);const mine=days.filter(d=>m?.has(d));
    if(q&&mine.length>q[1])out.push({pid:p.id,msg:'월 '+mine.length+'회 — 상한 '+q[1]+'회 초과',rule:true});
    if(q&&mine.length<q[0]&&all.some(s=>s.mode==='auto'&&pool(s,[p]).length))out.push({pid:p.id,msg:'월 '+mine.length+'회 — 하한 '+q[0]+'회 미달',rule:true});
    if(!m)continue;const o=new Set([...m.keys()].map(di));const cnt={},hc={},wk={};
    for(const d of mine){const s=all.find(x=>x.id===m.get(d));if(!s)continue;const oo=new Set(o);oo.delete(di(d));
      const X={cnt,hc,wk,a,slots:all,byId,ctx,isHol:isH};cnt[p.id]=0;// 횟수 상한은 위에서 한 번만
      const br=ruleBreaks(p,d,s,oo,X).filter(x=>!x.startsWith('월 상한'));
      hc[p.id]=(hc[p.id]||0)+(isH(d)?1:0);wk[p.id+'|'+weekKey(d)]=(wk[p.id+'|'+weekKey(d)]||0)+1;
      for(const b of br)out.push({d,pid:p.id,msg:'병원 규칙: '+b,rule:true})}}
  const seen=new Set();return out.filter(x=>{const k=x.d+'|'+x.pid+'|'+x.msg.replace(/\(.*?\)/,'');if(seen.has(k))return false;seen.add(k);return true})}

/* ================= 규칙 검사 ================= */
function validate(ym,a){a=a||S.sched[ym]?.a||{};const days=mDays(ym),H=holSet(),r=cfg().rules,ppl=people(ym),L=leaveMap(ym),P=prefMap(ym),byId=Object.fromEntries(ppl.map(p=>[p.id,p]));
  const sl=slots(ym);const issues=[];const st={};const prev=S.sched[shiftYm(ym,-1)]?.a||{};const duty={};
  for(const src of [prev,a])for(const[d,row]of Object.entries(src||{}))for(const[sid,v]of Object.entries(row||{}))if(byId[v]&&!isTurnId(sid))(duty[v]??=new Map).set(d,sid);
  const G0=gapsOf(ym);for(const d of days){const seen={};for(const s of sl){const v=a[d]?.[s.id];if(!v){if(s.mode==='auto'&&!gapSkip(G0,s,d))issues.push({d,msg:s.name+' 빈칸',hard:true});continue}
    if(s.mode!=='auto')continue;if(!byId[v]){issues.push({d,msg:s.name+': 명단에 없는 사람',hard:true});continue}
    if(seen[v])issues.push({d,pid:v,msg:'같은 날 두 당직 그룹 ('+seen[v]+', '+s.name+')',hard:true});seen[v]=s.name;
    if(P.off[v]?.has(d))issues.push({d,pid:v,msg:'본인 「당직 불가 희망」 날에 배정',pref:true})}}
  const autoIds=new Set(sl.filter(s=>s.mode==='auto').flatMap(s=>pool(s,ppl).map(p=>p.id)));const slById=Object.fromEntries(sl.map(s=>[s.id,s]));const TM=new Set(sl.filter(s=>s.mode==='turn').flatMap(s=>pool(s,ppl).map(p=>p.id)));
  for(const p of ppl){const m=duty[p.id];if(!m&&!autoIds.has(p.id))continue;const mi=new Set([...(m?.keys()||[])].map(di));
    let wn=0,hn=0,hours=0,lv=0;const wkFree={};
    for(const d of days){const hol=isHol(d,H),k=weekKey(d);wkFree[k]??=false;
      if(L[p.id]?.has(d)){lv++;wkFree[k]=true;if(m?.has(d))issues.push({d,pid:p.id,msg:'휴가·제외일에 당직',hard:true});continue}
      const dn=m?.has(d),post=mi.has(di(d)-1);
      if(dn){hol?hn++:wn++;const ds=slById[m.get(d)];hours+=ds&&hasTimes(ds)?workHours(ds,d):(hol?r.holH:r.dayH+r.nightH)-r.breakDuty+effHand(hol?r.holH:r.dayH+r.nightH)/60;if(p.noNight)issues.push({d,pid:p.id,msg:'야간·휴일 근무 제한 대상에게 당직',hard:true})}
      else if(post||hol)wkFree[k]=true;else if(TM.has(p.id)){const tt=Object.entries(a[d]||{}).filter(([k2,v2])=>isTurnId(k2)&&v2===p.id);if(tt.length)tt.forEach(([k2])=>{hours+=workHours(slById[k2],d)});else wkFree[k]=true}else hours+=r.dayH-r.breakDay;
      if(dn&&post)issues.push({d,pid:p.id,msg:'연속 이틀 당직 (휴식 '+r.restMin+'시간 미확보)',hard:true})}
    const work=days.length-lv,avg=work>0?hours/(work/7):0;let mx28=0;for(const d of days){const i=di(d);let c=0;for(let k=0;k<28;k++)if(mi.has(i-k))c++;mx28=Math.max(mx28,c)}
    for(const[k,v]of Object.entries(wkFree))if(days.includes(k)&&days.includes(add(k,6))&&!v)issues.push({d:k,pid:p.id,msg:'주 1일(24시간) 휴일 없음',hard:true});
    if(avg>r.weekMax+r.weekEdu)issues.push({pid:p.id,msg:'주 평균 '+avg.toFixed(1)+'시간 — 상한 '+(r.weekMax+r.weekEdu)+'시간 초과',hard:true});
    else if(avg>r.weekMax)issues.push({pid:p.id,msg:'주 평균 '+avg.toFixed(1)+'시간 — 교육목적 추가 범위(+'+r.weekEdu+') 사용'});
    if(mx28>nwm(p,r)*4)issues.push({pid:p.id,msg:'28일 중 당직 '+mx28+'회 — 4주 평균 주 '+nwm(p,r)+'회 초과',hard:true});
    st[p.id]={wn,hn,tot:wn+hn,avg,mx28,lv}}
  if(staff()||isDept())issues.push(...ruleIssues(ym,a,ppl,byId,duty));
  issues.push(...opsIssues(ym,a));
  {const cont=Math.max(r.holH,r.dayH+r.nightH)+effHand(Math.max(r.holH,r.dayH+r.nightH))/60;if(cont>r.contMax)issues.push({msg:'당직 1회 연속 '+cont.toFixed(1)+'시간 (휴게·인수인계 포함) — 연속 수련 상한 '+r.contMax+'시간 초과'+(cont<=r.contMax+4?' (응급·비상 시에만 28시간까지 허용, 수련규정 제24조)':'')+' — 설정 확인',hard:true})}
  return{issues,st,byId}}

/* ================= 화면: 공통 ================= */
function personLine(p){if(!p)return'';if(p.prof)return esc(p.dept+' · 교수(전문의)');return esc(p.dept==='인턴'?'인턴 · '+(rot(p)||'')+' 순환':p.dept+(p.sub?' '+p.sub:'')+' · '+(yr(p)?p.year+'년차':p.year)+(p.note?' · '+p.note:''))}
function telHtml(tel){return tel?'<div class="tel"><b class="num">'+esc(tel)+'</b><a href="tel:'+esc(tel.replace(/[^\d+]/g,''))+'">전화</a><button data-copy="'+esc(tel)+'">복사</button></div>':''}
function setBanner(){const b=[];if(BE.mode==='local'&&!planA())b.push('<b>로컬 시험 모드</b> — Firebase 설정 전이라 이 브라우저에만 저장됩니다. 설치 안내에 따라 firebase-config.js를 채우면 모든 병동이 같은 당직표를 봅니다.');
  if(staff()&&!Object.keys(S.rosters).length)b.push((planA()&&staff()?'전공의 명단이 없습니다. 아래 「① 전공의 명단·연락처」 칸에 「전공의 현황」 엑셀을 올리세요.':'전공의 명단이 없습니다. <a href="#roster">전공의 명단</a>에서 월별 명단 엑셀을 불러오세요.'));
  else if(S.me?.role==='admin'&&!(S.cfg?.slots))b.push('당직 그룹·병동 연결이 <b>예시</b> 상태입니다. <a href="#setup">규칙·병동 설정</a>에서 병원에 맞게 고쳐 저장하세요.');
  if(!navigator.onLine)b.unshift('<b>인터넷 연결이 끊겼습니다</b> — 마지막으로 받은 당직표를 보여 줍니다. 연결되면 자동으로 새로 고칩니다.');
  if(S.me&&isAppr()&&cfg().approval&&!planA()){const rq=Object.entries(S.sched).filter(([,v])=>v?.appr?.st==='요청'&&!v.pub).map(([k])=>k);if(rq.length)b.push('<b>결재 요청</b>: '+rq.join(', ')+' 당직표 — <a href="#month">월 당직표·편성</a>에서 승인하세요.')}
  {const db=demoBanner();if(db&&S.me)b.unshift(db)}
  if(S.me?.qr)b.push('<b>'+esc(S.me.ward)+'</b> QR 보기 — 로그인 없이 지금 당직을 봅니다. 휴대폰 메뉴의 「홈 화면에 추가」를 해 두면 다음부터 바로 열립니다.');
  $('#banner').innerHTML=S.alerts.map(a=>'<div class="alertp"><div style="flex:1"><b style="color:#7c3aed">당직이 바뀌었습니다</b> <span class="hint num">'+fmtT(a.at)+'</span><pre>'+esc(a.lines.join('\n'))+'</pre></div><button class="sm" data-adismiss="'+a.id+'">확인</button></div>').join('')+b.map(x=>'<p class="banner">'+x+'</p>').join('');headBtns();$('#mode').textContent=BE.mode==='local'?(planA()?(setupMiss().length?'처음 설정 필요':'병동 게시 준비됨'):'로컬 시험 모드'):S.ready?'실시간 공유 중':'연결 안 됨'}

/* 지금 당직 + 콜 */
function callsFor(date,sid){return S.calls.filter(c=>c.date===date&&c.slotId===sid&&c.ward===S.ward).sort((a,b)=>b.at-a.at)}
function callBar(s,date,pid){if(!cfg().callLog)return{html:'',esc:false};const c=callsFor(date,s.id)[0];const r=cfg().rules;const canCall=S.me&&['ward','view','edu','admin'].includes(S.me.role)&&S.ward&&S.ward!=='전체';
  if(!canCall)return{html:'',esc:false};
  if(!c||c.status==='응답')return{html:'<div class="callbar">'+(c?'<span class="st good">'+fmtT(c.resAt||c.at)+' 응답 받음</span>':'')+'<button class="sm" data-call="'+esc(s.id)+'" data-date="'+date+'" data-pid="'+esc(pid)+'">연락함 (기록)</button></div>',esc:false};
  const mins=Math.floor((NOW()-c.at)/60000);const late=c.status==='무응답'||mins>=+r.escMin;const nx=nextLevel(s,ymOf(date));
  const nxt=nx?(()=>{const v=dutyOf(date,nx.id);const p=pName(v);return '다음 단계: <b>'+esc(nx.name)+'</b> '+esc(p?p.name:(v||'미배정'))+(p?.tel?' · <span class="num">'+esc(p.tel)+'</span>':'')})():'다음 단계: 진료과 당직 교수(전문의)·의국장에게 연락하세요.';
  return{esc:late,html:'<div class="callbar"><span class="st '+(late?'bad':'')+'">'+fmtT(c.at)+' 연락 · '+mins+'분 경과'+(c.status==='무응답'?' · 무응답 처리':'')+'</span>'+(late?'<span style="flex:1 1 100%">'+nxt+'</span>':'')+
    '<button class="sm" data-cres="'+esc(c.id)+'">응답 받음</button>'+(c.status!=='무응답'?'<button class="sm" data-cno="'+esc(c.id)+'">무응답</button>':'')+'</div>'}}
function blockHtml(s,e){if(e.regular)return '<div class="blk reg"><div class="bl">'+esc(e.label)+'</div><div class="who-n">담당 주치의·의국</div><div class="meta">정규 근무시간에는 주치의에게 먼저 연락</div></div>';
  const ym=ymOf(e.date),sc=S.sched[ym],v=sc?.a?.[e.date]?.[s.id],p=v?pName(v):null;
  return '<div class="blk'+(v?'':' empty')+'"><div class="bl">'+esc(e.label)+(sc&&!sc.pub?' <span class="draft">임시</span>':'')+'</div><div class="who-n">'+(p?esc(p.name):v?esc(v):'미배정')+'</div><div class="meta">'+(p?personLine(p):'')+'</div>'+telHtml(p?.tel||'')+'</div>'}
function tagHtml(s,date,H2){const head='<div class="slot"><span>'+esc(s.name)+'</span><span class="lv">'+LV(s.level)+'</span></div>';
  if(H2)return '<div class="tag'+(+s.level>1?' l2':'')+'">'+head+H2.list.map(e=>blockHtml(s,e)).join('')+'</div>';
  const sc=S.sched[ymOf(date)],v=sc?.a?.[date]?.[s.id]||'',p=v?pName(v):null;const cb=callBar(s,date,v);
  return '<div class="tag'+(+s.level>1?' l2':'')+(v?'':' empty')+(cb.esc?' esc':'')+'">'+head.replace('</span><span class="lv">',(sc&&!sc.pub?'<span class="draft">임시</span>':'')+'</span><span class="lv">')+'<div class="who-n">'+(p?esc(p.name):v?esc(v):'미배정')+'</div><div class="meta">'+(p?personLine(p):s.mode==='auto'?'수련교육부 편성 전':'수동 입력 당직 그룹')+'</div>'+telHtml(p?.tel||'')+cb.html+'</div>'}
