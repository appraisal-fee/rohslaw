/**
 * 신체보호대 앱 알림 서버 (구글 앱스스크립트)
 * 저장하는 것: 기기의 알림 주소와 알릴 시각뿐. 병상·환자·직원 정보는 받지도 저장하지도 않음.
 * 처음 한 번 setup 을 실행하면 열쇠를 만들고 1분마다 확인하는 예약을 켬.
 */
var P = PropertiesService.getScriptProperties();
var B = function (h) { return BigInt('0x' + h); };
var p_ = B('ffffffff00000001000000000000000000000000ffffffffffffffffffffffff');
var n_ = B('ffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551');
var G_ = [B('6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296'), B('4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5')];
var Z = BigInt(0), U = BigInt(1), D = BigInt(2), T = BigInt(3);
var MAX_DEVICES = 400;

function setup() {
  if (!P.getProperty('priv')) {
    var d = Z, i = 0;
    while (d <= Z || d >= n_) d = B(hex_(sha_(Utilities.getUuid() + Utilities.getUuid() + Utilities.getUuid() + Date.now() + (i++))));
    P.setProperty('priv', pad_(d));
  }
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'tick') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('tick').timeBased().everyMinutes(1).create();
  P.setProperty('pub', pub_());
}

function doGet(e) {
  var pub = P.getProperty('pub');
  return out_(e && e.parameter && e.parameter.a === 'key' && pub ? { ok: 1, key: pub } : { ok: 0 });
}

function doPost(e) {
  try {
    if (!e || !e.postData || e.postData.contents.length > 4000) return out_({ ok: 0 });
    var b = JSON.parse(e.postData.contents), url = String(b.e || '');
    // 알려진 브라우저 알림 서버로만 보냄
    if (url.length > 1500 || !/^https:\/\/(fcm\.googleapis\.com|[a-z0-9.-]+\.push\.apple\.com|web\.push\.apple\.com|updates\.push\.services\.mozilla\.com|[a-z0-9.-]+\.notify\.windows\.com)\/[\w\-.~:\/%?=&+]+$/.test(url)) return out_({ ok: 0 });
    var k = 'd:' + hex_(sha_(url)).slice(0, 32);
    if (b.a === 'del') { P.deleteProperty(k); return out_({ ok: 1 }); }
    if (b.a !== 'set' || !Array.isArray(b.t)) return out_({ ok: 0 });
    var now = Date.now(), t = b.t.map(Number).filter(function (v) { return v > now - 120000 && v < now + 3 * 86400000; }).sort(function (x, y) { return x - y; }).slice(0, 12);
    if (!t.length) { P.deleteProperty(k); return out_({ ok: 1 }); }
    if (!P.getProperty(k) && P.getKeys().filter(function (x) { return x.indexOf('d:') === 0; }).length >= MAX_DEVICES) return out_({ ok: 0 });
    P.setProperty(k, JSON.stringify({ e: url, t: t }));
    return out_({ ok: 1 });
  } catch (x) { return out_({ ok: 0 }); }
}

function tick() {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return;
  try {
    var all = P.getProperties(), now = Date.now(), jobs = [];
    Object.keys(all).forEach(function (k) {
      if (k.indexOf('d:') !== 0) return;
      var d = JSON.parse(all[k]), due = d.t.filter(function (v) { return v <= now; });
      if (!due.length) return;
      // 10분 넘게 늦은 것은 보내지 않음
      if (due[due.length - 1] > now - 600000) jobs.push({ k: k, e: d.e, raw: all[k] });
      var rest = d.t.filter(function (v) { return v > now; }), next = rest.length ? JSON.stringify({ e: d.e, t: rest }) : null;
      if (P.getProperty(k) !== all[k]) return; // 그사이 앱이 시각을 바꿈
      next ? P.setProperty(k, next) : P.deleteProperty(k);
    });
    if (!jobs.length) return;
    var res = UrlFetchApp.fetchAll(jobs.map(function (j) {
      return { url: j.e, method: 'post', payload: '', muteHttpExceptions: true, headers: { TTL: '600', Urgency: 'high', Topic: 'due', Authorization: auth_(j.e) } };
    }));
    res.forEach(function (r, i) { var c = r.getResponseCode(); if (c === 404 || c === 410) P.deleteProperty(jobs[i].k); else if (c >= 400) console.warn('알림 전송 실패', c, r.getContentText().slice(0, 200)); });
  } finally { lock.releaseLock(); }
}

function auth_(url) {
  var aud = url.match(/^https:\/\/[^\/]+/)[0], key = 'j:' + aud, c = JSON.parse(P.getProperty(key) || 'null'), now = Math.floor(Date.now() / 1000), pub = P.getProperty('pub');
  if (!c || c.x < now + 3600) {
    var m = b64_(JSON.stringify({ typ: 'JWT', alg: 'ES256' })) + '.' + b64_(JSON.stringify({ aud: aud, exp: now + 43200, sub: 'https://appraisal-fee.github.io/rohslaw/' }));
    c = { x: now + 43200, j: m + '.' + sign_(m) };
    P.setProperty(key, JSON.stringify(c));
  }
  return 'vapid t=' + c.j + ', k=' + pub;
}

/* ES256 서명 (P-256) */
function mod_(a, m) { var r = a % m; return r < Z ? r + m : r; }
function inv_(a, m) { var x = mod_(a, m), y = m, u = U, v = Z; while (x > U) { var q = y / x, t = y % x; y = x; x = t; t = v - q * u; v = u; u = t; } return mod_(u, m); }
function add_(a, b) {
  if (!a) return b; if (!b) return a;
  var l;
  if (a[0] === b[0]) { if (mod_(a[1] + b[1], p_) === Z) return null; l = mod_(T * (a[0] * a[0] - U) * inv_(D * a[1], p_), p_); }
  else l = mod_((b[1] - a[1]) * inv_(b[0] - a[0], p_), p_);
  var x = mod_(l * l - a[0] - b[0], p_);
  return [x, mod_(l * (a[0] - x) - a[1], p_)];
}
function mul_(k) { var r = null, a = G_; while (k > Z) { if (k & U) r = add_(r, a); a = add_(a, a); k >>= U; } return r; }
function pub_() { var q = mul_(B(P.getProperty('priv'))); return bytes64_('04' + pad_(q[0]) + pad_(q[1])); }
function sign_(m) {
  var d = B(P.getProperty('priv')), h = hex_(sha_(m)), z = B(h), i = 0, r, s;
  do {
    var k = mod_(B(hex_(sha_(pad_(d) + h + (i++)))), n_); if (k === Z) continue;
    r = mod_(mul_(k)[0], n_); s = mod_(inv_(k, n_) * (z + r * d), n_);
  } while (!r || !s);
  return bytes64_(pad_(r) + pad_(s));
}
function sha_(s) { return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, s, Utilities.Charset.UTF_8); }
function hex_(b) { return b.map(function (v) { return ('0' + (v & 255).toString(16)).slice(-2); }).join(''); }
function pad_(v) { return ('0'.repeat(64) + v.toString(16)).slice(-64); }
function b64_(s) { return Utilities.base64EncodeWebSafe(s, Utilities.Charset.UTF_8).replace(/=+$/, ''); }
function bytes64_(h) { var b = []; for (var i = 0; i < h.length; i += 2) { var v = parseInt(h.substr(i, 2), 16); b.push(v > 127 ? v - 256 : v); } return Utilities.base64EncodeWebSafe(b).replace(/=+$/, ''); }
function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
