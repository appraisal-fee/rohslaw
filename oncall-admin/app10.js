/* ---------- 이미지 (PNG, 직접 그려 줄·칸을 반듯하게) ---------- */
async function exportImage(ym,cur,scale,qual){try{await document.fonts?.load?.('700 14px "Noto Sans KR"');await document.fonts?.ready}catch(e){}
  const T=tableData(ym,cur),F='"Noto Sans KR","Malgun Gothic","Apple SD Gothic Neo",sans-serif';const cv=document.createElement('canvas'),g=cv.getContext('2d');
  const fs=13,sub=10.5,padX=8,hasSub=T.rows.some(r=>r.sub.length);const rowH=hasSub?(T.o.lit?44:38):28,headH=34,M=24;
  const mw=(t,f)=>{g.font=f;return g.measureText(t).width};const subTxt=r=>r.sub.map(x=>x.k==='lit'?shortLit(x.t):x.t).join(' · ');
  const w0=Math.ceil(Math.max(mw('12/31(수)','700 '+fs+'px '+F),...T.rows.map(r=>mw(subTxt(r),sub+'px '+F)))+padX*2);
  const ws=T.cols.map((_,j)=>Math.ceil(Math.max(64,mw(T.heads[j],'700 '+fs+'px '+F),...T.rows.map(r=>mw(r.cells[j].name,fs+'px '+F)+(r.cells[j].chg?30:0)))+padX*2));
  const W=M*2+w0+ws.reduce((a,b)=>a+b,0),top=M+64,H=top+headH+rowH*T.rows.length+40+M+T.notes.length*20;
  cv.width=Math.round(W*scale);cv.height=Math.round(H*scale);g.scale(scale,scale);g.fillStyle='#fff';g.fillRect(0,0,W,H);g.textBaseline='middle';
  g.fillStyle='#06222e';g.font='900 22px '+F;g.fillText(T.title,M,M+12);g.font='12.5px '+F;g.fillStyle='#4b6b78';g.fillText(T.info,M,M+42);
  if(T.pub&&T.appr?.okName){const s='승인 '+T.appr.okName+' '+fmtT(T.appr.okAt||T.pubAt);g.textAlign='right';g.fillText(s,W-M,M+42);g.textAlign='left'}
  const line='#b9cdd5';let x=M,y=top;g.fillStyle='#e3eef2';g.fillRect(M,y,W-M*2,headH);g.fillStyle='#06222e';g.font='700 '+fs+'px '+F;
  const xs=[M,M+w0];ws.forEach(w=>xs.push(xs[xs.length-1]+w));
  g.textAlign='center';g.fillText('날짜',M+w0/2,y+headH/2);T.heads.forEach((h,j)=>g.fillText(h,xs[j+1]+ws[j]/2,y+headH/2));y+=headH;
  for(const r of T.rows){const col=r.cls==='hol'?'#d32f2f':r.cls==='sat'?'#1d5fd1':'#06222e';if(r.cls){g.fillStyle=r.cls==='hol'?'#fff4f4':'#f2f6ff';g.fillRect(M,y,W-M*2,rowH)}
    g.textAlign='left';g.fillStyle=col;g.font='700 '+fs+'px '+F;const st=subTxt(r);g.fillText(r.label,M+padX,st?y+rowH*0.34:y+rowH/2);
    if(st){g.font=sub+'px '+F;let sx=M+padX;for(const[k,s]of r.sub.entries()){const t=(k?' · ':'')+(s.k==='lit'?shortLit(s.t):s.t);if(s.k==='lit'){if(k){g.fillStyle=col;g.fillText(' · ',sx,y+rowH*0.72);sx+=mw(' · ',sub+'px '+F)}g.beginPath();g.arc(sx+4,y+rowH*0.72,3.6,0,7);g.fillStyle=LCOL[s.c];g.fill();g.strokeStyle='#999';g.lineWidth=.6;g.stroke();sx+=11;g.fillStyle=col;g.fillText(shortLit(s.t),sx,y+rowH*0.72);sx+=mw(shortLit(s.t),sub+'px '+F)}else{g.fillStyle=col;g.fillText(t,sx,y+rowH*0.72);sx+=mw(t,sub+'px '+F)}}}
    g.textAlign='center';g.font=fs+'px '+F;r.cells.forEach((c,j)=>{const cx=xs[j+1];if(c.chg){g.fillStyle='#ede4ff';g.fillRect(cx+1,y+1,ws[j]-2,rowH-2);g.fillStyle='#7c3aed';g.fillRect(cx+1,y+1,3,rowH-2)}
      g.fillStyle='#06222e';g.fillText(c.name,cx+ws[j]/2-(c.chg?12:0),y+rowH/2);if(c.chg){g.font='700 9.5px '+F;g.fillStyle='#7c3aed';g.fillText('수정',cx+ws[j]-18,y+rowH/2);g.font=fs+'px '+F}});
    y+=rowH;g.strokeStyle=line;g.lineWidth=.8;g.beginPath();g.moveTo(M,y);g.lineTo(W-M,y);g.stroke()}
  g.strokeStyle=line;g.lineWidth=.8;g.beginPath();g.moveTo(M,top);g.lineTo(W-M,top);g.moveTo(M,top+headH);g.lineTo(W-M,top+headH);for(const xx of [...xs])(g.moveTo(xx,top),g.lineTo(xx,y));g.stroke();
  g.strokeStyle='#06222e';g.lineWidth=1.4;g.strokeRect(M,top,W-M*2,y-top);
  T.notes.forEach((n,i)=>{g.textAlign='left';g.font='12px '+F;g.fillStyle=/^※/.test(n)?'#d32f2f':'#06222e';g.fillText(n,M,y+44+i*20)});g.textAlign='left';g.font='11.5px '+F;g.fillStyle='#4b6b78';g.fillText('토요일 파랑 · 일요일·공휴일 빨강 · 보라 칸: 확정 후 수정'+(T.o.lit?' · 교회력 점: 전례색':'')+' · 출력 '+fmtT(Date.now()),M,y+22);
  const blob=await new Promise(ok=>cv.toBlob(ok,'image/png'));saveBlob(T.y+'년'+T.m+'월_당직표'+(cur&&cur!=='전체'?'_'+cur.replace(/[^\p{L}\p{N} _-]/gu,''):'')+'_'+qual+'.png',blob);return{w:cv.width,h:cv.height}}
function specialDays(ym){const a=annivCfg();if(!a.on)return[];const c=annivDate(ym.slice(0,4)),d=annivSaved(ym)||c;return ymOf(c)===ym||annivSaved(ym)?[{d,calc:c,name:a.name,note:a.note}]:[]}
function spLabel(d){const a=annivCfg();if(!a.on||!specialDays(ymOf(d)).some(x=>x.d===d))return '';const x=spOf(d);
  return a.name+' · '+(!x?a.note+' (당직 기준 미정)':x.mode==='half'?a.note+', 당직 '+x.start+'~':x.mode==='holiday'?'휴일 당직 08:00~':'평일 당직')}
function renderSpecial(ym){const box=$('#spPanel');const L=specialDays(ym);box.hidden=!L.length;if(!L.length)return;const r=cfg().rules;
  box.innerHTML=L.map(({d,calc,name,note})=>{const x=spOf(d);const ask=!x||S.spEdit===d;
    if(!ask)return '<div class="row"><b style="flex:1 1 300px">'+esc(fmtD(d)+' '+name)+' — '+esc(SPM[x.mode])+(x.mode==='half'?' · '+esc(x.start)+'부터 당직 (평일 당직으로 셈)':x.mode==='holiday'?' · 08:00부터 24시간 (주말·공휴일 당직으로 셈)':' · '+esc(r.nightStart)+'부터 당직')+'</b><span class="hint">'+esc((x.byName||x.by||'')+' '+(x.at?fmtT(x.at):''))+'</span><button class="sm" data-spedit="'+d+'">기준 바꾸기</button></div>';
    const m=x?.mode||'half';
    return '<div id="spAsk"><b>'+esc(name)+'</b> — '+esc(note)+'만 하는 날입니다. <b>날짜와 당직 기준을 확인해 주세요.</b> <span class="hint">수련규정 제36조: 병원 개원기념일 1일은 유급휴일이며, 당일 수련한 전공의의 임금은 병원 지침을 따릅니다.</span>'+'<div class="row" style="margin:8px 0 0"><label class="optck">날짜 <input id="spDate" class="num" value="'+d.replace(/-/g,'')+'" style="width:130px;min-height:36px" aria-label="기념일 날짜"></label><span class="hint">계산: '+esc(fmtD(calc))+' (5월 11일이 든 주의 금요일, 일요일이면 돌아오는 금요일) — 다르면 20270514처럼 고쳐 넣으세요</span></div>'+(S.spWait?' <span class="rulec">자동 편성 전에 정해 주세요.</span>':'')+
      '<div style="display:grid;gap:4px;margin:8px 0">'+
      '<label class="optck"><input type="radio" name="spm" value="half"'+(m==='half'?' checked':'')+'> 오전 진료 후 당직 시작 — 시작 시각 <input id="spStart" class="num" value="'+esc(x?.start||'13:00')+'" style="width:90px;min-height:36px" aria-label="당직 시작 시각"> <span class="hint">(평일 당직으로 셈)</span></label>'+
      '<label class="optck"><input type="radio" name="spm" value="holiday"'+(m==='holiday'?' checked':'')+'> 휴일과 같게 — 08:00부터 24시간 당직 <span class="hint">(주말·공휴일 당직으로 셈, 빨간 날)</span></label>'+
      '<label class="optck"><input type="radio" name="spm" value="weekday"'+(m==='weekday'?' checked':'')+'> 평일과 같게 — '+esc(r.nightStart)+'부터 당직</label></div>'+
      '<div class="row"><button class="pri" data-spsave="'+d+'">이 기준으로 정하기'+(S.spWait?' 후 자동 편성':'')+'</button>'+(x?'<button data-spcancel="1">취소</button>':'')+'<span class="hint" id="spMsg"></span></div></div>'}).join('')}
async function spSave(d0){const mode=document.querySelector('[name="spm"]:checked')?.value;if(!mode)return;let start=null;const d=normDate($('#spDate')?.value||d0);
  if(!d||ymOf(d)!==ymOf(d0)){$('#spMsg').textContent='날짜를 '+ymOf(d0).replace('-','년 ')+'월 안에서 20270514처럼 넣으세요.';return}
  if(mode==='half'){start=normHm($('#spStart').value);if(!start){$('#spMsg').textContent='시작 시각을 13:00처럼 넣으세요.';return}}
  const ym=ymOf(d),sc=S.sched[ym];const special=Object.fromEntries(Object.entries(sc?.special||{}).filter(([,x])=>!x.anniv));special[d]={anniv:true,mode,start,by:S.me.id,byName:S.me.name||S.me.id,at:Date.now()};
  await setSched(ym,sc?.a||{},{special});S.sched[ym]={...(S.sched[ym]||{ym,a:{}}),special};HS.k=null;S.spEdit=null;document.activeElement?.blur?.();render();logAct(fmtD(d)+' '+annivCfg().name+(d!==d0?' (날짜 '+fmtD(d0)+'→'+fmtD(d)+')':'')+' 당직 기준: '+SPM[mode]+(start?' '+start:''));
  if(sc?.a&&Object.keys(sc.a).length&&!S.spWait)alertMsg('기준을 바꿨습니다. 이미 편성된 달이면 「규칙대로 자동 편성」을 다시 눌러 반영하세요.');
  if(S.spWait){S.spWait=false;setTimeout(()=>$('#genBtn').click(),50)}}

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
