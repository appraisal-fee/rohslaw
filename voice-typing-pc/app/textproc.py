"""음성 인식 결과 다듬기: 용어 교정 사전, 말로 한 문장부호·줄바꿈."""
import re

_P_PARAGRAPH = re.compile(r"[ \t]*(?:문단\s?바꿈|새\s?문단)(?![가-힣])[.,?!]?[ \t]*")
_P_NEWLINE = re.compile(r"[ \t]*(?:줄\s?바꿈)(?![가-힣])[.,?!]?[ \t]*")
# 인식기가 스스로 찍은 문장부호가 앞뒤에 붙어 있으면 함께 정리한다.
_P_MARK = re.compile(r"[ \t]*[.,]?[ \t]*(마침표|쉼표|물음표|느낌표)(?![가-힣])[.,?!]?")
_SYMBOL = {"마침표": ".", "쉼표": ",", "물음표": "?", "느낌표": "!"}

# 조용한 구간에서 인식기가 지어내는 말(방송 자막투)을 걸러 낸다.
_NOISE = re.compile(r"시청해\s?주셔서|구독과\s?좋아요|자막\s?제공|MBC\s?뉴스|다음\s?영상에서")


def _compact(s):
    return re.sub(r"\s+", "", s or "")


def _pattern(src):
    """세 글자 이상이면 띄어쓰기가 달라도 찾고, 두 글자 이하면 적힌 그대로만 찾는다."""
    src = (src or "").strip()
    if not src:
        return None
    c = _compact(src)
    if len(c) <= 2:
        return re.compile(re.escape(src), re.IGNORECASE)
    return re.compile(r"[ \t]*".join(re.escape(ch) for ch in c), re.IGNORECASE)


def is_noise(text):
    return bool(_NOISE.search(text or ""))


def drop_repeat_tail(text):
    """인식기가 문장 끝에 첫머리를 되풀이해 붙인 꼬리("…마라. 지하철")를 잘라 낸다."""
    s = (text or "").strip()
    cut = max(s.rfind("."), s.rfind("?"), s.rfind("!"))
    if cut < 0 or cut == len(s) - 1:
        return s
    tail = s[cut + 1:].strip()
    if tail and len(tail) < cut and s.startswith(tail):
        return s[:cut + 1]
    return s


def apply(raw, pairs=None, punct=True):
    s = (raw or "").strip()
    if not s:
        return ""
    for src, dst in sorted(pairs or [], key=lambda p: -len(_compact(p[0]))):
        pat = _pattern(src)
        if pat is not None:
            s = pat.sub(lambda m, d=dst or "": d, s)
    if punct:
        s = _P_PARAGRAPH.sub("\n\n", s)
        s = _P_NEWLINE.sub("\n", s)
        s = _P_MARK.sub(lambda m: _SYMBOL[m.group(1)], s)
    return s.lstrip(" \t")


def starts_attached(s):
    """앞 글자와 붙여 써야 하는 문자(문장부호·줄바꿈)로 시작하는지."""
    return (not s) or s[0] in ".,?!\n"
