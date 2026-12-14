/* ================= 기본 도구 ================= */
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pad=n=>String(n).padStart(2,'0');
const ymd=d=>d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate());
const pd=s=>{const[a,b,c]=s.split('-').map(Number);return new Date(a,b-1,c)};
const add=(s,n)=>{const d=pd(s);d.setDate(d.getDate()+n);return ymd(d)};
const DOW='일월화수목금토';
const ymOf=s=>s.slice(0,7);
const mDays=ym=>{const[y,m]=ym.split('-').map(Number),n=new Date(y,m,0).getDate();return Array.from({length:n},(_,i)=>ym+'-'+pad(i+1))};
const shiftYm=(ym,k)=>{const[y,m]=ym.split('-').map(Number),d=new Date(y,m-1+k,1);return d.getFullYear()+'-'+pad(d.getMonth()+1)};
const fmtD=s=>{const d=pd(s);return (d.getMonth()+1)+'/'+d.getDate()+'('+DOW[d.getDay()]+')'};
const fmtT=t=>{const d=new Date(t);return (d.getMonth()+1)+'/'+d.getDate()+' '+pad(d.getHours())+':'+pad(d.getMinutes())};
const toMin=t=>{const[h,m]=String(t).split(':').map(Number);return h*60+(m||0)};
const di=s=>Date.UTC(+s.slice(0,4),+s.slice(5,7)-1,+s.slice(8,10))/864e5;
const rnd=(n,set)=>{const a=crypto.getRandomValues(new Uint32Array(n));return [...a].map(x=>set[x%set.length]).join('')};
const uid=p=>p+Date.now().toString(36)+rnd(5,'abcdefghijklmnopqrstuvwxyz0123456789');
const newPw=()=>rnd(4,'abcdefghjkmnpqrstuvwxyz')+rnd(4,'23456789')+rnd(2,'!@#$%');
const inFrame=(()=>{try{return window.top!==window}catch(e){return true}})();
let DLP=null;const dlNs=()=>DLP??=(window.claude?.use?Promise.resolve(window.claude.use('downloads')).catch(()=>null):Promise.resolve(null));
const LS={get(k){try{return JSON.parse(localStorage.getItem('oncall:'+k))}catch(e){return null}},set(k,v){try{localStorage.setItem('oncall:'+k,JSON.stringify(v))}catch(e){}}};
const NOW=()=>{const q=new URLSearchParams(location.search).get('t');return q?new Date(q):new Date()};
const csv=rows=>rows.map(r=>r.map(v=>{v=String(v??'');return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v}).join(',')).join('\n');
const loadScript=src=>new Promise((ok,no)=>{const s=document.createElement('script');s.src=src;s.onload=ok;s.onerror=()=>no(new Error(src+' 불러오기 실패'));document.head.appendChild(s)});

/* ================= 저장소 어댑터 =================
   FB_CONFIG가 있으면 Firebase(Firestore+인증), 없으면 로컬 시험 모드(이 브라우저에만 저장). 화면 코드는 같은 함수만 씁니다. */
const FBV='10.12.2';
const BE={mode:window.FB_CONFIG?'fb':'local'};
const match=(x,w)=>!w||(w[1]==='=='?x[w[0]]===w[2]:w[1]==='>='?x[w[0]]>=w[2]:true);
if(BE.mode==='local'){
  const L={data:LS.get('db')||{},subs:[]};
  const persist=()=>LS.set('db',L.data);
  const emit=path=>{for(const s of L.subs){if(s.doc&&s.doc===path)s.cb(L.data[path]?structuredClone(L.data[path]):null);if(s.col&&path.startsWith(s.col+'/')&&path.split('/').length===2)s.cb(colOf(s.col,s.w))}};
  const colOf=(c,w)=>Object.entries(L.data).filter(([k,v])=>k.startsWith(c+'/')&&k.split('/').length===2&&match(v,w)).map(([,v])=>structuredClone(v));
  addEventListener('storage',e=>{if(e.key==='oncall:db'){const old=L.data;L.data=LS.get('db')||{};for(const k of new Set([...Object.keys(old),...Object.keys(L.data)]))if(JSON.stringify(old[k])!==JSON.stringify(L.data[k]))emit(k)}});
  Object.assign(BE,{
    watchDoc(path,cb){L.subs.push({doc:path,cb});cb(L.data[path]?structuredClone(L.data[path]):null)},
    watchCol(col,cb,w){L.subs.push({col,cb,w});cb(colOf(col,w))},
    async get(path){return L.data[path]?structuredClone(L.data[path]):null},
    async set(path,d){L.data[path]=structuredClone(d);persist();emit(path)},
    async merge(path,d){L.data[path]={...(L.data[path]||{}),...structuredClone(d)};persist();emit(path)},
    async del(path){delete L.data[path];persist();emit(path)},
    async init(){},
    async me(){const m=LS.get('sess');if(m?.role&&m.role!=='view'&&L.data['logins/'+m.id])m.appr=!!L.data['logins/'+m.id].appr;return m},
    async login(id,pw){const lg=L.data['logins/'+id];const c=(LS.get('cred')||{})[id];if(!lg||!c||await sha(c.salt+':'+pw)!==c.hash)throw new Error('아이디 또는 비밀번호가 맞지 않습니다.');if(lg.off)throw new Error('작성 권한이 회수된 계정입니다. 수련교육부에 문의하세요.');const me={id,role:lg.role,name:lg.name,ward:lg.ward||'',pid:lg.pid||'',appr:!!lg.appr};LS.set('sess',me);return me},
    async loginQr(key){const q=L.data['qrkeys/'+key];const c=L.data['app/config'];if(!q||c?.qr===false)throw new Error('qr');const me={id:'QR',role:'view',name:q.ward,ward:q.ward,qr:true};LS.set('sess',me);LS.set('qrkey',key);return me},
    async loginView(id){const lg=L.data['logins/'+id];if(!lg)throw new Error('없는 아이디입니다.');const me={id,role:'view',name:lg.name,ward:lg.ward||''};LS.set('sess',me);return me},
    async logout(){LS.set('sess',null)},
    async changePw(me,cur,nw){const cr=LS.get('cred')||{};const c=cr[me.id];if(!c||await sha(c.salt+':'+cur)!==c.hash)throw new Error('현재 비밀번호가 맞지 않습니다.');const salt=rnd(12,'abcdefghij0123456789');cr[me.id]={salt,hash:await sha(salt+':'+nw)};LS.set('cred',cr)},
    async createAccount(o,pw){if(L.data['logins/'+o.id])throw new Error(o.id+' 아이디가 이미 있습니다.');const cr=LS.get('cred')||{};const salt=rnd(12,'abcdefghij0123456789');cr[o.id]={salt,hash:await sha(salt+':'+pw)};LS.set('cred',cr);await BE.set('logins/'+o.id,{...o})},
    async reissue(id,pw){const cr=LS.get('cred')||{};const salt=rnd(12,'abcdefghij0123456789');cr[id]={salt,hash:await sha(salt+':'+pw)};LS.set('cred',cr)},
    async removeAccount(id){const cr=LS.get('cred')||{};delete cr[id];LS.set('cred',cr);await BE.del('logins/'+id)},
    async updateAccount(id,f){await BE.merge('logins/'+id,f)},
    async bootstrap(pw,cfg0){await BE.createAccount({id:'admin',role:'admin',name:'관리자',ward:'',pid:''},pw);await BE.set('app/meta',{at:Date.now()});await BE.set('app/config',cfg0);return BE.login('admin',pw)}
  });
}else{
  let APP,DB,AU,FS;
  const domain=()=>(window.FB_CONFIG.authDomain||'oncall.firebaseapp.com').replace(/^https?:\/\//,'');
  const mail=id=>id+'.'+Date.now().toString(36)+'@'+domain();
  const snapData=sn=>sn.exists?sn.data():null;
  Object.assign(BE,{
    async init(){const g='https://www.gstatic.com/firebasejs/'+FBV+'/';await loadScript(g+'firebase-app-compat.js');await loadScript(g+'firebase-auth-compat.js');await loadScript(g+'firebase-firestore-compat.js');
      APP=firebase.initializeApp(window.FB_CONFIG);DB=firebase.firestore();try{await DB.enablePersistence({synchronizeTabs:true})}catch(e){console.warn('offline cache',e.code)}AU=firebase.auth();FS=firebase.firestore;},
    watchDoc(path,cb){DB.doc(path).onSnapshot(sn=>cb(snapData(sn)),e=>{console.warn(path,e.code);cb(null)})},
    watchCol(col,cb,w){let q=DB.collection(col);if(w)q=q.where(w[0],w[1],w[2]);q.onSnapshot(qs=>cb(qs.docs.map(d=>d.data())),e=>{console.warn(col,e.code);cb([])})},
    async get(path){try{return snapData(await DB.doc(path).get())}catch(e){if(e.code==='unavailable'||e.code==='failed-precondition')throw new Error('Firebase에 연결할 수 없습니다 (인터넷 연결 확인)');return null}},
    async set(path,d){await DB.doc(path).set(d)},
    async merge(path,d){await DB.doc(path).set(d,{merge:true})},
    async del(path){await DB.doc(path).delete()},
    me(){return new Promise(ok=>{const off=AU.onAuthStateChanged(async u=>{off();if(!u)return ok(null);if(u.isAnonymous){const m=LS.get('sess');return ok(m&&m.role==='view'?m:null)}
      const x=await BE.get('users/'+u.uid);ok(x?{id:x.id,role:x.role,name:x.name,ward:x.ward||'',pid:x.pid||'',appr:!!x.appr}:null)})})},
    async login(id,pw){const lg=await BE.get('logins/'+id);if(!lg)throw new Error('아이디 또는 비밀번호가 맞지 않습니다.');if(lg.off)throw new Error('작성 권한이 회수된 계정입니다. 수련교육부에 문의하세요.');
      try{await AU.signInWithEmailAndPassword(lg.email,pw)}catch(e){throw new Error('아이디 또는 비밀번호가 맞지 않습니다.')}
      const x=await BE.get('users/'+AU.currentUser.uid);if(!x){await AU.signOut();throw new Error('계정 권한 정보가 없습니다. 관리자에게 문의하세요.')}
      const me={id:x.id,role:x.role,name:x.name,ward:x.ward||'',pid:x.pid||'',appr:!!x.appr};LS.set('sess',me);return me},
    async loginQr(key){const q=await BE.get('qrkeys/'+key);if(!q)throw new Error('qr');await AU.signInAnonymously();await DB.doc('anon/'+AU.currentUser.uid).set({key,at:Date.now()});const me={id:'QR',role:'view',name:q.ward,ward:q.ward,qr:true};LS.set('sess',me);LS.set('qrkey',key);return me},
    async loginView(id){const lg=await BE.get('logins/'+id);if(!lg)throw new Error('없는 아이디입니다.');await AU.signInAnonymously();await DB.doc('anon/'+AU.currentUser.uid).set({id,at:Date.now()});const me={id,role:'view',name:lg.name,ward:lg.ward||''};LS.set('sess',me);return me},
    async logout(){LS.set('sess',null);await AU.signOut()},
    async changePw(me,cur,nw){const u=AU.currentUser;await u.reauthenticateWithCredential(firebase.auth.EmailAuthProvider.credential(u.email,cur)).catch(()=>{throw new Error('현재 비밀번호가 맞지 않습니다.')});await u.updatePassword(nw)},
    async _mk(o,pw){const sec=firebase.apps.find(a=>a.name==='sec')||firebase.initializeApp(window.FB_CONFIG,'sec');const email=mail(o.id);const cr=await sec.auth().createUserWithEmailAndPassword(email,pw);const u=cr.user.uid;await sec.auth().signOut();return {email,uid:u}},
    async createAccount(o,pw){if(await BE.get('logins/'+o.id))throw new Error(o.id+' 아이디가 이미 있습니다.');const{email,uid:u}=await BE._mk(o,pw);
      const b=DB.batch();b.set(DB.doc('users/'+u),{id:o.id,role:o.role,name:o.name,ward:o.ward||'',pid:o.pid||''});b.set(DB.doc('logins/'+o.id),{...o,email,uid:u});await b.commit()},
    async reissue(id,pw){const lg=await BE.get('logins/'+id);const{email,uid:u}=await BE._mk(lg,pw);const b=DB.batch();
      b.set(DB.doc('users/'+u),{id,role:lg.role,name:lg.name,ward:lg.ward||'',pid:lg.pid||''});b.set(DB.doc('logins/'+id),{...lg,email,uid:u});if(lg.uid)b.delete(DB.doc('users/'+lg.uid));await b.commit()},
    async removeAccount(id){const lg=await BE.get('logins/'+id);const b=DB.batch();if(lg?.uid)b.delete(DB.doc('users/'+lg.uid));b.delete(DB.doc('logins/'+id));await b.commit()},
    async updateAccount(id,f){const lg=await BE.get('logins/'+id);const b=DB.batch();b.set(DB.doc('logins/'+id),f,{merge:true});if(lg?.uid)b.set(DB.doc('users/'+lg.uid),f,{merge:true});await b.commit()},
    async bootstrap(pw,cfg0){const email=mail('admin');const cr=await AU.createUserWithEmailAndPassword(email,pw);const u=cr.user.uid;const b=DB.batch();
      b.set(DB.doc('users/'+u),{id:'admin',role:'admin',name:'관리자',ward:'',pid:''});b.set(DB.doc('logins/admin'),{id:'admin',role:'admin',name:'관리자',ward:'',pid:'',email,uid:u});
      b.set(DB.doc('app/meta'),{at:Date.now()});b.set(DB.doc('app/config'),cfg0);await b.commit();const me={id:'admin',role:'admin',name:'관리자',ward:'',pid:''};LS.set('sess',me);return me}
  });
}

/* ================= 규칙·기본값 ================= */
const DEF_RULES={weekMax:80,weekEdu:8,contMax:24,restMin:10,nightWkMax:3,dayH:9,nightH:14.5,holH:24,dayStart:'08:00',nightStart:'17:30',handMin:30,escMin:10,prefOffMax:4,breakDay:1,breakDuty:3,handover:0};
const RULE_LABEL={weekMax:'주 수련시간 상한 (4주 평균, 시간)',weekEdu:'교육 목적 추가 허용 (시간/주)',contMax:'연속 수련 상한 (시간)',restMin:'수련 간 최소 휴식 (시간)',nightWkMax:'야간당직 상한 (4주 평균, 회/주)',dayH:'평일 정규 수련시간 (시간)',nightH:'평일 당직 추가 시간 (시간)',holH:'주말·공휴일 당직 시간 (시간)',dayStart:'정규 시작·당직 교대 시각',nightStart:'평일 당직 시작 시각',handMin:'교대 전후 함께 보여 줄 시간 (분)',escMin:'콜 무응답 안내까지 (분)',prefOffMax:'당직 불가 희망 한도 (일/월)',breakDay:'정규 근무 중 휴게 (시간, 근기법 제54조)',breakDuty:'당직 중 휴게 (시간, 24시간 당직은 3시간 이상)',handover:'인수인계 시간 (분, 최대 60 — 연속 수련 상한 안에서 자동으로 줄임, 별첨1)'};
const DEF_HOL='';
const SAMPLE_WARDS=[['본관 5병동(예시)',['내과'],'int-md'],['본관 6병동(예시)',['내과'],'int-md'],['본관 7병동(예시)',['외과','정형외과','신경외과'],'int-sx'],['본관 8병동(예시)',['산부인과','비뇨의학과','이비인후과','성형외과'],'int-sx,int-gp'],['중환자실(예시)',['내과','마취통증의학과'],'int-md']];
const LEAVE_T=['연차','병가','공가','경조사','포상휴가','출산전후휴가','유산·사산휴가','학회','파견','기타'],PREF_T=['당직 불가 희망','당직 희망'];
const DEF_SHIFTS='Day 07:00-15:00, Evening 15:00-23:00, Night 23:00-07:00';
const CFG0={qr:true,approval:true,rules:DEF_RULES,hol:DEF_HOL,slots:null,wards:null,idOnly:true,idOnlyTel:true,shifts:DEF_SHIFTS,callLog:true};
const ROLE={view:'보기 전용',ward:'병동',res:'전공의',dept:'과 당직 담당',edu:'수련교육부',admin:'관리자'};
const CAN={view:['now','table','search'],ward:['now','table','search'],res:['now','mine','table','search'],dept:['now','table','search','month'],edu:['now','table','search','month','rules','requests','calls','prof','stats','report','roster'],admin:['now','table','search','month','rules','requests','calls','prof','stats','report','roster','setup','accounts']};

/* ================= 상태 ================= */
const S={actual:{},profs:[],priv:null,alerts:[],me:null,ready:false,cfg:null,cfgSaved:false,rosters:{},phones:{},sched:{},leave:{},reqs:[],swaps:{},calls:[],logins:[],logs:[],ward:null,month:null,grp:'인턴',swapFor:null};
const subs={};
const shiftList=()=>String(cfg().shifts||DEF_SHIFTS).split(',').map(x=>x.trim().match(/^(.+?)\s+(\d{1,2}:\d{2})\s*[-~]\s*(\d{1,2}:\d{2})$/)).filter(Boolean).map(m=>({name:m[1],start:m[2],end:m[3]}));
const cfg=()=>S.cfg||norm({});
const holSet=()=>holSetX();
const isHol=(d,H=holSet())=>{const w=pd(d).getDay();return w===0||w===6||H.has(d)};
const staff=()=>!!S.me&&(S.me.role==='edu'||S.me.role==='admin');
const allowed=v=>!!S.me&&(S.me.qr?v==='now':CAN[S.me.role]?.includes(v))&&!(cfg().plan==='A'&&(PLAN_A_OFF.has(v)||(S.me.role==='dept'&&v==='month')));
const pName=id=>{for(const k of Object.keys(S.rosters).sort().reverse()){const p=S.rosters[k].people.find(x=>x.id===id);if(p){const t=S.phones[k]?.tel?.[id]||'';return {...p,tel:t}}}return profOf(id)};
const rot=p=>String(p.note||'').trim().split(/\s+/)[0]||'';
const yr=p=>/^\d+$/.test(String(p.year))?+p.year:0;
const codes=v=>String(v||'').split(/[,\s/]+/).filter(Boolean).map(x=>x.toUpperCase());
const slots=ym=>{const b=(cfg().slots||defaultSlots(people(ym||curYm()))).filter(s=>s.mode!=='turn');return [...b,...turnSlots(b)]};
const LV=l=>(+l===3?'3차(교수)':+l===2?'2차 콜':'1차 콜');

/* ================= 당직 시각 ================= */
const curYm=()=>ymOf(dutyNow().date);
const dutyOf=(date,sid)=>S.sched[ymOf(date)]?.a?.[date]?.[sid]||'';

/* ================= 병원 편성 규칙 (수련교육부 설정) =================
   법 기준(연속 이틀·주 3회·28일 12회·휴가·임산부)은 절대 조건, 아래 병원 규칙은 지키는 사람을 먼저 고르고 없으면 덜 어기는 사람 + 경고 */
const DEF_HR={quota:{'1':'','2':'','3':'','4':'',intern:'',etc:''},chiefCut:0,target:7,wkendOnce:true,wkendGap:0,wkendMax:'',minGap:2,weekMax:'',sameSub:true,newbieDays:0,rotDays:0,er:false,offMax:''};
const HR_FIELDS=[
 {k:'q1',grp:'연차별 월 당직 횟수',label:'1년차',q:'1'},{k:'q2',grp:'연차별 월 당직 횟수',label:'2년차',q:'2'},{k:'q3',grp:'연차별 월 당직 횟수',label:'3년차',q:'3'},{k:'q4',grp:'연차별 월 당직 횟수',label:'4년차',q:'4'},{k:'qi',grp:'연차별 월 당직 횟수',label:'인턴',q:'intern'},{k:'qe',grp:'연차별 월 당직 횟수',label:'임상강사 등',q:'etc'},
 {k:'chiefCut',grp:'연차별 월 당직 횟수',label:'의국장·인턴장 감면 (회)',type:'n'},{k:'target',grp:'연차별 월 당직 횟수',label:'1인당 월 목표 당직 (인력 계산용)',type:'n'},
 {k:'wkendOnce',grp:'요일·주말',label:'한 주말(금·토·일)에 1번만',type:'b'},{k:'wkendGap',grp:'요일·주말',label:'주말 당직 뒤 쉬는 주말 수',type:'n'},{k:'wkendMax',grp:'요일·주말',label:'월 주말·공휴일 당직 최대',type:'n'},
 {k:'offMax',grp:'신청',label:'한 사람 월 당직 불가 신청 한도 (일, 비우면 '+'공통 설정값)',type:'n'},
 {k:'er',grp:'간격·연속',label:'응급실 수련 과 (야간 주 평균 4회까지, 수련규정 제25조)',type:'b'},{k:'minGap',grp:'간격·연속',label:'당직 사이 최소 간격 (일, 1=법 기준)',type:'n'},{k:'weekMax',grp:'간격·연속',label:'한 주(월~일) 최대 (법 3회보다 적게)',type:'n'},
 {k:'sameSub',grp:'조합·자격',label:'같은 날 1·2차를 같은 분과가 맡지 않기',type:'b'},{k:'newbieDays',grp:'조합·자격',label:'새로 온 사람 첫 N일 당직 제외',type:'n'},{k:'rotDays',grp:'조합·자격',label:'인턴 순환과 바뀐 첫 N일 제외',type:'n'}];
const hrDoc=()=>S.hr||{};
const qkey=p=>p.dept==='인턴'?'intern':yr(p)?String(yr(p)):'etc';
const isChief=p=>/의국장|인턴장/.test(p.note||'');
const DOWS='일월화수목금토';const dowList=s=>[...String(s||'')].map(ch=>DOWS.indexOf(ch)).filter(x=>x>=0);
let GEN_ONLY=null;

/* 내 당직 (전공의) */
const stCls=st=>/승인|접수|완료|응답/.test(st)?'good':/반려|거절|무응답/.test(st)?'bad':'';

/* 편성 규칙 화면 */
const HR={dept:null,common:null,by:null};

/* 명단 */
let impBuf=null;
