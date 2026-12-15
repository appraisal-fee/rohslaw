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

