"""진료 대화 요약: 묻고 답한 말 가운데 활력징후만 골라 차트에 적을 한 줄로 만든다.

  "혈압이 얼마예요?" → (질문이므로 적지 않고 '혈압'을 기다린다)
  "백이십에 팔십이요" → BP 120/80
  "체온은 삼십육 점 오 도" → BT 36.5
  "맥박 팔십, 산소포화도 구십팔" → PR 80, SpO2 98

마이크 하나로는 누가 말했는지 알 수 없으므로, 묻는 말(물음표·묻는 끝말)로 무엇을 물었는지 기억했다가
다음에 나온 숫자를 그 항목에 넣는다. 숫자가 맞는 범위를 벗어나면 넣지 않는다.
"""
import re

# (항목 키, 차트 이름, 단위, 알아듣는 말, 허용 범위)
ITEMS = [
    ("bp", "BP", "mmHg", ("혈압", "비피"), (40, 260)),
    ("pr", "PR", "/min", ("맥박", "심박수", "심박", "맥", "펄스"), (25, 230)),
    ("rr", "RR", "/min", ("호흡수", "호흡"), (4, 70)),
    ("bt", "BT", "℃", ("체온", "열은", "열이", "온도"), (33.0, 43.5)),
    ("spo2", "SpO2", "%", ("산소포화도", "포화도", "산소", "새츄레이션", "새추레이션"), (50, 100)),
    ("bst", "BST", "mg/dL", ("혈당", "당수치", "당 수치", "공복혈당"), (15, 800)),
    ("bw", "BW", "kg", ("체중", "몸무게"), (0.5, 350)),
    ("ht", "Ht", "cm", ("신장", "키는", "키가", "키"), (30, 250)),
    ("nrs", "NRS", "", ("통증 점수", "통증점수", "통증", "아픈 정도", "아픈정도"), (0, 10)),
]
ORDER = [k for k, *_ in ITEMS]
NAME = {k: n for k, n, *_ in ITEMS}
UNIT = {k: u for k, _n, u, *_ in ITEMS}
RANGE = {k: r for k, *_rest, r in ITEMS}
_KEYS = sorted(((w, k) for k, _n, _u, words, _r in ITEMS for w in words), key=lambda x: -len(x[0]))
_KEY_RE = re.compile("|".join(re.escape(w) for w, _ in _KEYS))
_KEY_OF = dict(_KEYS)

_QUESTION = re.compile(r"(\?|？|얼마|몇|어떻게|어때|어떠|나왔|나와요|재 ?볼|재 ?봤|잴게|재겠|확인할게|있으세요|있어요\?|"
                       r"인가요|나요|까요|가요|세요\s*$|죠\s*$|니까\s*$)")

_DIG = {"영": 0, "공": 0, "일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "륙": 6, "칠": 7, "팔": 8, "구": 9}
_K = "영공일이삼사오육륙칠팔구십백천"
_NUM = re.compile(r"\d+(?:\.\d+)?|[%s]+(?:\s?점\s?[%s]+)?" % (_K, "영공일이삼사오육륙칠팔구"))


def _korean_int(s):
    total, cur = 0, None
    for c in s:
        if c in _DIG:
            if cur is not None:
                return None
            cur = _DIG[c]
        elif c in "십백천":
            total += (1 if cur is None else cur) * {"십": 10, "백": 100, "천": 1000}[c]
            cur = None
        else:
            return None
    return total + (cur or 0)


_TENS = {"열": 10, "스물": 20, "스무": 20, "서른": 30, "마흔": 40, "쉰": 50, "예순": 60, "일흔": 70, "여든": 80, "아흔": 90}
_ONES = {"하나": 1, "한": 1, "둘": 2, "두": 2, "셋": 3, "세": 3, "넷": 4, "네": 4, "다섯": 5, "여섯": 6,
         "일곱": 7, "여덟": 8, "아홉": 9}
_NATIVE = re.compile(r"(?<![가-힣])(%s)?\s?(%s)?(?=\s?(번|회|개|살|킬로|점|요|이요|에요|$|[\s,.]))" % (
    "|".join(sorted(_TENS, key=len, reverse=True)), "|".join(sorted(_ONES, key=len, reverse=True))))
# 한 글자 숫자('칠 점', '오 번')는 뒤에 이런 말이 올 때만 숫자로 본다 ('오늘', '이 정도'는 숫자가 아니다).
_ONE_OK = re.compile(r"^\s?(점|도|번|회|킬로|kg|퍼센트|프로|센티|요|이요|에요|이에요|$)")


def _native(text):
    out = []
    for m in _NATIVE.finditer(text):
        tens, ones = m.group(1), m.group(2)
        if not tens and not ones:
            continue
        if not tens and m.group(3) not in ("번", "회", "개", "살", "킬로"):
            continue   # '네', '한'만 있으면 대답·관형어일 때가 많다
        out.append((m.start(), (_TENS.get(tens, 0)) + (_ONES.get(ones, 0))))
    return out


def numbers(text):
    """말 속의 수들: '백이십에 팔십이요' → [120, 80], '삼십육 점 오' → [36.5], '120/80' → [120, 80]."""
    out = []
    for m in _NUM.finditer(text):
        tok = m.group(0)
        if tok[0].isdigit():
            out.append((m.start(), float(tok) if "." in tok else int(tok)))
            continue
        tail = text[m.end():m.end() + 2]
        whole, _, frac = tok.replace(" ", "").partition("점")
        # '팔십이요', '팔십이에요'의 '이'는 숫자가 아니라 '~이요/~이에요'의 '이'
        copula = tail.startswith("요") or tail.startswith("에")
        if frac == "이" and copula and (_korean_int(whole) or 0) < 30:
            frac = ""   # '칠 점이요'(7점)의 '이' — '삼십육 점 이요'(36.2)는 그대로
        if not frac and whole.endswith("이") and copula and "점" not in tok:
            whole = whole[:-1]
            if not whole:
                continue
        # 한 글자짜리 '이', '오', '사' 등은 보통 숫자가 아니다 (이 정도, 오늘, 사실)
        if len(whole) == 1 and whole not in "십백" and not frac and not _ONE_OK.match(text[m.end():m.end() + 4]):
            continue
        n = _korean_int(whole)
        if n is None:
            continue
        if frac:
            digits = "".join(str(_DIG[c]) for c in frac if c in _DIG)
            if digits:
                n = float("%d.%s" % (n, digits))
        out.append((m.start(), n))
    taken = {p for p, _ in out}
    out += [(p, n) for p, n in _native(text) if p not in taken]
    return [n for _p, n in sorted(out)]


def _fmt(v):
    if isinstance(v, float):
        return ("%.1f" % v).rstrip("0").rstrip(".") if v != int(v) else "%d" % int(v)
    return str(v)


class Collector:
    """대화를 한 마디씩 받아 활력징후를 모은다."""

    def __init__(self):
        self.values = {}
        self.pending = []      # 물어보고 아직 답을 못 받은 항목
        self.heard = []        # (적었는지, 말)

    def _accept(self, key, nums):
        lo, hi = RANGE[key]
        if key == "bp":
            ok = [n for n in nums if 30 <= n <= 260]
            if len(ok) >= 2 and ok[0] > ok[1]:
                self.values[key] = "%s/%s" % (_fmt(ok[0]), _fmt(ok[1]))
                return True
            if len(ok) == 1 and ok[0] >= 70:
                self.values[key] = "%s/" % _fmt(ok[0])
                return True
            return False
        for n in nums:
            if key == "bt" and isinstance(n, int) and 340 <= n <= 430:
                n = n / 10.0   # '삼육오'처럼 점 없이 말한 체온
            if lo <= n <= hi:
                self.values[key] = _fmt(n)
                return True
        return False

    def feed(self, text, role=None):
        """말 한 마디. 차트에 적을 것이 있었으면 True. role이 'doctor'이면 그 말의 수는 앞 질문의 답으로 보지 않는다."""
        t = (text or "").strip()
        if not t:
            return False
        found = [(m.start(), m.end(), _KEY_OF[m.group(0)]) for m in _KEY_RE.finditer(t)]
        question = bool(_QUESTION.search(t))
        took = False
        if found:
            for i, (s, e, key) in enumerate(found):
                part = t[e:found[i + 1][0] if i + 1 < len(found) else len(t)]
                nums = numbers(part)
                if nums and self._accept(key, nums):
                    took = True
                    if key in self.pending:
                        self.pending.remove(key)
                elif question or not nums:
                    if key not in self.pending:
                        self.pending.append(key)
        elif self.pending and role != "doctor":
            nums = numbers(t)
            if nums:
                # 가장 최근에 물은 항목부터 맞춰 본다 (답은 보통 바로 앞 질문에 대한 것).
                for key in reversed(list(self.pending)):
                    if self._accept(key, nums):
                        self.pending.remove(key)
                        took = True
                        break
        self.pending = self.pending[-3:]
        self.heard.append((took, t))
        return took

    def set(self, key, value):
        if value.strip():
            self.values[key] = value.strip()
        else:
            self.values.pop(key, None)

    def summary(self, values=None):
        values = self.values if values is None else values
        parts = []
        for k in ORDER:
            v = (values.get(k) or "").strip()
            if v:
                unit = UNIT[k]
                gap = " " if unit in ("mmHg", "mg/dL", "kg", "cm") else ""
                parts.append("%s %s%s" % (NAME[k], v, gap + unit if unit else ""))
        return ", ".join(parts)


# ── 증상 (주호소 후보) ──
SYMPTOM = re.compile(r"(아파|아프|아픈|아팠|통증|쑤시|쑤셔|결리|결려|저리|저려|붓|부었|부어|열(이|도|은|나|난|\s?나)|오한|으슬|기침|가래|콧물|코가 막|"
                     r"목이|인후|구토|토했|토하|메스꺼|메슥|울렁|설사|변비|복통|두통|어지러|어지럽|숨이|숨차|답답|가슴|두근|"
                     r"가려|발진|두드러기|피가|출혈|혈변|혈뇨|소변|대변|잠을|못 자|피곤|기운|힘이 없|체했|소화|식욕|입맛|"
                     r"떨려|마비|감각|다쳤|넘어|부딪|베였|데었|삐었|시려|시리|흔들|씹을|잇몸)")
_QUESTIONISH = re.compile(r"(\?|？|세요\s*$|까요\s*$|죠\s*$|어때|얼마|몇)")
_FILLER = re.compile(r"^(음+|어+|아+|그+|저기|그러니까|그게|네|예)[\s,]+")
_ENDINGS = [
    (r"아팠어요$|아팠습니다$", "아팠음"), (r"아파요$|아픕니다$|아프고요$|아파서요$", "아픔"),
    (r"있었어요$|있었습니다$", "있었음"), (r"있어요$|있습니다$|있고요$", "있음"),
    (r"없었어요$|없었습니다$", "없었음"), (r"없어요$|없습니다$|없고요$", "없음"),
    (r"났어요$|났습니다$", "났음"), (r"나요$|납니다$|나고요$", "남"),
    (r"했어요$|했습니다$|했고요$", "했음"), (r"해요$|합니다$|하고요$", "함"),
    (r"됐어요$|됐습니다$|되었어요$", "됨"), (r"돼요$|됩니다$", "됨"),
    (r"같아요$|같습니다$", "같음"), (r"었어요$|었습니다$", "었음"), (r"았어요$|았습니다$", "았음"),
    (r"못 자요$|못 잡니다$", "못 잠"), (r"워요$", "움"), (r"려요$", "림"),
]


def chart_style(sentence):
    """환자 말을 차트 말투로: '어제부터 머리가 아파요' → '어제부터 머리가 아픔'."""
    t = _FILLER.sub("", (sentence or "").strip()).rstrip(" .!~")
    for pat, rep in _ENDINGS:
        if re.search(pat, t):
            return re.sub(pat, rep, t)
    return t


def is_symptom(sentence):
    t = (sentence or "").strip()
    return bool(SYMPTOM.search(t)) and not _QUESTIONISH.search(t)
