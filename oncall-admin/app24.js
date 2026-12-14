document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;
  if(t.id==='bkSave'||t.id==='bkSaveQ'){const pw=($('#bkPw')?.value||'').trim();if(pw.length<6){if(t.id==='bkSaveQ'){location.hash='#setup';setTimeout(()=>{$('#bkPw')?.focus()},300);return}$('#bkMsg').innerHTML='<span class="bad">백업 비밀번호를 6자 이상 넣으세요.</span>';return}
    const data={};for(const k of bkKeys())data[k]=localStorage.getItem(k);const pack={type:'oncall-backup',v:1,app:'병동 당직 의사 찾기',made:new Date().toISOString(),keys:Object.keys(data).length,sealed:await pubSeal(data,[pw])};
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
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;
  if(t.id==='suTokSave'){const v=$('#suTok').value.trim();if(!/^(github_pat_|ghp_)/.test(v)){alertMsg('github_pat_ 또는 ghp_로 시작하는 열쇠를 넣으세요.');return}localStorage.setItem('ocGhTok',v);logAct('GitHub 열쇠 저장');render();return}
  if(t.id==='suKeySet'){const v=$('#suKey').value.trim();if(!/^[A-Za-z0-9_-]{16,64}$/.test(v)){alertMsg('열쇠는 영문·숫자 16자 이상입니다. 받은 열쇠를 그대로 붙여 넣으세요.');return}localStorage.setItem('ocQrKey',v);localStorage.setItem('ocQrKeyAt',String(Date.now()));logAct('보안 QR 열쇠 넣음');render();return}
  if(t.id==='suKeyNew'){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='이미 붙인 QR은 못 씁니다 — 한 번 더 누르면 새 열쇠';return}pubQrKey(1);localStorage.setItem('ocQrKeyAt',String(Date.now()));logAct('보안 QR 새 열쇠 만듦');render();alertMsg('새 열쇠를 만들었습니다. 당직표를 올린 뒤 「병동·QR 설정」에서 병동 QR을 새로 인쇄해 붙이세요.');return}
  if(t.id==='liveRe'){verifyLive(S.live.made);return}
  if(t.id==='gDayAdd'){const ym=S.month||curYm();const dv=String($('#gDay').value||'').replace(/\D/g,'');if(!/^\d{8}$/.test(dv)){alertMsg('날짜를 20261225처럼 숫자 8자리로 넣으세요.');return}const d0=dv.slice(0,4)+'-'+dv.slice(4,6)+'-'+dv.slice(6,8);const nx=ymd(new Date(+dv.slice(0,4),+dv.slice(4,6)-1,+dv.slice(6,8)+1));const k=$('#gDayKind').value;
    const [sT,eD,eT]=k==='day'?['08:00',d0,'17:30']:k==='night'?['17:30',nx,'08:00']:['08:00',nx,'08:00'];const g={s:d0+' '+sT,e:eD+' '+eT,who:'intern',title:$('#gDayWhy').value.trim()||'인턴 없음',cover:$('#gDayMsg').value.trim()};const gy=ymOf(d0);
    await schedMerge(gy,{gaps:[...(S.sched[gy]?.gaps||[]),g]});logAct('인턴 없는 날 등록: '+gapLine(g));S.ntcOpen=true;render();return}
});
/* ===== 사진·캡처로 올리기 (글자 읽기) ===== */
const isImg=f=>!!f&&(/^image\//.test(f.type||'')||/\.(png|jpe?g|gif|bmp|webp)$/i.test(f.name||''));
document.addEventListener('change',e=>{const t=e.target;
  if(t.id==='ntcImg'&&t.files?.[0]){ocrNotice(t.files[0]);t.value='';return}
  if(S.ocr?.kind==='notice'&&S.ocr.res){const C=S.ocr.res.cands;if(t.dataset.occ!=null)C[+t.dataset.occ].on=t.checked;if(t.dataset.ock!=null)C[+t.dataset.ock].kind=t.value}},true);
document.addEventListener('input',e=>{const t=e.target;if(S.ocr?.kind==='notice'&&S.ocr.res){const C=S.ocr.res.cands;if(t.id==='ocrTxt')S.ocr.res.text=t.value;if(t.dataset.ocd!=null)C[+t.dataset.ocd].dayIn=t.value;if(t.dataset.ocw!=null)C[+t.dataset.ocw].title=t.value;if(t.dataset.ocv!=null)C[+t.dataset.ocv].cover=t.value}
  if(t.dataset.oc&&S.ocr?.res){const[i,k]=t.dataset.oc.split(',').map(Number);const r=S.ocr.res.rows[i];while(r.length<=k)r.push('');r[k]=t.value;t.classList.remove('low','fix')}},true);
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;
 try{
  if(t.id==='ocrX'){S.ocr=null;render();return}
  if(t.dataset.ocdel!=null&&S.ocr?.res){const i=+t.dataset.ocdel;S.ocr.res.rows.splice(i,1);S.ocr.res.conf.splice(i,1);S.ocr.res.fixed.splice(i,1);render();return}
  if(t.id==='ocrGo'&&S.ocr?.res){const rows=S.ocr.res.rows.map(r=>r.map(v=>v==null?'':String(v).trim()));S.impName='사진: '+S.ocr.name;S.ocr=null;await impRead('grid',rows);return}
  if(t.id==='ocrToNtc'&&S.ocr?.res){const ym=S.month||curYm();const add=($('#ocrTxt')?.value||S.ocr.res.text).trim();if(!add)return;const cur=(S.sched[ym]?.notice||'').trim();await schedMerge(ym,{notice:cur?cur+'\n'+add:add});logAct(ym+' 게시 공지 저장 (사진에서 읽음)');t.textContent='✓ 공지에 넣음';t.disabled=true;render();return}
  if(t.id==='ocrGaps'&&S.ocr?.res){const C=S.ocr.res.cands.filter(g=>g.on);if(!C.length){alertMsg('추가할 줄을 고르세요.');return}const byYm={};
    for(const g of C){const dv=String(g.dayIn??g.day).replace(/\D/g,'');if(!/^\d{8}$/.test(dv)){alertMsg('날짜를 20261225처럼 숫자 8자리로 고쳐 주세요: '+(g.dayIn??g.day));return}const d0=dv.slice(0,4)+'-'+dv.slice(4,6)+'-'+dv.slice(6,8);const[s,en]=dayGap(d0,g.kind,g);const gg={s,e:en,who:'intern',title:(g.title||'').trim()||'인턴 없음',cover:(g.cover||'').trim()};const gy=ymOf(d0);(byYm[gy]??=[]).push(gg)}
    let n=0;for(const[gy,L]of Object.entries(byYm)){await schedMerge(gy,{gaps:[...(S.sched[gy]?.gaps||[]),...L]});n+=L.length;L.forEach(g=>logAct('인턴 없는 날 등록 (사진): '+gapLine(g)))}
    S.ocr=null;S.ntcOpen=true;render();alertMsg('인턴 없는 날 '+n+'건을 넣었습니다. 위 「병동에 다시 올리기」를 누르면 병동 화면에 나옵니다.');return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}});
document.addEventListener('dragover',e=>{const d=e.target.closest?.('#ntcBox');if(d){e.preventDefault();d.classList.add('over')}});
document.addEventListener('dragleave',e=>{const d=e.target.closest?.('#ntcBox');if(d)d.classList.remove('over')});
document.addEventListener('drop',e=>{const d=e.target.closest?.('#ntcBox');if(!d)return;e.preventDefault();d.classList.remove('over');const f=e.dataTransfer?.files?.[0];if(isImg(f))ocrNotice(f);else if(f)alertMsg('공지는 사진·캡처 파일(PNG·JPG)을 넣어 주세요.')});
document.addEventListener('paste',e=>{if(!planA()||!staff()||location.hash!=='#month')return;const it=[...(e.clipboardData?.items||[])].find(x=>x.kind==='file'&&/^image\//.test(x.type));if(!it)return;const f=it.getAsFile();if(!f)return;
  const a=document.activeElement;if(a&&a.closest?.('#ntcBox')){e.preventDefault();ocrNotice(f);return}if(a&&/INPUT|TEXTAREA|SELECT/.test(a.tagName))return;e.preventDefault();ocrTable(f)},true);
/* ================= 시작 ================= */
tick();setInterval(()=>{tick();if(['now','mine'].includes(curView()))render()},30000);
(async()=>{try{await BE.init();const meta=await BE.get('app/meta');if(!meta)gateMode='init';S.me=await BE.me();
    const wq=new URLSearchParams(location.search).get('w'),qk=wq||(!S.me||S.me.qr?LS.get('qrkey'):null);
    if(qk&&meta){try{if(wq&&S.me&&!S.me.qr)await BE.logout();S.me=await BE.loginQr(qk);S.ward=S.me.ward;LS.set('ward',S.me.ward)}catch(e){LS.set('qrkey',null);if(S.me?.qr){await BE.logout();S.me=null}S.qrErr='이 QR 코드는 쓸 수 없습니다 (새로 만들어졌거나 QR 보기가 꺼짐). 간호부·관리자에게 새 QR을 받으세요.'}}
    S.ready=true;if(S.me)startWatches();render()}
  catch(x){S.bootErr='연결하지 못했습니다: '+(x.message||x)+' — firebase-config.js와 인터넷 연결을 확인하세요.';render()}})();

