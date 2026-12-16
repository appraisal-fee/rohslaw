document.addEventListener('click',async e=>{const t=e.target.closest('button[data-updel]');if(!t)return;const ym=t.dataset.updel;
  if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent=(+ym.slice(5))+'월 당직표를 지웁니다 — 한 번 더 누르세요';t.classList.add('danger');setTimeout(()=>{if(t.isConnected){t.dataset.arm='';t.textContent='삭제';t.classList.remove('danger')}},6000);return}
  t.disabled=true;t.textContent='지우는 중…';const steps=[];
  try{const sc=S.sched[ym]||{};await setSched(ym,{},{pub:false,appr:null},'당직표 삭제');await schedMerge(ym,{tw:{},files:[],upAt:0,gaps:(sc.gaps||[]).filter(g=>g.src!=='imp')});logAct(ym+' 올린 당직표 삭제');steps.push([1,ym.slice(0,4)+'년 '+(+ym.slice(5))+'월 당직표 삭제']);
    const miss=setupMiss();if(miss.length)steps.push([0,'병동 화면에는 아직 반영되지 않았습니다 — 처음 설정 필요: '+miss.join(', ')]);
    else{const left=(await pubMonths()).filter(x=>x.pub).length;const d=await buildPub({empty:!left});await ghPutV(d);snapSave();steps.push([1,'병동 화면에서도 뺌 — 반영 확인 중'+(left?'':' (올라간 당직표 없음)')])}}
  catch(x){steps.push([0,'지우지 못함 — '+(x.message||x)])}
  S.qRes={steps,extra:''};render()});
document.addEventListener('click',e=>{const t=e.target.closest('button[data-impdrop]');if(!t||!S.impSrcs)return;S.impSrcs.splice(+t.dataset.impdrop,1);const L=mergeImps(S.impSrcs);S.impList=L.length?L:null;S.imp=L[0]||null;if(S.imp){S.month=S.imp.ym;S.impName=S.imp.fname;impCheck()}else S.impSrcs=null;render()});
document.addEventListener('click',e=>{const t=e.target.closest('button[data-impsel]');if(!t||!S.impList)return;S.imp=S.impList[+t.dataset.impsel];S.month=S.imp.ym;S.impName=S.imp.fname;render();impCheck()});
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;
  if(t.id==='suTokSave'){const v=$('#suTok').value.trim();if(!/^(github_pat_|ghp_)/.test(v)){alertMsg('github_pat_ 또는 ghp_로 시작하는 열쇠를 넣으세요.');return}t.disabled=true;t.textContent='확인 중…';const D2=await ghDiag(v,pubCfg().repo);if(!D2.ok&&!/접속하지 못했|응답 오류/.test(D2.msg)){S.ghChk={ok:false,msg:'열쇠를 저장하지 않았습니다. '+D2.msg};render();return}localStorage.setItem('ocGhTok',v);S.ghChk=D2;logAct('GitHub 열쇠 저장');render();return}
  if(t.id==='ghChk'){t.disabled=true;t.textContent='확인 중…';S.ghChk=await ghDiag(pubTok(),pubCfg().repo);render();return}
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
  if(t.id==='ocrX'){S.ocr=null;if(S.ocrWait){const w=S.ocrWait;S.ocrWait=null;w(false)}render();return}
  if(t.dataset.ocdel!=null&&S.ocr?.res){const i=+t.dataset.ocdel;S.ocr.res.rows.splice(i,1);S.ocr.res.conf.splice(i,1);S.ocr.res.fixed.splice(i,1);render();return}
  if(t.id==='ocrGo'&&S.ocr?.res){const rows=S.ocr.res.rows.map(r=>r.map(v=>v==null?'':String(v).trim()));S.impName='사진: '+S.ocr.name;S.ocr=null;await impRead('grid',rows);if(S.ocrWait){const w=S.ocrWait;S.ocrWait=null;w(true)}return}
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
document.addEventListener('click',e=>{const b=e.target.closest('[data-atlr],[data-atld],[data-atli]');if(!b)return;
  if(b.dataset.atlr){S.tlR=b.dataset.atlr;S.tlD=0;S.tlI='';render();return}
  if(b.dataset.atld!==undefined){S.tlD=b.dataset.atld==='0'?0:(S.tlD||0)+(+b.dataset.atld);S.tlI='';render();return}
  if(b.dataset.atli){S.tlI=b.dataset.atli;const p=$('.tlwrap .tlinfo');if(p)p.textContent=S.tlI}});
document.addEventListener('toggle',e=>{if(e.target.classList?.contains('tlwrap'))S.tlOpen=e.target.open},true);
/* ================= 당직 맞교환 검토·승인 ================= */
const ub64u=t=>{try{t=t.replace(/-/g,'+').replace(/_/g,'/');while(t.length%4)t+='=';return JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(t),c=>c.charCodeAt(0))))}catch{return null}};
(()=>{const m=/^#swap=([A-Za-z0-9_-]+)$/.exec(location.hash);if(!m)return;const P=ub64u(m[1]);history.replaceState(null,'',location.pathname+location.search+'#month');if(P&&P.t==='swap'&&P.a?.d&&P.a?.s&&P.a?.p&&P.to)S.swapIn=P;else setTimeout(()=>alertMsg('맞교환 링크를 읽지 못했습니다.'),500)})();
const swLog=()=>{try{return JSON.parse(localStorage.getItem('ocSwaps')||'[]')}catch{return[]}};
document.addEventListener('click',async e=>{const b=e.target.closest('[data-swap]');if(!b)return;const P=S.swapIn,k=b.dataset.swap;if(!P)return;
  const log=st=>{const L=swLog();L.push({at:Date.now(),p:P,st,why:$('#swWhy')?.value?.trim()||'',by:S.me?.name||S.me?.id||''});localStorage.setItem('ocSwaps',JSON.stringify(L.slice(-200)))};
  if(k==='close'){S.swapIn=null;S.swMsg='';render();return}
  if(k==='no'){log('반려');logAct('맞교환 반려');S.swapIn=null;alertMsg('반려했습니다. 신청한 분께 알려 주세요.');render();return}
  if(k==='ok'){const X=swPlan(P);if(!X.okNow)return;b.disabled=true;b.textContent='반영하는 중…';
    try{for(const ym of X.yms)await setSched(ym,X.A[ym],{pub:true,appr:{st:'승인',okBy:S.me.id,okName:S.me.name||S.me.id,okAt:Date.now(),note:'맞교환 승인'}},'맞교환 승인');log('승인');logAct('맞교환 승인 '+P.a.d);
      let msg='당직표에 반영했습니다.';if(!setupMiss().length){try{const d=await buildPub();await ghPutV(d);msg+=' 병동 화면에도 올렸습니다(1~2분 뒤 반영).'}catch(x){msg+=' 병동에는 올리지 못했습니다 — '+(x.message||x)}}
      S.swapIn=null;S.swMsg='';alertMsg('✓ 맞교환 승인 — '+msg);render()}catch(x){S.swMsg='<span class="bad">'+esc(x.message||String(x))+'</span>';render()}return}});
/* ================= 여러 PC에서 함께 쓰기 (GitHub에 잠가 두기) ================= */
const SYNC_PATH='oncall-admin/store.sealed.json',SYNC_LOCAL=new Set(['ocDeptName','ocGhTok','ocSyncPw','ocSyncSha','ocSyncMeta','ocPcName','ocMoreOn','ocDraft','ocSyncAuto','ocTheme']);
const LSg=k=>{try{return localStorage.getItem(k)}catch{return null}},LSs=(k,v)=>{try{v==null?localStorage.removeItem(k):localStorage.setItem(k,v)}catch{}};
const syncPw=()=>LSg('ocSyncPw')||'',syncMeta=()=>{try{return JSON.parse(LSg('ocSyncMeta')||'null')}catch{return null}},pcName=()=>LSg('ocPcName')||'';
document.addEventListener('click',async e=>{const b=e.target.closest('[data-sync]');if(!b)return;const k=b.dataset.sync;const pwIn=$('#syPw')?.value?.trim(),pcIn=$('#syPc')?.value?.trim();
  if(pwIn){if(pwIn.length<10){S.syMsg='<span class="bad">공유 비밀번호는 10자 이상이어야 합니다.</span>';render();return}LSs('ocSyncPw',pwIn)}if(pcIn!=null&&$('#syPc'))LSs('ocPcName',pcIn);
  if(k==='later'){S.syncNewer=null;S.syncConflict=null;render();return}
  try{if(k==='save'||k==='force'){b.disabled=true;const m=await syncSave(k==='force');S.syMsg='<span class="good">✓ 저장했습니다 — '+esc(fmtStamp(Date.parse(m.made)))+'</span>';render()}
    else if(k==='load'){if(b.dataset.arm!=='1'){b.dataset.arm='1';b.textContent='이 PC 자료를 GitHub 내용으로 바꿉니다 — 한 번 더';return}b.disabled=true;const d=await syncLoad();alertMsg('불러왔습니다 ('+(d.by||'')+'). 화면을 새로 엽니다.');setTimeout(()=>location.reload(),700)}}
  catch(x){if(x.conflict){S.syncConflict={made:x.meta?.made,by:x.meta?.by};S.syMsg='<span class="bad">다른 PC가 먼저 저장했습니다. 위 안내에서 고르세요.</span>'}else S.syMsg='<span class="bad">'+esc(x.message||String(x))+'</span>';render()}});
document.addEventListener('change',e=>{if(e.target.id==='syAuto')LSs('ocSyncAuto',e.target.checked?'1':'0')});
setTimeout(syncCheck,2500);
document.addEventListener('click',e=>{if(e.target.closest('#themeBtn')){const cur=document.documentElement.dataset.theme||'auto',nx={auto:'dark',dark:'light',light:'auto'}[cur];if(nx==='auto')delete document.documentElement.dataset.theme;else document.documentElement.dataset.theme=nx;try{nx==='auto'?localStorage.removeItem('ocTheme'):localStorage.setItem('ocTheme',nx)}catch{}themeLabel()}});
setTimeout(themeLabel,0);
/* ================= 자동 초안 (플랜 A 안에서) ================= */
const AGRP=[['int','인턴 당직표'],['res','전공의 과별 당직표'],['staff','스태프(교수) 콜 당직']];
const grpOf=s=>(s.dept==='인턴'||/^int-/.test(s.id))?'int':(+s.level===3?'staff':'res');
const autoGrp=()=>({int:false,res:false,staff:false,...(cfg().autoGrp||{})});
const autoAny=()=>{const g=autoGrp();return !!(g.int||g.res||g.staff)};
const isErShift=s=>/^int-er/.test(s.id)||['D','N','3N','N3'].includes(s.code);
const isOptSlot=s=>/브릿지/.test(s.name)||['3N','N3'].includes(s.code);
const addDay=(d,n)=>{const x=pd(d);x.setDate(x.getDate()+n);return ymd(x)};
document.addEventListener('change',async e=>{const t=e.target;if(!t.dataset?.drk)return;const d=t.dataset.drd,k=t.dataset.drk,v=k==='wkendOnce'?t.checked:+t.value;const doc=hrDoc(),by=structuredClone(doc.byDept||{});by[d]={...(by[d]||{}),[k]:v};
  await BE.set('app/hrules',{...doc,byDept:by,at:Date.now()});S.hr={...doc,byDept:by};logAct(d+' 당직 규칙 '+k+'='+v);S.drMsg=esc(d)+' 규칙을 저장했습니다. 다음 초안부터 적용됩니다.';render()});
document.addEventListener('click',async e=>{const b=e.target.closest('[data-agrp],[data-showtel],#telStrip,#agGo,#agAgain,#agBack,#agPub');if(!b)return;
  if(b.id==='telStrip'){const m=$('#telStripMsg');if(b.dataset.arm!=='1'){b.dataset.arm='1';b.textContent='한 번 더 누르면 지웁니다';m.textContent='병동 화면에서 전공의·인턴 전화번호가 모두 사라집니다. 당직표는 그대로입니다.';return}
    b.dataset.arm='';b.disabled=true;b.textContent='지우는 중…';
    try{const n=await stripLiveTel();if(cfg().showTel)await BE.merge('app/config',{showTel:false,at:Date.now()});S.telStripMsg='<b class="good">✓ 병동 자료에서 연락처 '+n+'건을 지웠습니다.</b> 1~2분 뒤 병동 화면에 반영됩니다. 설정도 「안 보임」으로 맞췄습니다.';render()}
    catch(x){S.telStripMsg='<b class="bad">지우지 못했습니다</b> — '+esc(x.message||String(x));render()}return}
  if(b.dataset.showtel){const on=b.dataset.showtel==='1';if(on===cfg().showTel)return;await BE.merge('app/config',{showTel:on,at:Date.now()});logAct('병동 화면 전공의 연락처 '+(on?'보임':'안 보임'));render();alertMsg('전공의 연락처를 병동 화면에서 '+(on?'보이게':'안 보이게')+' 했습니다. 「당직표 올리기」 화면의 「병동에 다시 올리기」를 누르면 반영됩니다.');return}
  if(b.dataset.agrp){await BE.merge('app/config',{autoGrp:{...autoGrp(),[b.dataset.agrp]:b.dataset.on==='1'},at:Date.now()});logAct('자동 초안 '+b.dataset.agrp+' '+(b.dataset.on==='1'?'켬':'끔'));render();return}
  if(b.id==='agGo'||b.id==='agAgain'){b.disabled=true;try{await agMake()}finally{b.disabled=false}return}
  if(b.id==='agBack'){S.draft=null;draftSave();S.step=2;render();return}
  if(b.id==='agPub'){await agPublish(b);return}});
document.addEventListener('change',e=>{const t=e.target;if(t.dataset?.dc&&S.draft){const[d,sid]=t.dataset.dc.split('|');(S.draft.a[d]??={});if(t.value)S.draft.a[d][sid]=t.value;else delete S.draft.a[d][sid];const sx=$('.dtw')?.scrollLeft||0,sy=scrollY;render();requestAnimationFrame(()=>{const w=$('.dtw');if(w)w.scrollLeft=sx;scrollTo(0,sy)})}});
/* ----- 차례대로 올리기 · 더 보기 · 설정 메뉴 ----- */
try{const dr=JSON.parse(localStorage.getItem('ocDraft')||'null');if(dr?.ym&&dr.a)S.draft=dr}catch{}
try{if(localStorage.getItem('ocMoreOn')==='1')document.body.classList.add('moreOn')}catch{}
document.addEventListener('click',e=>{const b=e.target.closest('[data-qstep],#moreTg,#goPubSet');if(!b)return;
  if(b.dataset.qstep){S.qRes=null;S.step=+b.dataset.qstep;render();scrollTo({top:0,behavior:'smooth'});return}
  if(b.id==='moreTg'){setMore(!document.body.classList.contains('moreOn'));render();return}
  if(b.id==='goPubSet'){setMore(true);S.pubOpen=true;location.hash='#month';setTimeout(()=>{const x=$('#pubBox');if(x){x.open=true;x.scrollIntoView({behavior:'smooth',block:'start'})}},400)}});
