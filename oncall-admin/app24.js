document.addEventListener('click',async e=>{const t=e.target.closest('button');if(!t||t.closest('#loginForm')&&t.id!=='lgCancel')return;const ym=S.month||curYm();const D=t.dataset;
 try{
  if(t.id==='outBtn'){await BE.logout();LS.set('qrkey',null);const u=new URL(location.href);u.searchParams.delete('w');history.replaceState(null,'',u.pathname+u.search);location.reload();return}
  if(t.id==='pwBtn'){gateMode='change';render();return}
  if(t.id==='lgCancel'){gateMode='login';$('#lgErr').textContent='';render();return}
  if(D.ward){S.ward=D.ward;LS.set('ward',S.ward);render();return}
  if(t.id==='tPrev'||t.id==='tNext'){S.tMonth=shiftYm(S.tMonth||curYm(),t.id==='tPrev'?-1:1);render();return}
  if(t.id==='myPrev'||t.id==='myNext'){S.myMonth=shiftYm(S.myMonth||ymOf(ymd(NOW())),t.id==='myPrev'?-1:1);render();return}
  if(t.id==='tPrint'){const sz=$('#tPaper').value;let st=document.getElementById('pgsz');if(!st){st=document.createElement('style');st.id='pgsz';document.head.appendChild(st)}st.textContent='@page{size:'+sz+' landscape;margin:8mm}';document.body.classList.toggle('a3',sz==='A3');setTimeout(()=>doPrint(),50);return}
  if(D.shift){S.shift=D.shift;LS.set('shift',S.shift);render();return}
  if(D.sq){const[f,t2]=searchRange(D.sq);$('#sFrom').value=f.replaceAll('-','');$('#sTo').value=t2.replaceAll('-','');render();return}
  if(D.rkind){REG.kind=D.rkind;REG.edit=null;render();return}
  if(t.id==='rAdd'){REG.edit={};$('#rMsg').textContent='';regForm();$('#fName')?.focus();return}
  if(D.redit!==undefined){const p=S.rosters[curRosterKey()].people[+D.redit];REG.kind=p.dept==='인턴'?'인턴':'전공의';REG.edit={p,i:+D.redit};render();setTimeout(()=>{regForm();$('#pForm').scrollIntoView({block:'nearest'})},30);return}
  if(t.id==='fCancel'){REG.edit=null;regForm();return}
  if(t.id==='fSave'){t.disabled=true;try{await saveRosterPerson()}finally{t.disabled=false}return}
  if(t.id==='fDel'){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='한 번 더 눌러 빼기 (이 달 명단에서만)';return}const k=curRosterKey();const Rr=structuredClone(S.rosters[k]);const p=Rr.people.splice(REG.edit.i,1)[0];await BE.set('rosters/'+k,{...Rr,at:Date.now()});logAct('명단에서 뺌: '+p.name+' · '+k);$('#rMsg').textContent=p.name+'을(를) '+k+' 명단에서 뺐습니다. 이미 짠 당직표의 칸은 그대로이니 월 당직표에서 확인하세요.';REG.edit=null;render();return}
  if(t.id==='rNewMonth'){const ks=Object.keys(S.rosters).sort();if(!ks.length){$('#rMsg').textContent='복사할 명단이 없습니다. 엑셀로 먼저 불러오세요.';return}const last=ks[ks.length-1],nk=shiftYm(last,1);
    if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent=last+' → '+nk+' 복사하려면 한 번 더';return}t.dataset.arm='';t.textContent='새 달 명단 만들기';
    const Rr=structuredClone(S.rosters[last]);await BE.set('rosters/'+nk,{...Rr,ym:nk,title:nk.replace('-','년 ')+'월 전공의 현황',base:nk.replace('-','.')+'.01.부 기준 ('+last+' 복사)',at:Date.now()});await BE.set('phones/'+nk,{ym:nk,tel:structuredClone(S.phones[last]?.tel||{})});
    logAct('새 달 명단: '+last+' → '+nk);$('#rSel').value=nk;$('#rMsg').textContent=nk+' 명단을 만들었습니다. 인턴 순환과·입퇴사만 고치면 됩니다.';render();return}
  if(t.id==='rAcc'){const k=curRosterKey();const ppl=people(k);let n=0,skip=0;t.disabled=true;const Rr=structuredClone(S.rosters[k]);
    for(const p of ppl){if(p.acc||S.logins.some(a=>a.id===p.id))continue;if(await BE.get('logins/'+p.id)){Rr.people.find(x=>x.id===p.id).acc=true;continue}const pw=String(p.tel||'').replace(/\D/g,'').slice(-8);if(pw.length<8){skip++;continue}
      try{await BE.createAccount({id:p.id,role:'res',name:p.name,ward:'',pid:p.id},pw);Rr.people.find(x=>x.id===p.id).acc=true;n++;t.textContent='만드는 중… '+n}catch(x){skip++}if(BE.mode==='fb')await new Promise(r=>setTimeout(r,400))}
    await BE.set('rosters/'+k,Rr);t.disabled=false;t.textContent='로그인 계정 없는 사람 만들기';logAct('전공의 계정 '+n+'개 생성 ('+k+')');$('#rMsg').textContent='계정 '+n+'개를 만들었습니다'+(skip?' · '+skip+'명은 연락처가 없거나 실패해 건너뜀':'')+'. 아이디는 사번, 처음 비밀번호는 휴대폰 번호 뒤 8자리입니다.';render();return}
  if(D.grp){S.grp=D.grp;render();return}
  if(D.copy){try{await navigator.clipboard.writeText(D.copy);t.textContent='복사됨'}catch(_){t.textContent='번호를 길게 눌러 복사'}return}
  /* 콜 */
  if(D.call){const id=uid('c');await BE.set('calls/'+id,{id,at:+NOW(),date:D.date,ym:ymOf(D.date),ward:S.ward,slotId:D.call,pid:D.pid||'',by:S.me.id,status:'연락'});return}
  if(D.cres||D.cno){const c=S.calls.find(x=>x.id===(D.cres||D.cno));if(!c)return;await BE.set('calls/'+c.id,{...c,status:D.cres?'응답':'무응답',resAt:D.cres?+NOW():(c.resAt||null)});return}
  /* 전공의 신청 */
  if(t.id==='rqAdd'){const dates=parseDates($('#rqD').value);if(!dates.length){$('#rqD').focus();return}const type=$('#rqT').value,isPref=PREF_T.includes(type);
    if(type==='당직 불가 희망'){const r={prefOffMax:offMaxOf(pName(S.me.pid)||{dept:''})};for(const m of new Set(dates.map(ymOf))){const n=S.reqs.filter(q=>q.pid===S.me.pid&&q.type===type&&q.status==='접수').flatMap(q=>q.dates).filter(d=>ymOf(d)===m).length+dates.filter(d=>ymOf(d)===m).length;if(n>r.prefOffMax){$('#rqMsg').innerHTML='<span class="bad">'+m+' 당직 불가 희망은 '+r.prefOffMax+'일까지입니다 (이번 신청 포함 '+n+'일).</span>';return}}}
    const id=uid('r');const sub=!isPref&&!$('#rqSub').hidden?$('#rqSub').value:'';if(!isPref&&LEAVE_SUB[type]&&!sub){$('#rqMsg2').textContent='세부 종류를 고르세요.';return}await BE.set('reqs/'+id,{id,pid:S.me.pid,name:S.me.name,type,sub,dates,reason:$('#rqWhy').value.trim(),status:isPref?'접수':'신청',at:Date.now()});$('#rqD').value='';$('#rqWhy').value='';return}
  if(D.rqcancel){const q=S.reqs.find(x=>x.id===D.rqcancel);if(q)await BE.set('reqs/'+q.id,{...q,status:'취소',at2:Date.now()});return}
  if(D.rqok||D.rqno){const q=S.reqs.find(x=>x.id===(D.rqok||D.rqno));if(!q)return;const st=D.rqok?'승인':'반려';if(D.rqok&&!document.querySelector('[data-rqchief="'+q.id+'"]')?.checked){alertMsg('휴가는 임상과장을 경유해 승인합니다 (수련규정 제42조). 「임상과장 경유」를 체크한 뒤 승인하세요.');return}await BE.set('reqs/'+q.id,{...q,status:st,chief:!!D.rqok,by:S.me.id,at2:Date.now()});logAct((pName(q.pid)?.name||'')+' '+q.type+' '+q.dates.length+'일 '+st);return}
  /* 교환 */
  if(D.swapopen){S.swapFor=D.swapopen;render();return}
  if(t.id==='swClose'){S.swapFor=null;render();return}
  if(t.id==='swSend'){const[d,sid]=S.swapFor.split('|');const to=$('#swTo').value,kind=$('#swKind').value,d2=kind==='맞교환'?$('#swDate2').value:'';if(!to||(kind==='맞교환'&&!d2)){$('#swMsg').textContent='상대와 상대 당직일을 고르세요.';return}
    const id=uid('w');await BE.set('swaps/'+id,{id,from:S.me.pid,to,slotId:sid,date:d,date2:d2,kind,status:'상대 동의 대기',at:Date.now()});S.swapFor=null;render();return}
  if(D.swagree||D.swrefuse||D.swcancel){const x=S.swaps[D.swagree||D.swrefuse||D.swcancel];if(!x)return;await BE.set('swaps/'+x.id,{...x,status:D.swagree?'승인 대기':D.swrefuse?'거절':'취소',at2:Date.now()});return}
  if(D.swok){const x=S.swaps[D.swok];if(!document.querySelector('[data-swchief="'+x.id+'"]')?.checked){alertMsg('당직자를 바꿀 때는 임상과장에게 통보해야 합니다 (수련규정 제27조③). 「임상과장 통보함」을 체크한 뒤 승인하세요.');return}const pv=swapPreview(x);if(!pv.ok){alertMsg(pv.msg);return}if(pv.added){alertMsg('전공의법 위반이 생겨 승인할 수 없습니다.');return}
    await setSched(pv.ym,pv.a,null,'교환 승인 ('+(pName(x.from)?.name||'')+' → '+(pName(x.to)?.name||'')+')');await BE.set('swaps/'+x.id,{...x,status:'승인',chief:true,by:S.me.id,at2:Date.now()});logAct('교환 승인: '+(pName(x.from)?.name||'')+' → '+(pName(x.to)?.name||'')+' '+x.date+(x.date2?' ↔ '+x.date2:''));return}
  if(D.swno){const x=S.swaps[D.swno];await BE.set('swaps/'+x.id,{...x,status:'반려',by:S.me.id,at2:Date.now()});logAct('교환 반려: '+(pName(x.from)?.name||''));return}
  /* 월 편성 */
  if(t.id==='mPrev'||t.id==='mNext'){S.month=shiftYm(ym,t.id==='mPrev'?-1:1);render();return}
  if(t.id==='genBtn'){if(!people(ym).length){$('#genMsg').textContent='이 달에 쓸 명단이 없습니다.';return}const sc=S.sched[ym];const filled=sc&&Object.values(sc.a||{}).some(r=>Object.keys(r).length);
    if(isDept()&&S.sched[ym]?.pub){$('#genMsg').textContent='확정된 달은 과에서 바꿀 수 없습니다. 수련교육부에 요청하세요.';return}if(isDept()&&['제출','점검완료'].includes(S.sched[ym]?.deptSt?.[S.me.ward]?.st)){$('#genMsg').textContent='제출한 당직표입니다. 고치려면 「제출 취소」를 먼저 누르세요.';return}if(filled&&!$('#keepChk').checked&&D.arm!=='1'){t.dataset.arm='1';t.textContent='한 번 더 누르면 덮어씁니다';return}
    t.dataset.arm='';t.textContent='편성 중…';t.disabled=true;await new Promise(r=>setTimeout(r,30));const ONLY=genOnly(ym);GEN_ONLY=ONLY;let b;try{b=generate(ym,$('#keepChk').checked)}finally{GEN_ONLY=null}gapClean(ym,b.a,ONLY);const nT=fillTurns(ym,b.a,ONLY,$('#keepChk').checked);if(isDept()){const sc0=S.sched[ym];await setSched(ym,b.a,null,S.me.ward+' 자동 편성')}else await setSched(ym,b.a,{pub:false,appr:null},'자동 재편성');t.disabled=false;t.textContent='규칙대로 자동 편성';
    if(ONLY){const sl=slots(ym).filter(x=>ONLY.has(x.id)),names=sl.map(x=>x.name),ppl=new Set(sl.flatMap(x=>pool(x,people(ym)).map(p=>p.id)));const is=validate(ym,b.a).issues.filter(i=>i.pid?ppl.has(i.pid):names.some(n=>(i.msg||'').startsWith(n)));b.empty=is.filter(i=>!i.pid&&/빈칸/.test(i.msg)).length;b.v=is.filter(i=>i.hard).length-b.empty;b.rv=is.filter(i=>i.rule).length;b.prefHit=is.filter(i=>i.pref).length}
    logAct(ym+' 자동 편성 (빈칸 '+b.empty+', 법 경고 '+b.v+', 병원 규칙 '+b.rv+', 불가희망 '+b.prefHit+')');if(ONLY)setTimeout(()=>{$('#genMsg').textContent=$('#genMsg').textContent.replace('편성 완료','편성 완료 ('+(isDept()?S.me.ward:'인턴')+'만)')},0);$('#genMsg').textContent='편성 완료 — 빈칸 '+b.empty+'개 · 전공의법 위반 '+b.v+'건 · 병원 규칙 못 지킴 '+b.rv+'건 · 불가 희망일 배정 '+b.prefHit+'건. 빈칸은 법 기준을 지킬 사람이 없는 칸이니 수동 당직 그룹·교수 당직으로 채우세요.';return}
  if(t.id==='pubBtn'){await pubClick(ym);return}
  if(t.id==='csvBtn'||t.id==='copyBtn'){const sl=slots(ym),sc=S.sched[ym]?.a||{};const rows=[['날짜',...sl.map(s=>s.name)],...mDays(ym).map(d=>[fmtD(d),...sl.map(s=>{const v=sc[d]?.[s.id];return pName(v)?.name||v||''})])];
    if(t.id==='copyBtn'){try{await navigator.clipboard.writeText(rows.map(r=>r.join('\t')).join('\n'));t.textContent='복사됨 — 엑셀에 붙여넣기'}catch(_){t.textContent='복사 실패'}return}download('당직표_'+ym.replace('-','')+'.csv',csv(rows));return}
  if(t.id==='lvAdd'){const dates=parseDates($('#lvD').value);if(!dates.length){$('#lvD').focus();return}const cur=S.leave[ym]||{ym,items:[]};await BE.set('leave/'+ym,{ym,items:[...cur.items,{pid:$('#lvP').value,dates,reason:$('#lvR').value}]});logAct('제외일 추가: '+(pName($('#lvP').value)?.name||'')+' '+$('#lvR').value+' '+dates.length+'일');$('#lvD').value='';return}
  if(D.lvdel){const cur=S.leave[ym];await BE.set('leave/'+ym,{ym,items:cur.items.filter((_,i)=>i!=D.lvdel)});return}
  /* 콜·통계 받기 */
  if(t.id==='cCsv'){download('콜기록.csv',csv([['연락 시각','병동','당직','당직 의사','상태','응답 시각','응답까지(분)','기록자'],...callRows().map(c=>[fmtT(c.at),c.ward,slots(ymOf(c.date)).find(s=>s.id===c.slotId)?.name||c.slotId,pName(c.pid)?.name||'',c.status,c.resAt?fmtT(c.resAt):'',c.resAt?Math.round((c.resAt-c.at)/60000):'',c.by])]));return}
  if(t.id==='stCsv'){const s=S._stats;if(!s)return;download('당직통계_'+s.yy+'수련연도.csv',csv([['성명','소속',...s.MS.map(k=>(+k.slice(5))+'월'),'합계','주말·공휴일','당직 제외일','미수련 휴가','추가수련','받은 콜','무응답'],...s.list.map(x=>[x.p.name,x.p.dept,...s.MS.map((_,i)=>x.o.m[i]?.[0]||0),x.o.tot,x.o.hol,x.o.lv,x.o.miss,Math.max(0,x.o.miss-30),x.o.calls,x.o.no])]));return}
  /* 명단 */
  if(t.id==='impSave'&&impBuf){const{tel,...r}=impBuf;if(!r.quota)delete r.quota;await BE.set('rosters/'+r.ym,{...r,at:Date.now()});await BE.set('phones/'+r.ym,{ym:r.ym,tel});logAct('명단 저장: '+r.base);$('#importPrev').innerHTML='<p class="good">'+esc(r.base)+' 명단을 저장했습니다.</p>';impBuf=null;return}
  /* 설정 */
  if(t.id==='hrSave'){HR.common=hrRead($('#hrCommon'),false);HR.by[HR.dept]=hrRead($('#hrDeptForm'),true);for(const k of Object.keys(HR.by))if(!Object.keys(HR.by[k]).length)delete HR.by[k];
    await BE.set('app/hrules',{...hrDoc(),common:HR.common,byDept:HR.by,at:Date.now()});$('#hrMsg').textContent='저장했습니다. 다음 자동 편성부터 적용됩니다.';logAct('편성 규칙 저장');return}
  if(t.id==='slotAdd'){ED.slots.push({id:'s'+Date.now().toString(36),name:'새 당직 그룹',dept:'',sub:'',years:'',mode:'manual',level:3});render();return}
  if(t.id==='slotReset'){ED.slots=defaultSlots(people(curYm()));render();return}
  if(D.sdel){const id=ED.slots[D.sdel].id;ED.slots.splice(+D.sdel,1);ED.wards.forEach(w=>w.slots=w.slots.filter(x=>x!==id));render();return}
  if(D.wt){const w=ED.wards[D.wt],id=D.sid;w.slots=w.slots.includes(id)?w.slots.filter(x=>x!==id):[...w.slots,id];render();return}
  if(t.id==='wardAdd'){ED.wards.push({name:'새 병동',slots:[]});render();return}
  if(D.wdel){ED.wards.splice(+D.wdel,1);render();return}
  if(t.id==='saveCfg'){const rules={};$$('[data-rule]').forEach(i=>{const k=i.dataset.rule;rules[k]=/Start/.test(k)?i.value.trim():+i.value||0});
    await BE.set('app/config',{...(S.cfg||{}),qr:$('#qrCfg').checked,approval:$('#apprCfg').checked,holApi:cfg().holApi||null,holApiAt:cfg().holApiAt||0,anniv:{on:$('#annOn').checked,name:$('#annName').value.trim()||'개원 기념일',note:$('#annNote').value.trim()||'오전 진료'},rules,hol:$('#hol').value,slots:ED.slots,wards:ED.wards,idOnly:$('#idOnly').checked,idOnlyTel:$('#idOnlyTel').checked,shifts:$('#shiftsCfg').value.trim()||DEF_SHIFTS,callLog:$('#callLogCfg').checked,at:Date.now()});$('#cfgMsg').textContent='저장했습니다.';logAct('규칙·병동 설정 저장');return}
  /* 계정 */
  if(t.id==='accBase'){const out=[];const wn=wards(curYm()).map(w=>w.name);const want=[['edu01','edu','수련교육부 1',''],['edu02','edu','수련교육부 2','']];
    t.disabled=true;for(const[id,role,name,ward]of want){if(S.logins.some(a=>a.id===id))continue;const pw=newPw();try{await BE.createAccount({id,role,name,ward,pid:''},pw);out.push([id,name,pw])}catch(x){out.push([id,'실패: '+x.message,''])}}t.disabled=false;
    showAccOut(out,'기본 계정');logAct('기본 계정 '+out.length+'개 생성');return}
  if(t.id==='accDept'){const out=[];t.disabled=true;let n=0;for(const d of resDepts(curYm())){n++;const id='dept'+pad(n);if(S.logins.some(a=>a.id===id))continue;const pw=newPw();try{await BE.createAccount({id,role:'dept',name:d+' 당직 담당',ward:d,pid:''},pw);out.push([id,d+' 당직 담당',pw])}catch(x){out.push([id,'실패: '+x.message,''])}}t.disabled=false;showAccOut(out,'과 계정');logAct('과 계정 '+out.length+'개 생성');return}
  if(t.id==='accWard'){const out=[];const wn=wards(curYm()).map(w=>w.name);t.disabled=true;for(const[i,n]of wn.entries()){const id='ward'+pad(i+1);if(S.logins.some(a=>a.id===id))continue;const pw=newPw();try{await BE.createAccount({id,role:'ward',name:n.replace('(예시)',''),ward:n,pid:''},pw);out.push([id,n.replace('(예시)',''),pw])}catch(x){out.push([id,'실패: '+x.message,''])}}t.disabled=false;showAccOut(out,'병동 계정');logAct('병동 계정 '+out.length+'개 생성');return}
  if(t.id==='accRes'){const ppl=people(curYm());if(!ppl.length){showAccOut([],'명단이 없습니다');return}const out=[];t.disabled=true;let n=0;
    for(const p of ppl){if(S.logins.some(a=>a.id===p.id))continue;const pw=String(p.tel||'').replace(/\D/g,'').slice(-8);if(pw.length<8){out.push([p.id,p.name+' — 연락처가 없어 건너뜀','']);continue}
      try{await BE.createAccount({id:p.id,role:'res',name:p.name,ward:'',pid:p.id},pw);n++;t.textContent='만드는 중… '+n}catch(x){out.push([p.id,p.name+' 실패: '+x.message,''])}if(BE.mode==='fb')await new Promise(r=>setTimeout(r,400))}
    t.disabled=false;t.textContent='전공의 계정 일괄 만들기';showAccOut([['','전공의 '+n+'명 계정 생성 — 처음 비밀번호는 각자 휴대폰 번호 뒤 8자리','']].concat(out),'전공의 계정');logAct('전공의 계정 '+n+'개 생성');return}
  if(t.id==='accAdd'){let n=1;while(S.logins.some(a=>a.id==='user'+pad(n)))n++;const id='user'+pad(n),pw=newPw();await BE.createAccount({id,role:'ward',name:'새 계정',ward:'',pid:''},pw);showAccOut([[id,'새 계정',pw]],'계정 추가');logAct(id+' 계정 추가');return}
  if(D.apw){const pw=newPw();await BE.reissue(D.apw,pw);const el=document.getElementById('pw-'+D.apw);if(el)el.textContent=pw;logAct(D.apw+' 비밀번호 재발급');return}
  if(D.adel){if(t.dataset.arm!=='1'){t.dataset.arm='1';t.textContent='한 번 더 눌러 삭제';return}await BE.removeAccount(D.adel);logAct(D.adel+' 계정 삭제');return}
 }catch(x){console.error(x);alertMsg('처리하지 못했습니다: '+(x.message||x))}});
