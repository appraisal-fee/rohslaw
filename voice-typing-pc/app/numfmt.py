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


def apply(text, style="dot"):
    s = text or ""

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
        if compact == "십" and u == "분":
            return m.group(0)       # 십분 활용
        n = parse_num(compact)
        if n is None:
            return m.group(0)
        if u in ("퍼센트", "프로"):
            return "%d%%" % n
        return "%d%s" % (n, u)
    s = _UNIT.sub(unit, s)

    # 금액에 쉼표: 35000원 → 35,000원
    s = _COMMA.sub(lambda m: "{:,}".format(int(m.group(1))), s)
    return s
