"""의학용어 모드: 의무기록을 말로 쓸 때, 한글로 받아 적힌 의학 약어·단위를 의무기록에서 쓰는 꼴로 바꾼다.

음성 인식(Whisper)은 "씨티", "에이치티엔", "백이십에 팔십"처럼 들린 대로 적기 쉬워서,
인식이 끝난 글을 CT, HTN, 120/80 처럼 바꾼다. 용어 팩은 프로그램에 들어 있고,
설정에서 최신 팩을 내려받으면(인터넷이 될 때) 사용자 폴더에 저장해 함께 쓴다.
"""
import json
import os
import re
import sys
import urllib.request

UPDATE_URL = "https://appraisal-fee.github.io/rohslaw/voice-typing/medical-terms.json"

# (들린 대로 적힌 말들을 | 로, 바꿀 약어). 앞에 다른 한글이 붙어 있으면 바꾸지 않는다 (낱말 일부일 때).
BUILTIN = [
    # 영상·검사
    ("씨티|시티|씨 티", "CT"), ("엠알아이|엠아르아이|엠 알 아이", "MRI"), ("엠알에이", "MRA"),
    ("엑스레이|엑스 레이", "X-ray"), ("씨엑스알", "CXR"), ("이씨지|이케이지|이 씨 지", "ECG"), ("이이지", "EEG"),
    ("이엠지", "EMG"), ("펫씨티|페트씨티|펫 씨티", "PET-CT"), ("이지디", "EGD"), ("씨에프에스", "CFS"),
    ("에이비지에이|에이 비 지 에이", "ABGA"), ("씨비씨", "CBC"), ("씨알피", "CRP"), ("이에스알", "ESR"),
    ("더블유비씨|더블류비씨", "WBC"), ("알비씨", "RBC"), ("에이치비에이원씨|헤모글로빈 에이원씨", "HbA1c"),
    ("피엘티", "PLT"), ("에이에스티", "AST"), ("에이엘티", "ALT"), ("비유엔", "BUN"), ("이지에프알", "eGFR"),
    ("아이엔알", "INR"), ("에이피티티", "aPTT"), ("티에스에이치", "TSH"), ("엘디에이치", "LDH"),
    ("비엔피", "BNP"), ("유에이", "UA"), ("에이치 파일로리|헬리코박터 파일로리", "H. pylori"),
    ("엘디엘", "LDL"), ("에이치디엘", "HDL"), ("티지", "TG"), ("에이치씨지", "hCG"), ("피에스에이", "PSA"),
    ("씨이에이", "CEA"), ("에이에프피", "AFP"), ("디다이머|디 다이머", "D-dimer"),
    # 활력징후
    ("비피", "BP"), ("에이치알", "HR"), ("알알", "RR"), ("비티", "BT"), ("에스피오투|에스피오 투", "SpO2"),
    ("지씨에스", "GCS"), ("브이에스", "V/S"), ("엔알에스", "NRS"),
    # 진단
    ("에이치티엔", "HTN"), ("디엠", "DM"), ("씨케이디", "CKD"), ("이에스알디", "ESRD"), ("씨오피디", "COPD"),
    ("에이에프|에이피브|에이 피브", "Af"), ("씨에이치에프", "CHF"), ("에이엠아이", "AMI"), ("엔스테미", "NSTEMI"),
    ("스테미", "STEMI"), ("씨에이디", "CAD"), ("씨브이에이", "CVA"), ("티아이에이", "TIA"), ("유티아이", "UTI"),
    ("유알아이", "URI"), ("지이알디", "GERD"), ("디브이티", "DVT"), ("에이케이아이", "AKI"), ("에이알디에스", "ARDS"),
    ("디케이에이", "DKA"), ("에스엘이", "SLE"), ("비피에이치", "BPH"), ("에이치씨씨", "HCC"),
    ("에이치비브이", "HBV"), ("에이치씨브이", "HCV"), ("에이치아이브이", "HIV"),
    ("에스에이에이치", "SAH"), ("아이씨에이치", "ICH"), ("에스디에이치", "SDH"), ("이디에이치", "EDH"),
    # 처방·계획·기록
    ("알오|알 오", "R/O"), ("에프유|에프 유", "F/U"), ("피오디", "POD"), ("엔피오", "NPO"), ("아이브이", "IV"),
    ("아이엠", "IM"), ("에스씨", "SC"), ("큐디", "qd"), ("비아이디", "bid"), ("티아이디", "tid"), ("큐아이디", "qid"),
    ("피알엔", "prn"), ("에이치에스", "hs"), ("스탯", "stat"), ("피엠에이치", "PMH"), ("에이치피아이", "HPI"),
    ("알오에스", "ROS"), ("아이앤오|아이 앤 오", "I/O"), ("엔지튜브|엔지 튜브", "NG tube"), ("아이씨유", "ICU"),
    ("오피디", "OPD"), ("디엔알", "DNR"), ("씨피알", "CPR"), ("디오에이", "DOA"), ("피씨아이", "PCI"),
    ("씨에이비지", "CABG"), ("티케이알", "TKR"), ("티에이치알", "THR"), ("오알아이에프", "ORIF"),
    ("에이치앤피|에이치 앤 피", "H&P"), ("피오", "PO"), ("에이치디", "HD"), ("씨알알티", "CRRT"),
    ("이알", "ER"), ("오알", "OR"), ("지에이", "GA"), ("디씨", "D/C"), ("에스오에이피|소프", "SOAP"),
    # 치과
    ("엠오디|엠 오 디", "MOD"), ("엠오|엠 오", "MO"), ("디오|디 오", "DO"), ("알씨티|알 씨 티|근관치료", "RCT"),
    ("에스알피|에스 알 피", "SRP"), ("피엠티씨|피 엠 티 씨", "PMTC"), ("피에프엠|피 에프 엠", "PFM"),
    ("비오피|비 오 피", "BOP"), ("씨에이엘|씨 에이 엘", "CAL"), ("피피디|피 피 디", "PPD"),
    ("아이디에이비|아이 디 에이 비|하치조신경 전달마취", "IANB"), ("엘에이|엘 에이", "LA"), ("지아이 레진", "GI resin"),
    ("씨엘|씨 엘", "CL"), ("에이치에프|에이치 에프", "HF"), ("이엑스티|익스트랙션", "Ext"), ("피이|피 이", "PE"),
    # 간호
    ("아이앤오|아이 앤 오|아이오|인풋 아웃풋", "I/O"), ("에프씨|에프 씨|폴리 카테터|폴리카테터", "Foley cath"),
    ("엘튜브|엘 튜브", "L-tube"), ("피씨에이|피 씨 에이", "PCA"), ("씨브이씨|씨 브이 씨", "CVC"),
    ("피아이씨씨|피 아이 씨 씨|픽라인", "PICC"), ("케모포트|케모 포트", "chemoport"), ("큐투에이치|큐 투 에이치", "q2h"), ("큐포에이치|큐 포 에이치", "q4h"), ("큐식스에이치|큐 식스 에이치", "q6h"),
    ("큐에잇에이치|큐 에잇 에이치", "q8h"), ("비에스티|비 에스 티", "BST"), ("에이치에스 투약", "hs 투약"),
    ("에스앤오|에스 앤 오|에스오에이치|숨참", "SOB"), ("엔앤브이|엔 앤 브이|오심 구토", "N/V"),
    ("에이디엘|에이 디 엘", "ADL"), ("알오엠|알 오 엠", "ROM"), ("씨알티|씨 알 티", "CRT"),
    ("엘오씨|엘 오 씨", "LOC"), ("피알|피 알", "PR"), ("에스피오투|에스피 오투|에스 피 오 투", "SpO2"),

]

# 숫자 뒤 단위
UNITS = [
    (r"(밀리그램|미리그램)", "mg"), (r"(마이크로그램)", "mcg"), (r"(밀리리터|미리리터|밀리 리터)", "mL"),
    (r"(킬로그램|키로그램)", "kg"), (r"(센티미터|센치미터|센치)", "cm"), (r"(밀리미터|미리미터)", "mm"),
    (r"(밀리미터 수은주|엠엠에이치지|미리 에이치지)", "mmHg"), (r"(퍼센트|프로)", "%"),
    (r"(밀리이퀴벌런트|밀리이큐)", "mEq"), (r"(유닛|단위)", "U"),
]

_NUM = r"(\d+(?:\.\d+)?)"


def _user_file(data_dir):
    return os.path.join(data_dir, "medical-terms.json")


class Pack:
    def __init__(self, data_dir=None):
        self.data_dir = data_dir
        self.version = "기본"
        self.abbr = list(BUILTIN)
        self.extra_terms = []
        self.user = []          # 내 용어·공용 용어 (엑셀·CSV): 기본 용어보다 먼저 바꾼다
        if data_dir:
            self._load_user()
        self._compile()

    def _load_user(self):
        try:
            with open(_user_file(self.data_dir), encoding="utf-8") as f:
                obj = json.load(f)
        except (OSError, ValueError):
            return
        self._merge(obj)

    def _merge(self, obj):
        have = {k for k, _ in self.abbr}
        for item in obj.get("abbr", []):
            if isinstance(item, list) and len(item) == 2 and item[0] not in have:
                self.abbr.append((str(item[0]), str(item[1])))
        self.extra_terms = [str(t) for t in obj.get("terms", [])]
        self.version = str(obj.get("version", self.version))

    def set_user(self, pairs):
        self.user = [(str(a), str(b)) for a, b in pairs if str(a).strip() and str(b).strip()]
        self._compile()

    def _compile(self):
        rules = []
        for spoken, abbr in list(self.user) + list(self.abbr):
            alts = sorted((a.strip() for a in spoken.split("|") if a.strip()), key=len, reverse=True)
            body = "|".join(r"[ \t]*".join(re.escape(ch) for ch in a.replace(" ", "")) for a in alts)
            # 낱말 한가운데는 바꾸지 않는다 (피오글리타존 → PO글리타존 같은 일). 뒤에 조사만 붙는 것은 괜찮다.
            rules.append((re.compile(r"(?<![가-힣])(?:%s)(?=(?:으로|에서|에게|[은는이가을를의로에과와도만])?(?:[^가-힣]|$))" % body), abbr))
        self.rules = rules
        self.units = [(re.compile(_NUM + r"[ \t]*" + u + r"(?![가-힣])"), "\\1" + rep) for u, rep in UNITS]

    def count(self):
        return len(self.abbr)

    def apply(self, text):
        s = text or ""
        for pat, abbr in self.rules:
            s = pat.sub(abbr, s)
        for pat, rep in self.units:
            s = pat.sub(rep, s)
        s = _tooth(s)
        s = diseases().fix(s)
        s = drugs().fix(s)
        # 단위: 받아쓰기가 cc를 '큐빅센티미터', 'cmcm', '씨씨'로 적는 경우
        s = re.sub(r"(\d)\s*(?:큐빅\s?센티미터|cmcm|씨씨|시시)(?![a-z])", r"\1cc", s)
        # 혈압: "BP 120에 80", "혈압 백이십 오버 팔십"이 숫자로 적힌 경우 → 120/80
        s = re.sub(r"(BP|혈압)[ \t]*(\d{2,3})[ \t]*(?:에|오버|/|의)[ \t]*(\d{2,3})", r"\1 \2/\3", s)
        # 체온: "36.8도" → 36.8℃ (34~42도 사이 소수일 때만)
        s = re.sub(r"(3[4-9]|4[0-2])\.(\d)[ \t]*도(?![가-힣])", r"\1.\2℃", s)
        return s

    def update(self, timeout=15):
        """최신 용어 팩을 내려받아 사용자 폴더에 저장한다. 늘어난 약어 수를 돌려준다."""
        req = urllib.request.Request(UPDATE_URL, headers={"User-Agent": "voice-typing-pc"})
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (고정된 https 주소)
            obj = json.loads(r.read().decode("utf-8"))
        before = len(self.abbr)
        self._merge(obj)
        self._compile()
        if self.data_dir:
            os.makedirs(self.data_dir, exist_ok=True)
            with open(_user_file(self.data_dir), "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, indent=1)
        return len(self.abbr) - before


# 의무기록 서식 문구 (문구 탭에 한 번에 더할 수 있음)
RECORD_PHRASES = [
    ["SOAP", "S) \nO) \nA) \nP) "],
    ["주호소", "C.C. : "],
    ["현병력", "P.I. : "],
    ["과거력", "PMH : HTN(-), DM(-), Hepatitis(-), Tbc(-)"],
    ["활력징후", "V/S : BP  /  mmHg, HR  /min, RR  /min, BT  ℃, SpO2  %"],
    ["계획", "Plan : "],
    ["경과", "Progress : "],
]


# ── 질병명 바로잡기 (건강보험심사평가원 상병마스터의 한글 질병명, 공공누리 제1유형) ──
_JA = None


def _jamo(word):
    out = []
    for ch in word:
        o = ord(ch) - 0xAC00
        if 0 <= o < 11172:
            out += [chr(0x1100 + o // 588), chr(0x1161 + (o % 588) // 28), chr(0x11A7 + o % 28) if o % 28 else ""]
        else:
            out.append(ch)
    return "".join(out)


def _dist(a, b, limit):
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        best = cur[0]
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            best = min(best, cur[j])
        if best > limit:
            return limit + 1
        prev = cur
    return prev[-1]


_PARTICLE = re.compile(r"(으로|에서|에게|이나|이며|이고|이다|입니다|이에요|예요|과|와|은|는|이|가|을|를|의|로|에|도|만)$")
_HANGUL_WORD = re.compile(r"[가-힣]{3,}")
_DISEASE_END = set("염증병암종통양애상절핵혈색착열출군괴증환독")


class Diseases:
    """질병명 낱말 목록. 의학용어 모드에서 받아쓰기가 질병명 한 글자(자모 하나)를 틀리면 바로잡는다 (위장엄 → 위장염)."""

    def __init__(self, path=None):
        self.names = []
        self.words = set()
        self.index = {}
        if path and os.path.exists(path):
            self._load(path)

    def _load(self, path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("#") or "\t" not in line:
                    continue
                code, name = line.rstrip("\n").split("\t", 1)
                self.names.append((code, name))
                for w in _HANGUL_WORD.findall(name):
                    self.words.add(w)
        for w in self.words:
            self.index.setdefault((len(w), w[0]), []).append(w)
            self.index.setdefault((len(w), "$" + w[-1]), []).append(w)

    def count(self):
        return len(self.names)

    def candidate(self, word):
        if word in self.words:
            return None
        try:
            import grammar
            common = grammar._zipf()
        except Exception:  # noqa: BLE001
            common = {}
        if word in common:
            return None
        limit = 1
        jw = _jamo(word)
        best, tie = None, False
        bd = limit + 1
        for w in set(self.index.get((len(word), word[0]), []) + self.index.get((len(word), "$" + word[-1]), [])):
            if w[-1] not in _DISEASE_END:
                continue   # 질병 이름처럼 끝나는 낱말(…염, …증, …병 등)로만 바꾼다
            d = _dist(jw, _jamo(w), limit)
            if d < bd:
                best, bd, tie = w, d, False
            elif d == bd:
                tie = True
        return best if best and bd <= limit and not tie else None

    def search(self, query, limit=30):
        """질병명·상병기호로 찾는다: [(표시용 기호, 이름)] — 정확히 같은 이름, 앞부분이 같은 이름, 짧은 이름 순."""
        q = re.sub(r"\s+", "", query or "")
        if not q:
            return []
        qcode = q.upper().replace(".", "")
        tokens = [t for t in re.split(r"\s+", (query or "").strip()) if t]
        hits, seen = [], set()
        for code, name in self.names:
            flat = name.replace(" ", "")
            if code.upper().startswith(qcode) or all(t in flat for t in tokens):
                if name in seen:
                    continue
                seen.add(name)
                rank = (0 if flat == q else 1 if flat.endswith(q) else 2 if flat.startswith(q) else
                        3 if not code.upper().startswith(qcode) else 4, len(name), len(code))
                hits.append((rank, code_label(code), name))
        hits.sort()
        return [(c, n) for _r, c, n in hits[:limit]]

    def fix(self, text):
        if not self.words:
            return text

        def one(m):
            tok = m.group(0)
            pm = _PARTICLE.search(tok)
            stem, tail = (tok[:pm.start()], pm.group(0)) if pm and len(tok) - len(pm.group(0)) >= 3 else (tok, "")
            if stem in self.words or tok in self.words:
                return tok
            c = self.candidate(stem)
            return c + tail if c else tok
        return _HANGUL_WORD.sub(one, text)


def code_label(code):
    """K529 → K52.9, K5290 → K52.90"""
    code = (code or "").strip().upper()
    return code[:3] + "." + code[3:] if len(code) > 3 and "." not in code else code


def diseases():
    global _JA
    if _JA is None:
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        path = None
        for p in (os.path.join(base, "data", "kcd_names.txt"),
                  os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "kcd_names.txt")):
            if os.path.exists(p):
                path = p
                break
        _JA = Diseases(path)
    return _JA


# ── 치아 번호 (FDI): '삼육번', '삼육 번 치아', '36번 치아' → #36 ──
_KD = {"일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "칠": 7, "팔": 8}
_TOOTH_K = re.compile(r"(?<![가-힣0-9#])([일이삼사오육칠팔])\s?([일이삼사오육칠팔])\s?번(\s?(치아|치|이))?(?![가-힣])")
_TOOTH_D = re.compile(r"(?<![0-9#])([1-8])([1-8])\s?번\s?(치아|치)(?![가-힣])")


def _fdi(a, b):
    return (1 <= a <= 4 and 1 <= b <= 8) or (5 <= a <= 8 and 1 <= b <= 5)


def _tooth(s):
    def k(m):
        a, b = _KD[m.group(1)], _KD[m.group(2)]
        return "#%d%d" % (a, b) if _fdi(a, b) else m.group(0)

    def d(m):
        a, b = int(m.group(1)), int(m.group(2))
        return "#%d%d" % (a, b) if _fdi(a, b) else m.group(0)
    return _TOOTH_D.sub(d, _TOOTH_K.sub(k, s))


# ── 약 이름 바로잡기 (국민건강보험공단 약가DB기본의 약품명, 이용허락범위 제한 없음) ──
_DRUG = None
_FORM = re.compile(r"(정|캡슐|주|시럽|액|크림|연고|겔|패취|패치|과립|산|좌제|점안액|흡입제)$")
_DOSE_AFTER = re.compile(r"^\s?(\d|[일이삼사오육칠팔구십백천반]+\s?(밀리|정|알|캡슐|씨씨|앰플|바이알|그램|mg|T|cc)|mg|밀리그램|정|캡슐|투여|처방|복용)")


def user_drug_file(data_dir):
    return os.path.join(data_dir, "drug_names.txt")


def save_user_drugs(data_dir, names):
    """원내 약품 목록에서 뽑은 약 이름 낱말을 사용자 폴더에 저장하고, 낱말 수를 돌려준다."""
    words = set()
    for n in names:
        for w in _HANGUL_WORD.findall(str(n)):
            if w not in ("밀리그램", "마이크로그램", "밀리리터", "킬로그램", "국제단위"):
                words.add(w)
    os.makedirs(data_dir, exist_ok=True)
    with open(user_drug_file(data_dir), "w", encoding="utf-8") as f:
        f.write("# 원내 약품 목록에서 뽑은 약 이름\n" + "\n".join(sorted(words)) + "\n")
    global _DRUG
    _DRUG = None
    return len(words)


class Drugs:
    """약 이름 낱말 목록. 의학용어 모드에서 약 이름이 자모 하나 틀리게 적히면 바로잡는다 (암노디핀 → 암로디핀).

    목록: ① 자주 쓰는 약 핵심 목록(drug_core.txt) ② 심평원 약가마스터 주성분(drug_names.txt, 공공누리 제1유형)
    ③ 병원 원내 약품 목록(사용자가 불러온 것). 엉뚱한 낱말을 바꾸지 않도록
    - 흔한 낱말(국어 빈도 목록)은 건드리지 않고,
    - 자모 하나 차이(긴 이름은 둘)이며 후보가 하나뿐일 때만,
    - 제형·용량·투여 말이 붙었거나, 문장에 복용·처방·투여 같은 말이 있거나, 핵심 목록의 약일 때만 바꾼다.
    """

    def __init__(self, path=None, extra=None, core=None):
        self.words = set()
        self.core = set()
        self.index = {}
        for p, is_core in ((core, True), (path, False), (extra, True)):
            if p and os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    for line in f:
                        w = line.strip()
                        if w and not w.startswith("#") and len(w) >= 3:
                            self.words.add(w)
                            if is_core:
                                self.core.add(w)
        for w in self.words:
            for L in (len(w) - 1, len(w), len(w) + 1):
                self.index.setdefault((L, w[0]), set()).add(w)
                self.index.setdefault((L, "$" + w[-1]), set()).add(w)

    def count(self):
        return len(self.words)

    def candidate(self, word):
        if word in self.words or len(word) < 3:
            return None
        try:
            import grammar
            if word in grammar._zipf():
                return None
        except Exception:  # noqa: BLE001
            pass
        jw = _jamo_flat(word)
        limit = 2 if len(word) >= 6 else 1
        found = {}
        for w in self.index.get((len(word), word[0]), set()) | self.index.get((len(word), "$" + word[-1]), set()):
            d = _dist(jw, _jamo_flat(w), limit)
            if d <= limit:
                found.setdefault(d, []).append(w)
        if not found:
            return None
        best = found[min(found)]
        core = [w for w in best if w in self.core]
        if len(core) == 1:
            return core[0]
        return best[0] if len(best) == 1 else None

    def fix(self, text):
        if not self.words:
            return text
        context = bool(_DRUG_CONTEXT.search(text))
        out, last = [], 0
        for m in _HANGUL_WORD.finditer(text):
            tok = m.group(0)
            stem, tail = tok, ""
            if tok not in self.words:
                pm = _PARTICLE.search(tok)
                if pm and len(tok) - len(pm.group(0)) >= 3:
                    stem, tail = tok[:pm.start()], pm.group(0)
            if stem in self.words:
                continue
            form = _FORM.search(stem) or _DOSE_AFTER.match(text[m.end():m.end() + 8])
            c = self.candidate(stem)
            fm = _FORM.search(stem)
            if not c and fm and len(stem) - len(fm.group(0)) >= 3:
                # 제품명 + 제형 (타이레롤정 → 타이레놀 + 정)
                c0 = self.candidate(stem[:fm.start()])
                c = c0 + fm.group(0) if c0 else None
            if c and (form or context or c in self.core):
                out.append(text[last:m.start()])
                out.append(c + _josa(c, tail))
                last = m.end()
        out.append(text[last:])
        text = "".join(out)
        if context:
            text = self._fix_split(text)
        return text

    _PAIR = re.compile(r"([가-힣]{1,6})[ \t]+([가-힣]{1,7})")

    def _fix_split(self, text):
        """받아쓰기가 약 이름을 띄어 적은 경우 (세프트리 약손 → 세프트리악손, 압노 디핀 → 암로디핀)."""
        try:
            import grammar
            common = grammar._zipf()
        except Exception:  # noqa: BLE001
            common = set()
        pos = 0
        while True:
            m = self._PAIR.search(text, pos)
            if not m:
                return text
            a, b = m.group(1), m.group(2)
            # 앞말이 이미 약 이름이거나 뒷말이 숫자 말(오, 이십, 백 …)이면 붙이지 않는다 (암로디핀 오 밀리그램 → '오'가 사라지던 문제)
            if a in self.core or a in self.words or re.fullmatch(r"[영공일이삼사오육칠팔구십백천만]+", b):
                pos = m.start(2)
                continue
            joined = a + b
            stem, tail = joined, ""
            pm = _PARTICLE.search(joined)
            if pm and len(joined) - len(pm.group(0)) >= 3:
                stem, tail = joined[:pm.start()], pm.group(0)
            c = None
            if len(stem) >= 4 and not (a in common and (b in common or b[:-1] in common)):
                c = stem if stem in self.words else self.candidate(stem)
            if c and c in self.core:
                rep = c + _josa(c, tail)
                text = text[:m.start()] + rep + text[m.end():]
                pos = m.start() + len(rep)
            else:
                pos = m.start(2)


def _jamo_flat(word):
    """받침과 첫소리를 같은 글자로 본다 (암옥시실린 ↔ 아목시실린이 자모 하나 차이가 되게)."""
    cho = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
    jung = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
    jong = ["", "ㄱ", "ㄲ", "ㄱㅅ", "ㄴ", "ㄴㅈ", "ㄴㅎ", "ㄷ", "ㄹ", "ㄹㄱ", "ㄹㅁ", "ㄹㅂ", "ㄹㅅ", "ㄹㅌ", "ㄹㅍ", "ㄹㅎ",
            "ㅁ", "ㅂ", "ㅂㅅ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]
    out = []
    for ch in word:
        o = ord(ch) - 0xAC00
        if 0 <= o < 11172:
            c = cho[o // 588]
            out.append("" if c == "ㅇ" else c)       # 첫소리 ㅇ은 소리가 없다
            out.append(jung[(o % 588) // 28])
            out.append(jong[o % 28])
        else:
            out.append(ch)
    return "".join(out)


_JOSA_PAIRS = {"은": ("은", "는"), "는": ("은", "는"), "이": ("이", "가"), "가": ("이", "가"), "을": ("을", "를"),
               "를": ("을", "를"), "과": ("과", "와"), "와": ("과", "와"), "으로": ("으로", "로"), "로": ("으로", "로")}


def _josa(word, tail):
    """바꾼 낱말의 받침에 맞게 조사를 고친다 (크레아티닌는 → 크레아티닌은)."""
    if tail not in _JOSA_PAIRS:
        return tail
    o = ord(word[-1]) - 0xAC00
    jong = o % 28 if 0 <= o < 11172 else 0
    with_b, without = _JOSA_PAIRS[tail]
    if tail in ("으로", "로"):
        return without if jong in (0, 8) else with_b          # ㄹ 받침 뒤에는 '로'
    return with_b if jong else without


_DRUG_CONTEXT = re.compile(r"복용|처방|투여|투약|주사|주입|먹고|드시|밀리그램|mg|그램|정씩|알씩|용량|부작용|알레르기")


DRUG_USER_DIR = None   # 화면이 시작할 때 사용자 폴더를 알려 준다


def drugs():
    global _DRUG
    if _DRUG is None:
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        path = None
        for p in (os.path.join(base, "data", "drug_names.txt"),
                  os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "drug_names.txt")):
            if os.path.exists(p):
                path = p
                break
        core = os.path.join(os.path.dirname(path), "drug_core.txt") if path else None
        if not core or not os.path.exists(core):
            for p in (os.path.join(base, "data", "drug_core.txt"),
                      os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "drug_core.txt")):
                if os.path.exists(p):
                    core = p
                    break
        _DRUG = Drugs(path, user_drug_file(DRUG_USER_DIR) if DRUG_USER_DIR else None, core)
    return _DRUG


# ── 영상 검사 약어 바로잡기 (CT·MRI 등) ──
# 받아쓰기는 'CT'를 시티·시트·시피·식티로, 'MRI'를 엠알아·에마라·엠마아처럼 적기 쉽다.
# 흔한 말(시트·시티)과 겹치는 것은 앞뒤에 검사 부위(흉부·복부…)나 검사 낱말(촬영·결과·판독…)이 있을 때만 바꾼다.
_IMG_BODY = ("흉부|복부|골반|복부골반|뇌|두부|머리|폐|흉곽|조영|저선량|고해상도|경추|요추|흉추|척추|무릎|어깨|팔꿈치|손목|"
             "발목|고관절|부비동|안면|측두골|심장|관상동맥|뇌혈관|경동맥|전신|간|신장|췌장|유방|갑상선|목|허리|복강|전립선|"
             "자궁|난소|요로|담도|대장|흉부복부")
_IMG_EXAM = ("촬영", "검사", "결과", "판독", "판도", "소견", "찍", "예약", "사진", "영상", "상에서", "상으로", "상", "시행", "조영")
_IMG_PART = "으로|에서|에게|에는|에서는|상|상에서|상으로|[은는이가을를의로에과와도만]"
_IMG_RULES = (   # (적힌 모양들, 약어, 흔한 말과 겹치나)
    ("펫씨티|펫시티|페트씨티|페트시티|팻씨티|팻시티|펫시트", "PET-CT", False),
    ("엠알에이|엠아르에이|엠아레이|에마레이|엠마레이|엠알레이", "MRA", False),
    ("엠알아이|엠아르아이|엠아라이|엠마라이|에마라이|엠알라이|엠말아이|엠알아|엠마아|에말아|에알아|에마라|엠말아|엠알이", "MRI", False),
    ("씨티|씨트", "CT", False),
    ("엠알|엠아르", "MRI", True),
    ("시티|시트|시피|식티|치티|취피|시퇴|씨피|시틸", "CT", True),
)
_IMG_RES = [(re.compile(r"^(?P<pre>[가-힣]{0,6}?)(?P<v>%s)(?P<part>(?:%s){1,2})?$" % (forms, _IMG_PART)), abbr, weak)
            for forms, abbr, weak in _IMG_RULES]
_IMG_BODY_RE = re.compile(r"^(?:%s)$" % _IMG_BODY)


def fix_imaging(text):
    """영상 검사 약어(CT·MRI·MRA·PET-CT)를 바로잡는다. 바꾼 글을 돌려준다."""
    if not text:
        return text
    # 'CT와 MRI'처럼 '와·과'로 붙어 적힌 것은 먼저 나눈다 (예: 식티와엠마아를 → 식티와 엠마아를)
    allv = "|".join(f for f, _a, _w in _IMG_RULES)
    text = re.sub(r"(?<![가-힣])((?:%s))(와|과)((?:%s))" % (allv, allv), r"\1\2 \3", text)
    parts = re.split(r"(\s+)", text)
    words = [i for i in range(0, len(parts), 2)]
    for n, i in enumerate(words):
        tok = parts[i]
        m0 = re.match(r"^(.*?)([.,!?…·)\]]*)$", tok)
        core, punct = m0.group(1), m0.group(2)
        if not core or not re.search(r"[가-힣]", core):
            continue
        prev = re.sub(r"[^가-힣]", "", parts[words[n - 1]]) if n > 0 else ""
        nxt = parts[words[n + 1]] if n + 1 < len(words) else ""
        for pat, abbr, weak in _IMG_RES:
            m = pat.match(core)
            if not m:
                continue
            pre, part = m.group("pre"), m.group("part") or ""
            body_pre = bool(pre) and bool(_IMG_BODY_RE.match(pre))
            if pre and not body_pre and weak and part != "상" and not nxt.startswith(_IMG_EXAM):
                continue                     # 앞에 다른 말이 붙은 흔한 낱말(예: 맨시티)은 그대로
            pair = part in ("와", "과") and re.match(r"^(?:%s)" % allv, re.sub(r"[^가-힣]", "", nxt) or "-")
            if nxt.startswith(("결과표", "결과지")) and not body_pre:
                continue
            part = re.sub(r"^(을|를|은|는|이|가)\1$", r"\1", part)          # '를를'처럼 겹친 조사
            if weak and not (body_pre or _IMG_BODY_RE.match(prev or "-") or part.startswith("상")
                             or nxt.startswith(_IMG_EXAM) or pair or prev.endswith(("와", "과")) and n > 0
                             and re.search(r"(?:CT|MRI|MRA)(?:와|과)$", parts[words[n - 1]])):
                continue
            if not weak and pre and not body_pre and len(pre) > 2:
                continue
            parts[i] = (pre + " " if pre else "") + abbr + part + punct
            break
    return "".join(parts)


# ── 알파벳을 한 글자씩 읽은 약어 (엠씨에이 → MCA) ──
_LETTERS = {
    "A": ("에이", "애이"), "B": ("비", "삐"), "C": ("씨", "시"), "D": ("디",), "E": ("이",), "F": ("에프", "애프", "에푸"),
    "G": ("지", "쥐"), "H": ("에이치", "에이취", "에치", "에취"), "I": ("아이",), "J": ("제이",), "K": ("케이",),
    "L": ("엘", "앨"), "M": ("엠", "앰"), "N": ("엔", "앤"), "O": ("오",), "P": ("피",), "Q": ("큐",),
    "R": ("알", "아르"), "S": ("에스", "애스"), "T": ("티",), "U": ("유",), "V": ("브이", "뷔"),
    "W": ("더블유", "더블류"), "X": ("엑스", "액스"), "Y": ("와이",), "Z": ("제트", "젯"),
}
_SPELL = sorted(((k, v) for v, ks in _LETTERS.items() for k in ks), key=lambda kv: -len(kv[0]))
# 받아쓰기가 흔히 바꿔 적는 읽기: 자주 쓰는 약어와 맞을 때만 쓴다 (예: 디브이치 → DVT, 시오피드 → COPD)
_LETTERS_WEAK = {"D": ("드",), "T": ("치",), "R": ("에르",), "A": ("애",)}
_SPELL_ALL = sorted(_SPELL + [(k, v) for v, ks in _LETTERS_WEAK.items() for k in ks], key=lambda kv: -len(kv[0]))
# 진료 기록에 자주 나오는 약어: 두 글자도 바꾸고, 읽는 법이 여럿일 때 이것을 고른다
KNOWN_ABBR = set("""
MCA ACA PCA ICA ECA CCA VA BA LAD LCX RCA LM SMA IMA SVC IVC CBC LFT RFT CRP ESR DVT PE BUN HBA HBV HCV HIV
ECG EKG EEG EMG ST AF AFL VT VF PSVT COPD UTI URI GI AKI CKD ESRD ICU CCU NICU ER OR IV IM SC PO NPO BP HR RR BT
CPR DNR DM HTN CHF CAD MI CVA TIA ICH SAH SDH EDH IVH GCS NRS VAS PCI CABG PTCA TPN NG PEG PCD ERCP EGD CFS
ABGA ABG TFT ALT AST ALP GGT LDH CK INR PT APTT PLT WBC RBC HB HCT MCV ANC PSA CEA AFP CA ADL ROM OT PT RT
SOB DOE LOC ENT OBGY GS NS OS IM FM EM PMR CS TBI SCI LBP HNP OA RA SLE DKA HHS SIADH ARDS PTE ILD TB
DOA DOD CPAP BIPAP HFNC PRN QD BID TID QID STAT KUB IVP CT MRI MRA PET OPD IPD
""".split()) - {"PC", "AC", "HS", "US", "OS", "OR", "CA", "CS", "EM", "FM", "OT", "RT", "GS", "NS", "IM", "PT", "LM"}
# ↑ 우리말로도 흔히 쓰는 두 글자(피시·에이씨 등)는 빼서 잘못 바꾸지 않는다


def _spell_parses(s, limit=20, table=None):
    """한글 글자들을 알파벳 읽기로 나누는 모든 방법 (최대 limit개)."""
    out = []
    table = table or _SPELL

    def go(i, acc):
        if len(out) >= limit:
            return
        if i == len(s):
            out.append("".join(acc))
            return
        for k, v in table:
            if s.startswith(k, i):
                go(i + len(k), acc + [v])
    go(0, [])
    return out


_ABBR_PART = re.compile(r"(으로|에서|에게|에는|이나|과|와|은|는|이|가|을|를|의|로|에|도|만|상)$")


def spelled(word, medical=False, common=None):
    """'엠씨에이'·'씨알피가' 같은 낱말이 알파벳 약어면 (약어, 뒤 조사), 아니면 None."""
    if not re.fullmatch(r"[가-힣]+", word or ""):
        return None
    tries = [(word, "")]
    m = _ABBR_PART.search(word)
    if m and len(word) > len(m.group(0)):
        tries.insert(0, (word[:m.start()], m.group(0)))
    for stem, tail in tries:
        if common and common(stem) >= 30:
            continue                              # 우리말로 흔한 낱말(비치·이지 등)은 그대로
        known = [p for p in _spell_parses(stem, 40) if p in KNOWN_ABBR]
        if not known:
            known = [p for p in _spell_parses(stem, 40, _SPELL_ALL) if p in KNOWN_ABBR and len(p) >= 3]
        if known:
            return known[0], tail
        parses = _spell_parses(stem)
        if not parses:
            continue
        if not medical:
            continue
        best = min(parses, key=lambda p: (p.count("E"), len(p)))
        if len(best) >= 3 and not (common and common(stem) >= 30):
            return best, tail
    return None


def fix_spelled(text, medical=False):
    """알파벳을 한 글자씩 읽은 약어를 영어 대문자로 바꾸고, 약어 바로 뒤 영어 의학용어(인팍 → infarction)도 바꾼다.
    의학용어 모드가 꺼져 있으면 자주 쓰는 약어(KNOWN_ABBR)만 바꾼다."""
    if not text:
        return text
    try:
        import mywords
        common = mywords.freq
    except Exception:  # noqa: BLE001
        common = None
    try:
        import engterms
        eng = engterms.terms()
    except Exception:  # noqa: BLE001
        eng = None
    # 약어와 영어 용어가 붙어 적힌 것은 먼저 띄운다 (엠씨에이인팍으로 → 엠씨에이 인팍으로)
    if eng is not None:
        def split_one(m):
            w = m.group(0)
            for i in range(len(w) - 2, 1, -1):
                head, rest = w[:i], w[i:]
                r = spelled(head, medical, common)
                if not r or r[1] or r[0] not in KNOWN_ABBR or len(r[0]) < 3:
                    continue
                pm = _ABBR_PART.search(rest)
                stem = rest[:pm.start()] if pm and len(rest) > len(pm.group(0)) + 1 else rest
                if eng.lookup(stem) or eng.lookup(rest):
                    return head + " " + rest
            return w
        text = re.sub(r"[가-힣]{5,}", split_one, text)
    parts = re.split(r"(\s+)", text)
    idx = list(range(0, len(parts), 2))
    n = 0
    changed_at = set()
    while n < len(idx):
        i = idx[n]
        m0 = re.fullmatch(r"([^가-힣]*)([가-힣]+)([^가-힣]*)", parts[i])
        if m0:
            # 띄어 적힌 조각을 이어 본다 ('엠씨 에이' → MCA)
            for k in (3, 2, 1):
                if n + k > len(idx):
                    continue
                seg = [parts[idx[n + t]] for t in range(k)]
                if k > 1 and not all(re.fullmatch(r"[가-힣]+", x) for x in seg[:-1]):
                    continue
                last = re.fullmatch(r"([가-힣]+)([^가-힣]*)", seg[-1]) if k > 1 else None
                if k > 1 and not last:
                    continue
                joined = "".join(seg[:-1]) + (last.group(1) if k > 1 else m0.group(2))
                r = spelled(joined, medical, common)
                if r and (k == 1 or r[0] in KNOWN_ABBR):
                    lead = m0.group(1)
                    trail = last.group(2) if k > 1 else m0.group(3)
                    parts[i] = lead + r[0] + r[1] + trail
                    for t in range(1, k):
                        parts[idx[n + t]] = ""
                        parts[idx[n + t] - 1] = ""
                    changed_at.add(n)
                    n += k - 1
                    break
        n += 1
    # 약어 바로 뒤 한글 발음 영어 용어 (MCA 인팍 → MCA infarction)
    if eng is not None:
        for n in sorted(changed_at):
            j = n + 1
            while j < len(idx) and parts[idx[j]] == "":
                j += 1
            if j >= len(idx):
                continue
            tok = parts[idx[j]]
            mm = re.fullmatch(r"([가-힣]+)([^가-힣]*)", tok)
            if not mm:
                continue
            w = mm.group(1)
            pm = _ABBR_PART.search(w)
            for stem, tail in ((w[:pm.start()], pm.group(0)) if pm and len(w) > len(pm.group(0)) + 1 else (w, ""), (w, "")):
                e = eng.lookup(stem)
                if e:
                    parts[idx[j]] = e + tail + mm.group(2)
                    break
    return "".join(parts)
