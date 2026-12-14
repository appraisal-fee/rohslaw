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

/* ---------- 수련환경평가 자료 (엑셀) ---------- */
async function exportEval(yy){if(!window.XLSX)await loadScript('https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js');const wb=XLSX.utils.book_new();const sum=[['월','상태','결재 승인','인턴','전공의','빈칸','법 위반','병원 규칙 경고','1인당 평균 당직','최대 당직','실제 기록']],chk=[['월','근거','점검 항목','결과','해당자']],per=[['월','성명','소속','연차·순환','평일 당직','주말·공휴일','합계','주 평균 추정 시간','28일 최대 당직','휴가일','실제 최장 연속(시간)','실제 최소 휴식(시간)','실제 최대 4주 평균(시간/주)']],call=[['월','병동','콜','응답','무응답','평균 응답(분)']];const tabs=[];
  for(const ym of tyMonths(+yy)){const mo=+ym.slice(5);const sc=S.sched[ym];if(!sc)continue;const v=validate(ym),c=compliance(ym),pp=people(ym),A=actualStats(ym)||{};const cc=Object.values(v.st).map(x=>x.tot).filter(x=>x>0);
    sum.push([ym,sc.pub?'확정':'임시',sc.appr?.okName||sc.appr?.okBy||'',pp.filter(p=>p.dept==='인턴').length,pp.filter(p=>p.dept!=='인턴').length,v.issues.filter(x=>/빈칸/.test(x.msg)).length,v.issues.filter(x=>x.hard&&!/빈칸/.test(x.msg)).length,c.rules,cc.length?+(cc.reduce((a,b)=>a+b,0)/cc.length).toFixed(1):0,cc.length?Math.max(...cc):0,S.actual?.[ym]?'있음':'']);
    for(const x of c.items)chk.push([ym,x.law,x.title,x.n?'위반 '+x.n+'건':'준수',(x.who||[]).join(', ')]);
    for(const[id,t]of Object.entries(v.st)){const p=v.byId[id];const a=A[id];per.push([ym,p.name,p.dept,p.dept==='인턴'?rot(p):p.year,t.wn,t.hn,t.tot,+t.avg.toFixed(1),t.mx28,t.lv,a?+a.maxC.toFixed(1):'',a&&a.minR!=null?+a.minR.toFixed(1):'',a?+a.max4.toFixed(1):''])}
    const byW={};for(const k of S.calls.filter(x=>x.ym===ym||ymOf(x.date)===ym)){const o=byW[k.ward]??={n:0,ok:0,no:0,t:0};o.n++;if(k.status==='응답'){o.ok++;if(k.resAt)o.t+=(k.resAt-k.at)/60000}if(k.status==='무응답')o.no++}
    for(const[w,o]of Object.entries(byW))call.push([ym,w,o.n,o.ok,o.no,o.ok?+(o.t/o.ok).toFixed(1):'']);
    const sl=slots(ym);tabs.push([mo+'월 당직표',[['날짜',...sl.map(s=>s.name)],...mDays(ym).map(d=>[fmtD(d),...sl.map(s=>{const x=sc.a?.[d]?.[s.id];return pName(x)?.name||x||''})])]])}
  if(sum.length<2)throw new Error(yy+' 수련연도 당직표가 없습니다');const add2=(n,rows,w)=>{const ws=XLSX.utils.aoa_to_sheet(rows);ws['!cols']=(w||rows[0].map(()=>14)).map(x=>({wch:x}));XLSX.utils.book_append_sheet(wb,ws,n)};
  add2('월별 요약',sum);add2('준수 점검',chk,[9,30,52,12,40]);add2('개인별 근무',per);add2('콜 응답',call);for(const[n,r]of tabs)add2(n,r,[10,...r[0].slice(1).map(()=>11)]);
  await fileOut('수련환경평가자료_'+yy+'.xlsx',new Blob([XLSX.write(wb,{type:'array',bookType:'xlsx'})]))}
function headBtns(){const ok='Notification' in window&&Notification.permission==='default'&&S.me&&['res','ward','view'].includes(S.me.role);$('#ntfBtn').hidden=!ok}
function lunar(d){if(!LUNF)return '';const p=LUNF.formatToParts(new Date(d+'T12:00:00+09:00'));return '음 '+(p.find(x=>x.type==='month')?.value||'')+'.'+(p.find(x=>x.type==='day')?.value||'')}
function sunLon(ms){const JD=(ms+69e3)/864e5+2440587.5,T=(JD-2451545)/36525,r=Math.PI/180;const L0=280.46646+36000.76983*T+0.0003032*T*T,M=(357.52911+35999.05029*T-0.0001537*T*T)*r;
  const C=(1.914602-0.004817*T-0.000014*T*T)*Math.sin(M)+(0.019993-0.000101*T)*Math.sin(2*M)+0.000289*Math.sin(3*M);const l=L0+C-0.00569-0.00478*Math.sin((125.04-1934.136*T)*r);return ((l%360)+360)%360}
function solarTerm(d){if(d in STC)return STC[d];const t0=Date.UTC(+d.slice(0,4),+d.slice(5,7)-1,+d.slice(8,10))-9*36e5;const a=sunLon(t0);let b=sunLon(t0+864e5);if(b<a)b+=360;
  const ka=Math.floor(a/15),kb=Math.floor(b/15);return STC[d]=kb!==ka?TERMS[kb%24]:''}
/* 가톨릭 교회력 (한국 천주교 전례력 기준: 공현·승천·성체성혈은 주일에 지냄) */
function easter(y){const a=y%19,b=Math.floor(y/100),c=y%100,d=Math.floor(b/4),e=b%4,f=Math.floor((b+8)/25),g=Math.floor((b-f+1)/3),h=(19*a+b-d-g+15)%30,i=Math.floor(c/4),k=c%4,l=(32+2*e+2*i-h-k)%7,m=Math.floor((a+11*h+22*l)/451);
  const x=h+l-7*m+114;return y+'-'+pad(Math.floor(x/31))+'-'+pad(x%31+1)}
function litYear(y){if(LITC[y])return LITC[y];const M={};const dow=d=>pd(d).getDay();const set=(d,n,c,rk)=>{if(!M[d]||M[d].r<rk)M[d]={n,c,r:rk}};const E=easter(y),ash=add(E,-46);
  let ep=y+'-01-02';while(dow(ep))ep=add(ep,1);const bap=+ep.slice(8)>=7?add(ep,1):add(ep,7);
  set(y+'-01-01','천주의 성모 마리아 대축일','백',4);set(ep,'주님 공현 대축일','백',4);set(bap,'주님 세례 축일','백',3);
  for(let s=dow(bap)?add(bap,6):add(bap,7),n=2;s<ash;s=add(s,7),n++)set(s,'연중 제'+n+'주일','녹',2);
  set(ash,'재의 수요일','자',4);for(let i=1;i<=5;i++)set(add(ash,4+7*(i-1)),'사순 제'+i+'주일',i===4?'장미':'자',4);
  set(add(E,-7),'주님 수난 성지 주일','홍',5);set(add(E,-3),'주님 만찬 성목요일','백',5);set(add(E,-2),'주님 수난 성금요일','홍',5);set(add(E,-1),'부활 성야','백',5);set(E,'주님 부활 대축일','백',6);
  set(add(E,7),'부활 제2주일 (하느님의 자비 주일)','백',5);for(let i=3;i<=6;i++)set(add(E,7*(i-1)),'부활 제'+i+'주일','백',4);
  set(add(E,42),'주님 승천 대축일','백',4);set(add(E,49),'성령 강림 대축일','홍',5);set(add(E,56),'삼위일체 대축일','백',4);set(add(E,63),'그리스도의 성체 성혈 대축일','백',4);set(add(E,68),'예수 성심 대축일','백',4);
  const ck=add(advent1(y),-7);for(let s=add(E,56);s<ck;s=add(s,7))set(s,'연중 제'+(34-(di(ck)-di(s))/7)+'주일','녹',2);set(ck,'그리스도 왕 대축일','백',4);
  for(let i=0;i<4;i++)set(add(advent1(y),7*i),'대림 제'+(i+1)+'주일',i===2?'장미':'자',4);
  set(y+'-12-25','주님 성탄 대축일','백',6);let hf=null;for(let d=y+'-12-26';d<=y+'-12-31';d=add(d,1))if(!dow(d))hf=d;set(hf||y+'-12-30','성가정 축일','백',3);
  const holy=d=>d>=add(E,-7)&&d<=add(E,7);
  let jo=y+'-03-19';if(holy(jo))jo=add(E,-8);else if(!dow(jo))jo=add(jo,1);set(jo,'성 요셉 대축일','백',3.5);
  let an=y+'-03-25';if(holy(an))an=add(E,8);else if(!dow(an)&&an>=ash)an=add(an,1);set(an,'주님 탄생 예고 대축일','백',3.5);
  let im=y+'-12-08';if(!dow(im))im=add(im,1);set(im,'원죄 없이 잉태되신 복되신 동정 마리아 대축일 (한국 교회 수호자)','백',3.5);
  for(const[md,n,c,rk]of [['02-02','주님 봉헌 축일','백',2.5],['06-24','성 요한 세례자 탄생 대축일','백',3.5],['06-29','성 베드로와 성 바오로 사도 대축일','홍',3.5],['07-05','성 김대건 안드레아 사제 순교자 대축일','홍',3.5],['08-06','주님의 거룩한 변모 축일','백',2.5],['08-15','성모 승천 대축일','백',3.5],['09-14','성 십자가 현양 축일','홍',2.5],['09-20','한국 순교자 대축일','홍',3.5],['11-01','모든 성인 대축일','백',3.5],['11-02','위령의 날','자',2.6],['11-09','라테라노 대성전 봉헌 축일','백',2.5]])set(y+'-'+md,n,c,rk);
  return LITC[y]=M}
function daySub(d,o=calOpt()){const out=[];{const a=spLabel(d);if(a)out.push({t:a,k:'anniv'})}if(o.lunar){const l=lunar(d);if(l)out.push({t:l,k:'lun'})}if(o.term){const t=solarTerm(d);if(t)out.push({t,k:'term'})}if(o.lit){const x=litDay(d);if(x)out.push({t:x.n,k:'lit',c:x.c})}return out}
