const dowList=s=>[...String(s||'')].map(ch=>DOWS.indexOf(ch)).filter(x=>x>=0);
let GEN_ONLY=null,GEN_FORCE=false;const isAutoS=s=>s.mode==='auto'||(GEN_FORCE&&s.mode==='manual');

/* 내 당직 (전공의) */
const stCls=st=>/승인|접수|완료|응답/.test(st)?'good':/반려|거절|무응답/.test(st)?'bad':'';

/* 편성 규칙 화면 */
const HR={dept:null,common:null,by:null};

/* 명단 */
let impBuf=null;
/* ===== 근무조별 보기 ===== */
const hm=m=>pad(Math.floor(((m%1440)+1440)%1440/60))+':'+pad(((m%1440)+1440)%1440%60);

/* ===== 인턴·전공의 등록 ===== */
const ROT_CODES=['MD','GS','OS','NS','GY','PD','ER','UR/ET','ET/UR','NU/EY','EY/NU','AN/PS','PS/AN','CS/RM','RM/CS'];
const REG={kind:'인턴',edit:null};
const telFmt=t=>{const d=String(t||'').replace(/\D/g,'');return d.length===11?d.slice(0,3)+'-'+d.slice(3,7)+'-'+d.slice(7):d.length===10?d.slice(0,3)+'-'+d.slice(3,6)+'-'+d.slice(6):String(t||'').trim()};

const isRosterRows=rows=>(rows||[]).some(r=>r&&String(r[0]??'').trim()==='임상과'&&String(r[2]??'').includes('성명'));

/* 설정 */
const ED={slots:null,wards:null};

/* ================= 라우팅·게이트 ================= */
let gateMode='login';
$('#loginForm').addEventListener('submit',async e=>{e.preventDefault();const err=$('#lgErr');err.textContent='';const btn=$('#lgBtn');btn.disabled=true;
  try{
    if(gateMode==='init'){const pw=$('#lgPw2').value;if(pw.length<8)throw new Error('8자 이상으로 정하세요.');S.me=await BE.bootstrap(pw,CFG0);gateMode='login';await afterLogin();return}
    if(gateMode==='change'){const nw=$('#lgPw2').value;if(nw.length<8)throw new Error('새 비밀번호는 8자 이상.');await BE.changePw(S.me,$('#lgPw').value,nw);gateMode='login';$('#lgPw').value='';$('#lgPw2').value='';render();return}
    const id=$('#lgId').value.trim().toLowerCase();if(!id)throw new Error('아이디를 넣으세요.');const pw=$('#lgPw').value;
    if(!pw){const c=await BE.get('app/config');if(c&&c.idOnly===false)throw new Error('관리자가 「아이디만으로 보기」를 꺼 두었습니다. 비밀번호를 넣으세요.');S.me=await BE.loginView(id)}
    else S.me=await BE.login(id,pw);
    $('#lgPw').value='';await afterLogin()}
  catch(x){err.textContent=x.message||String(x)}finally{btn.disabled=false}});
const VIEWS=['now','table','search','mine','month','rules','requests','calls','prof','stats','report','roster','setup','accounts'];
let rq=0;
const histOf=ym=>S.sched[ym]?.hist||[];
const histTxt=h=>fmtT(h.at)+' '+(pName(h.from)?.name||h.from||'(빈칸)')+' → '+(pName(h.to)?.name||h.to||'(빈칸)')+' · '+h.why+(h.by?' · '+h.by:'');
