/* ================= 이벤트 ================= */
/* 한 번이라도 확정된 달은 칸이 바뀔 때마다 이력을 남김 */
async function setSched(ym,a,extra,why){const sc=S.sched[ym]||{ym,a:{},pub:false};let hist=[...(sc.hist||[])];const now=Date.now();
  if(sc.pubAt){const old=sc.a||{};for(const d of new Set([...Object.keys(old),...Object.keys(a)])){const o=old[d]||{},n=a[d]||{};for(const k of new Set([...Object.keys(o),...Object.keys(n)]))if((o[k]||'')!==(n[k]||''))hist.push({at:now,d,s:k,from:o[k]||'',to:n[k]||'',by:S.me?.id||'',why:why||'직접 수정'})}}
  const doc={...sc,...(extra||{}),ym,a,hist:hist.slice(-600),at:now};try{if(staff())doc.report=compliance(ym,a)}catch(e){console.warn(e)}if(doc.pub&&!doc.pubAt)doc.pubAt=now;await BE.set('sched/'+ym,doc)}
function chgMap(ym){const m={};for(const h of histOf(ym))(m[h.d+'|'+h.s]??=[]).push(h);return m}
function alertMsg(m){const b=$('#banner');b.insertAdjacentHTML('afterbegin','<p class="banner bad">'+esc(m)+'</p>');setTimeout(()=>b.querySelector('.bad')?.remove(),6000)}
function showAccOut(rows,title){S.accRows=[...(S.accRows||[]),...rows];rows=S.accRows;const o=$('#accOut');o.hidden=false;o.innerHTML='<b>'+esc(title)+'</b> <span class="hint">— 비밀번호는 지금만 보입니다. 표 복사로 보관·전달하세요.</span><table style="margin-top:8px"><tbody>'+rows.map(r=>'<tr><td class="num"><b>'+esc(r[0])+'</b></td><td>'+esc(r[1])+'</td><td class="num">'+esc(r[2])+'</td></tr>').join('')+'</tbody></table><button class="sm" id="accCopy" style="margin-top:8px">표 복사</button>';
  $('#accCopy').onclick=async()=>{try{await navigator.clipboard.writeText(rows.map(r=>r.join('\t')).join('\n'));$('#accCopy').textContent='복사됨'}catch(_){}}}
function genHol(y){if(HOLC[y])return HOLC[y];const m=new Map(),base=new Map();const wk=d=>pd(d).getDay();
  const fixed=[['01-01','신정','none'],['03-01','삼일절','wkend'],['05-05','어린이날','child'],['06-06','현충일','none'],['08-15','광복절','wkend'],['10-03','개천절','wkend'],['10-09','한글날','wkend'],['12-25','성탄절','wkend']];
  if(y>=2027)fixed.push(['05-01','노동절','wkend'],['07-17','제헌절','wkend']);else fixed.push(['05-01','근로자의 날 (수련규정 제36조)','none']);
  const L=LUNAR[y];const items=fixed.map(([md,n,r])=>({ds:[y+'-'+md],n,r}));
  if(L){items.push({ds:[add(L[0],-1),L[0],add(L[0],1)],n:'설날',r:'block'},{ds:[add(L[1],-1),L[1],add(L[1],1)],n:'추석',r:'block'},{ds:[L[2]],n:'부처님오신날',r:'wkend'})}
  for(const it of items)for(const d of it.ds){if(base.has(d))base.set(d,base.get(d)+'·'+it.n);else base.set(d,it.n)}
  for(const[d,n]of base)m.set(d,n);
  const taken=new Set(base.keys());const nextFree=d=>{let x=add(d,1);while(wk(x)===0||wk(x)===6||taken.has(x))x=add(x,1);return x};
  const subs=[];for(const it of items){let need=false;
    if(it.r==='wkend')need=it.ds.some(d=>wk(d)===0||wk(d)===6);
    else if(it.r==='child')need=it.ds.some(d=>wk(d)===0||wk(d)===6||base.get(d)!=='어린이날');
    else if(it.r==='block')need=it.ds.some(d=>wk(d)===0||base.get(d)!==it.n);
    if(need)subs.push(it)}
  subs.sort((a,b)=>a.ds[a.ds.length-1].localeCompare(b.ds[b.ds.length-1]));
  for(const it of subs){const x=nextFree(it.ds[it.ds.length-1]);taken.add(x);m.set(x,'대체공휴일('+it.n+')')}
  return HOLC[y]=m}
function holExtra(txt){const ad=[],rm=[];for(const t of String(txt||'').split(/[,\s]+/).filter(Boolean)){if(/^[-−]/.test(t))rm.push(...parseDates(t.slice(1)));else ad.push(...parseDates(t))}return{ad,rm}}
function holSetX(){const c=cfg();const sp=Object.values(S.sched).map(v=>v?.special?JSON.stringify(v.special):'').join('');const k=(c.hol||'')+'|'+JSON.stringify(c.holApi||{})+'|'+sp;if(HS.k===k)return HS.s;const s=new Set();for(const v of Object.values(S.sched))for(const[d,x]of Object.entries(v?.special||{}))if(x.mode==='holiday')s.add(d);
  for(let y=2025;y<=2030;y++)for(const d of genHol(y).keys())s.add(d);for(const v of Object.values(c.holApi||{}))for(const d of v)s.add(d);
  const x=holExtra(c.hol);x.ad.forEach(d=>s.add(d));x.rm.forEach(d=>s.delete(d));HS.k=k;HS.s=s;return s}
function holList(y){const c=cfg(),x=holExtra(c.hol),rm=new Set(x.rm),m=new Map(genHol(+y));for(const d of (c.holApi||{})[y]||[])if(!m.has(d))m.set(d,'공공데이터 (임시·선거일 등)');for(const d of x.ad)if(d.startsWith(y)&&!m.has(d))m.set(d,'직접 추가');
  return [...m].filter(([d])=>!rm.has(d)).sort((a,b)=>a[0].localeCompare(b[0]))}
async function fetchHolApi(y,key){const k=/%/.test(key)?key:encodeURIComponent(key);
  const r=await fetch('https://apis.data.go.kr/B090041/openapi/service/SpcdeInfoService/getRestDeInfo?ServiceKey='+k+'&solYear='+y+'&numOfRows=100&_type=json');
  if(!r.ok)throw new Error('응답 '+r.status);const j=await r.json();let it=j?.response?.body?.items?.item||[];if(!Array.isArray(it))it=[it];
  return it.filter(x=>x.isHoliday==='Y').map(x=>{const s=String(x.locdate);return s.slice(0,4)+'-'+s.slice(4,6)+'-'+s.slice(6)})}
async function holAuto(force){if(S.me?.role!=='admin'||!S.priv?.holKey)return;const c=S.cfg;if(!c)return;const y=+ymd(NOW()).slice(0,4);const at=c.holApiAt||0;
  if(!force&&Date.now()-at<30*864e5&&(c.holApi||{})[y+1])return;const api={...(c.holApi||{})};
  for(const yy of [y,y+1])api[yy]=await fetchHolApi(yy,S.priv.holKey);await BE.merge('app/config',{holApi:api,holApiAt:Date.now()});logAct('공휴일 자동 갱신 ('+y+'·'+(y+1)+')')}
function renderProf(){const ym=S.pfMonth||(S.pfMonth=curYm());watch('sched/'+ym);watch('profs/list');const[y,m]=ym.split('-');$('#pfLabel').textContent=y+'. '+m+'.';
  const man=slots(ym).filter(s=>s.mode!=='auto'&&s.mode!=='turn').sort((x,y)=>(+y.level===3)-(+x.level===3));const sc=S.sched[ym],H=holSet();const cur=$('#pfSlot').value;
  $('#pfSlot').innerHTML=man.map(s=>'<option value="'+esc(s.id)+'"'+(s.id===cur?' selected':'')+'>'+esc(s.name)+'</option>').join('')||'<option value="">수동 당직 그룹 없음</option>';
  $('#pfDl').innerHTML='<datalist id="profNames">'+(S.profs||[]).map(p=>'<option value="'+esc(p.name)+'">'+esc(p.dept)+'</option>').join('')+'</datalist>';
  $('#pfList').innerHTML='<thead><tr><th>진료과</th><th>이름</th><th>연락처</th><th></th></tr></thead><tbody>'+((S.profs||[]).map((p,i)=>({p,i})).sort((a,b)=>(a.p.dept+a.p.name).localeCompare(b.p.dept+b.p.name,'ko')).map(({p,i})=>'<tr><td>'+esc(p.dept)+'</td><td>'+esc(p.name)+'</td><td class="num">'+esc(p.tel)+'</td><td><button class="sm" data-pfdel="'+i+'">삭제</button></td></tr>').join('')||'<tr><td colspan="4" class="hint">등록된 교수(전문의)가 없습니다.</td></tr>')+'</tbody>';
  if(document.activeElement?.closest?.('#pfGrid'))return;
  let h='<thead><tr><th>날짜</th>'+man.map(s=>'<th>'+esc(s.name)+'</th>').join('')+'</tr></thead><tbody>';
  for(const d of mDays(ym))h+='<tr class="'+dayCls(d,H)+'"><td class="num">'+fmtD(d)+'</td>'+man.map(s=>{const v=sc?.a?.[d]?.[s.id]||'';const ok=!v||profOf(v);return '<td><input list="profNames" data-pd="'+d+'" data-ps="'+esc(s.id)+'" value="'+esc(v)+'" aria-label="'+esc(fmtD(d)+' '+s.name)+'"'+(ok?'':' class="nopf" title="교수 명단에 없는 이름 — 연락처가 보이지 않습니다"')+'></td>'}).join('')+'</tr>';
  $('#pfGrid').innerHTML=man.length?h+'</tbody>':'<tbody><tr><td class="hint">수동(교수·전문의) 당직 그룹이 없습니다. 아래 「진료과마다 교수 당직 그룹 만들기」를 누르거나 규칙·병동 설정에서 당직 그룹을 추가하세요.</td></tr></tbody>'}
function qrSvg(text){const q=qrcode(0,'M');q.addData(text);q.make();return q.createSvgTag({cellSize:4,margin:2,scalable:true})}
async function qrMake(ward,renew){const pv=structuredClone(S.priv||{});pv.qr??={};const old=pv.qr[ward];if(old&&!renew)return old;
  if(old)await BE.del('qrkeys/'+old);const key=rnd(14,'abcdefghijkmnpqrstuvwxyz23456789');await BE.set('qrkeys/'+key,{ward,at:Date.now()});pv.qr[ward]=key;
  await BE.set('app/private',{...pv,at:Date.now()});S.priv=pv;logAct(ward+' QR '+(old?'새로 만듦 (옛 QR 막음)':'만듦'));return key}
function renderQrList(){if(planA()){$('#qrList').innerHTML=mainDeptHtml();return}const ws=wards(curYm()).map(w=>w.name);const q=S.priv?.qr||{};
  $('#qrList').innerHTML='<div class="scroll"><table class="stack"><thead><tr><th>병동</th><th>QR</th><th></th></tr></thead><tbody>'+ws.map(n=>'<tr><td><b>'+esc(n)+'</b></td><td>'+(q[n]?'<span class="good">있음</span>':'<span class="hint">아직 없음</span>')+'</td><td><button class="sm" data-qrshow="'+esc(n)+'">'+(q[n]?'보기·인쇄':'만들기')+'</button> '+(q[n]?'<button class="sm" data-qrnew="'+esc(n)+'">새로 만들기</button>':'')+'</td></tr>').join('')+'</tbody></table></div>'}
async function qrShow(ward){const k=await qrMake(ward);const b=$('#qrShow');b.hidden=false;
  b.innerHTML='<div class="row" style="align-items:flex-start"><div class="qrbox">'+qrSvg(qrUrl(k))+'</div><div style="flex:1 1 240px"><b style="font-size:18px">'+esc(ward)+'</b><p class="hint" style="word-break:break-all">'+esc(qrUrl(k))+'</p><div class="row"><button class="pri" data-qrprint="'+esc(ward)+'">이 병동 QR 인쇄 (A4)</button><button data-copy="'+esc(qrUrl(k))+'">주소 복사</button><button data-qrtry="'+esc(ward)+'">이 기기에서 QR 화면 열어 보기</button></div></div></div>';renderQrList()}
async function qrPrint(list){let h='';for(const w of list){const u=planA()?pubCfg().url+'?w='+encodeURIComponent(w):qrUrl(await qrMake(w));h+='<div class="qp"><h1>'+esc(w)+'</h1><p class="qs">지금 당직 의사 바로 보기</p><a class="qi" href="'+esc(u)+'" target="_blank" rel="noopener" title="눌러서 바로 열기" style="display:block">'+qrSvg(u)+'</a><p class="qt">'+(planA()?'휴대폰 카메라로 찍으면 로그인 없이<br>이 병동의 지금 당직 의사가 나옵니다.<br>연락처는 병동 비밀번호를 한 번 넣으면 보입니다.':'휴대폰 카메라로 찍으면 로그인 없이<br>이 병동의 지금 당직 의사와 연락처가 나옵니다.')+'</p><p class="qt2">처음 한 번 「홈 화면에 추가」 해 두면 다음부터 아이콘으로 바로 열립니다.</p><p class="qu">'+esc(u)+'</p></div>'}
  $('#qrPrint').innerHTML=h;document.body.classList.add('qrprint');pageSize('A4 portrait');setTimeout(()=>doPrint(),80)}
function pageSize(sz){let st=document.getElementById('pgsz');if(!st){st=document.createElement('style');st.id='pgsz';document.head.appendChild(st)}st.textContent='@page{size:'+sz+';margin:8mm}'}
function notifyHist(ym,d){const me=S.me;if(!me)return;const key='seen:'+me.id+':'+ym;const seen=LS.get(key);const last=d?.hist?.length?d.hist[d.hist.length-1].at:0;
  if(seen==null||seen>=last){if(seen==null)LS.set(key,last);return}LS.set(key,last);const fresh=d.hist.filter(h=>h.at>seen);let mine=[];
  if(me.role==='res')mine=fresh.filter(h=>h.from===me.pid||h.to===me.pid);
  else if(me.role==='view'||me.role==='ward'){const w=wards(ym).find(x=>x.name===(S.ward&&S.ward!=='전체'?S.ward:me.ward));const ids=new Set(w?.slots||[]);const t=ymd(NOW());mine=fresh.filter(h=>(!w||ids.has(h.s))&&h.d>=add(t,-1)&&h.d<=add(t,2))}
  if(!mine.length)return;const lines=mine.map(h=>chgLine(h,ym));S.alerts.push({id:uid('a'),at:Date.now(),lines});
  osNote(me.role==='res'?'내 당직이 바뀌었습니다':'병동 당직이 바뀌었습니다',lines.join('\n'))}
async function osNote(title,body){if(!('Notification' in window)||Notification.permission!=='granted')return;
  try{const reg=await navigator.serviceWorker?.getRegistration?.();const o={body,icon:'icons/icon192.png',tag:'oncall-'+Date.now(),data:{url:location.href}};if(reg)await reg.showNotification(title,o);else new Notification(title,o)}catch(e){console.warn(e)}}
function pendingNotes(ym){const sc=S.sched[ym];if(!sc?.pubAt)return[];const by={};
  for(const[i,h]of (sc.hist||[]).entries()){if(h.sent)continue;for(const pid of [h.from,h.to]){const p=pName(pid);if(!p||p.prof)continue;(by[pid]??={p,items:[],idx:[]}).items.push(h);by[pid].idx.push(i)}}
  return Object.values(by).map(x=>({...x,msg:'[당직 변경] '+x.p.name+' 선생님 — '+x.items.map(h=>fmtD(h.d)+' '+(slots(ym).find(s=>s.id===h.s)?.name||'')+(h.to===x.p.id?' 추가':' 빠짐')).join(', ')+'. 당직 앱에서 확인하세요.'}))}
function renderNtf(ym){const L=pendingNotes(ym);$('#ntfPanel').hidden=!L.length;if(!L.length)return;
  $('#ntfList').innerHTML='<div class="scroll"><table class="stack"><thead><tr><th>받는 사람</th><th>연락처</th><th>문구</th><th></th></tr></thead><tbody>'+L.map(x=>{const tel=String(x.p.tel||'').replace(/[^\d]/g,'');
    return '<tr><td><b>'+esc(x.p.name)+'</b></td><td class="num">'+esc(x.p.tel||'—')+'</td><td>'+esc(x.msg)+'</td><td>'+(tel?'<a class="btnlink" href="sms:'+tel+'?body='+encodeURIComponent(x.msg)+'">문자</a> ':'')+'<button class="sm" data-copy="'+esc(x.msg)+'">복사</button></td></tr>'}).join('')+'</tbody></table></div>'}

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
