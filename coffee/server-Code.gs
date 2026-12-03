/**
 * 원무팀 커피 주문 — 서버(구글 시트 + 앱스스크립트)
 * 화면: https://appraisal-fee.github.io/rohslaw/coffee/
 * 개발: 노상엽
 *
 * 시트 구성 (처음 실행 때 자동으로 만들어집니다)
 *  - 메뉴 : 분류·세부·메뉴명·가격·ICE가격·온도·신메뉴·사용(N이면 숨김)
 *  - 옵션 : 옵션명·추가금액·적용(음료/전체)
 *  - 설정 : 장소·추천메뉴·분류순서·가격표시(Y/N)
 *  - 직원 : 이름·장소·비밀번호·관리자(Y)
 *  - 회차 : 장소별 주문 회차 — 열기·마감 시각을 미리 예약할 수 있음.
 *           새 회차를 만들면 장소마다 '지금 회차 + 직전 회차'만 남고 나머지는 자동 삭제
 *  - 주문 : 주문 내역
 *  - 인기 : 지워진 회차의 메뉴별 잔 수 누적 (우리 팀 인기 순위용)
 *  - 즐겨찾기 : 직원별·가게별 즐겨찾는 메뉴(온도·옵션·수량 포함)
 *
 * 로그인 : 이름 + 비밀번호. '관리자' 칸이 Y인 직원은 설정·회차·취합을 모두 할 수 있음
 */

const SH = { MENU: '메뉴', OPT: '옵션', CFG: '설정', STAFF: '직원', SES: '회차', ORD: '주문', POP: '인기', FAV: '즐겨찾기' };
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
  if (action === 'boot' || action === 'start') setupOnce_();
  return ContentService.createTextOutput(api(action, payload)).setMimeType(ContentService.MimeType.JSON);
}

/* ───────── 시트 준비 ───────── */
const HEAD = {
  STAFF: ['이름','장소','비밀번호','관리자'],
  SES: ['회차ID','장소','가게','제목','열기','마감','수동','만든사람','만든시각'],
  MENU: ['분류','세부','메뉴명','가격','ICE가격','온도','신메뉴','사용'],
  ORD: ['회차ID','이름','메뉴명','온도','옵션','수량','단가','금액','요청사항','주문시각','기록','상태']
};
const PLACE_SEED = ['입원원무','응급원무','외래원무','법무'];
const STORE_SEED = [{ name: '메가커피', sheet: '메뉴' }];
// 가게 목록 — 가게마다 메뉴 시트가 따로 있음 (첫 가게: '메뉴', 그 밖: '메뉴_가게이름')
function stores_() {
  const v = json_(cfg_()['가게'], STORE_SEED);
  return (v && v.length ? v : STORE_SEED).map(x => typeof x === 'string' ? { name: x, sheet: '메뉴_' + x } : x);
}
function storeOf_(name) { const l = stores_(); return l.find(x => x.name === name) || l[0]; }

function setup() {
  const ss = book_();
  const make = (name, header, rows, textCols) => {
    let s = ss.getSheetByName(name);
    if (s) {
      const cur = s.getRange(1, 1, 1, header.length).getValues()[0];
      if (cur.join('|') === header.join('|')) return s;
      s.clear();                                   // 예전 형식이면 새 형식으로 바꿈
    } else s = ss.insertSheet(name);
    (textCols || []).forEach(c => s.getRange(c + ':' + c).setNumberFormat('@'));
    s.getRange(1, 1, 1, header.length).setValues([header]).setFontWeight('bold').setBackground('#FFE45C');
    if (rows && rows.length) s.getRange(2, 1, rows.length, header.length).setValues(rows);
    s.setFrozenRows(1);
    return s;
  };
  make(SH.MENU, HEAD.MENU,
    MENU_SEED.map(r => [r[0], r[1], r[2], r[3], '', ({I:'ICE',H:'HOT',IH:'ICE/HOT'})[r[4]] || '', r[5] ? 'Y' : '', 'Y']));
  make(SH.OPT, ['옵션명','추가금액','적용'], OPT_SEED);
  make(SH.CFG, ['항목','값'], [
    ['장소', JSON.stringify(PLACE_SEED)],
    ['추천메뉴', JSON.stringify(REC_SEED)],
    ['분류순서', JSON.stringify(CAT_ORDER_SEED)]
  ], ['B']);
  make(SH.STAFF, HEAD.STAFF, [], ['A','B','C','D']);
  make(SH.SES, HEAD.SES, [], ['A','B','C','D','E','F','G','H','I']);
  stores_().forEach(st => { if (!ss.getSheetByName(st.sheet)) make(st.sheet, HEAD.MENU, []); });
  make(SH.POP, ['메뉴명','누적수량'], []);
  make(SH.ORD, HEAD.ORD, [], ['A','J','K','L']);
  make(SH.FAV, ['이름','가게','항목'], [], ['A','B','C']);
  if (!cfg_()['장소']) setCfg_('장소', JSON.stringify(PLACE_SEED));
  if (!cfg_()['가게']) setCfg_('가게', JSON.stringify(STORE_SEED));
  dirty_();
}
// 시트 점검은 6시간에 한 번만 (속도)
function setupOnce_() {
  const c = CacheService.getScriptCache();
  if (c.get('setup_v5')) return;
  setup();
  c.put('setup_v5', '1', 21600);
}

/* ───────── 공통 ───────── */
function sh_(n) { return book_().getSheetByName(n); }
function now_() { return Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd HH:mm'); }
function fmt_(v) { return v instanceof Date ? Utilities.formatDate(v, TZ, 'yyyy-MM-dd HH:mm') : String(v); }
// 한 번의 요청 안에서는 같은 시트를 한 번만 읽음 (속도). 쓰고 나면 dirty_()로 비움
let MEMO = {};
// 여러 사람이 동시에 열어도 시트를 매번 읽지 않도록 1분 동안 공용 캐시에 둠 (쓰면 바로 비움)
const CACHED = () => [SH.CFG, SH.STAFF, SH.SES, SH.OPT, SH.FAV, SH.POP, SH.MENU].concat(storeSheets_());
function storeSheets_() { try { return json_(String((MEMO['r:' + SH.CFG] || []).filter(r => r['항목'] === '가게').map(r => r['값'])[0] || ''), []).map(x => typeof x === 'string' ? '메뉴_' + x : x.sheet); } catch (e) { return []; } }
function dirty_() {
  const names = CACHED();
  MEMO = {};
  try { CacheService.getScriptCache().removeAll(['boot'].concat(names.map(n => 'rows:' + n))); } catch (e) {}
}
function rows_(n) {
  if (Object.prototype.hasOwnProperty.call(MEMO, 'r:' + n)) return MEMO['r:' + n];
  return (MEMO['r:' + n] = readRows_(n));
}
function readRows_(n) {
  const cache = CacheService.getScriptCache(), key = 'rows:' + n, can = n !== SH.ORD;
  let v = null;
  if (can) { const hit = cache.get(key); if (hit) v = JSON.parse(hit); }
  if (!v) {
    v = sh_(n).getDataRange().getValues().map(r => r.map(c => c instanceof Date ? fmt_(c) : c));
    if (can) { try { const j = JSON.stringify(v); if (j.length < 95000) cache.put(key, j, 60); } catch (e) {} }
  }
  const h = v[0];
  return v.slice(1).map((r, i) => { const o = { _row: i + 2 }; h.forEach((k, j) => o[k] = r[j]); return o; });
}
function cfg_() { const o = {}; rows_(SH.CFG).forEach(r => o[r['항목']] = String(r['값'])); return o; }
function setCfg_(k, val) {
  const s = sh_(SH.CFG);
  const hit = rows_(SH.CFG).find(r => r['항목'] === k);
  if (hit) s.getRange(hit._row, 2).setNumberFormat('@').setValue(val);
  else s.getRange(s.getLastRow() + 1, 1, 1, 2).setNumberFormat('@').setValues([[k, val]]);
  dirty_();
}
function json_(s, d) { try { return JSON.parse(s); } catch (e) { return d; } }
function places_() { return json_(cfg_()['장소'], PLACE_SEED); }
function staffAll_() {
  return rows_(SH.STAFF).filter(r => String(r['이름']).trim()).map(r => ({
    name: String(r['이름']).trim(), place: String(r['장소']).trim(), pw: String(r['비밀번호']).trim(),
    admin: String(r['관리자']).toUpperCase() === 'Y'
  }));
}
function menu_(store) {
  const st = storeOf_(store);
  if (!sh_(st.sheet)) return [];
  return rows_(st.sheet).filter(r => r['메뉴명'] && String(r['사용']).toUpperCase() !== 'N').map(r => ({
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
// 회차 상태: 예약(열기 전) / 주문중 / 마감 — 시각으로 자동 판단
function status_(x, now) {
  if (x.manual === '마감') return '마감';
  if (x.openAt && now < x.openAt) return '예약';
  if (x.closeAt && now >= x.closeAt) return '마감';
  return '주문중';
}
function sessions_() {
  const now = now_();
  return rows_(SH.SES).filter(r => r['회차ID']).map(r => {
    const pl = String(r['장소']).split(',').map(t => t.trim()).filter(Boolean);
    const x = { id: fmt_(r['회차ID']), places: pl, place: pl.join(' + '), placeKey: pl.join(','), store: String(r['가게'] || stores_()[0].name), title: String(r['제목']),
      openAt: fmt_(r['열기']), closeAt: fmt_(r['마감']), manual: String(r['수동'] || ''),
      by: String(r['만든사람'] || ''), _row: r._row };
    x.status = status_(x, now);
    return x;
  }).sort((a, b) => a.openAt < b.openAt ? -1 : a.openAt > b.openAt ? 1 : 0);
}
function pub_(x) { if (!x) return null; const o = Object.assign({}, x); delete o._row; delete o.placeKey; return o; }
// 장소의 지금 회차: 주문중 중 가장 늦게 열린 것 → 없으면 다음 예약 → 없으면 가장 최근 마감
function currentFor_(place, list) {
  const ps = (list || sessions_()).filter(x => x.places.indexOf(place) >= 0);
  const open = ps.filter(x => x.status === '주문중');
  if (open.length) return open[open.length - 1];
  const next = ps.filter(x => x.status === '예약');
  if (next.length) return next[0];
  return ps.filter(x => x.status === '마감').pop() || null;
}
// 요청 저장소: 스크립트 속성(사람·회차마다 한 칸). 잠금 없이 동시에 저장해도 서로 겹치지 않음
function props_() { return PropertiesService.getScriptProperties(); }
function ordKey_(sid, name) { return 'o|' + sid + '|' + name; }
function ordersRaw_() {
  if (MEMO.ordP) return MEMO.ordP;
  const all = props_().getProperties(), out = [];
  Object.keys(all).forEach(k => {
    if (k.indexOf('o|') !== 0) return;
    const v = json_(all[k], null); if (!v) return;
    (v.items || []).forEach(it => out.push(Object.assign({ sid: v.sid, name: v.name, time: v.time }, it)));
  });
  out.sort((a, b) => a.time < b.time ? -1 : a.time > b.time ? 1 : 0);
  return (MEMO.ordP = out);
}
function orders_(sid) { return ordersRaw_().filter(o => !sid || o.sid === sid); }
// 관리자가 볼 때 [주문] 시트를 지금 요청 내용으로 다시 써 둠 (기록·확인용)
function mirror_() {
  const c = CacheService.getScriptCache();
  if (c.get('mirror')) return;
  c.put('mirror', '1', 30);
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(3000)) return;
  try {
    const s = sh_(SH.ORD), rows = ordersRaw_().map(o => [o.sid, o.name, o.menu, o.temp, o.opts, o.qty, o.unit, o.amount, o.memo, o.time, '', '']);
    if (s.getLastRow() > 1) s.getRange(2, 1, s.getLastRow() - 1, HEAD.ORD.length).clearContent();
    if (rows.length) s.getRange(2, 1, rows.length, HEAD.ORD.length).setNumberFormat('@').setValues(rows);
  } finally { lock.releaseLock(); }
}
function popular_() {
  const cnt = {};
  rows_(SH.POP).forEach(r => { if (r['메뉴명']) cnt[r['메뉴명']] = (cnt[r['메뉴명']] || 0) + (Number(r['누적수량']) || 0); });
  orders_().forEach(o => cnt[o.menu] = (cnt[o.menu] || 0) + o.qty);
  return Object.keys(cnt).map(k => ({ name: k, count: cnt[k] })).sort((a, b) => b.count - a.count).slice(0, 10);
}
// 줄 지우기: 이어진 줄은 한 번에 지움 (다른 사람이 동시에 덧붙여도 안전)
function deleteRows_(sheetName, rowsArr) {
  if (!rowsArr.length) return;
  const s = sh_(sheetName);
  const rs = rowsArr.slice().sort((a, b) => b - a);
  let i = 0;
  while (i < rs.length) {
    let end = rs[i], start = end;
    while (i + 1 < rs.length && rs[i + 1] === start - 1) { i++; start = rs[i]; }
    s.deleteRows(start, end - start + 1);
    i++;
  }
  dirty_();
}
function withLock_(fn) {
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try { return fn(); } finally { lock.releaseLock(); }
}
function favs_(name) {
  const out = {};
  if (!sh_(SH.FAV)) return out;
  rows_(SH.FAV).filter(r => String(r['이름']) === name).forEach(r => { out[String(r['가게'])] = json_(String(r['항목']), []); });
  return out;
}
function strip_(o) { const c = Object.assign({}, o); delete c._row; return c; }

/* ── 로그인 ── */
function user_(p) {
  const name = String(p.name || '').trim(), pw = String(p.pw || '').trim();
  const u = staffAll_().find(x => x.name === name);
  if (!u || !pw || u.pw !== pw) throw new Error('이름 또는 비밀번호가 맞지 않습니다.');
  return u;
}
function admin_(p) {
  const u = user_(p);
  if (!u.admin) throw new Error('관리자만 할 수 있습니다.');
  return u;
}

// 장소마다 '지금 회차 + 직전 회차'만 남기고 정리 (예약 회차는 남김). 지우는 주문의 잔 수는 인기 시트에 누적
function prune_() {
  const list = sessions_();
  const drop = [];
  const byPlace = {};
  list.filter(x => x.status !== '예약').forEach(x => (byPlace[x.placeKey] = byPlace[x.placeKey] || []).push(x));
  Object.keys(byPlace).forEach(k => { const a = byPlace[k]; if (a.length > 2) drop.push.apply(drop, a.slice(0, a.length - 2)); });
  if (!drop.length) return;
  const ids = drop.map(x => x.id);
  const gone = orders_().filter(o => ids.indexOf(o.sid) >= 0);
  if (gone.length) {
    const ps = sh_(SH.POP), cur = rows_(SH.POP), add = {};
    gone.forEach(o => add[o.menu] = (add[o.menu] || 0) + o.qty);
    Object.keys(add).forEach(m => {
      const hit = cur.find(r => r['메뉴명'] === m);
      if (hit) ps.getRange(hit._row, 2).setValue((Number(hit['누적수량']) || 0) + add[m]);
      else ps.appendRow([m, add[m]]);
    });
    dirty_();
  }
  const pr = props_(), keys = Object.keys(pr.getProperties());
  keys.forEach(k => { if (ids.some(id => k.indexOf('o|' + id + '|') === 0)) pr.deleteProperty(k); });
  MEMO.ordP = null;
  deleteRows_(SH.SES, drop.map(x => x._row));
}
// 요청 지우기 (ids 가 null 이면 전부). [주문] 시트 기록도 바로 다시 씀
function clearOrders_(ids) {
  const pr = props_();
  Object.keys(pr.getProperties()).forEach(k => {
    if (k.indexOf('o|') !== 0) return;
    if (!ids || ids.some(id => k.indexOf('o|' + id + '|') === 0)) pr.deleteProperty(k);
  });
  MEMO.ordP = null;
  CacheService.getScriptCache().remove('mirror');
}
function setSes_(x, fields) {
  const s = sh_(SH.SES);
  const col = { title: 4, openAt: 5, closeAt: 6, manual: 7 };
  Object.keys(fields).forEach(k => s.getRange(x._row, col[k]).setNumberFormat('@').setValue(fields[k]));
  dirty_();
}
function normTime_(v) {
  v = String(v || '').trim();
  if (!v) return '';
  const m = v.match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})$/);
  if (!m) throw new Error('시각 형식이 맞지 않습니다: ' + v);
  return v.replace('T', ' ');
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
    const cache = CacheService.getScriptCache();
    const hit = cache.get('boot');
    if (hit) return JSON.parse(hit);
    const out = API.bootFresh();
    try { cache.put('boot', JSON.stringify(out), 120); } catch (e) {}
    return out;
  },
  bootFresh() {
    const c = cfg_();
    return {
      stores: stores_().map(st => ({ name: st.name, menu: menu_(st.name) })),
      options: opts_(), places: places_(),
      catOrder: json_(c['분류순서'], CAT_ORDER_SEED), recommended: json_(c['추천메뉴'], []),
      popular: popular_(), now: now_(), showPrice: c['가격표시'] !== 'N'
    };
  },

  // 처음 열 때 한 번에: 기본 정보 + (자동 로그인이면) 내 주문 정보
  start(p) {
    const out = { boot: API.boot() };
    if (p.name && p.pw) { try { out.me = API.me(p); } catch (e) { out.meError = e.message; } }
    return out;
  },

  // 로그인 + 주문 화면 정보. sid를 주면 그 회차, 없으면 내 장소의 지금 회차
  me(p) {
    const u = user_(p);
    const list = sessions_();
    let ses = p.sid ? list.find(x => x.id === p.sid) : null;
    if (!ses) ses = currentFor_(u.place, list);
    const all = orders_();
    const mine = ses ? all.filter(o => o.sid === ses.id && o.name === u.name) : [];
    const past = all.filter(o => o.name === u.name && (!ses || o.sid !== ses.id));
    let last = null;
    if (past.length) {
      const sid = past[past.length - 1].sid;
      const ps = list.find(x => x.id === sid);
      last = { title: ps ? ps.title : '', items: past.filter(o => o.sid === sid).map(strip_) };
    }
    const live = list.filter(x => x.status !== '마감').map(pub_);
    return { user: { name: u.name, place: u.place, admin: u.admin }, session: pub_(ses), live: live,
      mine: mine.map(strip_), last: last, fav: favs_(u.name), now: now_(),
      resetAt: Number(props_().getProperty('resetAt') || 0), nowMs: Date.now() };
  },

  // 요청 저장: 전체 잠금 없이 확인 → 짧게 잠그고 덧붙이기 (30명 이상 동시에 눌러도 빠름)
  submit(p) {
    const u = user_(p);
    const ses = sessions_().find(x => x.id === p.sid);
    if (!ses || ses.status !== '주문중') throw new Error(ses && ses.status === '예약' ? '아직 요청 시간이 아닙니다. (' + ses.openAt.slice(11) + '부터)' : '요청이 마감되었습니다.');
    const items = p.items || [];
    if (!items.length) throw new Error('담은 메뉴가 없습니다.');
    if (items.length > 10) throw new Error('한 사람이 담을 수 있는 메뉴는 10개까지입니다.');
    const menu = menu_(ses.store), opts = opts_(), t = now_();
    const rows = items.map(it => {
      const m = menu.find(x => x.name === it.menu);
      if (!m) throw new Error(ses.store + ' 메뉴에 없는 메뉴입니다: ' + it.menu);
      let temp = '';
      if (m.temp === 'ICE/HOT') temp = it.temp === 'HOT' ? 'HOT' : 'ICE';
      else if (m.temp === 'ICE' || m.temp === 'HOT') temp = m.temp;
      const chosen = (it.opts || []).filter(n => opts.some(o => o.name === n));
      let unit = (temp === 'ICE' && m.icePrice != null) ? m.icePrice : m.price;
      chosen.forEach(n => unit += opts.find(o => o.name === n).price);
      const qty = Math.max(1, Math.min(20, Number(it.qty) || 1));
      const memo = String(it.memo || '').trim().slice(0, 60);
      return { menu: m.name, temp: temp, opts: chosen.join(', '), qty: qty, unit: unit, amount: unit * qty, memo: memo };
    });
    props_().setProperty(ordKey_(ses.id, u.name), JSON.stringify({ sid: ses.id, name: u.name, time: t, items: rows }));
    MEMO.ordP = null;
    return { session: pub_(ses), mine: rows.map(r => Object.assign({ sid: ses.id, name: u.name, time: t }, r)) };
  },

  cancel(p) {
    const u = user_(p);
    const ses = sessions_().find(x => x.id === p.sid);
    if (!ses || ses.status !== '주문중') throw new Error('마감된 요청은 취소할 수 없습니다.');
    props_().deleteProperty(ordKey_(ses.id, u.name));
    MEMO.ordP = null;
    return { session: pub_(ses), mine: [] };
  },

  // 즐겨찾기 저장 (가게별, 최대 12개)
  saveFav(p) {
    const u = user_(p);
    const store = storeOf_(p.store).name;
    const items = (p.items || []).slice(0, 12).map(it => ({
      menu: String(it.menu || '').slice(0, 60), temp: String(it.temp || ''), opts: (it.opts || []).map(String).slice(0, 8),
      qty: Math.max(1, Math.min(20, Number(it.qty) || 1)), memo: String(it.memo || '').slice(0, 60)
    })).filter(it => it.menu);
    return withLock_(() => {
      setupOnce_();
      const s = sh_(SH.FAV);
      const hit = rows_(SH.FAV).find(r => String(r['이름']) === u.name && String(r['가게']) === store);
      const val = JSON.stringify(items);
      if (hit) s.getRange(hit._row, 3).setNumberFormat('@').setValue(val);
      else s.getRange(s.getLastRow() + 1, 1, 1, 3).setNumberFormat('@').setValues([[u.name, store, val]]);
      dirty_();
      return favs_(u.name);
    });
  },

  // 본인 비밀번호 바꾸기
  changePw(p) {
    const u = user_(p);
    const n = String(p.newPw || '').trim();
    if (n.length < 4) throw new Error('새 비밀번호는 4자 이상으로 정해 주세요.');
    if (n === u.pw) throw new Error('지금 비밀번호와 같습니다.');
    return withLock_(() => {
      const r = rows_(SH.STAFF).find(x => String(x['이름']).trim() === u.name);
      sh_(SH.STAFF).getRange(r._row, 3).setNumberFormat('@').setValue(n);
      dirty_();
      return true;
    });
  },

  /* ── 관리자 ── */
  adminData(p) {
    admin_(p);
    try { mirror_(); } catch (e) {}
    const list = sessions_();
    let sel = (p.sids && p.sids.length) ? list.filter(x => p.sids.indexOf(x.id) >= 0) : [];
    let ses = sel[0] || (p.sid ? list.find(x => x.id === p.sid) : null);
    if (!ses) ses = list.filter(x => x.status === '주문중').pop() || list.filter(x => x.status === '마감').pop() || list[list.length - 1] || null;
    if (!sel.length && ses) sel = [ses];
    const ids = sel.map(x => x.id);
    return {
      sessions: list.slice().reverse().map(pub_), session: pub_(ses), selected: sel.map(pub_),
      orders: ids.length ? orders_().filter(o => ids.indexOf(o.sid) >= 0).map(strip_) : [],
      staff: staffAll_().map(x => ({ name: x.name, place: x.place })), places: places_(),
      stores: stores_().map(x => x.name), now: now_()
    };
  },

  createSession(p) {
    const u = admin_(p);
    return withLock_(() => {
      const all = places_();
      const pls = (Array.isArray(p.places) ? p.places : [p.place]).map(x => String(x || '').trim()).filter(x => all.indexOf(x) >= 0);
      if (!pls.length) throw new Error('장소(Unit)를 하나 이상 골라 주세요.');
      const place = pls.join(',');
      const now = now_();
      const openAt = normTime_(p.openAt) || now;
      const closeAt = normTime_(p.closeAt);
      if (closeAt && closeAt <= openAt) throw new Error('마감 시각은 여는 시각보다 뒤여야 합니다.');
      if (closeAt && closeAt <= now) throw new Error('마감 시각이 이미 지났습니다.');
      const store = storeOf_(p.store).name;
      const title = String(p.title || '').trim() || pls.join('·') + ' 커피';
      const id = Utilities.formatDate(new Date(), TZ, 'yyyyMMdd-HHmmss') + '-' + Math.floor(Math.random() * 900 + 100);
      const s = sh_(SH.SES);
      s.getRange(s.getLastRow() + 1, 1, 1, HEAD.SES.length).setNumberFormat('@')
        .setValues([[id, place, store, title, openAt, closeAt, '', u.name, now]]);
      dirty_();
      prune_();
      return API.adminData({ name: p.name, pw: p.pw, sid: id });
    });
  },

  // 지금 열기(예약 회차를 바로 열거나, 마감된 회차를 다시 열기)
  openNow(p) {
    admin_(p);
    return withLock_(() => {
      const x = sessions_().find(s => s.id === p.sid);
      if (!x) throw new Error('회차를 찾을 수 없습니다.');
      const now = now_();
      const f = { manual: '' };
      if (x.status === '예약') f.openAt = now;
      if (x.closeAt && x.closeAt <= now) f.closeAt = '';
      setSes_(x, f);
      return API.adminData({ name: p.name, pw: p.pw, sid: x.id });
    });
  },

  closeNow(p) {
    admin_(p);
    return withLock_(() => {
      const x = sessions_().find(s => s.id === p.sid);
      if (!x) throw new Error('회차를 찾을 수 없습니다.');
      setSes_(x, { manual: '마감', closeAt: x.closeAt && x.closeAt <= now_() ? x.closeAt : now_() });
      return API.adminData({ name: p.name, pw: p.pw, sid: x.id });
    });
  },

  // 예약 시각·제목 고치기
  updateSession(p) {
    admin_(p);
    return withLock_(() => {
      const x = sessions_().find(s => s.id === p.sid);
      if (!x) throw new Error('회차를 찾을 수 없습니다.');
      const openAt = normTime_(p.openAt) || x.openAt, closeAt = normTime_(p.closeAt);
      if (closeAt && closeAt <= openAt) throw new Error('마감 시각은 여는 시각보다 뒤여야 합니다.');
      setSes_(x, { title: String(p.title || x.title).trim(), openAt: openAt, closeAt: closeAt });
      return API.adminData({ name: p.name, pw: p.pw, sid: x.id });
    });
  },

  deleteSession(p) {
    admin_(p);
    return withLock_(() => {
      const x = sessions_().find(s => s.id === p.sid);
      if (!x) throw new Error('회차를 찾을 수 없습니다.');
      if (orders_(x.id).length && !p.force) throw new Error('요청이 들어온 회차는 지울 수 없습니다. 마감해 주세요.');
      clearOrders_([x.id]);
      deleteRows_(SH.SES, [x._row]);
      return API.adminData({ name: p.name, pw: p.pw });
    });
  },

  // 회차는 그대로 두고 들어온 요청만 모두 비움
  clearSession(p) {
    admin_(p);
    const x = sessions_().find(s => s.id === p.sid);
    if (!x) throw new Error('회차를 찾을 수 없습니다.');
    clearOrders_([x.id]);
    return API.adminData({ name: p.name, pw: p.pw, sid: p.sid });
  },

  // 모든 회차와 요청을 지우고 처음 상태로 (메뉴·직원·설정·인기·즐겨찾기는 그대로)
  resetAll(p) {
    admin_(p);
    return withLock_(() => {
      const list = sessions_();
      clearOrders_(null);
      props_().setProperty('resetAt', String(Date.now()));   // 이보다 먼저 담긴 직원 장바구니는 앱에서 비움
      if (list.length) deleteRows_(SH.SES, list.map(x => x._row));
      return API.adminData({ name: p.name, pw: p.pw });
    });
  },

  getStaff(p) { admin_(p); return staffAll_(); },

  // 직원 명단 저장. 아직 관리자가 한 명도 없을 때(처음 설치)만 로그인 없이 저장할 수 있음
  saveStaff(p) {
    const cur = staffAll_();
    if (cur.some(x => x.admin)) admin_(p);
    const seen = {};
    const list = (p.list || []).map(x => ({
      name: String(x.name || '').trim(), place: String(x.place || '').trim(),
      pw: String(x.pw || '').trim(), admin: !!x.admin
    })).filter(x => x.name && !seen[x.name] && (seen[x.name] = 1));
    if (!list.some(x => x.admin)) throw new Error('관리자를 한 명 이상 지정해 주세요.');
    const bad = list.find(x => !x.pw);
    if (bad) throw new Error(bad.name + ' 님의 비밀번호가 비어 있습니다.');
    const s = sh_(SH.STAFF);
    if (s.getLastRow() > 1) s.getRange(2, 1, s.getLastRow() - 1, 4).clearContent();
    s.getRange(2, 1, list.length, 4).setNumberFormat('@')
      .setValues(list.map(x => [x.name, x.place, x.pw, x.admin ? 'Y' : '']));
    dirty_();
    return list.length;
  },

  savePlaces(p) {
    admin_(p);
    const seen = {};
    const list = (p.list || []).map(x => String(x).trim()).filter(x => x && !seen[x] && (seen[x] = 1));
    if (!list.length) throw new Error('장소를 한 곳 이상 넣어 주세요.');
    setCfg_('장소', JSON.stringify(list));
    return list;
  },
  // 가게 목록 저장. 새 가게는 '메뉴_가게이름' 시트를 만들어 둠 (메뉴는 그 시트에 적음)
  saveStores(p) {
    admin_(p);
    const cur = stores_(), seen = {};
    const list = (p.list || []).map(x => String(x).trim()).filter(x => x && !seen[x] && (seen[x] = 1));
    if (!list.length) throw new Error('가게를 한 곳 이상 넣어 주세요.');
    const out = list.map(n => cur.find(x => x.name === n) || { name: n, sheet: '메뉴_' + n });
    setCfg_('가게', JSON.stringify(out));
    setup();
    return out.map(x => x.name);
  },
  // 가게 메뉴 한꺼번에 넣기 (관리자). rows: [분류, 세부, 메뉴명, 가격, ICE가격, 온도, 신메뉴, 사용]
  importMenu(p) {
    admin_(p);
    const st = storeOf_(p.store);
    if (st.name !== p.store) throw new Error('가게를 찾을 수 없습니다: ' + p.store);
    const rows = (p.rows || []).filter(r => r && r[2]).map(r => HEAD.MENU.map((_, i) => r[i] == null ? '' : r[i]));
    if (!rows.length) throw new Error('넣을 메뉴가 없습니다.');
    setup();
    const s = sh_(st.sheet);
    if (s.getLastRow() > 1) s.getRange(2, 1, s.getLastRow() - 1, HEAD.MENU.length).clearContent();
    s.getRange(2, 1, rows.length, HEAD.MENU.length).setValues(rows);
    dirty_();
    return rows.length;
  },
  saveShowPrice(p) { admin_(p); setCfg_('가격표시', p.show ? 'Y' : 'N'); return !!p.show; },
  saveRecommended(p) { admin_(p); setCfg_('추천메뉴', JSON.stringify(p.list || [])); return true; },
  saveCatOrder(p) { admin_(p); setCfg_('분류순서', JSON.stringify(p.list || [])); return true; }
};
