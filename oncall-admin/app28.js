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
/* ================= 시작 ================= */
/* ================= 자동 초안 (플랜 A 안에서) ================= */
const AGRP=[['int','인턴 당직표'],['res','전공의 과별 당직표'],['staff','스태프(교수) 콜 당직']];
const grpOf=s=>(s.dept==='인턴'||/^int-/.test(s.id))?'int':(+s.level===3?'staff':'res');
const autoGrp=()=>({int:false,res:false,staff:false,...(cfg().autoGrp||{})});
const autoAny=()=>{const g=autoGrp();return !!(g.int||g.res||g.staff)};
const isErShift=s=>/^int-er/.test(s.id)||['D','N','3N','N3'].includes(s.code);
const isOptSlot=s=>/브릿지/.test(s.name)||['3N','N3'].includes(s.code);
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
/* ----- 링크 한 번으로 보안 QR 열쇠 맞추기 (#setqr=열쇠) ----- */
(()=>{const m=/^#setqr=([A-Za-z0-9_-]{16,64})$/.exec(location.hash);if(!m)return;
  try{localStorage.setItem('ocQrKey',m[1]);localStorage.setItem('ocQrTel','1');localStorage.setItem('ocQrKeyAt',String(Date.now()))}catch{}
  history.replaceState(null,'',location.pathname+location.search);
  const box=document.createElement('div');box.id='qrFix';box.setAttribute('role','dialog');box.setAttribute('aria-label','보안 QR 열쇠 맞춤');
  box.style.cssText='position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center;padding:16px';
  box.innerHTML='<div style="background:#fff;color:#111;max-width:420px;width:100%;border-radius:14px;padding:22px;box-shadow:0 10px 30px rgba(0,0,0,.25);text-align:center;line-height:1.6">'+
   '<div style="font-size:40px">✅</div><h3 style="margin:6px 0 4px">병동 QR 열쇠를 맞췄습니다</h3>'+
   '<p style="margin:0 0 14px">이제 아래 버튼 하나만 누르면<br>병동에 붙인 QR로 다시 열립니다.</p>'+
   '<button id="qrFixGo" style="width:100%;font-size:18px;padding:14px;border:0;border-radius:10px;background:#1a7f37;color:#fff;font-weight:700">병동에 다시 올리기</button>'+
   '<p id="qrFixMsg" style="margin:10px 0 0;min-height:1.6em"></p>'+
   '<button id="qrFixClose" style="margin-top:6px;background:none;border:0;color:#555;text-decoration:underline">닫기</button></div>';
  const show=()=>document.body.appendChild(box);document.body?show():addEventListener('DOMContentLoaded',show);
  box.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;const msgEl=box.querySelector('#qrFixMsg');
    if(b.id==='qrFixClose'){box.remove();render();return}
    if(b.id==='qrFixGo'){if(!S.me){msgEl.textContent='먼저 로그인해 주세요. 로그인한 뒤 이 버튼을 다시 누르면 됩니다.';box.style.alignItems='flex-start';return}
      b.disabled=true;b.textContent='올리는 중…';msgEl.textContent='';
      try{const d=await buildPub();await ghPutV(d);snapSave();try{logAct('보안 QR 열쇠 맞춤 후 다시 올림')}catch{}
        b.textContent='✓ 올렸습니다';msgEl.innerHTML='1~2분 뒤 병동 QR을 다시 찍어 보세요.'}
      catch(x){b.disabled=false;b.textContent='다시 시도';const m=x.message||String(x);msgEl.innerHTML=/확정된 달이 없/.test(m)?'<b style="color:#b42318">이 기기에는 올린 당직표가 없습니다.</b><br>당직표는 그것을 올린 <b>PC의 브라우저</b>에만 저장되어 있습니다. 당직표를 올린 그 PC에서 이 링크를 열어 주세요.':'<b style="color:#b42318">올리지 못했습니다</b> — '+esc(m)}}});
})();
tick();setInterval(()=>{tick();if(['now','mine'].includes(curView()))render()},30000);
(async()=>{try{await BE.init();const meta=await BE.get('app/meta');if(!meta)gateMode='init';S.me=await BE.me();
    const wq=new URLSearchParams(location.search).get('w'),qk=wq||(!S.me||S.me.qr?LS.get('qrkey'):null);
    if(qk&&meta){try{if(wq&&S.me&&!S.me.qr)await BE.logout();S.me=await BE.loginQr(qk);S.ward=S.me.ward;LS.set('ward',S.me.ward)}catch(e){LS.set('qrkey',null);if(S.me?.qr){await BE.logout();S.me=null}S.qrErr='이 QR 코드는 쓸 수 없습니다 (새로 만들어졌거나 QR 보기가 꺼짐). 간호부·관리자에게 새 QR을 받으세요.'}}
    S.ready=true;if(S.me)startWatches();render()}
  catch(x){S.bootErr='연결하지 못했습니다: '+(x.message||x)+' — firebase-config.js와 인터넷 연결을 확인하세요.';render()}})();

