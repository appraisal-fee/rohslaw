(async()=>{try{await BE.init();const meta=await BE.get('app/meta');if(!meta)gateMode='init';S.me=await BE.me();
    const wq=new URLSearchParams(location.search).get('w'),qk=wq||(!S.me||S.me.qr?LS.get('qrkey'):null);
    if(qk&&meta){try{if(wq&&S.me&&!S.me.qr)await BE.logout();S.me=await BE.loginQr(qk);S.ward=S.me.ward;LS.set('ward',S.me.ward)}catch(e){LS.set('qrkey',null);if(S.me?.qr){await BE.logout();S.me=null}S.qrErr='이 QR 코드는 쓸 수 없습니다 (새로 만들어졌거나 QR 보기가 꺼짐). 간호부·관리자에게 새 QR을 받으세요.'}}
    S.ready=true;if(S.me)startWatches();render()}
  catch(x){S.bootErr='연결하지 못했습니다: '+(x.message||x)+' — firebase-config.js와 인터넷 연결을 확인하세요.';render()}})();

