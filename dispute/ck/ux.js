/* 편의 기능: 위쪽 접기·아래 메뉴(휴대폰), 전체 검색 */
(function(){
var de=document.documentElement;
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function nz(s){return String(s||"").toLowerCase().replace(/[\s·.,()\-_/]/g,"")}
/* 1. 스크롤하면 위쪽 막대 접기 */
var lastY=0,ticking=false;
function onScroll(){var y=window.scrollY,mic=document.querySelector(".vc-btn.on");
 if(y>140&&y>lastY+6&&!mic)de.classList.add("ux-compact");else if(y<lastY-6||y<100)de.classList.remove("ux-compact");lastY=y;ticking=false}
window.addEventListener("scroll",function(){if(!ticking){ticking=true;requestAnimationFrame(onScroll)}},{passive:true});
/* 2. 휴대폰 아래 메뉴 아이콘 */
function navIcons(){document.querySelectorAll("nav.tabs .wrap > a, nav.tabs .wrap > button").forEach(function(a){if(a.querySelector(".ux-ic"))return;var h=a.getAttribute("href")||"",ic=h==="#diag"?"🩺":a.id==="ckTab"?"✅":h==="#settle"?"✍️":"📚";var s=document.createElement("span");s.className="ux-ic";s.setAttribute("aria-hidden","true");s.textContent=ic;a.insertBefore(s,a.firstChild)})}
/* 떠 있는 마이크 */
function fab(){if(document.getElementById("uxMic"))return;var b=document.createElement("button");b.type="button";b.id="uxMic";b.className="ux-mic";b.setAttribute("aria-label","말로 조작");b.innerHTML='<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>';
 b.addEventListener("pointerdown",function(e){e.preventDefault()});b.addEventListener("click",function(){de.classList.remove("ux-compact");var m=document.querySelector(".vc-btn");if(m)m.click()});document.body.appendChild(b)}
/* 8. 전체 검색 */
var dlg=null;
function sources(q){var R=[],toks=q.split(/\s+/).map(nz).filter(Boolean);if(!toks.length)return R;
 function hit(hay){hay=nz(hay);return toks.every(function(t){return hay.indexOf(t)>=0})}
 function sc(title){var t=nz(title);return toks.reduce(function(a,k){return a+(t.indexOf(k)>=0?2:0)},0)}
 var L=window.CKList&&window.CKList.types?window.CKList.types():{nurse:[],legal:[]};
 [["nurse","간호사용"],["legal","법무 담당용"]].forEach(function(m){(L[m[0]]||[]).forEach(function(t){
  var items=[];t.stages.forEach(function(s){s.items.forEach(function(it){items.push(it[0])})});
  if(hit(t.name+" "+(t.desc||"")+" "+t.cat))R.push({g:"체크리스트",t:t.name,s:m[1]+" · "+(t.desc||""),sc:sc(t.name)+3,go:function(){window.CKList.openAs(t.id,m[0])}});
  else{var f=items.filter(function(x){return hit(x)});if(f.length)R.push({g:"체크리스트 항목",t:f[0]+(f.length>1?" 외 "+(f.length-1)+"개":""),s:t.name+" ("+m[1]+")",sc:sc(f[0]),go:function(){window.CKList.openAs(t.id,m[0])}})}
  t.stages.forEach(function(s){(s.talk||[]).forEach(function(x){if(hit(x))R.push({g:"응대 멘트",t:"“"+x+"”",s:t.name,sc:1,go:function(){window.CKList.openAs(t.id,m[0])}})})})})});
 try{var TP=typeof visTopics==="function"?visTopics():(window.TOPICS||[]);TP.forEach(function(t){if(hit([t.t,t.s,t.kw,t.g].join(" ")))R.push({g:"대응 안내",t:t.t,s:t.g+(t.s?" · "+t.s:""),sc:sc(t.t)+2,go:function(){location.hash="#t-"+t.id}})})}catch(e){}
 try{(window.NOTES||[]).forEach(function(n){if(hit([n.title,n.cat,n.src].join(" ")))R.push({g:"법률 노트",t:n.title,s:n.cat||"",sc:sc(n.title),go:function(){location.hash="#notes";setTimeout(function(){var el=document.getElementById("note-"+n.id);if(el){el.scrollIntoView({block:"start"});if(el.tagName==="DETAILS")el.open=true}},350)}})})}catch(e){}
 try{(window.CK_PSA||[]).forEach(function(a){if(hit(a.no+"호 "+a.t+" "+a.c+" "+a.k+" "+a.r.join(" ")))R.push({g:"환자안전 주의경보",t:"제"+a.no+"호 "+a.t,s:a.d+" · "+a.c,sc:sc(a.t),go:function(){window.CKPSA&&window.CKPSA.open(a.no)}})})}catch(e){}
 try{var C=window.CKList&&window.CKList.contacts?window.CKList.contacts():[];C.forEach(function(c){if(hit(c.n+" "+c.t))R.push({g:"연락처",t:c.n,s:c.t,sc:3,tel:c.t})})}catch(e){}
 if(!window.NO_PDB)R.push({g:"판례",t:"판례검색에서 ‘"+q+"’ 찾기",s:"사건번호 일부는 가려서 보입니다",sc:-1,go:function(){location.hash="#pdb";setTimeout(function(){var i=document.getElementById("pdbQ");if(i){i.value=q;i.dispatchEvent(new Event("input",{bubbles:true}))}},300)}});
 var G=["체크리스트","체크리스트 항목","환자안전 주의경보","대응 안내","응대 멘트","법률 노트","연락처","판례"];
 return R.sort(function(a,b){return G.indexOf(a.g)-G.indexOf(b.g)||b.sc-a.sc})}
var cur=[];
function draw(q){var box=dlg.querySelector(".ux-res");cur=sources(q);if(!q.trim()){box.innerHTML='<p class="ux-hint">체크리스트 유형·항목, 환자안전 주의경보, 응대 멘트, 대응 안내, 법률 노트, 연락처를 한 번에 찾습니다. 예: 낙상, 보호자 항의, 수혈, 보안</p>';return}
 var g="",h="",n={};cur.forEach(function(r,i){n[r.g]=(n[r.g]||0)+1;if(n[r.g]>8)return;if(r.g!==g){g=r.g;h+='<h4>'+esc(g)+'</h4>'}
  h+=r.tel?'<div class="ux-r"><span><b>'+esc(r.t)+'</b><i>'+esc(r.s)+'</i></span>'+r.tel.split(/[,\/]/).map(function(x){x=x.trim();return'<a href="tel:'+esc(x.replace(/[^\d+]/g,""))+'">'+esc(x)+'</a>'}).join("")+'</div>'
  :'<button type="button" class="ux-r" data-i="'+i+'"><span><b>'+esc(r.t)+'</b><i>'+esc(r.s)+'</i></span><em>›</em></button>'});
 box.innerHTML=cur.length>1?h:'<p class="ux-hint">찾은 내용이 없습니다. 다른 낱말로 찾아보세요.</p>'+h}
function openSearch(q){if(!dlg){dlg=document.createElement("div");dlg.className="ux-sdlg";dlg.setAttribute("role","dialog");dlg.setAttribute("aria-modal","true");dlg.setAttribute("aria-label","전체 검색");
  dlg.innerHTML='<div class="ux-sbox"><div class="ux-sh"><input type="search" data-af placeholder="무엇을 찾을까요? (예: 낙상, 보호자 항의)" aria-label="전체 검색" enterkeyhint="search"><button type="button" class="ux-x" aria-label="닫기">닫기</button></div><div class="ux-res"></div></div>';document.body.appendChild(dlg);
  var inp=dlg.querySelector("input"),t=0;inp.addEventListener("input",function(){clearTimeout(t);t=setTimeout(function(){draw(inp.value)},150)});
  dlg.addEventListener("click",function(e){if(e.target===dlg||e.target.closest(".ux-x")){closeS();return}var b=e.target.closest("[data-i]");if(b){var r=cur[+b.dataset.i];closeS();if(r&&r.go)r.go()}});
  document.addEventListener("keydown",function(e){if(e.key==="Escape"&&dlg&&!dlg.hidden)closeS()})}
 dlg.hidden=false;de.classList.add("ux-lock");var inp=dlg.querySelector("input");inp.value=q||"";draw(inp.value);setTimeout(function(){inp.focus()},30)}
function closeS(){dlg.hidden=true;de.classList.remove("ux-lock")}
function searchBtn(){var vi=document.querySelector(".vc-in");if(!vi||document.getElementById("uxSearch"))return!!vi;var b=document.createElement("button");b.type="button";b.id="uxSearch";b.className="ux-sbtn";b.setAttribute("aria-label","전체 검색");b.innerHTML='<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>';b.addEventListener("click",function(){openSearch("")});vi.appendChild(b);return true}
function boot(){navIcons();fab();var n=0,iv=setInterval(function(){if(searchBtn()||++n>40)clearInterval(iv)},100)}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",boot);else boot();
window.CKSearch={open:openSearch,close:function(){if(dlg&&!dlg.hidden){closeS();return true}return false}};
/* 뒤로 가기: 앱 안에서 한 단계씩 돌아가고, 첫 화면에서 두 번 눌러야 닫힘 */
(function(){var top=false;try{top=window.top===window}catch(e){}if(!top||!history.pushState)return;
 var prev=null,exitAt=0,tEl=null,tT=0;
 function depth(){var st=history.state;return st&&typeof st.uxd==="number"?st.uxd:null}
 function msg(t){if(!tEl){tEl=document.createElement("div");tEl.className="ux-toast";tEl.setAttribute("role","status");document.body.appendChild(tEl)}tEl.textContent=t;tEl.classList.add("on");clearTimeout(tT);tT=setTimeout(function(){tEl.classList.remove("on")},2000)}
 function vis(el){return el&&!el.hidden&&el.offsetParent!==null||(el&&!el.hidden&&getComputedStyle(el).position==="fixed"&&getComputedStyle(el).display!=="none")}
 function closeBtn(el){var bs=el.querySelectorAll("button,[role=button]");for(var i=0;i<bs.length;i++){var t=(bs[i].textContent||"").trim(),l=bs[i].getAttribute("aria-label")||"";if(/^(닫기|취소|나중에|✕|×|뒤로)$/.test(t)||/닫기/.test(l)||bs[i].dataset.z==="x"||bs[i].dataset.g==="no"||bs[i].dataset.s==="close"||bs[i].dataset.s==="back"||bs[i].dataset.l==="no")return bs[i]}return null}
 function overlay(){
  if(window.CKSearch&&window.CKSearch.close())return true;
  var vh=document.querySelector(".vc-help");if(vh){vh.remove();return true}
  var ds=document.querySelectorAll(".g-dlg");if(ds.length){var d=ds[ds.length-1],b=closeBtn(d);if(b)b.click();else d.remove();return true}
  var pv=document.getElementById("ckPrint");if(pv&&!pv.hidden){pv.hidden=true;document.body.classList.remove("ckprint");return true}
  var ids=["zoomBox","docView","caseDlg","urgDlg","resetConfirm","tplAsk","cbConfirm"];for(var i=0;i<ids.length;i++){var e=document.getElementById(ids[i]);if(e&&!e.hidden){var b2=closeBtn(e);if(b2)b2.click();else e.hidden=true;return true}}
  var zs=document.querySelectorAll(".zm:not([hidden]),.ck-urg");for(var j=0;j<zs.length;j++){var z=zs[j];if(getComputedStyle(z).display==="none")continue;var b3=closeBtn(z);if(b3)b3.click();else if(z.classList.contains("zm"))z.hidden=true;else z.remove();return true}
  var op=document.querySelector("details.ux-back[open]");if(op){op.open=false;return true}
  return false}
 function home(){var h=location.hash||"";return(!h||h==="#diag"||h==="#")&&!(window.CKList&&window.CKList.isActive())}
 function armGuard(){history.pushState({uxd:1,g:1},"",location.href);prev={st:history.state,url:location.href}}
 try{var d0=depth();if(d0===null)history.replaceState({uxd:0},"",location.href);if(!(history.state&&history.state.g))armGuard();else prev={st:history.state,url:location.href}}catch(e){return}
 window.addEventListener("hashchange",function(){if(depth()===null){var pd=prev&&prev.st&&typeof prev.st.uxd==="number"?prev.st.uxd:1;try{history.replaceState({uxd:pd+1},"",location.href)}catch(e){}}prev={st:history.state,url:location.href}});
 window.addEventListener("popstate",function(e){var st=e.state,d=st&&typeof st.uxd==="number"?st.uxd:null;
  var locked=document.documentElement.classList.contains("glock");
  if(locked||overlay()||(window.CKList&&window.CKList.back())){window.__uxHold=Date.now();if(prev){try{history.pushState(prev.st,"",prev.url)}catch(x){}}return}
  if(d===0){
   if(window.CKList&&window.CKList.isActive()){window.CKList.leave();if(location.hash&&location.hash!=="#diag")location.replace("#diag");armGuard();return}
   if(!home()){location.replace("#diag");armGuard();window.scrollTo(0,0);return}
   if(Date.now()-exitAt<2000){history.back();return}
   exitAt=Date.now();msg("뒤로 버튼을 한 번 더 누르면 앱을 닫습니다.");armGuard();return}
  prev={st:history.state,url:location.href}});
})();
})();
