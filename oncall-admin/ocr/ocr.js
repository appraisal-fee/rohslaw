/* 이미지 글자 읽기 (병동 당직 의사 찾기 관리 앱)
   - tesseract.js(Apache-2.0)를 이 폴더에서 불러와 이 PC 브라우저 안에서만 읽습니다. 사진은 밖으로 보내지 않습니다.
   - OCR.readTable(file,{names,onProgress}) : 당직표 사진·캡처 → 표(행·열)
   - OCR.readText(file,{onProgress})         : 공지 사진·캡처 → 글자
   - OCR.parseNotice(text,refYm)             : 공지 글에서 「인턴 없는 날」 후보 찾기 */
(function(){
'use strict';
const BASE=(document.currentScript&&document.currentScript.src||location.href).replace(/[^/]*$/,'');
let W=null,WP=null,progCb=null;
const say=(t,p)=>{try{progCb&&progCb(t,p)}catch{}};
function loadJs(src){return new Promise((ok,no)=>{const s=document.createElement('script');s.src=src;s.onload=ok;s.onerror=()=>no(new Error('글자 읽기 엔진을 불러오지 못했습니다'));document.head.appendChild(s)})}
let WE=null;
async function engWorker(){if(WE)return WE;WE=await Tesseract.createWorker('eng',1,{workerPath:BASE+'worker.min.js',corePath:BASE,langPath:BASE,gzip:true});return WE}
function cropUp(c,x0,y0,w,h,k){const o=document.createElement('canvas'),p=Math.round(h*0.4);o.width=Math.round((w+2*p)*k);o.height=Math.round((h+2*p)*k);const x=o.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,o.width,o.height);x.imageSmoothingQuality='high';x.drawImage(c,x0,y0,w,h,p*k,p*k,w*k,h*k);return o}
async function worker(){
  if(W)return W;if(WP)return WP;
  WP=(async()=>{
    say('글자 읽기 엔진 준비 중 (처음 한 번은 10~30초)',0.02);
    if(!window.Tesseract)await loadJs(BASE+'tesseract.min.js');
    const w=await Tesseract.createWorker(['kor','eng'],1,{workerPath:BASE+'worker.min.js',corePath:BASE,langPath:BASE,gzip:true,
      logger:m=>{if(m.status==='recognizing text')return;if(m.progress!=null)say('글자 읽기 엔진 준비 중 — '+(m.status||''),Math.min(.2,.02+m.progress*.18))}});
    W=w;return w})();
  try{return await WP}catch(e){WP=null;throw e}
}

/* ---------- 이미지 → 캔버스 ---------- */
async function toCanvas(file){
  let bmp;
  if(file instanceof HTMLCanvasElement)return file;
  try{bmp=await createImageBitmap(file)}catch{
    const url=URL.createObjectURL(file);bmp=await new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=()=>no(new Error('이미지를 열지 못했습니다 (PNG·JPG 사진이나 캡처를 넣으세요)'));i.src=url});
  }
  const w0=bmp.width,h0=bmp.height;let k=1;
  if(w0<1400)k=Math.min(3,1400/w0);if(w0*k>3000)k=3000/w0;
  const c=document.createElement('canvas');c.width=Math.round(w0*k);c.height=Math.round(h0*k);
  const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);x.imageSmoothingQuality='high';x.drawImage(bmp,0,0,c.width,c.height);return c;
}
function gray(c){const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data,n=c.width*c.height,g=new Uint8Array(n);for(let i=0,j=0;i<n;i++,j+=4)g[i]=(d[j]*299+d[j+1]*587+d[j+2]*114)/1000|0;return g}
function otsu(g){const h=new Array(256).fill(0);for(const v of g)h[v]++;const n=g.length;let sum=0;for(let i=0;i<256;i++)sum+=i*h[i];let sB=0,wB=0,best=0,t=128;for(let i=0;i<256;i++){wB+=h[i];if(!wB)continue;const wF=n-wB;if(!wF)break;sB+=i*h[i];const mB=sB/wB,mF=(sum-sB)/wF,v=wB*wF*(mB-mF)*(mB-mF);if(v>best){best=v;t=i}}return t}
function binar(c){const g=gray(c),t=Math.min(200,otsu(g)),b=new Uint8Array(g.length);for(let i=0;i<g.length;i++)b[i]=g[i]<t?1:0;return b}
/* 기울기 바로잡기: 각도별로 가로 투영의 뾰족함이 가장 큰 각도 */
function skewAngle(c){
  const s=Math.min(1,700/c.width),w=Math.round(c.width*s),h=Math.round(c.height*s);
  const t=document.createElement('canvas');t.width=w;t.height=h;t.getContext('2d').drawImage(c,0,0,w,h);
  const b=binar(t),pts=[];for(let y=0;y<h;y++)for(let x=0;x<w;x+=2)if(b[y*w+x])pts.push(x,y);
  if(pts.length<200)return 0;
  let best=-1,ang=0;
  const score=a=>{const r=a*Math.PI/180,sn=Math.sin(r),cs=Math.cos(r),off=w,H=new Float64Array(h+2*w);for(let i=0;i<pts.length;i+=2){const y=Math.round(pts[i+1]*cs-pts[i]*sn)+off;if(y>=0&&y<H.length)H[y]++}let q=0;for(const v of H)q+=v*v;return q};
  for(let a=-6;a<=6.001;a+=0.5){const q=score(a);if(q>best){best=q;ang=a}}
  for(let a=ang-0.5;a<=ang+0.501;a+=0.1){const q=score(a);if(q>best){best=q;ang=a}}
  return Math.abs(ang)<0.15?0:ang;
}
function clean(c){const x=c.getContext('2d'),im=x.getImageData(0,0,c.width,c.height),d=im.data;const g=gray(c);const t=otsu(g),lo=Math.max(0,t-90),hi=Math.min(250,t+40);
  for(let i=0,j=0;i<g.length;i++,j+=4){let v=(g[i]-lo)*255/(hi-lo);v=v<0?0:v>255?255:v;d[j]=d[j+1]=d[j+2]=v}const o=document.createElement('canvas');o.width=c.width;o.height=c.height;o.getContext('2d').putImageData(im,0,0);return o}
function rotate(c,deg){if(!deg)return c;const r=deg*Math.PI/180,w=c.width,h=c.height,o=document.createElement('canvas');o.width=w;o.height=h;const x=o.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,w,h);x.translate(w/2,h/2);x.rotate(-r);x.drawImage(c,-w/2,-h/2);return o}

/* ---------- 표 선 찾기 ---------- */
function runs(b,w,h,horiz){ // 각 줄의 가장 긴 연속 검은 길이(틈 3px 허용)
  const L=horiz?h:w,M=horiz?w:h,out=new Int32Array(L);
  for(let i=0;i<L;i++){let best=0,cur=0,gap=0;for(let j=0;j<M;j++){const v=horiz?b[i*w+j]:b[j*w+i];if(v){cur+=1+gap;gap=0;if(cur>best)best=cur}else if(cur&&gap<3)gap++;else{cur=0;gap=0}}out[i]=best}
  return out}
function group(idx){const g=[];for(const i of idx){const l=g[g.length-1];if(l&&i-l.b<=3)l.b=i;else g.push({a:i,b:i})}return g.map(x=>Math.round((x.a+x.b)/2))}
function findGrid(b,w,h){
  const hr=runs(b,w,h,true);const hMax=Math.max(...hr);if(hMax<w*0.25)return null;
  let H=group([...hr.keys()].filter(i=>hr[i]>=hMax*0.6));
  if(H.length<3)return null;
  const top=H[0],bot=H[H.length-1];
  const sub=new Uint8Array(w*(bot-top+1));for(let y=top;y<=bot;y++)sub.set(b.subarray(y*w,y*w+w),(y-top)*w);
  const vr=runs(sub,w,bot-top+1,false);let V=group([...vr.keys()].filter(i=>vr[i]>=(bot-top)*0.6));
  if(V.length<2)return null;
  // 안쪽 줄 간격이 너무 좁은 것(굵은 선) 정리
  const clean=a=>a.filter((v,i)=>i===0||v-a[i-1]>6);H=clean(H);V=clean(V);
  // 바깥 테두리가 없는 표: 왼쪽/오른쪽 끝을 그림 끝으로
  return{H,V};
}

/* 선 없는 표: 글자 덩어리 사이 빈 줄·빈 칸으로 칸 나누기 */
function synthGrid(b,w,h){
  const rowInk=new Int32Array(h);for(let y=0;y<h;y++){let n=0;for(let x=0;x<w;x++)n+=b[y*w+x];rowInk[y]=n}
  let bands=[],y=0;while(y<h){while(y<h&&rowInk[y]<2)y++;if(y>=h)break;const a=y;while(y<h&&rowInk[y]>=2)y++;bands.push({a,b:y-1})}
  bands=bands.filter(x=>x.b-x.a>=3);if(bands.length<3)return null;
  const hs=bands.map(x=>x.b-x.a).sort((p,q)=>p-q),mh=hs[hs.length>>1];
  // 줄(밑줄) 같은 얇은 띠는 빼기
  bands=bands.filter(x=>x.b-x.a>=mh*0.35);
  const colHit=new Int32Array(w);for(const bd of bands){const seen=new Uint8Array(w);for(let yy=bd.a;yy<=bd.b;yy++)for(let x=0;x<w;x++)if(b[yy*w+x])seen[x]=1;for(let x=0;x<w;x++)colHit[x]+=seen[x]}
  const lim=Math.max(1,bands.length*0.08);const gaps=[];let x=0;
  while(x<w){while(x<w&&colHit[x]>lim)x++;const a=x;while(x<w&&colHit[x]<=lim)x++;if(x-a>=mh*0.9)gaps.push([a,x-1])}
  const inner=gaps.filter(g=>g[0]>0&&g[1]<w-1);
  const left=gaps.length&&gaps[0][0]===0?gaps[0][1]:0,right=gaps.length&&gaps[gaps.length-1][1]===w-1?gaps[gaps.length-1][0]:w-1;
  const bestX=g=>{let mn=1e9;for(let xx=g[0];xx<=g[1];xx++)mn=Math.min(mn,colHit[xx]);let bs=g[0],bl=-1,xx=g[0];while(xx<=g[1]){if(colHit[xx]!==mn){xx++;continue}const a=xx;while(xx<=g[1]&&colHit[xx]===mn)xx++;if(xx-a>bl){bl=xx-a;bs=a}}return Math.round(bs+bl/2)};
  const V=[Math.max(0,left-10),...inner.map(bestX),Math.min(w-1,right+10)];
  if(V.length<3)return null;
  const H=[Math.max(0,bands[0].a-4)];for(let i=1;i<bands.length;i++)H.push(Math.round((bands[i-1].b+bands[i].a)/2));H.push(Math.min(h-1,bands[bands.length-1].b+4));
  // 칸 경계를 가로지르는 줄(제목 등)은 한 칸으로
  const full=new Set(),ext={};bands.forEach((bd,i)=>{const on=new Uint8Array(w);for(let yy=bd.a;yy<=bd.b;yy++)for(let xx=0;xx<w;xx++)if(b[yy*w+xx])on[xx]=1;let seg=0,xx=0;while(xx<w){while(xx<w&&!on[xx])xx++;if(xx>=w)break;seg++;let gap=0;while(xx<w&&gap<mh*0.9){if(on[xx])gap=0;else gap++;xx++}}if(seg<=Math.max(1,Math.floor((V.length-1)/3))){let x0=w,x1=0;for(let q=0;q<w;q++)if(on[q]){if(q<x0)x0=q;x1=q}ext[i]=[Math.max(0,x0-12),Math.min(w-1,x1+12)];full.add(i)}});
  return{H,V,full,ext};
}


/* ---------- 촘촘한 표(날짜가 가로로 31칸) ---------- */
const CODE_CH='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789()~:/+-. 병동당직반저녁연차오전휴가정규필기시험익일시주간야간데이나이트브릿지교육';
function cellCanvas(G8,W,x0,y0,x1,y1,thin){const cw=x1-x0,ch=y1-y0;if(cw<6||ch<6)return null;const a=new Uint8Array(cw*ch);for(let y=0;y<ch;y++)for(let x=0;x<cw;x++)a[y*cw+x]=G8[(y0+y)*W+x0+x];
  let mn=255,mx=0;for(const v of a){if(v<mn)mn=v;if(v>mx)mx=v}if(mx-mn<40)return null;
  let t=otsu(a);let dark=0;for(const v of a)if(v<t)dark++;
  if(dark>a.length*0.55){for(let i=0;i<a.length;i++)a[i]=255-a[i];t=255-t;dark=a.length-dark}
  const b=new Uint8Array(a.length);for(let i=0;i<a.length;i++)b[i]=a[i]<t?1:0;
  const wipeRow=y=>{for(let x=0;x<cw;x++){b[y*cw+x]=0;a[y*cw+x]=255}},wipeCol=x=>{for(let y=0;y<ch;y++){b[y*cw+x]=0;a[y*cw+x]=255}};
  for(let y=0;y<ch;y++){let n=0;for(let x=0;x<cw;x++)n+=b[y*cw+x];if(n>cw*0.6)wipeRow(y)}
  for(let x=0;x<cw;x++){let n=0;for(let y=0;y<ch;y++)n+=b[y*cw+x];if(n>ch*0.7)wipeCol(x)}
  let ul=0;{let L=cw,R=0;for(let y=0;y<ch;y++)for(let x=0;x<cw;x++)if(b[y*cw+x]){if(x<L)L=x;if(x>R)R=x}const tw=R-L+1;
   for(let y=0;y<ch;y++){let best=0,cur=0;for(let x=0;x<cw;x++){if(b[y*cw+x]){cur++;if(cur>best)best=cur}else cur=0}if(tw>20&&best>tw*0.5){wipeRow(y);if(y>ch*0.5)ul=1}}}
  let ink=0;for(const v of b)ink+=v;if(ink<12)return null;
  const rowsInk=[];for(let y=0;y<ch;y++){let n=0;for(let x=0;x<cw;x++)n+=b[y*cw+x];rowsInk.push(n)}
  const bands=[];let y=0;while(y<ch){while(y<ch&&rowsInk[y]===0)y++;if(y>=ch)break;const s=y;while(y<ch&&rowsInk[y]>0)y++;if(y-s>=3)bands.push([s,y])}
  if(!bands.length)return null;const top=Math.max(0,bands[0][0]-1),bot=Math.min(ch,bands[bands.length-1][1]+1);let lx=cw,rx=0;for(let yy=top;yy<bot;yy++)for(let x=0;x<cw;x++)if(b[yy*cw+x]){if(x<lx)lx=x;if(x>rx)rx=x}
  lx=Math.max(0,lx-1);rx=Math.min(cw-1,rx+1);
  const bh=bands.map(q=>q[1]-q[0]).sort((p,q)=>p-q)[bands.length>>1];const k=Math.max(1,Math.min(5,32/bh));
  const sm=document.createElement('canvas');sm.width=rx-lx+1;sm.height=bot-top;const sx=sm.getContext('2d'),im=sx.createImageData(sm.width,sm.height);
  for(let yy=0;yy<sm.height;yy++)for(let x=0;x<sm.width;x++){const v=a[(top+yy)*cw+lx+x],j=(yy*sm.width+x)*4;im.data[j]=im.data[j+1]=im.data[j+2]=v;im.data[j+3]=255}
  sx.putImageData(im,0,0);
  const pad=12,iw=Math.round(sm.width*k),ih=Math.round(sm.height*k),o=document.createElement('canvas');o.width=iw+2*pad;o.height=ih+2*pad;const ox=o.getContext('2d');ox.fillStyle='#fff';ox.fillRect(0,0,o.width,o.height);ox.imageSmoothingQuality='high';ox.drawImage(sm,pad,pad,iw,ih);
  // 굵은 글씨는 조금 가늘게: 기준값을 낮춰 두 값으로
  const od=ox.getImageData(0,0,o.width,o.height),D=od.data;let dens=0,area=0;for(let yy=top;yy<bot;yy++)for(let x=lx;x<=rx;x++){area++;dens+=b[yy*cw+x]}dens/=area||1;const f=thin?0.6:0.8;const tt=Math.round(t*f+mn*(1-f));for(let j=0;j<D.length;j+=4){const v=D[j]<tt?0:255;D[j]=D[j+1]=D[j+2]=v}ox.putImageData(od,0,0);
  return{cv:o,lines:bands.length,ul}}
const fixNum=t=>String(t||'').replace(/[lI|\]!]/g,'1').replace(/[oO]/g,'0').replace(/[sS]/g,'5').replace(/[zZ]/g,'2').replace(/[^\d/]/g,'');
async function readDense(c,G,names,wk){
  const{H,V}=G,nR=H.length-1,nC=V.length-1,W=c.width,G8=gray(c);
  const cw=[];for(let k=0;k<nC;k++)cw.push(V[k+1]-V[k]);const mw=[...cw].sort((a,b)=>a-b)[nC>>1];const wide=cw.map(x=>x>mw*3.2);
  const rows=Array.from({length:nR},()=>Array(nC).fill('')),conf=Array.from({length:nR},()=>Array(nC).fill(100));
  const WL=[...new Set([...names.join(''),...CODE_CH])].join('');
  const NW=[...new Set([...names.join(''),...'()~0123456789익시 휴가'])].join('');
  const nameOk=t=>{const m=String(t).match(/[가-힣]{2,4}/g)||[];return m.length&&m.every(x=>/^(휴가|익)$/.test(x)||snapName(x,names,1))};
  const pick=async(q,wl)=>{
    const go=async l=>{await wk.setParameters({tessedit_pageseg_mode:q.lines>1?'6':'7',tessedit_char_whitelist:l||''});const d=(await wk.recognize(q.cv)).data;return{t:(d.text||'').replace(/\s*\n\s*/g,' ').trim(),c:d.confidence|0}};
    let x;if(wl&&names.length>=3){x=await go(NW);
      if(!(nameOk(x.t)&&x.c>=30)){const y=await go(wl);const CODE=/^(OFF|ICU|D|N|3N|N3|ER|R|[A-Z]{2}(\/[A-Z]{2})?)$/;
        const yOnlyLatin=!/[가-힣]/.test(y.t),yCode=y.t.split(/\s+/).every(w=>CODE.test(w.replace(/[()]/g,''))||/^[\d~:()익시]+$/.test(w));
        const looseX=(String(x.t).match(/[가-힣]{2,4}/g)||[]).some(m=>snapName(m,names,3));
        if(nameOk(x.t)||(looseX&&!(yOnlyLatin&&yCode)));else if(yOnlyLatin&&!yCode&&/[가-힣]/.test(x.t));else if(y.c>=x.c-10||!/[가-힣]/.test(x.t))x=y;
        if(!/[가-힣]/.test(x.t)&&!/^(OFF|ICU|D|N|3N|N3)$/.test(x.t.trim())){await wk.setParameters({tessedit_pageseg_mode:'8',tessedit_char_whitelist:[...new Set(names.join(''))].join('')});const z=(await wk.recognize(q.cv)).data;const zt=(z.text||'').replace(/\s+/g,'');const sn=snapName(zt,names,2);if(sn)x={t:sn.name+(x.t.match(/\(.*\)/)?' '+x.t.match(/\(.*\)/)[0]:''),c:Math.min(45,z.confidence|0)}}}}
    else x=await go(wl);
    return x};
  const rd=async(r,k,wl)=>{const q=cellCanvas(G8,W,V[k]+2,H[r]+2,V[k+1]-2,H[r+1]-2);if(!q)return;let x=await pick(q,wl);
    if(q.ul&&wl&&names.length>=3&&!(nameOk(x.t)&&x.c>=60)){const q2=cellCanvas(G8,W,V[k]+2,H[r]+2,V[k+1]-2,H[r+1]-2,1);if(q2){const x2=await pick(q2,wl);if((nameOk(x2.t)&&!nameOk(x.t))||(nameOk(x2.t)&&x2.c>x.c))x=x2}}
    rows[r][k]=x.t;conf[r][k]=x.c};
  // 1) 위쪽 줄에서 날짜 줄 찾기
  let dateRow=-1,first=-1;const look=Math.min(nR,5);let done=0,tot=nR*nC;
  for(let r=0;r<look&&dateRow<0;r++){for(let k=0;k<nC;k++){if(!wide[k])await rd(r,k,'0123456789/');done++}
    const nums=rows[r].map(fixNum);const hits=nums.map((v,k)=>/^\d{1,2}$/.test(v)&&+v>=1&&+v<=31||/^\d{1,2}\/\d{1,2}$/.test(v)?k:-1).filter(k=>k>=0);
    if(hits.length>=8){dateRow=r;first=hits[0];const cnt={};for(const k of hits){const v=nums[k];if(/^\d{1,2}$/.test(v)){const o=+v-k;cnt[o]=(cnt[o]||0)+1}}const off=+Object.entries(cnt).sort((a,b)=>b[1]-a[1])[0][0];
      let last=hits[hits.length-1];for(let k=last+1;k<nC;k++)if(!wide[k])last=k;
      rows[r]=rows[r].map((v,k)=>{if(k<first-1||k>last)return '';const d=k+off;if(/\//.test(nums[k]))return nums[k];if(d>=1&&d<=31&&k>=first)return String(d);return k<first?'':(nums[k]||'')});
      // 앞 칸(지난달 말일)·뒤 칸(다음 달 1일)
      if(first>0&&/\//.test(nums[first-1]||''))rows[r][first-1]=nums[first-1];
      break}
    rows[r]=Array(nC).fill('');say('표 읽는 중',0.25)}
  if(dateRow<0)return null;
  // 요일 줄은 건너뜀
  let body=dateRow+1;
  for(let r=0;r<dateRow;r++)rows[r]=Array(nC).fill('');
  // 2) 왼쪽 이름표 칸 먼저 → 사람별(개인용) 표인지 판단
  const lab=[];for(let k=0;k<first;k++)if(!wide[k])lab.push(k);
  for(let r=body;r<nR;r++)for(const k of lab){await rd(r,k,'');done++}
  let pRows=0,nRows=0;const rowName={};
  for(let r=body;r<nR;r++){const L=lab.map(k=>rows[r][k]).join(' ');if(!L.trim())continue;nRows++;for(const m of L.match(/[가-힣]{2,4}/g)||[]){const q=snapName(m,names,1);if(q){rowName[r]=q.name;pRows++;break}}}
  const personal=names.length>=3&&nRows>0&&pRows>=nRows*0.5;
  const PCODE='ICUOFDN3AB병동당직반저녁연차오전휴가()~0123456789시익';
  const ink=Array.from({length:nR},()=>Array(nC).fill(0)),nl=Array.from({length:nR},()=>Array(nC).fill(0));
  for(let r=body;r<nR;r++){
    for(let k=first;k<nC;k++){if(wide[k]){done++;continue}
      if(personal){const q=cellCanvas(G8,W,V[k]+2,H[r]+2,V[k+1]-2,H[r+1]-2);if(q){ink[r][k]=1;nl[r][k]=q.lines;await wk.setParameters({tessedit_pageseg_mode:q.lines>1?'6':'7',tessedit_char_whitelist:PCODE});const d=(await wk.recognize(q.cv)).data;rows[r][k]=(d.text||'').replace(/\s+/g,' ').trim();conf[r][k]=d.confidence|0;
          if(q.ul&&!/[가-힣A-Z]/.test(rows[r][k])){const q2=cellCanvas(G8,W,V[k]+2,H[r]+2,V[k+1]-2,H[r+1]-2,1);if(q2){const d2=(await wk.recognize(q2.cv)).data;if((d2.text||'').trim())rows[r][k]=(d2.text||'').replace(/\s+/g,' ').trim()}}}}
      else await rd(r,k,WL);
      done++;if(done%6===0)say('표 읽는 중 '+Math.round(100*done/tot)+'%',0.25+0.7*done/tot)}}
  if(personal){for(let r=body;r<nR;r++){const raw=rows[r].slice();let er=0;
      for(let k=first;k<nC;k++)if(rows[r][k]||ink[r][k]){const c0=rows[r][k];const c1=codeSnap(c0,'',ink[r][k],nl[r][k]);if(c1!==c0){rows[r][k]=c1;conf[r][k]=c1.endsWith('?')?20:Math.min(conf[r][k],70)}if(/^(D|N|3N|N3)$/.test(rows[r][k]))er++}
      if(er>=3)for(let k=first;k<nC;k++)if(rows[r][k]==='당직?'||(/^당직/.test(rows[r][k])&&nl[r][k]<2)){rows[r][k]=/3/.test(raw[k])?'3N?':'N?';conf[r][k]=20}}}
  // 요일 줄 제거(한 글자 요일만 있는 줄)
  const wk1=rows[body]||[];if(wk1.slice(first).filter(v=>/^[월화수목금토일]$/.test(v)).length>=5)rows[body]=Array(nC).fill('');
  return{rows,conf,dateRow,first,personal,rowName}}
/* 사람별 표 칸 글자 → 정해진 근무 이름 */
function codeSnap(t,grp,ink,lines){const s=String(t||'').replace(/\s+/g,'');const OKH=['03','07','12','18','19','21'];
  const tm=s.match(/(\d{1,2})\D{0,3}?(\d{1,2})/);let a=tm&&tm[1].padStart(2,'0'),b=tm&&tm[2].padStart(2,'0');const goodT=tm&&OKH.includes(a)&&OKH.includes(b)&&a!==b;
  const tsuf=()=>goodT?' ('+a+'~'+(+b<+a?'익':'')+b+'시)':'';
  if(!s)return ink?'당직?':'';
  if(/^(OFF|0FF|OF|CFF|DFF|OFE|FF|0F|OFP)$/.test(s)||/O[FE]F|^C?FF$/.test(s))return 'OFF';
  if(/연|차|휴가/.test(s))return '연차';
  if(/N3/.test(s))return 'N3';if(/^3N$|^3N[^3]/.test(s))return '3N';if(/^N$/.test(s))return 'N';if(/^[D0O]$|^00$/.test(s))return 'D';
  if(/저|녁|18/.test(s))return '저녁 (18~21시)';
  if(/오전|12/.test(s))return '오전 (07~12시)';
  if(/반/.test(s)||(/21/.test(s)&&!/07|19/.test(s)))return goodT&&b!=='21'?'반당직'+tsuf():'반당직 (~21시)';
  if(/^(IC|1C|ICU|ICY|ICV|16[04]|10[04]|IGU)/.test(s)&&!/XI/.test(s))return 'ICU';
  if(lines>1&&/병|동|[8B]/.test(s)&&!/^\(/.test(s))return '병동B (당직)'+(/(07|19)/.test(s)&&goodT?tsuf():'');
  if(/^(병동|[가-힣A-Z0-9]{0,3})A$/.test(s)||(lines<2&&/^병동/.test(s)))return '병동A';
  if(/^병동|^[가-힣]{0,2}[8B]\(?당|^병동8|^[A-Z]{0,3}B\(?당/.test(s))return '병동B (당직)';
  if(/당|직|XI|X/.test(s)||(ink&&s.length<=3&&!/^\d+$/.test(s)))return '당직'+(goodT?tsuf():'');
  return s+'?'}


/* ---------- 이름 맞추기 ---------- */
const CHO=19,JUNG=21,JONG=28;
function jamo(s){const o=[];for(const ch of s){const c=ch.charCodeAt(0)-0xAC00;if(c>=0&&c<11172){o.push('c'+((c/(JUNG*JONG))|0),'j'+(((c/JONG)|0)%JUNG));if(c%JONG)o.push('t'+c%JONG)}else o.push(ch)}return o}
function lev(a,b){const m=a.length,n=b.length;if(!m)return n;if(!n)return m;let p=Array.from({length:n+1},(_,i)=>i);for(let i=1;i<=m;i++){const q=[i];for(let j=1;j<=n;j++)q[j]=Math.min(p[j]+1,q[j-1]+1,p[j-1]+(a[i-1]===b[j-1]?0:1));p=q}return p[n]}
function snapName(t,names,lim0){
  const s=String(t||'').replace(/\s+/g,'');if(!s||!names||!names.length)return null;
  if(!/^[가-힣]{2,5}$/.test(s))return null;if(names.includes(s))return{name:s,d:0};
  const J=jamo(s);let best=null,b2=1e9;
  for(const n of names){const d=lev(J,jamo(n));if(!best||d<best.d){if(best)b2=best.d;best={name:n,d}}else if(d<b2)b2=d}
  const lim=lim0||(s.length<=2?1:2);
  return best&&best.d<=lim&&b2>best.d?best:null;
}

/* ---------- 글자 정리 ---------- */
function tidy(t,isFirstCol){
  let s=String(t||'').replace(/[|¦\[\]{}_~`"“”'‘’]/g,' ').replace(/\s+/g,' ').trim();
  if(/^[가-힣 ]+$/.test(s)&&s.replace(/ /g,'').length<=5)s=s.replace(/ /g,'');
  if(isFirstCol){const d=s.replace(/[lI|]/g,'1').replace(/[oO]/g,'0').replace(/[sS]/g,'5');if(/^\d{1,2}\s*일?(\s*\(.\))?$/.test(d)||/^\d{1,2}[./]\d{1,2}/.test(d))s=d}
  s=s.replace(/^[.,·:;\-]+|[.,·:;\-]+$/g,'').trim();
  return s;
}

async function recog(w,c,psm,rect){await w.setParameters({tessedit_pageseg_mode:String(psm),preserve_interword_spaces:'1'});const r=await w.recognize(c,rect?{rectangle:rect}:{},{blocks:true,text:true});return r.data}
function wordsOf(d){const o=[];for(const b of d.blocks||[])for(const p of b.paragraphs||[])for(const l of p.lines||[])for(const x of l.words||[])if(x.text&&x.text.trim())o.push({t:x.text,c:x.confidence,x0:x.bbox.x0,y0:x.bbox.y0,x1:x.bbox.x1,y1:x.bbox.y1});return o}

/* 표 모양 그대로 읽기 */
async function readTable(file,opt={}){
  progCb=opt.onProgress;const names=[...new Set((opt.names||[]).filter(Boolean))];
  let c=await toCanvas(file);
  say('사진 바로 세우는 중',0.22);const ang=skewAngle(c);c=rotate(c,ang);
  const b=binar(c),w=c.width,h=c.height;const g0=gray(c),bl=new Uint8Array(g0.length);for(let i=0;i<g0.length;i++)bl[i]=g0[i]<225?1:0;let G=findGrid(bl,w,h);if(!G){G=synthGrid(b,w,h);if(G)G.syn=1}
  const rc=clean(c);const wk=await worker();
  let rows=[],conf=[],mode;
  let D=null;if(G&&!G.syn&&G.V.length-1>=15){say('촘촘한 표 읽는 중',0.24);D=await readDense(c,G,names,wk);if(D){rows=D.rows;conf=D.conf;mode='dense'}}
  if(D){}
  else if(G){
    mode=G.syn?'lines-free':'grid';const{H,V}=G;const nR=H.length-1,nC=V.length-1;let done=0;const tot=nR*nC;
    for(let r=0;r<nR;r++){rows.push([]);conf.push([]);
      if(G.full&&G.full.has(r)){const E=G.ext[r]||[0,w-1];const d=await recog(wk,rc,7,{left:E[0],top:H[r],width:E[1]-E[0],height:H[r+1]-H[r]});rows[r]=[tidy(d.text),...Array(nC-1).fill('')];conf[r]=[d.confidence|0,...Array(nC-1).fill(100)];done+=nC;continue}
      for(let k=0;k<nC;k++){
        const pad=3,x0=V[k]+pad,x1=V[k+1]-pad,y0=H[r]+pad,y1=H[r+1]-pad;let txt='',cf=100;
        if(x1-x0>4&&y1-y0>4){let ink=0;for(let y=y0;y<y1;y+=2)for(let x=x0;x<x1;x+=2)ink+=b[y*w+x];
          if(ink>3){const d=await recog(wk,rc,7,{left:x0,top:y0,width:x1-x0,height:y1-y0});txt=d.text||'';cf=d.confidence|0;
            if(cf<55){const d2=await recog(wk,rc,8,{left:x0,top:y0,width:x1-x0,height:y1-y0});if((d2.confidence|0)>cf){txt=d2.text;cf=d2.confidence|0}}}}
        if(k>0&&x1-x0>4&&(txt.trim()||cf<100)){const isData=/^\s*\d{1,2}\s*(일|\(|$)/.test(rows[r][0]||'')||/^\d{1,2}[./]\d{1,2}/.test(rows[r][0]||'');
          if(!isData&&(!/[가-힣]{2}/.test(txt)||/^[\d\s+\-]+$/.test(txt.trim())||/^\s*\d+\s*[+\-]/.test(txt))){const ew=await engWorker();await ew.setParameters({tessedit_pageseg_mode:'7'});let de=(await ew.recognize(cropUp(rc,x0,y0,x1-x0,y1-y0,1.5))).data;if(!/[A-Za-z]/.test(de.text||'')){await ew.setParameters({tessedit_pageseg_mode:'8'});de=(await ew.recognize(cropUp(c,x0,y0,x1-x0,y1-y0,3))).data}const et=(de.text||'').trim().replace(/[^A-Za-z0-9+\- ]/g,'');
            if(/[A-Za-z]/.test(et)){const kt=txt.trim();const mix=/[가-힣]/.test(kt)?kt.replace(/^[\d\s]*[+\-]?/,m=>{const lead=et.match(/^[A-Za-z]{1,4}\s*[+\-]?/);return lead?lead[0].replace(/\s+/g,''):m}):et;txt=mix;cf=Math.max(cf,de.confidence|0)}}
          else if(isData&&!/[가-힣]/.test(txt)){const d3=await recog(wk,cropUp(rc,x0,y0,x1-x0,y1-y0,2),7);if(/[가-힣]{2}/.test(d3.text||'')){txt=d3.text;cf=d3.confidence|0}else cf=Math.min(cf,30)}}
        rows[r].push(tidy(txt,k===0));conf[r].push(cf);done++;if(done%4===0)say('표 읽는 중 '+done+'/'+tot+'칸',0.25+0.7*done/tot)}}
    // 표 위 제목(예: 2027년 1월) 함께 읽기
    if(!G.syn&&H[0]>20){const d=await recog(wk,rc,7,{left:V[0],top:Math.max(0,H[0]-Math.round((H[1]-H[0])*2.2)),width:V[V.length-1]-V[0],height:Math.min(H[0],Math.round((H[1]-H[0])*2.2))-2});const ttl=tidy(d.text);if(ttl){rows.unshift([ttl,...Array(nC-1).fill('')]);conf.unshift([d.confidence|0,...Array(nC-1).fill(100)])}}
  }else{
    mode='free';say('표 읽는 중',0.3);const d=await recog(wk,rc,6);let ws=wordsOf(d);
    if(ws.length<5){const d2=await recog(wk,rc,11);ws=wordsOf(d2)}
    const hs=ws.map(x=>x.y1-x.y0).sort((a,b)=>a-b),mh=hs[hs.length>>1]||20;
    ws.sort((a,b)=>(a.y0+a.y1)-(b.y0+b.y1));const lines=[];
    for(const x of ws){const cy=(x.y0+x.y1)/2;const l=lines.find(l=>Math.abs(l.cy-cy)<mh*0.6);if(l){l.w.push(x);l.cy=(l.cy*(l.w.length-1)+cy)/l.w.length}else lines.push({cy,w:[x]})}
    lines.sort((a,b)=>a.cy-b.cy);
    const cellsBy=lines.map(l=>{l.w.sort((a,b)=>a.x0-b.x0);const cs=[];for(const x of l.w){const p=cs[cs.length-1];if(p&&x.x0-p.x1<mh*0.9){p.t+=' '+x.t;p.x1=x.x1;p.c=Math.min(p.c,x.c)}else cs.push({t:x.t,x0:x.x0,x1:x.x1,c:x.c})}return cs});
    // 열 위치: 칸 가운데를 모아 묶기
    const cx=[];cellsBy.forEach(cs=>cs.forEach(q=>cx.push((q.x0+q.x1)/2)));cx.sort((a,b)=>a-b);
    const anchors=[];for(const v of cx){const a=anchors[anchors.length-1];if(a&&v-a.max<mh*2.2){a.max=v;a.s+=v;a.n++}else anchors.push({min:v,max:v,s:v,n:1})}
    const A=anchors.filter(a=>a.n>=Math.max(2,lines.length*0.25)).map(a=>a.s/a.n);
    for(const cs of cellsBy){const row=Array(A.length).fill(''),cr=Array(A.length).fill(100);
      for(const q of cs){const m=(q.x0+q.x1)/2;let k=0;for(let i=1;i<A.length;i++)if(Math.abs(A[i]-m)<Math.abs(A[k]-m))k=i;row[k]=row[k]?row[k]+' '+q.t:q.t;cr[k]=Math.min(cr[k],q.c|0)}
      if(A.length<2){rows.push([tidy(cs.map(q=>q.t).join(' '))]);conf.push([cs.length?Math.min(...cs.map(q=>q.c|0)):100]);continue}
      rows.push(row.map((t,i)=>tidy(t,i===0)));conf.push(cr)}
  }
  {const keep=rows.map(r=>r.some(Boolean));rows=rows.filter((_,i)=>keep[i]);conf=conf.filter((_,i)=>keep[i])}
  // 이름 맞추기
  const fixed=rows.map(r=>r.map(()=>null));
  if(mode==='dense')rows=rows.map((r,i)=>r.map((t,k)=>{if(k<D.first||!t)return t;let u=t.replace(/[(\[{]\s*(\d{1,2})\s*[-~]\s*(익일|익|밀|일)?\s*(\d{1,2})\s*[)\]}]?/g,(m,a,ik,b)=>'('+a.padStart(2,'0')+'~'+(ik||+b<=+a?'익':'')+b.padStart(2,'0')+')');u=u.replace(/(^|\s)[가-힣](?=\s|$)/g,(m,p1)=>/익/.test(m)?m:p1).replace(/\s+/g,' ').trim();return u}));
  if(mode==='dense'&&!D.personal){const CODEW=/^(병동|당직|반당직|저녁|연차|오전|휴가|정규|필기시험|익일|나이트|데이|브릿지|교육)$/;
    rows.forEach((r,i)=>r.forEach((t,k)=>{if(k<D.first||!t)return;const o=t;const n=t.replace(/[가-힣]{2,4}/g,m=>{if(CODEW.test(m))return m;const q=snapName(m,names,3);return q?q.name:m}).replace(/\s+/g,' ').trim();if(n!==o){rows[i][k]=n;if(n.replace(/\s/g,'')!==o.replace(/\s/g,''))fixed[i][k]=o}}))}
  else
  rows.forEach((r,i)=>r.forEach((t,k)=>{if(k===0||!t)return;const s=snapName(t,names);if(s&&s.d>0){fixed[i][k]=t;rows[i][k]=s.name}else if(s&&s.d===0&&t!==s.name)rows[i][k]=s.name}));
  say('다 읽었습니다',1);
  return{rows,conf,fixed,mode,personal:D?!!D.personal:false,dateRow:D?D.dateRow:-1,first:D?D.first:-1,angle:ang,img:c.toDataURL('image/jpeg',0.8)};
}

/* 공지 글 그대로 읽기 */
async function readText(file,opt={}){
  progCb=opt.onProgress;let c=await toCanvas(file);say('사진 바로 세우는 중',0.22);c=rotate(c,skewAngle(c));
  const rc=clean(c);const wk=await worker();say('공지 읽는 중',0.4);let d=null,best=-1;for(const[cv,psm]of[[rc,6],[rc,4],[c,3]]){const x=await recog(wk,cv,psm);const n=((x.text||'').match(/[가-힣0-9]/g)||[]).length*(x.confidence||1);if(n>best){best=n;d=x}say('공지 읽는 중',0.4+0.2*(psm===6?1:psm===4?2:3))}
  let text=(d.text||'').split('\n').map(l=>l.replace(/\s+/g,' ').replace(/(?<=[가-힣]) (?=[가-힣](?:[ ,.]|$))/g,'').trim()).filter(Boolean).join('\n');
  say('다 읽었습니다',1);return{text,conf:d.confidence|0};
}

/* 공지 글에서 「인턴 없는 날」 후보 찾기 */
function parseNotice(text,refYm){
  const out=[];const [ry,rm]=(refYm||'').split('-').map(Number);
  const pad=n=>String(n).padStart(2,'0');
  const yearFor=m=>{if(!ry)return new Date().getFullYear();if(rm>=11&&m<=2)return ry+1;if(rm<=2&&m>=11)return ry-1;return ry};
  const lines=String(text||'').split(/\n+/);
  const ctxIntern=/인턴/.test(text);
  lines.forEach((ln,i)=>{
    const L=ln+' '+(lines[i+1]||'');
    const re=/(?:(20\d\d)\s*[.년\-/]\s*)?(\d{1,2})\s*(?:월|[./])\s*(\d{1,2})\s*일?/g;let m;
    while((m=re.exec(ln))){
      const mo=+m[2],dd=+m[3];if(mo<1||mo>12||dd<1||dd>31)continue;const y=m[1]?+m[1]:yearFor(mo);const d0=y+'-'+pad(mo)+'-'+pad(dd);
      if(!/인턴/.test(L)&&!ctxIntern)continue;
      if(!/(없|공백|부재|수료|교육|워크숍|워크샵|오리엔|행사|휴무|불가|미배정|빠집|빠짐|연수|체육대회|송별|MT|엠티)/i.test(L))continue;
      const t=[...L.matchAll(/(\d{1,2})\s*[:시]\s*(\d{2})?/g)].map(x=>pad(+x[1])+':'+(x[2]||'00')).filter(x=>+x.slice(0,2)<=24);
      let kind='all',s='08:00',e='08:00',next=true;
      if(t.length>=2){s=t[0];e=t[1];next=e<=s||/익일|다음\s*날|翌/.test(L);kind='custom'}
      else if(/야간|밤|당직\s*시간/.test(L)){kind='night';s='17:30';e='08:00'}
      else if(/주간|낮|오전|오후|근무\s*시간/.test(L)&&!/종일|하루/.test(L)){kind='day';s='08:00';e='17:30';next=false}
      const dt=new Date(y,mo-1,dd+(next?1:0));const e0=dt.getFullYear()+'-'+pad(dt.getMonth()+1)+'-'+pad(dt.getDate());
      const why=(L.match(/[가-힣A-Za-z]*(?:수료식|교육|워크숍|워크샵|오리엔테이션|행사|체육대회|송별회|연수|MT)[가-힣]*/)||[''])[0]||'인턴 없음';
      const L3=L+' '+(lines[i+2]||'');const cover=(L3.match(/[^.\n]*(?:연락|직접|대신|담당)[^.\n]*/)||[''])[0].replace(/^[\s,·\-—]+/,'').trim();
      out.push({day:d0,s:d0+' '+s,e:e0+' '+e,kind,title:((/인턴/.test(L)&&!/^인턴/.test(why)&&why!=='인턴 없음'?'인턴 ':'')+why).replace(/(으로|로|이|가|은|는)$/,''),cover:cover.length<60?cover:'',src:ln.trim()});
    }});
  const seen=new Set();return out.filter(g=>{const k=g.s+g.e;if(seen.has(k))return false;seen.add(k);return true});
}

window.OCR={readTable,readText,parseNotice,snapName,ready:()=>!!W};
})();
