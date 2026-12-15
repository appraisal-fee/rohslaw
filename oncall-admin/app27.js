const slotType=s=>{if(!s)return 'duty';const c=String(s.code||'');if(/^int-er/.test(s.id)||/^(D|N|3N|N3)$/.test(c))return 'er';if(/^(반|저녁)$/.test(c)||/반당직|저녁/.test(s.name))return 'half';if(s.mode==='turn')return 'day';return 'duty'};
const TY_LABEL={duty:'당직',day:'낮 근무(ICU·병동A·오전)',half:'반당직·저녁',er:'응급실 근무',leave:'휴가·연차',off:'OFF'};
const tyLegend=()=>'<div class="tylg">'+['duty','day','half','er','leave','off'].map(k=>'<span><i class="ty-'+k+'"></i>'+TY_LABEL[k]+'</span>').join('')+'</div>';

if(/[?&]t=/.test(location.search))window.__T={buildPub,validate,people,isErP,rot,S:()=>S,pName,fillTurns};
/* =====================================================================
   운영 방식: 플랜 A(확정 당직표만 올려 병동에서 보기) / 플랜 B(신청~편성~점검 전체)
   ===================================================================== */
const planA=()=>cfg().plan==='A';
const PLAN_A_OFF=new Set(['rules','requests','report','calls','prof','search']);
/* ---------- 플랜 B: 당직 신청 (신청 기간·달력 신청·과 현황·대리 입력·한도·못 들어준 이유) ---------- */
const PFX='pf_';
const offMaxOf=p=>{const v=hr(p.dept).offMax;return v!==''&&v!=null&&!isNaN(+v)&&+v>0?+v:+cfg().rules.prefOffMax||4};
const winOf=(ym,dept)=>S.sched[ym]?.win?.[dept]||null;
const winTxt=(ym,dept)=>{const x=winState(ym,dept);return x.st==='none'?'신청 기간 미정 — 편성 전까지 신청 가능':x.st==='open'?'신청 기간 '+fmtD(x.w.s)+' ~ '+fmtD(x.w.e)+' · '+(x.left?x.left+'일 남음':'오늘 마감'):x.st==='before'?'신청 기간 '+fmtD(x.w.s)+' ~ '+fmtD(x.w.e)+' · 아직 시작 전':'신청 마감 ('+fmtD(x.w.e)+')'};
/* ---------- 이벤트 ---------- */
document.addEventListener('toggle',e=>{if(e.target.id==='rqBoard')S.rqbOpen=e.target.open},true);
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;const D=t.dataset;
 try{
  if(t.id==='rqPrev'||t.id==='rqNext'){S.rqYm=shiftYm(S.rqYm,t.id==='rqPrev'?-1:1);render();return}
  if(D.rqday){const ym=S.rqYm,x=S.rqDraft[ym],d=D.rqday;if(x.off.has(d)){x.off.delete(d);x.want.add(d)}else if(x.want.has(d))x.want.delete(d);else x.off.add(d);x.dirty=true;render();return}
  if(t.id==='rqSave'||t.id==='rqNone'){const ym=S.rqYm,p=pName(S.me.pid),x=S.rqDraft[ym];const st=winState(ym,p.dept).st;if(st==='before'||st==='closed'||S.sched[ym]?.pub){render();return}
    if(t.id==='rqNone'){x.off.clear();x.want.clear()}if(x.off.size>offMaxOf(p)){$('#rqSaveMsg').innerHTML='<span class="bad">불가는 '+offMaxOf(p)+'일까지입니다.</span>';return}
    await savePref(p,ym,x.off,x.want);x.dirty=false;logAct(p.name+' '+ym+' 당직 신청 저장 (불가 '+x.off.size+'·희망 '+x.want.size+')');render();setTimeout(()=>{const m=$('#rqSaveMsg');if(m)m.innerHTML='<span class="good">저장했습니다.</span>'},60);return}
  if(D.rqp){const ym=S.month||curYm();if(S.sched[ym]?.pub)return;const p=people(ym).find(x=>x.id===D.rqp);if(!p)return;const P=prefOf(p.id,ym),d=D.rqd;
    if(P.off.has(d)){P.off.delete(d);P.want.add(d)}else if(P.want.has(d))P.want.delete(d);else{if(P.off.size>=offMaxOf(p)&&!confirmOnce(t,'한도('+offMaxOf(p)+'일) 넘음 — 한 번 더'))return;P.off.add(d)}
    await savePref(p,ym,P.off,P.want,S.me.id);logAct(p.name+' '+fmtD(d)+' 당직 신청 대신 입력 ('+(P.off.has(d)?'불가':P.want.has(d)?'희망':'지움')+')');render();return}
  if(t.id==='rwSave'){const ym=S.month||curYm(),dept=reqDept();const s=normDate($('#rwS').value),en=normDate($('#rwE').value);if(!s||!en||en<s){alertMsg('신청 기간을 20261210처럼 넣으세요 (마감이 시작보다 같거나 뒤).');return}
    await schedMerge(ym,{win:{...(S.sched[ym]?.win||{}),[dept]:{s,e:en,by:S.me.id,at:Date.now()}}});logAct(dept+' '+ym+' 당직 신청 기간 '+s+'~'+en);render();return}
  if(t.id==='rwDel'){const ym=S.month||curYm(),dept=reqDept();const w={...(S.sched[ym]?.win||{})};delete w[dept];await schedMerge(ym,{win:w});logAct(dept+' '+ym+' 당직 신청 기간 없앰');render();return}
  if(t.id==='rwCopy'){const v=$('#rwAnn').value;try{await navigator.clipboard.writeText(v);t.textContent='복사됨'}catch{const ta=$('#rwAnn');ta.hidden=false;ta.select();t.textContent='위 글을 길게 눌러 복사'};return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}});
const dOk=(y,m,d)=>d>=1&&d<=new Date(y,m,0).getDate()?y+'-'+pad(m)+'-'+pad(d):null;
const normH=s=>String(s||'').replace(/\s+/g,'').replace(/당직|인턴|전공의|레지던트|\(.*?\)/g,'').toLowerCase();
document.addEventListener('change',e=>{if(e.target.id==='impFile'){S.qRes=null;const fs=[...(e.target.files||[])];if(fs.length>1){impMany(fs);e.target.value='';return}impRead('file').catch(x=>alertMsg('읽지 못했습니다: '+(x.message||x)));return}if(e.target.id==='impFile_')impRead('file').catch(x=>alertMsg('읽지 못했습니다: '+(x.message||x)));if(e.target.dataset.impmap!==undefined&&S.imp){const h=S.imp.heads.find(x=>String(x.c)===e.target.dataset.impmap);if(h){h.map=e.target.value;S.imp.warn=null;render();impCheck()}}});
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;
 try{
  if(t.id==='impPasteGo'){await impRead('paste');return}
  if(t.id==='qDone'){S.qRes=null;S.imp=null;S.step=0;render();return}
  if(t.id==='ntcCopy'){try{await navigator.clipboard.writeText(S.ntcTxt||'');t.textContent='✓ 복사됨'}catch{const r=document.createRange();r.selectNodeContents(t.closest('.qntc').querySelector('pre'));getSelection().removeAllRanges();getSelection().addRange(r);t.textContent='선택됨 — Ctrl+C'}return}
  if(t.id==='qGo'){t.disabled=true;t.textContent='올리는 중…';const LIST=S.impList&&S.impList.includes(S.imp)?S.impList:[S.imp],steps=[];let extra='';const I=LIST[LIST.length-1];
    try{let r={add2:[]};for(const J of LIST){const OLD=structuredClone(S.sched[J.ym]?.a||{}),wasPub=!!S.sched[J.ym]?.pub;const r1=await applyImp(J,{pub:true});await schedMerge(J.ym,{files:String(J.fname||'').replace(/^사진: /,'사진 ').split(' + ').filter(Boolean),upAt:Date.now()});r.add2.push(...r1.add2);extra+=changeNotice(J.ym,OLD,S.sched[J.ym]?.a||{},wasPub);steps.push([1,J.ym.slice(0,4)+'년 '+(+J.ym.slice(5))+'월 당직표 저장 ('+r1.n+'칸'+(J.files>1?', 파일 '+J.files+'개 합침':'')+')'])}steps.push([1,'확정']);
      if(r.add2.length)extra+='<p class="hint">새로 만든 당직 그룹 '+esc(r.add2.map(x=>x.name).join(', '))+'은 「규칙·병동 설정」에서 병동과 연결하세요.</p>';
      const miss=setupMiss();if(miss.length){steps.push([0,'병동 화면에는 아직 올라가지 않았습니다 — 처음 설정 필요: '+miss.join(', ')]);extra+='<p class="bad" style="margin:8px 0 0"><b>위 「⚙ 처음 설정」을 마친 뒤 「병동에 다시 올리기」를 누르세요.</b> 당직표는 이 기기에 저장되어 있습니다.</p>'}
        else try{const d=await buildPub();await ghPutV(d);snapSave();steps.push([1,'병동 화면에 올림 — 반영 확인 중'])}
      catch(x){steps.push([0,'병동 화면에 올리지 못함 — '+(x.message||x)]);if(x.gh)S.ghChk={ok:false,msg:x.message};extra+='<p class="hint">저장·확정은 되었습니다. 아래 「⚙ 병동 보기 설정」의 「다시 올리기」를 누르세요.</p>'}
      logAct(I.ym+' 게시용 당직표 올리기 (한 번에)')}catch(x){steps.push([0,'저장하지 못함 — '+(x.message||x)])}
    if(BE.mode==='local'&&Date.now()-lastBk()>7*864e5)extra+='<p class="rulec" style="margin:8px 0 0">💾 이 PC의 자료를 백업해 두세요. <button class="sm" id="bkSaveQ">백업하러 가기</button></p>';
    S.qRes={steps,extra};S.imp=null;S.impList=null;S.impSkip=null;S.impSrcs=null;render();return}
  if(t.id==='impClear'){S.imp=null;S.impList=null;S.impSkip=null;S.impSrcs=null;render();return}
  if(t.id==='impApply'){const r=await applyImp(S.imp);S.imp=null;render();alertMsg(r.n+'칸을 넣었습니다.'+(r.add2.length?' 새로 만든 당직 그룹 '+r.add2.map(x=>x.name).join(', ')+'은 「규칙·병동 설정」에서 병동과 연결하세요.':'')+' 확인 뒤 「확정」을 누르면 병동에 보입니다.');return}
  if(t.dataset.plan){await BE.merge('app/config',{plan:t.dataset.plan,at:Date.now()});logAct('운영 방식: 플랜 '+t.dataset.plan);render();return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}});

/* =====================================================================
   플랜 A: 팀 GitHub 저장소 보기 전용본으로 올리기
   - 이름·과·연차는 누구나, 휴대폰 번호는 병원 비밀번호로 잠가 올림(AES-GCM, PBKDF2)
   ===================================================================== */
const PUB_DEF={repo:'appraisal-fee/rohslaw',path:'oncall/data.json',url:'https://appraisal-fee.github.io/rohslaw/oncall/',branch:'main'};
const pubCfg=()=>{try{return{...PUB_DEF,...JSON.parse(localStorage.getItem('ocPub')||'{}')}}catch{return{...PUB_DEF}}};
const pubTok=()=>{try{return localStorage.getItem('ocGhTok')||''}catch{return ''}};
const pubPw=()=>{try{return localStorage.getItem('ocPw')||''}catch{return ''}};
const TEL_RE=/(01[016789]|0\d{1,2})[-\s.)]?\d{3,4}[-\s.]?\d{4}/g;
const b64e=buf=>{let s='';const a=new Uint8Array(buf);for(let i=0;i<a.length;i+=0x8000)s+=String.fromCharCode.apply(null,a.subarray(i,i+0x8000));return btoa(s)};
const b64d=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
const pubQrKey=(mk)=>{try{let k=localStorage.getItem('ocQrKey');if(!k&&mk){const a=crypto.getRandomValues(new Uint8Array(15));k=b64e(a).replace(/\+/g,'-').replace(/\//g,'_');localStorage.setItem('ocQrKey',k);localStorage.setItem('ocQrKeyAt',String(Date.now()))}return k}catch{return ''}};
const pubQrOn=()=>{try{return localStorage.getItem('ocQrTel')!=='0'}catch{return true}};
document.addEventListener('click',async e=>{const b=e.target.closest('[data-rbk]');if(!b)return;if(b.dataset.arm!=='1'){document.querySelectorAll('[data-rbk]').forEach(x=>{x.dataset.arm='';x.textContent='이 판으로 되돌리기'});b.dataset.arm='1';b.textContent='한 번 더 누르면 되돌립니다';const m=$('#rbkMsg');if(m)m.textContent='지금 당직표가 이 판으로 바뀌고 병동 화면에도 바로 올라갑니다.';return}
  b.disabled=true;b.textContent='되돌리는 중…';try{const r=await pubRollback(+b.dataset.rbk);S.rbkRes=r.steps.map(x=>'<li class="'+(x[0]?'good':'bad')+'">'+(x[0]?'✓ ':'✕ ')+esc(x[1])+'</li>').join('')+(r.extra||'');render()}catch(x){S.rbkRes='<li class="bad">되돌리지 못했습니다 — '+esc(x.message||x)+'</li>';render()}});
document.addEventListener('toggle',e=>{if(e.target.id==='pubBox')S.pubOpen=e.target.open;if(e.target.id==='mdBox')S.mdOpen=e.target.open},true);
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;const msg=h=>{const m=$('#pubMsg');if(m)m.innerHTML=h};
 try{
  if(t.id==='pubPwSave'){const v=$('#pubPw').value.trim();if(v.length<4){alertMsg('비밀번호는 4자 이상으로 정하세요.');return}localStorage.setItem('ocPw',v);logAct('병동 보기 비밀번호 변경');render();return}
  if(t.id==='pubTokSave'){const v=$('#pubTok').value.trim();if(!/^(github_pat_|ghp_)/.test(v)){alertMsg('github_pat_ 또는 ghp_로 시작하는 열쇠를 넣으세요.');return}localStorage.setItem('ocGhTok',v);render();return}
  if(t.id==='pubTokDel'){localStorage.removeItem('ocGhTok');render();return}
  if(t.id==='pubCfgSave'){localStorage.setItem('ocPub',JSON.stringify({repo:$('#pubRepo').value.trim()||PUB_DEF.repo,path:$('#pubPath').value.trim()||PUB_DEF.path,url:($('#pubUrl').value.trim()||PUB_DEF.url).replace(/\/?$/,'/'),branch:'main'}));render();return}
  if(t.id==='pubGo'||t.id==='pubFile'){t.disabled=true;msg('만드는 중…');try{const d=await buildPub();
      if(t.id==='pubFile'){await fileOut('data.json',new Blob([JSON.stringify(d)],{type:'application/json'}));msg('<span class="good">받았습니다. GitHub 웹 팀 저장소 → oncall 폴더에 덮어 올리세요.</span>')}
      else{await ghPutV(d);snapSave();logAct('병동 보기 주소에 당직표 올림 ('+Object.keys(d.months).join(', ')+')');msg('<span class="good">올렸습니다. 1~2분 뒤 병동 화면에 반영됩니다.</span>')}}
    catch(x){msg('<span class="bad">'+esc(x.message||x)+'</span>')}finally{t.disabled=false}return}
  if(t.id==='pubQr'){await qrPrint(wards(curYm()).map(w=>w.name));return}
  if(t.id==='qrCommon'){if(!pubQrKey()){alertMsg('보안 QR 열쇠가 없습니다.');return}const u=pubCfg().url+'#k='+pubQrKey();$('#qrPrint').innerHTML='<div class="qp"><h1>지금당직</h1><p class="qs">지금 당직 의사 바로 보기 · 모든 병동 공용</p><a class="qi" href="'+esc(u)+'" target="_blank" rel="noopener" style="display:block">'+qrSvg(u)+'</a><p class="qt">휴대폰 카메라로 찍으면 바로 열립니다.<br>처음 한 번 <b>이 기기에서 볼 진료과</b>를 고르면 다음부터 그 과만 보입니다.</p><p class="qt2">간호스테이션 안쪽에만 붙이세요.</p><p class="qt2">개발 김은선(나04병동Unit)</p></div>';document.body.classList.add('qrprint');pageSize('A4 portrait');setTimeout(()=>doPrint(),80);return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}});


/* ----- 병동별 주 진료과(최대 3) · QR ----- */
const wardList=()=>wards(curYm());
const deptChoices=()=>[...new Set([...slots(curYm()).filter(s=>s.mode!=='turn'&&s.dept&&s.dept!=='인턴'&&s.dept!=='기타').map(s=>s.dept),...wardList().flatMap(w=>w.main||[])])].sort((a,b)=>a.localeCompare(b,'ko'));
const autoMain=w=>[...new Set(slots(curYm()).filter(s=>w.slots.includes(s.id)&&s.dept&&s.dept!=='인턴'&&s.mode!=='turn').map(s=>s.dept))].slice(0,5);
const mainOf=w=>(w.main&&w.main.length?w.main:autoMain(w));
const viewUrl=(ward,depts)=>pubCfg().url+'?w='+encodeURIComponent(ward)+(depts&&depts.length?'&d='+encodeURIComponent(depts.join(',')):'')+(pubQrOn()&&pubQrKey()?'#k='+pubQrKey():'');
const wardItem=w=>{const m=mainOf(w);return{title:w.name+((w.label||wardLabel(w.name))?' · '+(w.label||wardLabel(w.name)):''),sub:(m.length?m.join(' · ')+' 당직':'지금 당직 의사')+' 바로 보기',url:viewUrl(w.name,[])}};
const deptItems=w=>mainOf(w).map(d=>({title:w.name+' · '+d,sub:d+' 당직 의사 바로 보기',url:viewUrl(w.name,[d])}));
document.addEventListener('change',async e=>{const t=e.target;if(t.id==='qrTelChk'){localStorage.setItem('ocQrTel',t.checked?'1':'0');logAct('보안 QR '+(t.checked?'켬':'끔'));render();return}if(t.dataset.wmain===undefined)return;const[wn,i]=t.dataset.wmain.split('|');const ws=structuredClone(wardList());const w=ws.find(x=>x.name===wn);if(!w)return;
  const m=[...(w.main||[])];m[+i]=t.value;w.main=[...new Set(m.filter(Boolean))].slice(0,5);await BE.merge('app/config',{wards:ws,at:Date.now()});ED.wards=null;logAct(wn+' 주 진료과: '+(w.main.join(', ')||'자동'));render()});
document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t)return;const ws=wardList();
  if(t.id==='qrKeySet'){const v=$('#qrKeyIn').value.trim();if(!/^[A-Za-z0-9_-]{16,64}$/.test(v)){alertMsg('열쇠는 영문·숫자 16자 이상입니다. 받은 열쇠를 그대로 붙여 넣으세요.');return}localStorage.setItem('ocQrKey',v);localStorage.setItem('ocQrKeyAt',String(Date.now()));logAct('보안 QR 열쇠 직접 넣음');render();alertMsg('열쇠를 넣었습니다. 「다시 올리기」를 한 번 누르면 인쇄해 둔 QR로 열립니다.');return}
  if(t.id==='qrKeyNew'){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='지금 붙어 있는 보안 QR이 모두 막힙니다 — 한 번 더';return}localStorage.removeItem('ocQrKey');pubQrKey(1);logAct('보안 QR 열쇠 새로 만듦');render();alertMsg('새 보안 QR 열쇠를 만들었습니다. 「병동에 다시 올리기」를 누른 뒤 QR을 다시 인쇄해 붙이세요.');return}
  if(t.id==='wPreset'){$('#wPaste').value=WARD_PRESET;$('#wReplace').checked=true;$('#wPaste').focus();return}
  if(t.id==='wPasteGo'){const D=deptChoices(),sl=slots(curYm());const lines=$('#wPaste').value.split(/\r?\n/).map(l=>l.trim()).filter(Boolean);const out=[],bad=[],miss=new Set();
    for(const l of lines){const o=parseWardLine(l,D);if(!o.name)continue;o.unk.forEach(x=>bad.push(o.name+': '+x));o.main.forEach(d=>{if(!D.includes(d))miss.add(d)});out.push(o)}
    if(!out.length){alertMsg('넣을 병동이 없습니다. 「가05 내과, 외과」처럼 줄마다 적으세요.');return}
    const ws=$('#wReplace').checked?[]:structuredClone(wardList());const ints=sl.filter(s=>s.dept==='인턴'&&s.mode!=='turn').map(s=>s.id);
    for(const o of out){let w=ws.find(x=>x.name===o.name);const link=sl.filter(s=>o.main.includes(s.dept)&&s.mode!=='turn').map(s=>s.id);if(!w){w={name:o.name,slots:[...link,...ints]};ws.push(w)}else w.slots=[...new Set([...w.slots,...link])];w.main=o.main;w.label=wardLabel(o.name);w.note=o.note;w.codes=o.codes}
    await BE.merge('app/config',{wards:ws,at:Date.now()});ED.wards=null;logAct('병동 목록 붙여넣기 '+out.length+'개');render();alertMsg(out.length+'개 병동을 넣었습니다.'+(bad.length?' 알 수 없는 약어(확인 필요): '+bad.join(', ')+'.':'')+(miss.size?' 아직 명단에 없는 과: '+[...miss].join(', ')+' — 명단을 올리면 자동으로 연결됩니다.':''));return}
  if(t.dataset.qrw){await qrPrintItems([wardItem(ws.find(w=>w.name===t.dataset.qrw))]);return}
  if(t.dataset.qrwd){const it=deptItems(ws.find(w=>w.name===t.dataset.qrwd));if(!it.length){alertMsg('주 진료과를 먼저 고르세요.');return}await qrPrintItems(it);return}
  if(t.id==='qrAllW'){await qrPrintItems(ws.map(wardItem));return}
  if(t.id==='qrAllWD'){await qrPrintItems(ws.flatMap(deptItems));return}});

document.addEventListener('dragover',e=>{const d=e.target.closest?.('#qDrop');if(d){e.preventDefault();d.classList.add('over')}});
document.addEventListener('dragleave',e=>{const d=e.target.closest?.('#qDrop');if(d)d.classList.remove('over')});
