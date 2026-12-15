async function agMake(){const ym=$('#agYm')?.value||S.draft?.ym||shiftYm(curYm(),1);const gs=$('#agYm')?[...document.querySelectorAll('[data-agpick]:checked')].map(x=>x.dataset.agpick):S.draft.gs;const keep=$('#agKeep')?$('#agKeep').checked:S.draft.keep;
  S.agYm=ym;S.agPick=gs;S.agKeep=keep;const msg=t=>{const m=$('#agMsg');if(m)m.textContent=t};
  if(!gs.length){msg('만들 근무표를 하나 이상 고르세요.');return}
  if(!people(ym).length){msg(ym.slice(0,4)+'년 '+(+ym.slice(5))+'월에 쓸 명단이 없습니다. ① 명단을 먼저 올리세요.');return}
  const sl=grpSlots(ym,gs);if(!sl.length){msg('고른 근무표에 당직 그룹이 없습니다. ⚙ 설정 → 병동·QR·규칙에서 당직 그룹을 만드세요.');return}
  msg('초안을 만드는 중…');await new Promise(r=>setTimeout(r,30));const ONLY=new Set(sl.map(x=>x.id));GEN_ONLY=ONLY;GEN_FORCE=true;let b;try{b=generate(ym,keep)}finally{GEN_ONLY=null;GEN_FORCE=false}
  gapClean(ym,b.a,ONLY);try{erFill(ym,b.a,ONLY,keep)}catch(x){console.error(x)}try{fairBalance(ym,b.a,ONLY)}catch(x){console.error(x)}try{fillTurns(ym,b.a,ONLY,keep)}catch{}
  S.draft={ym,gs,keep,a:b.a,sids:sl.map(x=>x.id),at:Date.now(),tries:(S.draft?.ym===ym?(S.draft.tries||1)+1:1)};logAct(ym+' 자동 초안 만들기 ('+gs.join(',')+')');render();scrollTo({top:0,behavior:'smooth'})}
function draftStat(D){const ym=D.ym,days=mDays(ym),H=holSet(),ppl=people(ym),sl=slots(ym).filter(s=>D.sids.includes(s.id));const names=sl.map(x=>x.name),pids=new Set(sl.flatMap(x=>pool(x,ppl).map(p=>p.id)));
  let is=validate(ym,D.a).issues.filter(i=>i.pid?pids.has(i.pid):names.some(n=>(i.msg||'').startsWith(n)));let empty=0;const erP=new Set(),otP=new Set();for(const d of days)for(const s of slots(ym)){const v=D.a[d]?.[s.id];if(v)(isErShift(s)?erP:otP).add(v)}const erOnly=id=>erP.has(id)&&!otP.has(id);
  for(const d of days)for(const s of sl)if(!isOptSlot(s)&&!D.a[d]?.[s.id]&&!gapSkip(gapsOf(ym),s,d))empty++;
  is=is.filter(i=>!(i.pid&&erOnly(i.pid)&&/연속|간격|주말|평균/.test(i.msg||''))&&!(!i.pid&&/빈칸/.test(i.msg||'')&&sl.some(s=>isOptSlot(s)&&(i.msg||'').startsWith(s.name))));
  const cnt={},hc={};for(const d of days)for(const s of sl){const v=D.a[d]?.[s.id];if(!v)continue;cnt[v]=(cnt[v]||0)+1;if(isHol(d,H))hc[v]=(hc[v]||0)+1}
  const byGrp={};for(const s of sl)for(const p of pool(s,ppl)){(byGrp[s.id]??=[]).push(p.id)}
  const fair=sl.map(s=>{const ps=byGrp[s.id]||[];if(!ps.length)return null;const c=ps.map(id=>cnt[id]||0),h=ps.map(id=>hc[id]||0);return{s,n:ps.length,min:Math.min(...c),max:Math.max(...c),hmin:Math.min(...h),hmax:Math.max(...h)}}).filter(Boolean);
  const capOf=i=>{if(!i.pid)return false;const mine=sl.filter(s=>pool(s,ppl).some(p=>p.id===i.pid));if(!mine.length)return false;const n=Math.min(...mine.map(s=>pool(s,ppl).length)),R=hr(mine[0].dept);
    if(/간격/.test(i.msg||''))return n<=(+R.minGap||0)+1;if(/주말/.test(i.msg||''))return n<=3;return false};
  const rules=is.filter(i=>i.rule);
  return{sl,is,empty,hard:is.filter(i=>i.hard&&!/빈칸/.test(i.msg)),rule:rules.filter(i=>!capOf(i)),cap:rules.filter(capOf),pref:is.filter(i=>i.pref),cnt,hc,fair,ppl}}
function draftSave(){try{S.draft?localStorage.setItem('ocDraft',JSON.stringify(S.draft)):localStorage.removeItem('ocDraft')}catch{}}
function draftHtml(){draftSave();const D=S.draft,ym=D.ym,days=mDays(ym),H=holSet(),T=draftStat(D),ppl=T.ppl,nm=id=>ppl.find(p=>p.id===id)?.name||id,W='일월화수목금토';
  const chip=(n,lab,bad)=>'<div class="dchip '+(n?bad:'ok')+'"><b class="num">'+n+'</b><span>'+lab+'</span></div>';
  const fairBad=T.fair.filter(f=>f.max-f.min>1||(f.n>=4&&f.hmax-f.hmin>1)).length;
  let h='<div class="panel qbox stepbox"><h3>③ 초안 확인 — '+ym.slice(0,4)+'년 '+(+ym.slice(5))+'월 <span class="hint">'+esc(D.gs.map(k=>AGRP.find(x=>x[0]===k)[1]).join(' · '))+(D.tries>1?' · '+D.tries+'번째 초안':'')+'</span></h3>'+
   '<div class="dchips">'+chip(T.empty,'빈칸','bad')+chip(T.hard.length,'전공의법 위반','bad')+chip(T.rule.length,'병원 규칙 경고','warn')+chip(T.pref.length,'불가 희망일 배정','warn')+chip(fairBad,'횟수 차이 2회 이상 그룹','warn')+'</div>';
  const iss=[...T.hard,...T.rule,...T.pref];if(T.cap.length)h+='<p class="hint" style="margin:0 0 6px">인원이 3명 이하라 처음부터 지킬 수 없는 병원 규칙 경고 '+T.cap.length+'건은 위 숫자에서 뺐습니다. 기준을 바꾸려면 ⚙ 설정 → 과별 당직 규칙.</p>';if(iss.length||T.empty)h+='<details class="diss"><summary>확인할 것 '+(iss.length+(T.empty?1:0))+'건 보기</summary><ul>'+(T.empty?'<li class="bad">빈칸 '+T.empty+'개 — 기준을 지키며 넣을 사람이 없는 칸입니다. 표에서 직접 고르세요.</li>':'')+iss.slice(0,40).map(i=>'<li class="'+(i.hard?'bad':'')+'">'+(i.d?(+i.d.slice(5,7))+'/'+(+i.d.slice(8))+' ':'')+(i.pid?esc(nm(i.pid))+' — ':'')+esc(i.msg)+'</li>').join('')+'</ul></details>';
  h+='<div class="dtw"><table class="dtab"><thead><tr><th class="dd">날짜</th>'+T.sl.map(s=>'<th>'+esc(s.name)+'</th>').join('')+'</tr></thead><tbody>';
  for(const d of days){const hol=isHol(d,H),w=pd(d).getDay();h+='<tr class="'+(hol?'hol':'')+'"><th class="dd" scope="row">'+(+d.slice(5,7))+'/'+(+d.slice(8))+' <span class="'+(w===0||H.has(d)?'sun':w===6?'sat':'')+'">'+W[w]+'</span></th>';
    for(const s of T.sl){const v=D.a[d]?.[s.id]||'',ps=pool(s,ppl);h+='<td class="'+(v||isOptSlot(s)?'':'emp')+'"><select data-dc="'+d+'|'+s.id+'" aria-label="'+(+d.slice(5,7))+'월 '+(+d.slice(8))+'일 '+esc(s.name)+'"><option value="">—</option>'+ps.map(p=>'<option value="'+esc(p.id)+'"'+(p.id===v?' selected':'')+'>'+esc(p.name)+'</option>').join('')+(v&&!ps.some(p=>p.id===v)?'<option value="'+esc(v)+'" selected>'+esc(nm(v))+'</option>':'')+'</select></td>'}h+='</tr>'}
  h+='</tbody></table></div>';
  h+='<details class="diss"><summary>사람별 횟수 (공평하게 나뉘었는지)</summary><table class="ftab"><thead><tr><th>당직 그룹</th><th class="n">인원</th><th class="n">한 사람당 횟수</th><th class="n">주말·휴일</th></tr></thead><tbody>'+T.fair.map(f=>'<tr><td>'+esc(f.s.name)+'</td><td class="n">'+f.n+'명</td><td class="n'+(f.max-f.min>1?' warn':'')+'">'+f.min+(f.max!==f.min?'~'+f.max:'')+'회</td><td class="n'+(f.hmax-f.hmin>1&&f.n>=4?' warn':'')+'">'+f.hmin+(f.hmax!==f.hmin?'~'+f.hmax:'')+'회</td></tr>').join('')+'</tbody></table></details>';
  h+='<div class="row stepnav"><span class="row" style="gap:8px"><button id="agBack">← ② 로 돌아가기</button><button id="agAgain">🔄 다시 만들기</button></span><button class="hot" id="agPub">④ 확정하고 병동에 올리기</button></div>'+(T.empty||T.hard.length?'<p class="bad" style="margin:8px 0 0;text-align:right">빈칸·법 위반이 남아 있어도 올릴 수는 있습니다. 가능하면 고친 뒤 올리세요.</p>':'')+'</div>';
  return h}
async function agPublish(btn){const D=S.draft,ym=D.ym;btn.disabled=true;btn.textContent='올리는 중…';const steps=[];let extra='';
  try{const OLD=structuredClone(S.sched[ym]?.a||{}),wasPub=!!S.sched[ym]?.pub;const a=structuredClone(OLD);for(const d of mDays(ym)){a[d]??={};for(const sid of Object.keys(D.a[d]||{}))if(D.a[d][sid])a[d][sid]=D.a[d][sid];for(const sid of D.sids)if(!D.a[d]?.[sid])delete a[d][sid]}
    await setSched(ym,a,{pub:true,appr:{st:'승인',okBy:S.me.id,okName:S.me.name||S.me.id,okAt:Date.now(),note:'자동 초안 확정'}},'자동 초안 확정');
    steps.push([1,ym.slice(0,4)+'년 '+(+ym.slice(5))+'월 당직표 저장·확정']);extra+=changeNotice(ym,OLD,S.sched[ym]?.a||{},wasPub);
    const miss=setupMiss();if(miss.length)steps.push([0,'병동 화면에는 아직 올라가지 않았습니다 — 처음 설정 필요: '+miss.join(', ')]);
    else try{const d=await buildPub();await ghPutV(d);snapSave();steps.push([1,'병동 화면에 올림 — 반영 확인 중'])}catch(x){steps.push([0,'병동 화면에 올리지 못함 — '+(x.message||x)]);if(x.gh)S.ghChk={ok:false,msg:x.message}}
    logAct(ym+' 자동 초안 확정·올리기')}catch(x){steps.push([0,'저장하지 못함 — '+(x.message||x)])}
  S.qRes={steps,extra};S.draft=null;draftSave();render()}
function setMore(on){document.body.classList.toggle('moreOn',on);try{localStorage.setItem('ocMoreOn',on?'1':'0')}catch{}}
