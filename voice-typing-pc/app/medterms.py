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
            rules.append((re.compile(r"(?<![가-힣])(?:%s)" % body), abbr))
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
        s = diseases().fix(s)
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
