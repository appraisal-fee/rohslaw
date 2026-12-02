/**
 * 업무팀 커피 주문 — 서버(구글 시트 + 앱스스크립트)
 * 화면: https://appraisal-fee.github.io/rohslaw/coffee/
 * 개발: 노상엽
 *
 * 시트 구성 (처음 실행 때 자동으로 만들어집니다)
 *  - 메뉴 : 분류·세부·메뉴명·가격·ICE가격·온도·신메뉴·사용(N이면 숨김)
 *  - 옵션 : 옵션명·추가금액·적용(음료/전체)
 *  - 설정 : 관리자PIN·추천메뉴·분류순서
 *  - 직원 : 이름
 *  - 회차 : 주문 회차(열기·마감) — 새 주문을 열면 '지금 회차 + 직전 회차'만 남고 나머지는 자동 삭제
 *  - 주문 : 주문 내역 (위와 같이 두 회차분만 보관)
 *  - 인기 : 지워진 회차의 메뉴별 잔 수 누적 (우리 팀 인기 순위용)
 *
 * 권한
 *  - 관리자 : 관리자 비밀번호 — 전체 (설정 포함)
 *  - 취합 담당 직원 : 이름 + 취합 비밀번호 — 취합 보기, 주문 열기·마감
 */

const SH = { MENU: '메뉴', OPT: '옵션', CFG: '설정', STAFF: '직원', SES: '회차', ORD: '주문', POP: '인기' };
const TZ = 'Asia/Seoul';
// 주문을 저장할 구글 시트 ID (시트 주소의 /d/ 와 /edit 사이). 비워 두면 이 스크립트가 붙어 있는 시트를 씁니다.
const SHEET_ID = '';
function book_() { return SHEET_ID ? SpreadsheetApp.openById(SHEET_ID) : SpreadsheetApp.getActiveSpreadsheet(); }

// SEED-START
// [분류, 세부, 메뉴명, 가격, 온도(I=ICE만, H=HOT만, IH=둘 다, ''=해당 없음), 신메뉴]
const MENU_SEED = [
  ['커피','에스프레소','아메리카노',1700,'IH',0],
  ['커피','에스프레소','메가리카노',3300,'I',0],
  ['커피','에스프레소','(ICE)왕메가헛개리카노',3400,'I',0],
  ['커피','에스프레소','헛개리카노',2400,'IH',0],
  ['커피','에스프레소','(ICE)왕할메가커피',3400,'I',0],
  ['커피','에스프레소','(ICE)할메가커피',2300,'I',0],
  ['커피','에스프레소','(ICE)할메가미숫커피',3100,'I',0],
  ['커피','에스프레소','꿀아메리카노',2700,'IH',0],
  ['커피','에스프레소','바닐라 아메리카노',2700,'IH',0],
  ['커피','에스프레소','헤이즐넛 아메리카노',2700,'IH',0],
  ['커피','라떼','카페라떼',2900,'IH',0],
  ['커피','라떼','카푸치노',2900,'IH',0],
  ['커피','라떼','바닐라라떼',3400,'IH',0],
  ['커피','라떼','헤이즐넛라떼',3400,'IH',0],
  ['커피','라떼','카라멜마끼아또',3700,'IH',0],
  ['커피','라떼','카페모카',3900,'IH',0],
  ['커피','라떼','연유라떼',3900,'IH',0],
  ['커피','라떼','하우스밀크 라떼',3500,'I',1],
  ['커피','라떼','아몬드크림 하우스밀크 라떼',4000,'I',1],
  ['커피','라떼','(ICE)왕메가카페라떼',4400,'I',0],
  ['커피','라떼','(ICE)라이트 바닐라 아몬드라떼',3900,'I',0],
  ['커피','라떼','초코젤라또 말차라떼',4400,'I',0],
  ['커피','라떼','큐브라떼',4200,'I',0],
  ['커피','콜드브루','콜드브루 오리지널',3500,'IH',0],
  ['커피','콜드브루','콜드브루 라떼',4000,'IH',0],
  ['디카페인','에스프레소','디카페인 아메리카노',2500,'IH',0],
  ['디카페인','에스프레소','디카페인 메가리카노',4500,'I',0],
  ['디카페인','에스프레소','디카페인 헛개리카노',3400,'IH',0],
  ['디카페인','에스프레소','(ICE)디카페인 왕메가헛개리카노',4900,'I',0],
  ['디카페인','에스프레소','디카페인 꿀아메리카노',3700,'IH',0],
  ['디카페인','에스프레소','디카페인 바닐라 아메리카노',3700,'IH',0],
  ['디카페인','에스프레소','디카페인 헤이즐넛 아메리카노',3700,'IH',0],
  ['디카페인','라떼','디카페인 카페라떼',3900,'IH',0],
  ['디카페인','라떼','디카페인 카푸치노',3900,'IH',0],
  ['디카페인','라떼','디카페인 바닐라라떼',4400,'IH',0],
  ['디카페인','라떼','디카페인 헤이즐넛라떼',4400,'IH',0],
  ['디카페인','라떼','디카페인 카라멜마끼아또',4700,'IH',0],
  ['디카페인','라떼','디카페인 연유라떼',4900,'IH',0],
  ['디카페인','라떼','디카페인 카페모카',4900,'IH',0],
  ['디카페인','라떼','(ICE)디카페인 왕메가카페라떼',5900,'I',0],
  ['디카페인','라떼','(ICE)디카페인 라이트 바닐라 아몬드라떼',4900,'I',0],
  ['디카페인','콜드브루','콜드브루 디카페인',3500,'IH',0],
  ['디카페인','콜드브루','콜드브루 디카페인 라떼',4000,'IH',0],
  ['음료','에이드','제로 부스트 에이드',3000,'I',0],
  ['음료','에이드','메가에이드',3900,'I',0],
  ['음료','에이드','레몬에이드',3500,'I',0],
  ['음료','에이드','블루레몬에이드',3500,'I',0],
  ['음료','에이드','자몽에이드',3500,'I',0],
  ['음료','에이드','청포도에이드',3500,'I',0],
  ['음료','에이드','라임모히또',3800,'I',0],
  ['음료','에이드','체리콜라',3300,'I',0],
  ['음료','프라페','딸기라떼 밀크프라페',4000,'I',1],
  ['음료','프라페','딥 초코 체리 프라페',4400,'I',1],
  ['음료','프라페','밀크쉐이크',2900,'I',0],
  ['음료','프라페','플레인퐁크러쉬',3900,'I',0],
  ['음료','프라페','초코허니퐁크러쉬',3900,'I',0],
  ['음료','프라페','딸기퐁크러쉬',3900,'I',0],
  ['음료','프라페','바나나퐁크러쉬',3900,'I',0],
  ['음료','프라페','딸기쿠키프라페',3900,'I',0],
  ['음료','프라페','쿠키프라페',3900,'I',0],
  ['음료','프라페','리얼초코프라페',3900,'I',0],
  ['음료','프라페','커피프라페',3900,'I',0],
  ['음료','프라페','녹차프라페',3900,'I',0],
  ['음료','프라페','민트프라페',3900,'I',0],
  ['음료','스무디·주스','저당 꿀배 XO야쿠르트',3700,'I',1],
  ['음료','스무디·주스','골드키위주스',4000,'I',0],
  ['음료','스무디·주스','귤 톡톡 젤리 스무디',3900,'I',0],
  ['음료','스무디·주스','블루베리 요거트 스무디',3900,'I',0],
  ['음료','스무디·주스','코코넛커피 스무디',4800,'I',0],
  ['음료','스무디·주스','골드망고스무디',3900,'I',0],
  ['음료','스무디·주스','망고요거트스무디',3900,'I',0],
  ['음료','스무디·주스','딸기요거트스무디',3900,'I',0],
  ['음료','스무디·주스','플레인요거트스무디',3900,'I',0],
  ['음료','스무디·주스','딸기바나나주스',4000,'I',0],
  ['음료','스무디·주스','딸기주스',4000,'I',0],
  ['음료','논커피 라떼','딸기라떼',3700,'I',1],
  ['음료','논커피 라떼','쫀득 모찌 밀크티',3800,'I',1],
  ['음료','논커피 라떼','무카페인 오르조라떼',3300,'IH',1],
  ['음료','논커피 라떼','왕메가초코',4400,'I',0],
  ['음료','논커피 라떼','오레오초코라떼',3900,'I',0],
  ['음료','논커피 라떼','아이스초코',3500,'I',0],
  ['음료','논커피 라떼','핫초코',3500,'H',0],
  ['음료','논커피 라떼','곡물라떼',3300,'IH',0],
  ['음료','논커피 라떼','녹차라떼',3500,'IH',0],
  ['음료','논커피 라떼','토피넛라떼',3800,'IH',0],
  ['음료','논커피 라떼','고구마라떼',3500,'IH',0],
  ['음료','논커피 라떼','로얄밀크티라떼',3700,'IH',0],
  ['음료','논커피 라떼','흑당라떼(펄X)',3300,'I',0],
  ['음료','논커피 라떼','흑당밀크티라떼(펄X)',3500,'I',0],
  ['음료','논커피 라떼','흑당버블라떼',3700,'I',0],
  ['음료','논커피 라떼','흑당버블밀크티라떼',3800,'I',0],
  ['티','티플레저','MGC X 정관장 꿀홍삼차',3900,'IH',1],
  ['티','티플레저','매실 모과차',3500,'IH',1],
  ['티','티플레저','저당 골든애플 블랙티',3500,'I',1],
  ['티','티플레저','왕메가아이스티',3900,'I',0],
  ['티','티플레저','복숭아아이스티',3000,'I',0],
  ['티','티플레저','제로 복숭아 아이스티',3000,'I',0],
  ['티','티플레저','왕메가사과유자차',4400,'I',0],
  ['티','티플레저','사과유자차',3500,'IH',0],
  ['티','티플레저','허니자몽블랙티',3700,'IH',0],
  ['티','티플레저','상큼 리치티',3900,'IH',0],
  ['티','티플레저','유자생강차',3300,'H',0],
  ['티','티플레저','자몽차',3300,'IH',0],
  ['티','티플레저','레몬차',3300,'IH',0],
  ['티','티플레저','유자차',3300,'IH',0],
  ['티','클래식','캐모마일',2500,'IH',0],
  ['티','클래식','얼그레이',2500,'IH',0],
  ['티','클래식','페퍼민트',2500,'IH',0],
  ['티','클래식','녹차',2500,'IH',0],
  ['푸드','샌드위치','MEGA FRESH 샌드위치',5200,'',1],
  ['푸드','샌드위치','햄앤치즈샌드위치',2400,'',0],
  ['푸드','베이커리','호떡모찌 베이글',2500,'',1],
  ['푸드','베이커리','중식마녀 마라크림 새우토스트',4600,'',1],
  ['푸드','베이커리','버터가 쫀득해떡',1400,'',1],
  ['푸드','베이커리','버터가 쫀득해떡(6개입)',8000,'',1],
  ['푸드','베이커리','딥치즈 불고기 베이크',3900,'',0],
  ['푸드','베이커리','멕시칸 미트칠리 핫도그',3800,'',0],
  ['푸드','베이커리','와앙메리칸 뽀득 핫도그',3600,'',0],
  ['푸드','베이커리','치즈 품은 감자빵',3900,'',0],
  ['푸드','베이커리','감자빵',3500,'',0],
  ['푸드','베이커리','바질 치폴레 치킨 치아바타',4400,'',0],
  ['푸드','베이커리','핫 치킨&딥치즈 치아바타',4400,'',0],
  ['푸드','베이커리','버터버터 뜯어먹는 식빵',2900,'',0],
  ['푸드','베이커리','버터버터 소금빵',3200,'',0],
  ['푸드','베이커리','버터버터 소금빵(쥬에그잼)',3800,'',0],
  ['푸드','베이커리','크로크무슈',3800,'',0],
  ['푸드','베이커리','플레인크로플',2500,'',0],
  ['푸드','베이커리','초코젤라또크로플',3500,'',0],
  ['푸드','베이커리','허니브레드',4500,'',0],
  ['푸드','디저트','엠지씨네 컵어묵탕',3300,'',1],
  ['푸드','디저트','바삭허니 엠지씨네 컵치킨',4400,'',1],
  ['푸드','디저트','엠지씨네 마라 떡볶이',4400,'',1],
  ['푸드','디저트','메가MGC커피 자일리톨 커피 캔디',2500,'',1],
  ['푸드','디저트','요거젤라또 씨리얼 초코베리믹스',3900,'',0],
  ['푸드','디저트','요거젤라또 초코베리믹스',3900,'',0],
  ['푸드','디저트','메가베리 아사이볼',3900,'',0],
  ['푸드','디저트','엠지씨네 메가칩',1900,'',0],
  ['푸드','디저트','초코스모어쿠키',2900,'',0],
  ['푸드','디저트','메가초코 마카롱',2100,'',0],
  ['푸드','디저트','유니콘 프라페 마카롱',2100,'',0],
  ['푸드','디저트','딸기요거트 마카롱',2100,'',0],
  ['푸드','디저트','메가쿠키(초코칩)',2000,'',0],
  ['푸드','디저트','메가쿠키(마카다미아)',2000,'',0],
  ['푸드','케이크','치즈케익',3500,'',0],
  ['푸드','케이크','초코무스케익',3500,'',0],
  ['푸드','케이크','티라미수케익',3500,'',0],
  ['푸드','아이스크림','오리지널소프트',1500,'',0],
  ['푸드','아이스크림','아메가토오리지널',3500,'',0],
  ['푸드','아이스크림','아메가토초코',3500,'',0],
  ['푸드','아이스크림','아메가토카라멜',3500,'',0],
  ['푸드','아이스크림','메가트리플초코',3500,'',0],
  ['푸드','아이스크림','로투스비스코프',3500,'',0],
  ['푸드','와플','사과생크림와플',2500,'',0],
  ['푸드','와플','딸기생크림와플',2500,'',0],
  ['푸드','와플','블루베리사과생크림와플',3000,'',0],
  ['푸드','와플','초코칩생크림와플',3000,'',0],
  ['푸드','와플','초코생크림와플',3000,'',0],
  ['푸드','와플','초코아몬드생크림와플',3000,'',0],
  ['푸드','와플','오레오생크림와플',3000,'',0],
  ['푸드','와플','크림치즈생크림와플',3500,'',0],
  ['푸드','와플','통팥생크림와플',3500,'',0]
];
// [옵션명, 추가금액, 적용(음료/전체)] — 추가금액은 매장 기준으로 '옵션' 시트에서 고쳐 쓰세요.
const OPT_SEED = [
  ['샷 추가',0,'음료'],
  ['연하게',0,'음료'],
  ['바닐라시럽 추가',0,'음료'],
  ['헤이즐넛시럽 추가',0,'음료'],
  ['덜 달게',0,'음료'],
  ['얼음 적게',0,'음료'],
  ['얼음 많이',0,'음료'],
  ['휘핑 빼기',0,'음료']
];
const CAT_ORDER_SEED = ['커피','디카페인','음료','티','푸드'];
const REC_SEED = ['아메리카노','카페라떼','바닐라라떼','디카페인 아메리카노','메가리카노'];
// SEED-END

/* ───────── 웹앱 진입 ─────────
 * 화면은 https://appraisal-fee.github.io/rohslaw/coffee/ 에 있고,
 * 이 스크립트는 주문을 받아 시트에 저장하는 서버 역할만 합니다.
 */
function doGet() {
  setup();
  return ContentService.createTextOutput(JSON.stringify({ ok: true, data: '커피 주문 서버가 작동 중입니다.' }))
    .setMimeType(ContentService.MimeType.JSON);
}

function doPost(e) {
  let action = '', payload = {};
  try {
    const body = JSON.parse(e.postData.contents);
    action = body.action; payload = body.payload || {};
  } catch (err) {
    return ContentService.createTextOutput(JSON.stringify({ ok: false, error: '잘못된 요청입니다.' }))
      .setMimeType(ContentService.MimeType.JSON);
  }
  if (action === 'boot') setup();
  return ContentService.createTextOutput(api(action, payload)).setMimeType(ContentService.MimeType.JSON);
}

/* ───────── 시트 준비 ───────── */
function setup() {
  const ss = book_();
  const make = (name, header, rows, textCols) => {
    let s = ss.getSheetByName(name);
    if (s) return s;
    s = ss.insertSheet(name);
    (textCols || []).forEach(c => s.getRange(c + ':' + c).setNumberFormat('@'));
    s.getRange(1, 1, 1, header.length).setValues([header]).setFontWeight('bold').setBackground('#FFE45C');
    if (rows && rows.length) s.getRange(2, 1, rows.length, header.length).setValues(rows);
    s.setFrozenRows(1);
    return s;
  };
  make(SH.MENU, ['분류','세부','메뉴명','가격','ICE가격','온도','신메뉴','사용'],
    MENU_SEED.map(r => [r[0], r[1], r[2], r[3], '', ({I:'ICE',H:'HOT',IH:'ICE/HOT'})[r[4]] || '', r[5] ? 'Y' : '', 'Y']));
  make(SH.OPT, ['옵션명','추가금액','적용'], OPT_SEED);
  make(SH.CFG, ['항목','값'], [
    ['관리자PIN', '1234'],
    ['취합PIN', '0000'],
    ['취합담당', '[]'],
    ['추천메뉴', JSON.stringify(REC_SEED)],
    ['분류순서', JSON.stringify(CAT_ORDER_SEED)]
  ], ['B']);
  make(SH.STAFF, ['이름'], [], ['A']);
  make(SH.SES, ['회차ID','제목','상태','열린시각','마감시각'], [], ['A','D','E']);
  make(SH.POP, ['메뉴명','누적수량'], []);
  make(SH.ORD, ['회차ID','이름','메뉴명','온도','옵션','수량','단가','금액','요청사항','주문시각'], [], ['A','J']);
}

/* ───────── 공통 ───────── */
function sh_(n) { return book_().getSheetByName(n); }
function now_() { return Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd HH:mm'); }
function rows_(n) {
  const v = sh_(n).getDataRange().getValues();
  const h = v[0];
  return v.slice(1).map((r, i) => { const o = { _row: i + 2 }; h.forEach((k, j) => o[k] = r[j]); return o; });
}
function cfg_() { const o = {}; rows_(SH.CFG).forEach(r => o[r['항목']] = String(r['값'])); return o; }
function setCfg_(k, val) {
  const s = sh_(SH.CFG);
  const hit = rows_(SH.CFG).find(r => r['항목'] === k);
  if (hit) s.getRange(hit._row, 2).setNumberFormat('@').setValue(val);
  else { s.appendRow([k, val]); }
}
function fmt_(v) { return v instanceof Date ? Utilities.formatDate(v, TZ, 'yyyy-MM-dd HH:mm') : String(v); }
function json_(s, d) { try { return JSON.parse(s); } catch (e) { return d; } }
function staff_() { return rows_(SH.STAFF).map(r => String(r['이름']).trim()).filter(Boolean); }
function menu_() {
  return rows_(SH.MENU).filter(r => r['메뉴명'] && String(r['사용']).toUpperCase() !== 'N').map(r => ({
    cat: String(r['분류']), sub: String(r['세부']), name: String(r['메뉴명']).trim(),
    price: Number(r['가격']) || 0,
    icePrice: r['ICE가격'] === '' ? null : Number(r['ICE가격']),
    temp: String(r['온도'] || '').toUpperCase(),
    isNew: String(r['신메뉴']).toUpperCase() === 'Y'
  }));
}
function opts_() {
  return rows_(SH.OPT).filter(r => r['옵션명']).map(r => ({
    name: String(r['옵션명']).trim(), price: Number(r['추가금액']) || 0, scope: String(r['적용'] || '음료')
  }));
}
function sessions_() {
  return rows_(SH.SES).filter(r => r['회차ID']).map(r => ({
    id: fmt_(r['회차ID']), title: String(r['제목']), status: String(r['상태']),
    openedAt: fmt_(r['열린시각']), closedAt: fmt_(r['마감시각']), _row: r._row
  }));
}
function currentSession_() {
  const all = sessions_();
  const open = all.filter(s => s.status === '주문중').pop();
  return open || all.pop() || null;
}
function orders_(sid) {
  return rows_(SH.ORD).filter(r => !sid || String(r['회차ID']) === sid).map(r => ({
    sid: fmt_(r['회차ID']), name: String(r['이름']), menu: String(r['메뉴명']), temp: String(r['온도']),
    opts: String(r['옵션'] || ''), qty: Number(r['수량']) || 0, unit: Number(r['단가']) || 0,
    amount: Number(r['금액']) || 0, memo: String(r['요청사항'] || ''), time: fmt_(r['주문시각']), _row: r._row
  }));
}
function popular_() {
  const cnt = {};
  rows_(SH.POP).forEach(r => { if (r['메뉴명']) cnt[r['메뉴명']] = (cnt[r['메뉴명']] || 0) + (Number(r['누적수량']) || 0); });
  orders_().forEach(o => cnt[o.menu] = (cnt[o.menu] || 0) + o.qty);
  return Object.keys(cnt).map(k => ({ name: k, count: cnt[k] })).sort((a, b) => b.count - a.count).slice(0, 10);
}
function deleteRows_(rowsArr) {
  const s = sh_(SH.ORD);
  rowsArr.sort((a, b) => b - a).forEach(r => s.deleteRow(r));
}
function collectors_() { return json_(cfg_()['취합담당'], []); }
// level: 'admin' = 관리자만, 'collect' = 관리자 또는 취합 담당 직원
function auth_(p, level) {
  const c = cfg_(), pin = String(p.pin || '');
  if (pin && pin === String(c['관리자PIN'])) return 'admin';
  if (level === 'collect') {
    const name = String(p.name || '').trim();
    if (name && collectors_().indexOf(name) >= 0 && c['취합PIN'] && pin === String(c['취합PIN'])) return 'collect';
    throw new Error('비밀번호가 맞지 않거나 취합 담당 직원이 아닙니다.');
  }
  throw new Error('관리자 비밀번호가 맞지 않습니다.');
}
function checkPin_(p) { return auth_(p, 'admin'); }
// 지금 회차와 직전 회차만 남기고 정리 (지우는 주문의 잔 수는 인기 시트에 누적)
function prune_() {
  const list = sessions_();
  if (list.length <= 2) return;
  const keep = list.slice(-2).map(x => x.id);
  const drop = list.filter(x => keep.indexOf(x.id) < 0);
  const dropIds = drop.map(x => x.id);
  const gone = orders_().filter(o => dropIds.indexOf(o.sid) >= 0);
  if (gone.length) {
    const ps = sh_(SH.POP), cur = rows_(SH.POP), add = {};
    gone.forEach(o => add[o.menu] = (add[o.menu] || 0) + o.qty);
    Object.keys(add).forEach(m => {
      const hit = cur.find(r => r['메뉴명'] === m);
      if (hit) ps.getRange(hit._row, 2).setValue((Number(hit['누적수량']) || 0) + add[m]);
      else ps.appendRow([m, add[m]]);
    });
    deleteRows_(gone.map(o => o._row));
  }
  const ss = sh_(SH.SES);
  drop.map(x => x._row).sort((a, b) => b - a).forEach(r => ss.deleteRow(r));
}
function withLock_(fn) {
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try { return fn(); } finally { lock.releaseLock(); }
}

/* ───────── 화면에서 부르는 함수 ───────── */
function api(action, payload) {
  try {
    const fn = API[action];
    if (!fn) throw new Error('알 수 없는 요청입니다.');
    return JSON.stringify({ ok: true, data: fn(payload || {}) });
  } catch (e) {
    return JSON.stringify({ ok: false, error: e.message || String(e) });
  }
}

const API = {
  boot() {
    const c = cfg_();
    return {
      staff: staff_(), menu: menu_(), options: opts_(),
      catOrder: json_(c['분류순서'], CAT_ORDER_SEED), recommended: json_(c['추천메뉴'], []),
      session: currentSession_(), popular: popular_()
    };
  },

  me(p) {
    const name = String(p.name || '').trim();
    if (staff_().indexOf(name) < 0) throw new Error('직원 명단에 없는 이름입니다. 담당자에게 문의하세요.');
    const cur = currentSession_();
    const all = orders_();
    const mine = cur ? all.filter(o => o.sid === cur.id && o.name === name) : [];
    const past = all.filter(o => o.name === name && (!cur || o.sid !== cur.id));
    let last = null;
    if (past.length) {
      const sid = past[past.length - 1].sid;
      const ses = sessions_().find(s => s.id === sid);
      last = { title: ses ? ses.title : '', items: past.filter(o => o.sid === sid) };
    }
    return { session: cur, mine: mine, last: last, isCollector: collectors_().indexOf(name) >= 0 };
  },

  submit(p) {
    return withLock_(() => {
      const name = String(p.name || '').trim();
      if (staff_().indexOf(name) < 0) throw new Error('직원 명단에 없는 이름입니다.');
      const cur = currentSession_();
      if (!cur || cur.status !== '주문중') throw new Error('지금은 주문을 받지 않습니다.');
      const items = p.items || [];
      if (!items.length) throw new Error('담은 메뉴가 없습니다.');
      if (items.length > 10) throw new Error('한 사람이 담을 수 있는 메뉴는 10개까지입니다.');
      const menu = menu_(), opts = opts_(), t = now_();
      const rows = items.map(it => {
        const m = menu.find(x => x.name === it.menu);
        if (!m) throw new Error('메뉴를 찾을 수 없습니다: ' + it.menu);
        let temp = '';
        if (m.temp === 'ICE/HOT') temp = it.temp === 'HOT' ? 'HOT' : 'ICE';
        else if (m.temp === 'ICE' || m.temp === 'HOT') temp = m.temp;
        const chosen = (it.opts || []).filter(n => opts.some(o => o.name === n));
        let unit = (temp === 'ICE' && m.icePrice != null) ? m.icePrice : m.price;
        chosen.forEach(n => unit += opts.find(o => o.name === n).price);
        const qty = Math.max(1, Math.min(20, Number(it.qty) || 1));
        const memo = String(it.memo || '').trim().slice(0, 60);
        return [cur.id, name, m.name, temp, chosen.join(', '), qty, unit, unit * qty, memo, t];
      });
      deleteRows_(orders_(cur.id).filter(o => o.name === name).map(o => o._row));
      const s = sh_(SH.ORD);
      s.getRange(s.getLastRow() + 1, 1, rows.length, rows[0].length).setValues(rows);
      return API.me({ name: name });
    });
  },

  cancel(p) {
    return withLock_(() => {
      const name = String(p.name || '').trim();
      const cur = currentSession_();
      if (!cur || cur.status !== '주문중') throw new Error('마감된 주문은 취소할 수 없습니다.');
      deleteRows_(orders_(cur.id).filter(o => o.name === name).map(o => o._row));
      return API.me({ name: name });
    });
  },

  /* ── 담당자 ── */
  adminLogin(p) { return auth_(p, p.name ? 'collect' : 'admin'); },

  adminData(p) {
    const role = auth_(p, 'collect');
    const list = sessions_();
    const cur = currentSession_();
    const sid = p.sid || (cur ? cur.id : '');
    const ses = list.find(s => s.id === sid) || null;
    return { role: role, sessions: list.slice().reverse(), session: ses, orders: sid ? orders_(sid) : [], staff: staff_(),
      collectors: role === 'admin' ? collectors_() : [] };
  },

  openSession(p) {
    auth_(p, 'collect');
    return withLock_(() => {
      const s = sh_(SH.SES), t = now_();
      sessions_().filter(x => x.status === '주문중').forEach(x => s.getRange(x._row, 3, 1, 3).setValues([['마감', x.openedAt, t]]));
      const id = Utilities.formatDate(new Date(), TZ, 'yyyyMMdd-HHmmss');
      const title = String(p.title || '').trim() || Utilities.formatDate(new Date(), TZ, 'M/d') + ' 커피';
      s.getRange(s.getLastRow() + 1, 1, 1, 5).setNumberFormat('@').setValues([[id, title, '주문중', t, '']]);
      prune_();
      return API.adminData({ pin: p.pin, name: p.name, sid: id });
    });
  },

  closeSession(p) {
    auth_(p, 'collect');
    return withLock_(() => {
      const s = sh_(SH.SES), t = now_();
      sessions_().filter(x => x.status === '주문중').forEach(x => s.getRange(x._row, 3, 1, 3).setValues([['마감', x.openedAt, t]]));
      return API.adminData({ pin: p.pin, name: p.name, sid: p.sid });
    });
  },

  reopenSession(p) {
    auth_(p, 'collect');
    return withLock_(() => {
      const s = sh_(SH.SES), t = now_();
      sessions_().forEach(x => {
        if (x.status === '주문중') s.getRange(x._row, 3, 1, 3).setValues([['마감', x.openedAt, t]]);
      });
      const target = sessions_().find(x => x.id === p.sid);
      if (!target) throw new Error('회차를 찾을 수 없습니다.');
      s.getRange(target._row, 3, 1, 3).setValues([['주문중', target.openedAt, '']]);
      return API.adminData({ pin: p.pin, name: p.name, sid: p.sid });
    });
  },

  saveStaff(p) {
    checkPin_(p);
    const seen = {};
    const list = (p.list || []).map(x => String(x).trim()).filter(x => x && !seen[x] && (seen[x] = 1));
    const s = sh_(SH.STAFF);
    if (s.getLastRow() > 1) s.getRange(2, 1, s.getLastRow() - 1, 1).clearContent();
    if (list.length) s.getRange(2, 1, list.length, 1).setNumberFormat('@').setValues(list.map(x => [x]));
    return list;
  },

  saveRecommended(p) { checkPin_(p); setCfg_('추천메뉴', JSON.stringify(p.list || [])); return true; },
  saveCatOrder(p) { checkPin_(p); setCfg_('분류순서', JSON.stringify(p.list || [])); return true; },

  saveCollectors(p) {
    checkPin_(p);
    const staff = staff_();
    const list = (p.list || []).map(x => String(x).trim()).filter(x => staff.indexOf(x) >= 0);
    setCfg_('취합담당', JSON.stringify(list));
    return list;
  },

  changeCollectPin(p) {
    checkPin_(p);
    const n = String(p.newPin || '').trim();
    if (!/^\d{4,8}$/.test(n)) throw new Error('비밀번호는 숫자 4~8자리로 정해 주세요.');
    if (n === String(cfg_()['관리자PIN'])) throw new Error('관리자 비밀번호와 다르게 정해 주세요.');
    setCfg_('취합PIN', n);
    return true;
  },

  changePin(p) {
    checkPin_(p);
    const n = String(p.newPin || '').trim();
    if (!/^\d{4,8}$/.test(n)) throw new Error('비밀번호는 숫자 4~8자리로 정해 주세요.');
    setCfg_('관리자PIN', n);
    return true;
  }
};
