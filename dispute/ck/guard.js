/* 이용 코드: 발급일(2024-01-01부터 일수 2바이트)+기간(1)+일련(3) + HMAC-SHA256 앞 6바이트 → 20자 */
var LIC=(function(){
var KEY="8aa94d7b6b72f40bb8bdfc6d7abb22dc70769b55dde7307e722983e320374387";
function hx(h){var a=new Uint8Array(h.length/2);for(var i=0;i<a.length;i++)a[i]=parseInt(h.substr(i*2,2),16);return a}
var K256=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
function sha(m){var l=m.length,n=((l+9+63)>>6)<<6,b=new Uint8Array(n);b.set(m);b[l]=0x80;var bl=l*8;b[n-4]=bl>>>24&255;b[n-3]=bl>>>16&255;b[n-2]=bl>>>8&255;b[n-1]=bl&255;
 var H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],w=new Array(64);
 for(var o=0;o<n;o+=64){for(var i=0;i<16;i++)w[i]=(b[o+i*4]<<24|b[o+i*4+1]<<16|b[o+i*4+2]<<8|b[o+i*4+3])|0;
  for(i=16;i<64;i++){var x=w[i-15],y=w[i-2],s0=(x>>>7|x<<25)^(x>>>18|x<<14)^(x>>>3),s1=(y>>>17|y<<15)^(y>>>19|y<<13)^(y>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)|0}
  var a=H[0],c=H[1],d=H[2],e=H[3],f=H[4],g=H[5],h=H[6],k=H[7];
  for(i=0;i<64;i++){var S1=(f>>>6|f<<26)^(f>>>11|f<<21)^(f>>>25|f<<7),ch=(f&g)^(~f&h),t1=(k+S1+ch+K256[i]+w[i])|0,S0=(a>>>2|a<<30)^(a>>>13|a<<19)^(a>>>22|a<<10),mj=(a&c)^(a&d)^(c&d),t2=(S0+mj)|0;k=h;h=g;g=f;f=(e+t1)|0;e=d;d=c;c=a;a=(t1+t2)|0}
  H[0]=H[0]+a|0;H[1]=H[1]+c|0;H[2]=H[2]+d|0;H[3]=H[3]+e|0;H[4]=H[4]+f|0;H[5]=H[5]+g|0;H[6]=H[6]+h|0;H[7]=H[7]+k|0}
 var r=new Uint8Array(32);for(i=0;i<8;i++){r[i*4]=H[i]>>>24;r[i*4+1]=H[i]>>>16&255;r[i*4+2]=H[i]>>>8&255;r[i*4+3]=H[i]&255}return r}
function hmac(key,msg){var k=key.length>64?sha(key):key,ip=new Uint8Array(64+msg.length),op=new Uint8Array(96);for(var i=0;i<64;i++){var v=i<k.length?k[i]:0;ip[i]=v^0x36;op[i]=v^0x5c}ip.set(msg,64);op.set(sha(ip),64);return sha(op)}
var A="0123456789ABCDEFGHJKMNPQRSTVWXYZ";
function enc(b){var bits=0,v=0,o="";for(var i=0;i<b.length;i++){v=(v<<8)|b[i];bits+=8;while(bits>=5){o+=A[(v>>>(bits-5))&31];bits-=5}}if(bits)o+=A[(v<<(5-bits))&31];return o}
function dec(s){var bits=0,v=0,o=[];for(var i=0;i<s.length;i++){var c=A.indexOf(s[i]);if(c<0)return null;v=((v<<5)|c)&0xffff;bits+=5;if(bits>=8){o.push((v>>>(bits-8))&255);bits-=8}}return new Uint8Array(o)}
function norm(s){return String(s||"").toUpperCase().replace(/[\s\-_.]/g,"").replace(/O/g,"0").replace(/[IL]/g,"1").replace(/U/g,"V")}
var DUR=[["1일",{d:1}],["3일",{d:3}],["7일",{d:7}],["한 달",{m:1}],["분기(3개월)",{m:3}],["반기(6개월)",{m:6}],["1년",{m:12}],["영구",{p:1}]];
var EP=new Date(2024,0,1);
function dayIdx(dt){var d=new Date(dt.getFullYear(),dt.getMonth(),dt.getDate());return Math.round((d-EP)/864e5)}
function fromIdx(n){var d=new Date(EP);d.setDate(d.getDate()+n);return d}
function expiry(idx,du){var t=DUR[du];if(!t||t[1].p)return null;var d=fromIdx(idx);if(t[1].d)d.setDate(d.getDate()+t[1].d);else{var day=d.getDate();d.setDate(1);d.setMonth(d.getMonth()+t[1].m);var last=new Date(d.getFullYear(),d.getMonth()+1,0).getDate();d.setDate(Math.min(day,last))}d.setHours(23,59,59,999);return d}
function make(issue,du,serial){var i=dayIdx(issue),s=serial==null?Math.floor(Math.random()*16777216):serial,p=new Uint8Array([i>>8&255,i&255,du&255,s>>16&255,s>>8&255,s&255]),m=hmac(hx(KEY),p),all=new Uint8Array(12);all.set(p);all.set(m.subarray(0,6),6);var c=enc(all);return{code:c.replace(/(.{5})(?=.)/g,"$1-"),serial:s,exp:expiry(i,du),issue:fromIdx(i)}}
function check(code){var c=norm(code);if(c.length!==20)return{ok:false,why:"코드 글자 수가 맞지 않습니다(20자)."};var b=dec(c);if(!b||b.length<12)return{ok:false,why:"코드에 쓸 수 없는 글자가 있습니다."};
 var p=b.subarray(0,6),m=hmac(hx(KEY),p);for(var i=0;i<6;i++)if(m[i]!==b[6+i])return{ok:false,why:"올바른 이용 코드가 아닙니다."};
 var idx=p[0]<<8|p[1],du=p[2];if(!DUR[du])return{ok:false,why:"올바른 이용 코드가 아닙니다."};return{ok:true,idx:idx,du:du,label:DUR[du][0],issue:fromIdx(idx),exp:expiry(idx,du),serial:p[3]<<16|p[4]<<8|p[5],code:c.replace(/(.{5})(?=.)/g,"$1-")}}
return{DUR:DUR,make:make,check:check,fmt:function(d){return d?d.getFullYear()+"-"+("0"+(d.getMonth()+1)).slice(-2)+"-"+("0"+d.getDate()).slice(-2):"영구"}};
})();
/* 앱 잠금(PIN·지문), 법무코드 권한, 판례 사건번호 가림, 판례 일괄 복사 방지 */
(function(){
"use strict";
var LEGAL_SALT="cmc-bucheon-legal-v1",LEGAL_HASH="acbc9302d789e701dc371be37bf24853427c234d6d18feb03fd013373ea0d800",IDLE0=10*60*1000,LEGAL_TTL=8*3600*1000;
var de=document.documentElement;de.classList.add("glock");
/* 화면 테마: night(야간 19~07시 어둡게, 기본) / system / light / dark */
function theme(){var t;try{t=JSON.parse(localStorage.getItem("gTheme"))}catch(e){}return t||"night"}
function isNight(){var h=new Date().getHours();return h>=19||h<7}
function applyTheme(){var t=theme(),v=t==="light"?"light":t==="dark"?"dark":t==="night"?(isNight()?"dark":"light"):"";if(v)de.setAttribute("data-theme",v);else de.removeAttribute("data-theme");var m=document.querySelector('meta[name="theme-color"]');if(!m){m=document.createElement("meta");m.name="theme-color";(document.head||de).appendChild(m)}m.content=v==="dark"||(!v&&window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches)?"#0f1418":"#ffffff"}
applyTheme();setInterval(applyTheme,60000);
function fsz(){var v;try{v=JSON.parse(localStorage.getItem("gFont"))}catch(e){}return v||100}
function applyFont(){var v=fsz();if(document.body)document.body.style.zoom=v===100?"":String(v/100);de.style.setProperty("--g-zoom",v/100)}
if(document.body)applyFont();else document.addEventListener("DOMContentLoaded",applyFont);
/* 설치형 앱: 서비스워커·설치 안내 */
var instEvt=null;window.addEventListener("beforeinstallprompt",function(e){e.preventDefault();instEvt=e});
try{if("serviceWorker" in navigator&&location.protocol==="https:")navigator.serviceWorker.register("sw.js").catch(function(){})}catch(e){}
function standalone(){return(window.matchMedia&&matchMedia("(display-mode: standalone)").matches)||navigator.standalone===true}
function ld(k){try{return JSON.parse(localStorage.getItem(k))}catch(e){return null}}
function sv(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
function rm(k){try{localStorage.removeItem(k)}catch(e){}}
/* SHA-256 (순수 JS) */
function sha(s){var K=[],H=[],i,j,w=[];function f(x){return(x-(x|0))*4294967296|0}
 for(var c=2,n=0;n<64;c++){for(j=2;j*j<=c&&c%j;j++);if(j*j>c){if(n<8)H[n]=f(Math.pow(c,1/2));K[n++]=f(Math.pow(c,1/3))}}
 var b=unescape(encodeURIComponent(s)),l=b.length*8,m=[];for(i=0;i<b.length;i++)m[i>>2]|=b.charCodeAt(i)<<(24-(i%4)*8);
 m[l>>5]|=0x80<<(24-l%32);m[((l+64>>9)<<4)+15]=l;
 for(i=0;i<m.length;i+=16){var a=H.slice(0);for(j=0;j<64;j++){if(j<16)w[j]=m[i+j]|0;else{var x=w[j-15],y=w[j-2];w[j]=(((x>>>7|x<<25)^(x>>>18|x<<14)^(x>>>3))+w[j-7]+((y>>>17|y<<15)^(y>>>19|y<<13)^(y>>>10))+w[j-16])|0}
  var t1=(a[7]+((a[4]>>>6|a[4]<<26)^(a[4]>>>11|a[4]<<21)^(a[4]>>>25|a[4]<<7))+((a[4]&a[5])^(~a[4]&a[6]))+K[j]+w[j])|0,t2=(((a[0]>>>2|a[0]<<30)^(a[0]>>>13|a[0]<<19)^(a[0]>>>22|a[0]<<10))+((a[0]&a[1])^(a[0]&a[2])^(a[1]&a[2])))|0;
  a=[(t1+t2)|0].concat(a);a[4]=(a[4]+t1)|0;a.length=8}for(j=0;j<8;j++)H[j]=(H[j]+a[j])|0}
 var o="";for(i=0;i<8;i++)o+=("00000000"+(H[i]>>>0).toString(16)).slice(-8);return o}
function slow(p,salt){var h=sha(salt+"|"+p);for(var i=0;i<20000;i++)h=sha(h+salt);return h}
function rnd(){var a=new Uint8Array(12);(window.crypto||{}).getRandomValues?crypto.getRandomValues(a):a.forEach(function(_,i){a[i]=Math.random()*256|0});return Array.prototype.map.call(a,function(x){return("0"+x.toString(16)).slice(-2)}).join("")}
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}

/* ---------- 법무 권한 ---------- */
var legalCbs=[];
var legalUntil=0;
function legalOK(){return legalUntil>Date.now()}
function setLegal(on){legalUntil=on?Date.now()+LEGAL_TTL:0;rm("gLegalUntil");remask();legalCbs.forEach(function(f){try{f(on)}catch(e){}})}
var codeFail=ld("gCodeFail")||{n:0,t:0};
function askLegal(why,ok){
 if(legalOK()){ok&&ok();return}
 var d=dlg('<h2>법무코드 입력</h2><p>'+esc(why||"이 화면은 법무 담당만 볼 수 있습니다.")+'</p><input type="password" id="gCode" autocomplete="off" placeholder="법무코드"><p class="g-err" id="gCodeErr"></p><div class="g-btns"><button type="button" class="g-btn" data-g="ok">확인</button><button type="button" class="g-btn ghost" data-g="no">취소</button></div><p class="g-note">앱이 잠기거나 다시 열면 법무코드를 다시 넣어야 합니다.</p>');
 var inp=d.querySelector("#gCode"),er=d.querySelector("#gCodeErr");setTimeout(function(){inp.focus()},50);
 function go(){var w=codeFail.t-Date.now();if(w>0){er.textContent=Math.ceil(w/1000)+"초 뒤에 다시 시도하세요.";return}
  er.textContent="확인 중…";setTimeout(function(){
   if(LEGAL_HASH.indexOf("__")!==0&&slow(inp.value.trim(),LEGAL_SALT)===LEGAL_HASH){codeFail={n:0,t:0};sv("gCodeFail",codeFail);close(d);setLegal(true);ok&&ok()}
   else{codeFail.n++;if(codeFail.n>=5){codeFail.t=Date.now()+60000;codeFail.n=0}sv("gCodeFail",codeFail);er.textContent=codeFail.t>Date.now()?"5번 틀렸습니다. 1분 뒤에 다시 시도하세요.":"법무코드가 맞지 않습니다.";inp.value="";inp.focus()}},20)}
 d.addEventListener("click",function(e){var b=e.target.closest("[data-g]");if(!b)return;if(b.dataset.g==="ok")go();else close(d)});
 inp.addEventListener("keydown",function(e){if(e.key==="Enter")go()});
}
function dlg(html){var d=document.createElement("div");d.className="g-dlg";d.innerHTML='<div class="g-box" role="dialog" aria-modal="true">'+html+'</div>';document.body.appendChild(d);return d}
function close(d){if(d&&d.parentNode)d.parentNode.removeChild(d)}

/* ---------- 잠금 ---------- */
var locked=true,lastAct=Date.now(),pinFail=ld("gPinFail")||{n:0,t:0},lockEl=null,buf="",stage="",first="";
function idleMs(){var m=+ld("gIdle");return m>0?m*60000:IDLE0}
function noLock(){return!!ld("gNoLock")}
function verifyPin(p){var x=ld("gPin");return!!x&&slow(String(p),x.s)===x.h}
function hasPin(){return!!ld("gPin")}
function bioId(){return ld("gBio")}
function bioAvail(cb){try{if(!window.PublicKeyCredential||!PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable)return cb(false);PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable().then(cb,function(){cb(false)})}catch(e){cb(false)}}
function b64(buf){return btoa(String.fromCharCode.apply(null,new Uint8Array(buf)))}
function unb64(s){return Uint8Array.from(atob(s),function(c){return c.charCodeAt(0)})}
function bioRegister(done){try{navigator.credentials.create({publicKey:{challenge:crypto.getRandomValues(new Uint8Array(32)),rp:{name:"의료분쟁 대응 및 교육앱"},user:{id:crypto.getRandomValues(new Uint8Array(16)),name:"앱 사용자",displayName:"앱 사용자"},pubKeyCredParams:[{type:"public-key",alg:-7},{type:"public-key",alg:-257}],authenticatorSelection:{authenticatorAttachment:"platform",userVerification:"required"},timeout:60000}}).then(function(c){sv("gBio",b64(c.rawId));done(true)},function(){done(false)})}catch(e){done(false)}}
function bioUnlock(done){var id=bioId();if(!id)return done(false);try{navigator.credentials.get({publicKey:{challenge:crypto.getRandomValues(new Uint8Array(32)),allowCredentials:[{type:"public-key",id:unb64(id)}],userVerification:"required",timeout:60000}}).then(function(){done(true)},function(){done(false)})}catch(e){done(false)}}
function lock(){if(noLock()){if(legalOK())setLegal(false);return}locked=true;de.classList.add("glock");if(legalOK())setLegal(false);showLock()}
function unlock(){chg=false;locked=false;lastAct=Date.now();de.classList.remove("glock");close(lockEl);lockEl=null;buf="";pinFail={n:0,t:0};sv("gPinFail",pinFail)}
var lkMode="pat";function curMode(){return(stage==="in"||stage==="chk"||stage==="off")?((ld("gPin")||{}).t||"pin"):lkMode}
function showLock(){
 if(lockEl)close(lockEl);stage=hasPin()?"in":"new1";buf="";first="";
 lockEl=document.createElement("div");lockEl.className="g-lock";document.body.appendChild(lockEl);drawLock();
 if(stage==="in"&&bioId())setTimeout(function(){bioUnlock(function(ok){if(ok)unlock()})},300);
}
var MN={pat:"패턴",pin:"PIN",pw:"비밀번호"};
function drawLock(msg){
 if(!lockEl)return;var m=curMode(),pw=m==="pw",pat=m==="pat",nm=MN[m];
 var tt={in:nm+(pat?"을 그리세요":"를 입력하세요"),chk:"지금 쓰는 "+nm+(pat?"을 그리세요":"를 입력하세요"),off:"잠금을 끄려면 지금 쓰는 "+nm+(pat?"을 그리세요":"를 입력하세요"),
  new1:pat?"이 기기에서 쓸 패턴을 그리세요 (점 4개 이상 이어서)":pw?"이 기기에서 쓸 비밀번호를 만드세요 (4~32자, 글자·숫자·기호)":"이 기기에서 쓸 PIN을 만드세요 (숫자 4~8자리)",
  new2:nm+(pat?"을 한 번 더 그리세요":"를 한 번 더 입력하세요")}[stage];
 var body;
 if(pat)body='<div class="g-pat" id="gPat" role="application" aria-label="패턴 입력"><svg class="g-patl" viewBox="0 0 300 300" aria-hidden="true"><polyline points="" /><line x1="0" y1="0" x2="0" y2="0" style="display:none"/></svg>'+[0,1,2,3,4,5,6,7,8].map(function(n){return'<i data-p="'+n+'" style="left:'+(50+100*(n%3))/3+'%;top:'+(50+100*Math.floor(n/3))/3+'%"></i>'}).join("")+'</div><p class="g-err">'+esc(msg||"")+'</p>';
 else if(pw)body='<div class="g-pwrow"><input type="password" id="gPwIn" data-af maxlength="32" autocomplete="off" autocapitalize="off" spellcheck="false" aria-label="비밀번호"><button type="button" class="g-btn" data-k="ok">확인</button></div><p class="g-err">'+esc(msg||"")+'</p>';
 else body='<div class="g-dots">'+(function(){var s="";for(var i=0;i<Math.max(4,buf.length);i++)s+='<i class="'+(i<buf.length?"on":"")+'"></i>';return s})()+'</div><p class="g-err">'+esc(msg||"")+'</p>'+
  '<div class="g-pad">'+[1,2,3,4,5,6,7,8,9].map(function(n){return'<button type="button" data-k="'+n+'">'+n+'</button>'}).join("")+'<button type="button" data-k="del" aria-label="지우기">⌫</button><button type="button" data-k="0">0</button><button type="button" data-k="ok">확인</button></div>';
 lockEl.innerHTML='<div class="g-lbox"><b class="g-ttl">의료분쟁 대응 및 교육앱</b>'+(stage==="new1"?'<div class="g-mode g-mode3" role="group" aria-label="잠금 방식">'+["pat","pin","pw"].map(function(k){return'<button type="button" data-k="m:'+k+'" aria-pressed="'+(m===k)+'">'+(k==="pin"?"숫자 PIN":MN[k])+'</button>'}).join("")+'</div>':'')+'<p class="g-sub">'+tt+'</p>'+body+
  (stage==="in"&&bioId()?'<button type="button" class="g-btn ghost g-biob" data-k="bio">지문·얼굴로 열기</button>':'')+
  (stage==="in"?'<button type="button" class="g-link" data-k="forgot">'+nm+(pat?"을":"를")+' 잊으셨나요?</button>':stage==="chk"||stage==="off"||(stage!=="in"&&chg)?'<button type="button" class="g-link" data-k="cancel">취소</button>':'<p class="g-note">잠금은 이 기기에만 저장됩니다. 만든 뒤 지문·얼굴로 열기도 켤 수 있습니다. 앱을 열 때와 10분 동안 쓰지 않으면 잠깁니다.</p>')+'</div>';
 if(pw)setTimeout(function(){var x=lockEl&&lockEl.querySelector("#gPwIn");if(x)x.focus()},60);
 if(pat)patBind();
}
var chg=false;
function patBind(){var box=lockEl.querySelector("#gPat");if(!box)return;var pl=box.querySelector("polyline"),ln=box.querySelector("line"),dots=box.querySelectorAll("i"),seq=[],on=false;
 function ctr(n){return[50+100*(n%3),50+100*Math.floor(n/3)]}
 function pt(e){var r=box.getBoundingClientRect();return[(e.clientX-r.left)/r.width*300,(e.clientY-r.top)/r.height*300]}
 function add(n){if(seq.indexOf(n)>=0)return;var l=seq[seq.length-1];if(l!=null){var a=ctr(l),b=ctr(n),mid=-1;var mx=(a[0]+b[0])/2,my=(a[1]+b[1])/2;for(var k=0;k<9;k++){var c=ctr(k);if(c[0]===mx&&c[1]===my)mid=k}if(mid>=0&&seq.indexOf(mid)<0){seq.push(mid);dots[mid].classList.add("on")}}seq.push(n);dots[n].classList.add("on");try{navigator.vibrate&&navigator.vibrate(12)}catch(x){}draw()}
 function draw(p){pl.setAttribute("points",seq.map(function(n){return ctr(n).join(",")}).join(" "));if(p&&seq.length){var c=ctr(seq[seq.length-1]);ln.setAttribute("x1",c[0]);ln.setAttribute("y1",c[1]);ln.setAttribute("x2",p[0]);ln.setAttribute("y2",p[1]);ln.style.display=""}else ln.style.display="none"}
 function hit(p){for(var k=0;k<9;k++){var c=ctr(k);if(Math.hypot(p[0]-c[0],p[1]-c[1])<34)return k}return -1}
 box.addEventListener("pointerdown",function(e){e.preventDefault();on=true;seq=[];box.classList.remove("bad","ok");Array.prototype.forEach.call(dots,function(d){d.classList.remove("on")});try{box.setPointerCapture(e.pointerId)}catch(x){}var er=lockEl.querySelector(".g-err");if(er)er.textContent="";var p=pt(e),h=hit(p);if(h>=0)add(h);draw(p)});
 box.addEventListener("pointermove",function(e){if(!on)return;e.preventDefault();var p=pt(e),h=hit(p);if(h>=0)add(h);draw(p)});
 function end(){if(!on)return;on=false;draw();if(!seq.length)return;if(seq.length<4){box.classList.add("bad");var er=lockEl.querySelector(".g-err");if(er)er.textContent="점 4개 이상을 이어 주세요.";setTimeout(function(){if(box.isConnected){seq=[];draw();box.classList.remove("bad");Array.prototype.forEach.call(dots,function(d){d.classList.remove("on")})}},700);return}buf=seq.join("");pinKey("ok")}
 box.addEventListener("pointerup",end);box.addEventListener("pointercancel",end)}
function startChange(){chg=true;locked=true;de.classList.add("glock");if(lockEl)close(lockEl);stage="chk";buf="";first="";lockEl=document.createElement("div");lockEl.className="g-lock";document.body.appendChild(lockEl);drawLock()}
function startOff(){chg=true;locked=true;de.classList.add("glock");if(lockEl)close(lockEl);stage="off";buf="";first="";lockEl=document.createElement("div");lockEl.className="g-lock";document.body.appendChild(lockEl);drawLock()}
function dots(){var g=lockEl&&lockEl.querySelector(".g-dots");if(!g)return drawLock();var h="";for(var i=0;i<Math.max(4,buf.length);i++)h+='<i class="'+(i<buf.length?"on":"")+'"></i>';g.innerHTML=h;var er=lockEl.querySelector(".g-err");if(er)er.textContent=""}
function pinKey(k){
 if(k==="del"){buf=buf.slice(0,-1);dots();return}
 if(k==="bio"){bioUnlock(function(ok){if(ok)unlock();else drawLock("지문 확인이 안 됐습니다. PIN을 입력하세요.")});return}
 if(k==="forgot"){forgot();return}
 if(k==="cancel"){chg=false;unlock();return}
 if(k.slice(0,2)==="m:"){lkMode=k.slice(2);buf="";drawLock();return}
 var pwm=curMode()==="pw",patm=curMode()==="pat";if(patm&&k!=="ok")return;if(pwm&&k==="ok"){var xi=lockEl&&lockEl.querySelector("#gPwIn");buf=xi?xi.value:""}
 if(pwm&&k!=="ok")return;
 if(k!=="ok"){if(buf.length<8){buf+=k;dots()}if(stage==="in"&&buf.length>=4&&ld("gPin")&&buf.length===ld("gPin").len)setTimeout(function(){pinKey("ok")},80);return}
 if(buf.length<4){drawLock(patm?"점 4개 이상을 이어 주세요.":pwm?"4자 이상 입력하세요.":"4자리 이상 입력하세요.");return}
 if(stage==="new1"){first=buf;buf="";stage="new2";drawLock();return}
 if(stage==="new2"){if(buf!==first){stage="new1";buf="";drawLock(patm?"두 번 그린 패턴이 다릅니다. 처음부터 다시 그리세요.":"두 번 입력한 내용이 다릅니다. 처음부터 다시 만드세요.");return}
  var salt=rnd();sv("gPin",{s:salt,h:slow(buf,salt),len:buf.length,t:patm?"pat":pwm?"pw":"pin"});rm("gNoLock");var wasChg=chg;chg=false;unlock();if(wasChg){toast("잠금을 바꿨습니다.");return}bioAvail(function(av){if(av&&!bioId())offerBio()});return}
 var w=pinFail.t-Date.now();if(w>0){buf="";drawLock(Math.ceil(w/1000)+"초 뒤에 다시 시도하세요.");return}
 var p=ld("gPin");if(slow(buf,p.s)===p.h){if(stage==="chk"){stage="new1";lkMode=p.t||"pin";buf="";drawLock();return}if(stage==="off"){sv("gNoLock",true);rm("gBio");chg=false;unlock();toast("잠금을 껐습니다.");return}unlock();return}
 pinFail.n++;if(pinFail.n>=5){pinFail.t=Date.now()+30000*Math.pow(2,Math.min(4,(pinFail.r||0)));pinFail.r=(pinFail.r||0)+1;pinFail.n=0}sv("gPinFail",pinFail);buf="";drawLock(pinFail.t>Date.now()?"5번 틀렸습니다. 잠시 뒤 다시 시도하세요.":patm?"패턴이 맞지 않습니다.":(pwm?"비밀번호":"PIN")+"가 맞지 않습니다.");
}
function offerBio(){var d=dlg('<h2>지문·얼굴로 열기</h2><p>이 기기의 지문이나 얼굴 인식으로 잠금을 풀 수 있게 등록할까요? PIN은 그대로 쓸 수 있습니다.</p><p class="g-err"></p><div class="g-btns"><button type="button" class="g-btn" data-g="ok">등록</button><button type="button" class="g-btn ghost" data-g="no">나중에</button></div>');
 d.addEventListener("click",function(e){var b=e.target.closest("[data-g]");if(!b)return;if(b.dataset.g==="no")return close(d);bioRegister(function(ok){if(ok)close(d);else d.querySelector(".g-err").textContent="이 환경에서는 지문 등록이 되지 않습니다. PIN으로 쓰세요."})})}
function forgot(){var d=dlg('<h2>PIN을 잊으셨나요?</h2><p>법무코드를 넣으면 저장 자료를 그대로 두고 새 PIN을 만들 수 있습니다. 법무코드가 없으면 이 기기의 앱 저장 자료(사건·체크 기록·설정)를 모두 지우고 새로 시작합니다.</p><div class="g-btns"><button type="button" class="g-btn" data-g="code">법무코드로 재설정</button><button type="button" class="g-btn danger" data-g="wipe">자료 지우고 재설정</button><button type="button" class="g-btn ghost" data-g="no">취소</button></div>');
 d.addEventListener("click",function(e){var b=e.target.closest("[data-g]");if(!b)return;var g=b.dataset.g;
  if(g==="no")return close(d);
  if(g==="code"){close(d);askLegal("새 PIN을 만들려면 법무코드를 입력하세요.",function(){rm("gPin");rm("gBio");setLegal(false);showLock()});return}
  if(g==="wipe"){if(!b.dataset.ok){b.dataset.ok="1";b.textContent="한 번 더 누르면 모두 지웁니다";return}try{localStorage.clear()}catch(x){}close(d);showLock()}})}
/* 이벤트 */
var pdT=0;document.addEventListener("pointerdown",function(e){var b=e.target.closest&&e.target.closest(".g-lock .g-pad [data-k]");if(!b||e.button>0)return;e.preventDefault();pdT=Date.now();b.classList.add("hit");setTimeout(function(){b.classList.remove("hit")},120);pinKey(b.dataset.k)},true);
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".g-lock [data-k]");if(!b)return;e.preventDefault();if(b.closest(".g-pad")&&Date.now()-pdT<800)return;pinKey(b.dataset.k)},true);
document.addEventListener("keydown",function(e){if(!locked||!lockEl||document.querySelector(".g-dlg"))return;if(curMode()==="pat")return;if(curMode()==="pw"){if(e.key==="Enter"){e.preventDefault();pinKey("ok")}return}if(/^\d$/.test(e.key))pinKey(e.key);else if(e.key==="Backspace")pinKey("del");else if(e.key==="Enter")pinKey("ok")},true);
["pointerdown","keydown","touchstart","wheel","scroll"].forEach(function(t){window.addEventListener(t,function(){if(!locked)lastAct=Date.now()},{passive:true,capture:true})});
setInterval(function(){if(!locked&&!noLock()&&Date.now()-lastAct>idleMs())lock()},15000);
document.addEventListener("visibilitychange",function(){if(!document.hidden&&!locked&&!noLock()&&Date.now()-lastAct>idleMs())lock()});

/* ---------- 사건번호 가림 ---------- */
var CN=/((?:19|20)?\d{2})(다|도|가합|가단|가소|나|노|고단|고합|고정|고약|구합|구단|누|두|헌마|헌바|헌사|헌가|므|르|스|카기|카합|카단|의조|머|타기|재다|재도|모)(\d{2,7})(?!\d)/g;
var masked=[],SKIP={SCRIPT:1,STYLE:1,TEXTAREA:1,INPUT:1,NOSCRIPT:1};
function maskNode(n){var t=n.nodeValue;if(!t||!/\d/.test(t))return;CN.lastIndex=0;if(!CN.test(t))return;var p=n.parentNode;if(!p||SKIP[p.nodeName]||p.closest("#codeOut,.g-lock,.g-dlg,#v-ck"))return;
 CN.lastIndex=0;var nv=t.replace(CN,function(a,y,k,num,off,str){if(off>0&&/\d/.test(str[off-1]))return a;return y+k+num.replace(/\d/g,"*")});if(nv!==t){masked.push([n,t]);n.nodeValue=nv}}
function walk(root){if(legalOK())return;if(root.nodeType===3)return maskNode(root);if(root.nodeType!==1||SKIP[root.nodeName])return;var w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,null,false),n,L=[];while(n=w.nextNode())L.push(n);L.forEach(maskNode)}
function remask(){if(legalOK()){masked.forEach(function(m){if(m[0].isConnected)m[0].nodeValue=m[1]});masked=[]}else walk(document.body)}
var mo=new MutationObserver(function(R){if(legalOK())return;mo.disconnect();R.forEach(function(r){if(r.type==="characterData")maskNode(r.target);else r.addedNodes.forEach(walk)});masked=masked.filter(function(m){return m[0].isConnected});observe()});
function observe(){mo.observe(document.body,{childList:true,subtree:true,characterData:true})}

/* ---------- 판례 일괄 복사·저장 막기 ---------- */
var PSEL="#v-pdb,#v-cases,#caseList,#supBox,.cases,.dbref,.simbox,.pdbc,.scard,.case";
function inP(el){return el&&el.closest&&el.closest(PSEL)}
["copy","cut"].forEach(function(t){document.addEventListener(t,function(e){var s=window.getSelection&&window.getSelection();var a=s&&s.anchorNode&&(s.anchorNode.nodeType===1?s.anchorNode:s.anchorNode.parentNode);var f=s&&s.focusNode&&(s.focusNode.nodeType===1?s.focusNode:s.focusNode.parentNode);if(inP(a)||inP(f)){e.preventDefault();toast("판례 내용은 복사할 수 없습니다.")}},true)});
document.addEventListener("contextmenu",function(e){if(inP(e.target)){e.preventDefault()}},true);
document.addEventListener("selectstart",function(e){if(inP(e.target)&&!/INPUT|TEXTAREA/.test(e.target.nodeName))e.preventDefault()},true);
document.addEventListener("keydown",function(e){if(!(e.ctrlKey||e.metaKey))return;var k=(e.key||"").toLowerCase();var pv=document.querySelector("#v-pdb:not([hidden]),#v-cases:not([hidden])");
 if(pv&&(k==="s"||k==="p"||(k==="a"&&!/INPUT|TEXTAREA/.test((e.target||{}).nodeName)))){e.preventDefault();toast("판례 화면은 저장·인쇄·전체 선택을 할 수 없습니다.")}},true);
/* 한 화면 최대 건수 */
var MAXV=50;setInterval(function(){var L=document.querySelectorAll("#v-pdb .pdbc");if(L.length>MAXV){for(var i=MAXV;i<L.length;i++)L[i].hidden=true;var mb=document.querySelector("#v-pdb .fmore.flist,#v-pdb [data-pdbmore]");var nt=document.getElementById("gMax");if(!nt){nt=document.createElement("p");nt.id="gMax";nt.className="g-max";nt.textContent="한 번에 "+MAXV+"건까지 볼 수 있습니다. 검색어나 조건을 좁혀 주세요.";L[MAXV-1].insertAdjacentElement("afterend",nt)}}},800);
var tT=0;function toast(m){var t=document.getElementById("gToast");if(!t){t=document.createElement("div");t.id="gToast";t.className="g-toast";document.body.appendChild(t)}t.textContent=m;t.hidden=false;clearTimeout(tT);tT=setTimeout(function(){t.hidden=true},2500)}

/* ---------- 합의서 화면 법무코드 ---------- */
function guardSettle(){var v=document.getElementById("v-settle");if(!v)return;
 new MutationObserver(function(){if(!v.hidden&&!legalOK()){v.hidden=true;askLegal("합의서 작성은 법무 담당만 볼 수 있습니다.",function(){v.hidden=false})}}).observe(v,{attributes:true,attributeFilter:["hidden"]});
 if(!v.hidden&&!legalOK()){v.hidden=true}}
legalCbs.push(function(on){var v=document.getElementById("v-settle");if(!on&&v&&!v.hidden){v.hidden=true;location.hash="#diag"}});

/* ---------- 머리말 버튼 ---------- */
function manual(){var S=[
 ["처음 시작","앱을 처음 열면 숫자 4~8자리 PIN을 만듭니다. 그다음부터는 앱을 열 때와 정해 둔 시간 동안 쓰지 않으면 PIN 화면이 뜹니다. 지문을 쓰는 휴대폰은 설정에서 ‘지문·얼굴로 열기’를 켜세요.","설정 → 사용자 등록에서 이름과 부서를 넣으면 보고서·경위서에 쓰입니다."],
 ["유형별 체크리스트","위쪽 ‘유형별 체크리스트’ 탭 → 큰 상황 버튼(환자안전사고, 폭언·폭행 등)을 누르면 해당 유형만 보입니다. 유형을 고르면 ① 즉시 현장 조치 ② 응대 멘트·금기어 ③ 간호기록 필수 기재 ④ 원내 보고·인계 순서로 나옵니다.","항목을 체크하면 시각이 찍히고 사건으로 저장됩니다. 찍힌 시각을 누르면 실제 시각으로 고칠 수 있습니다. 반짝이는 ‘지금 할 일’부터 하면 됩니다."],
 ["기록 초안·인계","③ 카드의 ‘간호기록 표준 문장’을 복사해 NU에 붙이고 ___만 고칩니다. ‘NU에서 가져오기’에 활력징후를 붙여 넣으면 숫자가 저절로 채워집니다. ‘초안 만들기’는 체크한 시각 순서로 기록 초안을 만듭니다.","④ 카드 끝의 ‘마무리 판별’로 PI팀 보고·법무 통보·CCTV 보존 대상인지 확인하고, ‘인계 요약 만들기’로 다음 근무자에게 넘길 3줄을 만듭니다."],
 ["응대 멘트·외국어","② 카드에서 권장 멘트와 하면 안 되는 말이 나옵니다. 한국어·English·中文을 골라 보여 주고, 🔊 버튼으로 읽어 줄 수 있습니다.",""],
 ["말로 조작","맨 위 마이크 버튼을 누르고 화면의 버튼 이름을 말하세요. 예: “낙상”, “담당의 보고 완료”, “14시 20분 활력징후 측정 완료”, “초안 만들기”, “초안 읽어줘”.","‘계속 듣기’를 켜면 잇달아 말할 수 있고, “그만”이라고 하면 멈춥니다. 글 칸을 누른 뒤 마이크를 누르면 받아쓰기가 됩니다."],
 ["교육·인증 연습","체크리스트 화면의 ‘교육·인증 연습’ → 사례 훈련(90초 안에 즉시 조치와 멘트 고르기), 인증 모의 추적조사(조사항목별로 말할 수 있는지 점검), 교육 이력.",""],
 ["찾기·편의 기능","음성 막대의 🔍 버튼(또는 “검색 낙상”이라고 말하기)으로 체크리스트·멘트·대응 안내·법률 노트·연락처를 한 번에 찾습니다. 체크리스트 첫 화면에는 ‘이어서 하기’(진행 중 사건)와 ‘자주 쓰는 유형’(☆ 즐겨찾기·최근)이 먼저 나옵니다.","‘큰 버튼 모드’는 한 화면에 한 단계씩 크게 보여 주고, 단계를 다 체크하면 다음 단계로 넘어갑니다. 체크를 잘못 풀었으면 아래에 뜨는 ‘되돌리기’를 누르세요. 보고 기한·교대 30분 전에는 위쪽에 빨간 알림 띠가 뜹니다(앱을 열어 둔 동안)."],
 ["인증 기준","항목 옆 보라색 ‘인증 1.4 ME4’ 배지를 누르면 급성기병원 인증 조사항목이 펼쳐집니다. 유형마다 ‘관련 인증 기준’ 상자에서 전체 조사항목을 볼 수 있습니다.",""],
 ["다른 병원에서 쓰기","설정 → 앱 → '병원·연락처 설정'에서 병원 이름, 분쟁·법무 담당, 민원 백업, 야간 담당, 보안, 환자안전 부서의 이름과 내선, 평일 주간 시간, 병동 목록을 바꿀 수 있습니다(법무 코드 필요). 바꾼 값은 화면 전체의 글자와 전화 연결에 적용됩니다.","'설정 글 복사'로 다른 기기에 같은 설정을 옮길 수 있습니다."],
 ["설정·보안","설정에서 사용자 등록, PIN 켜기·바꾸기, 지문, 자동 잠금 시간, 밝기 모드(야간 자동 어둡게), 글자 크기, 홈 화면 설치를 바꿀 수 있습니다.","법무용 체크리스트·합의서·판례 사건번호 전체 보기는 법무코드가 필요합니다. 환자 이름·등록번호는 넣지 마세요."]];
 var d=dlg('<h2>사용 설명서</h2>'+S.map(function(x,i){return'<details class="g-man"'+(i===0?" open":"")+'><summary>'+(i+1)+'. '+esc(x[0])+'</summary><p>'+esc(x[1])+'</p>'+(x[2]?'<p>'+esc(x[2])+'</p>':'')+'</details>'}).join("")+'<p class="g-note">개발 노상엽 (ace@cmcnu.or.kr) · 판례 제공 정석관</p><div class="g-btns"><button type="button" class="g-btn ghost" data-s="close">닫기</button></div>');
 d.addEventListener("click",function(e){var b=e.target.closest("[data-s=close]");if(b)close(d)})}
function uname(){var e=document.getElementById("uName");var t=e?e.textContent.trim():"";return t&&t!=="미등록"?t:""}
function openSettings(view,msg){
 var old=document.getElementById("gSet");if(old)close(old);
 var pinOn=!noLock(),bio=!!bioId(),h;
 if(view==="pinchg"||view==="pinoff"){
  h='<h2>'+(view==="pinchg"?"잠금 방식·비밀번호 바꾸기":"잠금 끄기")+'</h2>'+
   '<label class="g-f"><span>지금 쓰는 '+((ld("gPin")||{}).t==="pw"?"비밀번호":"PIN")+'</span><input type="password"'+((ld("gPin")||{}).t==="pw"?'':' inputmode="numeric"')+' id="gPinOld" data-af maxlength="32" autocomplete="off"></label>'+
   (view==="pinchg"?'<label class="g-f"><span>새 잠금 방식</span><select id="gPinMode"><option value="pin"'+((ld("gPin")||{}).t==="pw"?"":" selected")+'>숫자 PIN (4~8자리)</option><option value="pw"'+((ld("gPin")||{}).t==="pw"?" selected":"")+'>비밀번호 (4~32자, 글자·숫자·기호)</option></select></label><label class="g-f"><span>새 PIN·비밀번호</span><input type="password" id="gPinNew" data-af maxlength="32" autocomplete="new-password"></label><label class="g-f"><span>한 번 더</span><input type="password" id="gPinNew2" data-af maxlength="32" autocomplete="new-password"></label>':'<p>PIN 잠금을 끄면 앱을 열 때와 쓰지 않을 때 잠기지 않습니다. 지문 잠금도 함께 꺼집니다. 병동 공용 기기에서는 끄지 마세요.</p>')+
   '<p class="g-err" id="gSetErr">'+esc(msg||"")+'</p><div class="g-btns"><button type="button" class="g-btn'+(view==="pinoff"?" danger":"")+'" data-s="'+(view==="pinchg"?"pinsave":"pinoffok")+'">'+(view==="pinchg"?"바꾸기":"잠금 끄기")+'</button><button type="button" class="g-btn ghost" data-s="back">뒤로</button></div>';
 }else{
  h='<h2>설정</h2><div class="g-sec"><b>사용자</b><div class="g-row"><span>'+(uname()?esc(uname()):"등록된 사용자가 없습니다")+'</span><button type="button" class="g-sbtn" data-s="user">'+(uname()?"사용자 변경":"사용자 등록")+'</button></div></div>'+
   '<div class="g-sec"><b>잠금</b>'+
   '<div class="g-row"><span>잠금 (패턴·PIN·비밀번호)</span><button type="button" class="g-tg" role="switch" aria-checked="'+pinOn+'" data-s="pintg">'+(pinOn?"사용":"끔")+'</button></div>'+
   (pinOn?'<div class="g-row"><span>잠금 방식 바꾸기<br><small class="g-sub">지금: '+({pat:"패턴",pw:"비밀번호"}[(ld("gPin")||{}).t]||"숫자 PIN")+'</small></span><button type="button" class="g-sbtn" data-s="pinchg">바꾸기</button></div>'+
   '<div class="g-row"><span>지문·얼굴로 열기</span><button type="button" class="g-tg" role="switch" aria-checked="'+bio+'" data-s="biotg">'+(bio?"사용":"끔")+'</button></div>'+
   '<div class="g-row"><span>자동 잠금</span><select id="gIdleSel" aria-label="자동 잠금 시간">'+[3,5,10,30].map(function(m){return'<option value="'+m+'"'+(idleMs()===m*60000?" selected":"")+'>'+m+'분 동안 안 쓰면</option>'}).join("")+'</select></div>'+
   '<div class="g-row"><span>지금 잠그기</span><button type="button" class="g-sbtn" data-s="lock">잠그기</button></div>':'<p class="g-note">PIN 잠금을 켜면 PIN을 새로 만들게 됩니다.</p>')+'</div>'+
   '<div class="g-sec"><b>화면</b><div class="g-row"><span>밝기 모드</span><select id="gThemeSel" aria-label="밝기 모드">'+[["night","야간(19~7시)만 어둡게"],["system","기기 설정 따르기"],["light","항상 밝게"],["dark","항상 어둡게"]].map(function(o){return'<option value="'+o[0]+'"'+(theme()===o[0]?" selected":"")+'>'+o[1]+'</option>'}).join("")+'</select></div><div class="g-row"><span>글자 크기</span><select id="gFontSel" aria-label="글자 크기">'+[[100,"보통"],[115,"크게"],[130,"아주 크게"]].map(function(o){return'<option value="'+o[0]+'"'+(fsz()===o[0]?" selected":"")+'>'+o[1]+'</option>'}).join("")+'</select></div></div>'+
   '<div class="g-sec"><b>앱</b><div class="g-row"><span>'+(standalone()?"설치된 앱으로 쓰는 중":"홈 화면에 설치")+'</span><button type="button" class="g-sbtn" data-s="install"'+(standalone()?" disabled":"")+'>설치</button></div>'+(window.NO_PDB?'':'<div class="g-row"><span>이용 기간<br><small class="g-sub">'+esc(licTxt())+'</small></span><button type="button" class="g-sbtn" data-s="lic">코드 바꾸기</button></div>')+'<div class="g-row"><span>병원·연락처 설정<br><small class="g-sub">'+esc((window.CKHosp?window.CKHosp.get().name:"")||"")+' · 다른 병원에서 쓸 때</small></span><button type="button" class="g-sbtn" data-s="hosp">설정</button></div><div class="g-row"><span>다른 휴대폰에서 열기</span><button type="button" class="g-sbtn" data-s="qr">QR 보기</button></div><div class="g-row"><span>사용 설명서</span><button type="button" class="g-sbtn" data-s="manual">보기</button></div></div>'+
   '<div class="g-sec"><b>법무 권한</b><div class="g-row"><span>'+(legalOK()?"사용 중 (사건번호 전체 표시)":"꺼짐 (사건번호 뒷자리 가림)")+'</span><button type="button" class="g-sbtn" data-s="legal">'+(legalOK()?"끝내기":"법무코드 입력")+'</button></div></div>'+
   '<p class="g-err" id="gSetErr">'+esc(msg||"")+'</p><div class="g-btns"><button type="button" class="g-btn ghost" data-s="close">닫기</button></div>';
 }
 var d=dlg(h);d.id="gSet";var er=d.querySelector("#gSetErr");
 var tsel=d.querySelector("#gThemeSel");if(tsel)tsel.addEventListener("change",function(){sv("gTheme",tsel.value);applyTheme();toast("밝기 모드를 바꿨습니다.")});
 var pm=d.querySelector("#gPinMode");function pmSet(){var num=pm.value==="pin";["#gPinNew","#gPinNew2"].forEach(function(q){var x=d.querySelector(q);if(!x)return;if(num){x.setAttribute("inputmode","numeric");x.setAttribute("pattern","[0-9]*");x.maxLength=8}else{x.removeAttribute("inputmode");x.removeAttribute("pattern");x.maxLength=32}x.value=""})}if(pm){pm.addEventListener("change",pmSet);pmSet()}
 var fsel=d.querySelector("#gFontSel");if(fsel)fsel.addEventListener("change",function(){sv("gFont",+fsel.value);applyFont();toast("글자 크기를 바꿨습니다.")});
 var isel=d.querySelector("#gIdleSel");if(isel)isel.addEventListener("change",function(){sv("gIdle",+isel.value);lastAct=Date.now();toast(isel.value+"분 동안 쓰지 않으면 잠깁니다.")});
 d.addEventListener("keydown",function(e){if(e.key==="Enter"){var b=d.querySelector("[data-s=pinsave],[data-s=pinoffok]");if(b)b.click()}});
 d.addEventListener("click",function(e){var b=e.target.closest("[data-s]");if(!b)return;var a=b.dataset.s;
  if(a==="close")return close(d);
  if(a==="back")return openSettings();
  if(a==="user"){close(d);var u=document.getElementById("uEdit");if(u)u.click();else toast("이 화면에서는 사용자 등록을 열 수 없습니다.");return}
  if(a==="lock"){close(d);lock();return}
  if(a==="manual"){close(d);manual();return}
  if(a==="hosp"){close(d);if(window.CKHosp)window.CKHosp.open();return}
  if(a==="qr"){close(d);var qd=dlg('<h2>QR코드로 앱 열기</h2><p>휴대폰 카메라로 찍으면 웹앱이 열립니다. 이용 코드가 있어야 쓸 수 있습니다.</p><img class="g-qr" alt="웹앱 주소 QR코드" src="data:image/png;base64,'+QRB64+'"><p class="g-url">'+APPURL+'</p><div class="g-btns"><button type="button" class="g-btn" data-q="copy">주소 복사</button><button type="button" class="g-btn ghost" data-q="close">닫기</button></div>');
   qd.addEventListener("click",function(e){var b=e.target.closest("[data-q]");if(!b)return;if(b.dataset.q==="close")return close(qd);try{navigator.clipboard.writeText(APPURL).then(function(){toast("주소를 복사했습니다.")},function(){toast("복사하지 못했습니다. 주소를 길게 눌러 복사하세요.")})}catch(x){toast("주소를 길게 눌러 복사하세요.")}});return}
  if(a==="lic"){close(d);licGate(function(){},true);return}
  if(a==="install"){if(instEvt){instEvt.prompt();instEvt.userChoice.then(function(r){if(r&&r.outcome==="accepted")toast("홈 화면에 설치했습니다.")});instEvt=null;return}
   er.textContent=/iphone|ipad/i.test(navigator.userAgent)?"사파리 아래쪽 공유 버튼 → ‘홈 화면에 추가’를 누르세요.":"브라우저 메뉴(⋮) → ‘홈 화면에 추가’ 또는 ‘앱 설치’를 누르세요. Claude 미리보기 창에서는 설치할 수 없습니다.";return}
  if(a==="legal"){close(d);if(legalOK()){setLegal(false);toast("법무 권한을 끝냈습니다.")}else askLegal("법무코드를 입력하세요.",function(){toast("법무 권한을 켰습니다.")});return}
  if(a==="pintg"){if(noLock()){rm("gNoLock");rm("gPin");rm("gBio");close(d);lock();toast("새 잠금을 만들어 주세요.")}else{close(d);startOff()}return}
  if(a==="pinchg"){close(d);startChange();return}
  if(a==="biotg"){if(bioId()){rm("gBio");openSettings(null,"");toast("지문·얼굴 잠금 해제를 껐습니다.")}else bioAvail(function(av){if(!av){er.textContent="이 기기·화면에서는 지문을 쓸 수 없습니다. 휴대폰 브라우저에서 열면 쓸 수 있습니다.";return}bioRegister(function(ok){if(ok){openSettings();toast("지문·얼굴로 열 수 있게 등록했습니다.")}else er.textContent="등록하지 못했습니다. 다시 시도하세요."})});return}
  var po=d.querySelector("#gPinOld");
  if(a==="pinoffok"){var wt=pinFail.t-Date.now();if(wt>0){er.textContent=Math.ceil(wt/1000)+"초 뒤에 다시 시도하세요.";return}
   if(!verifyPin(po.value)){pinFail.n++;if(pinFail.n>=5){pinFail.t=Date.now()+30000;pinFail.n=0}sv("gPinFail",pinFail);er.textContent="지금 쓰는 PIN이 맞지 않습니다.";po.value="";return}
   sv("gNoLock",true);rm("gBio");openSettings();toast("PIN 잠금을 껐습니다.");return}
  if(a==="pinsave"){var n1=d.querySelector("#gPinNew").value,n2=d.querySelector("#gPinNew2").value;
   if(!verifyPin(po.value)){er.textContent="지금 쓰는 PIN이 맞지 않습니다.";po.value="";return}
   var nm=d.querySelector("#gPinMode").value;if(nm==="pin"&&!/^\d{4,8}$/.test(n1)){er.textContent="숫자 PIN은 숫자 4~8자리로 넣어 주세요.";return}if(nm==="pw"&&(n1.length<4||n1.length>32)){er.textContent="비밀번호는 4~32자로 넣어 주세요.";return}
   if(n1!==n2){er.textContent="새 PIN 두 번이 서로 다릅니다.";return}
   if(n1===po.value){er.textContent="지금과 다른 PIN·비밀번호로 정해 주세요.";return}
   var salt=rnd();sv("gPin",{s:salt,h:slow(n1,salt),len:n1.length,t:d.querySelector("#gPinMode").value});openSettings();toast("PIN을 바꿨습니다.");return}
 });
 var f=d.querySelector("input");if(f)setTimeout(function(){f.focus()},50);
}
function header(){var tl=document.querySelector("header.top .topline");if(!tl||document.getElementById("gMenu"))return;
 var b=document.createElement("button");b.type="button";b.id="gMenu";b.className="g-hbtn";b.textContent="설정";tl.insertBefore(b,tl.querySelector("#urgBtn")||tl.firstChild.nextSibling);
 b.addEventListener("click",function(){openSettings()});
 var hw=document.querySelector("header.top .wrap");if(hw&&!document.getElementById("gLegalBtn")){var lb=document.createElement("button");lb.type="button";lb.id="gLegalBtn";lb.className="g-lbtn";hw.appendChild(lb);
  var upd=function(){var on=legalOK();lb.textContent=on?"법무 담당 · 끝내기":"🔒 법무 코드";lb.setAttribute("aria-pressed",String(on));document.documentElement.classList.toggle("g-legal",on)};upd();legalCbs.push(upd);
  lb.addEventListener("click",function(){if(legalOK()){setLegal(false);toast("법무 담당 화면을 닫았습니다.")}else askLegal("법무 코드를 넣으면 법무 담당만 쓰는 메뉴(법무 담당용 체크리스트, 합의서 작성, 판례 사건번호 전체 등)가 보입니다.",function(){toast("법무 담당 메뉴를 열었습니다.")})})}}
window.CKG={manual:manual,openSettings:function(){openSettings()},legal:legalOK,requireLegal:function(why,cb){askLegal(why,cb)},onLegal:function(f){legalCbs.push(f)}};
var APPURL="https://appraisal-fee.github.io/rohslaw/dispute/",QRB64="iVBORw0KGgoAAAANSUhEUgAAAN4AAADeCAIAAADdBSngAAAEI0lEQVR42u3dW24qMRAFQBNl/1smC8jPyOrHIan6vhcIHNnqcdt+vd/vA3m+fAWIJogmogmiiWiCaIJoIpogmogmTPt+8o9er9fiR/y9yv/k8zzpDfj9Onfv1fd3Vf0V+b+pURMTOogmogmiiQq9r8K6U1V9V1Wyfe81WY/n/6ZGTUzoIJqIJogmKvTdKqyqKrx7976nAXe1/93n6avZd39ToyYmdBBNRBNEExV6vqoO7d0e8t0VfKMmiCaiCaKJaIIK/cTsXt+tZJ9U8bur2EZNEE1EE0QT0YRPrNB3q8KqrvLJbvnJ7vS+Xn2jJiZ0EE0QTUQTdiv03ZPAJ8+Fq1rFrjo7Lm3XuVETEzqIJogmoglVhewndkTv3oA22WOwW7MbNUE0EU0QTUQT0ir0qhpw9/7x3fvFJmv/tO/wLj9GTUzoIJqIJogmKvTJfdZ9J6VX1ZK7VWranvfJk+uMmpjQQTQRTRBNjn3oqyeGPakl71aN7175yetU3a1WVX2fsDPzjZqY0EE0EU0QTdhdQ+97nb6u8qpOgMnadveb7zu1z6iJCR1EE9EE0USFnn/C22SHdtq7T3bv9z1nUKFjQgfRRDRBNOFcdblP7j7uW0Pv2y1e1Znf97dPdgtUPfMxamJCB9FENEE0UaHv7n3u6ypPq6P7+hCqduXv1uxGTUzoIJqIJogmKvQT1u08ed9333p03zntk3X95O51oyYmdBBNRBNEExX6bgd73/r47ntVfZ60nva+JypGTUzoIJqIJogmx0lxqyfFVX2eydPdz+BTjr5+9bRf0KiJCR1EE9EE0eRYQw/rx+7rhH9SyU7eNDfZ4V/1d/U9DTBqYkIH0UQ0QTRRoU+a3Ic+uZ9997S93d/LfeiY0EE0QTQRTThtXe5p55mnPQ3o+1+Ta+i7d6sZNTGhg2gimiCaHGvo8SuwaSfFTZ7lPlnpp/UqGDUxoYNoIpogmhxr6IP7mndXadNOZuvrMeh7d/vQMaGDaIJoIpqQf5Z73/3ak7VkWtW8uz5u1ATRRDRBNBFNSNuHnlZZn7bO877v5xNPipvsizBqYkIH0UQ0QTRRoX/Ah149zy3/rvPJM9j73t2oiQkdRBPRBNHkOCnuT5zBPtmZn3+r++4nNGpiQgfRRDRBNKHvLPfd3et9O8r7ngakVcR3rzO5J8KoiQkdRBPRBNFEhZ52LtzuTeJpe/DzewOqPrNRExM6iCaiCaKJCv38idPJJuvxu7p18jlD37l5fav8Rk1M6CCaiCaIJir0/3yieFUlO7lzf/fOOKMmJnQQTRBNRBN2b1ub3Ieedt9Z3z3mJ+z8PaMmiCaiCaKJaMKJX0PfrS6r3r1vF3z+Pe/5T12MmpjQQTQRTRBNjjV0MGqCaCKaIJqIJogmiCaiCaKJaIJo8h/9ADSL7LUnzVcRAAAAAElFTkSuQmCC";
/* 이용 코드(기간 제한) */
var KL="gLic",licEl=null;
function licState(){if(window.NO_PDB)return{ok:true,web:1};var l=ld(KL);if(!l)return{ok:false};if(l.m)return window.NO_PDB?{ok:false}:{ok:true,m:1};if(typeof LIC==="undefined")return{ok:true,m:1};var c=LIC.check(l.c);if(!c.ok)return{ok:false};
 var now=Math.max(Date.now(),l.seen||0);if(c.exp&&now>c.exp.getTime())return{ok:false,expired:c};return{ok:true,c:c,left:c.exp?Math.max(0,Math.ceil((c.exp.getTime()-now)/864e5)):null}}
function licTxt(){var st=licState();if(st.web)return"웹판 · 이용 코드 없이 이용";if(!st.ok)return"이용 코드 없음";if(st.m)return"관리자(법무 코드)로 열림 · 기간 제한 없음";if(!st.c.exp)return st.c.label+" 코드 · 기간 제한 없음";return st.c.label+" 코드 · "+LIC.fmt(st.c.exp)+"까지 ("+st.left+"일 남음)"}
function seen(){var l=ld(KL);if(l&&!l.m){var n=Math.max(l.seen||0,Date.now());if(n!==l.seen){l.seen=n;sv(KL,l)}}}
function licGate(done,soft){var st=licState();if(st.ok&&!soft){seen();done&&done();return}
 if(licEl)close(licEl);if(!soft)de.classList.add("glock");licEl=document.createElement("div");licEl.className=soft?"g-dlg":"g-lock g-lic";
 var ex=st.expired?'<p class="g-err">이용 기간이 '+LIC.fmt(st.expired.exp)+'에 끝났습니다. 새 이용 코드를 받아 넣어 주세요.</p>':'';
 licEl.innerHTML='<div class="g-box g-licbox"><h2>이용 코드 입력</h2><p>이 앱은 이용 코드가 있어야 쓸 수 있습니다. 담당자에게 받은 20자리 코드를 넣으세요. 하이픈(-)은 넣지 않아도 됩니다.</p>'+ex+
  '<input type="text" id="gLicIn" data-af autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="XXXXX-XXXXX-XXXXX-XXXXX" maxlength="29"><p class="g-err" id="gLicErr"></p>'+
  '<div class="g-btns"><button type="button" class="g-btn" data-l="ok">확인</button>'+(soft?'<button type="button" class="g-btn ghost" data-l="no">닫기</button>':'')+'</div>'+
  (window.NO_PDB?'':'<button type="button" class="g-link" data-l="legal">관리자: 법무 코드로 열기</button>')+(soft?'':'<p class="g-note">개발 노상엽 (ace@cmcnu.or.kr) · 판례 제공 정석관</p>')+'</div>';
 document.body.appendChild(licEl);var inp=licEl.querySelector("#gLicIn"),er=licEl.querySelector("#gLicErr");setTimeout(function(){inp.focus()},60);
 inp.addEventListener("input",function(){var v=inp.value.toUpperCase().replace(/[^0-9A-Z]/g,"").slice(0,20);var f=v.replace(/(.{5})(?=.)/g,"$1-");if(f!==inp.value)inp.value=f});
 function finish(msg){close(licEl);licEl=null;if(!soft){de.classList.remove("glock")}toast(msg);done&&done()}
 function go(){var r=LIC.check(inp.value);if(!r.ok){er.textContent=r.why;return}if(r.exp&&Date.now()>r.exp.getTime()){er.textContent="이 코드는 "+LIC.fmt(r.exp)+"에 기간이 끝났습니다.";return}
  sv(KL,{c:r.code,at:Date.now(),seen:Date.now()});finish(r.exp?"이용 코드를 확인했습니다. "+LIC.fmt(r.exp)+"까지 쓸 수 있습니다.":"이용 코드를 확인했습니다. 기간 제한이 없습니다.")}
 licEl.addEventListener("click",function(e){var b=e.target.closest("[data-l]");if(!b)return;var a=b.dataset.l;if(a==="ok")go();else if(a==="no"){close(licEl);licEl=null}
  else if(a==="legal"&&!window.NO_PDB)askLegal("관리자 확인: 법무 코드를 넣으면 이 기기에서 기간 제한 없이 쓸 수 있습니다.",function(){sv(KL,{m:1,at:Date.now()});finish("관리자로 열었습니다.")})});
 inp.addEventListener("keydown",function(e){if(e.key==="Enter")go()})}
function startLock(){if(noLock()&&hasPin())unlock();else{rm("gNoLock");showLock()}}
function boot(){header();guardSettle();walk(document.body);observe();
 licGate(function(){startLock();var st=licState();if(st.ok&&st.left!=null&&st.left<=3)setTimeout(function(){toast("이용 기간이 "+st.left+"일 남았습니다 ("+LIC.fmt(st.c.exp)+"까지). 새 코드를 받아 두세요.")},1500)});
 setInterval(function(){var st=licState();if(!st.ok&&!licEl){licGate(function(){})}else seen()},60000)}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",boot);else boot();
})();
