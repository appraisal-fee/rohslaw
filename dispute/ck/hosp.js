/* 병원별 설정: 병원 이름·부서 명칭·전화번호·병동 — 화면 글자를 병원에 맞게 바꿔 보여 줌 */
(function(){
var K="ckHosp_v1";
var HD={name:"부천성모병원",full:"가톨릭대학교 부천성모병원",pre:"032-340-",wonmu:"원무팀",legal:"원무팀 법무Unit",legalX:"2349",um:"입원원무",umX:"2321",night:"응급원무Unit",nightX:"2327, 2333",sec:"보안실·안내실",secX:"2345",pi:"PI팀",piX:"",dayS:"08:00",dayE:"17:00",wards:""};
var FL=[["name","병원 이름(짧게)","예: 부천성모병원",1],["full","병원 정식 이름","",1],["pre","전화 앞자리(국번까지)","예: 032-340-",1],["wonmu","원무 부서 이름","",1],["legal","분쟁·법무 담당 부서",""],["legalX","내선",""],["um","민원 백업 부서(병동 담당 다음)",""],["umX","내선",""],["night","야간·주말·공휴일 담당 부서",""],["nightX","내선",""],["sec","보안·안내 부서",""],["secX","내선",""],["pi","환자안전 담당 부서",""],["piX","내선",""],["dayS","평일 주간 시작",""],["dayE","평일 주간 끝",""]];
function ld(){try{return JSON.parse(localStorage.getItem(K))||{}}catch(e){return{}}}
function get(){var c=ld(),o={};for(var k in HD)o[k]=c[k]!=null&&String(c[k]).trim()!==""?String(c[k]).trim():HD[k];return o}
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function rx(s){return s.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")}
function nums(s){return String(s).split(/[,·\/\s]+/).filter(Boolean)}
var P=null;
function build(){var c=get(),L=[];
 function add(from,to,re){if(from===to)return;L.push([re||new RegExp(rx(from),"g"),to])}
 add(HD.full,c.full);add(HD.name,c.name,new RegExp(rx(HD.name)+"(?! 법무 강의)","g"));
 add(HD.legal,c.legal);add(HD.night,c.night);add("응급원무",c.night.replace(/Unit$/,""),/응급원무(?!Unit)/g);add(HD.um,c.um);add(HD.wonmu,c.wonmu,/원무팀(?! 법무Unit)/g);add(HD.pi,c.pi);
 var n0=nums(HD.nightX),n1=nums(c.nightX);if(n1.join()!==n0.join()){add("2327·2333",n1.join("·"));add("2327, 2333",n1.join(", "));add("2327·2333".replace("·","/"),n1.join("/"))}
 [["2349",c.legalX],["2321",c.umX],["2345",c.secX]].concat(n1.join()!==n0.join()?[["2327",n1[0]||""],["2333",n1[1]||n1[0]||""]]:[]).forEach(function(p){if(p[0]!==p[1]&&p[1])add(p[0],p[1],new RegExp("(?<![\\d])"+p[0]+"(?![\\d])","g"))});
 if(c.pre!==HD.pre){add(HD.pre,c.pre);add("032)340-",c.pre)}
 P=L.length?L:null;return P}
var seen=new WeakMap();
function tx(s){if(!P)return s;for(var i=0;i<P.length;i++)s=s.replace(P[i][0],P[i][1]);return s}
function node(n){if(n.nodeType===3){var v=n.nodeValue;if(!v||seen.get(n)===v||(n.parentNode&&n.parentNode.closest&&n.parentNode.closest("[data-noh]")))return;var o=tx(v);if(o!==v)n.nodeValue=o;seen.set(n,n.nodeValue);return}
 if(n.nodeType!==1)return;var tg=n.tagName;if(tg==="SCRIPT"||tg==="STYLE"||tg==="TEXTAREA"||tg==="INPUT"||n.closest("[data-noh]"))return;
 if(tg==="A"){var h=n.getAttribute("href")||"";if(/^tel:/.test(h)){var d=h.replace(/^tel:/,""),nd=telMap(d);if(nd!==d)n.setAttribute("href","tel:"+nd)}}
 var w=document.createTreeWalker(n,NodeFilter.SHOW_TEXT|NodeFilter.SHOW_ELEMENT,{acceptNode:function(x){if(x.nodeType===1){var t=x.tagName;if(t==="SCRIPT"||t==="STYLE"||t==="TEXTAREA"||x.hasAttribute("data-noh"))return NodeFilter.FILTER_REJECT;if(t==="A"&&/^tel:/.test(x.getAttribute("href")||""))node(x);return NodeFilter.FILTER_SKIP}return NodeFilter.FILTER_ACCEPT}}),t;
 while(t=w.nextNode()){var v2=t.nodeValue;if(!v2||seen.get(t)===v2)continue;var o2=tx(v2);if(o2!==v2)t.nodeValue=o2;seen.set(t,t.nodeValue)}}
function telMap(d){var c=get(),dg=d.replace(/[^\d]/g,""),pre=HD.pre.replace(/\D/g,"");if(dg.indexOf(pre)!==0||dg.length!==pre.length+4)return d;var x=dg.slice(pre.length),m={"2349":c.legalX,"2321":c.umX,"2345":c.secX},n1=nums(c.nightX);if(nums(c.nightX).join()!==nums(HD.nightX).join()){m["2327"]=n1[0];m["2333"]=n1[1]||n1[0]}var nx=m[x]||x;return(c.pre.replace(/[^\d]/g,"")||pre)+nx}
var mo=null,q=[],qT=0;
function start(){build();if(mo){mo.disconnect();mo=null}if(!P)return;node(document.body);document.title=tx(document.title);
 mo=new MutationObserver(function(ms){ms.forEach(function(m){if(m.type==="characterData")q.push(m.target);else m.addedNodes.forEach(function(a){q.push(a)})});if(!qT)qT=requestAnimationFrame(function(){qT=0;var L=q;q=[];L.forEach(function(a){if(a.isConnected)node(a)})})});
 mo.observe(document.body,{childList:true,subtree:true,characterData:true})}
function wards(){var c=ld();if(!c.wards)return null;var L=String(c.wards).split(/\n+/).map(function(l){var m=l.trim().split(/[\s,\t]+/);return m[0]?[m[0],(m[1]||"").replace(/\D/g,"")]:null}).filter(Boolean);return L.length?L:null}
function mins(hm){var m=/^(\d{1,2}):?(\d{2})$/.exec(String(hm).trim());return m?(+m[1])*60+(+m[2]):null}
function toast(t){var e=document.getElementById("gToast");if(e){e.textContent=t;e.classList.add("on");setTimeout(function(){e.classList.remove("on")},2400)}}
function open(){if(window.CKG&&!window.CKG.legal()){window.CKG.requireLegal("병원·연락처 설정은 법무 코드를 넣어야 바꿀 수 있습니다.",open);return}
 var c=ld(),d=document.createElement("div");d.className="g-dlg";d.setAttribute("data-noh","");d.setAttribute("role","dialog");d.setAttribute("aria-modal","true");
 d.innerHTML='<div class="g-box hs-box"><h2>병원·연락처 설정</h2><p class="g-note" style="text-align:left">다른 병원에서 쓸 때 병원 이름·부서 명칭·내선을 바꿉니다. 비워 두면 기본값(부천성모병원)을 씁니다. 바꾼 값은 앱 화면 전체의 글자와 전화 연결에 적용됩니다.</p><div class="hs-grid">'+
  FL.map(function(f){return'<label class="g-f'+(f[3]?" hs-w":"")+'"><span>'+esc(f[1])+'</span><input type="text" data-h="'+f[0]+'" data-af value="'+esc(c[f[0]]||"")+'" placeholder="'+esc(f[0]==="nightX"?"쉼표로 여러 개":(HD[f[0]]||f[2]))+'"'+(/X$/.test(f[0])?' inputmode="numeric"':'')+(/^day/.test(f[0])?' inputmode="numeric" maxlength="5"':'')+'></label>'}).join("")+
  '</div><label class="g-f"><span>병동 목록과 병동 원무 담당 내선 (한 줄에 하나, 예: 7병동 2222)</span><textarea data-h="wards" data-af rows="5" placeholder="비워 두면 기본 병동 목록을 씁니다">'+esc(c.wards||"")+'</textarea></label>'+
  '<details class="hs-io"><summary>다른 기기로 설정 옮기기</summary><p class="g-note" style="text-align:left">\'설정 글 복사\'로 복사한 글을 다른 기기의 이 칸에 붙여 넣고 \'붙여 넣은 설정 적용\'을 누르세요.</p><textarea id="hsIo" data-af rows="3"></textarea><div class="g-btns"><button type="button" class="g-btn ghost" data-hs="exp">설정 글 복사</button><button type="button" class="g-btn ghost" data-hs="imp">붙여 넣은 설정 적용</button></div></details>'+
  '<p class="g-err" id="hsErr"></p><div class="g-btns"><button type="button" class="g-btn" data-hs="save">저장</button><button type="button" class="g-btn ghost" data-hs="reset">기본값으로</button><button type="button" class="g-btn ghost" data-hs="close">닫기</button></div></div>';
 document.body.appendChild(d);
 d.addEventListener("input",function(e){var t=e.target;if(/^day/.test(t.dataset.h||"")){var v=t.value.replace(/\D/g,"").slice(0,4);t.value=v.length>2?v.slice(0,2)+":"+v.slice(2):v}});
 d.addEventListener("click",function(e){var b=e.target.closest("[data-hs]");if(!b)return;var a=b.dataset.hs,er=d.querySelector("#hsErr");
  function collect(){var o={};d.querySelectorAll("[data-h]").forEach(function(x){var v=x.value.trim();if(v)o[x.dataset.h]=v});return o}
  if(a==="close"){d.remove();return}
  if(a==="exp"){var s=JSON.stringify(collect());var io=d.querySelector("#hsIo");io.value=s;try{navigator.clipboard.writeText(s).then(function(){toast("설정 글을 복사했습니다.")},function(){io.select()})}catch(x){io.select()}return}
  if(a==="imp"){try{var o=JSON.parse(d.querySelector("#hsIo").value);if(typeof o!=="object"||!o)throw 0;localStorage.setItem(K,JSON.stringify(o));d.remove();location.reload()}catch(x){er.textContent="붙여 넣은 글이 설정 글이 아닙니다."}return}
  if(a==="reset"){if(!b.dataset.ok){b.dataset.ok="1";b.textContent="한 번 더 누르면 기본값으로";return}localStorage.removeItem(K);d.remove();location.reload();return}
  if(a==="save"){var o2=collect();if(o2.dayS&&mins(o2.dayS)==null||o2.dayE&&mins(o2.dayE)==null){er.textContent="주간 시간은 08:00처럼 넣어 주세요.";return}
   try{localStorage.setItem(K,JSON.stringify(o2))}catch(x){}d.remove();location.reload()}})}
window.CKHosp={get:get,wards:wards,day:function(){var c=get();return[mins(c.dayS)||480,mins(c.dayE)||1020]},open:open,tx:function(s){return tx(String(s))}};
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start);else start();
})();
