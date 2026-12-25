"""잘못 친 한영 바꾸기: 한글 자판(두벌식)으로 친다는 것을 영문으로 친 글(dkssud → 안녕)과 그 반대를 바꾼다."""
import re

# 두벌식 자판: 영문 키 → 자모
KEY2JAMO = {
    "q": "ㅂ", "w": "ㅈ", "e": "ㄷ", "r": "ㄱ", "t": "ㅅ", "y": "ㅛ", "u": "ㅕ", "i": "ㅑ", "o": "ㅐ", "p": "ㅔ",
    "a": "ㅁ", "s": "ㄴ", "d": "ㅇ", "f": "ㄹ", "g": "ㅎ", "h": "ㅗ", "j": "ㅓ", "k": "ㅏ", "l": "ㅣ",
    "z": "ㅋ", "x": "ㅌ", "c": "ㅊ", "v": "ㅍ", "b": "ㅠ", "n": "ㅜ", "m": "ㅡ",
    "Q": "ㅃ", "W": "ㅉ", "E": "ㄸ", "R": "ㄲ", "T": "ㅆ", "O": "ㅒ", "P": "ㅖ",
}
JAMO2KEY = {v: k for k, v in KEY2JAMO.items()}

CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
JONG = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ",
        "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]
VOWEL_PAIR = {("ㅗ", "ㅏ"): "ㅘ", ("ㅗ", "ㅐ"): "ㅙ", ("ㅗ", "ㅣ"): "ㅚ", ("ㅜ", "ㅓ"): "ㅝ", ("ㅜ", "ㅔ"): "ㅞ",
              ("ㅜ", "ㅣ"): "ㅟ", ("ㅡ", "ㅣ"): "ㅢ"}
JONG_PAIR = {("ㄱ", "ㅅ"): "ㄳ", ("ㄴ", "ㅈ"): "ㄵ", ("ㄴ", "ㅎ"): "ㄶ", ("ㄹ", "ㄱ"): "ㄺ", ("ㄹ", "ㅁ"): "ㄻ",
             ("ㄹ", "ㅂ"): "ㄼ", ("ㄹ", "ㅅ"): "ㄽ", ("ㄹ", "ㅌ"): "ㄾ", ("ㄹ", "ㅍ"): "ㄿ", ("ㄹ", "ㅎ"): "ㅀ", ("ㅂ", "ㅅ"): "ㅄ"}
SPLIT_JONG = {v: k for k, v in JONG_PAIR.items()}
SPLIT_VOWEL = {v: k for k, v in VOWEL_PAIR.items()}


def _is_v(j):
    return j in JUNG


def _compose(jamos):
    """자모 줄 → 한글 (두벌식 오토마타)."""
    out = []
    i, n = 0, len(jamos)
    while i < n:
        c = jamos[i]
        if c not in CHO or i + 1 >= n or not _is_v(jamos[i + 1]):
            # 초성+중성으로 시작하지 않으면 낱자로 둔다 (모음끼리 겹치면 합친다)
            if _is_v(c) and i + 1 < n and (c, jamos[i + 1]) in VOWEL_PAIR:
                out.append(VOWEL_PAIR[(c, jamos[i + 1])])
                i += 2
            else:
                out.append(c)
                i += 1
            continue
        cho, v = c, jamos[i + 1]
        i += 2
        if i < n and (v, jamos[i]) in VOWEL_PAIR:
            v = VOWEL_PAIR[(v, jamos[i])]
            i += 1
        jong = ""
        if i < n and jamos[i] in JONG and jamos[i] != "" and not _is_v(jamos[i]):
            # 받침: 다음이 모음이면 다음 글자의 초성이다
            if not (i + 1 < n and _is_v(jamos[i + 1])):
                jong = jamos[i]
                i += 1
                if i < n and (jong, jamos[i]) in JONG_PAIR and not (i + 1 < n and _is_v(jamos[i + 1])):
                    jong = JONG_PAIR[(jong, jamos[i])]
                    i += 1
        out.append(chr(0xAC00 + (CHO.index(cho) * 21 + JUNG.index(v)) * 28 + JONG.index(jong)))
    return "".join(out)


def eng_to_kor(text):
    """영문으로 잘못 친 글 → 한글 (영문 낱말 덩어리마다)."""
    def one(m):
        w = m.group(0)
        jamos = [KEY2JAMO.get(ch, KEY2JAMO.get(ch.lower(), ch)) for ch in w]
        return _compose(jamos)
    return re.sub(r"[A-Za-z]+", one, text)


def kor_to_eng(text):
    """한글로 잘못 친 글 → 영문 자판 글자 (rkskek → 가나다의 반대)."""
    out = []
    for ch in text:
        code = ord(ch) - 0xAC00
        if 0 <= code < 11172:
            cho, rest = divmod(code, 588)
            jung, jong = divmod(rest, 28)
            parts = [CHO[cho]] + list(SPLIT_VOWEL.get(JUNG[jung], (JUNG[jung],)))
            j = JONG[jong]
            if j:
                parts += list(SPLIT_JONG.get(j, (j,)))
            out.append("".join(JAMO2KEY.get(p, p) for p in parts))
        elif ch in JAMO2KEY:
            out.append(JAMO2KEY[ch])
        else:
            out.append(ch)
    return "".join(out)


def convert(text):
    """한글이 많으면 영문으로, 영문이 많으면 한글로 바꾼다."""
    ko = len(re.findall(r"[가-힣ㄱ-ㅣ]", text))
    en = len(re.findall(r"[A-Za-z]", text))
    if en > ko:
        return eng_to_kor(text)
    return kor_to_eng(text)
