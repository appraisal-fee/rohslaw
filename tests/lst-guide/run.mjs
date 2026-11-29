// 연명의료 현장 길라잡이 자동 점검: node tests/lst-guide/run.mjs  (저장소 최상위에서 실행)
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import { createRequire } from "node:module";
const require=createRequire(import.meta.url); const { chromium }=require("playwright");
const ROOT=path.resolve(path.dirname(new URL(import.meta.url).pathname),"../.."); const SC=JSON.parse(fs.readFileSync(path.join(ROOT,"tests/lst-guide/scenarios.json"),"utf8"));
const TYPES={".html":"text/html; charset=utf-8",".js":"text/javascript; charset=utf-8",".json":"application/json",".webmanifest":"application/manifest+json",".png":"image/png",".svg":"image/svg+xml"};
const srv=http.createServer((q,r)=>{ let p=decodeURIComponent(q.url.split("?")[0]); if(p.endsWith("/")) p+="index.html"; const f=path.join(ROOT,p); if(!f.startsWith(ROOT)||!fs.existsSync(f)){ r.writeHead(404); return r.end(); } r.writeHead(200,{"content-type":TYPES[path.extname(f)]||"application/octet-stream"}); fs.createReadStream(f).pipe(r); }).listen(0);
const port=srv.address().port; let fail=0; const ok=(c,m)=>{ console.log((c?"  통과 ":"  실패 ")+m); if(!c) fail++; };
const b=await chromium.launch(); const p=await b.newPage({viewport:{width:390,height:844}}); const errs=[];
p.on("pageerror",e=>errs.push(e.message)); p.on("console",m=>{ if(m.type()==="error"&&!/fonts|net::|Failed to load resource/.test(m.text())) errs.push(m.text()); });
await p.route(/^https?:\/\/(?!localhost|127\.0\.0\.1)/,r=>r.abort());
await p.goto(`http://localhost:${port}/lst-guide/`); await p.waitForTimeout(1500);
console.log("결정 경로"); for(const s of SC.routes){ const got=await p.evaluate(f=>{ const c=blankCase(); Object.assign(c.fields,f,{family:{...c.fields.family,...(f.family||{})}}); return computeFlow(c.fields).route; },s.fields); ok(got===s.route,`${s.name}: ${got} (기대 ${s.route})`); }
console.log("가족 진행표 대상"); for(const s of SC.family){ const n=await p.evaluate(s=>famRows(s.route,{sp:0,ch:0,pa:0,gc:0,gp:0,sb:0,...s.family}).length,s); ok(n===s.n,`${s.name}: ${n}명 (기대 ${s.n})`); }
console.log("결과 화면 서식"); for(const [k,v] of Object.entries(SC.forms)){ const got=await p.evaluate(k=>simForms(k),k); ok(JSON.stringify(got)===JSON.stringify(v),`${k}: ${got.join(",")||"없음"} (기대 ${v.join(",")||"없음"})`); }
console.log("내용 파일"); const integ=await p.evaluate(()=>{ const E=[], RK=Object.keys(RESULTS);
  GUIDES.forEach((g,i)=>(g.routes||[]).forEach(r=>{ if(!RK.includes(r)) E.push(`GUIDES ${i} 경로 ${r}`); }));
  EDU.forEach((q,i)=>{ if(!(q.a>=0&&q.a<q.o.length)) E.push(`EDU ${i} 정답 범위`); });
  SIMS.forEach(s=>{ if(!RK.includes(s.a)||!s.opts.includes(s.a)) E.push(`SIMS ${s.id}`); const c=blankCase(); });
  if(CHANGELOG[0].v!==CONTENT_META.version) E.push("CHANGELOG 버전 불일치");
  Object.entries(FAMTALK).forEach(([k,v])=>{ if(v.slides.length!==FAMTALK.ko.slides.length) E.push(`FAMTALK ${k} 장 수`); });
  return E; }); ok(!integ.length,"내용 무결성"+(integ.length?": "+integ.join(" / "):""));
console.log("사례"); const simChk=await p.evaluate(()=>SIMS.map(s=>[s.id,s.a]));
ok(simChk.length>=8,`사례 ${simChk.length}개`);
console.log("화면 동작");
await p.click("#urgentBtn"); ok(await p.isVisible("#mdl"),"급히 나빠질 때 화면"); await p.keyboard.press("Escape");
await p.keyboard.press("Control+k"); await p.fill("#sq","DNR"); await p.waitForTimeout(300); ok(await p.isVisible(".sres.slang"),"현장 말 검색(DNR)"); await p.keyboard.press("Escape");
await p.evaluate(()=>showFamTalk("vi")); ok((await p.textContent("#ftSlide")).includes("Chúng ta"),"가족 설명 베트남어"); await p.keyboard.press("Escape");
await p.evaluate(()=>showPocket()); ok(await p.isVisible(".pc-front"),"주머니 카드 미리보기"); await p.keyboard.press("Escape");
ok(await p.evaluate(()=>/BEGIN:VCALENDAR[\s\S]*DTSTART:20261201T090000[\s\S]*END:VCALENDAR/.test(icsText("t","2026-12-01","09:00","d"))),"달력 파일 형식");
ok(await p.evaluate(()=>{ try{ orgValidate({name:"x",contacts:[{name:"a",tel:"02-1"}],rules:[{q:"q",a:"a",routes:["D","ZZ"]}]}); return orgValidate({rules:[{q:"q",a:"a",routes:["D","ZZ"]}]}).rules[0].routes.join()==="D"; }catch(e){ return false; } }),"기관 설정 검사");
ok(!errs.length,"자바스크립트 오류 없음"+(errs.length?": "+errs.join(" / "):""));
await b.close(); srv.close(); console.log(fail?`\n실패 ${fail}건`:"\n모두 통과"); process.exit(fail?1:0);
