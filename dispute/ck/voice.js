/* 말로 고르기 + 원치 않는 키보드 막기 */
(function(){
"use strict";
/* ---------- 1. 버튼을 눌렀는데 글 입력칸이 저절로 잡혀 키보드가 뜨는 것 막기 ---------- */
var lastDown=null,lastT=0;
document.addEventListener("pointerdown",function(e){lastDown=e.target;lastT=Date.now()},true);
function isText(el){return el&&((el.tagName==="INPUT"&&/^(text|search|password|email|tel|number|url|)$/i.test(el.type||""))||el.tagName==="TEXTAREA"||el.isContentEditable)}
document.addEventListener("focusin",function(e){var el=e.target;if(!isText(el))return;if(el.closest&&el.closest(".g-dlg,.g-lock"))return;if(el.hasAttribute("data-af"))return;
 if(window.__vcDictate)return;
 var mine=lastDown&&(lastDown===el||(el.contains&&el.contains(lastDown))||(lastDown.closest&&lastDown.closest("label")&&lastDown.closest("label").contains(el)));
 if(!mine&&Date.now()-lastT<1500){try{el.blur()}catch(x){}}},true);

/* ---------- 2. 말로 고르기 ---------- */
var SR=window.SpeechRecognition||window.webkitSpeechRecognition;
var st=document.createElement("style");st.textContent=
'.vc-bar{position:sticky;top:0;z-index:12;background:var(--sheet,#fff);background:color-mix(in srgb,var(--sheet,#fff) 88%,transparent);-webkit-backdrop-filter:saturate(1.4) blur(12px);backdrop-filter:saturate(1.4) blur(12px);border-bottom:1px solid var(--line,#e3e7ec);padding-top:env(safe-area-inset-top,0px)}'+
'.vc-cont{font:inherit;font-size:12.5px;font-weight:700;height:36px;padding:0 12px;border-radius:999px;border:1px solid var(--line,#e3e7ec);background:var(--sheet,#fff);color:var(--muted,#5b6472);cursor:pointer;white-space:nowrap}.vc-cont[aria-pressed="true"]{background:var(--alert,#c2362f);border-color:var(--alert,#c2362f);color:#fff}'+
'.vc-in{max-width:960px;margin:0 auto;padding:8px max(16px,env(safe-area-inset-left,0px));display:grid;grid-template-columns:auto 1fr auto auto;gap:10px;align-items:center}'+
'.vc-btn{display:inline-flex;align-items:center;gap:8px;height:42px;padding:0 16px 0 12px;border-radius:999px;border:0;background:var(--accent,#0a7c8c);color:#fff;font:inherit;font-size:14.5px;font-weight:700;cursor:pointer;box-shadow:0 2px 8px rgba(10,124,140,.25);white-space:nowrap}'+
'.vc-btn svg{width:22px;height:22px}.vc-btn.on{background:var(--alert,#a8322d);animation:vcp 1.2s infinite}@keyframes vcp{50%{box-shadow:0 0 0 8px rgba(168,50,45,.18)}}'+
'.vc-msg{min-width:0;font-size:13.5px;line-height:1.4;color:var(--muted,#5b6472);overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}'+
'.vc-msg b{color:var(--accent,#0a7c8c)}.vc-q{width:42px;height:42px;border-radius:50%;border:1px solid var(--line,#e3e7ec);background:var(--sheet,#fff);color:var(--muted,#5b6472);font:inherit;font-weight:800;font-size:16px;cursor:pointer}'+
'nav.tabs{top:calc(58px + env(safe-area-inset-top,0px))!important}body::before{display:none!important}'+
'.vc-help{position:fixed;inset:0;z-index:1100;display:grid;place-items:center;padding:16px;background:rgba(10,20,25,.55)}'+
'.vc-help>div{max-width:420px;width:100%;max-height:88vh;overflow:auto;background:var(--sheet,#fff);color:var(--ink,#18242b);border-radius:16px;padding:20px;display:grid;gap:10px}'+
'.vc-help h2{margin:0;font-size:18px}.vc-help ul{margin:0;padding-left:18px;display:grid;gap:6px;font-size:14px}.vc-help button{font:inherit;font-weight:700;min-height:44px;border-radius:10px;border:0;background:var(--accent,#0a7c8c);color:#fff}'+
'@keyframes vcF{0%{box-shadow:0 0 0 0 rgba(255,196,0,.95);filter:brightness(1.15)}60%{box-shadow:0 0 0 14px rgba(255,196,0,0)}100%{box-shadow:0 0 0 0 rgba(255,196,0,0)}}.vc-flash{animation:vcF 1.1s ease-out!important;outline:2px solid #ffc400;outline-offset:2px;border-radius:10px}'+
'html.glock .vc-bar{display:none}@media print{.vc-bar{display:none}}@media (max-width:420px){.vc-btn span{display:none}.vc-btn{padding:0 12px}}';
document.head.appendChild(st);
var btn,msg,rec=null,on=false,mT=0,cont=false,cbtn=null;
var IDLE_MSG="버튼 이름을 말하면 눌러 드립니다. 예: “낙상”, “담당의 보고 완료”";
function say(h,ms){msg.innerHTML=h;clearTimeout(mT);mT=setTimeout(function(){msg.textContent=IDLE_MSG},ms||5000)}
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function norm(s){return String(s||"").replace(/\(.*?\)/g,"").replace(/[\s·.,!?'"“”‘’\-_/→○✕↓▾▴…:;]/g,"").toLowerCase()}
function grams(s){var g={};for(var i=0;i<s.length-1;i++)g[s.substr(i,2)]=1;return g}
function sim(a,b){if(!a||!b)return 0;if(a===b)return 1;if(b.indexOf(a)>=0)return .9-Math.min(.3,(b.length-a.length)/60);if(a.indexOf(b)>=0)return .8;var x=grams(a),y=grams(b),n=0,t=0;for(var k in x){t++;if(y[k])n++}for(k in y)t++;return t?2*n/t:0}
function visible(el){if(!el||!el.getClientRects().length)return false;var r=el.getBoundingClientRect();if(r.width<2||r.height<2)return false;var s=getComputedStyle(el);return s.visibility!=="hidden"&&s.display!=="none"}
function labelOf(el){if(el.matches(".ck-chk"))return(el.querySelector(".ck-txt b")||el).textContent;if(el.matches(".ck-type,.ck-sits button,.s0card,.typecard,.ddcard,.need,.rolecard"))return(el.querySelector("b")||el).textContent;return el.getAttribute("aria-label")||el.textContent}
function targets(){var root=document.querySelector(".g-dlg:last-of-type")||document;
 return Array.prototype.filter.call(root.querySelectorAll("button,a[href],[role=button],[role=switch],label.ck-chk,summary,.ck-type"),function(el){return visible(el)&&!el.closest(".vc-bar")})}
var STRIP=/(눌러줘|눌러|열어줘|열어|보여줘|보여|가줘|가기|으로|로|해줘|해|선택|체크|완료|했어|했음|했습니다|할게|켜줘|켜|끝|확인했어)$/;
function cmd(raw){
 var t=raw.trim();var tm=null,mm=/(오전|오후|아침|저녁|밤|새벽)?\s*(\d{1,2})\s*시\s*(?:(\d{1,2})\s*분|반)?/.exec(t);
 if(mm){var hh=+mm[2],mi=mm[3]?+mm[3]:(/반/.test(mm[0])?30:0);if(/오후|저녁|밤/.test(mm[1]||"")&&hh<12)hh+=12;if(/오전|새벽|아침/.test(mm[1]||"")&&hh===12)hh=0;if(hh<24&&mi<60){tm=("0"+hh).slice(-2)+":"+("0"+mi).slice(-2);t=t.replace(mm[0]," ").trim()}}
 var n=norm(t);if(!n)return;
 if(/(읽어|읽어줘|들려줘)$/.test(n)){var src=/인계/.test(n)?document.querySelector(".ck-hand p"):/초안|기록/.test(n)?document.querySelector(".ck-draft"):/멘트/.test(n)?document.querySelector(".ck-talk li span"):null;var tx=src?(src.value||src.textContent):"";if(!tx)return say("읽을 내용이 화면에 없습니다. 먼저 초안이나 인계 요약을 만드세요.");try{var u=new SpeechSynthesisUtterance(tx);u.lang="ko-KR";speechSynthesis.cancel();speechSynthesis.speak(u)}catch(x){}return say("읽어 드립니다.")}
 if(/^(그만|멈춰|중지)/.test(n)){try{speechSynthesis.cancel()}catch(x){}if(cont){cont=false;setCont()}stop();return say("멈췄습니다.")}
 if(/^(도움말|뭐라고말해|명령어|사용법)/.test(n))return help();
 var sq=/^(?:검색|찾아줘|찾아|찾기)\s*(.*)$/.exec(t.trim())||/^(.*?)\s*(?:검색해줘|검색|찾아줘)$/.exec(t.trim());if(sq&&window.CKSearch){window.CKSearch.open((sq[1]||"").trim());return say("검색 창을 열었습니다.")}
 if(/^(위로|맨위|처음으로)/.test(n)){window.scrollTo({top:0,behavior:"smooth"});return say("맨 위로 올렸습니다.")}
 if(/^(아래로|내려|다음)/.test(n)){window.scrollBy({top:window.innerHeight*.7,behavior:"smooth"});return say("아래로 내렸습니다.")}
 if(/^(올려|이전|위)/.test(n)){window.scrollBy({top:-window.innerHeight*.7,behavior:"smooth"});return say("위로 올렸습니다.")}
 if(/^(뒤로|뒤로가기)$/.test(n)){history.back();return say("뒤로 갑니다.")}
 if(/^(체크리스트|유형별체크리스트)/.test(n)){var ck=document.getElementById("ckTab");if(ck){ck.click();return say("<b>유형별 체크리스트</b>를 열었습니다.")}}
 var m=/^(메모|기록)(.+)$/.exec(t.replace(/\s+/g," ").trim());
 var q=n.replace(STRIP,"").replace(STRIP,"");
 var best=null,bs=0;
 targets().forEach(function(el){var l=norm(labelOf(el));if(!l||l.length>60)return;var s=sim(q,l);if(el.matches(".ck-chk"))s+=.02;if(s>bs){bs=s;best=el}});
 if(best&&bs>=.55){var lb=labelOf(best).trim().slice(0,30);
  if(best.matches(".ck-chk")){var cb=best.querySelector("input[type=checkbox]");var was=cb&&cb.checked;
   if(/(취소|해제|지워|빼)/.test(n)&&cb&&!was)return say("‘"+esc(lb)+"’은 체크돼 있지 않습니다.");
   if(cb&&was&&!/(취소|해제|지워|빼)/.test(n))return say("‘"+esc(lb)+"’은 이미 체크돼 있습니다. 풀려면 ‘"+esc(lb)+" 취소’라고 말하세요.");
   flash(best);cb.click();if(tm&&!was&&window.CKList){var kk=cb.dataset.k;setTimeout(function(){window.CKList.stamp(kk,tm)},60)}return say((tm&&!was?"["+tm+"] ":"")+(was?"체크를 풀었습니다: ":"체크했습니다: ")+"<b>"+esc(lb)+"</b>")}
  flash(best);best.scrollIntoView&&best.scrollIntoView({block:"nearest"});setTimeout(function(){best.click()},260);return say("<b>"+esc(lb)+"</b>을(를) 눌렀습니다.")}
 say("‘"+esc(t)+"’에 맞는 버튼을 찾지 못했습니다. 화면에 보이는 버튼 이름을 말해 보세요. ‘도움말’이라고 하면 예시가 나옵니다.",5000)}
function flash(el){try{el.classList.remove("vc-flash");void el.offsetWidth;el.classList.add("vc-flash");setTimeout(function(){el.classList.remove("vc-flash")},1300)}catch(x){}}
function dictate(txt){var el=document.activeElement;if(!isText(el))return false;
 var s=el.selectionStart!=null?el.selectionStart:el.value.length,e2=el.selectionEnd!=null?el.selectionEnd:s,v=el.value,add=(s>0&&!/\s$/.test(v.slice(0,s))?" ":"")+txt;
 el.value=v.slice(0,s)+add+v.slice(e2);try{el.selectionStart=el.selectionEnd=s+add.length}catch(x){}
 el.dispatchEvent(new Event("input",{bubbles:true}));say("받아썼습니다: <b>"+esc(txt)+"</b>");return true}
function help(){var d=document.createElement("div");d.className="vc-help";d.innerHTML='<div><h2>말로 고르기</h2><p style="margin:0;font-size:14px">마이크 버튼을 누르고 화면에 보이는 버튼 이름을 말하면 그 버튼이 눌립니다.</p><ul>'+
 '<li><b>유형 고르기</b>: "낙상", "투약 오류", "폭언 폭행"</li><li><b>항목 체크</b>: "활력징후 측정 완료", "담당의 보고 체크"</li><li><b>체크 풀기</b>: "담당의 보고 취소"</li><li><b>화면 이동</b>: "사건 대응", "교육자료", "체크리스트", "설정"</li><li><b>버튼</b>: "초안 만들기", "인계 요약 만들기", "보고서 출력", "닫기"</li><li><b>스크롤</b>: "아래로", "위로", "맨 위"</li><li><b>시각 함께</b>: "14시 20분 담당의 보고 완료" → 체크하고 그 시각으로 기록</li><li><b>계속 듣기</b>: 위쪽 \'계속 듣기\'를 켜면 버튼을 다시 누르지 않고 잇달아 말할 수 있습니다. "그만"이라고 하면 멈춥니다.</li><li><b>읽어 주기</b>: "초안 읽어줘", "인계 읽어줘"</li><li><b>받아쓰기</b>: 글 칸을 누른 뒤 마이크를 누르고 말하면 그 칸에 글이 들어갑니다.</li></ul><button type="button">닫기</button></div>';
 document.body.appendChild(d);d.addEventListener("click",function(e){if(e.target===d||e.target.tagName==="BUTTON")d.remove()})}
function start(){
 if(!SR){say("이 브라우저는 음성 인식을 지원하지 않습니다. 크롬(안드로이드·PC)이나 사파리(아이폰)에서 써 주세요.",5000);return}
 var dict=isText(document.activeElement);window.__vcDictate=dict;
 try{rec=new SR()}catch(x){say("음성 인식을 시작하지 못했습니다.");return}
 rec.lang="ko-KR";rec.interimResults=true;rec.maxAlternatives=1;rec.continuous=cont&&!dict;var fin="";
 rec.onresult=function(e){var t="";for(var i=e.resultIndex;i<e.results.length;i++){if(e.results[i].isFinal){var f=e.results[i][0].transcript;if(cont&&!dict){cmd(f)}else fin+=f}else t+=e.results[i][0].transcript}if(t)say("듣는 중: "+esc(t),8000)};
 rec.onerror=function(e){if(cont&&e.error==="no-speech")return;cont=false;setCont();stop();if(e.error==="not-allowed"||e.error==="service-not-allowed")say("마이크 사용이 막혀 있습니다. 브라우저에서 마이크를 허용하거나, Claude 미리보기 창이 아닌 휴대폰 브라우저·앱에서 열어 주세요.",6000);else if(e.error==="no-speech")say("말소리를 듣지 못했습니다. 다시 눌러 말해 주세요.");else say("음성 인식 오류: "+esc(e.error))};
 rec.onend=function(){var was=on;if(cont&&!dict&&was){on=false;setTimeout(function(){if(cont)start()},250);return}stop();if(!was)return;var t=fin.trim();if(!t){return}if(dict&&dictate(t))return;cmd(t)};
 try{rec.start();on=true;btn.classList.add("on");btn.setAttribute("aria-pressed","true");if(!cont||dict)say(dict?"받아쓰기: 말하면 선택한 칸에 들어갑니다.":"듣고 있습니다. 버튼 이름을 말하세요.",8000);else say("계속 듣는 중입니다. ‘그만’이라고 하면 멈춥니다.",60000)}catch(x){say("음성 인식을 시작하지 못했습니다.")}}
function stop(){on=false;window.__vcDictate=false;if(btn){btn.classList.remove("on");btn.setAttribute("aria-pressed","false")}try{rec&&rec.stop()}catch(x){}}
function setCont(){if(cbtn){cbtn.setAttribute("aria-pressed",String(cont));cbtn.textContent=cont?"계속 듣기 켜짐":"계속 듣기"}}
function boot(){
 var bar=document.createElement("div");bar.className="vc-bar";bar.innerHTML='<div class="vc-in"><button type="button" class="vc-btn" aria-label="말로 조작" aria-pressed="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 10a7 7 0 0 0 14 0M12 17v5M8 22h8"/></svg><span>말로 조작</span></button><div class="vc-msg" role="status"></div><button type="button" class="vc-cont" aria-pressed="false">계속 듣기</button><button type="button" class="vc-q" aria-label="말로 조작 도움말">?</button></div>';
 var nav=document.querySelector("nav.tabs");if(nav&&nav.parentNode)nav.parentNode.insertBefore(bar,nav);else document.body.insertBefore(bar,document.body.firstChild);
 btn=bar.querySelector(".vc-btn");msg=bar.querySelector(".vc-msg");msg.textContent=IDLE_MSG;
 btn.addEventListener("pointerdown",function(e){e.preventDefault()});
 btn.addEventListener("click",function(){if(on){stop();return}start()});
 bar.querySelector(".vc-q").addEventListener("click",help);
 cbtn=bar.querySelector(".vc-cont");cbtn.addEventListener("pointerdown",function(e){e.preventDefault()});cbtn.addEventListener("click",function(){cont=!cont;setCont();if(cont){if(on)stop();start()}else stop()});
}
window.CKVoice={cmd:cmd,help:help};
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",boot);else boot();
})();
