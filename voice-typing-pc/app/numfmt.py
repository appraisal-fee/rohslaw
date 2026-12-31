"""날짜·숫자 정리: 말로 한 날짜·금액·전화번호·수를 숫자로 바꾼다.

  이천이십육 년 십이월 오일 → 2026. 12. 5.     20261205 → 2026. 12. 5. (고른 날짜 꼴로)
  삼만 오천 원 → 35,000원                        공일공 일이삼사 오육칠팔 → 010-1234-5678
  삼십 분 → 30분, 칠십 프로 → 70%
"""
import datetime
import re

DIG = {"영": 0, "공": 0, "일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "륙": 6, "칠": 7, "팔": 8, "구": 9}
SMALL = {"십": 10, "백": 100, "천": 1000}
BIG = {"만": 10 ** 4, "억": 10 ** 8}

FORMATS = (("korean", "2026년 12월 5일"), ("dot", "2026. 12. 5."), ("dash", "2026-12-05"), ("compact", "2026.12.05"))

_C = "0-9영일이삼사오육륙칠팔구십백천만억"
# 숫자 한 덩이: '삼만 오천'처럼 만·억 뒤에서 한 번 띄어 말한 것까지
NUM = r"(?:[%s]+[만억]\s)?[%s]+" % (_C, _C)
_LEFT = r"(?<![가-힣0-9])"


def parse_num(s):
    """'이천이십육' → 2026, '3만5천' → 35000. 수가 아니면 None."""
    s = (s or "").replace(" ", "").replace(",", "")
    if not s:
        return None
    if s.isdigit():
        return int(s)
    total = section = 0
    cur = None
    i = 0
    while i < len(s):
        c = s[i]
        if c.isdigit():
            j = i
            while j < len(s) and s[j].isdigit():
                j += 1
            if cur is not None:
                return None
            cur = int(s[i:j])
            i = j
            continue
        if c in DIG:
            if cur is not None:
                return None
            cur = DIG[c]
        elif c in SMALL:
            section += (1 if cur is None else cur) * SMALL[c]
            cur = None
        elif c in BIG:
            section += cur or 0
            cur = None
            total += (section or 1) * BIG[c]
            section = 0
        else:
            return None
        i += 1
    return total + section + (cur or 0)


def fmt_date(y, m, d, style):
    if style == "dot":
        return "%d. %d. %d." % (y, m, d)
    if style == "dash":
        return "%04d-%02d-%02d" % (y, m, d)
    if style == "compact":
        return "%04d.%02d.%02d" % (y, m, d)
    return "%d년 %d월 %d일" % (y, m, d)


def _valid(y, m, d):
    try:
        datetime.date(y, m, d)
        return 1900 <= y <= 2100
    except ValueError:
        return False


_MONTH = r"(유|시|%s)" % NUM
_FULL = re.compile(_LEFT + r"(%s)\s?년\s?%s\s?월\s?(%s)\s?일" % (NUM, _MONTH, NUM))
_MD = re.compile(_LEFT + r"%s\s?월\s?(%s)\s?일" % (_MONTH, NUM))
_EIGHT = re.compile(r"(?<![\d.\-/])((?:19|20)\d{2})(\d{2})(\d{2})(?![\d])")
_KDIG = "공영일이삼사오육칠팔구"
_PHONE_K = re.compile(r"(?<![가-힣])([공영][%s]{1,3})[\s-]([%s]{3,4})[\s-]([%s]{4})(?![%s])" % (_KDIG, _KDIG, _KDIG, _KDIG))
_PHONE_D = re.compile(r"(?<![\d-])(0\d{1,2})[\s.]?(\d{3,4})[\s.]?(\d{4})(?![\d])")
_UNITS = ("원|년|개월|주|회|차|층|호|명|개|번|세|분|초|시간|퍼센트|프로|밀리그램|킬로그램|그램|밀리리터|리터|씨씨|"
          "센티미터|센티|밀리미터|미터|킬로미터|킬로|mg|kg|g|ml|cc|cm|mm")
_UNIT = re.compile(_LEFT + r"(%s)\s?(%s)(?![a-zA-Z])" % (NUM, _UNITS))
_COMMA = re.compile(r"(?<![\d,.])(\d{4,})(?=\s?원)")


def _month(tok):
    return {"유": 6, "시": 10}.get(tok) or parse_num(tok)


def _join(s):
    """띄어 말한 수를 붙인다: '열 한 시' → '열한 시', '삼십 오 분' → '삼십오 분', '이천 오 년' → '이천오 년'."""
    s = re.sub(r"(?<![가-힣])열\s(한|두|세|네|다섯|여섯|일곱|여덟|아홉)(?=\s?시)", r"열\1", s)
    s = re.sub(r"(?<![가-힣])([%s]*[십백천])\s([일이삼사오육칠팔구])(?=\s?(?:분|초|시|세|회|일|개월|년|도|점|퍼센트|씨씨|밀리|킬로|센티)(?!석|류|노|명|야|간))" % _C,
               r"\1\2", s)
    return s


def apply(text, style="dot"):
    s = _join(text or "")

    # 전화번호: 공일공 일이삼사 오육칠팔 / 010 1234 5678 → 010-1234-5678
    def phone_k(m):
        return "-".join("".join(str(DIG[c]) for c in g) for g in m.groups())
    s = _PHONE_K.sub(phone_k, s)
    s = _PHONE_D.sub(lambda m: "-".join(m.groups()), s)

    # 날짜
    def full(m):
        y, mo, d = parse_num(m.group(1)), _month(m.group(2)), parse_num(m.group(3))
        if y is None or mo is None or d is None or not _valid(y, mo, d):
            return m.group(0)
        return fmt_date(y, mo, d, style)
    s = _FULL.sub(full, s)

    def md(m):
        mo, d = _month(m.group(1)), parse_num(m.group(2))
        if mo is None or d is None or not (1 <= mo <= 12 and 1 <= d <= 31):
            return m.group(0)
        return "%d월 %d일" % (mo, d)
    s = _MD.sub(md, s)

    def eight(m):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return fmt_date(y, mo, d, style) if _valid(y, mo, d) else m.group(0)
    s = _EIGHT.sub(eight, s)

    # 단위가 붙은 수: 십·백·천·만·억이 들어간 말만 바꾼다 (이 일, 사 개처럼 헷갈리는 말은 그대로).
    def unit(m):
        tok, u = m.group(1), m.group(2)
        compact = tok.replace(" ", "")
        if not re.search(r"[십백천만억]", compact):
            return m.group(0)
        if compact in ("만", "억") and u != "원":
            return m.group(0)       # 만세, 만 명(?) 등
        if compact == "십" and u == "분" and " " not in m.group(0):
            return m.group(0)       # 십분 활용 ('십 분'처럼 띄어 말하면 10분)
        n = parse_num(compact)
        if n is None:
            return m.group(0)
        if u in ("퍼센트", "프로"):
            return "%d%%" % n
        return "%d%s" % (n, u)
    s = _UNIT.sub(unit, s)

    s = more(s)
    # 금액에 쉼표: 35000원 → 35,000원
    s = _COMMA.sub(lambda m: "{:,}".format(int(m.group(1))), s)
    return s


# ── 진료 기록 숫자 (혈압·소수점·점수·용량 단위·시각·내선번호) ──
_DG = "영공일이삼사오육칠팔구"
_NATIVE = {"한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9, "열": 10,
           "열한": 11, "열두": 12, "열세": 13, "열네": 14, "열다섯": 15, "열여섯": 16, "열일곱": 17, "열여덟": 18,
           "열아홉": 19, "스무": 20}
_NAT = "|".join(sorted(_NATIVE, key=len, reverse=True))
_END = r"(?=$|[\s,.?!)]|[은는이가을를의로에도만과와]|입니다|이고|이며|이다|으로|에서|까지|부터|정도|가량|씩|쯤|경)"
_BP_WORD = r"(혈압[은이가]?\s*(?:측정\s*)?(?:결과\s*)?)"
_BP_K = re.compile(_BP_WORD + r"(%s)\s?(?:에|에서|오버|/)\s?(%s)" % (NUM, NUM))
_BP_GLUE = re.compile(_BP_WORD + r"(\d{2,3})[1일](\d{2,3})(?!\d)")
_DEC = re.compile(_LEFT + r"(%s)\s?점\s?([%s]{1,3})(?=$|[\s,.)]|도|로|으로|입니다|이고|이며|이다|에서|까지|퍼센트|프로|%%|mg|g\b|밀리|킬로|센티|씨씨|cc)" % (NUM, _DG))
_SCORE = re.compile(_LEFT + r"(%s)\s?점(?=$|[\s,.)]|입니다|이고|이며|이다|으로|에서|까지|이상|이하|미만|만점|[은는이가을를의로에도만])" % NUM)
_CNT1 = re.compile(_LEFT + r"([삼사오육칠팔구])\s(일|주|회|차|분|초|개월|시간|단위|층|병동|세|번째|째)" + _END)
_CNT2 = re.compile(_LEFT + r"([일이])\s(개월|시간|단위|층|병동|번째|차)" + _END)
_HOUR = re.compile(r"(?<![가-힣])(%s)\s?(시간|시)(?=$|[\s,.]|에|부터|까지|쯤|경|반|간|\d|[%s]+\s?분)" % (_NAT, _DG + "십"))
_NAT_UNIT = re.compile(r"(?<![가-힣])(%s)\s(단위|알|봉|포)" % _NAT + _END)
_UNIT_SYM = (("씨씨|시시|실시시|씨시|시씨", "cc"), ("밀리그램|밀리그람", "mg"), ("마이크로그램", "mcg"), ("밀리리터", "mL"),
             ("킬로그램|킬로그람", "kg"), ("센티미터|센치미터|센티|센치", "cm"), ("밀리미터", "mm"), ("그램", "g"))
_EXT = re.compile(r"((?:내선|교환|번호는?|전화)\s*)([%s]{3,5})(?=$|[\s,.]|번|으로|로|입니다|이고|에|를|이에요)" % _DG)
_YEAR5 = re.compile(r"(?<!\d)20(\d)0(\d)(?=\s?년)")
_BARE = re.compile(_LEFT + r"((?:[%s]*[만억]\s)?[%s]+)" % (_C, _C) +
                   r"(?=\s?(?:입니다|이고|이며|이다)|으로|로|에서|까지|정도|가량|\s*$|[\s]*[,.])")
_BARE_STOP = {"이천", "사천", "오천", "삼천", "천만", "백만", "일만", "만", "억", "십", "백", "천", "구천", "칠천", "만만", "천천"}


def more(s):
    def num(t):
        return parse_num(t.replace(" ", ""))


    def bp(m):
        a, b = num(m.group(2)), num(m.group(3))
        if a and b and 50 <= a <= 300 and 20 <= b <= 200 and a > b:
            return "%s%d/%d" % (m.group(1), a, b)
        return m.group(0)
    s = _BP_K.sub(bp, s)
    s = _BP_GLUE.sub(bp, s)

    def dec(m):
        a = num(m.group(1))
        if a is None:
            return m.group(0)
        return "%d.%s" % (a, "".join(str(DIG[c]) for c in m.group(2)))
    s = _DEC.sub(dec, s)
    s = re.sub(r"(\d\.\d+)\s(도|퍼센트|%)", r"\1\2", s)

    def score(m):
        a = num(m.group(1))
        return "%d점" % a if a is not None and a <= 1000 else m.group(0)
    s = _SCORE.sub(score, s)
    s = _CNT1.sub(lambda m: "%d%s" % (DIG[m.group(1)], m.group(2)), s)
    # '이백오 일 전', '십사 일 동안' → 205일 전, 14일 동안
    s = re.sub(_LEFT + r"([%s]*[십백천][%s]*)\s?일(?=\s?(?:전|후|째|간|동안|뒤|부터|만에|이내|이상|분)|$)" % (_C, _C),
               lambda m: ("%d일" % num(m.group(1))) if num(m.group(1)) is not None else m.group(0), s)
    s = _CNT2.sub(lambda m: "%d%s" % (DIG[m.group(1)], m.group(2)), s)

    def hour(m):
        n = _NATIVE[m.group(1)]
        if m.group(2) == "시" and n > 12:
            return m.group(0)
        return "%d%s" % (n, m.group(2))
    s = _HOUR.sub(hour, s)
    s = _NAT_UNIT.sub(lambda m: "%d%s" % (_NATIVE[m.group(1)], m.group(2)), s)
    # 남은 '삼십 분'·'십오 분' 같은 시각 분 (예: 2시 삼십 분)
    s = re.sub(r"(\d시\s?)(%s)\s?분" % NUM, lambda m: m.group(1) + ("%d분" % num(m.group(2)) if num(m.group(2)) is not None else m.group(2) + "분"), s)
    # 수 뒤 용량·길이 단위를 기호로: 500밀리그램 → 500mg, 1000씨씨 → 1000cc
    for forms, sym in _UNIT_SYM:
        s = re.sub(r"(\d)\s?(?:%s)(?![가-힣]*(?:터|램))" % forms, lambda m, sym=sym: m.group(1) + sym, s)
    s = re.sub(r"(\d{2,})\s?실시(?=입니다|를|로|씩|가|$|[\s,.])(?!\s*(?:하|했|합|하였|함|예정|중))", r"\1cc", s)
    s = _EXT.sub(lambda m: m.group(1) + "".join(str(DIG[c]) for c in m.group(2)), s)
    s = _YEAR5.sub(r"20\1\2", s)

    def bare(m):
        t = m.group(1).replace(" ", "")
        if t in _BARE_STOP or not re.search(r"[십백천만]", t) or re.fullmatch(r"\d+", t):
            return m.group(0)
        n = parse_num(t)
        return str(n) if n is not None else m.group(0)
    s = _BARE.sub(bare, s)
    return s
