/* ---------- 내 캘린더 (.ics) ---------- */
function icsFor(pid){const r=cfg().rules,t=ymd(NOW()),from=add(t,-31);const ms=[...new Set([ymOf(from),ymOf(t),shiftYm(ymOf(t),1),shiftYm(ymOf(t),2)])];
  const st=x=>x.replace(/-/g,'')+'T';const tm=s=>s.replace(':','')+'00';const now=new Date().toISOString().replace(/[-:]/g,'').replace(/\.\d+/,'');
  const L=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//oncall//KO','CALSCALE:GREGORIAN','METHOD:PUBLISH','X-WR-CALNAME:내 당직','X-WR-TIMEZONE:Asia/Seoul','BEGIN:VTIMEZONE','TZID:Asia/Seoul','BEGIN:STANDARD','DTSTART:19700101T000000','TZOFFSETFROM:+0900','TZOFFSETTO:+0900','TZNAME:KST','END:STANDARD','END:VTIMEZONE'];
  const seq=Math.floor(Date.now()/60000)%2000000000;const mine=new Set();let n=0;
  for(const m of ms){const a=S.sched[m]?.a||{};for(const d of mDays(m)){if(d<from)continue;for(const s of slots(m)){if(a[d]?.[s.id]!==pid)continue;mine.add(d+'|'+s.id);n++;const hol=isHol(d);
    L.push('BEGIN:VEVENT','UID:'+pid+'-'+d+'-'+s.id+'@oncall','DTSTAMP:'+now,'SEQUENCE:'+seq,'DTSTART;TZID=Asia/Seoul:'+st(d)+tm(hol?r.dayStart:nsOf(d)),'DTEND;TZID=Asia/Seoul:'+st(add(d,1))+tm(r.dayStart),'SUMMARY:'+s.name+(hol?' (24시간)':''),'DESCRIPTION:'+(S.sched[m]?.pub?'확정':'임시')+' 당직 · 다음 날 '+r.dayStart+' 교대','BEGIN:VALARM','ACTION:DISPLAY','DESCRIPTION:당직 1시간 전','TRIGGER:-PT60M','END:VALARM','END:VEVENT')}}
    for(const h of S.sched[m]?.hist||[])if(h.from===pid&&h.d>=from&&!mine.has(h.d+'|'+h.s)&&a[h.d]?.[h.s]!==pid){mine.add(h.d+'|'+h.s);const s=slots(m).find(x=>x.id===h.s);
      L.push('BEGIN:VEVENT','UID:'+pid+'-'+h.d+'-'+h.s+'@oncall','DTSTAMP:'+now,'SEQUENCE:'+seq,'STATUS:CANCELLED','DTSTART;TZID=Asia/Seoul:'+st(h.d)+tm(isHol(h.d)?r.dayStart:nsOf(h.d)),'DTEND;TZID=Asia/Seoul:'+st(add(h.d,1))+tm(r.dayStart),'SUMMARY:(취소) '+(s?.name||'당직'),'END:VEVENT')}}
  L.push('END:VCALENDAR');return{text:L.join('\r\n'),n}}
function saveFile(name,text,type){fileOut(name,new Blob([text],{type}))}
function renderAppr(ym,sc){const on=cfg().approval,st=apprSt(sc),a=sc?.appr||{},b=$('#pubBtn');$('#apprNo').hidden=true;$('#apprMemo').hidden=true;
  if(!on){b.textContent=sc?.pub?'확정 해제 (임시로)':'이 달 당직표 확정';b.className=sc?.pub?'':'pri';b.disabled=false;$('#apprInfo').textContent='';return}
  b.disabled=false;
  if(st==='확정'){b.textContent='확정 해제 (임시로)';b.className='';b.disabled=!isAppr()}
  else if(st==='요청'){if(isAppr()){b.textContent='승인·확정';b.className='pri';$('#apprNo').hidden=false;$('#apprMemo').hidden=false}else{b.textContent='결재 요청 취소';b.className=''}}
  else{b.textContent=isAppr()?'확정 (결재권자)':'결재 요청';b.className='pri'}
  $('#apprInfo').innerHTML='결재: '+(st==='확정'?'<span class="good">확정</span> · '+esc(a.okName||a.okBy||'')+' '+(a.okAt||sc.pubAt?fmtT(a.okAt||sc.pubAt):''):st==='요청'?'<b class="rulec">결재 요청 중</b> · '+esc(a.reqName||a.reqBy)+' '+fmtT(a.reqAt)+(isAppr()?'':' — 결재권자 승인을 기다립니다'):st==='반려'?'<span class="bad">반려</span> · '+esc(a.noName||a.noBy||'')+' '+fmtT(a.noAt)+(a.memo?' — '+esc(a.memo):''):'작성 중 (결재 전)')+(a.reqAt&&st==='확정'?' · 요청 '+esc(a.reqName||a.reqBy||'')+' '+fmtT(a.reqAt):'')}
async function pubClick(ym){const sc=S.sched[ym]||{ym,a:{}};const me={id:S.me.id,name:S.me.name||S.me.id},now=Date.now();
  if(!cfg().approval){await setSched(ym,sc.a||{},{pub:!sc.pub});logAct(ym+(sc.pub?' 확정 해제':' 당직표 확정'));return}
  const st=apprSt(sc),a=sc.appr||{};
  if(st==='확정'){if(!isAppr())return alertMsg('확정 해제는 결재권자만 할 수 있습니다.');await setSched(ym,sc.a||{},{pub:false,appr:{...a,st:'해제',offBy:me.id,offAt:now}});logAct(ym+' 확정 해제');return}
  if(st==='요청'){if(isAppr()){await setSched(ym,sc.a||{},{pub:true,appr:{...a,st:'승인',okBy:me.id,okName:me.name,okAt:now}});logAct(ym+' 당직표 결재 승인·확정')}else{await setSched(ym,sc.a||{},{appr:{st:'작성'}});logAct(ym+' 결재 요청 취소')}return}
  if(isAppr()){await setSched(ym,sc.a||{},{pub:true,appr:{st:'승인',reqBy:me.id,reqName:me.name,reqAt:now,okBy:me.id,okName:me.name,okAt:now}});logAct(ym+' 당직표 확정 (결재권자)')}
  else{await setSched(ym,sc.a||{},{appr:{st:'요청',reqBy:me.id,reqName:me.name,reqAt:now}});logAct(ym+' 당직표 결재 요청')}}
function apprBox(sc,cols){const a=sc?.appr||{};const c=(t,n,at)=>'<td><div class="ab-t">'+t+'</div><div class="ab-n">'+esc(n||'')+'</div><div class="ab-d num">'+(at?fmtT(at):'')+'</div></td>';
  return '<table class="abox"><tbody><tr><th>결재</th>'+(cols?cols.map(t=>c(t,'',null)).join(''):c('담당',a.reqName||a.reqBy,a.reqAt)+c('승인',sc?.pub?(a.okName||a.okBy||''):'',sc?.pub?(a.okAt||sc.pubAt):null))+'</tr></tbody></table>'}

/* ---------- 실제 근무 기록 (출퇴근) ---------- */
function xlTime(v,base){if(v==null||v==='')return null;if(typeof v==='number'){if(v>=1){const d=new Date(Math.round((v-25569)*864e5));return new Date(d.getUTCFullYear(),d.getUTCMonth(),d.getUTCDate(),d.getUTCHours(),d.getUTCMinutes())}const mm=Math.round(v*1440);const d=pd(base);d.setMinutes(mm);return d}
  const s=String(v).trim();let m=s.match(/(\d{4})\D(\d{1,2})\D(\d{1,2})\D+(\d{1,2}):(\d{2})/);if(m)return new Date(+m[1],+m[2]-1,+m[3],+m[4],+m[5]);
  m=s.match(/^(\d{1,2}):?(\d{2})/);if(m&&base){const d=pd(base);d.setHours(+m[1],+m[2]);return d}return null}
function xlDate(v){if(v==null||v==='')return null;if(typeof v==='number'){const d=new Date(Math.round((v-25569)*864e5));return d.getUTCFullYear()+'-'+pad(d.getUTCMonth()+1)+'-'+pad(d.getUTCDate())}return normDate(String(v).trim().split(/\s+/)[0])}
async function readActual(f,ym){const box=$('#actSum');box.innerHTML='<p class="hint">읽는 중…</p>';
  try{if(!window.XLSX)await loadScript('https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js');const wb=XLSX.read(await f.arrayBuffer());const rows=XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]],{header:1,defval:null,raw:true});
    const hi=rows.findIndex(r=>r&&r.some(c=>/사번|아이디|^ID$|성명|이름/i.test(String(c??'')))&&r.some(c=>/출근|시작|^IN$/i.test(String(c??''))));if(hi<0)throw new Error('「사번(또는 성명)·출근」 머리글을 찾지 못했습니다');
    const H=rows[hi].map(c=>String(c??'').trim());const col=re=>H.findIndex(c=>re.test(c));const ci=col(/사번|아이디|^ID$/i),cn=col(/성명|이름/),cd=col(/날짜|일자|근무일/),cin=col(/출근|시작|^IN$/i),cout=col(/퇴근|종료|^OUT$/i);
    if(cin<0||cout<0)throw new Error('출근·퇴근 열을 찾지 못했습니다');const ppl=people(ym);const byName={};ppl.forEach(p=>(byName[p.name]??=[]).push(p));const out={};let n=0,skip=0;
    for(const r of rows.slice(hi+1)){if(!r)continue;let pid=ci>=0&&r[ci]!=null?String(r[ci]).trim():'';if(!ppl.some(p=>p.id===pid)){const c=cn>=0?byName[String(r[cn]??'').trim()]:null;pid=c&&c.length===1?c[0].id:''}
      const d=cd>=0?xlDate(r[cd]):null;const s=xlTime(r[cin],d),e0=xlTime(r[cout],d);if(!pid||!s||!e0){if(r.some(x=>x!=null&&x!==''))skip++;continue}let e=e0;while(e<=s)e=new Date(+e+864e5);
      (out[pid]??=[]).push([+s,+e]);n++}
    if(!n)throw new Error('읽은 기록이 없습니다 (사번·성명이 명단과 맞는지 확인)');for(const k of Object.keys(out))out[k].sort((a,b)=>a[0]-b[0]);
    await BE.set('actual/'+ym,{ym,rows:out,n,src:f.name,at:Date.now()});logAct(ym+' 실제 근무 기록 '+n+'건 불러옴');$('#actMsg').textContent=n+'건을 불러왔습니다'+(skip?' · 사번·성명이 명단에 없거나 시각이 비어 '+skip+'줄 건너뜀':'')+'.'}
  catch(err){box.innerHTML='';$('#actMsg').innerHTML='<span class="bad">근무 기록을 읽지 못했습니다: '+esc(err.message)+'</span>'}}
function actualStats(ym){const cur=S.actual?.[ym]?.rows;if(!cur)return null;const prev=S.actual?.[shiftYm(ym,-1)]?.rows||{};const out={};
  for(const[pid,ss0]of Object.entries(cur)){const ss=[...(prev[pid]||[]),...ss0].sort((a,b)=>a[0]-b[0]);let maxC=0,minR=Infinity,cn=0,rn=0;const r=cfg().rules;
    for(let i=0;i<ss.length;i++){const h=(ss[i][1]-ss[i][0])/36e5;if(ss0.includes(ss[i])){maxC=Math.max(maxC,h);if(h>r.contMax+4)cn++}if(i&&ss0.includes(ss[i])){const g=(ss[i][0]-ss[i-1][1])/36e5;if(g>=0){minR=Math.min(minR,g);if(g<r.restMin)rn++}}}
    const wk={};for(const s of ss){const k=weekKey(ymd(new Date(s[0])));wk[k]=(wk[k]||0)+(s[1]-s[0])/36e5}const ks=Object.keys(wk).sort();let max4=0;
    for(let i=0;i<ks.length;i++){const w=ks.slice(Math.max(0,i-3),i+1);if(!w.some(k=>k.startsWith(ym)||ymOf(add(k,6))===ym))continue;max4=Math.max(max4,w.reduce((t,k)=>t+wk[k],0)/Math.max(w.length,Math.min(4,ks.length)))}
    out[pid]={days:ss0.length,maxC,minR:minR===Infinity?null:minR,max4,cn,rn}}return out}
function actualItems(ym){const A=actualStats(ym);if(!A)return[];const r=cfg().rules;const nm=id=>pName(id)?.name||id;const who=f=>Object.entries(A).filter(([,x])=>f(x)).map(([id])=>nm(id));
  const lim=r.weekMax+r.weekEdu;const w1=who(x=>x.cn),w2=who(x=>x.rn),w3=who(x=>x.max4>lim);
  return[{law:'전공의법 제7조 (실제 기록)',title:'실제 출퇴근 기준 연속 근무 '+(r.contMax+4)+'시간 이내 (응급 +4시간 포함)',n:Object.values(A).reduce((t,x)=>t+x.cn,0),who:w1},
    {law:'전공의법 제7조 (실제 기록)',title:'실제 출퇴근 기준 근무 사이 '+r.restMin+'시간 이상 휴식',n:Object.values(A).reduce((t,x)=>t+x.rn,0),who:w2},
    {law:'전공의법 제7조 (실제 기록)',title:'실제 출퇴근 기준 4주 평균 주 '+lim+'시간 이내 (휴게 포함 재원시간)',n:w3.length,who:w3}]}
function renderActual(ym){watch('actual/'+ym);watch('actual/'+shiftYm(ym,-1));const d=S.actual?.[ym];$('#actDel').hidden=!d;const A=actualStats(ym);const r=cfg().rules;
  if(!d){$('#actSum').innerHTML='<p class="hint" style="margin:6px 0 0">이 달 실제 근무 기록이 없습니다. 넣으면 준수 점검표에 「실제 기록」 항목이 추가됩니다.</p>';return}
  const rows=Object.entries(A).map(([id,x])=>({p:pName(id),x})).filter(o=>o.p).sort((a,b)=>b.x.max4-a.x.max4);
  $('#actSum').innerHTML='<p class="hint" style="margin:6px 0">'+esc(d.src||'')+' · '+d.n+'건 · '+fmtT(d.at)+'</p><div class="scroll"><table class="stack"><thead><tr><th>성명</th><th>소속</th><th class="n">근무 기록</th><th class="n">최장 연속</th><th class="n">최소 휴식</th><th class="n">최대 4주 평균</th></tr></thead><tbody>'+rows.map(({p,x})=>'<tr><td>'+esc(p.name)+'</td><td>'+esc(p.dept)+'</td><td class="n">'+x.days+'회</td><td class="n'+(x.cn?' bad':'')+'">'+x.maxC.toFixed(1)+'시간</td><td class="n'+(x.rn?' bad':'')+'">'+(x.minR==null?'—':x.minR.toFixed(1)+'시간')+'</td><td class="n'+(x.max4>r.weekMax+r.weekEdu?' bad':x.max4>r.weekMax?' rulec':'')+'">'+x.max4.toFixed(1)+'시간/주</td></tr>').join('')+'</tbody></table></div>'}

/* ---------- 인력 보고서 ---------- */
function renderReport(){const base=curYm();const ks=[...new Set([shiftYm(base,1),base,...Object.keys(S.sched).filter(k=>S.sched[k]),...Object.keys(S.rosters)])].sort().reverse();const ym=$('#rpYm').value||base;
  $('#rpYm').innerHTML=ks.map(k=>'<option'+(k===ym?' selected':'')+'>'+k+'</option>').join('');for(let i=0;i<6;i++)watch('sched/'+shiftYm(ym,-i));watch('actual/'+ym);
  const[y,m]=ym.split('-');const c=compliance(ym),st=c.staff,ppl=people(ym),res=validate(ym),nI=ppl.filter(p=>p.dept==='인턴').length,nR=ppl.length-nI;const isI=x=>x.dept==='인턴';const tot=(f,k)=>st.rows.filter(f).reduce((t,x)=>t+x[k],0);
  const cnt=Object.values(res.st).map(x=>x.tot).filter(x=>x>0);const avg=cnt.length?cnt.reduce((a,b)=>a+b,0)/cnt.length:0,mx=cnt.length?Math.max(...cnt):0;const q=st.quota;
  const worst=st.rows.filter(x=>x.lackT).sort((a,b)=>b.lack-a.lack||b.lackT-a.lackT).slice(0,5);const bad=c.items.filter(x=>x.n);
  const trend=[];for(let i=5;i>=0;i--){const k=shiftYm(ym,-i);if(!S.sched[k])continue;const v=validate(k),pp=people(k),cc=Object.values(v.st).map(x=>x.tot).filter(x=>x>0);trend.push([k,pp.filter(p=>p.dept==='인턴').length,pp.length-pp.filter(p=>p.dept==='인턴').length,cc.length?(cc.reduce((a,b)=>a+b,0)/cc.length).toFixed(1):'—',cc.length?Math.max(...cc):'—',v.issues.filter(x=>x.hard).length,S.sched[k].pub?'확정':'임시'])}
  const qtxt=q?Object.entries(q).filter(([k])=>/인턴|레지던트|전공의|합계/.test(k)).map(([k,v])=>k+' '+v.cur+'/'+v.cap+'명'+(v.cap>v.cur?' ('+(v.cap-v.cur)+'명 부족)':'')).join(', '):'명단 엑셀의 정원·현원 표 없음';
  $('#rpBody').innerHTML='<div class="rphead"><div><h2 style="margin:0">인턴·전공의 인력 현황 및 당직 운영 보고</h2><p class="hint" style="margin:4px 0 0">'+y+'년 '+(+m)+'월 · 작성 '+esc(S.me?.name||'')+' · '+fmtT(Date.now())+'</p></div>'+apprBox(null,['담당','팀장','부장'])+'</div>'+
    '<h3>1. 요약</h3><ul class="rplist"><li>현원: 인턴 <b>'+nI+'명</b>, 전공의 <b>'+nR+'명</b> — 정원 대비 '+esc(qtxt)+'</li>'+
    '<li>당직 부담: 1인당 월 평균 <b>'+avg.toFixed(1)+'회</b>, 최대 <b>'+mx+'회</b> (자동 편성 대상자 기준)</li>'+
    '<li>법 준수: '+(c.ok?'<span class="good">전공의법·수련규칙·근로기준법 점검 항목 모두 준수</span>':'<span class="bad">위반 '+bad.reduce((t,x)=>t+x.n,0)+'건</span> — '+esc(bad.map(x=>x.title.split(' (')[0]).join(', ')))+(S.actual?.[ym]?' (실제 출퇴근 기록 포함)':' (계획 기준)')+'</li>'+
    '<li>규칙대로 당직을 돌리기 위한 부족 인원: 최소 기준 <b>'+tot(()=>1,'lack')+'명</b>, 1인당 월 '+st.tgt+'회 목표 기준 <b>'+tot(()=>1,'lackT')+'명</b> (인턴 '+tot(isI,'lackT')+'명 · 전공의 '+tot(x=>!isI(x),'lackT')+'명)</li>'+
    (worst.length?'<li>부족이 큰 당직: '+worst.map(x=>esc(x.name)+' '+x.have+'명 (목표 '+x.needT+'명)').join(', ')+'</li>':'')+'</ul>'+
    '<h3>2. 검토 의견</h3><ul class="rplist">'+(worst.some(x=>x.lack)?'<li>최소 인원에도 못 미치는 당직('+worst.filter(x=>x.lack).map(x=>esc(x.name)).join(', ')+')은 교수(전문의) 당직 보완 또는 인접 과 통합 당직 검토가 필요합니다.</li>':'')+(tot(()=>1,'lackT')?'<li>목표 횟수 기준 부족 인원은 정원 내 추가 모집·파견 조정 시 우선순위 자료로 활용할 수 있습니다.</li>':'')+(mx>st.tgt+3?'<li>1인당 최대 '+mx+'회로 편차가 큽니다. 소수 인원 과의 당직 부담 완화 방안이 필요합니다.</li>':'')+'<li>세부 근거는 당직표 2쪽 준수 점검표와 아래 표를 참조합니다.</li></ul>'+
    '<h3>3. 최근 6개월 추이</h3><div class="scroll"><table class="stack rep"><thead><tr><th>월</th><th class="n">인턴</th><th class="n">전공의</th><th class="n">1인당 평균 당직</th><th class="n">최대 당직</th><th class="n">법 위반</th><th>상태</th></tr></thead><tbody>'+(trend.map(t=>'<tr><td class="num">'+t[0]+'</td><td class="n">'+t[1]+'명</td><td class="n">'+t[2]+'명</td><td class="n">'+t[3]+'회</td><td class="n">'+t[4]+'회</td><td class="n'+(t[5]?' bad':'')+'">'+t[5]+'건</td><td>'+t[6]+'</td></tr>').join('')||'<tr><td colspan="7" class="hint">편성된 당직표가 없습니다.</td></tr>')+'</tbody></table></div>'+
    '<h3>4. 당직 그룹별 인력</h3>'+reportHtml({...c,items:[]},ym).replace(/^[\s\S]*?<h3>인력 현황[^<]*<\/h3>/,'')}
