async function ocrNotice(file){const ym=S.month||curYm();S.ntcOpen=true;S.ocr={kind:'notice',name:file.name||'붙여넣은 캡처',busy:{t:'준비 중',p:0}};render();
  try{const O=await ocrLib();const r=await O.readText(file,{onProgress:ocrProg});if(!S.ocr)return;if(!r.text.trim())throw new Error('사진에서 글자를 찾지 못했습니다. 글자가 크게 보이게 다시 캡처해 주세요.');
    S.ocr.res={text:r.text,cands:O.parseNotice(r.text,ym).map(g=>({...g,on:true}))};S.ocr.busy=null}
  catch(x){if(S.ocr){S.ocr.err=x.message||String(x);S.ocr.busy=null}}render()}
function ocrNoticeHtml(){const O=S.ocr;if(!O||O.kind!=='notice')return '';let h='<div class="ocrntc"><h4 style="margin:0 0 6px">📷 공지 사진에서 읽은 내용 <span class="hint">'+esc(O.name)+'</span></h4>';
  if(O.busy)return h+ocrBusyHtml()+'<div class="row" style="margin-top:6px"><button class="sm" id="ocrX">그만두기</button></div></div>';
  if(O.err)return h+'<p class="bad">'+esc(O.err)+'</p><button class="sm" id="ocrX">닫기</button></div>';
  const C=O.res.cands,kd={all:'종일 (08:00~다음 날 08:00)',day:'낮 (08:00~17:30)',night:'밤 (17:30~다음 날 08:00)'};
  const tm=g=>g.s.slice(11)+' ~ '+(g.e.slice(0,10)!==g.s.slice(0,10)?'다음 날 ':'')+g.e.slice(11);
  return h+'<textarea id="ocrTxt" rows="5" style="width:100%">'+esc(O.res.text)+'</textarea><p class="hint" style="margin:2px 0 6px">틀린 글자는 바로 고치세요.</p>'+
   '<div class="row"><button class="sm pri" id="ocrToNtc">게시 공지에 넣고 저장</button></div>'+
   (C.length?'<h4 style="margin:12px 0 6px">찾은 「인턴 없는 날」 '+C.length+'건</h4><div class="scroll"><table class="stack ocrcand"><thead><tr><th>넣기</th><th>날짜</th><th>시간</th><th>사유</th><th>대신 연락</th></tr></thead><tbody>'+
     C.map((g,i)=>'<tr><td><input type="checkbox" data-occ="'+i+'"'+(g.on?' checked':'')+' aria-label="넣기"></td><td><input class="num" data-ocd="'+i+'" value="'+g.day.replace(/-/g,'')+'" inputmode="numeric" aria-label="날짜"></td><td><select data-ock="'+i+'" aria-label="시간">'+(g.kind==='custom'?'<option value="custom" selected>글 그대로 ('+esc(tm(g))+')</option>':'')+Object.entries(kd).map(([k,v])=>'<option value="'+k+'"'+(g.kind===k?' selected':'')+'>'+v+'</option>').join('')+'</select></td><td><input data-ocw="'+i+'" value="'+esc(g.title)+'" aria-label="사유"></td><td><input data-ocv="'+i+'" value="'+esc(g.cover)+'" aria-label="대신 연락"></td></tr>').join('')+
     '</tbody></table></div><div class="row" style="margin-top:6px"><button class="sm pri" id="ocrGaps">고른 것을 인턴 없는 날로 추가</button><button class="sm" id="ocrX">닫기</button></div>'
   :'<p class="hint" style="margin:10px 0 0">글에서 날짜와 「인턴 없음·수료식·교육」 같은 말을 함께 찾지 못했습니다. 인턴 없는 날이 있으면 아래 칸에 직접 넣으세요.</p><button class="sm" id="ocrX" style="margin-top:6px">닫기</button>')+'</div>'}
function dayGap(d0,kind,g){const y=+d0.slice(0,4),m=+d0.slice(5,7),d=+d0.slice(8,10);const nx=ymd(new Date(y,m-1,d+1));
  if(kind==='custom'&&g){const sd=d0,sh=g.s.slice(11),ed=g.e.slice(0,10)!==g.s.slice(0,10)?nx:d0;return [sd+' '+sh,ed+' '+g.e.slice(11)]}
  return kind==='day'?[d0+' 08:00',d0+' 17:30']:kind==='night'?[d0+' 17:30',nx+' 08:00']:[d0+' 08:00',nx+' 08:00']}
