document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;
  if(t.id==='bkSave'||t.id==='bkSaveQ'){const pw=($('#bkPw')?.value||'').trim();if(pw.length<6){if(t.id==='bkSaveQ'){location.hash='#setup';setTimeout(()=>{$('#bkPw')?.focus()},300);return}$('#bkMsg').innerHTML='<span class="bad">백업 비밀번호를 6자 이상 넣으세요.</span>';return}
    const data={};for(const k of bkKeys())data[k]=localStorage.getItem(k);const pack={type:'oncall-backup',v:1,app:'지금당직 (Duty Now)',made:new Date().toISOString(),keys:Object.keys(data).length,sealed:await pubSeal(data,[pw])};
    const d=new Date();await fileOut('당직찾기_백업_'+d.getFullYear()+pad(d.getMonth()+1)+pad(d.getDate())+'.json',new Blob([JSON.stringify(pack)],{type:'application/json'}));localStorage.setItem('ocLastBk',String(Date.now()));logAct('백업 파일 저장');render();
    setTimeout(()=>{const m=$('#bkMsg');if(m)m.innerHTML='<span class="good">저장했습니다. 비밀번호를 따로 적어 두세요.</span>'},80);return}
  if(t.id==='bkGo'){const pw=$('#bkPw2').value;const pack=S.bkPack;const data=await bkOpen(pack.sealed,pw);if(!data){$('#bkMsg2').innerHTML='<span class="bad">비밀번호가 맞지 않습니다.</span>';return}
    if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='지금 이 PC의 자료를 백업 내용으로 바꿉니다 — 한 번 더';return}
    for(const k of bkKeys())localStorage.removeItem(k);for(const[k,v]of Object.entries(data))localStorage.setItem(k,v);localStorage.setItem('ocLastBk',String(Date.parse(pack.made)||Date.now()));alertMsg('백업을 되살렸습니다. 화면을 새로 엽니다.');setTimeout(()=>location.reload(),800);return}
  if(t.id==='bkCancel'){S.bkPack=null;$('#bkRest').remove();return}});
document.addEventListener('change',async e=>{if(e.target.id!=='bkFile')return;const f=e.target.files[0];if(!f)return;let pack;try{pack=JSON.parse(await f.text())}catch{}
  if(!pack||pack.type!=='oncall-backup'){alertMsg('이 앱의 백업 파일이 아닙니다.');return}S.bkPack=pack;
  $('#bkBox').insertAdjacentHTML('beforeend','<div id="bkRest" class="panel" style="margin-top:8px"><b>백업 불러오기</b> <span class="hint">'+esc(f.name)+' · '+esc(fmtStamp(Date.parse(pack.made)))+' 저장</span><div class="row" style="margin-top:6px"><input type="password" id="bkPw2" placeholder="그때 정한 백업 비밀번호" style="width:220px;min-height:40px" aria-label="백업 비밀번호"><button class="pri" id="bkGo">되살리기</button><button id="bkCancel">취소</button><span id="bkMsg2"></span></div><p class="hint" style="margin:6px 0 0">지금 이 PC에 있는 명단·설정·당직표가 백업 내용으로 바뀝니다. GitHub 열쇠는 다시 넣어야 합니다.</p></div>');setTimeout(()=>$('#bkPw2').focus(),50)});

/* ===== 병동 코드·과 약어 (부천성모병원 병동표) ===== */
const CODE_DEPT={OS:'정형외과',RM:'재활의학과',PD:'소아청소년과',GS:'외과',PS:'성형외과',CS:'흉부외과',OL:'이비인후과',ET:'이비인후과',GU:'비뇨의학과',UR:'비뇨의학과',NS:'신경외과',NU:'신경과',NR:'신경과',OG:'산부인과',GY:'산부인과',EY:'안과',OP:'안과',DM:'피부과',DE:'피부과',AN:'마취통증의학과',ER:'응급의학과',EM:'응급의학과',RO:'방사선종양학과',NP:'정신건강의학과',PY:'정신건강의학과',FM:'가정의학과',MD:'내과',IM:'내과',HM:'내과'};
const BLDG={'가':'성모관','나':'성심관'};
const WARD_PRESET=`가10 (비포괄)OS, RM, PD
가09 GS, PS(남), CS, OL, GU
가08 (비포괄) NS
가07 IMN, IMO, HM(이현정 교수님)
가06 IMG, IMI, IMR
나10 OS, RM
나09 GS, PS(남), CS, OL, GU
나08 NS, NU, OT
나07 항암병동
나06 IMP, IMI
나05 IMC, IME, SUB ICU
나04 OG, PS(여), GS(유방)`;

/* ===== 고도화(관리 앱): 내선 · 규칙 미리 점검 · 다시 올리기 · 다음 달 알림 · 월간 통계 · 보안 QR 교체 ===== */
const extGet=()=>{try{return JSON.parse(localStorage.getItem('ocExt')||'{}')}catch{return{}}};
const extSet=o=>localStorage.setItem('ocExt',JSON.stringify(o));
document.addEventListener('toggle',e=>{if(e.target.id==='extBox')S.extOpen=e.target.open},true);
/* --- 마지막으로 병동에 올린 당직표 기억 → 바뀐 칸 찾기 --- */
const snapGet=()=>{try{return JSON.parse(localStorage.getItem('ocPubSnap')||'{}')}catch{return{}}};
const snapA=x=>x&&x.a?x.a:(x||{});
/* --- 알림 줄: 다음 달 당직표 · 보안 QR 교체 · 백업 --- */
const qrKeyAt=()=>{let t=+(localStorage.getItem('ocQrKeyAt')||0);if(!t&&localStorage.getItem('ocQrKey')){t=Date.now();localStorage.setItem('ocQrKeyAt',String(t))}return t};
document.addEventListener('toggle',e=>{if(e.target.id==='statBox')S.statOpen=e.target.open},true);
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;
 try{
  if(t.id==='extRead'){await extRead();return}
  if(t.id==='extSave'){const o=extFromInputs();extSet(o);logAct('내선 번호 저장');S.extOpen=true;render();setTimeout(()=>{const x=$('#extMsg');if(x)x.innerHTML='<span class="good">저장했습니다. 「다시 올리기」로 병동 화면에 반영하세요.</span>'},60);return}
  if(t.id==='pendGo'){t.disabled=true;t.textContent='올리는 중…';const snap=snapGet(),steps=[];let extra='';const P=pendingDiff();const yms=[...new Set(P.map(x=>x.ym))];
    try{for(const ym of yms)if(snap[ym])extra+=changeNotice(ym,snapA(snap[ym]),S.sched[ym]?.a||{},true);const how=await pushAll();steps.push([1,'바뀐 내용 '+P.length+'건 반영']);steps.push([1,how==='gh'?'병동 화면에 올림 — 1~2분 뒤 반영':'병동용 파일(data.json) 받음 — GitHub 웹 oncall 폴더에 덮어 올리세요']);logAct('바뀐 칸 '+P.length+'개 병동에 다시 올림')}
    catch(x){steps.push([0,'올리지 못함 — '+(x.message||x)])}S.qRes={steps,extra};S.imp=null;render();scrollTo(0,0);return}
  if(t.id==='statCsv'){const L=S.statRows||[];const csv='﻿이름,과,연차,평일,토휴일,합계\n'+L.map(o=>[o.name,o.dept,o.yr,o.wd,o.ho,o.wd+o.ho].join(',')).join('\n');const ym=S.month||curYm();await fileOut('당직통계_'+ym.replace('-','')+'.csv',new Blob([csv],{type:'text/csv'}));return}
  if(t.id==='qrRotate'){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='지금 붙어 있는 보안 QR이 모두 막힙니다 — 한 번 더 누르면 교체·올리기·인쇄까지 진행';return}
    localStorage.removeItem('ocQrKey');pubQrKey(1);localStorage.setItem('ocQrKeyAt',String(Date.now()));logAct('보안 QR 교체');let ok=true;try{await pushAll()}catch(x){ok=false;alertMsg('새 열쇠로 올리지 못했습니다: '+(x.message||x)+' — 「다시 올리기」를 눌러 주세요.')}
    render();if(ok){alertMsg('새 보안 QR로 바꾸고 병동 화면에 올렸습니다. 이어서 인쇄 창이 열립니다 — 새 QR을 붙이고 옛 QR은 떼어 주세요.');await qrPrintItems(wardList().map(wardItem))}return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}});

/* ===== 수련교육부 「인턴 근무표」(게시용·개인용) 읽기 · 2026.12 운영 규칙 ===== */
const IN26={
  slots:[{id:'int-md',name:'인턴 MD 병동B·당직',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'MD',exRot:'',code:'당'},
    {id:'int-gs',name:'인턴 GS 당직',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'GS',exRot:'',code:'당'},
    {id:'int-or',name:'인턴 GY·마이너1조 반당직 (수술실)',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'GY,OS,NS',exRot:'',code:'반'},
    {id:'int-pd',name:'인턴 PD·마이너2조 당직 (병동·수술실)',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'PD,CS,RM,NU,EY,AN,PS,UR,ET',exRot:'',code:'당'},
    {id:'int-er-d',name:'인턴 ER Day',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'ER',exRot:'',code:'D'},
    {id:'int-er-3n',name:'인턴 ER 3N 브릿지',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'ER',exRot:'',code:'3N'},
    {id:'int-er-n3',name:'인턴 ER N3 브릿지',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'ER',exRot:'',code:'N3'},
    {id:'int-er-n',name:'인턴 ER Night',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'ER',exRot:'',code:'N'}],
  ward:['int-md','int-gs','int-or','int-pd'],
  ops:{times:{
      'int-md':{wdS:'07:00',wdE:'07:00',hoS:'07:00',hoE:'07:00',memo:'평일 07~18 병동B(나04~나06) 근무 후 18~익일 07 모든 MD 콜 · 토휴 07~21 가병동 MD·나07 케모포트 콜, 21~익일 07 모든 MD 콜'},
      'int-gs':{wdS:'07:00',wdE:'07:00',hoS:'07:00',hoE:'07:00',memo:'평일 07~18 GS 업무 후 18~익일 07 모든 GS 콜 · 토휴 07~익일 07 모든 GS 콜'},
      'int-or':{wdS:'18:00',wdE:'21:00',hoS:'07:00',hoE:'21:00',memo:'평일 07~18 본인 임상과 후 18~21 반당직(MD/GS 외 수술실 콜) · 토휴 07~21 MD/GS 외 수술실 콜 + 나병동 MD(나07 케모포트 제외) · PD 저녁근무 날은 반당직 없음'},
      'int-pd':{wdS:'18:00',wdE:'07:00',hoS:'07:00',hoE:'07:00',memo:'평일 18~21 MD/GS 외 병동 콜, 21~익일 07 MD/GS 외 병동·수술실 콜 · 토휴 07~21 병동 콜, 21~익일 07 병동·수술실 콜 · 드레싱·치과 콜 포함'},
      'int-er-d':{wdS:'07:00',wdE:'19:00',hoS:'07:00',hoE:'19:00',memo:'07~19 ER 업무만'},
      'int-er-3n':{wdS:'15:00',wdE:'03:00',hoS:'15:00',hoE:'03:00',memo:'15~익일 03 ER 업무만'},
      'int-er-n3':{wdS:'19:00',wdE:'03:00',hoS:'19:00',hoE:'03:00',memo:'19~익일 03 ER 업무만'},
      'int-er-n':{wdS:'19:00',wdE:'07:00',hoS:'19:00',hoE:'07:00',memo:'19~익일 07 ER 업무만'}},
    turns:[{id:'t-md-icu',parent:'int-md',name:'MD ICU턴',days:'wd',s:'07:00',e:'18:00',prio:2,code:'ICU'},
      {id:'t-md-a',parent:'int-md',name:'MD 병동A턴 (가06~가10·나07~나10)',days:'wd',s:'07:00',e:'18:00',prio:1,code:'A'},
      {id:'t-md-am',parent:'int-md',name:'MD 토휴 오전 (가병동)',days:'ho',s:'07:00',e:'12:00',prio:1,code:'오전'},
      {id:'t-gs-am',parent:'int-gs',name:'GS 토휴 오전',days:'ho',s:'07:00',e:'12:00',prio:1,code:'오전'},
      {id:'t-pd-eve',parent:'int-pd',name:'PD 저녁근무 (수술실)',days:'wd',s:'18:00',e:'21:00',prio:1,code:'저녁'}],
    routes:[
      {id:'m1',days:'wd',s:'07:00',e:'18:00',area:'가06~가10 · 나07~나10 MD (병동A)',to:['t-md-a'],scope:'int-md'},
      {id:'m2',days:'wd',s:'07:00',e:'18:00',area:'나04~나06 MD (병동B)',to:['int-md'],scope:'int-md'},
      {id:'m3',days:'wd',s:'07:00',e:'18:00',area:'ICU MD (3층 MSICU·NSICU 내과 입원환자 술기·동의서)',to:['t-md-icu'],scope:'int-md',need:'t-md-icu'},
      {id:'m4',days:'wd',s:'07:00',e:'18:00',area:'ER·ICU 복수천자',to:['t-md-icu'],scope:'int-md',need:'t-md-icu'},
      {id:'m5',days:'wd',s:'07:00',e:'18:00',area:'ER·ICU 복수천자 · ICU 술기 (ICU턴 미운영 날)',to:['int-md'],scope:'int-md',cond:'t-md-icu',note:'전문진료지원팀 back-up, 퇴근 뒤 당직 시작 전까지 공백은 병동B 인턴'},
      {id:'m6',days:'wd',s:'18:00',e:'07:00',area:'모든 MD 콜 (전체 병동)',to:['int-md'],scope:'int-md'},
      {id:'m7',days:'ho',s:'07:00',e:'12:00',area:'가병동 MD · 나07 케모포트',to:['t-md-am','int-md'],scope:'int-md'},
      {id:'m8',days:'ho',s:'12:00',e:'21:00',area:'가병동 MD · 나07 케모포트',to:['int-md'],scope:'int-md'},
      {id:'m9',days:'ho',s:'07:00',e:'21:00',area:'나병동 MD (나07 케모포트 제외)',to:['int-or'],scope:'int-md',note:'GY·마이너1조 당직인턴이 MD 인턴 대신'},
      {id:'m10',days:'ho',s:'21:00',e:'07:00',area:'모든 MD 콜 (전체 병동)',to:['int-md'],scope:'int-md'},
      {id:'g1',days:'wd',s:'07:00',e:'18:00',area:'GS 업무',to:['int-gs'],scope:'int-gs',note:'평일 낮에는 GS 정규 인턴도 GS 업무'},
      {id:'g2',days:'wd',s:'18:00',e:'07:00',area:'모든 GS 콜',to:['int-gs'],scope:'int-gs'},
      {id:'g3',days:'ho',s:'07:00',e:'12:00',area:'GS 콜',to:['t-gs-am','int-gs'],scope:'int-gs'},
      {id:'g4',days:'ho',s:'12:00',e:'07:00',area:'모든 GS 콜',to:['int-gs'],scope:'int-gs'},
      {id:'g5',days:'wd',s:'18:00',e:'21:00',area:'GS 수술 — 양방 동시에 열린 경우',to:['int-gs','int-or'],scope:'int-gs',note:'GS 인턴 우선, 동시에 열리면 GY·마이너1조 인턴'},
      {id:'g6',days:'ho',s:'07:00',e:'21:00',area:'GS 수술 — 양방 동시에 열린 경우',to:['int-gs','int-or'],scope:'int-gs',note:'GS 인턴 우선, 동시에 열리면 GY·마이너1조 인턴'},
      {id:'o1',days:'wd',s:'18:00',e:'21:00',area:'MD/GS 외 수술실 콜',to:['int-or'],scope:'int-or',cond:'t-pd-eve'},
      {id:'o2',days:'wd',s:'18:00',e:'21:00',area:'MD/GS 외 수술실 콜',to:['t-pd-eve'],scope:'int-pd',need:'t-pd-eve',note:'PD 저녁근무 날 — GY·마이너1조 반당직 대신'},
      {id:'o3',days:'ho',s:'07:00',e:'21:00',area:'MD/GS 외 수술실 콜',to:['int-or'],scope:'int-or'},
      {id:'p1',days:'wd',s:'18:00',e:'21:00',area:'MD/GS 외 병동 콜 · 드레싱 · 치과',to:['int-pd'],scope:'int-pd'},
      {id:'p2',days:'wd',s:'21:00',e:'07:00',area:'MD/GS 외 병동 · 수술실 콜 · 드레싱 · 치과',to:['int-pd'],scope:'int-pd'},
      {id:'p3',days:'ho',s:'07:00',e:'21:00',area:'MD/GS 외 병동 콜 · 드레싱 · 치과',to:['int-pd'],scope:'int-pd'},
      {id:'p4',days:'ho',s:'21:00',e:'07:00',area:'MD/GS 외 병동 · 수술실 콜 · 드레싱 · 치과',to:['int-pd'],scope:'int-pd'},
      {id:'e1',days:'all',s:'07:00',e:'15:00',area:'응급실 인턴 (ER 업무만)',to:['int-er-d'],scope:'int-er-d'},
      {id:'e2',days:'all',s:'15:00',e:'19:00',area:'응급실 인턴 (ER 업무만)',to:['int-er-d','int-er-3n'],scope:'int-er-d'},
      {id:'e3',days:'all',s:'19:00',e:'03:00',area:'응급실 인턴 (ER 업무만)',to:['int-er-n','int-er-3n','int-er-n3'],scope:'int-er-d'},
      {id:'e4',days:'all',s:'03:00',e:'07:00',area:'응급실 인턴 (ER 업무만)',to:['int-er-n'],scope:'int-er-d'}],
    skills:{title:'인턴 술기 업무 분장 (26.5.30. 부 시행)',rows:[
      ['남성 도뇨관 삽관','해당 병동/ICU 인턴','타 병동 인턴 · ICU: 병동B 인턴'],
      ['L-tube','해당 병동/ICU 인턴','타 병동 인턴 · ICU: 전문진료지원팀'],
      ['ABGA','해당 병동/ICU 인턴','타 병동 인턴 (부득이한 경우 전문진료지원팀)'],
      ['Dressing (Chemoport 제외 모든 삽관 부위: 중심정맥관 포함, 창상 드레싱 등)','해당 병동/ICU 인턴','타 병동 인턴 · ICU: 전문진료지원팀'],
      ['Chemoport 술기 (Dressing, Needling 모두 포함)','전문진료지원팀','전문진료지원팀'],
      ['골수천자','병동A 인턴','병동B 인턴'],
      ['복수천자 (오후에는 소화기내과 초음파실을 다른 검사 일정이 없을 때 사용 가능)','일반 병동: 병동B 인턴 · ER/ICU: ICU 인턴','일반 병동: 병동A 인턴 · ER/ICU: 병동B 인턴'],
      ['신생검 보조','병동B 인턴','병동A 인턴'],
      ['동의서','병동: 전문진료지원팀 · ICU: ICU 인턴','전문진료지원팀'],
      ['각종 환자 keep (진정 등 포함)','해당 병동/ICU 인턴','Keep으로 인한 해당 인턴 담당 call을 전문진료지원팀이 back-up']],
     notes:['골수천자·신생검 보조 등 술기 시행 시 우선 병동 인턴끼리 back-up, 부득이한 경우 각 과 진료지원팀이 업무 지원',
      '휴가 등으로 수련의 결원 시 ICU 턴을 운용하지 않으며(ER/ICU 복수천자는 병동B 인턴), 전문진료지원팀이 back-up — 전문진료지원팀 퇴근 뒤 당직 시작 전까지 공백은 병동B 인턴']}}};
const IN26_HEAD={'MD ICU':'t-md-icu','MD 병동A':'t-md-a','MD 병동B·당직':'int-md','MD 토휴 오전':'t-md-am','GS 당직':'int-gs','GS 토휴 오전':'t-gs-am','GY·마이너1조 반당직':'int-or','PD 저녁근무':'t-pd-eve','PD·마이너2조 당직':'int-pd','ER Day':'int-er-d','ER 3N 브릿지':'int-er-3n','ER N3 브릿지':'int-er-n3','ER Night':'int-er-n'};
const in26Ready=()=>{const ids=new Set(slots(curYm()).map(s=>s.id));return Object.values(IN26_HEAD).every(id=>ids.has(id))};
/* 날짜가 가로로 놓인 표 → 날짜가 세로인 표 */
const WCODE=/^(OFF|ICU|병동\s*[AB]?|당직|반당직|저녁|연차|오전|D|N|3N|N3)(\s|\(|$)/;
const cleanV=v=>String(v??'').replace(/\?$/,'').replace(/\s+/g,' ').trim();
const tSuf=v=>{const m=String(v).match(/\(\s*(\d{1,2})\s*~\s*(?:익일|익|당일|당)?\s*(\d{1,2})\s*시?\s*\)/);return m?' ('+m[1].padStart(2,'0')+'~'+m[2].padStart(2,'0')+')':''};
const ymDiff=(a,b)=>(+a.slice(0,4)-+b.slice(0,4))*12+(+a.slice(5)-+b.slice(5));
document.addEventListener('change',e=>{if(e.target.id==='rosFile'&&e.target.files?.[0]){rosQuick(e.target.files[0]);e.target.value=''}});
document.addEventListener('dragover',e=>{const d=e.target.closest?.('#qRosDrop');if(d){e.preventDefault();d.classList.add('over')}});
document.addEventListener('dragleave',e=>{const d=e.target.closest?.('#qRosDrop');if(d)d.classList.remove('over')});
document.addEventListener('drop',e=>{const d=e.target.closest?.('#qRosDrop');if(!d)return;e.preventDefault();d.classList.remove('over');const f=e.dataTransfer?.files?.[0];if(f)rosQuick(f)});
document.addEventListener('click',e=>{const t=e.target.closest('button[data-impsel]');if(!t||!S.impList)return;S.imp=S.impList[+t.dataset.impsel];S.month=S.imp.ym;S.impName=S.imp.fname;render();impCheck()});
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;
  if(t.id==='suTokSave'){const v=$('#suTok').value.trim();if(!/^(github_pat_|ghp_)/.test(v)){alertMsg('github_pat_ 또는 ghp_로 시작하는 열쇠를 넣으세요.');return}localStorage.setItem('ocGhTok',v);logAct('GitHub 열쇠 저장');render();return}
  if(t.id==='suKeySet'){const v=$('#suKey').value.trim();if(!/^[A-Za-z0-9_-]{16,64}$/.test(v)){alertMsg('열쇠는 영문·숫자 16자 이상입니다. 받은 열쇠를 그대로 붙여 넣으세요.');return}localStorage.setItem('ocQrKey',v);localStorage.setItem('ocQrKeyAt',String(Date.now()));logAct('보안 QR 열쇠 넣음');render();return}
  if(t.id==='suKeyNew'){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='이미 붙인 QR은 못 씁니다 — 한 번 더 누르면 새 열쇠';return}pubQrKey(1);localStorage.setItem('ocQrKeyAt',String(Date.now()));logAct('보안 QR 새 열쇠 만듦');render();alertMsg('새 열쇠를 만들었습니다. 당직표를 올린 뒤 「병동·QR 설정」에서 병동 QR을 새로 인쇄해 붙이세요.');return}
  if(t.id==='liveRe'){verifyLive(S.live.made);return}
  if(t.id==='gDayAdd'){const ym=S.month||curYm();const dv=String($('#gDay').value||'').replace(/\D/g,'');if(!/^\d{8}$/.test(dv)){alertMsg('날짜를 20261225처럼 숫자 8자리로 넣으세요.');return}const d0=dv.slice(0,4)+'-'+dv.slice(4,6)+'-'+dv.slice(6,8);const nx=ymd(new Date(+dv.slice(0,4),+dv.slice(4,6)-1,+dv.slice(6,8)+1));const k=$('#gDayKind').value;
    const [sT,eD,eT]=k==='day'?['08:00',d0,'17:30']:k==='night'?['17:30',nx,'08:00']:['08:00',nx,'08:00'];const g={s:d0+' '+sT,e:eD+' '+eT,who:'intern',title:$('#gDayWhy').value.trim()||'인턴 없음',cover:$('#gDayMsg').value.trim()};const gy=ymOf(d0);
    await schedMerge(gy,{gaps:[...(S.sched[gy]?.gaps||[]),g]});logAct('인턴 없는 날 등록: '+gapLine(g));S.ntcOpen=true;render();return}
});
