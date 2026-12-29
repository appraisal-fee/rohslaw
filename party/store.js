/* 송년회 경품 추첨 — 저장소 공통 코드 (접수 화면과 관리자 화면이 함께 씀)
   파이어베이스 설정(config.js)이 있으면 파이어베이스에, 주소 끝에 ?demo=1 이 붙으면 이 브라우저 안에만 저장한다. */
(function () {
  "use strict";
  var CFG = window.PARTY_CONFIG || null;
  var DEMO = /[?&]demo=1/.test(location.search);
  // 추첨 행사 목록. 주소 끝 ?e=shift 처럼 고르고, 안 붙이면 첫 번째(교직원)이다. 행사마다 명단·등수·당첨 기록이 따로 저장된다.
  var EVENTS = [
    { id: "main", label: "교직원", title: "송년회 경품 추첨" },
    { id: "shift", label: "이브닝·나이트 근무자", title: "송년회 경품 추첨 · 이브닝·나이트 근무자", shifts: ["이브닝", "나이트"] }
  ];
  var em = /[?&]e=([a-z0-9]{1,20})/.exec(location.search);
  var EVENT = EVENTS.filter(function (x) { return em && x.id === em[1]; })[0] || EVENTS[0], EVID = EVENT.id;
  var DEFAULT_STATE = {
    open: false, title: EVENT.title, limit: 1000,
    ranks: [{ count: 1, prize: "" }, { count: 3, prize: "" }, { count: 5, prize: "" }, { count: 10, prize: "" }, { count: 30, prize: "" }]
  };

  function norm(s) { return String(s || "").replace(/[^\p{L}\p{N}]/gu, "").toLowerCase(); }
  function keyOf(name, dept) { return (norm(name) + "_" + norm(dept)).slice(0, 60); }
  function clean(s, max) { return String(s || "").replace(/\s+/g, " ").trim().slice(0, max); }
  function fixState(s) {
    var lim = parseInt(s && s.limit, 10); if (!(lim >= 1)) lim = 1000; if (lim > 5000) lim = 5000;
    var o = { open: !!(s && s.open), title: clean((s && s.title) || DEFAULT_STATE.title, 40), limit: lim, ranks: [] };
    var src = (s && Array.isArray(s.ranks) && s.ranks.length) ? s.ranks : DEFAULT_STATE.ranks;
    src.slice(0, 10).forEach(function (r) {
      var rounds = [];
      function num(v) { var c = parseInt(v, 10); if (!(c >= 1)) c = 1; if (c > 999) c = 999; return c; }
      ((r && Array.isArray(r.rounds)) ? r.rounds : []).slice(0, 20).forEach(function (d) {
        rounds.push({ drawer: clean(d && d.drawer, 30), count: num(d && d.count) });
      });
      if (!rounds.length) rounds.push({ drawer: "", count: num(r && r.count) }); // 추첨자별 순서가 없으면 한 번에 뽑는 것으로 봄
      o.ranks.push({ count: rounds.reduce(function (t, x) { return t + x.count; }, 0), prize: clean(r && r.prize, 40), rounds: rounds });
    });
    return o;
  }
  function deviceId() { // 기기(브라우저)마다 한 번 만들어 기억하는 무작위 번호
    var id = null; try { id = localStorage.getItem("party.device"); } catch (e) {}
    if (!id || id.length < 32) {
      var a = new Uint8Array(16); crypto.getRandomValues(a);
      id = Array.prototype.map.call(a, function (x) { return (x < 16 ? "0" : "") + x.toString(16); }).join("");
      try { localStorage.setItem("party.device", id); } catch (e) {}
    }
    return id;
  }
  var COLORS = [["#f6b93b", "#3a2a00"], ["#3b82c4", "#fff"], ["#e5484d", "#fff"], ["#7b8794", "#fff"], ["#3fae6a", "#fff"], ["#8e5bd0", "#fff"]];
  function colorOf(id) { // 접수 번호마다 정해지는 공 색(휴대폰 화면과 추첨 화면이 같은 색을 씀)
    var h = 0, s = String(id || ""); for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0; return COLORS[h % COLORS.length];
  }
  function err(code, message) { var e = new Error(message || code); e.code = code; return e; }
  function loadScript(src) {
    return new Promise(function (res, rej) {
      var s = document.createElement("script"); s.src = src; s.onload = res;
      s.onerror = function () { rej(err("load-failed", src)); }; document.head.appendChild(s);
    });
  }

  /* ---------------- 파이어베이스 ---------------- */
  function firebaseStore() {
    var S = { mode: "firebase", uid: null, email: null }, auth, db, FV;
    function col(n) { return db.collection("party").doc(EVID).collection(n); }
    function ms(t) { return t && t.toMillis ? t.toMillis() : Date.now(); }
    function rows(snap) { var a = []; snap.forEach(function (d) { var x = d.data(); x.id = d.id; x.at = ms(x.at); a.push(x); }); return a; }

    // 접수 화면(participant)은 로그인 없이 기기마다 만든 긴 무작위 번호로 자기 접수만 다룬다. 관리자 화면만 로그인한다.
    S.ready = function (participant) {
      var p = loadScript("lib/firebase-app-compat.js");
      if (!participant) p = p.then(function () { return loadScript("lib/firebase-auth-compat.js"); });
      return p.then(function () { return loadScript("lib/firebase-firestore-compat.js"); }).then(function () {
        firebase.initializeApp(CFG); db = firebase.firestore(); FV = firebase.firestore.FieldValue;
        if (window.PARTY_EMULATOR) db.useEmulator("127.0.0.1", 8080);
        if (participant) { S.uid = deviceId(); return S; }
        auth = firebase.auth();
        if (window.PARTY_EMULATOR) auth.useEmulator("http://127.0.0.1:9099", { disableWarnings: true });
        return new Promise(function (res, rej) {
          var done = false;
          auth.onAuthStateChanged(function (u) {
            S.uid = u ? u.uid : null; S.email = u ? (u.email || null) : null;
            if (!done) { done = true; res(S); }
          }, function (e) { if (!done) { done = true; rej(e); } });
        });
      });
    };
    S.login = function (email, pw) {
      return auth.signInWithEmailAndPassword(email, pw).then(function (r) { S.uid = r.user.uid; S.email = r.user.email; return S; });
    };
    S.logout = function () { return auth.signOut(); };

    S.watchState = function (cb, onErr) {
      return col("meta").doc("state").onSnapshot(function (d) { cb(d.exists ? fixState(d.data()) : null); }, onErr || function () {});
    };
    S.saveState = function (st) { return col("meta").doc("state").set(fixState(st)); };

    S.watchMine = function (cb, onErr) {
      return col("entries").doc(S.uid).onSnapshot(function (d) {
        if (!d.exists) { cb(null); return; } var x = d.data(); x.id = d.id; x.at = ms(x.at); cb(x);
      }, onErr || function () {});
    };
    S.watchMyWin = function (cb, onErr) {
      return col("winners").doc(S.uid).onSnapshot(function (d) { cb(d.exists && !d.data().void ? d.data() : null); }, onErr || function () {});
    };
    S.register = function (name, dept, shift) {
      var key = keyOf(name, dept), b = db.batch(), doc = { name: name, dept: dept, key: key, at: FV.serverTimestamp() };
      if (shift) doc.shift = shift;
      b.set(col("entries").doc(S.uid), doc);
      b.set(col("names").doc(key), { id: S.uid });
      return b.commit();
    };
    S.unregister = function (entry) {
      var b = db.batch(); b.delete(col("entries").doc(S.uid)); b.delete(col("names").doc(entry.key)); return b.commit();
    };

    S.watchEntries = function (cb, onErr) { return col("entries").onSnapshot(function (s) { cb(rows(s)); }, onErr || function () {}); };
    S.watchWinners = function (cb, onErr) { return col("winners").onSnapshot(function (s) { cb(rows(s)); }, onErr || function () {}); };
    S.addEntries = function (list) { // 관리자가 직접 넣기: [{name,dept}]
      var jobs = [];
      for (var i = 0; i < list.length; i += 200) {
        var b = db.batch();
        list.slice(i, i + 200).forEach(function (e) {
          var ref = col("entries").doc(), key = keyOf(e.name, e.dept);
          b.set(ref, { name: e.name, dept: e.dept, key: key, at: FV.serverTimestamp(), by: "admin" });
          b.set(col("names").doc(key), { id: ref.id });
        });
        jobs.push(b.commit());
      }
      return Promise.all(jobs);
    };
    S.removeEntry = function (entry) {
      var b = db.batch(); b.delete(col("entries").doc(entry.id)); b.delete(col("winners").doc(entry.id));
      if (entry.key) b.delete(col("names").doc(entry.key)); return b.commit();
    };
    S.addWinner = function (entry, rank, no, drawer) {
      return col("winners").doc(entry.id).set({ name: entry.name, dept: entry.dept, shift: entry.shift || "", rank: rank, no: no, drawer: drawer || "", void: false, at: FV.serverTimestamp() });
    };
    S.setVoid = function (id, v) { return col("winners").doc(id).update({ void: !!v }); };
    S.resetAll = function () {
      function wipe(n) {
        return col(n).get().then(function (snap) {
          var refs = []; snap.forEach(function (d) { refs.push(d.ref); }); var jobs = [];
          for (var i = 0; i < refs.length; i += 400) { var b = db.batch(); refs.slice(i, i + 400).forEach(function (r) { b.delete(r); }); jobs.push(b.commit()); }
          return Promise.all(jobs);
        });
      }
      return wipe("winners").then(function () { return wipe("names"); }).then(function () { return wipe("entries"); });
    };
    return S;
  }

  /* ---------------- 연습 모드 (이 브라우저 안에만 저장) ---------------- */
  function demoStore() {
    var KEY = "party.demo.v1." + EVID, S = { mode: "demo", uid: null, email: null }, subs = [];
    function read() { try { var d = JSON.parse(localStorage.getItem(KEY)); if (d && d.entries) return d; } catch (e) {} return { state: null, entries: {}, winners: {} }; }
    function write(d) { try { localStorage.setItem(KEY, JSON.stringify(d)); } catch (e) {} fire(); }
    function fire() { subs.slice().forEach(function (f) { try { f(); } catch (e) {} }); }
    function sub(f) { subs.push(f); setTimeout(f, 0); return function () { var i = subs.indexOf(f); if (i >= 0) subs.splice(i, 1); }; }
    function list(o) { return Object.keys(o).map(function (k) { var x = Object.assign({}, o[k]); x.id = k; return x; }); }
    function newId() { return "d" + Date.now().toString(36) + Math.random().toString(36).slice(2, 8); }
    window.addEventListener("storage", function (e) { if (e.key === KEY) fire(); });

    S.ready = function (participant) {
      try { S.uid = localStorage.getItem("party.demo.uid"); if (!S.uid) { S.uid = newId(); localStorage.setItem("party.demo.uid", S.uid); } } catch (e) { S.uid = newId(); }
      if (!participant) S.email = "연습 모드";
      return Promise.resolve(S);
    };
    S.login = function () { S.email = "연습 모드"; return Promise.resolve(S); };
    S.logout = function () { return Promise.resolve(); };
    S.watchState = function (cb) { return sub(function () { var s = read().state; cb(s ? fixState(s) : null); }); };
    S.saveState = function (st) { var d = read(); d.state = fixState(st); write(d); return Promise.resolve(); };
    S.watchMine = function (cb) { return sub(function () { var e = read().entries[S.uid]; cb(e ? Object.assign({ id: S.uid }, e) : null); }); };
    S.watchMyWin = function (cb) { return sub(function () { var w = read().winners[S.uid]; cb(w && !w.void ? w : null); }); };
    S.register = function (name, dept, shift) {
      var d = read(), key = keyOf(name, dept);
      if (!d.state || !d.state.open) return Promise.reject(err("permission-denied"));
      if (list(d.entries).some(function (e) { return e.key === key; })) return Promise.reject(err("permission-denied"));
      d.entries[S.uid] = { name: name, dept: dept, key: key, at: Date.now() }; if (shift) d.entries[S.uid].shift = shift; write(d); return Promise.resolve();
    };
    S.unregister = function () { var d = read(); delete d.entries[S.uid]; write(d); return Promise.resolve(); };
    S.watchEntries = function (cb) { return sub(function () { cb(list(read().entries)); }); };
    S.watchWinners = function (cb) { return sub(function () { cb(list(read().winners)); }); };
    S.addEntries = function (arr) {
      var d = read(), t = Date.now();
      arr.forEach(function (e, i) { var x = { name: e.name, dept: e.dept, key: keyOf(e.name, e.dept), at: t + i, by: "admin" }; if (e.shift) x.shift = e.shift; d.entries[newId() + i] = x; });
      write(d); return Promise.resolve();
    };
    S.removeEntry = function (entry) { var d = read(); delete d.entries[entry.id]; delete d.winners[entry.id]; write(d); return Promise.resolve(); };
    S.addWinner = function (entry, rank, no, drawer) {
      var d = read(); d.winners[entry.id] = { name: entry.name, dept: entry.dept, shift: entry.shift || "", rank: rank, no: no, drawer: drawer || "", void: false, at: Date.now() }; write(d); return Promise.resolve();
    };
    S.setVoid = function (id, v) { var d = read(); if (d.winners[id]) d.winners[id].void = !!v; write(d); return Promise.resolve(); };
    S.resetAll = function () { var d = read(); d.entries = {}; d.winners = {}; write(d); return Promise.resolve(); };
    S.seedSample = function (n, shifts) { // 예시 명단
      var fam = "김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민".split("");
      var a = "서민지예도하준수현유채은시우연태소다건나".split(""), b = "준윤우원호진연희영민아현서율빈경석훈은혁".split("");
      var depts = ["간호부", "원무팀", "총무팀", "재무팀", "영상의학팀", "진단검사의학팀", "약제부", "영양팀", "시설팀", "의료정보팀", "건강증진센터", "재활의학팀", "응급의료센터", "수술실", "외래간호팀", "사회사업팀", "전산팀", "구매관리팀", "교육수련팀", "홍보팀"];
      var out = [], seen = {};
      while (out.length < n) {
        var nm = fam[Math.floor(Math.random() * fam.length)] + a[Math.floor(Math.random() * a.length)] + b[Math.floor(Math.random() * b.length)];
        var dp = depts[Math.floor(Math.random() * depts.length)], k = keyOf(nm, dp);
        if (seen[k]) continue; seen[k] = 1; var one = { name: nm, dept: dp };
        if (shifts) one.shift = shifts[Math.floor(Math.random() * shifts.length)]; out.push(one);
      }
      return S.addEntries(out);
    };
    return S;
  }

  window.Party = {
    configured: !!CFG, demo: DEMO, DEFAULT_STATE: DEFAULT_STATE, event: EVENT, events: EVENTS,
    deptText: function (e) { return e.dept + (e.shift ? " · " + e.shift : ""); },
    query: function (id, demo) { var q = []; if (id && id !== EVENTS[0].id) q.push("e=" + id); if (demo) q.push("demo=1"); return q.length ? "?" + q.join("&") : ""; },
    colors: COLORS, colorOf: colorOf, norm: norm, keyOf: keyOf, clean: clean, fixState: fixState,
    create: function () { if (DEMO) return demoStore(); if (CFG) return firebaseStore(); return null; },
    rnd: function (n) {
      if (window.crypto && crypto.getRandomValues) { var lim = Math.floor(4294967296 / n) * n, a = new Uint32Array(1); do { crypto.getRandomValues(a); } while (a[0] >= lim); return a[0] % n; }
      return Math.floor(Math.random() * n);
    }
  };
})();
