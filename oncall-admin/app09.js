function subHtml(d,o){const s=daySub(d,o);if(!s.length)return '';return '<span class="dsub">'+s.map(x=>x.k==='anniv'?'<span class="anniv">'+esc(x.t)+'</span>':x.k==='lit'?'<span class="lit" title="'+esc(x.t+' · '+LNAME[x.c])+'"><i style="background:'+LCOL[x.c]+'"></i>'+esc(shortLit(x.t))+'</span>':'<span class="'+x.k+'">'+esc(x.t)+'</span>').join('')+'</span>'}
function optBoxes(id){const o=calOpt();return [['lunar','음력'],['term','절기'],['lit','가톨릭 교회력']].map(([k,l])=>'<label class="optck"><input type="checkbox" data-calopt="'+k+'"'+(o[k]?' checked':'')+'> '+l+'</label>').join('')}

/* ---------- 당직표 데이터 (화면·엑셀·이미지 공용) ---------- */
function tableData(ym,cur){const sc=S.sched[ym],sl=slots(ym),ws=wards(ym),H=holSet(),o=calOpt();cur=cur||'전체';
  const WS=ws.find(w=>w.name===cur)?.slots||[];const cols=(cur==='전체'?sl:sl.filter(s=>WS.includes(s.id)||(s.mode==='turn'&&WS.includes(s.parent)))).sort((a,b)=>(a.dept==='인턴'?0:1)-(b.dept==='인턴'?0:1));const cm=chgMap(ym);
  const rows=mDays(ym).map(d=>({d,label:fmtD(d),cls:dayCls(d,H),sub:daySub(d,o),cells:cols.map(s=>{if(s.mode==='turn'&&!turnOn(s,d))return{name:'·',tel:'',chg:''};const v=sc?.a?.[d]?.[s.id]||'';const p=v?pName(v):null;const ch=cm[d+'|'+s.id];return{name:p?p.name:v,tel:p?.tel||'',chg:ch?ch.map(histTxt).join('\n'):''}})}));
  const[y,m]=ym.split('-');const r=cfg().rules;const hist=histOf(ym).filter(h=>cols.some(c=>c.id===h.s));
  const info=(!sc?'편성 전':sc.pub?'확정':'임시 (확정 전)')+' · 평일 '+r.nightStart+'~익일 '+r.dayStart+' · 주말·공휴일 '+r.dayStart+'~익일 '+r.dayStart+(hist.length?' · 확정 후 수정 '+hist.length+'건':'')+(o.lit?' · 전례주년 '+litCycle(ym+'-01')+(litCycle(ym+'-01')!==litCycle(mDays(ym).slice(-1)[0])?'→'+litCycle(mDays(ym).slice(-1)[0]):''):'');
  const short=n=>n.replace(/ 당직$/,'').replace('마취통증의학과','마취통증').replace('이비인후과','이비인후').replace('재활의학과','재활의학').replace('영상의학과','영상의학').replace('응급의학과','응급의학').replace('비뇨의학과','비뇨의학');
  const notes=[...(sc?.ver?['ver.'+sc.ver+' · '+fmtStamp(sc.verAt)+' 기준'+(sc.verMemo?' ('+sc.verMemo+')':'')]:[]),...String(sc?.notice||'').split(/\n/).filter(x=>x.trim()),...(sc?.gaps||[]).map(g=>'※ '+gapLine(g))];
  return{notes,ym,y,m:+m,title:y+'년 '+(+m)+'월 인턴·전공의 당직표'+(cur==='전체'?'':' — '+cur),info,cols,heads:cols.map(s=>short(s.name)),rows,o,sc,appr:sc?.appr,pub:!!sc?.pub,pubAt:sc?.pubAt}}

/* ---------- 엑셀 (.xlsx) ---------- */
async function exportXlsx(ym,cur,paper){if(!window.ExcelJS)await loadScript('https://cdnjs.cloudflare.com/ajax/libs/exceljs/4.4.0/exceljs.min.js');const T=tableData(ym,cur),o=T.o;
  const wb=new ExcelJS.Workbook();wb.creator='지금당직 (Duty Now)';const ws=wb.addWorksheet((T.m)+'월 당직표',{views:[{state:'frozen',xSplit:1,ySplit:3}]});
  const extra=[o.lunar&&['음력','lun'],o.term&&['절기','term'],o.lit&&['교회력','lit']].filter(Boolean);const ncol=1+extra.length+T.cols.length;
  const thin={style:'thin',color:{argb:'FF9AA9B1'}},B={top:thin,left:thin,bottom:thin,right:thin};const RED='FFD32F2F',BLUE='FF1D5FD1';
  ws.mergeCells(1,1,1,ncol);const t=ws.getCell(1,1);t.value=T.title;t.font={bold:true,size:16};t.alignment={vertical:'middle'};ws.getRow(1).height=26;
  ws.mergeCells(2,1,2,ncol);ws.getCell(2,1).value=T.info+(T.pub&&T.appr?.okName?' · 승인 '+T.appr.okName:'');ws.getCell(2,1).font={size:10,color:{argb:'FF4B6B78'}};
  const hd=ws.getRow(3);['날짜',...extra.map(x=>x[0]),...T.heads].forEach((v,i)=>{const c=hd.getCell(i+1);c.value=v;c.font={bold:true,size:10};c.fill={type:'pattern',pattern:'solid',fgColor:{argb:'FFE3EEF2'}};c.border=B;c.alignment={horizontal:'center',vertical:'middle',wrapText:true}});hd.height=30;
  T.rows.forEach((r,i)=>{const row=ws.getRow(4+i);const col=r.cls==='hol'?RED:r.cls==='sat'?BLUE:'FF1A1A1A';const tint=r.cls==='hol'?'FFFFF4F4':r.cls==='sat'?'FFF2F6FF':null;
    const an=r.sub.find(x=>x.k==='anniv');const vals=[r.label+(an?' '+an.t:''),...extra.map(([,k])=>r.sub.filter(x=>x.k===k).map(x=>x.t).join(' ')),...r.cells.map(c=>c.name)];
    vals.forEach((v,j)=>{const c=row.getCell(j+1);c.value=v;c.border=B;c.alignment={horizontal:j===0?'left':'center',vertical:'middle',wrapText:j>0&&j<=extra.length};c.font={size:10,bold:j===0,color:{argb:j<=extra.length?col:'FF1A1A1A'}};if(tint)c.fill={type:'pattern',pattern:'solid',fgColor:{argb:tint}};
      const cc=j>extra.length?r.cells[j-1-extra.length]:null;if(cc?.chg){c.fill={type:'pattern',pattern:'solid',fgColor:{argb:'FFEDE4FF'}};c.note=cc.chg}});row.height=extra.some(x=>x[1]==='lit')?28:18});
  ws.getColumn(1).width=T.rows.some(r=>r.sub.some(x=>x.k==='anniv'))?30:11;extra.forEach(([,k],i)=>ws.getColumn(2+i).width=k==='lit'?22:k==='lun'?9:7);T.cols.forEach((_,i)=>ws.getColumn(2+extra.length+i).width=9.5);
  const lr=4+T.rows.length+1;ws.mergeCells(lr,1,lr,ncol);ws.getCell(lr,1).value='토요일 파랑 · 일요일·공휴일 빨강 · 보라 칸: 확정 후 수정 (메모에 이력)';ws.getCell(lr,1).font={size:9,color:{argb:'FF4B6B78'}};T.notes.forEach((n,i)=>{const rr=lr+1+i;ws.mergeCells(rr,1,rr,ncol);ws.getCell(rr,1).value=n;ws.getCell(rr,1).font={size:9,color:{argb:/^※/.test(n)?RED:'FF1A1A1A'}}});
  ws.pageSetup={paperSize:paper==='A3'?8:9,orientation:'landscape',fitToPage:true,fitToWidth:1,fitToHeight:1,margins:{left:.3,right:.3,top:.4,bottom:.4,header:.2,footer:.2},printTitlesRow:'3:3'};
  const rep=staff()&&T.sc?compliance(ym):T.sc?.report;if(rep){const w2=wb.addWorksheet('준수 점검');w2.columns=[{header:'근거',width:30},{header:'점검 항목',width:60},{header:'결과',width:12},{header:'해당자',width:40}];
    for(const x of rep.items)w2.addRow([x.law,x.title,x.n?'위반 '+x.n+'건':'준수',(x.who||[]).join(', ')]).getCell(3).font={color:{argb:x.n?RED:'FF11704A'},bold:true};w2.getRow(1).font={bold:true};}
  const hs=histOf(ym);if(hs.length){const w3=wb.addWorksheet('수정 이력');w3.columns=[{header:'날짜',width:12},{header:'당직',width:22},{header:'내용',width:70}];hs.forEach(h=>w3.addRow([fmtD(h.d),slots(ym).find(s=>s.id===h.s)?.name||h.s,histTxt(h)]));w3.getRow(1).font={bold:true}}
  saveBlob(T.y+'년'+T.m+'월_당직표'+(cur&&cur!=='전체'?'_'+cur.replace(/[^\p{L}\p{N} _-]/gu,''):'')+'.xlsx',new Blob([await wb.xlsx.writeBuffer()],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}))}
function saveBlob(name,blob){return fileOut(name,blob)}

/* ---------- 이미지 (PNG, 직접 그려 줄·칸을 반듯하게) ---------- */
async function exportImage(ym,cur,scale,qual){try{await document.fonts?.load?.('700 14px "Noto Sans KR"');await document.fonts?.ready}catch(e){}
  const T=tableData(ym,cur),F='"Noto Sans KR","Malgun Gothic","Apple SD Gothic Neo",sans-serif';const cv=document.createElement('canvas'),g=cv.getContext('2d');
  const fs=13,sub=10.5,padX=8,hasSub=T.rows.some(r=>r.sub.length);const rowH=hasSub?(T.o.lit?44:38):28,headH=34,M=24;
  const mw=(t,f)=>{g.font=f;return g.measureText(t).width};const subTxt=r=>r.sub.map(x=>x.k==='lit'?shortLit(x.t):x.t).join(' · ');
  const w0=Math.ceil(Math.max(mw('12/31(수)','700 '+fs+'px '+F),...T.rows.map(r=>mw(subTxt(r),sub+'px '+F)))+padX*2);
  const ws=T.cols.map((_,j)=>Math.ceil(Math.max(64,mw(T.heads[j],'700 '+fs+'px '+F),...T.rows.map(r=>mw(r.cells[j].name,fs+'px '+F)+(r.cells[j].chg?30:0)))+padX*2));
  const W=M*2+w0+ws.reduce((a,b)=>a+b,0),top=M+64,H=top+headH+rowH*T.rows.length+40+M+T.notes.length*20;
  cv.width=Math.round(W*scale);cv.height=Math.round(H*scale);g.scale(scale,scale);g.fillStyle='#fff';g.fillRect(0,0,W,H);g.textBaseline='middle';
  g.fillStyle='#06222e';g.font='900 22px '+F;g.fillText(T.title,M,M+12);g.font='12.5px '+F;g.fillStyle='#4b6b78';g.fillText(T.info,M,M+42);
  if(T.pub&&T.appr?.okName){const s='승인 '+T.appr.okName+' '+fmtT(T.appr.okAt||T.pubAt);g.textAlign='right';g.fillText(s,W-M,M+42);g.textAlign='left'}
  const line='#b9cdd5';let x=M,y=top;g.fillStyle='#e3eef2';g.fillRect(M,y,W-M*2,headH);g.fillStyle='#06222e';g.font='700 '+fs+'px '+F;
  const xs=[M,M+w0];ws.forEach(w=>xs.push(xs[xs.length-1]+w));
  g.textAlign='center';g.fillText('날짜',M+w0/2,y+headH/2);T.heads.forEach((h,j)=>g.fillText(h,xs[j+1]+ws[j]/2,y+headH/2));y+=headH;
  for(const r of T.rows){const col=r.cls==='hol'?'#d32f2f':r.cls==='sat'?'#1d5fd1':'#06222e';if(r.cls){g.fillStyle=r.cls==='hol'?'#fff4f4':'#f2f6ff';g.fillRect(M,y,W-M*2,rowH)}
    g.textAlign='left';g.fillStyle=col;g.font='700 '+fs+'px '+F;const st=subTxt(r);g.fillText(r.label,M+padX,st?y+rowH*0.34:y+rowH/2);
    if(st){g.font=sub+'px '+F;let sx=M+padX;for(const[k,s]of r.sub.entries()){const t=(k?' · ':'')+(s.k==='lit'?shortLit(s.t):s.t);if(s.k==='lit'){if(k){g.fillStyle=col;g.fillText(' · ',sx,y+rowH*0.72);sx+=mw(' · ',sub+'px '+F)}g.beginPath();g.arc(sx+4,y+rowH*0.72,3.6,0,7);g.fillStyle=LCOL[s.c];g.fill();g.strokeStyle='#999';g.lineWidth=.6;g.stroke();sx+=11;g.fillStyle=col;g.fillText(shortLit(s.t),sx,y+rowH*0.72);sx+=mw(shortLit(s.t),sub+'px '+F)}else{g.fillStyle=col;g.fillText(t,sx,y+rowH*0.72);sx+=mw(t,sub+'px '+F)}}}
    g.textAlign='center';g.font=fs+'px '+F;r.cells.forEach((c,j)=>{const cx=xs[j+1];if(c.chg){g.fillStyle='#ede4ff';g.fillRect(cx+1,y+1,ws[j]-2,rowH-2);g.fillStyle='#7c3aed';g.fillRect(cx+1,y+1,3,rowH-2)}
      g.fillStyle='#06222e';g.fillText(c.name,cx+ws[j]/2-(c.chg?12:0),y+rowH/2);if(c.chg){g.font='700 9.5px '+F;g.fillStyle='#7c3aed';g.fillText('수정',cx+ws[j]-18,y+rowH/2);g.font=fs+'px '+F}});
    y+=rowH;g.strokeStyle=line;g.lineWidth=.8;g.beginPath();g.moveTo(M,y);g.lineTo(W-M,y);g.stroke()}
  g.strokeStyle=line;g.lineWidth=.8;g.beginPath();g.moveTo(M,top);g.lineTo(W-M,top);g.moveTo(M,top+headH);g.lineTo(W-M,top+headH);for(const xx of [...xs])(g.moveTo(xx,top),g.lineTo(xx,y));g.stroke();
  g.strokeStyle='#06222e';g.lineWidth=1.4;g.strokeRect(M,top,W-M*2,y-top);
  T.notes.forEach((n,i)=>{g.textAlign='left';g.font='12px '+F;g.fillStyle=/^※/.test(n)?'#d32f2f':'#06222e';g.fillText(n,M,y+44+i*20)});g.textAlign='left';g.font='11.5px '+F;g.fillStyle='#4b6b78';g.fillText('토요일 파랑 · 일요일·공휴일 빨강 · 보라 칸: 확정 후 수정'+(T.o.lit?' · 교회력 점: 전례색':'')+' · 출력 '+fmtT(Date.now()),M,y+22);
  const blob=await new Promise(ok=>cv.toBlob(ok,'image/png'));saveBlob(T.y+'년'+T.m+'월_당직표'+(cur&&cur!=='전체'?'_'+cur.replace(/[^\p{L}\p{N} _-]/gu,''):'')+'_'+qual+'.png',blob);return{w:cv.width,h:cv.height}}
function specialDays(ym){const a=annivCfg();if(!a.on)return[];const c=annivDate(ym.slice(0,4)),d=annivSaved(ym)||c;return ymOf(c)===ym||annivSaved(ym)?[{d,calc:c,name:a.name,note:a.note}]:[]}
function spLabel(d){const a=annivCfg();if(!a.on||!specialDays(ymOf(d)).some(x=>x.d===d))return '';const x=spOf(d);
  return a.name+' · '+(!x?a.note+' (당직 기준 미정)':x.mode==='half'?a.note+', 당직 '+x.start+'~':x.mode==='holiday'?'휴일 당직 08:00~':'평일 당직')}
function renderSpecial(ym){const box=$('#spPanel');const L=specialDays(ym);box.hidden=!L.length;if(!L.length)return;const r=cfg().rules;
  box.innerHTML=L.map(({d,calc,name,note})=>{const x=spOf(d);const ask=!x||S.spEdit===d;
    if(!ask)return '<div class="row"><b style="flex:1 1 300px">'+esc(fmtD(d)+' '+name)+' — '+esc(SPM[x.mode])+(x.mode==='half'?' · '+esc(x.start)+'부터 당직 (평일 당직으로 셈)':x.mode==='holiday'?' · 08:00부터 24시간 (주말·공휴일 당직으로 셈)':' · '+esc(r.nightStart)+'부터 당직')+'</b><span class="hint">'+esc((x.byName||x.by||'')+' '+(x.at?fmtT(x.at):''))+'</span><button class="sm" data-spedit="'+d+'">기준 바꾸기</button></div>';
    const m=x?.mode||'half';
    return '<div id="spAsk"><b>'+esc(name)+'</b> — '+esc(note)+'만 하는 날입니다. <b>날짜와 당직 기준을 확인해 주세요.</b> <span class="hint">수련규정 제36조: 병원 개원기념일 1일은 유급휴일이며, 당일 수련한 전공의의 임금은 병원 지침을 따릅니다.</span>'+'<div class="row" style="margin:8px 0 0"><label class="optck">날짜 <input id="spDate" class="num" value="'+d.replace(/-/g,'')+'" style="width:130px;min-height:36px" aria-label="기념일 날짜"></label><span class="hint">계산: '+esc(fmtD(calc))+' (5월 11일이 든 주의 금요일, 일요일이면 돌아오는 금요일) — 다르면 20270514처럼 고쳐 넣으세요</span></div>'+(S.spWait?' <span class="rulec">자동 편성 전에 정해 주세요.</span>':'')+
      '<div style="display:grid;gap:4px;margin:8px 0">'+
      '<label class="optck"><input type="radio" name="spm" value="half"'+(m==='half'?' checked':'')+'> 오전 진료 후 당직 시작 — 시작 시각 <input id="spStart" class="num" value="'+esc(x?.start||'13:00')+'" style="width:90px;min-height:36px" aria-label="당직 시작 시각"> <span class="hint">(평일 당직으로 셈)</span></label>'+
      '<label class="optck"><input type="radio" name="spm" value="holiday"'+(m==='holiday'?' checked':'')+'> 휴일과 같게 — 08:00부터 24시간 당직 <span class="hint">(주말·공휴일 당직으로 셈, 빨간 날)</span></label>'+
      '<label class="optck"><input type="radio" name="spm" value="weekday"'+(m==='weekday'?' checked':'')+'> 평일과 같게 — '+esc(r.nightStart)+'부터 당직</label></div>'+
      '<div class="row"><button class="pri" data-spsave="'+d+'">이 기준으로 정하기'+(S.spWait?' 후 자동 편성':'')+'</button>'+(x?'<button data-spcancel="1">취소</button>':'')+'<span class="hint" id="spMsg"></span></div></div>'}).join('')}
async function spSave(d0){const mode=document.querySelector('[name="spm"]:checked')?.value;if(!mode)return;let start=null;const d=normDate($('#spDate')?.value||d0);
  if(!d||ymOf(d)!==ymOf(d0)){$('#spMsg').textContent='날짜를 '+ymOf(d0).replace('-','년 ')+'월 안에서 20270514처럼 넣으세요.';return}
  if(mode==='half'){start=normHm($('#spStart').value);if(!start){$('#spMsg').textContent='시작 시각을 13:00처럼 넣으세요.';return}}
  const ym=ymOf(d),sc=S.sched[ym];const special=Object.fromEntries(Object.entries(sc?.special||{}).filter(([,x])=>!x.anniv));special[d]={anniv:true,mode,start,by:S.me.id,byName:S.me.name||S.me.id,at:Date.now()};
  await setSched(ym,sc?.a||{},{special});S.sched[ym]={...(S.sched[ym]||{ym,a:{}}),special};HS.k=null;S.spEdit=null;document.activeElement?.blur?.();render();logAct(fmtD(d)+' '+annivCfg().name+(d!==d0?' (날짜 '+fmtD(d0)+'→'+fmtD(d)+')':'')+' 당직 기준: '+SPM[mode]+(start?' '+start:''));
  if(sc?.a&&Object.keys(sc.a).length&&!S.spWait)alertMsg('기준을 바꿨습니다. 이미 편성된 달이면 「규칙대로 자동 편성」을 다시 눌러 반영하세요.');
  if(S.spWait){S.spWait=false;setTimeout(()=>$('#genBtn').click(),50)}}
