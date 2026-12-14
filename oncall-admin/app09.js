/* ---------- 수련환경평가 자료 (엑셀) ---------- */
async function exportEval(yy){if(!window.XLSX)await loadScript('https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js');const wb=XLSX.utils.book_new();const sum=[['월','상태','결재 승인','인턴','전공의','빈칸','법 위반','병원 규칙 경고','1인당 평균 당직','최대 당직','실제 기록']],chk=[['월','근거','점검 항목','결과','해당자']],per=[['월','성명','소속','연차·순환','평일 당직','주말·공휴일','합계','주 평균 추정 시간','28일 최대 당직','휴가일','실제 최장 연속(시간)','실제 최소 휴식(시간)','실제 최대 4주 평균(시간/주)']],call=[['월','병동','콜','응답','무응답','평균 응답(분)']];const tabs=[];
  for(const ym of tyMonths(+yy)){const mo=+ym.slice(5);const sc=S.sched[ym];if(!sc)continue;const v=validate(ym),c=compliance(ym),pp=people(ym),A=actualStats(ym)||{};const cc=Object.values(v.st).map(x=>x.tot).filter(x=>x>0);
    sum.push([ym,sc.pub?'확정':'임시',sc.appr?.okName||sc.appr?.okBy||'',pp.filter(p=>p.dept==='인턴').length,pp.filter(p=>p.dept!=='인턴').length,v.issues.filter(x=>/빈칸/.test(x.msg)).length,v.issues.filter(x=>x.hard&&!/빈칸/.test(x.msg)).length,c.rules,cc.length?+(cc.reduce((a,b)=>a+b,0)/cc.length).toFixed(1):0,cc.length?Math.max(...cc):0,S.actual?.[ym]?'있음':'']);
    for(const x of c.items)chk.push([ym,x.law,x.title,x.n?'위반 '+x.n+'건':'준수',(x.who||[]).join(', ')]);
    for(const[id,t]of Object.entries(v.st)){const p=v.byId[id];const a=A[id];per.push([ym,p.name,p.dept,p.dept==='인턴'?rot(p):p.year,t.wn,t.hn,t.tot,+t.avg.toFixed(1),t.mx28,t.lv,a?+a.maxC.toFixed(1):'',a&&a.minR!=null?+a.minR.toFixed(1):'',a?+a.max4.toFixed(1):''])}
    const byW={};for(const k of S.calls.filter(x=>x.ym===ym||ymOf(x.date)===ym)){const o=byW[k.ward]??={n:0,ok:0,no:0,t:0};o.n++;if(k.status==='응답'){o.ok++;if(k.resAt)o.t+=(k.resAt-k.at)/60000}if(k.status==='무응답')o.no++}
    for(const[w,o]of Object.entries(byW))call.push([ym,w,o.n,o.ok,o.no,o.ok?+(o.t/o.ok).toFixed(1):'']);
    const sl=slots(ym);tabs.push([mo+'월 당직표',[['날짜',...sl.map(s=>s.name)],...mDays(ym).map(d=>[fmtD(d),...sl.map(s=>{const x=sc.a?.[d]?.[s.id];return pName(x)?.name||x||''})])]])}
  if(sum.length<2)throw new Error(yy+' 수련연도 당직표가 없습니다');const add2=(n,rows,w)=>{const ws=XLSX.utils.aoa_to_sheet(rows);ws['!cols']=(w||rows[0].map(()=>14)).map(x=>({wch:x}));XLSX.utils.book_append_sheet(wb,ws,n)};
  add2('월별 요약',sum);add2('준수 점검',chk,[9,30,52,12,40]);add2('개인별 근무',per);add2('콜 응답',call);for(const[n,r]of tabs)add2(n,r,[10,...r[0].slice(1).map(()=>11)]);
  await fileOut('수련환경평가자료_'+yy+'.xlsx',new Blob([XLSX.write(wb,{type:'array',bookType:'xlsx'})]))}
function headBtns(){const ok='Notification' in window&&Notification.permission==='default'&&S.me&&['res','ward','view'].includes(S.me.role);$('#ntfBtn').hidden=!ok}
function lunar(d){if(!LUNF)return '';const p=LUNF.formatToParts(new Date(d+'T12:00:00+09:00'));return '음 '+(p.find(x=>x.type==='month')?.value||'')+'.'+(p.find(x=>x.type==='day')?.value||'')}
function sunLon(ms){const JD=(ms+69e3)/864e5+2440587.5,T=(JD-2451545)/36525,r=Math.PI/180;const L0=280.46646+36000.76983*T+0.0003032*T*T,M=(357.52911+35999.05029*T-0.0001537*T*T)*r;
  const C=(1.914602-0.004817*T-0.000014*T*T)*Math.sin(M)+(0.019993-0.000101*T)*Math.sin(2*M)+0.000289*Math.sin(3*M);const l=L0+C-0.00569-0.00478*Math.sin((125.04-1934.136*T)*r);return ((l%360)+360)%360}
function solarTerm(d){if(d in STC)return STC[d];const t0=Date.UTC(+d.slice(0,4),+d.slice(5,7)-1,+d.slice(8,10))-9*36e5;const a=sunLon(t0);let b=sunLon(t0+864e5);if(b<a)b+=360;
  const ka=Math.floor(a/15),kb=Math.floor(b/15);return STC[d]=kb!==ka?TERMS[kb%24]:''}
/* 가톨릭 교회력 (한국 천주교 전례력 기준: 공현·승천·성체성혈은 주일에 지냄) */
function easter(y){const a=y%19,b=Math.floor(y/100),c=y%100,d=Math.floor(b/4),e=b%4,f=Math.floor((b+8)/25),g=Math.floor((b-f+1)/3),h=(19*a+b-d-g+15)%30,i=Math.floor(c/4),k=c%4,l=(32+2*e+2*i-h-k)%7,m=Math.floor((a+11*h+22*l)/451);
  const x=h+l-7*m+114;return y+'-'+pad(Math.floor(x/31))+'-'+pad(x%31+1)}
function litYear(y){if(LITC[y])return LITC[y];const M={};const dow=d=>pd(d).getDay();const set=(d,n,c,rk)=>{if(!M[d]||M[d].r<rk)M[d]={n,c,r:rk}};const E=easter(y),ash=add(E,-46);
  let ep=y+'-01-02';while(dow(ep))ep=add(ep,1);const bap=+ep.slice(8)>=7?add(ep,1):add(ep,7);
  set(y+'-01-01','천주의 성모 마리아 대축일','백',4);set(ep,'주님 공현 대축일','백',4);set(bap,'주님 세례 축일','백',3);
  for(let s=dow(bap)?add(bap,6):add(bap,7),n=2;s<ash;s=add(s,7),n++)set(s,'연중 제'+n+'주일','녹',2);
  set(ash,'재의 수요일','자',4);for(let i=1;i<=5;i++)set(add(ash,4+7*(i-1)),'사순 제'+i+'주일',i===4?'장미':'자',4);
  set(add(E,-7),'주님 수난 성지 주일','홍',5);set(add(E,-3),'주님 만찬 성목요일','백',5);set(add(E,-2),'주님 수난 성금요일','홍',5);set(add(E,-1),'부활 성야','백',5);set(E,'주님 부활 대축일','백',6);
  set(add(E,7),'부활 제2주일 (하느님의 자비 주일)','백',5);for(let i=3;i<=6;i++)set(add(E,7*(i-1)),'부활 제'+i+'주일','백',4);
  set(add(E,42),'주님 승천 대축일','백',4);set(add(E,49),'성령 강림 대축일','홍',5);set(add(E,56),'삼위일체 대축일','백',4);set(add(E,63),'그리스도의 성체 성혈 대축일','백',4);set(add(E,68),'예수 성심 대축일','백',4);
  const ck=add(advent1(y),-7);for(let s=add(E,56);s<ck;s=add(s,7))set(s,'연중 제'+(34-(di(ck)-di(s))/7)+'주일','녹',2);set(ck,'그리스도 왕 대축일','백',4);
  for(let i=0;i<4;i++)set(add(advent1(y),7*i),'대림 제'+(i+1)+'주일',i===2?'장미':'자',4);
  set(y+'-12-25','주님 성탄 대축일','백',6);let hf=null;for(let d=y+'-12-26';d<=y+'-12-31';d=add(d,1))if(!dow(d))hf=d;set(hf||y+'-12-30','성가정 축일','백',3);
  const holy=d=>d>=add(E,-7)&&d<=add(E,7);
  let jo=y+'-03-19';if(holy(jo))jo=add(E,-8);else if(!dow(jo))jo=add(jo,1);set(jo,'성 요셉 대축일','백',3.5);
  let an=y+'-03-25';if(holy(an))an=add(E,8);else if(!dow(an)&&an>=ash)an=add(an,1);set(an,'주님 탄생 예고 대축일','백',3.5);
  let im=y+'-12-08';if(!dow(im))im=add(im,1);set(im,'원죄 없이 잉태되신 복되신 동정 마리아 대축일 (한국 교회 수호자)','백',3.5);
  for(const[md,n,c,rk]of [['02-02','주님 봉헌 축일','백',2.5],['06-24','성 요한 세례자 탄생 대축일','백',3.5],['06-29','성 베드로와 성 바오로 사도 대축일','홍',3.5],['07-05','성 김대건 안드레아 사제 순교자 대축일','홍',3.5],['08-06','주님의 거룩한 변모 축일','백',2.5],['08-15','성모 승천 대축일','백',3.5],['09-14','성 십자가 현양 축일','홍',2.5],['09-20','한국 순교자 대축일','홍',3.5],['11-01','모든 성인 대축일','백',3.5],['11-02','위령의 날','자',2.6],['11-09','라테라노 대성전 봉헌 축일','백',2.5]])set(y+'-'+md,n,c,rk);
  return LITC[y]=M}
function daySub(d,o=calOpt()){const out=[];{const a=spLabel(d);if(a)out.push({t:a,k:'anniv'})}if(o.lunar){const l=lunar(d);if(l)out.push({t:l,k:'lun'})}if(o.term){const t=solarTerm(d);if(t)out.push({t,k:'term'})}if(o.lit){const x=litDay(d);if(x)out.push({t:x.n,k:'lit',c:x.c})}return out}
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
