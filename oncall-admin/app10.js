/* ---------- 미리보기(로컬 시험 모드) 예시 자료 ---------- */
async function loadDemo(){const btn=$('#demoBtn'),err=$('#lgErr');btn.disabled=true;btn.textContent='예시 자료 만드는 중…';err.textContent='';
  try{if(!window.DEMO)await loadScript('demo.js');const D=window.DEMO,pw='demo1234',ym=curYm(),nx=shiftYm(ym,1),now=Date.now();
    S.me=await BE.bootstrap(pw,CFG0);gateMode='login';S.ready=true;startWatches();
    const[y,m]=ym.split('-');await BE.set('rosters/'+ym,{ym,title:y+'년 '+(+m)+'월 전공의 현황 (예시)',base:y+'.'+m+'.01.부 기준 (예시 자료)',people:D.people,quota:D.quota,at:now});await BE.set('phones/'+ym,{ym,tel:D.tel});
    await BE.set('app/config',{...CFG0,slots:defaultSlots(people(ym)),wards:null,at:now});await BE.merge('app/config',{wards:wards(ym)});
    await applyPreset();
    await BE.createAccount({id:'edu01',role:'edu',name:'수련교육부 1',ward:'',pid:''},pw);await BE.createAccount({id:'edu02',role:'edu',name:'수련교육부 2',ward:'',pid:'',appr:true},pw);
    {const rd=[...new Set(D.people.filter(p=>p.dept!=='인턴').map(p=>p.dept))];let n=0;const acc={};for(const d of rd.slice(0,3)){n++;await BE.createAccount({id:'dept'+pad(n),role:'dept',name:d+' 당직 담당',ward:d,pid:''},pw);acc[d]={id:'dept'+pad(n),person:d+' 의국장 (예시)',off:false,at:now,by:'edu01'}}await BE.merge('app/hrules',{deptAcc:acc});LS.set('demoDept',rd.slice(0,3))}
    const ri=D.people.find(p=>p.dept==='인턴'),rr=D.people.find(p=>p.dept!=='인턴'&&/^\d$/.test(p.year));
    for(const p of [ri,rr])await BE.createAccount({id:p.id,role:'res',name:p.name,ward:'',pid:p.id},pw);
    await BE.set('profs/list',{items:D.profs,at:now});
    /* 과별 교수 당직 그룹 */
    {const sl=structuredClone(slots(ym)),ws=structuredClone(wards(ym));for(const d of [...new Set(sl.filter(s=>s.dept!=='인턴').map(s=>s.dept))]){const id='p-'+d;sl.push({id,name:d+' 교수 당직',dept:d,sub:'',years:'',mode:'manual',level:3});for(const w of ws)if(w.slots.some(x=>sl.find(s=>s.id===x)?.dept===d))w.slots.push(id)}await BE.merge('app/config',{slots:sl,wards:ws})}
    const fillProf=a=>{for(const s of slots(ym).filter(s=>+s.level===3)){const ps=D.profs.filter(p=>p.dept===s.dept);if(!ps.length)continue;for(const mm of [ym,nx])for(const[i,d]of mDays(mm).entries())((a[mm]??={})[d]??={})[s.id]=ps[i%ps.length].name}};
    const A={};fillProf(A);
    const b1=generate(ym,false);for(const[d,r]of Object.entries(A[ym]))Object.assign(b1.a[d]??={},r);gapClean(ym,b1.a,null);fillTurns(ym,b1.a,null,false);
    await setSched(ym,b1.a,{pub:true,appr:{st:'승인',reqBy:'edu01',reqName:'수련교육부 1',reqAt:now-864e5,okBy:'admin',okName:'관리자',okAt:now-36e5}});
    {const md=D.people.filter(p=>p.note==='MD').slice(0,2);await BE.merge('sched/'+nx,{ym:nx,a:{},gaps:[{s:nx+'-25 18:00',e:nx+'-25 21:00',who:'intern',title:'인턴 송별회·수료식 (예시)',cover:'MD·GS·PD 야간 당직인턴은 21시 이후 복귀'},{s:nx+'-08 08:30',e:nx+'-08 18:00',who:'ids',ids:md.map(p=>p.id),title:'의료원 임상교육 (예시)',cover:''},{s:nx+'-29 18:00',e:nx+'-29 23:59',who:'slots',slots:['int-or'],title:'수술실 당직인턴 없음 (예시)',cover:''}],notice:'올 상반기 대비 인턴 당직운영이 변경된 임상과가 있으니 참고해 주시기 바랍니다. (예시)\n- ER: 3N 시프트 신설 (15시 출근, 익일 03시 퇴근)\n- GY+마이너1조(OS, NS): 수술실 반당직 · 토휴 나병동 콜',ver:1,verAt:now,verMemo:'예시'});S.sched[nx]={...(S.sched[nx]||{}),gaps:(await BE.get('sched/'+nx)).gaps}}
    const b2=generate(nx,false);for(const[d,r]of Object.entries(A[nx]))Object.assign(b2.a[d]??={},r);gapClean(nx,b2.a,null);fillTurns(nx,b2.a,null,false);
    await setSched(nx,b2.a,{pub:false,appr:{st:'요청',reqBy:'edu01',reqName:'수련교육부 1',reqAt:now}});
    {const rd=LS.get('demoDept')||[];const all=resDepts(ym);await BE.merge('sched/'+ym,{deptSt:Object.fromEntries(all.map(d=>[d,{st:'점검완료',subAt:now-3*864e5,chkAt:now-2*864e5,chkBy:'edu01'}]))});
      await BE.merge('sched/'+nx,{deptSt:{[rd[0]]:{st:'제출',subAt:now},[rd[1]]:{st:'보완요청',subAt:now-864e5,chkAt:now,chkBy:'edu01',memo:'예시: 둘째 주 주말 당직이 한 사람에게 몰림'}}})}
    const lv=mDays(nx).slice(9,11);await BE.set('reqs/rdemo1',{id:'rdemo1',pid:rr.id,name:rr.name,type:'연차',dates:lv,reason:'예시 신청',status:'신청',at:now});
    await qrMake(wards(ym)[0].name);LS.set('demo',{pw,res:[ri.id,rr.id]});logAct('예시 자료 불러옴');
    location.hash='#table';render()}
  catch(x){console.error(x);err.textContent='예시 자료를 만들지 못했습니다: '+(x.message||x);btn.disabled=false;btn.textContent='예시 자료로 바로 둘러보기'}}
function demoBanner(){const d=LS.get('demo');if(!d||BE.mode!=='local')return '';return '<b>예시 자료</b>(이름·번호는 가짜)로 둘러보는 중 — 계정: <b>admin</b>(관리자) · <b>edu01</b>(수련교육부) · <b>edu02</b>(결재권자) · 전공의 <b>'+esc(d.res.join(', '))+'</b> · 과 당직 담당 <b>'+esc((LS.get('demoDept')||[]).map((x,i)=>'dept0'+(i+1)+'('+x+')').join(', '))+'</b> · 비밀번호 모두 <b>'+esc(d.pw)+'</b> · 병동 QR 화면은 「규칙·병동 설정 → 병동 QR 코드 → 보기·인쇄 → 이 기기에서 QR 화면 열어 보기」 <button class="sm" data-demoreset="1">처음부터 다시</button>'}
function canListen(){return !!VC.dict||(!!SRC&&!(inFrame&&window.claude))}
function vcHeard(t,partial){const el=$('#vcHeard');el.textContent=t?'“'+t.trim()+'”':'';el.classList.toggle('partial',!!partial)}
function vcMsg(t){$('#vcOut').innerHTML='<p class="banner">'+esc(t)+'</p>'}
function vcMicUI(){const b=$('#vcMic');if(!b)return;const ok=canListen();b.hidden=!ok;$('#vcNoMic').hidden=ok||!VC.ready;b.classList.toggle('on',VC.on);$('#vcMicL').textContent=VC.on?'듣는 중… (누르면 멈춤)':'누르고 말하기'}
function vcStart(){if(VC.on){if(VC.dict)VC.dict.stop().catch(()=>{});else VC.rec?.stop();return}stopSpeak();VC.buf='';vcHeard('');$('#vcOut').innerHTML='';
  if(VC.dict){VC.dict.start({language:'ko'}).catch(e=>{if(e?.code==='unavailable')VC.dict.start().catch(()=>{});else vcMsg(e?.code==='not_granted'?'마이크를 쓸 수 없습니다. 아래에 입력해 찾으세요.':'듣기를 시작하지 못했습니다 ('+(e?.code||'')+').')});return}
  if(!SRC)return;const r=new SRC();VC.rec=r;r.lang='ko-KR';r.interimResults=true;r.maxAlternatives=4;r.continuous=false;VC.alts=[];
  r.onstart=()=>{VC.on=true;vcMicUI()};r.onerror=e=>{VC.on=false;vcMicUI();vcMsg(e.error==='not-allowed'||e.error==='service-not-allowed'?'마이크 사용을 허락해 주세요 (주소창 왼쪽 자물쇠 → 마이크). 아래에 입력해도 됩니다.':e.error==='no-speech'?'말소리를 듣지 못했습니다. 다시 눌러 말하세요.':'음성 인식 오류: '+e.error)};
  r.onresult=e=>{let fin=null,txt='';for(let i=e.resultIndex;i<e.results.length;i++){const x=e.results[i];txt+=x[0].transcript;if(x.isFinal)fin=[...x].map(a=>a.transcript)}vcHeard(txt,!fin);if(fin)VC.alts=fin};
  r.onend=()=>{VC.on=false;vcMicUI();if(VC.alts.length){const best=VC.alts.map(a=>({a,r:vqRun(a)})).sort((x,y)=>(y.r?.score||0)-(x.r?.score||0))[0];vcHeard(best.a,false);vcShow(best.a,best.r)}};
  try{r.start()}catch(e){vcMsg('듣기를 시작하지 못했습니다.')}}
function vcAsk(t){vcHeard(t,false);vcShow(t,vqRun(t))}
function korNum(s){let t=0,c=0;for(const ch of s){if(ch==='십'){t+=(c||1)*10;c=0}else if(ch in KN)c=KN[ch];else return null}return t+c}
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
