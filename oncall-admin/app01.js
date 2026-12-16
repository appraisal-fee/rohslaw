async function sha(t){const b=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(t));return [...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join('')}
function normDate(t){t=String(t).replace(/[.\/]/g,'-').trim();if(/^\d{8}$/.test(t))return t.slice(0,4)+'-'+t.slice(4,6)+'-'+t.slice(6);if(/^\d{4}-\d{1,2}-\d{1,2}$/.test(t)){const[a,b,c]=t.split('-');return a+'-'+pad(+b)+'-'+pad(+c)}return null}
function parseDates(txt){const out=new Set();for(const part of String(txt).split(/[,\s]+/).filter(Boolean)){const[a,b]=part.split('~').map(normDate);if(!a)continue;if(b){let d=a,g=0;while(d<=b&&g++<370){out.add(d);d=add(d,1)}}else out.add(a)}return [...out].sort()}
async function fileOut(name,blob){const dl=await dlNs();if(dl){try{await dl.save({filename:name,data:blob})}catch(e){if(e?.code!=='declined')alertMsg('파일을 받지 못했습니다 ('+(e?.code||e?.message||e)+')')}return}
  if(inFrame&&window.claude){alertMsg('이 미리보기 창에서는 파일 받기가 허용되지 않았습니다.');return}const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},800)}
function doPrint(){if(inFrame&&window.claude){document.body.classList.remove('qrprint','rpprint');alertMsg('이 미리보기 창에서는 인쇄가 막혀 있습니다. 「이미지 고화질」이나 「엑셀」로 받아 인쇄하세요. 실제 설치본에서는 바로 인쇄됩니다.');return}window.print()}
function download(name,text){fileOut(name,new Blob(['\ufeff'+text],{type:'text/csv;charset=utf-8'}))}
function norm(c){return {plan:c.plan==='B'?'B':(c.plan==='A'||!window.FB_CONFIG)?'A':'B',qr:c.qr!==false,approval:c.approval!==false,holApi:c.holApi||null,holApiAt:c.holApiAt||0,rules:{...DEF_RULES,...(c.rules||{})},hol:c.hol===OLD_DEF_HOL?'':(c.hol??DEF_HOL),slots:c.slots||null,wards:c.wards||null,idOnly:c.idOnly!==false,idOnlyTel:c.idOnlyTel!==false,shifts:c.shifts||DEF_SHIFTS,callLog:c.callLog!==false,autoGrp:c.autoGrp||null,showTel:c.showTel===true,showShared:c.showShared!==false}}
function watchHr(){if(subs['app/hrules'])return;subs['app/hrules']=1;BE.watchDoc('app/hrules',d=>{S.hr=d;if(!document.activeElement?.closest?.('#v-rules')){HR.common=null;HR.by=null}render()})}
function watch(path){if(subs[path])return;subs[path]=1;const[c,id]=path.split('/');
  BE.watchDoc(path,d=>{if(path==='app/config'){S.cfg=d?norm(d):null;S.cfgSaved=!!d}else if(path==='app/private'){S.priv=d||{};holAuto().catch(e=>console.warn('holiday',e))}else if(path==='profs/list')S.profs=d?.items||[];else if(c==='sched'){S.sched[id]=d;try{notifyHist(id,d)}catch(e){console.warn(e)}}else if(c==='leave')S.leave[id]=d;else if(c==='actual')S.actual[id]=d;render()})}
function watchColOnce(key,col,w,cb){if(subs[key])return;subs[key]=1;BE.watchCol(col,x=>{cb(x);render()},w)}
async function logAct(msg){if(!staff())return;try{const id=uid('l');await BE.set('logs/'+id,{id,at:Date.now(),by:S.me.id,msg})}catch(e){console.warn(e)}}

/* ================= 명단 ================= */
function rosterKey(ym){const ks=Object.keys(S.rosters).filter(k=>k<=ym).sort();return ks.length?ks[ks.length-1]:Object.keys(S.rosters).sort()[0]}
function people(ym){const k=rosterKey(ym);if(!k)return [];const tel=S.phones[k]?.tel||{};return (S.rosters[k].people||[]).map(p=>({...p,tel:tel[p.id]||''}))}
function defaultSlots(ppl){const out=[{id:'int-md',name:'인턴 내과계 당직',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'MD',exRot:''},{id:'int-sx',name:'인턴 외과계 당직',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'GS,OS,NS,UR,ET,CS,RM,AN,PS,NU,EY',exRot:''},{id:'int-gp',name:'인턴 산부·소아 당직',dept:'인턴',sub:'',years:'',mode:'auto',level:1,incRot:'GY,PD',exRot:''}];
  for(const d of [...new Set(ppl.filter(p=>p.dept!=='인턴').map(p=>p.dept))]){const n=ppl.filter(p=>p.dept===d&&yr(p)).length;const id='s-'+d;
    if(d==='내과')out.push({id:id+'-1',name:'내과 1차',dept:d,sub:'',years:'1,2',mode:'auto',level:1},{id:id+'-2',name:'내과 2차',dept:d,sub:'',years:'3,4',mode:'auto',level:2});
    else out.push({id,name:d+' 당직',dept:d,sub:'',years:'',mode:n>=3?'auto':'manual',level:1})}
  return out}
function withSpecial(list,ym){const sl=slots(ym);const have=new Set(list.map(w=>w.name));const add=[];for(const W of SPECIAL_WARDS){const o=parseWardLine(W.line,[]);if(have.has(o.name))continue;const ints=new Set(sl.map(s=>s.id));add.push({name:o.name,label:W.label,note:o.note,codes:o.codes,main:o.main,slots:[...sl.filter(s=>o.main.includes(s.dept)&&s.mode!=='turn'&&s.dept!=='인턴').map(s=>s.id),...W.ints.filter(id=>ints.has(id))]})}return add.length?[...list,...add]:list}
function wards(ym){const w=cfg().wards;if(w)return withSpecial(w,ym);return withSpecial(wards0(ym),ym)}
function wards0(ym){const sl=slots(ym),ints=sl.filter(s=>s.dept==='인턴'&&s.mode!=='turn').map(s=>s.id);return WARD_PRESET.split('\n').map(l=>{const o=parseWardLine(l,[]);return{name:o.name,label:wardLabel(o.name),note:o.note,codes:o.codes,main:o.main,slots:[...sl.filter(s=>o.main.includes(s.dept)&&s.mode!=='turn').map(s=>s.id),...ints]}})}
function pool(slot,ppl){const ys=String(slot.years||'').split(/[,\s]+/).filter(Boolean).map(Number);const ex=codes(slot.exRot),inc=codes(slot.incRot);
  return ppl.filter(p=>{if(p.noNight||p.dept!==slot.dept||(slot.sub&&p.sub!==slot.sub)||(ys.length&&!ys.includes(yr(p))))return false;
    if(slot.dept==='인턴'){const rc=codes(rot(p));if(ex.some(x=>rc.includes(x)))return false;if(inc.length&&!inc.some(x=>rc.includes(x)))return false}return true})}
function nextLevel(s,ym){const sl=slots(ym);if(s.next)return sl.find(x=>x.id===s.next)||null;return sl.filter(x=>x.dept===s.dept&&+x.level>+s.level).sort((a,b)=>a.level-b.level)[0]||null}

/* 휴가·희망 */
function leaveMap(ym){const m={};for(const it of (S.leave[ym]?.items||[]))for(const d of it.dates)(m[it.pid]??=new Set).add(d);
  for(const q of S.reqs)if(q.status==='승인'&&LEAVE_T.includes(q.type))for(const d of q.dates)if(ymOf(d)===ym)(m[q.pid]??=new Set).add(d);return m}
function prefMap(ym){const off={},want={};for(const q of S.reqs)if(q.status==='접수'&&PREF_T.includes(q.type))for(const d of q.dates)if(ymOf(d)===ym)((q.type==='당직 희망'?want:off)[q.pid]??=new Set).add(d);return{off,want}}
function dutyNow(){const r=cfg().rules,now=NOW(),t=now.getHours()*60+now.getMinutes(),today=ymd(now);
  if(t<toMin(r.dayStart))return{date:add(today,-1),phase:'night'};if(isHol(today))return{date:today,phase:'hol'};if(t>=toMin(nsOf(today)))return{date:today,phase:'night'};return{date:today,phase:'day'}}
function handover(){const r=cfg().rules,now=NOW(),t=now.getHours()*60+now.getMinutes(),today=ymd(now),w=+r.handMin||0;if(!w)return null;const ds=toMin(r.dayStart),NS=nsOf(today),ns=toMin(NS);
  if(Math.abs(t-ds)<=w)return{at:r.dayStart,list:[{date:add(today,-1),label:'교대 전 · ~'+r.dayStart},...(isHol(today)?[{date:today,label:'교대 후 · '+r.dayStart+'~'}]:[{regular:true,label:'교대 후 · '+r.dayStart+'~ 정규 근무'},{date:today,label:'오늘 밤 당직 · '+NS+'~'}])]};
  if(!isHol(today)&&Math.abs(t-ns)<=w)return{at:NS,list:[{regular:true,label:'교대 전 · ~'+NS+' 정규 근무'},{date:today,label:'교대 후 · '+NS+'~'}]};return null}
function hr(dept){const c=hrDoc(),cm=c.common||{},o=c.byDept?.[dept]||{};const base={...DEF_HR,...cm,quota:{...DEF_HR.quota,...(cm.quota||{})}};
  const out={...base,quota:{...base.quota}};for(const[k,v]of Object.entries(o)){if(k==='quota'){for(const[y,q]of Object.entries(v||{}))if(q!==''&&q!=null)out.quota[y]=q}else if(v!==''&&v!=null)out[k]=v}return out}
function parseRange(s){s=String(s??'').trim();if(!s)return null;let m=s.match(/^(\d*)\s*[~\-]\s*(\d*)$/);if(m)return[m[1]===''?0:+m[1],m[2]===''?99:+m[2]];m=s.match(/^\d+$/);return m?[+s,+s]:null}
function quotaOf(p){const R=hr(p.dept);const q=parseRange(R.quota[qkey(p)]);if(!q)return null;const c=isChief(p)?+R.chiefCut||0:0;return[Math.max(0,q[0]-c),Math.max(0,q[1]-c)]}
function ruleCtx(ym){const prevK=rosterKey(shiftYm(ym,-1)),curK=rosterKey(ym);const prevP=prevK&&prevK!==curK?Object.fromEntries(S.rosters[prevK].people.map(p=>[p.id,p])):null;
  const newbie=new Set(),rotNew=new Set();if(prevP)for(const p of people(ym)){if(!prevP[p.id])newbie.add(p.id);else if(p.dept==='인턴'&&rot(p)&&rot(prevP[p.id])!==rot(p))rotNew.add(p.id)}return{newbie,rotNew}}
/* 한 사람을 d일 s당직 그룹에 넣을 때 어기는 병원 규칙 목록 (o: 그 사람의 당직일 index Set, 자기 자신 제외) */
function ruleBreaks(p,d,s,o,X){const R=hr(p.dept),i=di(d),dw=pd(d).getDay(),dom=+d.slice(8),out=[];
  const q=quotaOf(p);if(q&&(X.cnt[p.id]||0)>=q[1])out.push('월 상한 '+q[1]+'회');
  for(let k=2;k<=(+R.minGap||1);k++)if(o&&(o.has(i-k)||o.has(i+k))){out.push('당직 간격 '+R.minGap+'일 미만');break}
  if(+R.weekMax&&(X.wk[p.id+'|'+weekKey(d)]||0)>=+R.weekMax)out.push('한 주 '+R.weekMax+'회 초과');
  if([5,6,0].includes(dw)&&o){const fri=i-({5:0,6:1,0:2}[dw]);if(R.wkendOnce&&[fri,fri+1,fri+2].some(x=>x!==i&&o.has(x)))out.push('한 주말 2번');
    if(+R.wkendGap&&dw!==5)for(let g=1;g<=+R.wkendGap;g++)if([fri+1,fri+2].some(x=>o.has(x+7*g)||o.has(x-7*g))){out.push('주말 연속 (쉬는 주말 '+R.wkendGap+')');break}}
  if(R.wkendMax!==''&&R.wkendMax!=null&&X.isHol(d)&&(X.hc[p.id]||0)>=+R.wkendMax)out.push('주말·공휴일 월 '+R.wkendMax+'회 초과');
  if(dowList(p.dowOff).includes(dw))out.push('불가 요일('+DOWS[dw]+')');
  if(R.sameSub&&p.sub)for(const s2 of X.slots)if(s2.id!==s.id&&s2.dept===s.dept&&s2.level!==s.level){const v=X.a[d]?.[s2.id];if(v&&X.byId[v]?.sub===p.sub){out.push('1·2차 같은 분과('+p.sub+')');break}}
  if(+R.newbieDays&&X.ctx.newbie.has(p.id)&&dom<=+R.newbieDays)out.push('새로 온 첫 '+R.newbieDays+'일');
  if(p.dept==='인턴'&&+R.rotDays&&X.ctx.rotNew.has(p.id)&&dom<=+R.rotDays)out.push('순환 첫 '+R.rotDays+'일');
  return out}
function ruleBonus(p,d,X){let b=0;const q=quotaOf(p);if(q&&(X.cnt[p.id]||0)<q[0])b+=15*(q[0]-(X.cnt[p.id]||0));if(dowList(p.dowFix).includes(pd(d).getDay()))b+=30;return b}

/* ================= 자동 편성 ================= */
function weekKey(d){const x=pd(d);x.setDate(x.getDate()-(x.getDay()+6)%7);return ymd(x)}
function yearBase(ym,incl){const H=holSet(),tot={},hol={};for(const k of tyMonths(tyOf(ym)).filter(k=>incl?k<=ym:k<ym)){for(const[d,row]of Object.entries(S.sched[k]?.a||{}))for(const v of DV(row)){tot[v]=(tot[v]||0)+1;if(isHol(d,H))hol[v]=(hol[v]||0)+1}}return{tot,hol}}
function generate(ym,keep){const days=mDays(ym),H=holSet(),r=cfg().rules,all=slots(ym),sl=all.filter(s=>isAutoS(s)&&(!GEN_ONLY||GEN_ONLY.has(s.id))),ppl=people(ym),L=leaveMap(ym),P=prefMap(ym),YB=yearBase(ym),ctx=ruleCtx(ym),byId=Object.fromEntries(ppl.map(p=>[p.id,p]));
  const prev=S.sched[shiftYm(ym,-1)]?.a||{},next=S.sched[shiftYm(ym,1)]?.a||{},cur=S.sched[ym]?.a||{};
  const pools=Object.fromEntries(sl.map(s=>[s.id,pool(s,ppl)]));const HC={};const isH=d=>HC[d]??=isHol(d,H);
  const WK=Object.fromEntries(days.map(d=>[d,weekKey(d)])),slS=[...sl].sort((x,y)=>pools[x.id].length-pools[y.id].length||x.level-y.level);
  let best=null;const G0=gapsOf(ym);
  for(let it=0;it<80;it++){
    const a={};for(const d of days){a[d]={};for(const s of all){const v=cur[d]?.[s.id];if(v&&(keep||s.mode!=='auto'||(GEN_ONLY&&!GEN_ONLY.has(s.id)))){if(isAutoS(s)&&(!GEN_ONLY||GEN_ONLY.has(s.id))&&byId[v]){if(gapSkip(G0,s,d))continue;const W=dutyWin(s,d);if(gapPersonal(G0,byId[v],W[0],W[1]).length)continue}a[d][s.id]=v}}}
    const on={};const mark=(p,d)=>(on[p]??=new Set).add(di(d));
    for(const src of [prev,next])for(const[d,row]of Object.entries(src))for(const v of DV(row))mark(v,d);
    for(const d of days)for(const v of DV(a[d]))mark(v,d);
    const cnt={},hc={},wk={};const inc=(p,d)=>{cnt[p]=(cnt[p]||0)+1;if(isH(d))hc[p]=(hc[p]||0)+1;const k=p+'|'+WK[d];wk[k]=(wk[k]||0)+1};
    for(const d of days)for(const v of DV(a[d]))inc(v,d);
    const X={cnt,hc,wk,a,slots:all,byId,ctx,isHol:isH};
    const sh=x=>x.map(v=>[Math.random(),v]).sort((p,q)=>p[0]-q[0]).map(v=>v[1]);
    const order=it%2?[...sh(days.filter(isH)),...sh(days.filter(d=>!isH(d)))]:[...days.filter(isH),...days.filter(d=>!isH(d))];
    const in28=(o,i)=>{if(!o)return 0;let c=0,c2=0;for(let k=-27;k<=27;k++)if(o.has(i+k)){if(k<=0)c++;if(k>=0)c2++}return Math.max(c,c2)};
    // 인원이 적은 당직 그룹: 지난달 마지막 당직 순서를 이어 순환 배치
    if(it%4!==3)for(const s of slS){const ps=pools[s.id];const Rr=hr(s.dept);if(!ps.length||ps.length>Math.max(1,+Rr.minGap||1)+2)continue;const d0=di(days[0]);
      const last=p=>{let m=-1e9;for(const x of on[p.id]||[])if(x<d0)m=Math.max(m,x);return m};
      const cyc=[...ps].sort((x,y)=>last(x)-last(y)||Math.random()-.5);if(it%4===2)cyc.push(cyc.shift());let ptr=0;
      for(const d of days){if(a[d][s.id])continue;const i=di(d);
        for(let t=0;t<cyc.length;t++){const p=cyc[(ptr+t)%cyc.length],o=on[p.id];
          if(L[p.id]?.has(d)||Object.values(a[d]).includes(p.id)||(o&&(o.has(i)||o.has(i-1)||o.has(i+1)))||(wk[p.id+'|'+WK[d]]||0)>=nwm(p,r)||in28(o,i)>=nwm(p,r)*4||P.off[p.id]?.has(d))continue;
          a[d][s.id]=p.id;mark(p.id,d);inc(p.id,d);ptr=(ptr+t+1)%cyc.length;break}}}
    let empty=0,prefHit=0,ruleHit=0;
    for(const d of order){const hol=isH(d),i=di(d);
      for(const s of slS){if(a[d][s.id])continue;if(gapSkip(G0,s,d))continue;const W0=dutyWin(s,d);
        // 법 기준: 절대 조건
        const cands=pools[s.id].filter(p=>{const id=p.id,o=on[id];if(L[id]?.has(d))return false;if(gapPersonal(G0,p,W0[0],W0[1]).length)return false;if(o&&(o.has(i)||o.has(i-1)||o.has(i+1)))return false;if((wk[id+'|'+WK[d]]||0)>=nwm(p,r))return false;return in28(o,i)<nwm(p,r)*4});
        if(!cands.length){empty++;continue}
        let bp=null,bs=1e9,bb=null;for(const p of cands){const id=p.id,o=on[id];const br=ruleBreaks(p,d,s,o,X);
          let sc=br.length*1000+(cnt[id]||0)*10*days.length/Math.max(1,days.length-(L[id]?.size||0))+(YB.tot[id]||0)*1.5+(hol?((hc[id]||0)+(YB.hol[id]||0))*25:0)+(wk[id+'|'+WK[d]]||0)*6+Math.random()*4-ruleBonus(p,d,X);
          if(o&&(o.has(i-2)||o.has(i+2)))sc+=7;if(o&&(o.has(i-3)||o.has(i+3)))sc+=2;if(P.off[id]?.has(d))sc+=400;if(P.want[id]?.has(d))sc-=18;if(sc<bs){bs=sc;bp=p;bb=br}}
        if(bb.length)ruleHit++;if(P.off[bp.id]?.has(d))prefHit++;a[d][s.id]=bp.id;mark(bp.id,d);inc(bp.id,d)}}
    let spread=0;for(const s of sl){const ps=pools[s.id];if(!ps.length)continue;const cs=ps.map(p=>cnt[p.id]||0),hs=ps.map(p=>(hc[p.id]||0)+(YB.hol[p.id]||0));spread+=Math.max(...cs)-Math.min(...cs)+2*(Math.max(...hs)-Math.min(...hs))}
    const iss=validate(ym,a).issues;const v=iss.filter(x=>x.hard).length,rv=iss.filter(x=>x.rule).length;const score=empty*5000+v*1000+rv*80+prefHit*60+spread;
    if(!best||score<best.score)best={a,score,empty,v,rv,prefHit}}
  repair(ym,best.a);const iss=validate(ym,best.a).issues;const P2=prefMap(ym);
  best.v=iss.filter(x=>x.hard).length;best.rv=iss.filter(x=>x.rule).length;best.empty=iss.filter(x=>x.hard&&!x.pid&&/빈칸/.test(x.msg)).length;best.prefHit=iss.filter(x=>x.pref).length;
  return best}
