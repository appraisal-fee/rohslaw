const normHm=v=>{const m=String(v||'').replace(/\s/g,'').match(/^(\d{1,2}):?(\d{2})$/);if(!m||+m[1]>23||+m[2]>59)return null;return pad(+m[1])+':'+m[2]};
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;const D=t.dataset;
  if(t.id==='genBtn'&&!isDept()){const ym=S.month||curYm();const und=specialDays(ym).filter(x=>!spOf(x.d));if(und.length){e.stopPropagation();S.spWait=true;render();setTimeout(()=>{$('#spPanel').scrollIntoView({block:'center'});$('#genMsg').textContent=fmtD(und[0].d)+' '+und[0].name+' 당직 기준을 먼저 정하세요.'},60)}return}
  if(D.spsave){try{await spSave(D.spsave)}catch(x){alertMsg('저장하지 못했습니다: '+x.message)}return}
  if(D.spedit){S.spEdit=D.spedit;t.blur();render();return}
  if(D.spcancel){S.spEdit=null;S.spWait=false;t.blur();render();return}},true);
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;
  if(t.id==='demoBtn'){await loadDemo();return}
  if(t.dataset.demoreset){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='모두 지워집니다 — 한 번 더';return}try{for(const k of Object.keys(localStorage))if(k.startsWith('oncall:'))localStorage.removeItem(k)}catch(_){}location.hash='';location.reload();return}
  if(t.dataset.qrtry){const k=S.priv?.qr?.[t.dataset.qrtry];if(!k)return;await BE.logout();S.me=await BE.loginQr(k);S.ward=S.me.ward;LS.set('ward',S.me.ward);startWatches();location.hash='#now';render();return}});

/* =====================================================================
   말로 찾기 — "지금 내과 당직 누구야", "내일 밤 정형외과", "5병동 오늘 밤",
   "홍길동 다음 당직" 을 듣고, 찾아서 화면에 보여 주고 읽어 준다.
   듣기: 미리보기 창은 플랫폼 받아쓰기(dictation), 설치본은 브라우저 음성 인식(태블릿 크롬·삼성 인터넷·아이패드 사파리)
   읽기: 미리보기 창은 플랫폼 읽기(tts), 설치본은 브라우저 음성(speechSynthesis)
   ===================================================================== */
const VC={dict:null,tts:null,rec:null,on:false,buf:'',alts:[],timer:0,speak:LS.get('vspeak')!==false,ready:false};
const SRC=window.SpeechRecognition||window.webkitSpeechRecognition;
(async()=>{if(window.claude?.use){try{VC.dict=await window.claude.use('dictation')}catch(e){}try{VC.tts=await window.claude.use('tts')}catch(e){}
    if(VC.dict){VC.dict.onPartial(({text})=>{if(text)vcHeard(VC.buf+text,true)});VC.dict.onFinal(({text})=>{VC.buf+=text;vcHeard(VC.buf,false);clearTimeout(VC.timer);VC.timer=setTimeout(()=>VC.dict.stop().catch(()=>{}),900)});
      VC.dict.onState(({state,reason})=>{VC.on=state!=='idle';vcMicUI();if(state==='idle'){const t=VC.buf.trim();VC.buf='';if(t)vcAsk(t);else if(reason&&!/stopped/.test(reason))vcMsg(reason==='not_granted'?'마이크를 쓸 수 없습니다. 아래에 입력해 찾으세요.':'잘 듣지 못했습니다. 다시 눌러 말하거나 아래에 입력하세요.')}})}}
  VC.ready=true;vcMicUI()})();

/* ---------- 말 → 찾을 조건 ---------- */
const KN={'영':0,'공':0,'일':1,'이':2,'삼':3,'사':4,'오':5,'육':6,'륙':6,'칠':7,'팔':8,'구':9};
const DEPT_ALIAS={'내과':['내과','아이엠','IM'],'외과':['일반외과','외과','지에스','GS'],'정형외과':['정형외과','정형','OS'],'신경외과':['신경외과','신경외','엔에스','NS'],'신경과':['신경과','뉴로'],'산부인과':['산부인과','산부','산과','부인과','오비','OBGY'],'소아청소년과':['소아청소년과','소아과','소아','피디','PD'],'비뇨의학과':['비뇨의학과','비뇨기과','비뇨','URO'],'이비인후과':['이비인후과','이비인후','ENT'],'안과':['안과'],'피부과':['피부과','피부'],'성형외과':['성형외과','성형'],'마취통증의학과':['마취통증의학과','마취통증','마취과','마취'],'영상의학과':['영상의학과','영상','방사선과'],'응급의학과':['응급의학과','응급의학','응급실','응급','ER'],'재활의학과':['재활의학과','재활'],'흉부외과':['흉부외과','흉부','CS'],'가정의학과':['가정의학과','가정의학','가정의'],'정신건강의학과':['정신건강의학과','정신과'],'진단검사의학과':['진단검사의학과','진검'],'병리과':['병리과','병리'],'핵의학과':['핵의학과','핵의학'],'방사선종양학과':['방사선종양학과','방종']};
const telSay=t=>String(t||'').replace(/[^\d]/g,'').replace(/\d/g,x=>'공일이삼사오육칠팔구'[+x]).replace(/^(.{3})(.{3,4})(.{4})$/,'$1, $2, $3');
document.addEventListener('click',e=>{const t=e.target.closest('button');if(!t)return;
  if(t.id==='vcFab'){vcOpen();return}
  if(t.id==='vcMic'){vcStart();return}
  if(t.id==='vcClose'){vcClose();return}
  if(t.dataset.vcex){$('#vcText').value=t.dataset.vcex;vcAsk(t.dataset.vcex);return}});
document.addEventListener('submit',e=>{if(e.target.id!=='vcForm')return;e.preventDefault();const v=$('#vcText').value.trim();if(v){stopSpeak();vcAsk(v)}});
document.addEventListener('change',e=>{if(e.target.id==='vcSpeak'){VC.speak=e.target.checked;LS.set('vspeak',VC.speak);if(!VC.speak)stopSpeak()}});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#vcBox').hidden&&!VC.tts?.active?.()){e.preventDefault();vcClose()}});
document.addEventListener('click',e=>{const t=e.target.closest('button');if(!t)return;if(t.id==='qdPrev'||t.id==='qdNext'){S.qrMonth=shiftYm(S.qrMonth||curYm(),t.id==='qdPrev'?-1:1);render()}if(t.dataset.qdr){LS.set('qdRange',t.dataset.qdr);if(t.dataset.qdr==='month')S.qrMonth=ymOf(dutyNow().date);render()}});

/* ---------- 가톨릭중앙의료원 전공의 수련규정(2026.5.14.) 반영 ---------- */
const LEAVE_SUB={
  '경조사':[['본인 결혼',7],['자녀 결혼',2],['본인·배우자 부모·조부모 회갑·칠순·팔순',1],['배우자 출산 (3회 분할, 출산일부터 120일 안)',20],['배우자·본인과 배우자의 부모·자녀 상',7],['본인과 배우자의 조부모·외조부모 상',4],['본인과 배우자의 형제자매 상',3]],
  '공가':[['징병검사·예비군·민방위 교육',0],['기관(법원·검찰·경찰 등) 소환·출두',0],['선거권 행사',0],['천재지변·교통두절',0],['국내 학술대회 참가 (제32조)',0]],
  '출산전후휴가':[['단태아',90],['미숙아',100],['다태아',120]],
  '유산·사산휴가':[['임신 15주 이내',10],['16~21주',30],['22~27주',60],['28주 이상',90]]};
const LEAVE_HINT={'연차':'근로기준법 연차, 준거기간은 수련연도(3월~다음 해 2월) — 수련규정 제38조','병가':'6일 이상이면 병원이 지정한 의사의 진단서를 붙입니다 — 제39조②','공가':'사유별로 필요한 기간 — 제40조 (전문의 시험 당일은 수련일로 인정)','경조사':'일수는 자동으로 채워집니다. 경조휴가 기간과 주휴일이 겹치면 하나만 인정, 당일 1/2 이상 수련 후 생기면 다음 날부터 — 제41조','포상휴가':'위원회 심의·병원장 승인 포상 — 제48조','출산전후휴가':'출산 후 45일(다태아 60일) 이상이 되도록 — 제43조⑤','유산·사산휴가':'진단서를 붙여 청구 — 제43조⑦','학회':'부서장 추천·병원장 승인 후 공가 처리, 평일 정규 수련시간 내 인정 — 제32조③','파견':'수련계획서 보고·수련환경평가위원회 승인 — 제31조','기타':''};
/* 추가수련 대상 계산에서 빼는 것: 수련으로 인정되는 학회·파견·교육 */
const TRAINING_LEAVE=/학회|파견|교육/;
const nwm=(p,r=cfg().rules)=>isErP(p)?Math.max(4,r.nightWkMax):r.nightWkMax;
/* 수련연도: 3월 1일 ~ 다음 해 2월 말 (제20조①) */
const tyOf=ym=>+ym.slice(5)>=3?+ym.slice(0,4):+ym.slice(0,4)-1;
const tyMonths=y=>Array.from({length:12},(_,i)=>i<10?y+'-'+pad(i+3):(y+1)+'-'+pad(i-9));
document.addEventListener('change',e=>{if(e.target.id==='rqT')rqSubUI();if(e.target.id==='rqSub')rqSubFill()});

/* ---------- 레지던트는 과에서 작성, 수련교육부는 점검 / 인턴은 수련교육부 작성 ---------- */
const isDept=()=>S.me?.role==='dept';
const resByDept=()=>hrDoc().resByDept!==false;
const resDepts=ym=>[...new Set(slots(ym).filter(s=>s.mode==='auto'&&s.dept!=='인턴').map(s=>s.dept))];
const DST={작성중:'rulec',제출:'rulec',점검완료:'good',보완요청:'bad'};
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;const D=t.dataset,ym=S.month||curYm();
 try{
  if(D.dsub){await setDeptSt(ym,S.me.ward,D.dsub==='send'?{st:'제출',subBy:S.me.id,subAt:Date.now(),memo:''}:{st:'작성중'});logAct(S.me.ward+' 당직표 '+(D.dsub==='send'?'제출':'제출 취소'));render();return}
  if(D.dok){await setDeptSt(ym,D.dok,{st:'점검완료',chkBy:S.me.id,chkAt:Date.now(),memo:''});logAct(D.dok+' 당직표 점검 완료');render();return}
  if(D.dno){const memo=$('#dMemo').value.trim();if(!memo){$('#dMemo').focus();$('#dMemo').placeholder='보완 요청 사유를 넣으세요';return}await setDeptSt(ym,D.dno,{st:'보완요청',chkBy:S.me.id,chkAt:Date.now(),memo});$('#dMemo').value='';logAct(D.dno+' 당직표 보완 요청: '+memo);render();return}
  if(D.dview){S.grp=D.dview;render();setTimeout(()=>$('#grid')?.scrollIntoView({block:'start'}),60);return}
 }catch(x){alertMsg('처리하지 못했습니다: '+(x.message||x))}});
document.addEventListener('change',async e=>{if(e.target.id==='resByDeptChk'){await BE.merge('app/hrules',{resByDept:e.target.checked});logAct('레지던트 과별 작성 '+(e.target.checked?'사용':'끔'));render()}});

/* ---------- 과 작성 권한 (수련교육부가 부여·회수) ---------- */
const deptAcc=()=>hrDoc().deptAcc||{};
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;const D=t.dataset;
 try{
  if(D.dgrant){t.disabled=true;t.textContent='처리 중…';await grantDept(D.dgrant);return}
  if(D.drevoke){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='한 번 더 눌러 회수';return}await revokeDept(D.drevoke);return}
  if(t.id==='dDueSave'){const ym=S.month||curYm();const d=normDate($('#dDue').value);if($('#dDue').value&&!d){$('#dDue').focus();return}const sc=S.sched[ym]||{ym,a:{}};await BE.merge('sched/'+ym,{ym,a:sc.a||{},deptDue:d||''});S.sched[ym]={...sc,deptDue:d||''};logAct(ym+' 과 작성 마감 '+(d||'없음'));render();return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x));render()}});

document.addEventListener('toggle',e=>{if(e.target.id==='dAccBox')S.dAccOpen=e.target.open},true);

const fmtStamp=t=>{if(!t)return '';const d=new Date(t);return d.getFullYear()+'.'+pad(d.getMonth()+1)+'.'+pad(d.getDate())+'.('+'일월화수목금토'[d.getDay()]+') '+pad(d.getHours())+':'+pad(d.getMinutes())};
/* =====================================================================
   인턴 당직 운영 규칙 (수련교육부 게시글 → 규칙)
   - 그룹별 근무 시각(예: MD 07:00~익일 07:00, ER 3N 15:00~익일 03:00)
   - 주간 턴(예: MD 병동A·ICU 07~18, 토휴 오전 07~12): 당직·당직 다음 날·휴가·교육을 뺀 사람으로 자동 배치
   - 콜 안내(시간대·구역 → 연락 순서, 「○○턴 미운영 날」 조건)
   - 인턴 공백·교육 일정, 게시 공지·버전
   ===================================================================== */
const OPS=()=>hrDoc().ops||{};
const isTurnId=k=>String(k).startsWith('t-');
const DV=row=>Object.entries(row||{}).filter(([k])=>!isTurnId(k)).map(([,v])=>v);
const turnOn=(t,d)=>t.days==='all'||(t.days==='ho'?isHol(d):!isHol(d));
const effHand=lenH=>{const r=cfg().rules;return Math.max(0,Math.min(60,+r.handover||0,Math.round((r.contMax-lenH)*60)))};
const hasTimes=s=>!!(OPS().times||{})[s.id];
const brkFor=h=>{const r=cfg().rules;return h>=16?+r.breakDuty:h>=8?+r.breakDay:h>=4?.5:0};
const isErP=p=>!!hr(p.dept).er||(p.dept==='인턴'&&codes(rot(p)).includes('ER'));
/* ----- 공백·교육 ----- */
const gapsOf=ym=>[...(S.sched[shiftYm(ym,-1)]?.gaps||[]),...(S.sched[ym]?.gaps||[])];
const gMin=v=>{const[d,t]=String(v).split(' ');return di(d)*1440+toMin(t||'00:00')};
const gapWho=(g,p)=>g.who==='intern'?p.dept==='인턴':g.who==='all'?true:g.who==='ids'?(g.ids||[]).includes(p.id):false;
const gapPersonal=(G,p,x,y)=>G.filter(g=>g.who==='ids'&&(g.ids||[]).includes(p.id)&&gMin(g.s)<y&&gMin(g.e)>x);
/* ----- 2026 하반기 인턴 당직 운영 (게시글 반영 기본값) ----- */
const OPS_PRESET={
  slots:[{id:'int-md',name:'인턴 MD 당직 (병동B)',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'MD',exRot:'',code:'당'},
    {id:'int-gs',name:'인턴 GS 당직',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'GS',exRot:'',code:'당'},
    {id:'int-pd',name:'인턴 PD·마이너2조 당직 (병동·수술실)',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'PD,CS,RM,NU,EY,AN,PS,UR,ET',exRot:'',code:'당'},
    {id:'int-or',name:'인턴 GY·마이너1조 수술실 반당직',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'GY,OS,NS',exRot:'',code:'반'},
    {id:'int-er',name:'인턴 ER 3N 시프트 (브릿지)',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'ER',exRot:'',code:'3N'}],
  wardMap:{'int-sx':['int-gs','int-pd','int-or'],'int-gp':['int-pd','int-or']},
  ops:{times:{'int-md':{wdS:'07:00',wdE:'07:00',hoS:'07:00',hoE:'07:00',memo:'평일 07~18 병동B(나04~나06) 근무 후 18~익일 07 모든 MD 콜 · 토휴 07~21 가병동 후 21~익일 07 모든 MD 콜'},
      'int-er':{wdS:'15:00',wdE:'03:00',hoS:'15:00',hoE:'03:00',memo:'15시 출근 익일 03시 퇴근 브릿지 근무 (응급실 수련: 1회 최대 12시간, 수련 후 같은 시간 이상 휴식, 야간 주 평균 4회 이하)'}},
    turns:[{id:'t-md-a',parent:'int-md',name:'MD 병동A턴 (가06~가10·나07~나10)',days:'wd',s:'07:00',e:'18:00',prio:1,code:'A'},
      {id:'t-md-icu',parent:'int-md',name:'MD ICU턴',days:'wd',s:'07:00',e:'18:00',prio:2,code:'ICU'},
      {id:'t-md-am',parent:'int-md',name:'MD 토휴 오전 (가병동)',days:'ho',s:'07:00',e:'12:00',prio:1,code:'오전'}],
    routes:[{id:'r1',days:'wd',s:'07:00',e:'18:00',area:'가06~가10 · 나07~나10 MD',to:['t-md-a'],scope:'int-md'},
      {id:'r2',days:'wd',s:'07:00',e:'18:00',area:'나04~나06 MD (병동B)',to:['int-md'],scope:'int-md'},
      {id:'r3',days:'wd',s:'07:00',e:'18:00',area:'ICU MD',to:['t-md-icu'],scope:'int-md'},
      {id:'r4',days:'wd',s:'07:00',e:'18:00',area:'ICU 인턴 업무',to:[],text:'해당 파트별 SN 콜',cond:'t-md-icu',scope:'int-md',note:'휴가자 있는 주차'},
      {id:'r5',days:'wd',s:'07:00',e:'18:00',area:'ER/ICU 복수천자',to:['int-md'],cond:'t-md-icu',scope:'int-md',note:'휴가자 있는 주차'},
      {id:'r6',days:'wd',s:'16:30',e:'17:00',area:'항암주사실',to:['int-md','t-md-icu'],scope:'int-md'},
      {id:'r7',days:'wd',s:'18:00',e:'07:00',area:'모든 MD 콜',to:['int-md'],scope:'int-md'},
      {id:'r8',days:'ho',s:'07:00',e:'12:00',area:'가병동 MD',to:['t-md-am','int-md'],scope:'int-md'},
      {id:'r9',days:'ho',s:'12:00',e:'21:00',area:'가병동 MD',to:['int-md'],scope:'int-md'},
      {id:'r10',days:'ho',s:'07:00',e:'21:00',area:'나병동 MD (나07 케모포트 제외)',to:['int-or'],scope:'int-md',note:'GY·마이너1조 당직인턴이 수술실 콜과 함께'},
      {id:'r11',days:'ho',s:'07:00',e:'21:00',area:'나07 케모포트',to:['int-md'],scope:'int-md'},
      {id:'r12',days:'ho',s:'21:00',e:'07:00',area:'모든 MD 콜',to:['int-md'],scope:'int-md'}]}};
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;const D=t.dataset;
 try{
  if(D.oadd){const{o}=opsRead();if(D.oadd==='turn')o.turns.push({id:'t-'+Date.now().toString(36),parent:'',name:'새 턴',days:'wd',s:'07:00',e:'18:00',prio:9,code:''});else o.routes.push({id:'r'+Date.now().toString(36),days:'wd',s:'07:00',e:'18:00',area:'새 콜 안내',to:[],text:'',cond:'',scope:'',note:''});S.hr={...(S.hr||{}),ops:o};$('#opsWrap').innerHTML=opsEditorHtml();return}
  if(D.odel){const[k,id]=D.odel.split(':');const{o}=opsRead();o[k==='turn'?'turns':'routes']=o[k==='turn'?'turns':'routes'].filter(x=>x.id!==id);S.hr={...(S.hr||{}),ops:o};$('#opsWrap').innerHTML=opsEditorHtml();return}
  if(t.id==='opsSave'){const{o,bad}=opsRead();if(bad){$('#opsMsg').innerHTML='<span class="bad">시각은 07:00처럼 넣으세요 (주황 테두리 칸).</span>';return}await BE.merge('app/hrules',{ops:o});S.hr={...(S.hr||{}),ops:o};logAct('인턴 당직 운영 규칙 저장');$('#opsMsg').innerHTML='<span class="good">저장했습니다. 다음 자동 편성부터 반영됩니다.</span>';render();return}
  if(t.id==='opsPreset'){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='인턴 당직 그룹을 바꿉니다 — 한 번 더';return}await applyPreset();$('#opsWrap').innerHTML=opsEditorHtml();$('#opsMsg').innerHTML='<span class="good">적용했습니다. 인턴 당직 그룹이 MD·GS·PD+마이너2조·GY+마이너1조·ER 3N으로 바뀌었습니다.</span>';render();return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}});
document.addEventListener('toggle',e=>{if(e.target.id==='ntcBox')S.ntcOpen=e.target.open},true);
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;const ym=S.month||curYm();
 try{
  if(t.id==='ntcSave'){await schedMerge(ym,{notice:$('#ntcText').value});logAct(ym+' 게시 공지 저장');t.textContent='저장됨';return}
  if(t.id==='ntcVer'){const sc=S.sched[ym]||{};const v=(+sc.ver||0)+1;await schedMerge(ym,{notice:$('#ntcText').value,ver:v,verAt:Date.now(),verMemo:$('#ntcMemo').value.trim(),verHist:[...(sc.verHist||[]),{v,at:Date.now(),memo:$('#ntcMemo').value.trim(),by:S.me.id}]});logAct(ym+' 당직표 ver.'+v+' 게시');render();return}
  if(t.id==='gAdd'){const s=parseDT($('#gS').value),en=parseDT($('#gE').value);if(!s||!en||en<=s){$('#gS').focus();alertMsg('시작·끝을 202608251800처럼 넣으세요 (끝이 시작보다 뒤).');return}const who=$('#gWho').value;const g={s,e:en,who,title:$('#gTitle').value.trim(),cover:$('#gCover').value.trim()};
    if(who==='ids'){const names=$('#gIds').value.split(/[,\s·]+/).filter(Boolean);const ppl=people(ym);const ids=[],miss=[];for(const n of names){const p=ppl.find(x=>x.name===n);p?ids.push(p.id):miss.push(n)}if(!ids.length){alertMsg('명단에서 이름을 찾지 못했습니다: '+names.join(', '));return}if(miss.length)alertMsg('명단에 없는 이름은 뺐습니다: '+miss.join(', '));g.ids=ids}
    if(who==='slots')g.slots=[$('#gSlots').value];const gy=ymOf(s.slice(0,10));await schedMerge(gy,{gaps:[...(S.sched[gy]?.gaps||[]),g]});logAct('인턴 공백 등록: '+gapLine(g));S.ntcOpen=true;['#gS','#gE','#gIds','#gTitle','#gCover'].forEach(x=>$(x).value='');render();return}
  if(t.dataset.gdel){const G=[...(S.sched[ym]?.gaps||[])];const g=G.splice(+t.dataset.gdel,1)[0];await schedMerge(ym,{gaps:G});logAct('인턴 공백 삭제: '+gapLine(g));render();return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}});
/* ----- 사람별(개별확인용) 표 ----- */
const slotCode=s=>s.code||(s.mode==='turn'?s.name.replace(/^MD /,'').slice(0,3):'당');
