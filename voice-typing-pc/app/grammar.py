"""맞춤법·띄어쓰기·조사 다듬기 (휴대폰 '말로 쓰는 키보드'의 교정 규칙을 옮긴 것).

언제 써도 틀린 꼴만 고친다: 됬→됐, 되요→돼요, 할께→할게, 몇일→며칠, 학생와→학생과, 할수있다→할 수 있다 등.
조사 받침 맞추기는 한국어 형태소 빈도 사전(wordfreq, CC BY-SA 4.0)으로 앞말이 낱말인지 확인한 뒤에만 고친다.
"""
import os
import re
import sys

RULES = [
    ('됬', '됐'),
    ('뵜', '뵀'),
    ('되요$', '돼요'),
    ('되서$', '돼서'),
    ('되야', '돼야'),
    ('^뵈요$', '봬요'),
    ('^뵈서$', '봬서'),
    ('^않되요$', '안 돼요'),
    ('^않돼', '안 돼'),
    ('^않되', '안 되'),
    ('^몇일', '며칠'),
    ('^어떻해', '어떻게'),
    ('^어떻하', '어떡하'),
    ('^오랫만', '오랜만'),
    ('^금새', '금세'),
    ('^웬지', '왠지'),
    ('^왠만', '웬만'),
    ('^왠일', '웬일'),
    ('^일일히', '일일이'),
    ('^깨끗히', '깨끗이'),
    ('^곰곰히', '곰곰이'),
    ('^틈틈히', '틈틈이'),
    ('^번번히', '번번이'),
    ('^따뜻히', '따뜻이'),
    ('^솔직이', '솔직히'),
    ('^꼼꼼이', '꼼꼼히'),
    ('^역활', '역할'),
    ('^희안', '희한'),
    ('^어의없', '어이없'),
    ('^설겆이', '설거지'),
    ('^구지$', '굳이'),
    ('^얼만큼', '얼마큼'),
    ('^내노라', '내로라'),
    ('^회손', '훼손'),
    ('^대채', '대체'),
    ('^어짜피', '어차피'),
    ('^몇칠', '며칠'),
    ('^우뢰', '우레'),
    ('^개념치', '개의치'),
    ('^궁시렁', '구시렁'),
    ('^짜집기', '짜깁기'),
    ('^건들이', '건드리'),
    ('^움추', '움츠'),
    ('^서슴치', '서슴지'),
    ('^삼가하', '삼가'),
    ('^할려고', '하려고'),
    ('^갈려고', '가려고'),
    ('^볼려고', '보려고'),
    ('^올려고', '오려고'),
    ('^줄려고', '주려고'),
    ('^먹을려고', '먹으려고'),
    ('돼었', '되었'),
    ('돼고$', '되고'),
    ('돼는', '되는'),
    ('돼면$', '되면'),
    ('돼니', '되니'),
    ('돼지만', '되지만'),
    ('됀', '된'),
    ('됄', '될'),
    ('^않해', '안 해'),
    ('^않하', '안 하'),
    ('^않가', '안 가'),
    ('^않와', '안 와'),
    ('^않먹', '안 먹'),
    ('^않보', '안 보'),
    ('^않갈', '안 갈'),
    ('^않할', '안 할'),
    ('^않줘', '안 줘'),
    ('지안(?=[아았고는을으])', '지 않'),
    ('이였', '이었'),
    ('아니예요', '아니에요'),
    ('아니였', '아니었'),
    ('구요$', '고요'),
    ('^바래요$', '바라요'),
    ('^바랬', '바랐'),
    ('것같', '것 같'),
    ('거같', '거 같'),
    ('^수(있|없)', '수 \\1'),
    ('^thier$', 'their'),
    ('^recieve', 'receive'),
    ('^seperate', 'separate'),
    ('^definately$', 'definitely'),
    ('^untill$', 'until'),
    ('^occured$', 'occurred'),
    ('^tommorow$', 'tomorrow'),
    ('^tommorrow$', 'tomorrow'),
    ('^accomodate', 'accommodate'),
    ('^wich$', 'which'),
    ('^becuase$', 'because'),
    ('^beleive', 'believe'),
]

_COMPILED = [(re.compile(a), b) for a, b in RULES]

# 받침 있는 말 뒤 / 없는 말 뒤 조사 짝 (긴 것부터)
PARTICLES = [("이에요", "예요"), ("이라고", "라고"), ("이랑", "랑"), ("으로", "로"),
             ("을", "를"), ("은", "는"), ("과", "와"), ("이", "가")]

_ZIPF = None


def _data_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    for p in (os.path.join(base, "data", name), os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", name)):
        if os.path.exists(p):
            return p
    return None


def _zipf():
    """형태소 → zipf 빈도 (처음 쓸 때 한 번 읽는다)."""
    global _ZIPF
    if _ZIPF is None:
        table = {}
        path = _data_path("ko_morph.txt")
        if path:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if not line or line[0] == "#":
                        continue
                    w, _, z = line.rstrip("\n").partition("\t")
                    if z:
                        table[w] = int(z) / 10.0
        _ZIPF = table
    return _ZIPF


def _is_hangul(c):
    return "\uac00" <= c <= "\ud7a3"


def _is_latin(w):
    return all(("a" <= c <= "z") or ("A" <= c <= "Z") for c in w)


def _l_ge(s):
    """'할께(요)', '줄께'처럼 ㄹ받침 뒤의 '께'로 끝나면 '게'로."""
    i = len(s) - 2 if s.endswith("께요") else len(s) - 1 if s.endswith("께") else -1
    if i <= 0:
        return s
    prev = s[i - 1]
    if not _is_hangul(prev) or (ord(prev) - 0xAC00) % 28 != 8:
        return s
    return s[:i] + "게" + s[i + 1:]


def spell(w):
    """틀린 꼴로만 쓰이는 맞춤법을 고친다. 바뀐 게 없으면 None."""
    if not w:
        return None
    latin = _is_latin(w)
    s = w.lower() if latin else w
    for pat, rep in _COMPILED:
        if latin:
            if pat.search(s):
                s = pat.sub(rep, s, count=1)
        else:
            s = pat.sub(rep, s)
    if latin:
        if s == w.lower():
            return None
        if w[0].isupper():
            s = s[0].upper() + s[1:]
        return s if s != w else None
    s = _l_ge(s)
    return None if s == w else s


def particles(w):
    """받침에 맞지 않는 조사를 고친다 (학생와→학생과, 사과은→사과는, 서울으로→서울로)."""
    z = _zipf()
    if not z or len(w) < 3 or w in z:
        return None
    for jong_form, vowel_form in PARTICLES:
        for part in (jong_form, vowel_form):
            if not w.endswith(part):
                continue
            stem = w[:-len(part)]
            if len(stem) < 2:
                return None
            last = stem[-1]
            if not _is_hangul(last):
                return None
            jong = (ord(last) - 0xAC00) % 28
            if jong_form == "으로":
                want = "로" if jong in (0, 8) else "으로"
            else:
                want = jong_form if jong else vowel_form
            if want == part or part == "이" or jong == 20:
                return None
            if z.get(stem, 0) < 3.5:
                return None
            return stem + want
    return None


def spacing(w):
    """띄어 써야 하는 말: ㄹ받침 뒤의 '수 있/없', '때', '거(꺼)', '것' (할수있다 → 할 수 있다)."""
    for i in range(len(w) - 1):
        c = w[i]
        if not _is_hangul(c) or (ord(c) - 0xAC00) % 28 != 8:
            continue
        rest = w[i + 1:]
        add = None
        if rest.startswith("수있") or rest.startswith("수없"):
            add = " 수 " + rest[1:]
        elif rest.startswith("때") and len(rest) <= 3:
            add = " " + rest
        elif rest.startswith("꺼"):
            add = " 거" + rest[1:]
        elif rest.startswith("것") and len(rest) <= 4:
            add = " " + rest
        if add:
            return w[:i + 1] + add
    return None


def fix_word(w):
    s = spell(w)
    if s:
        return s
    if w and _is_hangul(w[0]):
        s = particles(w)
        if s:
            return s
        if w not in _zipf():
            return spacing(w)
    return None


_WORD = re.compile(r"[0-9A-Za-z\uac00-\ud7a3\u3131-\u318e]+")


def fix_text(text):
    """글 전체를 다듬는다. (고친 글, 고친 곳 수)를 돌려준다."""
    count = [0]

    def one(m):
        f = fix_word(m.group(0))
        if f and f != m.group(0):
            count[0] += 1
            return f
        return m.group(0)

    out = _WORD.sub(one, text or "")
    return out, count[0]
