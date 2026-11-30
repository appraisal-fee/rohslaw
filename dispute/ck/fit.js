/* 교육자료 그림을 화면 너비에 맞추고, 눌러서 크게 보기 */
(function(){
"use strict";
var css=document.createElement("style");css.textContent=
'.figbox{overflow:visible!important;position:relative;cursor:zoom-in}'+
'.figbox .fg,.fig>svg,.nfig svg{min-width:0!important;width:100%!important;max-width:100%!important;height:auto!important}'+
'#v-figs img,#v-notes img,#v-lect img,#v-guide img,#v-topic img,.fig img{max-width:100%;height:auto}'+
'.zm-tag{position:absolute;right:8px;bottom:8px;display:inline-flex;align-items:center;gap:4px;padding:4px 10px;border-radius:999px;background:color-mix(in srgb,var(--sheet,#fff) 88%,transparent);border:1px solid var(--line,#e3e7ec);color:var(--accent,#0a7c8c);font-size:12px;font-weight:700;pointer-events:none;box-shadow:0 1px 4px rgba(0,0,0,.08)}'+
'.zm{position:fixed;inset:0;z-index:1150;background:rgba(8,12,16,.92);display:grid;grid-template-rows:auto 1fr;touch-action:none}'+
'.zm[hidden]{display:none}.zm-bar{display:flex;align-items:center;gap:8px;padding:calc(10px + env(safe-area-inset-top,0px)) 12px 10px;color:#fff}'+
'.zm-bar b{flex:1;min-width:0;font-size:14.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}'+
'.zm-bar button{font:inherit;font-weight:800;min-width:44px;height:44px;border-radius:12px;border:1px solid rgba(255,255,255,.25);background:rgba(255,255,255,.1);color:#fff;cursor:pointer;font-size:16px}'+
'.zm-st{position:relative;overflow:hidden}'+
'.zm-in{position:absolute;left:0;top:0;transform-origin:0 0;background:var(--sheet,#fff);border-radius:12px;padding:12px;will-change:transform}'+
'.zm-in svg{display:block;width:100%!important;height:auto!important;min-width:0!important}.zm-in img{display:block;width:100%;height:auto}'+
'.zm-hint{position:absolute;left:50%;bottom:calc(14px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);color:rgba(255,255,255,.75);font-size:12.5px;white-space:nowrap}';
document.head.appendChild(css);

var zm,st,inner,ttl,S=1,X=0,Y=0,base=1,W=0,H=0,pts={},pinch=null,drag=null,lastTap=0;
function build(){zm=document.createElement("div");zm.className="zm";zm.hidden=true;zm.setAttribute("role","dialog");zm.setAttribute("aria-modal","true");zm.setAttribute("aria-label","크게 보기");
 zm.innerHTML='<div class="zm-bar"><b></b><button type="button" data-z="out" aria-label="작게">−</button><button type="button" data-z="in" aria-label="크게">+</button><button type="button" data-z="fit">맞춤</button><button type="button" data-z="x" aria-label="닫기">✕</button></div><div class="zm-st"><div class="zm-in"></div><span class="zm-hint">두 손가락으로 벌리거나 두 번 눌러 확대 · 끌어서 이동 · 휴대폰을 가로로 돌리면 더 크게</span></div>';
 document.body.appendChild(zm);st=zm.querySelector(".zm-st");inner=zm.querySelector(".zm-in");ttl=zm.querySelector(".zm-bar b");
 zm.addEventListener("click",function(e){var b=e.target.closest("[data-z]");if(!b)return;var z=b.dataset.z;if(z==="x")return hide();if(z==="fit")return fit();zoomAt(z==="in"?1.5:1/1.5,st.clientWidth/2,st.clientHeight/2)});
 document.addEventListener("keydown",function(e){if(zm.hidden)return;if(e.key==="Escape")hide();else if(e.key==="+"||e.key==="=")zoomAt(1.4,st.clientWidth/2,st.clientHeight/2);else if(e.key==="-")zoomAt(1/1.4,st.clientWidth/2,st.clientHeight/2)});
 st.addEventListener("wheel",function(e){e.preventDefault();var r=st.getBoundingClientRect();zoomAt(e.deltaY<0?1.15:1/1.15,e.clientX-r.left,e.clientY-r.top)},{passive:false});
 st.addEventListener("pointerdown",function(e){st.setPointerCapture(e.pointerId);pts[e.pointerId]={x:e.clientX,y:e.clientY};var k=Object.keys(pts);
  if(k.length===2){var a=pts[k[0]],b=pts[k[1]];pinch={d:Math.hypot(a.x-b.x,a.y-b.y),s:S};drag=null}else{drag={x:e.clientX,y:e.clientY,X:X,Y:Y};var now=Date.now();if(now-lastTap<300){var r=st.getBoundingClientRect();if(S>base*1.2)fit();else zoomAt(2.2,e.clientX-r.left,e.clientY-r.top)}lastTap=now}});
 st.addEventListener("pointermove",function(e){if(!pts[e.pointerId])return;pts[e.pointerId]={x:e.clientX,y:e.clientY};var k=Object.keys(pts);
  if(k.length===2&&pinch){var a=pts[k[0]],b=pts[k[1]],d=Math.hypot(a.x-b.x,a.y-b.y),r=st.getBoundingClientRect();zoomAt((pinch.s*d/pinch.d)/S,(a.x+b.x)/2-r.left,(a.y+b.y)/2-r.top)}
  else if(drag){X=drag.X+(e.clientX-drag.x);Y=drag.Y+(e.clientY-drag.y);apply()}});
 function up(e){delete pts[e.pointerId];if(Object.keys(pts).length<2)pinch=null;if(!Object.keys(pts).length)drag=null}
 st.addEventListener("pointerup",up);st.addEventListener("pointercancel",up);
 window.addEventListener("resize",function(){if(!zm.hidden)fit()});
}
function apply(){var sw=st.clientWidth,sh=st.clientHeight,w=W*S,h=H*S;
 if(w<=sw)X=(sw-w)/2;else X=Math.min(0,Math.max(sw-w,X));
 if(h<=sh)Y=(sh-h)/2;else Y=Math.min(0,Math.max(sh-h,Y));
 inner.style.transform="translate("+X+"px,"+Y+"px) scale("+S+")"}
function zoomAt(f,cx,cy){var ns=Math.min(base*6,Math.max(base*.8,S*f));f=ns/S;X=cx-(cx-X)*f;Y=cy-(cy-Y)*f;S=ns;apply()}
function fit(){var sw=st.clientWidth,sh=st.clientHeight;base=Math.min(sw/W,sh/H)*.96;S=base;X=(sw-W*S)/2;Y=(sh-H*S)/2;apply()}
function show(node,title){if(!zm)build();inner.innerHTML="";var c=node.cloneNode(true);c.removeAttribute&&c.removeAttribute("id");
 Array.prototype.forEach.call(c.querySelectorAll?c.querySelectorAll(".zm-tag"):[],function(t){t.remove()});inner.appendChild(c);
 ttl.textContent=title||"크게 보기";zm.hidden=false;document.documentElement.style.overflow="hidden";
 var natural=Math.max(760,(node.querySelector&&node.querySelector("svg")&&node.querySelector("svg").viewBox&&node.querySelector("svg").viewBox.baseVal&&node.querySelector("svg").viewBox.baseVal.width)||node.scrollWidth||760);
 if(c.tagName==="IMG"){natural=Math.max(node.naturalWidth||760,320)}
 inner.style.width=natural+"px";requestAnimationFrame(function(){W=inner.offsetWidth;H=inner.offsetHeight;fit()})}
function hide(){zm.hidden=true;inner.innerHTML="";document.documentElement.style.overflow=""}
function titleOf(el){var f=el.closest("figure,.fig,.figsec,.nfig");var c=f&&f.querySelector("figcaption,.figh,h3,b");return c?c.textContent.trim().slice(0,60):""}
/* 크게 보기 표시 붙이기 */
function tag(){Array.prototype.forEach.call(document.querySelectorAll(".figbox:not([data-zm]),.nfig:not([data-zm])"),function(b){if(!b.querySelector("svg,img"))return;b.setAttribute("data-zm","1");var t=document.createElement("span");t.className="zm-tag";t.textContent="🔍 크게 보기";if(getComputedStyle(b).position==="static")b.style.position="relative";b.appendChild(t)})}
document.addEventListener("click",function(e){if(e.defaultPrevented)return;var t=e.target;if(t.closest(".zm,a,button,input,select,textarea,[data-pt],.ptnode"))return;
 var box=t.closest(".figbox,.nfig");if(box&&box.querySelector("svg,img")){e.preventDefault();show(box.querySelector("svg")||box.querySelector("img"),titleOf(box));return}
 var img=t.closest("#v-figs img,#v-notes img,#v-guide img,#v-topic img");if(img&&!img.closest(".simg")){e.preventDefault();show(img,img.alt||titleOf(img))}},false);
var mo=new MutationObserver(function(){clearTimeout(mo.t);mo.t=setTimeout(tag,120)});
function boot(){tag();mo.observe(document.body,{childList:true,subtree:true})}
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",boot);else boot();
})();
