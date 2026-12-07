"""개인정보 찾기와 바꿀 내용 만들기."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# ── 항목 ─────────────────────────────────────────────
CATEGORIES = [
    "환자 이름",
    "보호자 이름",
    "당사자 이름",
    "의료인 이름",
    "주민등록번호",
    "생년월일",
    "나이",
    "등록번호",
    "전화번호",
    "주소",
    "이메일",
    "계좌·카드번호",
    "날짜",
    "사건번호",
    "기타 단어",
]
METHODS = ["부분 가림", "전체 가림", "가명", "가리지 않음"]
DEMO_METHOD = "나이·성별로"  # 이름 항목에만 있는 방식
NAME_STYLES = ["홍○동(남/40대)", "환자A(남/40대)", "40대 남성 환자"]


REL_DATE = "경과일로"  # 날짜 항목에만: 가장 이른 날을 D+0으로 둔 경과일(간격은 유지)


def methods_for(category: str) -> list:
    extra = []
    if category in ("환자 이름", "보호자 이름", "당사자 이름"):
        extra = [DEMO_METHOD]
    elif category == "날짜":
        extra = [REL_DATE]
    return METHODS + extra
DEFAULT_METHOD = {"날짜": "가리지 않음", "사건번호": "가리지 않음", "생년월일": "부분 가림", "나이": "부분 가림",
                  "의료인 이름": "가리지 않음", "계좌·카드번호": "전체 가림"}
NAME_CATS = ("환자 이름", "보호자 이름", "당사자 이름", "기타 단어", "의료인 이름")  # 항목을 새로 넣었을 때 기본 방식


def default_method(category: str) -> str:
    return DEFAULT_METHOD.get(category, "전체 가림")
PSEUDO_PREFIX = {
    "환자 이름": "환자",
    "보호자 이름": "보호자",
    "당사자 이름": "당사자",
    "사건번호": "사건",
    "의료인 이름": "의료인",
    "계좌·카드번호": "계좌",
    "생년월일": "생년월일",
    "나이": "나이",
    "주민등록번호": "주민번호",
    "등록번호": "등록번호",
    "전화번호": "연락처",
    "주소": "주소",
    "이메일": "이메일",
    "날짜": "날짜",
    "기타 단어": "기타",
}
VISUAL_KINDS = {"stamp": "도장", "signature": "서명", "barcode": "바코드·QR", "manual": "직접 가림"}

MASK = "○"

# 이름으로 잘못 잡히기 쉬운 말
NAME_STOP = {
    "남", "여", "남자", "여자", "남성", "여성", "미상", "없음", "성별", "나이", "연령", "환자", "보호자",
    "서명", "본인", "관계", "주소", "연락처", "전화", "생년월일", "등록번호", "주민번호", "주민등록",
    "진료과", "병동", "병실", "입원", "외래", "응급", "담당", "주치의", "의사", "간호사", "작성자",
    "기록", "날짜", "일자", "확인", "동의", "해당", "내용", "부", "모", "처", "남편", "아내", "배우자",
    "아들", "딸", "자녀", "형제", "자매", "기타", "직접", "대리인", "신청인", "환자명", "성명",
    "이름", "한글", "영문", "주민", "번호", "보호자명", "가족", "친척", "지인", "미기재", "불명",
    "병원", "측", "회사", "법인", "주식회사", "학교법인", "재단법인", "의료법인", "사단법인", "대한민국", "법무법인", "법률사무소", "면허", "면허번호", "소견", "소견서", "진찰", "진료", "서명", "확인", "판독", "검사", "처방", "기록", "소송", "소송대리인", "대리인", "변호사", "들", "등", "외", "본인",
}

_PROVINCES = (
    "서울특별시|서울시|서울|부산광역시|부산시|부산|대구광역시|대구시|대구|인천광역시|인천시|인천|"
    "광주광역시|광주시|대전광역시|대전시|대전|울산광역시|울산시|울산|세종특별자치시|세종시|세종|"
    "경기도|경기|강원특별자치도|강원도|강원|충청북도|충북|충청남도|충남|전북특별자치도|전라북도|전북|"
    "전라남도|전남|경상북도|경북|경상남도|경남|제주특별자치도|제주도|제주"
)

RE_NAME_LABEL = re.compile(
    r"(?:환\s*자\s*(?:성\s*명|이\s*름|명)|환\s*자\s*[:：]|(?<![가-힣])(?<![가-힣] )(?:성\s*명(?:\s*\(\s*한\s*글\s*\))?|이\s*름)|"
    r"수\s*진\s*자(?:\s*명)?|피\s*보\s*험\s*자(?:\s*명)?|피\s*검\s*자(?:\s*명)?|"
    r"(?:Pt\.?|Patient)\s*Name|PATIENT\s*NAME|Name)"
    r"[ \t:：\)\]]*"
    r"(?P<v>[가-힣]{2,4}(?![가-힣])|[가-힣](?: [가-힣]){1,3}(?![가-힣])|[A-Z][A-Za-z]+(?:,? [A-Z][A-Za-z]+){1,3})"
)
_LATIN_STOP = {"DOB", "AGE", "SEX", "ID", "MRN", "NO", "DATE", "BIRTH", "M", "F"}
# 의무기록 머리글: '12345678 홍길동 (M/45)', '홍길동 남/45세', '홍길동 F/67'
RE_HEADER_ID_NAME = re.compile(
    r"(?<![\d\-])(?P<id>[A-Za-z]?\d{6,10})[ \t,/|]+(?P<v>[가-힣]{2,4})(?![가-힣])[ \t]*[(\[]?[ \t]*(?:[MF남여]|남자|여자)[ \t]*[/,][ \t]*\d{1,3}"
)
RE_NAME_SEXAGE = re.compile(
    r"(?<![가-힣])(?P<v>[가-힣]{2,4})[ \t]*[(\[][ \t]*(?:[MF남여]|남자|여자)[ \t]*[/,][ \t]*\d{1,3}[ \t]*(?:세|Y|y)?[ \t]*[)\]]"
    r"|(?<![가-힣])(?P<w>[가-힣]{2,4})[ \t]+(?:[MF]|남|여)\s*/\s*\d{1,3}(?:세|Y)?(?![\d가-힣])"
)
RE_BIRTH = re.compile(
    r"(?:생\s*년\s*월\s*일|생\s*일|D\.?\s*O\.?\s*B\.?|Birth\s*(?:Date|day)?|Date\s*of\s*Birth)[ \t:：\)\]]*"
    r"(?P<v>(?:19|20)\d{2}\s*(?:[./\-]|년)\s*(?:0?[1-9]|1[0-2])\s*(?:[./\-]|월)\s*(?:0?[1-9]|[12]\d|3[01])(?:\s*일)?"
    r"|(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])|\d{2}[./](?:0[1-9]|1[0-2])[./](?:0[1-9]|[12]\d|3[01]))",
    re.IGNORECASE,
)
# 의료진(가리지 않을 이름)
RE_STAFF = re.compile(
    r"(?:주\s*치\s*의|담\s*당\s*의(?:\s*사)?|진\s*료\s*의|집\s*도\s*의|마\s*취\s*의|판\s*독\s*의|처\s*방\s*의|"
    r"작\s*성\s*자|기\s*록\s*자|확\s*인\s*자|검\s*사\s*자|담\s*당\s*간\s*호\s*사|간\s*호\s*사|전\s*공\s*의|"
    r"의\s*사|교\s*수|감\s*정\s*의(?:\s*사)?|Dr\.?|R\.?N\.?|M\.?D\.?)[ \t:：\)\]]*"
    r"(?P<v>[가-힣]{2,4}(?![가-힣])|[가-힣](?: [가-힣]){1,3}(?![가-힣]))"
    r"|(?<![가-힣])(?P<w>[가-힣]{2,4})\s*(?:교수|전공의|간호사|선생님|원장|과장|레지던트|인턴)(?![가-힣])"
)
RE_GUARD_LABEL = re.compile(
    r"(?:법\s*정\s*대\s*리\s*인|보\s*호\s*자|대\s*리\s*인)(?:\s*(?:성\s*명|이\s*름|명))?"
    r"(?:\s*\([^)]{0,6}\))?[ \t:：\)\]]*"
    r"(?P<v>[가-힣]{2,4}(?![가-힣])|[가-힣](?: [가-힣]){1,3}(?![가-힣]))"
)
# 법원·수사기관 서류의 당사자: 원고·피고·신청인·고소인·피의자 등 (故/망 표시 허용)
RE_PARTY = re.compile(
    r"(?<![가-힣])(?:원\s?고|피\s?고|신\s?청\s?인|피\s?신\s?청\s?인|채\s?권\s?자|채\s?무\s?자|사\s?건\s?본\s?인|"
    r"고\s?소\s?인|피\s?고\s?소\s?인|고\s?발\s?인|피\s?고\s?발\s?인|피\s?의\s?자|피\s?해\s?자|망\s?인|"
    r"원\s?고\s?[123]|피\s?고\s?[123])"
    r"(?:\s*\(?(?:성\s*명|이\s*름)\)?)?[ \t:：]+(?:(?:고|망|故|亡)\s+)?"
    r"(?P<v>[가-힣]{2,4}(?![가-힣])|[가-힣](?: [가-힣]){1,3}(?![가-힣]))"
)
RE_LATIN_AFTER = re.compile(r"\(\s*(?P<v>[A-Z][A-Za-z]+(?:[ ,.'-]+[A-Za-z]+){0,4})\s*\)")
RE_NAME_LATIN = re.compile(r"(?<![가-힣])(?P<k>[가-힣]{2,4})\s?\(\s*(?P<e>[A-Z]{2,}(?:[ ,.'-]+[A-Z]{2,}){1,3})\s*\)")
RE_CASE = re.compile(r"(?<![\d가-힣])(?P<v>(?:19|20)\d{2}\s?[가-힣]{1,4}\s?\d{1,7})(?![\d])")
RE_RRN = re.compile(
    r"(?<![\d])(\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01]))\s?[-–‐]?\s?([1-8])(\d{6})(?![\d])"
)
RE_REGNO = re.compile(
    r"(?:(?:건\s*강\s*)?보\s*험\s*증\s*번\s*호|증\s*번\s*호|면\s*허\s*번\s*호|등\s*록\s*번\s*호|환\s*자\s*번\s*호|병\s*록\s*번\s*호|차\s*트\s*번\s*호|진\s*료\s*번\s*호|"
    r"의\s*무\s*기\s*록\s*번\s*호|환\s*자\s*I\s*D|등\s*록\s*No\.?|Pt\.?\s*No\.?|MRN|Chart\s*No\.?)"
    r"[ \t:：.#\)\]]*(?P<v>[A-Za-z]{0,2}\d[\d\-]{3,14}\d)",
    re.IGNORECASE,
)
RE_PHONE = re.compile(
    r"(?<![\d\-])(?P<v>(?:\(?0(?:1[016789]|2|3[1-3]|4[1-4]|5[1-5]|6[1-4]|70|50\d)\)?)[\-.\s)]{0,2}\d{3,4}[\-.\s]\d{4}"
    r"|01[016789]\d{7,8})(?![\d])"
)
RE_CARD = re.compile(r"(?<![\d\-])(?P<v>\d{4}[\- ]\d{4}[\- ]\d{4}[\- ]\d{3,4})(?![\d\-])")
RE_ACCOUNT = re.compile(
    r"(?:계\s*좌(?:\s*번\s*호)?|입\s*금\s*계\s*좌|환\s*불\s*계\s*좌|(?:은행|농협|국민|신한|우리|하나|기업|우체국|새마을|신협|수협|카카오|토스|케이뱅크)\s*)"
    r"[ \t:：]*(?P<v>\d[\d\-]{8,20}\d)"
)
# 희귀·유전질환 등 특이정보(경고만)
RE_SPECIAL = re.compile(
    r"희귀\s*질환|희귀\s*난치|극희귀|산정\s*특례|유전\s*(?:질환|자\s*검사|자\s*변이)|염색체\s*이상|"
    r"(?<![A-Za-z0-9])V\d{3}(?![0-9])|(?:BRCA[12]|HLA-[A-Z]\*?\d*)"
)
RE_EMAIL = re.compile(r"(?P<v>[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})")
RE_ADDR_LABEL = re.compile(
    r"(?:현\s*주\s*소|주\s*소\s*지|주\s*소|거\s*주\s*지|실\s*거\s*주\s*지)[ \t:：\)\]]*"
    r"(?P<v>[^\n]{4,90}?)(?=\s{2,}|\t|\n|$|\s*(?:전\s*화|연\s*락\s*처|휴\s*대|TEL|Tel|우\s*편))"
)
RE_ADDR_FREE = re.compile(
    rf"(?P<v>(?:{_PROVINCES})\s?[가-힣]*\s+[가-힣]+(?:시|군|구)\s+[^\n\t]{{2,70}}?)"
    r"(?=\s{2,}|\t|\n|$|\s*(?:전\s*화|연\s*락\s*처|휴\s*대|TEL|Tel))"
)
RE_ADDR_OK = re.compile(r"(?:로|길|동|읍|면|리|가)\s*\d")


@dataclass
class Finding:
    category: str
    value: str
    source: str = "자동"  # 자동 / 단어장 / 직접
    enabled: bool = True
    counts: dict = field(default_factory=dict)  # 파일 경로 → 횟수
    excluded: bool = False  # 제외 대상(가리지 않음)
    excl: str = ""  # 제외 구분: 늘 제외 / 이번만
    excl_note: str = ""  # 제외 사유·메모
    sex: str = ""  # 남 / 여 / "" (모름)
    age: int | None = None  # 나이(만)
    demo_src: str = ""  # 자동 / 직접

    @property
    def masked(self):
        return self.enabled and not self.excluded

    @property
    def key(self):
        return (self.category, self.value)

    @property
    def total(self):
        return sum(self.counts.values())


def _clean_name(v: str) -> str | None:
    v = v.strip()
    compact = v.replace(" ", "")
    if len(compact) >= 3 and compact[-1] in "님씨군양":
        compact = compact[:-1]
        v = compact
    if len(compact) < 2 or compact in NAME_STOP:
        return None
    if any(compact.startswith(s) and len(s) >= 2 for s in ("환자", "보호자", "등록", "주민", "생년")):
        return None
    return v


RE_DATE = re.compile(
    r"(?<![\d.\-/])(?P<v>(?:19|20)\d{2}\s*(?:[./\-]|년)\s*(?:0?[1-9]|1[0-2])\s*(?:[./\-]|월)\s*"
    r"(?:0?[1-9]|[12]\d|3[01])(?:\s*일)?)(?![\d])"
)


def _trim_addr(v: str) -> str | None:
    v = v.strip(" ,:;·")
    if len(v) < 6 or not RE_ADDR_OK.search(v):
        return None
    return v


def detect_text(text: str, rules=None) -> list[tuple[str, str]]:
    """글에서 (항목, 값) 목록을 찾는다. rules: 사용자가 가르친 규칙(compile_rules 결과)"""
    out: list[tuple[str, str]] = []
    for cat, rx in rules or []:
        for m in rx.finditer(text):
            v = m.group("v").strip()
            if cat in NAME_CATS[:3]:
                v = _clean_name(v) if re.search(r"[가-힣]", v) else v
            if v:
                out.append((cat, v))
    for m in RE_NAME_LABEL.finditer(text):
        v = m.group("v")
        if re.search(r"[가-힣]", v):
            v = _clean_name(v)
        else:
            v = re.sub(r"(?:,? (?:" + "|".join(_LATIN_STOP) + r"))+$", "", v.strip(), flags=re.I)
            v = v if len(v.replace(",", " ").split()) >= 2 else None
        if v and v.upper() not in ("NAME", "PATIENT"):
            out.append(("환자 이름", v))
    for m in RE_HEADER_ID_NAME.finditer(text):
        v = _clean_name(m.group("v"))
        if v:
            out.append(("환자 이름", v))
            out.append(("등록번호", m.group("id")))
            sm = RE_SEXAGE_NEAR.search(text, m.end("v"), m.end() + 6)
            if sm:
                out.append(("나이", sm.group(0).strip(" ([")))
    for m in RE_NAME_SEXAGE.finditer(text):
        name = m.group("v") or m.group("w")
        v = _clean_name(name)
        if v:
            out.append(("환자 이름", v))
            sm = RE_SEXAGE_NEAR.search(text, m.start() + len(name), m.end() + 2)
            if sm:
                out.append(("나이", sm.group(0).strip(" ([")))
    for m in RE_AGE_LABEL.finditer(text):
        out.append(("나이", m.group(0)[m.start("a") - m.start():].strip()))
    for m in RE_BIRTH.finditer(text):
        out.append(("생년월일", m.group("v").strip()))
    for cat, rx in (("보호자 이름", RE_GUARD_LABEL), ("당사자 이름", RE_PARTY)):
        for m in rx.finditer(text):
            v = _clean_name(m.group("v"))
            if not v:
                continue
            out.append((cat, v))
            lm = RE_LATIN_AFTER.match(text, m.end())  # 홍길동(HONG GILDONG)
            if lm:
                out.append((cat, lm.group("v").strip()))
    for m in RE_NAME_LATIN.finditer(text):  # 홍길동(HONG GILDONG)처럼 한글 이름 뒤 로마자 이름
        v = _clean_name(m.group("k"))
        if v:
            out.append(("당사자 이름", v))
            out.append(("당사자 이름", m.group("e").strip()))
    for m in RE_CASE.finditer(text):
        out.append(("사건번호", m.group("v")))
    for m in RE_RRN.finditer(text):
        out.append(("주민등록번호", m.group(0)))
    for m in RE_REGNO.finditer(text):
        v = m.group("v")
        if RE_RRN.fullmatch(v):
            continue
        out.append(("등록번호", v))
    for m in RE_PHONE.finditer(text):
        v = m.group("v").strip()
        if v.startswith("(") and ")" not in v[:5]:
            v = v[1:]  # '법무법인(032-…' 의 여는 괄호는 번호가 아님
        if RE_RRN.fullmatch(v):
            continue
        out.append(("전화번호", v))
    for m in RE_DATE.finditer(text):
        out.append(("날짜", m.group("v").strip()))
    for rx in (RE_CARD, RE_ACCOUNT):
        for m in rx.finditer(text):
            v = m.group("v")
            if not RE_RRN.fullmatch(v):
                out.append(("계좌·카드번호", v))
    for m in RE_STAFF.finditer(text):  # 주치의·간호사·작성자 등 의료인 이름
        v = m.group("v") or m.group("w")
        v = _clean_name(v) if v else None
        if v:
            out.append(("의료인 이름", v))
    for m in RE_EMAIL.finditer(text):
        out.append(("이메일", m.group("v")))
    for rx in (RE_ADDR_LABEL, RE_ADDR_FREE):
        for m in rx.finditer(text):
            v = _trim_addr(m.group("v"))
            if v:
                out.append(("주소", v))
    return out


VALUE_SHAPES = {
    "이름": r"[가-힣]{2,4}(?![가-힣])|[가-힣](?: [가-힣]){1,3}(?![가-힣])|[A-Z][A-Za-z]+(?:[ ,]+[A-Z][A-Za-z]+){0,3}",
    "번호": r"[A-Za-z]{0,3}\d[\d\-]{2,24}\d",
    "날짜": r"(?:19|20)\d{2}\s*(?:[./\-]|년)\s*\d{1,2}\s*(?:[./\-]|월)\s*\d{1,2}(?:\s*일)?|(?:19|20)\d{6}",
    "줄 끝까지": r"[^\n\t]{1,80}?(?=\s{2,}|\t|\n|$)",
}


def compile_rules(rules) -> list:
    """[[이름표, 항목, 값 모양, 메모]] → [(항목, 정규식)]"""
    out = []
    for r in rules or []:
        label, cat, shape = (r + ["", "", ""])[:3]
        lab = compact(label)
        if not lab or cat not in CATEGORIES:
            continue
        pat = r"\s*".join(re.escape(ch) for ch in lab)
        val = VALUE_SHAPES.get(shape, VALUE_SHAPES["줄 끝까지"])
        try:
            out.append((cat, re.compile(pat + r"[ \t:：.#\)\]]*(?P<v>" + val + ")")))
        except re.error:
            continue
    return out


RE_SEXAGE_NEAR = re.compile(r"[(\[]?[ \t]*(?P<s>[MF남여]|남자|여자|male|female)[ \t]*[/,][ \t]*(?P<a>\d{1,3})[ \t]*(?:세|Y|y)?", re.I)
RE_SEX_LABEL = re.compile(r"(?:성\s*별|Sex|Gender)[ \t:：]*(?P<s>남자?|여자?|M(?:ale)?|F(?:emale)?)\b", re.I)
RE_AGE_LABEL = re.compile(r"(?:나\s*이|연\s*령|Age)[ \t:：]*(?:만[ \t]*)?(?P<a>\d{1,3})\s*(?:세|Y|y)?", re.I)
RE_ANY_YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})\s*(?:[./\-]|년)\s*\d{1,2}\s*(?:[./\-]|월)\s*\d{1,2}")


def _sex_word(v: str) -> str:
    v = v.lower()
    return "남" if v.startswith(("m", "남")) else "여" if v.startswith(("f", "여")) else ""


def _from_rrn(v: str, ref_year: int):
    d = re.sub(r"\D", "", v)
    if len(d) < 7:
        return "", None
    yy, g = int(d[:2]), int(d[6])
    century = 1800 if g in (9, 0) else 1900 if g in (1, 2, 5, 6) else 2000
    sex = "남" if g % 2 == 1 else "여"
    return sex, max(ref_year - (century + yy), 0)


def demographics(text: str) -> dict:
    """이름(띄어쓰기 없앤 것) → (성별, 나이). 기록 머리글·성별/나이 칸·주민번호·생년월일에서 찾는다."""
    years = [int(y) for y in RE_ANY_YEAR.findall(text)]
    recent = [y for y in years if y >= 2000]
    import datetime as _dt

    ref = max(recent) if recent else _dt.date.today().year  # 기록 날짜가 있으면 그해 기준 나이
    out: dict = {}

    def put(name, sex, age, strong=False):
        k = compact(name)
        if not k:
            return
        s0, a0 = out.get(k, ("", None))
        if strong or not s0:
            s0 = sex or s0
        if strong or a0 is None:
            a0 = age if age is not None else a0
        out[k] = (s0, a0)

    for m in RE_HEADER_ID_NAME.finditer(text):
        sm = RE_SEXAGE_NEAR.search(text, m.end("v"), m.end() + 4)
        if sm:
            put(m.group("v"), _sex_word(sm.group("s")), int(sm.group("a")), True)
    for m in RE_NAME_SEXAGE.finditer(text):
        name = m.group("v") or m.group("w")
        sm = RE_SEXAGE_NEAR.search(text, m.start() + len(name), m.end() + 2)
        if sm:
            put(name, _sex_word(sm.group("s")), int(sm.group("a")), True)
    # 이름표 둘레(같은 줄과 다음 몇 줄)에서 성별·나이·주민번호·생년월일
    for rx in (RE_NAME_LABEL, RE_PARTY):
        for m in rx.finditer(text):
            name = _clean_name(m.group("v")) if re.search(r"[가-힣]", m.group("v")) else None
            if not name:
                continue
            win = text[m.end(): m.end() + 260]
            sex, age = "", None
            sm = RE_SEXAGE_NEAR.search(win)
            if sm and sm.start() < 40:
                sex, age = _sex_word(sm.group("s")), int(sm.group("a"))
            lm = RE_SEX_LABEL.search(win)
            if lm and not sex:
                sex = _sex_word(lm.group("s"))
            am = RE_AGE_LABEL.search(win)
            if am and age is None:
                age = int(am.group("a"))
            rm = RE_RRN.search(win)
            if rm and (not sex or age is None):
                s2, a2 = _from_rrn(rm.group(0), ref)
                sex, age = sex or s2, age if age is not None else a2
            bm = RE_BIRTH.search(win)
            if bm and age is None:
                y = re.match(r"\d{2,4}", bm.group("v")).group(0)
                y = int(y) if len(y) == 4 else (1900 + int(y) if int(y) > ref % 100 else 2000 + int(y))
                age = max(ref - y, 0)
            if sex or age is not None:
                put(name, sex, age)
    return out


def age_band(age) -> str:
    if age is None:
        return ""
    if age < 10:
        return "10세 미만"
    return f"{min(age // 10 * 10, 90)}대" + (" 이상" if age >= 100 else "")


def staff_names(text: str) -> set:
    """주치의·간호사·작성자처럼 의료진으로 적힌 이름"""
    out = set()
    for m in RE_STAFF.finditer(text):
        v = m.group("v") or m.group("w")
        v = _clean_name(v) if v else None
        if v:
            out.add(compact(v))
    return out


_COURT_WORDS = ("법원", "촉탁", "감정인", "감정서", "원고", "피고", "사건", "재판", "판사", "소송", "귀하", "회신",
                "송달", "전자소송", "검찰", "경찰서", "수사", "사실조회", "문서제출", "주의사항", "당사자", "변호사",
                "감정료", "공문", "수신", "발신", "시행", "붙임")
_MED_WORDS = ("등록번호", "환자번호", "진료과", "주치의", "병동", "병실", "입원", "퇴원", "경과기록", "간호기록", "처방",
              "투약", "진단", "수술", "마취", "검사", "판독", "주호소", "현병력", "과거력", "활력", "혈압", "맥박", "체온",
              "호흡", "의식", "Impression", "Plan", "Progress", "Order", "Vital", "BP", "HR", "BT", "RR", "SpO2", "mg",
              "mL", "CT", "MRI", "Lab", "외래", "응급", "기록지", "의무기록", "진료기록", "소견", "증상", "치료")


def classify_page(text: str) -> str:
    """쪽 하나의 글로 종류를 어림한다: 의무기록 / 법원·기관 서류 / 기타"""
    t = text or ""
    ct = compact(t)
    court = sum(ct.count(w) for w in _COURT_WORDS)
    med = sum(t.count(w) if w.isascii() else ct.count(w) for w in _MED_WORDS)
    if court >= 3 and court > med * 1.5:
        return "법원·기관 서류"
    if med >= 2 or len(ct) < 30:
        return "의무기록"
    return "기타"


def compact(s: str) -> str:
    return re.sub(r"\s+", "", s)


def count_in(text: str, value: str) -> int:
    if not value:
        return 0
    n = text.count(value)
    if n == 0 and " " in value:
        n = compact(text).count(compact(value))
    return n


# ── 바꿀 내용 만들기 ─────────────────────────────────
def _partial(category: str, v: str) -> str:
    c = compact(v)
    if category in ("환자 이름", "보호자 이름", "당사자 이름"):
        if len(c) == 2:
            return c[0] + MASK
        return c[0] + MASK * (len(c) - 2) + c[-1]
    if category == "주민등록번호":
        d = re.sub(r"\D", "", v)
        return f"{d[:6]}-{d[6]}******" if len(d) >= 7 else "*" * len(v)
    if category == "등록번호":
        return c[:2] + "*" * max(len(c) - 2, 3)
    if category == "전화번호":
        parts = re.split(r"([\-.\s)]+)", v)
        nums = [i for i, p in enumerate(parts) if p and p.strip("()").isdigit()]
        if len(nums) >= 3:
            i = nums[1]
            parts[i] = "*" * len(parts[i])
            return "".join(parts)
        d = re.sub(r"\D", "", v)
        return d[:3] + "-****-" + d[-4:]
    if category == "주소":
        toks = v.split()
        keep = []
        for t in toks:
            keep.append(t)
            if re.search(r"(시|군|구)$", t) and len(keep) >= 2:
                break
        return " ".join(keep) + " " + MASK * 3
    if category in ("날짜", "생년월일"):
        return _date_mask(v, keep_year=True)  # 연도만 남김
    if category == "나이":  # M/45 → M/40대, 45세 → 40대
        return re.sub(r"(\d{1,3})\s*(?:세|Y|y)?", lambda m: age_band(int(m.group(1))), v, count=1)
    if category == "이메일":
        local, _, dom = v.partition("@")
        return local[:2] + "***@" + dom
    # 기타 단어
    if len(c) <= 2:
        return c[0] + MASK * (len(c) - 1)
    return c[0] + MASK * (len(c) - 2) + c[-1]


def _date_key(v: str) -> str:
    """같은 날을 다르게 적어도(2024-08-14, 2024년 8월 14일) 같은 가명이 되게 한다."""
    nums = re.findall(r"\d+", v)
    if len(nums) >= 3:
        return f"{int(nums[0]):04d}{int(nums[1]):02d}{int(nums[2]):02d}"
    return compact(v)


def _date_mask(v: str, keep_year: bool) -> str:
    out, n = [], 0
    for ch in v:
        if ch.isdigit():
            n += 1
            out.append(ch if keep_year and n <= 4 else ("○" if keep_year else "*"))
        else:
            out.append(ch)
    return "".join(out)


def _full(category: str, v: str) -> str:
    if category == "주민등록번호":
        return "******-*******"
    if category in ("날짜", "생년월일"):
        return _date_mask(v, keep_year=False)
    if category == "나이":
        return re.sub(r"\d", "*", v)
    if category == "전화번호":
        return "***-****-****"
    if category == "주소":
        return "[주소 삭제]"
    if category == "이메일":
        return "[이메일 삭제]"
    return "●" * max(len(compact(v)), 2)


def _letters(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def demo_text(f: Finding, style: str, letter: str) -> str:
    """이름 대신 넣을 글: 홍○동(남/40대) · 환자A(남/40대) · 40대 남성 환자"""
    word = PSEUDO_PREFIX.get(f.category, "환자")
    band = age_band(f.age)
    info = "/".join(x for x in (f.sex, band) if x)
    if style == NAME_STYLES[2]:
        sexw = {"남": "남성", "여": "여성"}.get(f.sex, "")
        return " ".join(x for x in (band, sexw, word) if x)
    head = word + letter if style == NAME_STYLES[1] else _partial(f.category, f.value)
    return f"{head}({info})" if info else head


def _parse_date(v: str):
    import datetime as _dt

    nums = re.findall(r"\d+", v)
    if len(nums) >= 3:
        try:
            return _dt.date(int(nums[0]), int(nums[1]), int(nums[2]))
        except ValueError:
            return None
    if len(nums) == 1 and len(nums[0]) == 8:
        try:
            return _dt.date(int(nums[0][:4]), int(nums[0][4:6]), int(nums[0][6:]))
        except ValueError:
            return None
    return None


def build_mapping(findings: list[Finding], methods: dict[str, str], name_style: str = NAME_STYLES[0]) -> dict:
    """값 → (바뀔 내용, 항목, 방식). 같은 값은 늘 같은 가명이 된다."""
    mapping: dict[str, tuple[str, str, str]] = {}
    pseudo_idx: dict[str, dict[str, int]] = {}
    # 경과일 기준일: 처리하는 날짜 가운데 가장 이른 날
    days = [_parse_date(f.value) for f in findings if f.category == "날짜" and f.masked]
    days = [d for d in days if d]
    d0 = min(days) if days else None
    for f in findings:
        if not f.masked:
            continue
        m = methods.get(f.category) or default_method(f.category)
        if m == "가리지 않음":
            continue
        if m == REL_DATE and f.category == "날짜":
            d = _parse_date(f.value)
            rep = f"D+{(d - d0).days}" if d and d0 else _date_mask(f.value, keep_year=False)
        elif m == DEMO_METHOD and f.category in ("환자 이름", "보호자 이름", "당사자 이름"):
            book = pseudo_idx.setdefault(f.category, {})
            book.setdefault(compact(f.value), len(book))
            rep = demo_text(f, name_style, _letters(book[compact(f.value)]))
        elif m == "부분 가림":
            rep = _partial(f.category, f.value)
        elif m == "가명":
            book = pseudo_idx.setdefault(f.category, {})
            key = _date_key(f.value) if f.category in ("날짜", "생년월일") else compact(f.value)
            if key not in book:
                book[key] = len(book)
            i = book[key]
            pre = PSEUDO_PREFIX[f.category]
            if f.category in ("환자 이름", "보호자 이름", "당사자 이름"):
                rep = pre + _letters(i)
            else:
                rep = f"[{pre}-{i + 1}]"
        else:
            rep = _full(f.category, f.value)
        mapping[f.value] = (rep, f.category, m)
        if " " in f.value and compact(f.value) not in mapping:
            mapping[compact(f.value)] = (rep, f.category, m)
    return mapping


def replace_text(text: str, mapping: dict) -> tuple[str, int]:
    """긴 값부터 바꾼다. (바뀐 글, 바꾼 횟수)"""
    spans = find_spans(text, mapping)
    if not spans:
        return text, 0
    out, pos = [], 0
    for s, e, rep in spans:
        out.append(text[pos:s])
        out.append(rep)
        pos = e
    out.append(text[pos:])
    return "".join(out), len(spans)


def find_spans(text: str, mapping: dict) -> list[tuple[int, int, str]]:
    keys = sorted((k for k in mapping if k), key=len, reverse=True)
    if not keys or not text:
        return []
    taken = [False] * len(text)
    spans = []
    for k in keys:
        start = 0
        while True:
            i = text.find(k, start)
            if i < 0:
                break
            j = i + len(k)
            if not any(taken[i:j]):
                for x in range(i, j):
                    taken[x] = True
                spans.append((i, j, mapping[k][0]))
            start = i + 1
    spans.sort()
    return spans


class Collector:
    """여러 파일에서 찾은 값을 모은다(이름 전체 추적 포함)."""

    def __init__(self, always_words: list[tuple[str, str]], exclusions: list, rules=None, staff_exclude=False):
        """exclusions: [항목 또는 '전체', 값, 메모] 목록 (예전 형식인 글자 목록도 받음)
        rules: 사용자가 가르친 규칙 [[이름표, 항목, 값 모양, 메모]] / staff_exclude: 의료진 이름은 가리지 않음"""
        self.always = always_words
        self.rules = compile_rules(rules)
        self.staff_exclude = staff_exclude  # (예전 설정, 지금은 '의료인 이름' 항목의 처리 방식으로 정함)
        self.special: dict = {}  # 희귀·유전질환 등 특이정보 낱말 → {파일: 횟수}
        self.excl = []
        for e in exclusions or []:
            if isinstance(e, str):
                e = ["전체", e, ""]
            cat, val = e[0], e[1]
            note = e[2] if len(e) > 2 else ""
            if compact(val):
                self.excl.append((cat, compact(val), note))
        self.items: dict[tuple, Finding] = {}
        self.texts: dict[str, str] = {}

    def exclusion_of(self, category: str, v: str):
        """늘 제외 목록에 걸리면 메모(빈 글자일 수 있음)를, 아니면 None"""
        cv = compact(v)
        for cat, w, note in self.excl:
            if cat not in ("전체", category):
                continue
            if w == cv or w in cv:
                return note
        return None

    def _mark(self, f: Finding):
        note = self.exclusion_of(f.category, f.value)
        if note is not None and f.excl != "이번만":
            f.excluded, f.excl, f.excl_note = True, "늘 제외", note
        return f

    def add_text(self, path: str, text: str):
        self.texts[path] = self.texts.get(path, "") + "\n" + text
        for m in RE_SPECIAL.finditer(text):
            k = m.group(0)
            self.special.setdefault(k, {})
            self.special[k][path] = self.special[k].get(path, 0) + 1
        for cat, v in detect_text(text, self.rules):
            self._mark(self.items.setdefault((cat, v), Finding(cat, v, "자동")))
        for cat, w in self.always:
            if w and count_in(text, w):
                self.items.setdefault((cat, w), Finding(cat, w, "단어장"))

    def add_manual(self, category: str, value: str):
        f = self.items.get((category, value))
        if not f:
            f = Finding(category, value, "직접")
            self.items[(category, value)] = f
        self.recount()
        return f

    def recount(self):
        for f in self.items.values():
            f.counts = {}
            for p, t in self.texts.items():
                n = count_in(t, f.value)
                if n:
                    f.counts[p] = n
        # 이름 전체 추적: '성명' 칸에서 찾은 이름을 모든 파일의 본문에서 다시 센다

    def findings(self) -> list[Finding]:
        self.recount()
        order = {c: i for i, c in enumerate(CATEGORIES)}
        items = [f for f in self.items.values() if f.total > 0]
        # 같은 값이 여러 항목으로 잡히면 우선순위가 높은 항목만 남김
        best: dict[str, Finding] = {}
        for f in sorted(items, key=lambda f: order.get(f.category, 99)):
            best.setdefault(f.value, f)
        res = list(best.values())
        demo: dict = {}
        for t in self.texts.values():
            for k, v in demographics(t).items():
                demo.setdefault(k, v)
        for f in res:
            if f.category in NAME_CATS and f.demo_src != "직접":
                s, a = demo.get(compact(f.value), ("", None))
                if s or a is not None:
                    f.sex, f.age, f.demo_src = s, a, "자동"
        res.sort(key=lambda f: (order.get(f.category, 99), -f.total, f.value))
        return res
