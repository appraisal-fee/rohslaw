function wideConvert(rows,ymGuess){
  const isDay=v=>{const t=String(v??'').trim();return /^\d{1,2}$/.test(t)&&+t>=1&&+t<=31};
  let r0=-1,best=0;for(let i=0;i<Math.min(rows.length,12);i++){const n=(rows[i]||[]).filter(isDay).length;if(n>best){best=n;r0=i}}if(best<15)return null;
  const D=rows[r0];const dcol={};let firstK=1e9;(D||[]).forEach((v,k)=>{if(isDay(v)){dcol[k]=+String(v).trim();if(k<firstK)firstK=k}});
  // 달 알아내기
  let ym=ymHint(rows.slice(0,r0+1))||null;if(!ym){const pre=(D||[]).slice(0,firstK).map(v=>String(v??'')).find(v=>/^\d{1,2}\/\d{1,2}$/.test(v.trim()));if(pre){const m=+pre.split('/')[0]%12+1;const base=ymGuess||curYm();const y0=+base.slice(0,4);const c=[y0-1,y0,y0+1].map(y=>y+'-'+pad(m)).sort((a,b)=>Math.abs(ymDiff(a,base))-Math.abs(ymDiff(b,base)))[0];ym=c}}
  ym=ym||ymGuess||curYm();
  const labK=[];for(let k=0;k<firstK;k++){const t=String(D?.[k]??'').trim();if(/^\d{1,2}\/\d{1,2}$/.test(t))continue;labK.push(k)}
  let body=rows.slice(r0+1).map((r,i)=>({r,i:r0+1+i}));
  body=body.filter(({r})=>{const vs=Object.keys(dcol).map(k=>String(r[k]??'').trim()).filter(Boolean);if(vs.length&&vs.every(v=>/^[월화수목금토일]$/.test(v)))return false;return r.some(v=>String(v??'').trim()!=='')});
  body=body.filter(({r})=>{const vs=Object.keys(dcol).map(k=>cleanV(r[k])).filter(Boolean);return !vs.length||vs.some(v=>/[가-힣]{2}/.test(v)||WCODE.test(v))});
  const vals=[];body.forEach(({r})=>Object.keys(dcol).forEach(k=>{const v=cleanV(r[k]);if(v)vals.push(v)}));
  const nCode=vals.filter(v=>WCODE.test(v)).length;const personal=vals.length&&nCode>=vals.length*0.4;
  const out={},gaps=[],notes=new Set(),warn=[];const put=(day,head,v)=>{(out[day]??={});if(out[day][head]&&out[day][head]!==v)warn.push(day+'일 '+head+': '+out[day][head]+' / '+v);else out[day][head]=v};
  const ppl=people(ym),byName=Object.fromEntries(ppl.map(p=>[p.name,p]));const inames=ppl.filter(p=>p.dept==='인턴').map(p=>p.name);
  const fixN=n=>{if(byName[n]||!window.OCR)return n;const q=OCR.snapName(n,inames,2);return q?q.name:n};
  const leave=(day,name)=>{const p=byName[name];const d0=ym+'-'+pad(day);if(!p){warn.push(day+"일 휴가: 명단에 없는 이름 "+name);return}gaps.push({s:d0+' 07:00',e:add(d0,1)+' 07:00',who:'ids',ids:[p.id],title:'휴가',src:'imp'})};
  const etc=(day,v)=>{if(/필기/.test(v))notes.add(fmtD(ym+'-'+pad(day))+' '+(/R/.test(v)?'R 필기시험':'필기시험'));const m=v.match(/([가-힣]{2,4})\s*\(?\s*(휴가|연차|유가)/g)||[];for(const x of m)leave(day,fixN(x.match(/[가-힣]{2,4}/)[0]));
    if(!m.length&&/휴가|연차/.test(v))for(const n of v.match(/[가-힣]{2,4}/g)||[])if(byName[n])leave(day,n)};
  if(personal){
    for(const{r}of body){const lab=labK.map(k=>String(r[k]??'')).join(' ');let nm=(lab.match(/[가-힣]{2,4}/g)||[]).find(n=>byName[n])||(lab.match(/[가-힣]{2,4}/g)||[]).filter(n=>!/^(정규|연차|당직|반당직|명단|구분|범위)$/.test(n)).pop();if(!nm){if(Object.keys(dcol).some(k=>cleanV(r[k])))warn.push('이름을 읽지 못한 줄 — 사진의 이름 칸을 고쳐 주세요');continue}
      const cds=Object.keys(dcol).map(k=>cleanV(r[k]));const has=re=>cds.some(c=>re.test(c));
      const rc=byName[nm]?codes(rot(byName[nm])):[];const labG=(lab.toUpperCase().match(/\b(MD|GS|GY|OS|NS|PD|CS|RM|AN|PS|UR|ET|NU|EY|ER)\b/)||[])[1];
      const grp=has(/^(ICU|병동)/)?'MD':has(/^(D|N|3N|N3)$/)?'ER':has(/^반당직/)?'1':has(/^저녁/)?'2':rc.includes('MD')||labG==='MD'?'MD':rc.includes('GS')||labG==='GS'?'GS':rc.some(x=>['GY','OS','NS'].includes(x))?'1':'2';
      for(const[k,day]of Object.entries(dcol)){const c=cleanV(r[k]);if(!c||c==='OFF')continue;const sf=tSuf(c);
        if(/^연차|휴가/.test(c)){leave(day,nm);continue}
        let h=null;if(/^ICU/.test(c))h='MD ICU';else if(/^병동\s*A/.test(c))h='MD 병동A';else if(/^병동/.test(c))h='MD 병동B·당직';else if(/^오전/.test(c))h=grp==='GS'?'GS 토휴 오전':'MD 토휴 오전';
        else if(/^저녁/.test(c))h='PD 저녁근무';else if(/^반당직/.test(c))h='GY·마이너1조 반당직';else if(/^N3/.test(c))h='ER N3 브릿지';else if(/^3N/.test(c))h='ER 3N 브릿지';else if(/^N$/.test(c))h='ER Night';else if(/^D$/.test(c))h='ER Day';
        else if(/^당직/.test(c))h=grp==='MD'?'MD 병동B·당직':grp==='GS'?'GS 당직':grp==='1'?'GY·마이너1조 반당직':'PD·마이너2조 당직';
        if(h)put(day,h,fixN(nm)+(/^(저녁|오전)/.test(c)||(/^반당직/.test(c)&&/~21/.test(sf))?'':sf));else warn.push(day+'일 '+nm+': 「'+c+'」 알 수 없는 근무')}}}
  else{
    // 게시용: 「기타」 줄로 묶음을 나누고, 묶음 안 순서로 근무 이름 정하기
    const TPL=[['MD',['MD ICU','MD 병동A','MD 병동B·당직','MD 토휴 오전']],['GS',['','GS 당직','GS 토휴 오전']],['GY',['','GY·마이너1조 반당직']],['PD',['','PD 저녁근무','PD·마이너2조 당직']],['ER',['ER Day','ER 3N 브릿지','ER N3 브릿지','ER Night']]];
    const isEtc=r=>{const sub=String(r[labK[labK.length-1]]??'');const vs=Object.keys(dcol).map(k=>cleanV(r[k])).filter(Boolean);return /기\s*타/.test(sub)||(vs.length>0&&vs.every(v=>/휴가|연차|필기|시험|\(휴|유가/.test(v)))};
    const blocks=[[]];for(const b of body){if(isEtc(b.r)){blocks[blocks.length-1].etc=b;blocks.push([])}else blocks[blocks.length-1].push(b)}if(!blocks[blocks.length-1].length&&!blocks[blocks.length-1].etc)blocks.pop();
    const FULL=[...TPL.flatMap(t=>[...t[1],'#etc'])];
    if(body.length===FULL.length){body.forEach((b,i)=>{const h=FULL[i];if(h==='#etc'){for(const[k,day]of Object.entries(dcol)){const v=cleanV(b.r[k]);if(v)etc(day,v)}return}if(!h)return;
        for(const[k,day]of Object.entries(dcol)){const v=cleanV(b.r[k]);if(!v)continue;const nm=(v.match(/[가-힣]{2,4}/g)||[]).filter(n=>!/^(휴가|당직|익일)$/.test(n));if(!nm.length)continue;if(/휴가|연차/.test(v)){etc(day,v);continue}put(day,h,fixN(nm[0])+tSuf(v))}})}
    else{
    const subHead=(dept,sub)=>{const s=String(sub||'').replace(/\s+/g,'');if(/정규/.test(s))return '';
      if(dept==='MD'){if(/ICU|1CU|IC/.test(s))return 'MD ICU';if(/병동A|동A/.test(s))return 'MD 병동A';if(/병동B|당직|익07/.test(s))return 'MD 병동B·당직';if(/오전|12/.test(s))return 'MD 토휴 오전'}
      if(dept==='GS'){if(/오전|12/.test(s))return 'GS 토휴 오전';if(/반당직|21/.test(s))return null;if(/당직|익07/.test(s))return 'GS 당직'}
      if(dept==='GY'&&/반당직|21/.test(s))return 'GY·마이너1조 반당직';
      if(dept==='PD'){if(/저녁|18~당21|18~21/.test(s))return 'PD 저녁근무';if(/당직|익07/.test(s))return 'PD·마이너2조 당직'}
      if(dept==='ER'){if(/N3/i.test(s))return 'ER N3 브릿지';if(/3N/i.test(s))return 'ER 3N 브릿지';if(/Day|07~19/i.test(s))return 'ER Day';if(/Night|익07/i.test(s))return 'ER Night'}return null};
    blocks.forEach((B,bi)=>{const depTxt=B.map(b=>labK.slice(0,-1).map(k=>String(b.r[k]??'')).join(' ')).join(' ').toUpperCase();
      let dept=/\bER\b/.test(depTxt)?'ER':/\bGS\b/.test(depTxt)?'GS':/\bMD\b/.test(depTxt)?'MD':/\bPD\b|AN|NU|CS|UR/.test(depTxt)?'PD':/GY|OS|NS/.test(depTxt)?'GY':null;
      if(!dept&&blocks.length===5)dept=TPL[bi][0];if(!dept)return;const tpl=TPL.find(t=>t[0]===dept)[1];
      B.forEach((b,i)=>{let h=subHead(dept,b.r[labK[labK.length-1]]);if(h==null&&B.length===tpl.length)h=tpl[i];if(!h)return;
        for(const[k,day]of Object.entries(dcol)){const v=cleanV(b.r[k]);if(!v)continue;const nm=(v.match(/[가-힣]{2,4}/g)||[]).filter(n=>!/^(휴가|당직|익일)$/.test(n));if(!nm.length)continue;
          if(/휴가|연차/.test(v)){etc(day,v);continue}put(day,h,fixN(nm[0])+tSuf(v))}});
      if(B.etc)for(const[k,day]of Object.entries(dcol)){const v=cleanV(B.etc.r[k]);if(v)etc(day,v)}});
  }}
  const heads=Object.keys(IN26_HEAD).filter(h=>Object.values(out).some(o=>o[h]));if(!heads.length)return null;
  const days=Object.keys(out).map(Number).concat(Object.values(dcol)).filter((v,i,a)=>a.indexOf(v)===i).sort((a,b)=>a-b);
  const grid=[[ym.slice(0,4)+'년 '+(+ym.slice(5))+'월 인턴 근무표'],['날짜',...heads],...days.map(d=>[String(d),...heads.map(h=>out[d]?.[h]||'')])];
  const seen=new Set();const G=gaps.filter(g=>{const k=g.s+g.ids.join();if(seen.has(k))return false;seen.add(k);return true});
  return{grid,ym,kind:personal?'개인용':'게시용',gaps:G,notes:[...notes],warn}}
/* ===== 전공의 명단·연락처 따로 올리기 (당직표 올리기 화면) ===== */
async function rosterSave(buf){const{tel,...r}=buf;if(!r.quota)delete r.quota;await BE.set('rosters/'+r.ym,{...r,at:Date.now()});await BE.set('phones/'+r.ym,{ym:r.ym,tel});logAct('명단 저장: '+r.base)}
async function rosQuick(f){S.rosRes={busy:1,name:f.name};render();
  try{if(!/\.(xlsx|xls)$/i.test(f.name||''))throw new Error('명단은 엑셀(xlsx) 파일입니다.');if(!window.XLSX)await loadScript('https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js');
    const wb=XLSX.read(await f.arrayBuffer());let rows=null;for(const n of wb.SheetNames){const r=XLSX.utils.sheet_to_json(wb.Sheets[n],{header:1,defval:null});if(isRosterRows(r)){rows=r;break}}
    if(!rows){S.rosRes={err:'「전공의 현황」 명단 양식(임상과·구분·성명·연차·비고·연락처·사번)이 아닙니다. 근무표라면 오른쪽 「② 근무표」 칸에 넣으세요.',name:f.name};render();return}
    const P=rosterParse(rows);await rosterSave(P.buf);const nTel=Object.values(P.buf.tel).filter(Boolean).length;
    if(S.imp&&!S.qRes&&S.impSrc){try{await impRead(S.impSrc.src,S.impSrc.file)}catch{}}
    S.rosRes={ok:1,name:f.name,base:P.buf.base,ym:P.buf.ym,n:P.ppl.length,ni:P.ppl.filter(p=>p.dept==='인턴').length,nTel,added:P.added.map(p=>p.name+'('+p.dept+')'),gone:P.gone.map(p=>p.name+'('+p.dept+')'),chg:P.chg.map(p=>p.name+': '+P.oi[p.id].note+' → '+p.note),first:!P.oldK}}
  catch(x){S.rosRes={err:'명단을 읽지 못했습니다: '+(x.message||x),name:f.name}}render()}
function rosStatus(){const ym=S.imp?.ym||S.month||curYm();const k=rosterKey(ym);if(!k)return '<span class="bad">'+(+ym.slice(5))+'월 명단이 아직 없습니다 — 근무표 이름에 전화번호를 붙이려면 먼저 올리세요</span>';
  const r=S.rosters[k],ppl=r.people||[],tel=S.phones[k]?.tel||{};const nt=ppl.filter(p=>tel[p.id]).length;return '<span class="good">✓ '+esc(r.base||k)+' 명단</span> <span class="hint">'+ppl.length+'명 (인턴 '+ppl.filter(p=>p.dept==='인턴').length+') · 연락처 '+nt+'명'+(k!==ym?' · '+(+ym.slice(5))+'월 명단이 없어 가장 가까운 이전 명단을 씁니다':'')+'</span>'}
function rosBoxHtml(){const R=S.rosRes;let res='';
  if(R?.busy)res='<p class="hint">「'+esc(R.name)+'」 읽는 중…</p>';
  else if(R?.err)res='<p class="bad">'+esc(R.err)+'</p>';
  else if(R?.ok){const li=(l,c)=>l.length?'<li>'+c+' '+l.length+'명: '+esc(l.slice(0,8).join(', '))+(l.length>8?' 외':'')+'</li>':'';res='<ul class="qprog"><li class="good">✓ '+esc(R.base)+' 명단 저장 — '+R.n+'명 (인턴 '+R.ni+') · 연락처 '+R.nTel+'명</li>'+(R.first?'<li class="hint">처음 올린 명단입니다.</li>':li(R.added,'새로 들어옴')+li(R.gone,'빠짐')+li(R.chg,'순환과 바뀜'))+'</ul>'}
  return '<div class="qcol"><label class="drop sm2" for="rosFile" id="qRosDrop"><b>① 전공의 명단·연락처</b><span>「전공의 현황」 엑셀을 누르거나 끌어다 놓으세요</span><span class="hint">달이 바뀌거나 사람이 바뀔 때만 올리면 됩니다</span></label><input type="file" id="rosFile" accept=".xlsx,.xls" hidden><p class="rosst">'+rosStatus()+'</p>'+res+'</div>'}
/* ===== 근무표 여러 개 한꺼번에 ===== */
async function impMany(files){S.qRes=null;S.imp=null;S.impList=null;const xl=files.filter(f=>!isImg(f)),im=files.filter(isImg);const got=[],skip=[];S.multi=true;S.multiN={done:0,all:files.length};
  try{for(const f of [...xl,...im]){S.multiN.cur=f.name;S.imp=null;
      if(isImg(f)){S.multi=false;const ok=await new Promise(res=>{S.ocrWait=res;ocrTable(f)});S.multi=true;if(ok&&S.imp){got.push(S.imp)}else skip.push(f.name+' (취소)')}
      else{S.impName=f.name;try{await impRead('file',f)}catch(x){skip.push(f.name+' — '+(x.message||x))}if(S.imp&&!S.imp.err)got.push(S.imp);else if(S.imp?.err)skip.push(f.name+' — 근무표를 찾지 못함');else if(S.rosRes?.ok&&S.rosRes.name===f.name)skip.push(f.name+' — 명단으로 저장함')}
      S.multiN.done++}}
  finally{S.multi=false}
  const L=mergeImps(got);S.impList=L.length?L:null;S.impSkip=skip;S.imp=L[0]||null;if(S.imp){S.month=S.imp.ym;S.impName=S.imp.fname}render();if(S.imp)impCheck()}
function mergeImps(list){const by={};for(const I of list)(by[I.ym]??=[]).push(I);const out=[];
  for(const[ym,G]of Object.entries(by).sort()){if(G.length===1){out.push(G[0]);continue}
    const M={ym,any:1,heads:[],byDate:{},fname:G.map(I=>I.fname).filter(Boolean).join(' + '),files:G.length,extra:{kind:'파일 '+G.length+'개 합침',gaps:[],notes:[],warn:[]}};const idx={};const nv=v=>String(v??'').replace(/\s+/g,'');
    for(const I of G){for(const h of I.heads){if(!h.map||h.map==='skip')continue;const key=h.map==='new'?'new:'+normH(h.head):h.map;let c=idx[key];if(c==null){c=idx[key]=M.heads.length;M.heads.push({c,head:h.head,map:h.map})}
        for(const[d,row]of Object.entries(I.byDate||{})){const v=row?.[h.c];if(v==null||String(v).trim()==='')continue;const cur=M.byDate[d]?.[c];if(cur!=null&&String(cur).trim()!==''){if(nv(cur)!==nv(v))M.extra.warn.push(fmtD(d)+' '+h.head+': '+cur+' / '+v+' (앞 파일 내용으로 둠)')}else (M.byDate[d]??={})[c]=v}}
      if(I.extra){M.extra.notes.push(...I.extra.notes);M.extra.warn.push(...I.extra.warn);M.extra.gaps.push(...I.extra.gaps);M.extra.kind=I.extra.kind+' 외 · 파일 '+G.length+'개 합침'}}
    const seen=new Set();M.extra.gaps=M.extra.gaps.filter(g=>{const k=g.s+(g.ids||[]).join();if(seen.has(k))return false;seen.add(k);return true});M.extra.notes=[...new Set(M.extra.notes)];
    for(const d of Object.keys(M.byDate))(M.byDate[d]??={});out.push(M)}
  return out}
function multiBarHtml(){const L=S.impList;if(!L||L.length<2&&!(L[0]?.files>1)&&!(S.impSkip||[]).length)return '';
  return '<div class="multibar"><b>한꺼번에 올릴 근무표 '+L.length+'개월</b>'+L.map((I,i)=>'<button class="sm'+(I===S.imp?' pri':'')+'" data-impsel="'+i+'">'+(+I.ym.slice(5))+'월'+(I.files>1?' · 파일 '+I.files+'개 합침':'')+'</button>').join('')+((S.impSkip||[]).length?'<span class="hint">빠진 파일: '+esc(S.impSkip.join(' · '))+'</span>':'')+'</div>'}
/* ===== 처음 설정 점검 · 병동 화면 반영 확인 ===== */
function setupMiss(){const m=[];if(!pubTok())m.push('GitHub 열쇠');let k='';try{k=localStorage.getItem('ocQrKey')||''}catch{}if(pubQrOn()&&!k)m.push('보안 QR 열쇠');if(!pubCfg().repo||!pubCfg().url)m.push('저장소 주소');return m}
function setupHtml(){if(!planA()||!staff())return '';const miss=setupMiss();if(!miss.length)return '';const ok=v=>v?'<span class="good">✓ 완료</span>':'<span class="bad">✗ 필요</span>';let k='';try{k=localStorage.getItem('ocQrKey')||''}catch{}
  return '<div class="panel setup"><h3 style="margin:0 0 6px">⚙ 처음 설정 — 이것을 마쳐야 병동 화면에 올라갑니다</h3><ol class="sulist">'+
   '<li><div class="surow"><b>GitHub 열쇠</b> '+ok(pubTok())+'</div>'+(pubTok()?'':'<p class="hint">GitHub → Settings → Developer settings → Fine-grained tokens에서 저장소 '+esc(pubCfg().repo||'rohslaw')+', Contents 「Read and write」로 만든 열쇠(github_pat_…)를 붙여 넣으세요. 이 기기에만 저장됩니다.</p><div class="row"><input id="suTok" type="password" placeholder="github_pat_…" style="flex:1 1 240px;min-height:38px"><button class="sm pri" id="suTokSave">열쇠 저장</button></div>')+'</li>'+
   (pubQrOn()?'<li><div class="surow"><b>보안 QR 열쇠</b> '+ok(k)+'</div>'+(k?'':'<p class="hint">병동에 붙인(또는 붙일) 보안 QR을 만든 열쇠입니다. 「먼저_읽어주세요.txt」의 열쇠를 넣으세요. 열쇠가 다르면 QR로 열리지 않습니다.</p><div class="row"><input id="suKey" type="password" placeholder="받은 보안 QR 열쇠" style="flex:1 1 240px;min-height:38px"><button class="sm pri" id="suKeySet">열쇠 넣기</button><button class="sm" id="suKeyNew">새 열쇠 만들기 (QR 새로 인쇄)</button></div>')+'</li>':'')+
   '<li><div class="surow"><b>저장소·보기 주소</b> '+ok(pubCfg().repo&&pubCfg().url)+'</div><p class="hint num">'+esc(pubCfg().repo||'-')+' · '+esc(pubCfg().url||'-')+'</p></li></ol></div>'}
function liveHtml(){const L=S.live;if(!L||!planA()||!staff())return '';const hm=t=>pad(new Date(t).getHours())+':'+pad(new Date(t).getMinutes());
  if(L.st==='wait')return '<div class="panel live wait">⏳ 병동 화면 반영 확인 중… <span class="hint">GitHub에 올린 자료가 병동 주소에 나타나기까지 보통 1~2분 걸립니다.</span></div>';
  if(L.st==='ok')return '<div class="panel live ok">✓ 병동 화면 반영 확인 '+hm(L.at)+' — 병동 휴대폰에서 ⟳를 누르거나 2분 안에 저절로 바뀝니다.</div>';
  return '<div class="panel live late">⚠ 올린 지 '+Math.round((Date.now()-L.start)/60000)+'분이 지나도 병동 주소에서 새 자료가 보이지 않습니다. GitHub 열쇠 권한(Contents 쓰기)과 저장소 Pages 설정을 확인하세요. <button class="sm" id="liveRe">다시 확인</button></div>'}
