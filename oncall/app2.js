'use strict';
/* 누가 올린 자료인지 (입력 부서 2곳) */
function upWho(){const f=t=>{const x=new Date(t);return (x.getMonth()+1)+'/'+x.getDate()+' '+pad(x.getHours())+':'+pad(x.getMinutes())};const ib=D.intBy||{};let h='인턴 당직표: <b>'+esc(ib.by||'수련교육부')+'</b>'+(ib.at?' '+f(ib.at)+' 올림':' 확정');
  try{const w=D.plan&&(D.plan[monOf(ymd(NOW()))]||null);if(D.plan)h+='</span> · <span>전공의·교수 당직표: '+(w?(w.by?'<b>'+esc(w.by)+'</b>':'올라와 있음')+(w.at&&w.at>1e12?' '+f(w.at)+' 올림':''):'이번 주 아직 없음')}catch{}return h}
function lockScreen(msg){document.body.classList.add('locked');$('#main').innerHTML='<div class="lockscr"><div class="lk">🔒</div><h2>보안 QR을 찍어 주세요</h2><p>간호스테이션에 붙은 <b>보안 QR</b>을 휴대폰 카메라나 아래 버튼으로 한 번 찍으면 당직표가 열립니다.<br>한 번 열면 이 기기에서는 다음부터 바로 보입니다.</p>'+(msg?'<p class="err">'+esc(msg)+'</p>':'')+'<button class="pri big" data-lock>📷 보안 QR 찍기</button><label class="big qrimgbtn" for="qrImg">🖼 QR 사진·캡처로 열기</label><input type="file" id="qrImg" accept="image/*" hidden><p class="hint" style="font-size:13px;margin:4px 0 0">받은 QR 사진이나 화면 캡처를 고르면 바로 열립니다.</p><p id="qrImgMsg" class="err" role="status"></p><p class="hint" style="font-size:13px">이 앱은 병동 보안 QR로만 열립니다.</p>'+(RAW?.demoKey?'<button class="linkish" id="demoOpen">미리보기 전용: 예시 QR을 찍은 것처럼 열기</button>':'')+'</div>';$('#foot').innerHTML='<span class="cred"><span class="nw">개발 김은선(나04병동Unit)</span></span>'}
function render(){if(!D)return;document.body.classList.remove('locked');document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.v===V));
  ({now:renderNow,tl:renderTl,days:renderDays,table:renderTable,search:renderSearch}[V]||renderNow)();
  $('#lockBtn').textContent=RAW?.sealed?'🔒':D.priv?(PRIV?'🔓 연락처 잠그기':'🔒 연락처 보기'):'';$('#lockBtn').title=PRIV?'이 기기에서 연락처를 다시 숨깁니다':'';$('#lockBtn').hidden=!D.priv;
  {const t=new Date(D.made);$('#foot').innerHTML='<span>자료 '+(t.getMonth()+1)+'/'+t.getDate()+' '+pad(t.getHours())+':'+pad(t.getMinutes())+' 기준</span> · <span>'+upWho()+'</span><span class="cred"><span class="nw">개발 김은선(나04병동Unit)</span></span>'}}
document.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;
  if(b.hasAttribute('data-all')){ALL=!ALL;render();return}
  if(b.dataset.calm!==undefined){if(b.dataset.calm){CALM=b.dataset.calm;render()}return}
  if(b.hasAttribute('data-mded')){MDED=true;MDTMP=mainDepts().slice();render();return}
  if(b.dataset.mdt){const d=b.dataset.mdt;MDTMP=MDTMP||[];const i=MDTMP.indexOf(d);i>=0?MDTMP.splice(i,1):MDTMP.push(d);render();return}
  if(b.hasAttribute('data-mdsave')){LS.set('mydepts',MDTMP&&MDTMP.length?JSON.stringify(MDTMP):null);MDED=false;MDTMP=null;ALL=false;render();return}
  if(b.hasAttribute('data-mdreset')){const w=$('#ward').value;LS.set('mydepts',null);if(w)LS.set('md:'+w,null);MDED=false;MDTMP=null;render();return}
  if(b.hasAttribute('data-mdx')){MDED=false;MDTMP=null;render();return}
  if(b.dataset.v){V=b.dataset.v;LS.set('view2',V);render();return}
  if(b.dataset.r){RANGE=b.dataset.r;LS.set('range',RANGE);render();return}
  if(b.dataset.tm){LS.set('tym',b.dataset.tm);render();return}
  if(b.id==='qGo'){Q=$('#q').value;renderSearch();return}
  if(b.id==='demoOpen'&&RAW?.demoKey){if(await unlock(RAW.demoKey)){LS.set('pw',RAW.demoKey);if(!$('#ward').value&&D.wards.some(w=>w.name==='가09')){$('#ward').value='가09'}render()}return}
  if(b.id==='refBtn'){b.disabled=true;b.textContent='…';await load();b.textContent='✓';setTimeout(()=>{b.textContent='⟳';b.disabled=false},1500);return}
  if(b.id==='lockBtn'&&PRIV){PRIV=null;LS.set('pw',null);if(RAW?.sealed){D=null;lockScreen('')}else render();return}
  if(b.id==='lockBtn'||b.hasAttribute('data-lock')){$('#pwMsg').textContent='';$('#pwIn').value='';$('#pwArea').hidden=!!RAW?.sealed;$('#pwOk').hidden=!!RAW?.sealed;$('#pwDlg').showModal();if(RAW?.sealed){scanStart();return}if(b.hasAttribute('data-lock'))scanStart();return}
  if(b.id==='pwCancel'){scanStop();$('#pwDlg').close();return}
  if(b.id==='scanBtn'){scanStart();return}});
$('#pwForm').addEventListener('submit',async e=>{e.preventDefault();if(RAW?.sealed)return;const pw=$('#pwIn').value;$('#pwMsg').textContent='확인 중…';if(await unlock(pw)){LS.set('pw',pw);$('#pwDlg').close();initWard();render()}else $('#pwMsg').textContent='비밀번호가 맞지 않습니다.'});
$('#ward').addEventListener('change',e=>{LS.set('ward',e.target.value);ALL=false;render()});

/* ===== 내 당직 (이름 등록 → 다음 당직·바뀐 내 당직·달력에 넣기) ===== */
const ME=()=>LS.get('me')||'';
function myCells(pid){return Object.values(D.months).flatMap(m=>m.cells).filter(c=>c[2]===pid).sort((a,b)=>a[4]<b[4]?-1:1)}
const cellKey=c=>c[0]+'|'+c[1];
function myDiff(pid){const now=ymd(NOW());const cur=myCells(pid).filter(c=>c[0]>=now);let prev=null;try{prev=JSON.parse(LS.get('mysnap')||'null')}catch{}
  if(!prev||prev.pid!==pid)return{add:[],del:[],first:true};const P=new Set(prev.k.filter(k=>k>=now)),C=new Set(cur.map(cellKey));
  return{add:cur.filter(c=>!P.has(cellKey(c))),del:[...P].filter(k=>!C.has(k)).map(k=>k.split('|')),first:false}}
function mySnap(pid){LS.set('mysnap',JSON.stringify({pid,k:myCells(pid).map(cellKey),at:Date.now()}))}
function myCard(){const pid=ME(),p=D.people[pid];
  if(!pid||!p)return '';
  const now=NOW(),L=myCells(pid),nx=L.find(c=>T(c[5])>now),on=L.find(c=>T(c[4])<=now&&now<T(c[5])),df=myDiff(pid);if(df.first)mySnap(pid);
  const ym=ymd(now).slice(0,7),cnt=L.filter(c=>c[0].startsWith(ym)&&!slotOf(c[1])?.turn).length;const sn=c=>esc(slotOf(c[1])?.name||c[1]);
  let h='<div class="card mycard"><div class="myrow"><div><b>👤 '+esc(p.n)+'</b> <span class="hint">'+esc(p.dp==='인턴'?'인턴'+(p.r?' · '+p.r:''):p.dp+(p.y&&/^\d+$/.test(p.y)?' · '+p.y+'년차':''))+'</span></div><button class="sm" data-mepick>바꾸기</button></div>';
  if(df.add.length||df.del.length){h+='<div class="mychg"><b>🔔 내 당직이 바뀌었습니다</b><ul>'+df.add.map(c=>'<li class="good">+ '+esc(fmtD(c[0]))+' '+sn(c)+' 추가</li>').join('')+df.del.map(([d,sid])=>'<li class="err">− '+esc(fmtD(d))+' '+esc(slotOf(sid)?.name||sid)+' 빠짐</li>').join('')+'</ul><button class="sm" data-meok>확인했어요</button></div>';try{navigator.vibrate?.(200)}catch{}}
  h+='<div class="mynext">'+(on?'<span class="good">지금 당직 중</span> · '+sn(on)+' · '+esc(untilTxt(on)):nx?'다음 당직 <b>'+esc(fmtD(nx[0]))+'</b> '+sn(nx)+' · '+esc(hhmm(nx[4]))+'부터':'남은 당직 없음')+'</div>'+
   '<div class="myrow"><span class="hint">이번 달 당직 '+cnt+'번</span><button class="sm" data-meics>📅 내 당직 달력에 넣기</button></div>'+(SWF?swFormHtml(pid):'<div class="myrow"><span></span><button class="sm" data-swnew>🔁 맞교환 신청</button></div>')+myCal(pid,p)+'</div>';return h}
const slTy=s=>{if(!s)return 'duty';const c=String(s.code||'');if(/^int-er/.test(s.id)||/^(D|N|3N|N3)$/.test(c))return 'er';if(/^(반|저녁)$/.test(c)||/반당직|저녁/.test(s.name))return 'half';if(s.turn)return 'day';return 'duty'};
let CALM=null;function myCal(pid,p){const ms=Object.keys(D.months).sort();if(!ms.length)return '';const t0=ymd(NOW());let ym=CALM&&ms.includes(CALM)?CALM:(ms.includes(t0.slice(0,7))?t0.slice(0,7):ms[0]);
  const y=+ym.slice(0,4),m=+ym.slice(5),first=new Date(y,m-1,1),nd=new Date(y,m,0).getDate();const L=myCells(pid).filter(c=>c[0].startsWith(ym));const lv=d=>(D.months[ym]?.gaps||[]).some(g=>g.all===false&&String(g.line).includes(p.n)&&T(g.s)<=T(d+'T12:00')&&T(d+'T12:00')<T(g.e));
  let cells='';for(let i=0;i<first.getDay();i++)cells+='<div class="cd blank"></div>';
  for(let dd=1;dd<=nd;dd++){const d=ym+'-'+pad(dd),C=L.filter(c=>c[0]===d);let ty='off',lab='OFF';if(C.length){const S2=C.map(c=>slotOf(c[1]));ty=S2.some(x=>slTy(x)==='duty')?'duty':slTy(S2[0]);lab=S2.map(x=>x?.code||(x?.turn?x.name.replace(/^MD /,'').slice(0,3):'당직')).join('·')}else if(lv(d)){ty='leave';lab='휴가'}
    cells+='<div class="cd ty-'+ty+(d===t0?' today':'')+'" title="'+esc(fmtD(d)+' '+(C.map(c=>slotOf(c[1])?.name||'').join(', ')||lab))+'"><span class="cdn '+dc(d)+'">'+dd+'</span><span class="cdl">'+esc(lab)+'</span></div>'}
  const i=ms.indexOf(ym);return '<div class="mycal"><div class="myrow"><button class="sm" data-calm="'+(ms[i-1]||'')+'"'+(i>0?'':' disabled')+' aria-label="이전 달">◀</button><b>'+y+'년 '+m+'월 내 근무</b><button class="sm" data-calm="'+(ms[i+1]||'')+'"'+(i<ms.length-1?'':' disabled')+' aria-label="다음 달">▶</button></div><div class="cdw">'+'일월화수목금토'.split('').map((w,j)=>'<span class="'+(j===0?'sun':j===6?'sat':'')+'">'+w+'</span>').join('')+'</div><div class="cdg">'+cells+'</div>'+
   '<div class="cdlg"><span><i class="ty-duty"></i>당직</span><span><i class="ty-day"></i>낮 근무</span><span><i class="ty-half"></i>반당직·저녁</span><span><i class="ty-er"></i>응급실</span><span><i class="ty-leave"></i>휴가</span><span><i class="ty-off"></i>OFF</span></div></div>'}
function mePicker(){const L=Object.entries(D.people).sort((a,b)=>(a[1].dp+a[1].n).localeCompare(b[1].dp+b[1].n,'ko'));
  $('#main').innerHTML='<div class="card"><h3 style="margin:0 0 8px">내 이름 고르기</h3><input id="meQ" type="search" placeholder="이름 또는 과" style="width:100%" aria-label="이름 검색"><div id="meList" class="melist"></div><div class="row" style="margin-top:8px"><button data-v="now">닫기</button>'+(ME()?'<button data-meclear>등록 지우기</button>':'')+'</div><p class="hint">이 기기에만 저장됩니다.</p></div>';
  const draw=()=>{const q=$('#meQ').value.replace(/\s/g,'');$('#meList').innerHTML=L.filter(([,p])=>!q||(p.n+p.dp+(p.r||'')).includes(q)).slice(0,60).map(([id,p])=>'<button class="meitem" data-meset="'+esc(id)+'"><b>'+esc(p.n)+'</b><span class="hint">'+esc(p.dp==='인턴'?'인턴'+(p.r?' · '+p.r:''):p.dp+(p.y&&/^\d+$/.test(p.y)?' · '+p.y+'년차':''))+'</span></button>').join('')||'<p class="hint">찾는 이름이 없습니다.</p>'};
  $('#meQ').addEventListener('input',draw);draw();setTimeout(()=>$('#meQ').focus(),50)}
function icsOut(pid){const p=D.people[pid],L=myCells(pid).filter(c=>!slotOf(c[1])?.turn&&c[0]>=addD(ymd(NOW()),-7));const f=s=>s.replace(/[-:]/g,'')+'00';const st=new Date().toISOString().replace(/[-:]/g,'').slice(0,15)+'Z';
  const ev=L.map(c=>['BEGIN:VEVENT','UID:'+c[0]+'-'+c[1]+'-'+pid+'@oncall.cmcbucheon','DTSTAMP:'+st,'DTSTART;TZID=Asia/Seoul:'+f(c[4]),'DTEND;TZID=Asia/Seoul:'+f(c[5]),'SUMMARY:당직 · '+(slotOf(c[1])?.name||c[1]).replace(/[,;]/g,' '),'DESCRIPTION:지금당직 Duty Now (수련교육부 확정 당직표)','END:VEVENT'].join('\r\n'));
  const tz=['BEGIN:VTIMEZONE','TZID:Asia/Seoul','BEGIN:STANDARD','DTSTART:19700101T000000','TZOFFSETFROM:+0900','TZOFFSETTO:+0900','TZNAME:KST','END:STANDARD','END:VTIMEZONE'].join('\r\n');
  const txt=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//CMC Bucheon//oncall//KO','CALSCALE:GREGORIAN','METHOD:PUBLISH','X-WR-CALNAME:내 당직',tz,...ev,'END:VCALENDAR'].join('\r\n');
  const blob=new Blob([txt],{type:'text/calendar;charset=utf-8'}),fname='내당직_'+p.n+'.ics';if(window.claude?.use){Promise.resolve(window.claude.use('downloads')).then(dl=>dl?dl.save({filename:fname,data:blob}):null).catch(()=>{});return L.length}
  const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='내당직_'+p.n+'.ics';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),5000);
  return L.length}
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!D)return;
  if(b.hasAttribute('data-mepick')){mePicker();return}
  if(b.dataset.meset){LS.set('me',b.dataset.meset);mySnap(b.dataset.meset);V='now';render();return}
  if(b.hasAttribute('data-meclear')){LS.set('me',null);LS.set('mysnap',null);V='now';render();return}
  if(b.hasAttribute('data-meok')){mySnap(ME());render();return}
  if(b.hasAttribute('data-meics')){const n=icsOut(ME());b.textContent='📅 '+n+'건 받음 — 파일을 열어 달력에 추가';setTimeout(()=>{if(b.isConnected)b.textContent='📅 내 당직 달력에 넣기'},6000);return}});

/* ===== 고도화: 응답 없음 → 다음 연락처 · 문자 · 벽걸이 · 과로 찾기 · 내선 ===== */
let OPEN_ESC=null,FIND=null,WALL=QP.get('mode')==='wall';
const extNum=n=>{n=String(n||'').trim();if(!n)return '';return /^\d{4}$/.test(n)?'032-340-'+n:n};
const extLink=(label,n)=>n?'<a class="ext" href="tel:'+esc(extNum(n).replace(/[^\d+]/g,''))+'">☎ '+esc(label)+' '+esc(n)+'</a>':'';
const deptExt=d=>D.ext?.dept?.[d]||'';
function smsHref(w,s){const t=String(w.tel||'').split(/[,\s]+/)[0].replace(/[^\d+]/g,'');if(!t)return '';const wd=$('#ward').value;const wo=D.wards.find(x=>x.name===wd);
  const body=(wd?'['+wd+(wo?.label?' '+wo.label:'')+'] ':'')+w.name+' 선생님, 환자 보고 요청드립니다. 호실: ____ / 내용: ____ 회신 부탁드립니다.';
  return 'sms:'+t+(/iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent)?'&':'?')+'body='+encodeURIComponent(body)}
function chainFor(s,now){const on=x=>curFor(x.id,now);let L;
  if(s.dept==='인턴'){const M=mainDepts();L=D.slots.filter(x=>!x.turn&&M.includes(x.dept)&&!x.prof).sort((a,b)=>M.indexOf(a.dept)-M.indexOf(b.dept)||(a.lv||1)-(b.lv||1))}
  else L=D.slots.filter(x=>x.id!==s.id&&!x.turn&&x.dept===s.dept&&((x.lv||1)>=(s.lv||1)||x.prof)).sort((a,b)=>(a.prof?1:0)-(b.prof?1:0)||(a.lv||1)-(b.lv||1));
  return L.map(x=>({s:x,c:on(x)})).filter(x=>x.c)}
function escHtml(s,now){const L=chainFor(s,now);const ex=s.dept!=='인턴'?deptExt(s.dept):'';
  return '<div class="esc"><b>다음 순서로 연락하세요</b>'+(L.length?L.map((x,i)=>{const w=who(x.c);return '<div class="escr"><span class="escn">'+(i+1)+'</span><div class="w1"><div class="g">'+esc(x.s.name)+'</div><div class="n2">'+esc(w.name)+'</div></div>'+callBtn(w)+'</div>'}).join(''):'<p class="hint" style="margin:6px 0">지금 같은 과에 다른 당직이 없습니다.</p>')+
   '<div class="escx">'+(ex?extLink(s.dept+' 의국',ex):'')+(D.ext?.edu?extLink('수련교육부',D.ext.edu):'')+'</div></div>'}
function actBtns(w,s){if(!w||!D.priv||!PRIV||!w.tel)return '';const sm=smsHref(w,s);return '<div class="acts">'+(sm?'<a class="act" href="'+esc(sm)+'">💬 문자</a>':'')+'<button class="act" data-esc="'+esc(s.id)+'" aria-expanded="'+(OPEN_ESC===s.id)+'">'+(OPEN_ESC===s.id?'닫기':'응답 없음')+'</button></div>'}
const DEPT_ALIAS={'신장내과':'내과','소화기내과':'내과','호흡기내과':'내과','순환기내과':'내과','내분비내과':'내과','감염내과':'내과','류마티스내과':'내과','혈액종양내과':'내과','알레르기내과':'내과'};
function findPanel(now){const deps=[...new Set(D.slots.filter(s=>!s.turn&&s.dept&&s.dept!=='인턴').map(s=>s.dept))].sort((a,b)=>a.localeCompare(b,'ko'));
  if(FIND===true)return '<div class="card"><div class="myrow"><b>🔎 환자 진료과 고르기</b><button class="sm" data-find="">닫기</button></div><div class="fchips">'+[...deps,...Object.keys(DEPT_ALIAS).filter(k=>deps.includes(DEPT_ALIAS[k]))].map(d=>'<button data-find="'+esc(d)+'">'+esc(d)+'</button>').join('')+'</div></div>';
  if(!FIND)return '';const dept=DEPT_ALIAS[FIND]||FIND;const L=D.slots.filter(s=>!s.turn&&s.dept===dept).sort((a,b)=>(a.prof?1:0)-(b.prof?1:0)||(a.lv||1)-(b.lv||1));
  return '<section class="card list findres"><div class="myrow"><h2 style="margin:8px 0 2px">'+esc(FIND)+(FIND!==dept?' <span class="hint">('+esc(dept)+' 당직)</span>':'')+'</h2><button class="sm" data-find="">닫기</button></div>'+(deptExt(dept)?'<div class="escx">'+extLink(dept+' 의국',deptExt(dept))+'</div>':'')+(L.map(s=>rowHtml(s,now,D.hand||30,true)).join('')||'<p class="hint">이 과 당직이 당직표에 없습니다.</p>')+'</section>'}
function setWall(on){WALL=on;document.body.classList.toggle('wall',on);if(on){V='now';try{document.documentElement.requestFullscreen?.()}catch{}}else{try{document.fullscreenElement&&document.exitFullscreen()}catch{}}render()}
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!D)return;
  if(b.dataset.esc!==undefined){OPEN_ESC=OPEN_ESC===b.dataset.esc?null:b.dataset.esc;render();return}
  if(b.dataset.find!==undefined){FIND=b.dataset.find===''?null:b.dataset.find;OPEN_ESC=null;render();if(FIND)scrollTo(0,0);return}
  if(b.id==='findBtn'){FIND=true;render();scrollTo(0,0);return}
  if(b.id==='wallBtn'){setWall(!WALL);return}});
/* 보안 QR 찍기: 앱 안에서 카메라로 QR을 읽어 열쇠 저장 (BarcodeDetector, 없으면 jsQR) */
let SC=null;
function scanStop(){if(SC){SC.on=false;SC.stream?.getTracks().forEach(t=>t.stop());SC=null}$('#scanBox').hidden=true;$('#scanBtn').hidden=false}
async function scanUse(text){let u;try{u=new URL(text)}catch{return false}const m=u.hash.match(/[#&]k=([^&]+)/);if(!m)return false;const k=decodeURIComponent(m[1]);
  if(!(await unlock(k))){$('#pwMsg').textContent='이 QR은 지금 자료와 맞지 않습니다. 새로 붙인 QR인지 확인하세요.';return true}
  LS.set('pw',k);const w=u.searchParams.get('w');if(w)QP.set('w',w);const dq=u.searchParams.get('d');if(dq){QP.set('d',dq)}if(w&&D.wards.some(x=>x.name===w)){$('#ward').value=w;LS.set('ward',w)}scanStop();$('#pwDlg').close();V='now';render();return true}
/* QR 사진·캡처(이미지 파일)로 열기 */
async function qrFromImage(file){let bmp;try{bmp=await createImageBitmap(file)}catch{return null}
  if('BarcodeDetector' in window){try{const r=await new BarcodeDetector({formats:['qr_code']}).detect(bmp);if(r[0])return r[0].rawValue}catch{}}
  if(!window.jsQR){await new Promise(r=>{const sc=document.createElement('script');sc.src='jsQR.js';sc.onload=r;sc.onerror=r;document.head.appendChild(sc)})}
  if(!window.jsQR)return null;const cv=document.createElement('canvas'),cx=cv.getContext('2d',{willReadFrequently:true});
  for(const m of [1000,1600,600,2400,400]){const sc=Math.min(1,m/Math.max(bmp.width,bmp.height));const w=Math.max(1,Math.round(bmp.width*sc)),h=Math.max(1,Math.round(bmp.height*sc));cv.width=w;cv.height=h;cx.fillStyle='#fff';cx.fillRect(0,0,w,h);cx.drawImage(bmp,0,0,w,h);const r=jsQR(cx.getImageData(0,0,w,h).data,w,h,{inversionAttempts:'attemptBoth'});if(r?.data)return r.data;if(sc===1)break}
  return null}
async function qrImgOpen(file){const say=t=>{const a=$('#qrImgMsg');if(a)a.textContent=t;const b=$('#pwMsg');if(b&&$('#pwDlg').open)b.textContent=t};say('QR을 읽는 중…');
  const txt=await qrFromImage(file);if(!txt){say('사진에서 QR을 찾지 못했습니다. QR이 잘 보이게 다시 캡처해 주세요.');return}
  const before=$('#pwMsg').textContent;if(await scanUse(txt)){const m=$('#pwMsg').textContent;if(m&&m!==before)say(m);else say('');return}
  say('지금당직 보안 QR이 아닙니다. 간호스테이션에 붙은 병동 보안 QR 사진을 골라 주세요.')}
document.addEventListener('change',e=>{const t=e.target;if((t.id==='qrImg'||t.id==='qrImg2')&&t.files?.[0]){qrImgOpen(t.files[0]);t.value=''}});
document.addEventListener('paste',e=>{if(!document.body.classList.contains('locked')&&!$('#pwDlg').open)return;const it=[...(e.clipboardData?.items||[])].find(i=>i.type.startsWith('image/'));if(!it)return;e.preventDefault();qrImgOpen(it.getAsFile())});
async function scanStart(){$('#pwMsg').textContent='';if(!navigator.mediaDevices?.getUserMedia){$('#pwMsg').textContent='이 기기에서는 카메라를 쓸 수 없습니다. 기본 카메라로 QR을 찍거나 비밀번호를 넣으세요.';return}
  try{const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:'environment'},audio:false});SC={on:true,stream};const v=$('#scanV');v.srcObject=stream;await v.play();$('#scanBox').hidden=false;$('#scanBtn').hidden=true}
  catch(e){$('#pwMsg').textContent='카메라를 열지 못했습니다. 카메라 권한을 허용하거나 비밀번호를 넣으세요.';return}
  let det=null;if('BarcodeDetector' in window){try{det=new BarcodeDetector({formats:['qr_code']})}catch{}}
  if(!det&&!window.jsQR){await new Promise(r=>{const sc=document.createElement('script');sc.src='jsQR.js';sc.onload=r;sc.onerror=r;document.head.appendChild(sc)})}
  const cv=document.createElement('canvas'),cx=cv.getContext('2d',{willReadFrequently:true}),v=$('#scanV');
  const tick=async()=>{if(!SC?.on)return;try{if(v.readyState>=2){let txt=null;
      if(det){const r=await det.detect(v);if(r[0])txt=r[0].rawValue}
      else if(window.jsQR){const w=Math.min(640,v.videoWidth),h=Math.round(v.videoHeight*w/v.videoWidth);cv.width=w;cv.height=h;cx.drawImage(v,0,0,w,h);const r=jsQR(cx.getImageData(0,0,w,h).data,w,h);if(r)txt=r.data}
      if(txt&&await scanUse(txt))return}}catch{}setTimeout(tick,200)};tick()}
$('#pwDlg').addEventListener('close',scanStop);
/* 말로 찾기: 병동·과·이름을 말하면 검색 */
(()=>{const SR=window.SpeechRecognition||window.webkitSpeechRecognition;const m=$('#mic');if(!SR){m.hidden=true;return}let rec=null;
  m.addEventListener('click',()=>{if(rec){rec.stop();return}rec=new SR();rec.lang='ko-KR';rec.interimResults=false;m.classList.add('on');m.textContent='…';
    rec.onresult=e=>{const t=e.results[0][0].transcript.replace(/[.?!]/g,'').trim();const ws=D?D.wards.map(w=>w.name):[];const wd=ws.find(w=>t.replace(/\s/g,'').includes(w.replace(/\s/g,'')));
      if(wd){$('#ward').value=wd;LS.set('ward',wd);V='now'}else{Q=t.replace(/(당직|의사|찾아\s*줘|누구|지금|좀|알려\s*줘|전화|번호)/g,' ').replace(/\s+/g,' ').trim();V='search'}render()};
    rec.onend=()=>{rec=null;m.classList.remove('on');m.textContent='🎤'};rec.onerror=rec.onend;try{rec.start()}catch{rec.onend()}})})();
if(WALL){document.body.classList.add('wall');V='now'}
load();setInterval(()=>{if(D&&(V==='now'||V==='tl')&&!$('#pwDlg').open)render()},30000);setInterval(()=>{if(!document.hidden)load()},120000);
/* 병동 태블릿: 지금 당직 화면을 켜 두면 화면이 꺼지지 않게 (지원 기기만) */
let WL=null;async function wake(){try{if('wakeLock' in navigator&&!document.hidden&&!WL){WL=await navigator.wakeLock.request('screen');WL.addEventListener('release',()=>{WL=null})}}catch{}}document.addEventListener('click',wake,{once:true});
document.addEventListener('visibilitychange',()=>{if(!document.hidden){load();WL=null;wake()}});
if('serviceWorker' in navigator&&!/claude|usercontent/.test(location.host))navigator.serviceWorker.register('sw.js').catch(()=>{});
document.addEventListener('toggle',e=>{if(e.target.classList?.contains('morebox'))try{LS.set('moreOpen',e.target.open?'1':'0')}catch{}},true);

/* ===== 당직 맞교환 신청 (서버 없이 링크로) ===== */
let SWF=null,SWLINK='';
const b64u=o=>btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(o)))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
const ub64u=t=>{try{t=t.replace(/-/g,'+').replace(/_/g,'/');while(t.length%4)t+='=';return JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(t),c=>c.charCodeAt(0))))}catch{return null}};
const allCells=()=>Object.values(D.months).flatMap(m=>m.cells);
const cellAt=(d,sid)=>allCells().find(c=>c[0]===d&&c[1]===sid);
const pn=id=>D.people[id]?.n||'?';const sname=id=>(slotOf(id)?.name||id).replace(/^인턴\s*/,'인턴 ');
function swFormHtml(pid){const today=ymd(NOW()),mine=myCells(pid).filter(c=>c[0]>=today&&!slotOf(c[1])?.turn);const f=SWF;if(!mine.length)return '<div class="swbox"><p class="hint">앞으로 남은 내 당직이 없습니다.</p><button class="sm" data-swx>닫기</button></div>';
  const a=f.a||(mine[0][0]+'|'+mine[0][1]),[ad,as]=a.split('|');const mates=[...new Set(allCells().filter(c=>c[1]===as&&c[2]&&c[2]!==pid).map(c=>c[2]))].sort((x,y)=>pn(x).localeCompare(pn(y),'ko'));
  const to=f.to&&mates.includes(f.to)?f.to:'';const theirs=to?allCells().filter(c=>c[1]===as&&c[2]===to&&c[0]>=today&&c[0]!==ad).sort((x,y)=>x[0]<y[0]?-1:1):[];
  return '<div class="swbox"><b>🔁 맞교환 신청</b><label>내 당직<select data-swk="a">'+mine.map(c=>'<option value="'+c[0]+'|'+c[1]+'"'+(c[0]+'|'+c[1]===a?' selected':'')+'>'+esc(fmtD(c[0]))+' · '+esc(sname(c[1]))+'</option>').join('')+'</select></label>'+
   '<label>바꿀 상대<select data-swk="to"><option value="">고르세요</option>'+mates.map(id=>'<option value="'+esc(id)+'"'+(id===to?' selected':'')+'>'+esc(pn(id))+'</option>').join('')+'</select></label>'+
   (to?'<label>대신 받을 상대 당직<select data-swk="b"><option value="">없음 — 상대가 대신 서 주기</option>'+theirs.map(c=>'<option value="'+c[0]+'"'+(f.b===c[0]?' selected':'')+'>'+esc(fmtD(c[0]))+'</option>').join('')+'</select></label>':'')+
   '<label>사유<input data-swk="why" value="'+esc(f.why||'')+'" maxlength="60" placeholder="예: 학회 참석"></label>'+
   '<div class="row"><button class="pri sm" data-swmake'+(to?'':' disabled')+'>신청 링크 만들기</button><button class="sm" data-swx>닫기</button></div>'+
   (SWLINK?'<div class="swlink"><p class="hint">아래 링크를 <b>'+esc(pn(to))+'</b>님에게 보내세요. 상대가 동의하면 수련교육부로 가는 링크가 만들어집니다. 이름·전화번호는 링크에 들어가지 않습니다.</p><input readonly value="'+esc(SWLINK)+'" aria-label="신청 링크"><div class="row"><button class="sm" data-swcopy>📋 복사</button>'+(navigator.share?'<button class="sm" data-swshare>공유</button>':'')+'</div></div>':'')+'</div>'}
function swIncomingHtml(){const q=QP.get('sw');if(!q||!D)return '';const P=ub64u(q);if(!P||P.t!=='swap')return '<div class="card swin"><b>맞교환 링크를 읽지 못했습니다.</b></div>';
  const ca=cellAt(P.a.d,P.a.s),cb=P.b?cellAt(P.b.d,P.a.s):null,valid=ca&&ca[2]===P.a.p&&(!P.b||(cb&&cb[2]===P.to));
  let h='<div class="card swin"><b>🔁 맞교환 요청</b><p><b>'+esc(pn(P.a.p))+'</b>님이 <b>'+esc(pn(P.to))+'</b>님께 요청했습니다.</p><ul><li>'+esc(fmtD(P.a.d))+' '+esc(sname(P.a.s))+' — '+esc(pn(P.a.p))+' → <b>'+esc(pn(P.to))+'</b></li>'+(P.b?'<li>'+esc(fmtD(P.b.d))+' '+esc(sname(P.a.s))+' — '+esc(pn(P.to))+' → <b>'+esc(pn(P.a.p))+'</b></li>':'<li class="hint">대신 받는 당직 없음 (대신 서 주기)</li>')+'</ul>'+(P.why?'<p class="hint">사유: '+esc(P.why)+'</p>':'');
  if(!valid)return h+'<p class="err">당직표가 그 사이 바뀌어 이 요청은 쓸 수 없습니다. 다시 신청해 주세요.</p></div>';
  if(ME()&&ME()!==P.to)h+='<p class="hint">이 요청은 '+esc(pn(P.to))+'님에게 온 것입니다.</p>';
  if(SWLINK)return h+'<div class="swlink"><p class="hint">아래 링크를 <b>수련교육부</b>에 보내 주세요. 수련교육부가 승인하면 당직표에 반영됩니다.</p><input readonly value="'+esc(SWLINK)+'" aria-label="수련교육부로 보낼 링크"><div class="row"><button class="sm" data-swcopy>📋 복사</button>'+(navigator.share?'<button class="sm" data-swshare>공유</button>':'')+'<button class="sm" data-swdone>닫기</button></div></div></div>';
  return h+'<div class="row"><button class="pri" data-swok>동의 — 수련교육부에 보낼 링크 만들기</button><button data-swno>거절</button></div></div>'}
function swClearQ(){const u=new URL(location.href);u.searchParams.delete('sw');history.replaceState(null,'',u.pathname+u.search+u.hash);QP.delete('sw')}
document.addEventListener('change',e=>{const t=e.target;if(!t.dataset?.swk||!SWF)return;SWF[t.dataset.swk]=t.value;if(t.dataset.swk==='a'){SWF.to='';SWF.b=''}if(t.dataset.swk==='to')SWF.b='';SWLINK='';if(t.dataset.swk!=='why')render()});
document.addEventListener('input',e=>{const t=e.target;if(t.dataset?.swk==='why'&&SWF)SWF.why=t.value});
document.addEventListener('click',async e=>{const b=e.target.closest('[data-swnew],[data-swx],[data-swmake],[data-swcopy],[data-swshare],[data-swok],[data-swno],[data-swdone]');if(!b)return;
  if(b.hasAttribute('data-swnew')){SWF={};SWLINK='';render();return}
  if(b.hasAttribute('data-swx')){SWF=null;SWLINK='';render();return}
  if(b.hasAttribute('data-swmake')){const f=SWF,me=ME(),today=ymd(NOW()),mine=myCells(me).filter(c=>c[0]>=today&&!slotOf(c[1])?.turn);const a=f.a||(mine[0][0]+'|'+mine[0][1]),[ad,as]=a.split('|');if(!f.to)return;
    const P={t:'swap',v:1,a:{d:ad,s:as,p:me},to:f.to,b:f.b?{d:f.b}:null,why:(f.why||'').slice(0,60),at:Date.now()};SWLINK=location.origin+location.pathname+'?sw='+b64u(P);render();return}
  if(b.hasAttribute('data-swcopy')){try{await navigator.clipboard.writeText(SWLINK);b.textContent='✓ 복사됨'}catch{const i=b.closest('.swlink')?.querySelector('input');i?.select();document.execCommand?.('copy');b.textContent='✓ 복사됨'}return}
  if(b.hasAttribute('data-swshare')){try{await navigator.share({title:'지금당직 맞교환',url:SWLINK})}catch{}return}
  if(b.hasAttribute('data-swok')){const P=ub64u(QP.get('sw'));if(!P)return;const Q={...P,ok:1,okAt:Date.now()};SWLINK=location.origin+location.pathname.replace(/oncall\/?[^/]*$/,'oncall-admin/')+'#swap='+b64u(Q);render();return}
  if(b.hasAttribute('data-swno')){swClearQ();SWLINK='';alert('거절했습니다. 신청한 분께 직접 알려 주세요.');render();return}
  if(b.hasAttribute('data-swdone')){swClearQ();SWLINK='';render();return}});

document.addEventListener('click',e=>{const b=e.target.closest('[data-tlr],[data-tld],[data-tli]');if(!b)return;
  if(b.dataset.tlr){TLR=b.dataset.tlr;LS.set('tlr',TLR);TLD=0;TLI='';render();return}
  if(b.dataset.tld!==undefined){TLD=b.dataset.tld==='0'?0:TLD+(+b.dataset.tld);TLI='';render();return}
  if(b.dataset.tli){TLI=b.dataset.tli;const p=document.querySelector('.tlinfo');if(p)p.textContent=TLI}});

/* 화면 밝기: 자동(기기 설정) → 어둡게 → 밝게 */
function themeIcon(){const t=document.documentElement.dataset.theme||'auto',b=document.getElementById('themeBtn');if(b){b.textContent={auto:'🌓',dark:'🌙',light:'☀️'}[t];b.title='화면 밝기: '+{auto:'기기 설정 따라',dark:'어둡게',light:'밝게'}[t]+' (누르면 바뀜)'}}
document.addEventListener('click',e=>{if(!e.target.closest('#themeBtn'))return;const cur=document.documentElement.dataset.theme||'auto',nx={auto:'dark',dark:'light',light:'auto'}[cur];if(nx==='auto')delete document.documentElement.dataset.theme;else document.documentElement.dataset.theme=nx;LS.set('theme',nx==='auto'?null:nx);themeIcon()});
themeIcon();

/* ===== 진료과 풀네임 + 과별 색 표시 (화면 글자만 바꿈 · 저장 자료는 그대로) ===== */
const FULLD={MD:'내과',IM:'내과',HM:'내과',GS:'외과',GY:'산부인과',OG:'산부인과',OBGY:'산부인과',PD:'소아청소년과',PED:'소아청소년과',OS:'정형외과',NS:'신경외과',NU:'신경과',NR:'신경과',UR:'비뇨의학과',GU:'비뇨의학과',ET:'이비인후과',ENT:'이비인후과',OL:'이비인후과',CS:'흉부외과',TS:'흉부외과',RM:'재활의학과',AN:'마취통증의학과',PS:'성형외과',EY:'안과',OP:'안과',DM:'피부과',DE:'피부과',ER:'응급실',EM:'응급의학과',OR:'수술실',ICU:'중환자실',FM:'가정의학과',NP:'정신건강의학과',PY:'정신건강의학과',RO:'방사선종양학과'};
const DCOL={'내과':'md','외과':'gs','산부인과':'gy','소아청소년과':'pd','정형외과':'os','신경외과':'ns','신경과':'ns','비뇨의학과':'ur','이비인후과':'ent','흉부외과':'cs','재활의학과':'rm','마취통증의학과':'an','성형외과':'ps','안과':'ey','피부과':'dm','응급실':'er','응급의학과':'er','수술실':'an','중환자실':'icu','가정의학과':'etc','정신건강의학과':'etc','방사선종양학과':'etc'};
const _DN=Object.keys(DCOL).sort((a,b)=>b.length-a.length).join('|');
const _RE=new RegExp('(?<![A-Za-z])('+Object.keys(FULLD).sort((a,b)=>b.length-a.length).join('|')+')(?![A-Za-z])|(?<![가-힣])('+_DN+')(?![가-힣])','g');
const WKO={'Back-up':'백업','back-up':'백업','Backup':'백업','MSICU':'내과계 중환자실','NSICU':'신경계 중환자실','SICU':'외과계 중환자실','Dressing':'드레싱','dressing':'드레싱','Chemoport':'케모포트','chemoport':'케모포트','L-tube':'콧줄(L-tube)','ABGA':'동맥혈 가스검사(ABGA)','Needling':'니들링','keep':'유지','Keep':'유지','call':'콜','Call':'콜','Day':'주간','Evening':'저녁','Night':'야간','N3':'야간3','3N':'야간3','OFF':'쉼','Off':'쉼'};
const _WRE=new RegExp('(?<![A-Za-z0-9-])('+Object.keys(WKO).sort((a,b)=>b.length-a.length).map(k=>k.replace(/[-]/g,'\\-')).join('|')+')(?![A-Za-z0-9-])','g');
const wordKo=t=>t.replace(_WRE,m=>WKO[m]);
function fullTxt(t){return t.replace(new RegExp('(?<![A-Za-z])('+Object.keys(FULLD).join('|')+')(?![A-Za-z])','g'),m=>FULLD[m])}
function fullDom(root){if(!root)return;const W=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,{acceptNode:n=>{const p=n.parentElement;if(!p||p.closest('script,style,textarea,input,.dpn,.nofd'))return NodeFilter.FILTER_REJECT;if(p.closest('select,option'))return /[A-Za-z]{2}/.test(n.data)?NodeFilter.FILTER_ACCEPT:NodeFilter.FILTER_REJECT;_RE.lastIndex=0;_WRE.lastIndex=0;return (_RE.test(n.data)||_WRE.test(n.data))?NodeFilter.FILTER_ACCEPT:NodeFilter.FILTER_REJECT}});
  const L=[];while(W.nextNode())L.push(W.currentNode);
  for(const n of L){if(n.parentElement.closest('select,option')){n.data=wordKo(fullTxt(n.data));continue}{const w=wordKo(n.data);if(w!==n.data)n.data=w}_RE.lastIndex=0;if(!_RE.test(n.data))continue;
    const f=document.createDocumentFragment();let i=0;_RE.lastIndex=0;let m;const s=n.data;
    while((m=_RE.exec(s))){if(m.index>i)f.append(s.slice(i,m.index));const nm=m[1]?FULLD[m[1]]:m[2];const e=document.createElement('span');const blk=n.parentElement;const plain=blk.closest('.m,.hint,.wnote,.tlb,.thty,.mtx .wnote')||blk.querySelector('.dpn.dc')||f.querySelector('.dpn.dc');e.className='dpn'+(plain?'':' dc dc-'+(DCOL[nm]||'etc'));e.textContent=nm;if(m[1])e.title=m[1];f.append(e);i=m.index+m[0].length}
    if(i<s.length)f.append(s.slice(i));n.replaceWith(f)}}
{let busy=false;const run=()=>{if(busy)return;busy=true;try{fullDom($('#main'));fullDom($('#ward'))}finally{busy=false}};
 new MutationObserver(()=>{if(!busy)queueMicrotask(run)}).observe($('#main'),{childList:true,subtree:true});run()}

/* ===== 바뀐 칸 · 빈 당직 경고 · 글자 크게 · 내 당직 달력 바로가기 ===== */
function chgAll(){return Object.values(D?.months||{}).flatMap(m=>m.chg||[])}
function chgMapV(){const m={};for(const c of chgAll())m[c[0]+'|'+c[1]]=c;return m}
function chgBox(){const t0=addD(ymd(NOW()),-1),ids=new Set(wardSlots().map(s=>s.id)),since=Date.now()-7*864e5;
  const L=chgAll().filter(c=>c[0]>=t0&&ids.has(c[1])&&c[4]>=since).sort((a,b)=>a[0]<b[0]?-1:1);if(!L.length)return '';
  const seen=+(LS.get('chgseen')||0),fresh=L.some(c=>c[4]>seen);
  return '<details class="card chgbox'+(fresh?' fresh':'')+'"'+(fresh?' open':'')+'><summary>🔔 최근 바뀐 당직 <b>'+L.length+'건</b>'+(fresh?' <span class="newb">새로 바뀜</span>':'')+'</summary><ul>'+L.slice(0,20).map(c=>'<li><span class="num">'+esc(fmtD(c[0]))+'</span> '+esc(plain(slotOf(c[1])?.name||c[1]))+': <s>'+esc(c[2]||'빈칸')+'</s> → <b>'+esc(c[3]||'빈칸')+'</b></li>').join('')+'</ul>'+(fresh?'<button class="sm" data-chgok>확인했어요</button>':'')+'</details>'}
function gapWarn(){const now=NOW(),night=ymd(now.getHours()<7?new Date(now.getTime()-864e5):now);const m=monthOf(night);if(!m)return '';const isWE=d=>!!D.hol[d]||[0,6].includes(pd(d).getDay());
  const days=[...new Set(m.cells.map(c=>c[0]))];const L=[];
  for(const s of wardSlots()){if(s.turn||s.prof)continue;if(m.cells.some(c=>c[0]===night&&c[1]===s.id))continue;
    const same=days.filter(d=>d!==night&&isWE(d)===isWE(night));const on=same.filter(d=>m.cells.some(c=>c[0]===d&&c[1]===s.id)).length;
    if(!(same.length&&on/same.length>=.8))continue;const ref=m.cells.find(c=>c[1]===s.id&&isWE(c[0])===isWE(night));if(!ref)continue;
    const off=x=>+T(x)-+pd(ref[0]);const a0=+pd(night)+off(ref[4]),a1=+pd(night)+off(ref[5]);if(a1<=+now||a0>=+now+12*3600e3)continue;
    L.push(plain(s.name)+' ('+hhmm(ref[4])+'~'+(ref[5].slice(0,10)!==ref[4].slice(0,10)?'익일 ':'')+hhmm(ref[5])+')')}
  if(!L.length)return '';const g=(m.gaps||[]).filter(x=>x.all!==false&&T(x.s)<=T(night+'T20:00')&&T(night+'T20:00')<T(x.e)).map(x=>x.line);
  return '<div class="gapw" role="alert"><b>⚠ 지금부터 12시간 안에 비어 있는 당직</b><div>'+L.map(esc).join(' · ')+'</div><small>'+(g.length?'당직표 안내: '+esc(g.join(' / ')):'평소에는 있는 당직인데 오늘은 비어 있습니다. 과 의국이나 수련교육부에 확인하세요.')+'</small></div>'}
function bigSet(on){document.documentElement.classList.toggle('big',on);LS.set('big',on?'1':null)}
if(LS.get('big'))document.documentElement.classList.add('big');
document.addEventListener('click',e=>{const b=e.target.closest('[data-chgok],[data-big],[data-calgo]');if(!b)return;
  if(b.hasAttribute('data-chgok')){LS.set('chgseen',String(Date.now()));render();return}
  if(b.hasAttribute('data-big')){bigSet(!document.documentElement.classList.contains('big'));render();return}
  if(b.hasAttribute('data-calgo')){if(ME()&&D.people[ME()]){const n=icsOut(ME());b.textContent=n?'📅 '+n+'개 당직을 달력 파일로 받았습니다':'📅 남은 당직이 없습니다'}else mePicker();return}});
/* 화면마다 끼워 넣기 */
{const _r=render;render=function(){_r.apply(this,arguments);try{if(!D)return;const M=$('#main');if(!M)return;
  if(V==='tl'||V==='now'){const top=gapWarn()+chgBox();if(top){const ref=M.querySelector('.tnstrip,.tlbar,.nowline');ref?ref.insertAdjacentHTML('beforebegin',top):M.insertAdjacentHTML('afterbegin',top)}}
  if(V==='table'&&!M.querySelector('[data-calgo]'))M.insertAdjacentHTML('afterbegin','<div class="calgo"><button class="sm" data-calgo>📅 내 당직을 휴대폰 달력에 넣기</button><span class="hint">전공의·인턴 본인용 — 이름을 한 번 고르면 됩니다</span></div>');
  const mb=M.querySelector('.mbtns');if(mb&&!mb.querySelector('[data-big]'))mb.insertAdjacentHTML('beforeend','<button class="sm" data-big aria-pressed="'+document.documentElement.classList.contains('big')+'">🔠 글자 '+(document.documentElement.classList.contains('big')?'보통으로':'크게')+'</button>');
  const CM=chgMapV();if(Object.keys(CM).length){
    M.querySelectorAll('table td[data-k],.tlb[data-k]').forEach(x=>{const c=CM[x.dataset.k];if(c){x.classList.add('chgd');x.title='바뀜: '+(c[2]||'빈칸')+' → '+(c[3]||'빈칸')}})}}catch(x){console.warn(x)}}}

/* 당직표 보기 방식 조작 */
document.addEventListener('click',e=>{const b=e.target.closest('[data-tmode],[data-tday],[data-texp]');if(!b)return;
  if(b.dataset.tmode){TMODE=b.dataset.tmode;LS.set('tmode',TMODE);TCELL=null;render();return}
  if(b.dataset.tday!==undefined){const n=+b.dataset.tday;if(n===0)TDAY=ymd(NOW());else{const nd=addD(TDAY||ymd(NOW()),n);if(!monthOf(nd)){return}TDAY=nd}LS.set('tym',TDAY.slice(0,7));render();return}
  if(b.dataset.texp){TCELL=b.dataset.texp;const x=$('#tExp');if(x){x.innerHTML=tExplain(TCELL);document.querySelectorAll('td.sel').forEach(t=>t.classList.remove('sel'));b.classList.add('sel');x.scrollIntoView({block:'nearest',behavior:'smooth'})}return}});
document.addEventListener('change',e=>{if(e.target.id==='tPid'){TPID=e.target.value;LS.set('tpid',TPID);render()}});

/* ===== 새 첫 화면 「지금」: 답만 크게 · 질문으로 찾기 · 나머지는 접기 ===== */
const HF={tl:LS.get('hf_tl')!=='0',all:false};
if(V==='tl'){V='now';if(QP.get('v')==='tl')HF.tl=true}if(V==='days')V='table';
let ASKW=null;
function homeCards(now,ward,only){let h='';
  for(const k of CATS){const cur=catNow(now,ward,k);if(!cur.length)continue;const names=[...new Set(cur.map(x=>x.w.name))];const first=cur[0];
    let end=new Date(Math.min(...cur.map(x=>+T(x.r[1])))),nxt=null;
    for(let hop=0;hop<4;hop++){const nn=catNow(new Date(end.getTime()+60000),ward,k);if(!nn.length)break;const nm=[...new Set(nn.map(x=>x.w.name))];if(nm.join()===names.join()){end=new Date(Math.min(...nn.map(x=>+T(x.r[1]))));continue}nxt={names:nm,at:end};break}
    h+='<div class="hmc"><small>'+esc(first.lab)+'는 <i class="rb int nofd">인턴</i></small><b>'+names.map(esc).join(' · ')+'</b><span>'+esc(tTxt(isoOf(end)))+'까지'+(nxt?' · 그다음 <em>'+nxt.names.map(esc).join(' · ')+'</em>':'')+'</span>'+(names.length===1?statusChips(first.pid,first.sid,+end,now,ward):'')+cur.map(x=>callBtn(x.w)).filter((v,i,a)=>v&&a.indexOf(v)===i).join('')+'</div>'}
  if(only)return h;
  const M=mainDepts(),res=wardSlots().filter(s=>s.dept!=='인턴'&&!s.prof&&M.includes(s.dept)).sort((a,b)=>M.indexOf(a.dept)-M.indexOf(b.dept));
  for(const s of res){const c=curFor(s.id,now),w=c&&who(c);h+='<div class="hmc dept"><small>'+esc(s.name.replace(/\s*당직$/,''))+' 당직은 <i class="rb res nofd">전공의</i></small>'+(w?'<b>'+esc(w.name)+'</b><span>'+esc(tTxt(c[5]))+'까지</span>'+(callBtn(w)||''):'<b class="off">낮에는 과 담당 의사</b><span>당직 시간이 되면 이름이 나옵니다</span>')+'</div>'}
  return h}
function homeAsk(now){const deps=[...new Set(D.slots.filter(s=>!s.turn&&s.dept&&s.dept!=='인턴').map(s=>s.dept))].sort((a,b)=>a.localeCompare(b,'ko'));if(!deps.filter(d=>d!=='기타').length){const W=D.wards.filter(w=>w.name!==$('#ward').value);if(!W.length)return '';
    let h='<section class="card hq"><h2>다른 병동·부서 환자인가요? <span class="hint">누르면 그곳에서 지금 부를 사람이 나옵니다</span></h2><div class="fchips">'+W.map(w=>'<button data-askw="'+esc(w.name)+'" aria-pressed="'+(ASKW===w.name)+'">'+esc(w.name)+'</button>').join('')+'</div></section>';
    if(ASKW){const c=homeCards(now,ASKW,true);h+='<section class="hm ans" id="hAns"><h2 class="hmh">지금 '+esc(ASKW)+'에서 부를 사람 <button class="sm" data-askw="" style="float:right">닫기</button></h2>'+(c||'<p class="hint" style="margin:0">지금은 표시할 인턴 당직이 없습니다. 각 과 담당 의사에게 연락하세요.</p>')+'</section>'}
    return h}
  let h='<section class="card hq"><h2>다른 과 환자인가요? <span class="hint">과를 누르면 지금 부를 사람이 나옵니다</span></h2><div class="fchips">'+deps.map(d=>'<button data-find="'+esc(d)+'" aria-pressed="'+(FIND===d)+'">'+esc(d)+'</button>').join('')+'</div></section>';
  if(FIND&&FIND!==true){const dept=DEPT_ALIAS[FIND]||FIND;const L=D.slots.filter(s=>!s.turn&&s.dept===dept&&!s.prof).sort((a,b)=>(a.lv||1)-(b.lv||1));const on=L.map(s=>({s,c:curFor(s.id,now)})).find(x=>x.c);
    h+='<div class="hmc ans" id="hAns"><small>지금 '+esc(dept)+' 환자는</small>'+(on?'<b>'+esc(who(on.c).name)+'</b><span>'+esc(plain(on.s.name))+' · '+esc(tTxt(on.c[5]))+'까지</span>'+(callBtn(who(on.c))||''):'<b class="off">과 담당 의사에게</b><span>지금은 당직 시간이 아닙니다'+(deptExt(dept)?' · '+esc(dept)+' 의국으로 연락하세요':'')+'</span>')+'</div>'+findPanel(now)}
  return h}
{const _rn=renderNow;renderNow=function(){const ward=$('#ward').value;if(WALL||QUICK||MDED||!ward||ALL)return _rn();
  const now=NOW();const f0=FIND;FIND=null;_rn();FIND=f0;const old=$('#main').innerHTML;const wo=D.wards.find(x=>x.name===ward);
  const cards=homeCards(now,ward);const b=new Date(now);if(now.getHours()<7)b.setDate(b.getDate()-1);b.setHours(7,0,0,0);
  let h=(typeof swIncomingHtml==='function'?swIncomingHtml():'')+(OFF?'<div class="banner">인터넷 연결이 끊겨 마지막으로 받은 당직표로 보여 줍니다.</div>':'');
  h+='<div class="nowline hmtop"><b>'+esc(ward+(wo?.label?' · '+wo.label:''))+'</b><span>'+esc(fmtD(ymd(now)))+' '+pad(now.getHours())+':'+pad(now.getMinutes())+' 기준</span></div>';
  for(const g of gapsNow(now))if(g.all!==false)h+='<div class="banner">지금 인턴 공백 · '+esc(g.line)+'</div>';
  if(!mainDepts().length)h+=mainBar();
  h+=cards?'<section class="hm" aria-label="지금 부를 사람"><h2 class="hmh">지금 부를 사람</h2>'+cards+'</section>':'<div class="card hint">이 병동에 지금 표시할 당직이 없습니다. 아래 「다른 과 환자인가요?」에서 과를 골라 보세요.</div>';
  h+='<details class="hfold" data-hf="tl"'+(HF.tl?' open':'')+'><summary>🕒 시간대별 흐름 <span class="hint">빨간 줄이 지금</span></summary>'+(HF.tl?tlBar(now)+tlHtml():'')+'</details>';
  h+=homeAsk(now)+myCard();
  h+='<details class="hfold" data-hf="all"'+(HF.all?' open':'')+'><summary>📋 전체 당직 목록 · 진료과 설정</summary><div class="oldnow">'+old+'</div></details>';
  h+='<p class="hhelp"><button class="sm" data-onb>❓ 사용법 보기</button>'+(D.plan?' <button class="sm" data-bmpick>🖼 보는 방식 · 먼저 볼 과</button>':'')+'</p>';
  $('#main').innerHTML=h}}
document.addEventListener('toggle',e=>{const k=e.target.dataset?.hf;if(!k)return;const was=HF[k];HF[k]=e.target.open;if(k==='tl'){LS.set('hf_tl',HF.tl?'1':'0');if(HF.tl&&!was)render()}},true);
document.addEventListener('click',e=>{if(e.target.closest('[data-find]')&&V==='now')setTimeout(()=>$('#hAns')?.scrollIntoView({block:'center',behavior:'smooth'}),30)});
/* 처음 쓰는 사람 안내 (3단계) */
function onbShow(){let d=$('#onbDlg');if(!d){d=document.createElement('dialog');d.id='onbDlg';d.className='onb';document.body.append(d)}
  d.innerHTML='<form method="dialog"><h2>지금당직 사용법</h2><ol><li><b>병동 고르기</b><span>맨 위에서 우리 병동을 고릅니다. 한 번만 하면 기억합니다.</span></li><li><b>큰 이름이 지금 부를 사람</b><span>「내과 환자는 ○○○」처럼 환자에 따라 부를 사람이 크게 나옵니다. 교대 시간이 되면 저절로 바뀝니다.</span></li><li><b>다른 과·다른 날은 아래에서</b><span>다른 과 환자는 과 이름을 누르고, 내일·이번 주는 「일정」, 이름으로는 「찾기」를 누릅니다.</span></li></ol><button class="pri" value="ok">시작하기</button></form>';
  d.showModal();LS.set('onb','1')}
document.addEventListener('click',e=>{if(e.target.closest('[data-onb]'))onbShow()});
{const _r2=render;let done=false;render=function(){_r2.apply(this,arguments);if(!done&&D&&!WALL&&!QUICK&&!LS.get('onb')&&!document.body.classList.contains('locked')){done=true;setTimeout(onbShow,300)}}}

document.addEventListener('click',e=>{const b=e.target.closest('[data-askw]');if(!b)return;ASKW=b.dataset.askw===ASKW?null:(b.dataset.askw||null);render();setTimeout(()=>$('#hAns')?.scrollIntoView({block:'center',behavior:'smooth'}),30)});

function tlBar(now){const[t0]=tlRange(now);const lab={day:'07~익일 07','12h':'지금 12시간','24h':'지금 24시간','3d':'3일'};
  return '<div class="tlbar"><div class="seg" role="group" aria-label="타임라인 범위">'+['day','12h','24h','3d'].map(k=>'<button type="button" data-tlr="'+k+'" aria-pressed="'+(TLR===k)+'">'+lab[k]+'</button>').join('')+'</div>'+((TLR==='day'||TLR==='3d')?'<div class="tlnav"><button type="button" class="sm" data-tld="-1" aria-label="하루 앞">◀</button><b>'+esc(fmtD(ymd(new Date(t0))))+' 07:00</b><button type="button" class="sm" data-tld="1" aria-label="하루 뒤">▶</button>'+(TLD?'<button type="button" class="sm" data-tld="0">오늘</button>':'')+'</div>':'')+'</div>'}

/* ===== 전공의·교수 과별 당직 (기획팀 주간 당직진료운영계획) ===== */
let ASKD=null,PLOC=LS.get('ploc')||'';
const PLB={ward:'병동',er:'응급실',icu:'중환자실',cpr:'CPR'};
const monOf=d=>{const x=pd(d);return addD(d,-((x.getDay()+6)%7))};
const wardLoc=()=>{const w=$('#ward')?.value||'';return /중환자|ICU/i.test(w)?'icu':/응급|ER/i.test(w)?'er':'ward'};
const mmTxt=m=>{const d=Math.floor(m/1440),h=Math.floor((m%1440)/60),n=m%60;return (d?'익일 ':'')+pad(h)+':'+pad(n)};
function planRowsOn(loc,day){const w=D.plan?.[monOf(day)];if(!w)return null;const di=(pd(day).getDay()+6)%7;return (w.sh[loc]||[]).map(r=>({r,segs:r.c[di]||[]})).filter(x=>x.segs.length)}
/* 지금(when) 그 과에서 부를 사람 */
function planAt(loc,when){const day=ymd(when),m=when.getHours()*60+when.getMinutes(),G=new Map();let has=false;
  for(const[dd,off]of[[day,0],[addD(day,-1),1440]]){const L=planRowsOn(loc,dd);if(!L)continue;has=true;for(const{r,segs}of L){const key=(r.g?r.g+' · ':'')+r.d;if(!G.has(key))G.set(key,{d:r.d,ds:r.ds,k:r.k,n:'',on:[],info:[]});const g=G.get(key);if(r.n)g.n=r.n;
    for(const q of segs){if(q.s==null){if(!off&&!g.info.includes(q.t))g.info.push(q.t)}else if(q.s<=m+off&&m+off<q.e)g.on.push({t:q.t,b:r.b,end:new Date(pd(dd).getTime()+q.e*60000)})}}}
  return has?G:null}
const KINDKO=k=>/킵/.test(k)&&!/온콜/.test(k)?'원내 당직(병원 안에 있음)':/온콜/.test(k)?'온콜(전화로 부름)'+(/내과통합/.test(k)?' · 내과통합 당직이 먼저 봄':''):k;

/* 인턴 · 전공의 · 스탭 구분 표시 */
const RB_STOP=new Set(['부','병동','반일','인턴','전일','주간','야간','오전','오후','응급실','중환자실','당직','수술실','외래','공용톡','스탭','교수','해당','없음','이후','전공의','주치의','입원','평일','주말','일요일','정규시간','응급콜','노티']);
const RB_FREE=/해당|참조|노티|콜순서|당직시간|필요|없음|발생과|당직 |연락|스케줄|전공의|Staff|주치의/;
const rb=(k,t)=>'<i class="rb '+k+' nofd">'+t+'</i>';
function roleHtml(t){const sb=t.match(/^(.*?)\s*\(부\s*:\s*(.+)\)\s*$/);if(sb&&sb[1])return roleHtml(sb[1])+'<small class="rsub">부당직 '+roleHtml(sb[2])+'</small>';if(RB_FREE.test(t))return esc(t).replace(/([가-힣]{2,4})\((\d)년차\)/g,(m,n,y)=>n+rb('res','전공의 '+y+'년차')).replace(/([가-힣]{2,4})\(인턴\)/g,(m,n)=>n+rb('int','인턴'));
  const P=[];let h=esc(t).replace(/([가-힣]{2,4})\((\d)년차\)/g,(m,n,y)=>{P.push('<span class="nofd">'+n+'</span>'+rb('res','전공의 '+y+'년차'));return '\u0001'+(P.length-1)+'\u0002'}).replace(/([가-힣]{2,4})\(인턴\)/g,(m,n)=>{P.push('<span class="nofd">'+n+'</span>'+rb('int','인턴'));return '\u0001'+(P.length-1)+'\u0002'});
  h=h.replace(/인턴(?=\()/g,()=>{P.push(rb('int','인턴'));return '\u0001'+(P.length-1)+'\u0002'});
  h=h.replace(/(^|[^가-힣])([가-힣]{2,4})(?![가-힣])/g,(m,a,n)=>RB_STOP.has(n)?m:a+n+rb('stf','스탭'));
  return h.replace(/\u0001(\d+)\u0002/g,(m,i)=>P[+i])}
const RB_LEG='<p class="rbleg">'+rb('int','인턴')+rb('res','전공의')+rb('stf','스탭')+'<span>스탭 = 교수·전문의</span></p>';
function planAnsHtml(key,g,G){const refIM=x=>/내과 당직스케줄 참조/.test(x);let on=g.on,extra='';
  if(!on.length||on.every(x=>refIM(x.t))||(!on.length&&g.info.some(refIM))){const im=[...G.entries()].filter(([k,v])=>/^내과통합/.test(v.d)&&v.on.length);if(im.length&&(on.some(x=>refIM(x.t))||g.info.some(refIM))){extra=im.map(([k,v])=>'<div class="pim"><small>'+esc(v.d)+(v.ds?' <i>'+esc(v.ds)+'</i>':'')+'</small><b>'+v.on.map(x=>roleHtml(x.t)).join(' · ')+'</b><span>'+esc(v.on[0].b)+' · '+esc(tTxt(isoOf(v.on[0].end)))+'까지</span></div>').join('');on=[]}}
  const names=on.map(x=>x.t);const long=names.join(' · ').length>14;
  let h='<div class="hmc ans plan" id="hAns"><small>지금 '+esc(PLB[PLOC||wardLoc()])+' · '+esc(key)+' 환자는</small>';
  if(names.length)h+='<b class="'+(long?'sm2':'')+'">'+names.map(roleHtml).join('<br>')+'</b><span>'+esc(on[0].b)+' · '+esc(tTxt(isoOf(new Date(Math.min(...on.map(x=>+x.end))))))+'까지</span>';
  else if(extra)h+='<b class="off">내과 당직이 봅니다</b>';
  else h+='<b class="off">'+(g.info.length?esc(g.info[0]):'지금은 정해진 당직이 없습니다')+'</b>';
  h+=extra;const inf=g.info.filter(x=>!(names.length===0&&!extra&&x===g.info[0])&&!refIM(x));if(inf.length)h+='<span class="pinfo">'+inf.map(esc).join('<br>')+'</span>';
  if(g.k)h+='<span class="stc busy" style="justify-self:start">'+esc(KINDKO(g.k))+'</span>';if(g.n)h+='<span class="pinfo">※ '+esc(g.n)+'</span>';
  return h+'</div>'}
function planAskHtml(now){if(!D.plan)return '';const loc=PLOC||wardLoc();const G=planAt(loc,now);if(!G)return '<section class="card hq"><h2>전공의·교수 과별 당직 <span class="hint">이번 주 당직표가 아직 올라오지 않았습니다</span></h2></section>';
  const keys=[...G.keys()];let h='<section class="card hq"><h2>어느 과 환자인가요? <span class="hint">과를 누르면 지금 부를 전공의·교수가 나옵니다</span></h2><div class="seg plseg" role="group" aria-label="장소">'+['ward','icu','er','cpr'].filter(k=>planAt(k,now)?.size).map(k=>'<button type="button" data-ploc="'+k+'" aria-pressed="'+(k===loc)+'">'+PLB[k]+'</button>').join('')+'</div><div class="fchips">'+keys.map(k=>'<button data-askd="'+esc(k)+'" aria-pressed="'+(ASKD===k)+'">'+esc(k)+'</button>').join('')+'</div>'+RB_LEG+'</section>';
  if(ASKD&&G.has(ASKD))h+=planAnsHtml(ASKD,G.get(ASKD),G);return h}
{const _ha=homeAsk;homeAsk=function(now){return planAskHtml(now)+_ha(now)}}
/* 일정 탭: 과별 하루 보기 */
function planDayHtml(){const ds=Object.keys(D.plan||{}).sort();const t0=ymd(NOW());let d=TDAY||t0;if(!D.plan?.[monOf(d)])d=D.plan?.[monOf(t0)]?t0:ds.length?ds[ds.length-1]:t0;TDAY=d;const loc=PLOC||wardLoc();
  let h='<div class="tdnav"><button class="sm" data-pday="-1" aria-label="전날">◀</button><b class="'+dc(d)+'">'+esc(fmtD(d))+'</b><button class="sm" data-pday="1" aria-label="다음 날">▶</button>'+(d!==t0?'<button class="sm" data-pday="0">오늘</button>':'')+'</div><div class="tlbar"><div class="seg plseg" role="group" aria-label="장소">'+['ward','icu','er','cpr'].map(k=>'<button type="button" data-ploc="'+k+'" aria-pressed="'+(k===loc)+'">'+PLB[k]+'</button>').join('')+'</div></div>';
  h+=RB_LEG;const L=planRowsOn(loc,d);if(!L)return h+'<div class="card hint">이 주의 전공의·교수 당직표가 아직 올라오지 않았습니다.</div>';if(!L.length)return h+'<div class="card hint">이날 '+PLB[loc]+'에 적힌 당직이 없습니다.</div>';
  const G=new Map();for(const x of L){const k=(x.r.g?x.r.g+' · ':'')+x.r.d;if(!G.has(k))G.set(k,[]);G.get(k).push(x)}
  for(const[k,A]of G){const r0=A[0].r;h+='<section class="card tdg"><h3>'+esc(k)+(r0.k?' <small class="hint">'+esc(KINDKO(r0.k))+'</small>':'')+'</h3>'+(r0.ds?'<p class="hint" style="margin:0 0 4px">'+esc(r0.ds)+'</p>':'');
    for(const{r,segs}of A)for(const q of segs)h+='<div class="tdr pl"><span class="tdt">'+(q.s==null?'안내':esc(mmTxt(q.s)+'~'+mmTxt(q.e)))+'</span><span class="tds">'+esc(r.b==='-'?'':r.b)+'</span><b class="tdn'+(q.t.length>12?' long':'')+'">'+roleHtml(q.t)+'</b></div>';
    const nt=A.map(x=>x.r.n).filter(Boolean);if(nt.length)h+='<p class="hint" style="margin:6px 0 0">※ '+nt.map(esc).join(' / ')+'</p>';h+='</section>'}
  return h}
{const _rt=renderTable;renderTable=function(){_rt();if(!D.plan)return;const seg=$('#main .tlbar .seg');if(!seg)return;seg.insertAdjacentHTML('beforeend','<button type="button" data-tmode="plan" aria-pressed="'+(TMODE==='plan')+'">전공의·교수</button>');
  if(TMODE==='plan'){const bar=seg.closest('.tlbar');while(bar.nextSibling)bar.nextSibling.remove();$('#main .chips')?.remove();bar.insertAdjacentHTML('afterend',planDayHtml())}}}
document.addEventListener('click',e=>{const b=e.target.closest('[data-askd],[data-ploc],[data-pday]');if(!b)return;
  if(b.dataset.askd!==undefined){ASKD=ASKD===b.dataset.askd?null:b.dataset.askd;render();setTimeout(()=>$('#hAns')?.scrollIntoView({block:'center',behavior:'smooth'}),30);return}
  if(b.dataset.ploc){PLOC=b.dataset.ploc;LS.set('ploc',PLOC);if(V==='now'&&ASKD&&!planAt(PLOC,NOW())?.has(ASKD))ASKD=null;render();return}
  if(b.dataset.pday!==undefined){const n=+b.dataset.pday;TDAY=n===0?ymd(NOW()):addD(TDAY||ymd(NOW()),n);render()}});

/* ===== 「지금」 화면을 당직진료운영계획 구조(병동·중환자실·응급실·CPR)에 맞춰 다시 구성 ===== */
PLOC='';planAskHtml=function(){return ''};
const refIMt=x=>/내과 당직스케줄 참조/.test(x);
function internNow(code){try{const c=curFor('int-'+code,NOW());const w=c&&who(c);return w?w.name:''}catch{return ''}}

/* 과 공용폰: 개인 연락처와 따로, 눌러서 바로 걸 수 있게 */
const SHP=/\(?(01\d)[- ]?(\d{3,4})[- ]?(\d{4})\)?/g;
function sharedPhones(g){const out=[];for(const t of [...g.info,...g.on.map(x=>x.t),g.n||'']){if(!/공용|스케줄폰|당직폰|대표\s*번호/.test(t))continue;for(const m of t.matchAll(SHP)){const n=m[1]+'-'+m[2]+'-'+m[3];if(!out.includes(n))out.push(n)}}return out}
const shpHtml=L=>L.map(n=>'<a class="shp nofd" href="tel:'+n.replace(/-/g,'')+'">📞 공용폰 '+n+'</a>').join('');
/* 한 칸 글자에서 인턴·전공의·스탭을 나눠 담기 */
function roleSplit(t,out){const add=(k,n,sub)=>{if(!out[k].some(x=>x.n===n))out[k].push({n,sub:sub||''})};let m;
  const cp=t.match(/당직\s*(내과|외과)\s*인턴/);if(cp){const nm=internNow(cp[1]==='내과'?'md':'gs');if(nm)add('int',nm,cp[1]);else out.txt.push(t);return}
  let rest=t;const sb=t.match(/\(부\s*:\s*([^)]*\)?)\)/);const tagOf=n=>sb&&sb[1].includes(n)?'부당직':/back\s*up|백업/i.test(t)&&new RegExp('(back\\s*up|백업)[^가-힣]*'+n,'i').test(t)?'백업':'';
  rest=rest.replace(/([가-힣]{2,4})\((\d)년차\)/g,(x,n,y)=>{add('res',n,[y+'년차',tagOf(n)].filter(Boolean).join(' · '));return ' '});
  rest=rest.replace(/([가-힣]{2,4})\(인턴\)/g,(x,n)=>{add('int',n,'');return ' '});
  if(RB_FREE.test(t)){if(!out.res.length&&!out.int.length||/해당|참조|콜순서|당직시간|필요|없음/.test(t))out.txt.push(t);return}
  rest.replace(/(^|[^가-힣])([가-힣]{2,4})(?![가-힣])/g,(x,a,n)=>{if(!RB_STOP.has(n))add('stf',n,tagOf(n));return x})}
function internFor(d,loc,iw,now){if(!iw)return [];const pick=k=>{try{return [...new Set(catNow(now,iw,k).map(x=>x.w.name))]}catch{return []}};
  const key=/내과/.test(d)?'md':/^외과|^CPR 통합 · 외과/.test(d)?'gs':'etc';for(const k of [key,loc==='er'?'er':null,loc==='icu'?'icu':null,'etc'].filter(Boolean)){const L=pick(k);if(L.length)return L}return []}
const cellHtml=L=>L.length?L.map(x=>'<span class="mn nofd"><b>'+esc(x.n)+'</b>'+(x.sub?'<small>'+esc(x.sub)+'</small>':'')+'</span>').join(''):'<span class="mx">–</span>';
function boardRowHtml(key,g,loc,day,open,iw,now){const on=g.on.filter(x=>!refIMt(x.t));const R={int:[],res:[],stf:[],txt:[]};for(const x of on)roleSplit(x.t,R);
  const planInt=R.int.length>0;if(!planInt&&loc!=='cpr')for(const n of internFor(g.d,loc,iw,now))R.int.push({n,sub:''});
  const until=on.length?tTxt(isoOf(new Date(Math.min(...on.map(x=>+x.end)))))+'까지':'';const info=g.info.filter(x=>!refIMt(x));const txt=[...R.txt,...(!R.res.length&&!R.stf.length&&!R.txt.length?info.slice(0,1):[])];
  const sp=sharedPhones(g);const spH=sp.length?'<span class="bsp">'+shpHtml(sp)+'</span>':'';
  const rows=(planRowsOn(loc,day)||[]).filter(x=>((x.r.g?x.r.g+' · ':'')+x.r.d)===key);
  let body='<div class="bdet">'+(g.k?'<p><span class="stc busy">'+esc(KINDKO(g.k))+'</span></p>':'')+(g.ds?'<p class="hint">'+esc(g.ds)+'</p>':'')+'<div class="bsch"><b>오늘 전체</b>'+rows.map(({r,segs})=>segs.map(q=>'<div class="tdr pl"><span class="tdt">'+(q.s==null?'안내':esc(mmTxt(q.s)+'~'+mmTxt(q.e)))+'</span><span class="tds">'+esc(r.b==='-'?'':r.b)+'</span><b class="tdn'+(q.t.length>12?' long':'')+'">'+roleHtml(q.t)+'</b></div>').join('')).join('')+'</div>'+(info.length?'<p class="hint">'+info.map(esc).join('<br>')+'</p>':'')+(g.n?'<p class="hint">※ '+esc(g.n)+'</p>':'')+'</div>';
  const mid=(R.res.length||R.stf.length)?'<span class="mc res">'+cellHtml(R.res)+'</span><span class="mc stf">'+cellHtml(R.stf)+'</span>':'<span class="mc wide">'+(txt.length?esc(txt[0]):'지금은 정해진 당직 없음')+'</span>';
  return '<details class="brow mrow" data-bk="'+esc(key)+'"'+(open?' open':'')+'><summary><span class="bd">'+esc(key.replace(/^CPR 통합 · /,''))+(until?'<small class="nofd">'+esc(until)+'</small>':'')+'</span><span class="mc int'+(planInt?'':' gen')+'">'+cellHtml(R.int)+'</span>'+mid+spH+'</summary>'+body+'</details>'}
let BOPEN=null,BQ='';
function planBoardHtml(loc,now,iw){const G=planAt(loc,now);if(!G)return '';const day=ymd(now);const im=[],rest=[];for(const[k,g]of G){const isRef=(g.on.length&&g.on.every(x=>refIMt(x.t)))||(!g.on.length&&g.info.some(refIMt));(isRef?im:rest).push([k,g])}
  const q=BQ.trim();const alt=(()=>{try{const r=expandKo(q);return Array.isArray(r)?r:(r&&r[Symbol.iterator]&&typeof r!=='string'?[...r]:[String(r||'')])}catch{return []}})().filter(Boolean);const hit=k=>!q||k.includes(q)||alt.some(x=>k.includes(x));
  let h='<section class="card board" aria-label="과별 지금 당직"><h2>'+(loc==='cpr'?'지금 CPR 팀':'지금 '+PLB[loc]+' · 과별 당직')+' <span class="hint">인턴 · 전공의 · 스탭을 한 줄에 · 줄을 누르면 오늘 전체가 펼쳐집니다</span></h2>'+(loc==='cpr'?'':'<input id="bq" type="search" placeholder="과 이름으로 찾기 (예: 정형, 내과)" value="'+esc(BQ)+'" aria-label="과 이름으로 찾기">')+'<p class="rbleg"><span style="margin:0">스탭 = 교수·전문의 · 흐린 인턴 = 그 과를 맡는 병동 인턴</span></p><div class="bhead mhead nofd"><span>진료과</span><span class="h-int">인턴</span><span class="h-res">전공의</span><span class="h-stf">스탭</span></div>';
  const R=rest.filter(([k])=>hit(k));h+=R.map(([k,g])=>boardRowHtml(k,g,loc,day,BOPEN===k,iw,now)).join('');
  if(im.length&&(!q||im.some(([k])=>hit(k))||hit('내과')))h+='<div class="brow imref"><span class="bd">내과 세부과</span><span class="bi" style="grid-column:2/-1">위 <b>내과통합A·B</b> 당직이 봅니다<small>'+im.map(([k])=>esc(k)).join(' · ')+'</small></span><span class="bu"></span></div>';
  if(!R.length&&!im.length)h+='<p class="hint">찾는 과가 없습니다.</p>';
  const note=[...G.values()].map(g=>g.n).filter(Boolean);if(loc==='cpr'&&note.length)h+='<details class="bnote"><summary>CPR 팀 구성 규칙 보기</summary><p>'+esc(note[0]).replace(/\s\*\s|\s-\s|\s\d\)\s/g,m=>'<br>'+m.trim()+' ')+'</p></details>';
  return h+'</section>'}
{const _rn2=renderNow;renderNow=function(){_rn2();if(WALL||QUICK||MDED||!D.plan)return;const M=$('#main'),top=M.querySelector('.hmtop');if(!top)return;const now=NOW();const locs=['ward','icu','er','cpr'].filter(k=>planAt(k,now)?.size);if(!locs.length)return;let loc=PLOC||wardLoc();if(!locs.includes(loc))loc=locs[0];
  top.insertAdjacentHTML('afterend','<div class="loctabs nofd" role="tablist" aria-label="장소">'+locs.map(k=>'<button type="button" role="tab" data-ploc="'+k+'" aria-selected="'+(k===loc)+'">'+PLB[k]+'</button>').join('')+'</div>');
  const hm=M.querySelector('section.hm:not(.ans)');const wsel=$('#ward').value;let iw=wsel;
  if(loc==='icu'&&wardLoc()!=='icu')iw=D.wards.find(w=>/중환자/.test(w.name))?.name||'';if(loc==='er'&&wardLoc()!=='er')iw=D.wards.find(w=>/응급/.test(w.name))?.name||'';if(loc==='ward'&&wardLoc()!=='ward')iw=wsel;
  if(hm){if(loc==='cpr')hm.remove();else{const c=iw===wsel?null:(iw?homeCards(now,iw,true):'');if(c!==null){if(c)hm.innerHTML='<h2 class="hmh"></h2>'+c;else hm.remove()}const t=hm.isConnected&&hm.querySelector('.hmh');if(t)t.innerHTML='지금 '+esc(loc==='ward'?wsel:PLB[loc])+' 인턴 '+rb('int','인턴')}}
  const anchor=(hm&&hm.isConnected)?hm:M.querySelector('.loctabs');anchor.insertAdjacentHTML('afterend',planBoardHtml(loc,now,iw))}}
document.addEventListener('toggle',e=>{const d=e.target;if(!d.classList?.contains('brow'))return;if(d.open){BOPEN=d.dataset.bk;document.querySelectorAll('details.brow[open]').forEach(x=>{if(x!==d)x.open=false})}else if(BOPEN===d.dataset.bk)BOPEN=null},true);
document.addEventListener('input',e=>{if(e.target.id!=='bq')return;BQ=e.target.value;const pos=e.target.selectionStart;render();const n=$('#bq');if(n){n.focus();try{n.setSelectionRange(pos,pos)}catch{}}});

/* ===== 인턴·전공의·스탭 한눈에: 표 / 카드 / 직군별 / 그래프 (첫 화면에서 고름) · 우리 병동 과 먼저 ===== */

/* 진료과별 고유 색 (같은 과는 어느 화면에서나 같은 색) */
const DC_ALL=['md','gs','gy','pd','os','ns','ur','ent','cs','rm','an','ps','ey','dm','er','icu','dt','nu','im2'];
function dcOf(name){const n=String(name||'').replace(/^CPR 통합 · /,'');if(/^내과통합B/.test(n))return 'im2';if(/내과/.test(n)&&!/신경/.test(n))return 'md';if(n==='신경과')return 'nu';if(/안센터|안과/.test(n))return 'ey';if(/치과/.test(n))return 'dt';if(/흉부외과/.test(n))return 'cs';if(n==='인턴')return 'gs';
  if(DCOL[n])return DCOL[n];for(const k of Object.keys(DCOL))if(n.includes(k))return DCOL[k];let h=0;for(const c of n)h=(h*31+c.charCodeAt(0))>>>0;return DC_ALL[h%DC_ALL.length]}
let BMODE=LS.get('bmode')||'card';
/* 보는 방식 단추의 작은 그림 (모양을 미리 보여 줌) */
const _g='#22c55e',_b='#3b82f6',_p='#c026d3',_n='currentColor';
const BICON={table:'<svg viewBox="0 0 48 30" aria-hidden="true"><g opacity=".45" fill="'+_n+'"><rect x="1" y="3" width="10" height="5" rx="1"/><rect x="1" y="12" width="10" height="5" rx="1"/><rect x="1" y="21" width="10" height="5" rx="1"/></g><g fill="'+_g+'"><rect x="14" y="3" width="9" height="5" rx="1"/><rect x="14" y="12" width="9" height="5" rx="1"/><rect x="14" y="21" width="9" height="5" rx="1"/></g><g fill="'+_b+'"><rect x="26" y="3" width="9" height="5" rx="1"/><rect x="26" y="12" width="9" height="5" rx="1"/><rect x="26" y="21" width="9" height="5" rx="1"/></g><g fill="'+_p+'"><rect x="38" y="3" width="9" height="5" rx="1"/><rect x="38" y="12" width="9" height="5" rx="1"/><rect x="38" y="21" width="9" height="5" rx="1"/></g></svg>',
 card:'<svg viewBox="0 0 48 30" aria-hidden="true"><rect x="1.5" y="1.5" width="21" height="27" rx="3" fill="none" stroke="'+_n+'" opacity=".5"/><rect x="25.5" y="1.5" width="21" height="27" rx="3" fill="none" stroke="'+_n+'" opacity=".5"/><g fill="'+_g+'"><rect x="4" y="7" width="16" height="5" rx="1"/><rect x="28" y="7" width="16" height="5" rx="1"/></g><g fill="'+_b+'"><rect x="4" y="14" width="16" height="5" rx="1"/><rect x="28" y="14" width="16" height="5" rx="1"/></g><g fill="'+_p+'"><rect x="4" y="21" width="16" height="5" rx="1"/><rect x="28" y="21" width="16" height="5" rx="1"/></g></svg>',
 role:'<svg viewBox="0 0 48 30" aria-hidden="true"><rect x="1" y="1" width="46" height="8" rx="2" fill="'+_g+'"/><rect x="1" y="11" width="46" height="8" rx="2" fill="'+_b+'"/><rect x="1" y="21" width="46" height="8" rx="2" fill="'+_p+'"/><g fill="#fff" opacity=".85"><rect x="4" y="4" width="12" height="2"/><rect x="20" y="4" width="8" height="2"/><rect x="4" y="14" width="10" height="2"/><rect x="18" y="14" width="14" height="2"/><rect x="4" y="24" width="14" height="2"/><rect x="22" y="24" width="8" height="2"/></g></svg>',
 graph:'<svg viewBox="0 0 48 30" aria-hidden="true"><rect x="2" y="3" width="44" height="6" rx="2" fill="'+_g+'"/><rect x="2" y="12" width="20" height="6" rx="2" fill="'+_b+'" opacity=".5"/><rect x="24" y="12" width="22" height="6" rx="2" fill="'+_b+'"/><rect x="2" y="21" width="14" height="6" rx="2" fill="'+_p+'" opacity=".5"/><rect x="18" y="21" width="28" height="6" rx="2" fill="'+_p+'"/><rect x="29" y="0" width="1.6" height="30" fill="#dc2626"/></svg>'};

const BMODES=[['table','표'],['card','카드'],['role','직군별'],['graph','그래프']];
let PDEPTS=(()=>{try{const v=JSON.parse(LS.get('pdepts')||'null');return Array.isArray(v)?v:null}catch{return null}})();
const isMineDept=key=>{if(PDEPTS)return PDEPTS.includes(key.replace(/^CPR 통합 · /,''));const M=mainDepts();const k=key.replace(/^CPR 통합 · /,'');return M.some(m=>m&&m!=='인턴'&&(k===m||(/내과$/.test(m)&&(/^내과통합/.test(k)||k==='내과'))||(m==='안과'&&k==='안센터')||(m==='흉부외과'&&/흉부외과/.test(k))))};
const intCat=d=>/내과/.test(d)?'md':/^외과/.test(d)?'gs':'etc';
function bModel(loc,now,iw){const G=planAt(loc,now);if(!G)return null;const list=[],im=[];for(const[k,g]of G){const isRef=(g.on.length&&g.on.every(x=>refIMt(x.t)))||(!g.on.length&&g.info.some(refIMt));if(isRef){im.push(k);continue}
    const on=g.on.filter(x=>!refIMt(x.t));const R={int:[],res:[],stf:[],txt:[]};for(const x of on)roleSplit(x.t,R);const planInt=R.int.length>0;if(!planInt&&loc!=='cpr')for(const n of internFor(g.d,loc,iw,now))R.int.push({n,sub:''});
    const info=g.info.filter(x=>!refIMt(x));if(!R.res.length&&!R.stf.length&&!R.txt.length&&info.length)R.txt.push(info[0]);
    list.push({k,name:k.replace(/^CPR 통합 · /,''),g,R,planInt,until:on.length?tTxt(isoOf(new Date(Math.min(...on.map(x=>+x.end)))))+'까지':'',sp:sharedPhones(g),mine:isMineDept(k)})}
  const q=BQ.trim();let alt=[];try{const r=expandKo(q);alt=(Array.isArray(r)?r:[String(r||'')]).filter(Boolean)}catch{}const hit=k=>!q||k.includes(q)||alt.some(x=>k.includes(x));
  const L=list.filter(x=>hit(x.k));return{G,mine:L.filter(x=>x.mine),rest:L.filter(x=>!x.mine),im:(!q||im.some(hit)||hit('내과'))?im:[],q}}
const nmHtml=(L,dash)=>L.length?L.map(x=>'<span class="nofd"><b>'+esc(x.n)+'</b>'+(x.sub?'<small>'+esc(x.sub)+'</small>':'')+'</span>').join(''):(dash?'<i class="mx">–</i>':'');
function bCard(x){const line=(k,lab,L)=>'<div class="cl '+k+'"><span class="clh nofd">'+lab+'</span><span class="cln'+(k==='int'&&!x.planInt?' gen':'')+'">'+nmHtml(L,true)+'</span></div>';
  return '<section class="dcard dcx dc-'+dcOf(x.name)+(x.mine?' mine':'')+'"><h3><span>'+favStar(x.name)+esc(x.name)+'</span>'+(x.until?'<small class="nofd">'+esc(x.until)+'</small>':'')+'</h3>'+line('int','① 인턴',x.R.int)+line('res','② 전공의',x.R.res)+line('stf','③ 스탭',x.R.stf)+(x.R.txt.length?'<p class="ctx">'+esc(x.R.txt[0])+'</p>':'')+(x.g.k?'<p class="ckind">'+esc(KINDKO(x.g.k))+'</p>':'')+(x.sp.length?'<p class="csp">'+shpHtml(x.sp)+'</p>':'')+'</section>'}
function bRoles(M){const all=[...M.mine,...M.rest];const sec=(k,lab,rows)=>'<section class="rsec '+k+'"><h3 class="nofd">'+lab+' <small>'+rows.length+'</small></h3>'+(rows.length?rows.join(''):'<p class="hint">지금 해당 없음</p>')+'</section>';
  const byP=new Map();for(const x of all)for(const p of x.R.int){if(!byP.has(p.n))byP.set(p.n,{d:[],mine:false,sub:p.sub});const o=byP.get(p.n);o.d.push(x.name);if(x.mine)o.mine=true}
  const intR=[...byP.entries()].sort((a,b)=>(b[1].mine?1:0)-(a[1].mine?1:0)).map(([n,o])=>{const im=o.d.filter(d=>/내과/.test(d));const lab=o.sub?o.sub:im.length===o.d.length&&im.length>1?'내과 계열':o.d.length>3?o.d.slice(0,2).join(' · ')+' 외 '+(o.d.length-2)+'과':o.d.join(' · ');return '<div class="rr'+(o.mine?' mine':'')+'"><b class="nofd">'+esc(n)+'</b><span>'+esc(lab)+'</span></div>'});
  const rowsOf=k=>all.filter(x=>x.R[k].length).map(x=>'<div class="rr dcx dc-'+dcOf(x.name)+(x.mine?' mine':'')+'"><span class="rd">'+esc(x.name)+'</span><span class="rn">'+nmHtml(x.R[k])+'</span><small class="nofd">'+esc(x.until)+'</small></div>');
  return sec('int','인턴',intR)+sec('res','전공의',rowsOf('res'))+sec('stf','스탭',rowsOf('stf'))}
let GR=LS.get('grange')||'day',GOFF=0;
const GRS=[['6h','6시간',360],['12h','12시간',720],['day','하루',1440],['3d','3일',4320]];
function bGraph(M,loc,now,iw){const d0=ymd(now),O=+pd(d0),nowM=(+now-O)/60000;const span=GRS.find(x=>x[0]===GR)?.[2]||1440;
  let W0=(GR==='day'||GR==='3d')?420-(now.getHours()<7?1440:0):Math.floor(nowM/60)*60-(GR==='6h'?60:120);W0+=GOFF*(GR==='3d'?1440:span);const W1=W0+span,pct=m=>Math.max(0,Math.min(100,(m-W0)/span*100));
  const at=m=>new Date(O+m*60000),hm=m=>{const t=at(m);return pad(t.getHours())+':'+pad(t.getMinutes())},dl=m=>fmtD(ymd(at(m)));
  const IS={};const intSeg=cat=>{if(IS[cat])return IS[cat];const out=[];const st=span>1440?60:30;if(iw&&loc!=='cpr')for(let m=W0;m<W1;m+=st){const t=new Date(O+m*60000+60000);let nm='';for(const k of [cat,loc==='er'?'er':null,loc==='icu'?'icu':null,'etc'].filter(Boolean)){try{const L=[...new Set(catNow(t,iw,k).map(x=>x.w.name))];if(L.length){nm=L.join('·');break}}catch{}}
      const last=out[out.length-1];if(last&&last.t===nm&&last.e===m)last.e=m+st;else if(nm)out.push({t:nm,s:m,e:m+st})}return IS[cat]=out};
  const DAYS=[];for(let i=Math.floor(W0/1440)-1;i<=Math.floor((W1-1)/1440);i++)DAYS.push([planRowsOn(loc,addD(d0,i))||[],i*1440]);
  const bars=L=>L.map(b=>'<i class="gb'+(b.s<=nowM&&nowM<b.e?' on':'')+(b.e<=nowM?' past':'')+(b.txt?' txt':'')+'" style="left:'+pct(b.s).toFixed(2)+'%;width:'+Math.max(1,pct(b.e)-pct(b.s)).toFixed(2)+'%" title="'+esc(b.t+' '+hm(b.s)+'~'+hm(b.e))+'"><span class="nofd">'+esc(b.t)+'</span></i>').join('');
  const one=x=>{const T={int:[],res:[],stf:[]};for(const[rows,off]of DAYS)for(const{r,segs}of rows){if(((r.g?r.g+' · ':'')+r.d)!==x.k)continue;for(const q of segs){if(q.s==null||refIMt(q.t))continue;const s=q.s+off,e=q.e+off;if(e<=W0||s>=W1)continue;const R={int:[],res:[],stf:[],txt:[]};roleSplit(q.t,R);for(const k of ['int','res','stf'])if(R[k].length)T[k].push({t:R[k].map(p=>p.n).join('·'),s:Math.max(s,W0),e:Math.min(e,W1)});if(R.txt.length&&!R.res.length&&!R.stf.length)T.stf.push({t:R.txt[0].replace(/\s*\(.*$/,''),s:Math.max(s,W0),e:Math.min(e,W1),txt:1})}}
    if(!T.int.length)T.int=intSeg(intCat(x.g.d));const tr=(k,lab)=>'<div class="gr '+k+'"><span class="gl nofd">'+lab+'</span><div class="gt">'+bars(T[k])+'</div></div>';
    return '<section class="gdept dcx dc-'+dcOf(x.name)+(x.mine?' mine':'')+'"><h3>'+favStar(x.name)+esc(x.name)+'</h3><div class="gbody">'+tr('int','인턴')+tr('res','전공의')+tr('stf','스탭')+(nowM>=W0&&nowM<=W1?'<div class="gnow" style="left:calc(var(--glw,3.4em) + (100% - var(--glw,3.4em)) * '+(pct(nowM)/100).toFixed(4)+')"></div>':'')+'</div></section>'};
  const step=span<=360?60:span<=720?120:span<=1440?180:720;const tk=[];for(let m=Math.ceil(W0/step)*step;m<W1;m+=step){const t=at(m);tk.push('<span style="left:'+pct(m).toFixed(2)+'%">'+(span>1440?(t.getMonth()+1)+'/'+t.getDate()+' '+pad(t.getHours()):(t.getHours()===0?'<b>'+(t.getMonth()+1)+'/'+t.getDate()+'</b>':pad(t.getHours())))+'</span>')}
  const ax='<div class="gax nofd"><span class="gl"></span><div class="gt">'+tk.join('')+'</div></div>';
  const ctl='<div class="gctl nofd"><div class="seg grseg" role="group" aria-label="시간 범위">'+GRS.map(([k,l])=>'<button type="button" data-gr="'+k+'" aria-pressed="'+(GR===k)+'">'+l+'</button>').join('')+'</div><div class="gnav"><button type="button" class="sm" data-go="-1" aria-label="앞으로">◀</button><b>'+esc(dl(W0))+' '+hm(W0)+' ~ '+(ymd(at(W1))!==ymd(at(W0))?esc(dl(W1))+' ':'')+hm(W1)+'</b><button type="button" class="sm" data-go="1" aria-label="뒤로">▶</button>'+(GOFF?'<button type="button" class="sm" data-go="0">지금</button>':'')+'</div></div>';
  return ctl+'<p class="hint" style="margin:0 0 6px">눈금 '+(step>=60&&step<720?step/60+'시간':'12시간')+' 단위 · 빨간 줄이 지금 · 회색 막대는 안내 글(주치의 등)</p>'+ax+M.mine.map(one).join('')+(M.rest.length?'<details class="gmore"'+(M.mine.length?'':' open')+(GMORE?' open':'')+'><summary>다른 과 '+M.rest.length+'곳 그래프 보기</summary>'+ax+M.rest.map(one).join('')+'</details>':'')}
let GMORE=false;
document.addEventListener('toggle',e=>{if(e.target.classList?.contains('gmore'))GMORE=e.target.open},true);
document.addEventListener('click',e=>{const a=e.target.closest('[data-gr]'),g=e.target.closest('[data-go]');if(!a&&!g)return;if(a){GR=a.dataset.gr;GOFF=0;LS.set('grange',GR)}else{const n=+g.dataset.go;GOFF=n===0?0:GOFF+n}const y=scrollY;render();scrollTo(0,y)});

/* 즐겨찾기(먼저 보는 과): 찾기 칸 바로 아래에서 고르고, 과마다 ★ 단추로도 넣고 뺌 */
let FAVED=false;
const favStar=name=>'<button type="button" class="favs nofd" data-pd="'+esc(name)+'" aria-pressed="'+isMineDept(name)+'" aria-label="'+esc(name)+' 즐겨찾기 '+(isMineDept(name)?'빼기':'넣기')+'" title="즐겨찾기">'+(isMineDept(name)?'★':'☆')+'</button>';
function favBarHtml(M){const all=[...M.mine,...M.rest].map(x=>x.name);const names=[...new Set([...(M.q?planDeptNames():all),...all])];const fav=names.filter(n=>isMineDept(n));
  let h='<div class="favbar nofd"><div class="favrow"><b>★ 즐겨찾기</b>'+(fav.length?fav.map(n=>'<span class="favchip dcx dc-'+dcOf(n)+'">'+esc(n)+'<button type="button" data-pd="'+esc(n)+'" aria-label="'+esc(n)+' 즐겨찾기에서 빼기">✕</button></span>').join(''):'<span class="hint">아직 없음 — 자주 보는 과를 넣어 두면 맨 위에 크게 나옵니다</span>')+'<button type="button" class="sm" data-favedit aria-expanded="'+FAVED+'">'+(FAVED?'닫기':'＋ 과 고르기')+'</button></div>';
  if(FAVED)h+='<div class="pdgrid favpick">'+planDeptNames().map(n=>'<button type="button" class="dcx dc-'+dcOf(n)+'" data-pd="'+esc(n)+'" aria-pressed="'+isMineDept(n)+'">'+esc(n)+'</button>').join('')+'</div><p class="hint" style="margin:6px 0 0">누를 때마다 넣고 빠집니다 · 과 이름 옆 ☆를 눌러도 됩니다 · 이 기기에만 저장</p>';
  return h+'</div>'}
planBoardHtml=function(loc,now,iw){const M=bModel(loc,now,iw);if(!M)return '';const day=ymd(now);
  let h='<section class="card board bm-'+BMODE+'" aria-label="과별 지금 당직"><h2>'+(loc==='cpr'?'지금 CPR 팀':'지금 '+PLB[loc]+' 당직')+' <span class="hint">인턴 · 전공의 · 스탭'+(loc!=='cpr'&&iw?' · 인턴은 '+esc(iw)+' 기준':'')+'</span></h2>'+
    ''+(loc==='cpr'?'':'<input id="bq" type="search" placeholder="과 이름으로 찾기 (예: 정형, 내과)" value="'+esc(BQ)+'" aria-label="과 이름으로 찾기">'+favBarHtml(M));
  const div=(M.mine.length&&M.rest.length)?'<div class="bdiv">다른 과</div>':'';const mineH=M.mine.length?'<div class="bdiv me">★ 먼저 보는 과</div>':'';
  const imH=M.im.length?'<div class="brow imref"><span class="bd">내과 세부과</span><span class="bi" style="grid-column:2/-1"><b>내과통합A·B</b> 당직이 봅니다<small>'+M.im.map(esc).join(' · ')+'</small></span></div>':'';
  if(!M.mine.length&&!M.rest.length&&!M.im.length)h+='<p class="hint">찾는 과가 없습니다.</p>';
  else if(BMODE==='card')h+=mineH+'<div class="dcards">'+M.mine.map(bCard).join('')+'</div>'+div+'<div class="dcards">'+M.rest.map(bCard).join('')+'</div>'+imH;
  else if(BMODE==='role')h+=bRoles(M)+imH;
  else if(BMODE==='graph')h+=bGraph(M,loc,now,iw);
  else{const row=x=>boardRowHtml(x.k,x.g,loc,day,BOPEN===x.k,iw,now).replace('class="brow mrow"','class="brow mrow dcx dc-'+dcOf(x.name)+(x.mine?' mine':'')+'"').replace('<span class="bd">','<span class="bd">'+favStar(x.name));
    h+='<div class="bhead mhead nofd"><span>진료과</span><span class="h-int">인턴</span><span class="h-res">전공의</span><span class="h-stf">스탭</span></div>'+mineH+M.mine.map(row).join('')+div+M.rest.map(row).join('')+imH}
  const note=[...M.G.values()].map(g=>g.n).filter(Boolean);if(loc==='cpr'&&note.length)h+='<details class="bnote"><summary>CPR 팀 구성 규칙 보기</summary><p>'+esc(note[0]).replace(/\s\*\s|\s-\s|\s\d\)\s/g,m=>'<br>'+m.trim()+' ')+'</p></details>';
  return h+'<p class="rbleg"><span style="margin:0">스탭 = 교수·전문의 · 흐린 인턴 = 그 과를 맡는 병동 인턴 · ★ 먼저 볼 과는 아래 단추에서 바꿉니다</span></p><p class="bmchg"><button type="button" class="sm" data-bmpick>🖼 보는 방식 · 먼저 볼 과 바꾸기 <small>(지금: '+BMODES.find(x=>x[0]===BMODE)[1]+')</small></button></p></section>'};
{const _rn3=renderNow;renderNow=function(){_rn3();const M=$('#main');if(M.querySelector('.board'))M.querySelector('section.hm:not(.ans)')?.remove()}}
document.addEventListener('click',e=>{const b=e.target.closest('[data-bmode]');if(!b)return;BMODE=b.dataset.bmode;LS.set('bmode',BMODE);const y=scrollY;render();scrollTo(0,y)});

/* 처음 한 번: 보는 방식을 그림으로 고르기 (고르지 않으면 카드) · 그 뒤로는 「보는 방식 바꾸기」에서 */
const BDESC={card:'과마다 카드 한 장 — ① 인턴 ② 전공의 ③ 스탭 순서',table:'과마다 한 줄 — 인턴·전공의·스탭 세 칸',role:'인턴 / 전공의 / 스탭 세 묶음으로',graph:'시간 막대 — 하루 흐름과 지금'};
function planDeptNames(){const w=D.plan?.[monOf(ymd(NOW()))]||Object.values(D.plan||{}).pop();if(!w)return [];const out=[];for(const k of ['ward','icu','er'])for(const r of w.sh[k]||[]){if(!out.includes(r.d)&&!r.c.every(day=>day.every(q=>refIMt(q.t))||!day.length))out.push(r.d)}return out}
function bmPick(first){let d=$('#bmDlg');if(!d){d=document.createElement('dialog');d.id='bmDlg';d.className='onb bmdlg';document.body.append(d);d.addEventListener('close',()=>{if(!LS.get('bmode'))LS.set('bmode',BMODE);if(!LS.get('pdepts')&&PDEPTS)LS.set('pdepts',JSON.stringify(PDEPTS));render()})}
  d._first=first;const names=planDeptNames();const cur=PDEPTS||names.filter(n=>isMineDept(n));
  d.innerHTML='<form method="dialog"><h2>'+(first?'처음 설정 — 두 가지만 골라 주세요':'보는 방식 · 먼저 볼 과')+'</h2>'+
   '<h3 class="bmh">① 어떤 모양으로 볼까요? <small>고르지 않으면 카드</small></h3><div class="bmgrid nofd">'+['card','table','role','graph'].map(k=>'<button type="button" data-bmode="'+k+'" aria-pressed="'+(BMODE===k)+'">'+BICON[k]+'<b>'+BMODES.find(x=>x[0]===k)[1]+(k==='card'?' <i>기본</i>':'')+'</b><span>'+BDESC[k]+'</span></button>').join('')+'</div>'+
   (names.length?'<h3 class="bmh">② 먼저 보고 싶은 과 <small>여러 개 고를 수 있습니다 · 맨 위에 크게 나옵니다</small></h3><div class="pdgrid nofd">'+names.map(n=>'<button type="button" class="dcx dc-'+dcOf(n)+'" data-pd="'+esc(n)+'" aria-pressed="'+cur.includes(n)+'">'+esc(n)+'</button>').join('')+'</div><p class="hint" style="margin:8px 0 12px">고른 과 <b id="pdCnt">'+cur.length+'</b>곳 · 고르지 않으면 모든 과가 같은 크기로 나옵니다. 이 기기에만 적용됩니다.</p>':'')+
   '<button value="x" class="pri bmx">'+(first?'이대로 시작하기':'저장하고 닫기')+'</button></form>';
  if(!d.open)d.showModal()}
document.addEventListener('click',e=>{if(e.target.closest('[data-bmpick]')){bmPick(false);return}
  const pd=e.target.closest('[data-pd]');if(pd){e.preventDefault();e.stopPropagation();const names=planDeptNames();let cur=PDEPTS||names.filter(n=>isMineDept(n));const n=pd.dataset.pd;cur=cur.includes(n)?cur.filter(x=>x!==n):[...cur,n];PDEPTS=names.filter(x=>cur.includes(x));for(const x of cur)if(!PDEPTS.includes(x))PDEPTS.push(x);LS.set('pdepts',JSON.stringify(PDEPTS));
    if(pd.closest('#bmDlg')){pd.setAttribute('aria-pressed',PDEPTS.includes(n));const c=$('#pdCnt');if(c)c.textContent=PDEPTS.length}else{const y=scrollY;render();scrollTo(0,y)}return}
  if(e.target.closest('[data-favedit]')){FAVED=!FAVED;const y=scrollY;render();scrollTo(0,y);return}
  const bm=e.target.closest('#bmDlg [data-bmode]');if(bm){document.querySelectorAll('#bmDlg [data-bmode]').forEach(x=>x.setAttribute('aria-pressed',x===bm))}});
{const _r4=render;let asked=false;render=function(){_r4.apply(this,arguments);if(asked||!D||!D.plan||WALL||QUICK||LS.get('bmode')||V!=='now'||document.body.classList.contains('locked'))return;if($('#onbDlg')?.open||!LS.get('onb')){const o=$('#onbDlg');if(o&&!o._bm){o._bm=1;o.addEventListener('close',()=>setTimeout(()=>{if(!LS.get('bmode')&&!asked){asked=true;bmPick(true)}},200))}return}asked=true;setTimeout(()=>bmPick(true),300)}}

/* ===== 과 하나를 누르면: 지금 부를 의사, 없으면 백업 (병동·응급실·중환자실·CPR 한 번에) ===== */
let ONE='',ONEALL=false,ONECPR=false;
const ONE_ROLE={res:'전공의',stf:'스탭',int:'인턴'};
function oneIw(loc){const w=$('#ward')?.value||'';if(loc==='icu'&&wardLoc()!=='icu')return D.wards.find(x=>/중환자/.test(x.name))?.name||'';if(loc==='er'&&wardLoc()!=='er')return D.wards.find(x=>/응급/.test(x.name))?.name||'';return w}
/* 부르는 순서: ① 그 과 당직 의사(전공의 → 스탭) ② 부당직·백업으로 적힌 의사 ③ 그 과를 맡은 인턴 */
function oneChain(loc,name,now){const G=planAt(loc,now);if(!G)return null;let g=null;for(const[k,v]of G)if(k.replace(/^CPR 통합 · /,'')===name){g=v;break}
  if(!g)return{none:true};const isRef=(g.on.length&&g.on.every(x=>refIMt(x.t)))||(!g.on.length&&g.info.some(refIMt));
  let src=[g],via='';if(isRef){src=[...G.values()].filter(v=>/^내과통합/.test(v.d)&&v.on.length);via='내과통합 당직이 봅니다'}
  const R={int:[],res:[],stf:[],txt:[]};let ends=[];for(const v of src)for(const x of v.on){if(refIMt(x.t))continue;roleSplit(x.t,R);ends.push(+x.end)}
  const planInt=R.int.length>0;if(!planInt&&loc!=='cpr')for(const n of internFor(g.d,loc,oneIw(loc),now))R.int.push({n,sub:''});
  const bk=p=>/부당직|백업/.test(p.sub),tag=(k,L)=>L.map(p=>({...p,k}));const doc=[...tag('res',R.res),...tag('stf',R.stf)];
  const steps=[{t:'main',L:doc.filter(p=>!bk(p))},{t:'bk',L:doc.filter(bk)},{t:'int',L:tag('int',R.int)}].filter(x=>x.L.length);
  const info=g.info.filter(x=>!refIMt(x));const txt=R.txt.length?R.txt:info.slice(0,1);
  return{g,steps,via,txt,na:!doc.length&&txt.length>0&&/^\s*해당\s*없음\s*$/.test(txt[0]),until:ends.length?tTxt(isoOf(new Date(Math.min(...ends))))+'까지':'',sp:sharedPhones(g)}}
const onePpl=L=>L.map(p=>'<span class="onen nofd"><b>'+esc(p.n)+'</b>'+rb(p.k,ONE_ROLE[p.k]+(p.sub?' '+esc(p.sub):''))+'</span>').join('');
/* 같은 의사가 보는 장소는 한 칸으로 합침 (인턴만 다르면 장소별로 따로 적음) */
const oneSig=c=>JSON.stringify([c.steps.filter(x=>x.t!=='int').map(x=>[x.t,x.L.map(p=>p.n+p.k+p.sub)]),c.txt[0]||'',c.via,c.until,c.g.k||'']);
function oneBlockHtml(locs,cs){const c=cs[0],docs=c.steps.filter(x=>x.t!=='int'),ints=cs.map(x=>x.steps.find(y=>y.t==='int')||null),nm=ints.map(x=>x?x.L.map(p=>p.n).join('·'):'');
  const intH=!nm.some(Boolean)?'':nm.every(n=>n===nm[0])?onePpl(ints[0].L):(()=>{const by=new Map();locs.forEach((l,i)=>{if(!nm[i])return;if(!by.has(nm[i]))by.set(nm[i],[]);by.get(nm[i]).push(PLB[l])});return [...by].map(([n,L])=>'<span class="onen nofd"><b>'+esc(n)+'</b>'+rb('int','인턴')+'<small class="onewh">'+L.join('·')+'</small></span>').join('')})();
  let h='<section class="oneloc"><h3><span class="nofd">'+locs.map(l=>PLB[l]).join(' · ')+'</span>'+(c.until?'<small class="nofd">'+esc(c.until)+'</small>':'')+'</h3>';if(c.via)h+='<p class="onevia">'+esc(c.via)+'</p>';
  if(docs.length){const p=docs[0];if(p.t==='bk')h+='<p class="onebk">지금 이 과 당직 의사 없음 → 백업 의사</p>';
    h+='<div class="onep"><span class="onel">'+(p.t==='main'?'지금 부를 의사':'백업 의사')+'</span>'+onePpl(p.L)+'</div>';
    const rest=[...docs.slice(1).map(x=>onePpl(x.L)),intH].filter(Boolean);if(rest.length)h+='<div class="onenext"><span class="onel">안 되면</span>'+rest.map(x=>'<span class="onest">'+x+'</span>').join('<i class="onear">▸</i>')+'</div>';
    if(c.txt.length)h+='<p class="onex sm">'+esc(c.txt[0])+'</p>'}
  else{if(c.txt.length)h+='<p class="onerule">'+esc(c.txt[0])+'</p>';
    if(intH)h+='<p class="onebk">'+(c.txt.length?'연락이 안 되면 → ':'지금 이 과 당직 의사 없음 → ')+'그 과를 맡은 인턴</p><div class="onep"><span class="onel">백업 · 인턴</span>'+intH+'</div>';
    else if(!c.txt.length)h+='<p class="onex">지금은 정해진 당직이 없습니다</p>'}
  if(c.g.k)h+='<p class="ckind">'+esc(KINDKO(c.g.k))+'</p>';const sp=[...new Set(cs.flatMap(x=>x.sp))];if(sp.length)h+='<p class="csp">'+shpHtml(sp)+'</p>';return h+'</section>'}
function oneCprHtml(name,now){const G=planAt('cpr',now);if(!G||!G.size)return '';let rows='';for(const[k,g]of G){const nm=k.replace(/^CPR 통합 · /,'');const R={int:[],res:[],stf:[],txt:[]};for(const x of g.on)roleSplit(x.t,R);
    const ppl=['res','stf','int'].map(q=>onePpl(R[q].map(p=>({...p,k:q})))).join('');rows+='<div class="onecr"><span class="onecd nofd">'+esc(nm)+'</span><span class="onecn">'+(ppl||'<i class="mx">'+esc(R.txt[0]||g.info[0]||'–')+'</i>')+'</span></div>'}
  return '<details class="onecpr"'+(ONECPR?' open':'')+'><summary>CPR 팀 보기 <small>과와 상관없이 CPR 팀을 부릅니다</small></summary>'+rows+'</details>'}
function oneAnsHtml(now){const G=new Map(),off=[];for(const l of ['ward','er','icu']){const c=oneChain(l,ONE,now);if(!c)continue;if(c.none||c.na){off.push(PLB[l]+(c.na?' 해당 없음':' 당직표에 없음'));continue}const k=oneSig(c);if(!G.has(k))G.set(k,{locs:[],cs:[]});G.get(k).locs.push(l);G.get(k).cs.push(c)}
  return '<div class="onegrid">'+[...G.values()].map(x=>oneBlockHtml(x.locs,x.cs)).join('')+'</div>'+(off.length?'<p class="oneoff nofd">'+off.join(' · ')+'</p>':'')+oneCprHtml(ONE,now)}
function oneHtml(now){if(!D.plan||!planAt('ward',now)&&!planAt('icu',now)&&!planAt('er',now))return '';const names=planDeptNames();if(!names.length)return '';if(ONE&&!names.includes(ONE))ONE='';
  if(ONE)return '<section class="card onebox sel" aria-label="과로 찾기" id="oneAns"><div class="oneh"><b class="nofd">'+esc(ONE)+'</b><span>'+pad(now.getHours())+':'+pad(now.getMinutes())+' 기준</span><button type="button" class="sm" data-one="">다른 과 고르기</button></div>'+oneAnsHtml(now)+'</section>';
  const fav=names.filter(n=>isMineDept(n)),rest=names.filter(n=>!isMineDept(n)),all=!fav.length||ONEALL;const chip=n=>'<button type="button" class="nofd'+(isMineDept(n)?' fav':'')+'" data-one="'+esc(n)+'">'+esc(n)+'</button>';
  return '<section class="card onebox" aria-label="과로 찾기"><h2>어느 과 의사를 찾나요? <span class="hint">누르면 지금 부를 의사, 없으면 백업 의사</span></h2><div class="pdgrid onepick">'+fav.map(chip).join('')+(all?rest.map(chip).join(''):'')+(fav.length?'<button type="button" class="nofd onemore" data-oneall>'+(ONEALL?'접기':'전체 과 보기 ('+names.length+')')+'</button>':'')+'</div></section>'}
{const _rn4=renderNow;renderNow=function(){_rn4();const M=$('#main');M.classList.remove('onesel');if(WALL||QUICK||MDED||!D.plan)return;const top=M.querySelector('.hmtop');if(!top)return;const h=oneHtml(NOW());if(!h)return;top.insertAdjacentHTML('afterend',h);M.classList.toggle('onesel',!!ONE)}}
document.addEventListener('click',e=>{const a=e.target.closest('[data-oneall]');if(a){ONEALL=!ONEALL;render();return}const b=e.target.closest('[data-one]');if(!b)return;ONE=b.dataset.one||'';render();scrollTo(0,0)});
document.addEventListener('toggle',e=>{if(e.target.classList?.contains('onecpr'))ONECPR=e.target.open},true);
