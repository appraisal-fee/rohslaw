document.addEventListener('change',async e=>{const t=e.target;const ym=S.month||curYm();
 try{
  if(t.dataset.aid){await BE.updateAccount(t.dataset.aid,{[t.dataset.k]:t.value});logAct(t.dataset.aid+' 계정 '+t.dataset.k+' 변경');return}
  if(t.matches('#grid select,#grid input')){if(isDept()&&S.sched[ym]?.pub){alertMsg('확정된 달은 과에서 바꿀 수 없습니다. 수련교육부에 요청하세요.');render();return}if(isDept()&&['제출','점검완료'].includes(S.sched[ym]?.deptSt?.[S.me.ward]?.st)){alertMsg('제출한 당직표입니다. 고치려면 「제출 취소」를 먼저 누르세요.');render();return}const sc=S.sched[ym]||{a:{}};const a=structuredClone(sc.a||{});(a[t.dataset.d]??={});if(t.value)a[t.dataset.d][t.dataset.s]=t.value.trim();else delete a[t.dataset.d][t.dataset.s];await setSched(ym,a);
    logAct(fmtD(t.dataset.d)+' '+(slots(ym).find(x=>x.id===t.dataset.s)?.name||'')+' → '+(pName(t.value)?.name||t.value||'(비움)'));return}
  if(t.dataset.si!==undefined){const s=ED.slots[t.dataset.si];s[t.dataset.k]=t.dataset.k==='level'?+t.value:t.value;render();return}
  if(t.dataset.wi!==undefined){ED.wards[t.dataset.wi].name=t.value;return}
  if(t.dataset.dow){const k=$('#rSel').value,Rr=structuredClone(S.rosters[k]);const v=[...new Set([...t.value].filter(c=>'월화수목금토일'.includes(c)))].join('');t.value=v;Rr.people[t.dataset.i][t.dataset.dow]=v;await BE.set('rosters/'+k,Rr);logAct(Rr.people[t.dataset.i].name+' '+(t.dataset.dow==='dowOff'?'불가':'고정')+' 요일 '+(v||'없음'));return}
  if(t.dataset.nn!==undefined){const k=$('#rSel').value,R=structuredClone(S.rosters[k]);R.people[t.dataset.nn].noNight=t.checked;await BE.set('rosters/'+k,R);logAct(R.people[t.dataset.nn].name+' 야간·휴일 제외 '+(t.checked?'설정':'해제'));return}
  if(t.id==='hrDept'){HR.by[HR.dept]=hrRead($('#hrDeptForm'),true);HR.dept=t.value;$('#hrDeptForm').innerHTML=hrForm(HR.by[HR.dept]||{},true);render();return}
  if(t.closest&&t.closest('#hrCommon')){HR.common=hrRead($('#hrCommon'),false);return}
  if(t.closest&&t.closest('#hrDeptForm')){HR.by[HR.dept]=hrRead($('#hrDeptForm'),true);return}
  if(t.id==='hrYm'){render();return}
  if(t.id==='shDate'){const d=normDate(t.value);if(d)t.value=d.replaceAll('-','');render();return}
  if(['sFrom','sTo'].includes(t.id)){const d=normDate(t.value);if(d)t.value=d.replaceAll('-','');render();return}
  if(t.id==='sWard'||t.id==='tWard'){render();return}
  if(t.id==='fTel'){t.value=telFmt(t.value);return}
  if(t.id==='rSel'){REG.edit=null;render();return}
  if(['rSel','showTel','swTo','swKind','stYear','stGrp','cOnlyNo','tMode'].includes(t.id)){render();return}
  if(t.id==='spDate'){const d=normDate(t.value);if(d)t.value=d.replace(/-/g,'');return}
  if(['lvD','rqD'].includes(t.id)){t.value=parseDates(t.value).map(d=>d.replaceAll('-','')).join(', ')||t.value;return}
  if(['cFrom','cTo'].includes(t.id)){const d=normDate(t.value);if(d)t.value=d.replaceAll('-','');render();return}
  if(t.id==='xfile'&&t.files[0])readXlsx(t.files[0]);
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}});
$('#q').addEventListener('input',render);$('#sQ').addEventListener('input',render);
addEventListener('hashchange',render);

/* =====================================================================
   고도화: 공휴일 자동 · 교수 당직 · 병동 QR · 변경 알림 · 캘린더(.ics)
           확정 결재 · 실제 근무 기록 · 인력 보고서 · 평가 자료 · 앱 설치
   ===================================================================== */

/* ---------- 공휴일 자동 계산 (관공서의 공휴일에 관한 규정) ----------
   음력 날짜: 한국천문연구원 월력 기준. 노동절·제헌절은 2027년부터 반영(2026년 법 개정). */
const LUNAR={2025:['2025-01-29','2025-10-06','2025-05-05'],2026:['2026-02-17','2026-09-25','2026-05-24'],2027:['2027-02-07','2027-09-15','2027-05-13'],
  2028:['2028-01-27','2028-10-03','2028-05-02'],2029:['2029-02-13','2029-09-22','2029-05-20'],2030:['2030-02-03','2030-09-12','2030-05-09']};
const HOLC={};
const OLD_DEF_HOL='2026-12-25, 2027-01-01, 2027-02-05~2027-02-08, 2027-03-01, 2027-05-05, 2027-05-13, 2027-06-06, 2027-08-15, 2027-08-16, 2027-09-14~2027-09-16, 2027-10-03, 2027-10-04, 2027-10-09, 2027-10-11, 2027-12-25, 2027-12-27';
const HS={k:null,s:null};

/* ---------- 교수(전문의) 당직 ---------- */
const profOf=v=>{if(!v)return null;const s=String(v).trim();const p=(S.profs||[]).find(x=>x.name===s);return p?{id:s,name:p.name,dept:p.dept,tel:p.tel||'',year:'',note:'',prof:true}:null};

/* ---------- 병동 QR ---------- */
const qrUrl=k=>location.origin+location.pathname+'?w='+k;
addEventListener('afterprint',()=>{document.body.classList.remove('qrprint','a3','rpprint')});

/* ---------- 변경 알림 ---------- */
S.alerts=S.alerts||[];
const chgLine=(h,ym)=>fmtD(h.d)+' '+(slots(ym).find(s=>s.id===h.s)?.name||'')+': '+(pName(h.from)?.name||h.from||'(빈칸)')+' → '+(pName(h.to)?.name||h.to||'(빈칸)');

/* ---------- 확정 결재 ---------- */
const isAppr=()=>!!S.me&&(S.me.role==='admin'||(S.me.role==='edu'&&!!S.me.appr));
const apprSt=sc=>sc?.pub?'확정':sc?.appr?.st==='요청'?'요청':sc?.appr?.st==='반려'?'반려':'작성';

/* ---------- 앱 설치 · 알림 권한 · 오프라인 ---------- */
let instEv=null;addEventListener('beforeinstallprompt',e=>{e.preventDefault();instEv=e;$('#instBtn').hidden=false});
addEventListener('appinstalled',()=>{$('#instBtn').hidden=true});addEventListener('online',()=>render());addEventListener('offline',()=>render());
if('serviceWorker' in navigator&&(location.protocol==='https:'||location.hostname==='localhost')&&!inFrame&&!new URLSearchParams(location.search).has('nosw'))navigator.serviceWorker.register('sw.js').catch(e=>console.warn('sw',e));

/* ---------- 새 기능 버튼 ---------- */
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;const D=t.dataset;
 try{
  if(t.id==='instBtn'&&instEv){instEv.prompt();await instEv.userChoice;instEv=null;t.hidden=true;return}
  if(t.id==='ntfBtn'){const p=await Notification.requestPermission();t.hidden=p!=='default';if(p==='granted')osNote('당직 변경 알림이 켜졌습니다','앱이 열려 있으면 당직이 바뀔 때 알려 드립니다.');return}
  if(D.adismiss){S.alerts=S.alerts.filter(a=>a.id!==D.adismiss);render();return}
  if(t.id==='icsBtn'){const{text,n}=icsFor(S.me.pid);if(!n){$('#icsMsg').textContent='넣을 당직이 없습니다.';return}saveFile('내당직_'+ymd(NOW()).replace(/-/g,'')+'.ics',text,'text/calendar;charset=utf-8');$('#icsMsg').textContent='당직 '+n+'건을 파일로 받았습니다. 파일을 열면 휴대폰·구글 캘린더에 들어갑니다. 당직이 바뀌면 다시 받아 열면 고쳐집니다.';return}
  /* 결재 */
  if(t.id==='apprNo'){const ym=S.month||curYm();const sc=S.sched[ym];if(!sc)return;const memo=$('#apprMemo').value.trim();await setSched(ym,sc.a||{},{appr:{...(sc.appr||{}),st:'반려',noBy:S.me.id,noName:S.me.name||S.me.id,noAt:Date.now(),memo}});$('#apprMemo').value='';logAct(ym+' 당직표 결재 반려'+(memo?': '+memo:''));return}
  /* 변경 알림 */
  if(t.id==='ntfCopy'){const L=pendingNotes(S.month||curYm());try{await navigator.clipboard.writeText(L.map(x=>x.p.name+'\t'+(x.p.tel||'')+'\t'+x.msg).join('\n'));t.textContent='복사됨'}catch(_){t.textContent='복사 실패'}return}
  if(t.id==='ntfCsv'){const ym=S.month||curYm();download('당직변경_문자_'+ym.replace('-','')+'.csv',csv([['이름','휴대폰','문구'],...pendingNotes(ym).map(x=>[x.p.name,x.p.tel||'',x.msg])]));return}
  if(t.id==='ntfDone'){const ym=S.month||curYm();const sc=S.sched[ym];const idx=new Set(pendingNotes(ym).flatMap(x=>x.idx));const hist=(sc.hist||[]).map((h,i)=>idx.has(i)?{...h,sent:Date.now()}:h);await BE.merge('sched/'+ym,{hist});logAct(ym+' 변경 알림 보냄 표시 ('+idx.size+'건)');return}
  /* 교수 당직 */
  if(t.id==='pfPrev'||t.id==='pfNext'){S.pfMonth=shiftYm(S.pfMonth||curYm(),t.id==='pfPrev'?-1:1);render();return}
  if(t.id==='pfAdd'){const name=$('#pfName').value.trim(),dept=$('#pfDept').value.trim(),tel=telFmt($('#pfTel').value);if(!name||!dept){$('#pfMsg').textContent='이름과 진료과를 넣으세요.';return}
    const items=[...(S.profs||[])];if(items.some(p=>p.name===name)){$('#pfMsg').textContent='같은 이름이 이미 있습니다. 동명이인은 「이름(과)」처럼 구분해 넣으세요.';return}items.push({name,dept,tel});await BE.set('profs/list',{items,at:Date.now()});['#pfName','#pfTel'].forEach(s=>$(s).value='');$('#pfMsg').textContent=name+' 교수를 추가했습니다.';logAct('교수 명단 추가: '+name+' ('+dept+')');return}
  if(D.pfdel!==undefined){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='한 번 더';return}const items=[...(S.profs||[])];const p=items.splice(+D.pfdel,1)[0];await BE.set('profs/list',{items,at:Date.now()});logAct('교수 명단 삭제: '+p.name);return}
  if(t.id==='pfFill'){const ym=S.pfMonth||curYm(),sid=$('#pfSlot').value;if(!sid)return;const W=[0,1,2,3,4,5,6].map(i=>$('#pfW'+i).value.trim()),WH=$('#pfWH').value.trim();const a=structuredClone(S.sched[ym]?.a||{});let n=0;
    for(const d of mDays(ym)){const v=isHol(d)&&WH?WH:W[pd(d).getDay()];if(!v)continue;(a[d]??={})[sid]=v;n++}await setSched(ym,a,null,'교수 당직 요일 채우기');$('#pfMsg').textContent=n+'일을 채웠습니다.';logAct(ym+' 교수 당직 요일 채우기 '+n+'일');return}
  if(t.id==='pfPasteBtn'){const ym=S.pfMonth||curYm(),sid=$('#pfSlot').value;if(!sid)return;const a=structuredClone(S.sched[ym]?.a||{});let n=0,bad=0;
    for(const line of $('#pfPaste').value.split(/\r?\n/)){const c=line.split(/\t|,|\s{2,}/).map(x=>x.trim()).filter(Boolean);if(c.length<2)continue;let d=normDate(c[0]);if(!d&&/^\d{1,2}$/.test(c[0]))d=ym+'-'+pad(+c[0]);if(!d||ymOf(d)!==ym){bad++;continue}(a[d]??={})[sid]=c[1];n++}
    await setSched(ym,a,null,'교수 당직 붙여넣기');$('#pfMsg').textContent=n+'일을 넣었습니다'+(bad?' · 이 달이 아니거나 날짜를 못 읽은 줄 '+bad+'개':'')+'.';$('#pfPaste').value='';return}
  if(t.id==='pfMk'){if(S.me.role!=='admin'){$('#pfMsg').textContent='당직 그룹 추가는 관리자만 할 수 있습니다.';return}const ym=curYm();const sl=structuredClone(slots(ym)),ws=structuredClone(wards(ym));let n=0;
    for(const d of [...new Set(sl.filter(s=>s.dept!=='인턴'&&s.dept).map(s=>s.dept))]){if(sl.some(s=>s.dept===d&&s.mode!=='auto'&&+s.level===3))continue;const id='p-'+d;sl.push({id,name:d+' 교수 당직',dept:d,sub:'',years:'',mode:'manual',level:3});n++;
      for(const w of ws)if(w.slots.some(x=>sl.find(s=>s.id===x)?.dept===d))w.slots.push(id)}
    await BE.merge('app/config',{slots:sl,wards:ws,at:Date.now()});ED.slots=null;ED.wards=null;$('#pfMsg').textContent=n?n+'개 과에 교수 당직 그룹을 만들고 그 과를 보는 병동에 연결했습니다.':'모든 과에 이미 교수 당직 그룹이 있습니다.';logAct('교수 당직 그룹 '+n+'개 추가');return}
  /* QR */
  if(D.qrshow){await qrShow(D.qrshow);return}
  if(D.qrnew){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='옛 QR이 막힙니다 — 한 번 더';return}await qrMake(D.qrnew,true);await qrShow(D.qrnew);return}
  if(D.qrprint){await qrPrint([D.qrprint]);return}
  if(t.id==='qrAll'){await qrPrint((cfg().wards||wards(curYm())).map(w=>w.name));renderQrList();return}
  /* 공휴일 */
  if(t.id==='holApiBtn'){const key=$('#holKey').value.trim();if(!key){$('#holMsg').textContent='공공데이터포털 인증키를 넣으세요.';return}t.disabled=true;$('#holMsg').textContent='불러오는 중…';
    try{await BE.set('app/private',{...(S.priv||{}),holKey:key,at:Date.now()});S.priv={...(S.priv||{}),holKey:key};await holAuto(true);$('#holMsg').innerHTML='<span class="good">불러왔습니다. 앞으로 30일마다 관리자 접속 때 자동으로 갱신합니다.</span>'}
    catch(x){$('#holMsg').innerHTML='<span class="bad">불러오지 못했습니다 ('+esc(x.message)+'). 인증키(일반 인증키 Decoding)를 확인하세요. 기본 계산 공휴일은 그대로 쓰입니다.</span>'}finally{t.disabled=false}return}
  /* 보고서·평가 자료 */
  if(t.id==='rpPrint'){document.body.classList.add('rpprint');pageSize('A4 portrait');setTimeout(()=>doPrint(),60);return}
  if(t.id==='evalXlsx'){t.disabled=true;const yy=$('#stYear').value;try{for(const k of tyMonths(+yy))watch('actual/'+k);await new Promise(r=>setTimeout(r,300));await exportEval(yy);$('#evalMsg').textContent=yy+'년 자료를 받았습니다.'}catch(x){$('#evalMsg').innerHTML='<span class="bad">'+esc(x.message)+'</span>'}finally{t.disabled=false}return}
  if(t.id==='actDel'){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='한 번 더 눌러 지우기';return}const ym=S.month||curYm();await BE.del('actual/'+ym);S.actual[ym]=null;t.dataset.arm='';t.textContent='이 달 기록 지우기';logAct(ym+' 실제 근무 기록 삭제');render();return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}});
document.addEventListener('change',async e=>{const t=e.target;
 try{
  if(t.dataset.pd){const ym=ymOf(t.dataset.pd);const a=structuredClone(S.sched[ym]?.a||{});(a[t.dataset.pd]??={});const v=t.value.trim();if(v)a[t.dataset.pd][t.dataset.ps]=v;else delete a[t.dataset.pd][t.dataset.ps];await setSched(ym,a,null,'교수 당직 입력');t.classList.toggle('nopf',!!v&&!profOf(v));return}
  if(t.id==='pfTel'){t.value=telFmt(t.value);return}
  if(t.id==='actFile'&&t.files[0]){await readActual(t.files[0],S.month||curYm());t.value='';return}
  if(t.id==='rpYm'){render();return}
  if(t.id==='qrCfg'||t.id==='apprCfg'){await BE.merge('app/config',{[t.id==='qrCfg'?'qr':'approval']:t.checked,at:Date.now()});logAct((t.id==='qrCfg'?'QR 보기 ':'확정 결재 ')+(t.checked?'사용':'끔'));return}
  if(t.dataset.aid&&t.dataset.k==='appr'){await BE.updateAccount(t.dataset.aid,{appr:t.checked});logAct(t.dataset.aid+' 결재권자 '+(t.checked?'지정':'해제'));e.stopImmediatePropagation();return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}},true);

/* =====================================================================
   달력 표시: 토(파랑)·일/공휴일(빨강) · 음력 · 24절기 · 가톨릭 교회력
   다운로드: 엑셀(.xlsx, 색·테두리) · 이미지(고화질·중화질 PNG)
   ===================================================================== */
const dayCls=(d,H=holSet())=>{const w=pd(d).getDay();return w===0||H.has(d)?'hol':w===6?'sat':''};
/* 음력: 브라우저 내장 한국 음력(dangi), 없으면 중국 음력 */
const LUNF=(()=>{for(const c of ['dangi','chinese'])try{const f=new Intl.DateTimeFormat('ko-KR-u-ca-'+c,{month:'numeric',day:'numeric',timeZone:'Asia/Seoul'});if(f.resolvedOptions().calendar===c)return f}catch(e){}return null})();
/* 24절기: 태양 겉보기 황경(Meeus 근사, 오차 수 분)이 15°의 배수를 지나는 한국 시각 날짜 */
const TERMS=['춘분','청명','곡우','입하','소만','망종','하지','소서','대서','입추','처서','백로','추분','한로','상강','입동','소설','대설','동지','소한','대한','입춘','우수','경칩'];
const STC={};
const advent1=y=>{let d=y+'-12-03';while(pd(d).getDay())d=add(d,-1);return d};
const LITC={};
const litDay=d=>litYear(+d.slice(0,4))[d]||null;
const litCycle=d=>{const y=+d.slice(0,4),Y=d>=advent1(y)?y+1:y;return ['다해','가해','나해'][Y%3]};
const LCOL={백:'#f5f5f5',자:'#7b3fb0',녹:'#2e8b57',홍:'#d32f2f',장미:'#e07aa5'};
const LNAME={백:'백색',자:'자색',녹:'녹색',홍:'홍색',장미:'장미색'};
/* 표시 옵션 (사람마다 이 브라우저에 기억) */
const calOpt=()=>({lunar:false,term:false,lit:false,...(LS.get('calopt')||{})});
const shortLit=n=>n.replace(/ \(.*\)$/,'').replace('원죄 없이 잉태되신 복되신 동정 마리아 대축일','원죄 없으신 마리아 대축일').replace('천주의 성모 마리아 대축일','성모 마리아 대축일').replace('그리스도의 성체 성혈 대축일','성체 성혈 대축일');

document.addEventListener('change',e=>{const t=e.target;if(t.dataset?.calopt){const o=calOpt();o[t.dataset.calopt]=t.checked;LS.set('calopt',o);$$('[data-calopt="'+t.dataset.calopt+'"]').forEach(x=>x.checked=t.checked);document.body.classList.toggle('calx',o.lunar||o.term||o.lit);render()}});
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;
  const dl={tXlsx:'x',tImgH:'h',tImgM:'m'}[t.id];if(!dl&&t.id!=='csvBtn')return;
  if(t.id==='csvBtn')e.stopPropagation();
  const ym=t.id==='csvBtn'?(S.month||curYm()):(S.tMonth||curYm()),cur=t.id==='csvBtn'?'전체':($('#tWard').value||'전체');const old=t.textContent;t.disabled=true;t.textContent='만드는 중…';
  try{if(dl==='h'){const r=await exportImage(ym,cur,3,'고화질');t.title=r.w+'×'+r.h}else if(dl==='m'){const r=await exportImage(ym,cur,1.5,'중화질');t.title=r.w+'×'+r.h}else await exportXlsx(ym,cur,$('#tPaper')?.value)}
  catch(x){console.error(x);alertMsg('받지 못했습니다: '+(x.message||x))}finally{t.disabled=false;t.textContent=old}},true);

/* ---------- 병원 기념일 (개원 기념일: 5월 11일이 든 주(월~일)의 금요일) ----------
   그 달을 처음 자동 편성할 때 당직 기준을 묻고, 답은 그 달 당직표(sched/{ym}.special)에 남김 */
const annivCfg=()=>({on:true,name:'개원 기념일',note:'오전 진료',...(cfg().anniv||{})});
/* 5/11이 든 주(월~일)의 금요일. 단 5/11이 일요일이면 돌아오는 금요일(5/16) */
const annivDate=y=>{const d=y+'-05-11';return pd(d).getDay()===0?add(d,5):add(weekKey(d),4)};
const annivSaved=ym=>Object.entries(S.sched[ym]?.special||{}).find(([,x])=>x.anniv)?.[0]||null;
const spOf=d=>S.sched[ymOf(d)]?.special?.[d]||null;
const nsOf=d=>{const x=spOf(d);return x?.mode==='half'&&x.start?x.start:cfg().rules.nightStart};
const SPM={half:'오전 진료 후 당직',holiday:'휴일과 같게',weekday:'평일과 같게'};
