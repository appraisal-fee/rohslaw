"""내 단어 살리기: 받아쓴 글에서 내 단어와 비슷하게 잘못 적힌 말을 찾아 바로잡는다.

- 교정 사전의 '바꿀 말'처럼 내가 정해 둔 낱말 (자모 하나 차이면 바로 고친다)
- 지금 쓰는 칸에 이미 적혀 있는 낱말 (세 글자 이상, 자모 하나 차이만)
- 차이가 조금 더 크면, 가벼운 엔진이 내 단어를 우대해 다시 들어 본 결과(확인 글)에 그 낱말이 있을 때만 고친다
"""
import os
import re
import sys

_CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_JONG = ["", "ㄱ", "ㄲ", "ㄱㅅ", "ㄴ", "ㄴㅈ", "ㄴㅎ", "ㄷ", "ㄹ", "ㄹㄱ", "ㄹㅁ", "ㄹㅂ", "ㄹㅅ", "ㄹㅌ", "ㄹㅍ", "ㄹㅎ",
         "ㅁ", "ㅂ", "ㅂㅅ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]
_HANGUL = re.compile(r"^[가-힣]+$")
_WORD = re.compile(r"[가-힣A-Za-z0-9]+")

# 낱말 뒤에 붙는 조사·어미 (이것을 떼고 남은 앞부분을 내 단어와 견준다)
_TAILS = sorted(["은", "는", "이", "가", "을", "를", "의", "에", "에서", "에게", "께", "로", "으로", "와", "과", "도", "만",
                 "까지", "부터", "이나", "나", "이랑", "랑", "하고", "처럼", "보다", "께서", "이에요", "예요", "입니다",
                 "이다", "였다", "이었다", "님", "님께", "님이", "님은", "님을", "님의", "씨", "씨가", "씨는", "씨를"],
                key=len, reverse=True)


_FREQ = None


def freq(word):
    """흔한 낱말인지 (형태소 빈도, zipf×10; 모르면 0)."""
    global _FREQ
    if _FREQ is None:
        _FREQ = {}
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        for p in (os.path.join(base, "data", "ko_morph.txt"),
                  os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ko_morph.txt")):
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    for line in f:
                        if line and not line.startswith("#"):
                            k, _, v = line.rstrip("\n").partition("\t")
                            if v.isdigit():
                                _FREQ[k] = int(v)
                break
    return _FREQ.get(word, 0)


COMMON = 35          # 이보다 흔한 낱말은 확인 없이 바꾸지 않는다


def jamo(word):
    out = []
    for ch in word:
        o = ord(ch) - 0xAC00
        if 0 <= o < 11172:
            c = _CHO[o // 588]
            out.append("" if c == "ㅇ" else c)       # 첫소리 ㅇ은 소리가 없다
            out.append(_JUNG[(o % 588) // 28])
            out.append(_JONG[o % 28])
        else:
            out.append(ch.lower())
    return "".join(out)


def distance(a, b, limit=3):
    """자모 편집 거리 (limit를 넘으면 limit+1)."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        best = i
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            best = min(best, cur[j])
        if best > limit:
            return limit + 1
        prev = cur
    return prev[-1]


def context_words(text, limit=300):
    """칸에 적힌 글에서 우대할 낱말 (조사를 뗀 세 글자 이상 한글 낱말, 자주 나온 순)."""
    seen = {}
    for w in _WORD.findall(text or "")[-4000:]:
        if not _HANGUL.match(w):
            continue
        stem = split_tail(w)[0]
        if len(stem) >= 3:
            seen[stem] = seen.get(stem, 0) + 1
    return [w for w, _ in sorted(seen.items(), key=lambda kv: -kv[1])][:limit]


def split_tail(word):
    for t in _TAILS:
        if len(word) > len(t) + 1 and word.endswith(t):
            return word[:-len(t)], t
    return word, ""


class Fixer:
    def __init__(self, words=(), context=()):
        self.set_words(words)
        self.set_context(context)

    def set_words(self, words):
        self.words = self._prep(words, 2)

    def set_context(self, words):
        mine = {w for w, _ in self.words}
        self.context = [x for x in self._prep(words, 3) if x[0] not in mine]

    @staticmethod
    def _prep(words, min_len):
        out, seen = [], set()
        for w in words:
            w = (w or "").strip()
            if len(w) >= min_len and _HANGUL.match(w) and w not in seen:
                seen.add(w)
                out.append((w, jamo(w)))
        return out

    @staticmethod
    def _lims(jw):
        """(찾아볼 차이, 바로 고칠 차이) — 긴 낱말일수록 자모 차이를 조금 더 허용한다."""
        n = len(jw)
        if n < 8:
            return 1, 1
        if n < 10:
            return 2, 1
        if n < 16:
            return 2, 2
        return 3, 3

    def candidates(self, text):
        """고칠 만한 곳 [(시작, 끝, 바꿀 낱말, 자모 거리, 칸 글자 여부, 바로 고칠 차이)] — 겹치면 앞의 것.
        띄어쓰기가 잘못 들어가 낱말이 두세 조각으로 나뉜 것(예: '혈액 토석')도 이어 붙여 견준다."""
        exact = {w for w, _ in self.words} | {w for w, _ in self.context}
        toks = [m for m in _WORD.finditer(text) if _HANGUL.match(m.group(0))]
        found, taken = [], -1
        for i, m in enumerate(toks):
            if m.start() < taken:
                continue
            best = None
            for k in (1, 2, 3):
                if i + k > len(toks):
                    break
                span = toks[i:i + k]
                if k > 1 and any(text[span[t].end():span[t + 1].start()].strip() for t in range(k - 1)):
                    break                                   # 사이에 문장부호 등이 있으면 잇지 않는다
                stem, _tail = split_tail(span[-1].group(0))
                joined = "".join(x.group(0) for x in span[:-1]) + stem
                if len(joined) < 2 or (k == 1 and (stem in exact or span[0].group(0) in exact)):
                    break
                if k > 1 and joined in exact:
                    best = None
                    break
                js = jamo(joined)
                for pool, is_ctx in ((self.words, False), (self.context, True)):
                    for w, jw in pool:
                        if abs(len(w) - len(joined)) > 1 or (k > 1 and len(w) < 4):
                            continue
                        look, direct = self._lims(jw)
                        d = distance(js, jw, look)
                        if d > look:
                            continue
                        end = span[-1].start() + len(stem)
                        cand = (m.start(), end, w, d, is_ctx, direct, False)
                        if best is None or d < best[3] or (d == best[3] and k == 1 and best[1] > end):
                            best = cand
                        elif d == best[3] and w != best[2]:
                            best = best[:6] + (True,)          # 같은 거리 후보가 둘: 애매
                if best is not None and k == 1 and best[3] == 0:
                    break
            if best and not best[6]:
                found.append(best[:6])
                taken = best[1]
        return found

    def fix(self, text, confirm=None):
        """바로잡은 글과 바꾼 쌍 목록을 돌려준다.

        confirm: 내 단어를 우대해 다시 들은 글 (없으면 None). 있으면 자모 둘 차이까지, 칸 글자도 그 글에 있을 때만 고친다.
        """
        if not text or not (self.words or self.context):
            return text, []
        changes = []
        out, pos = [], 0
        for s, e, w, d, is_ctx, direct in self.candidates(text):
            if s < pos:
                continue
            ok = False
            seg = text[s:e]
            if " " in seg:                      # 두세 조각을 이은 것: 조각이 모두 흔한 말이면 원래 띄어 쓴 말로 본다
                common = all(freq(split_tail(p)[0]) >= COMMON for p in seg.split())
            else:
                common = max(freq(seg), freq(seg.rstrip("다"))) >= COMMON
            if confirm is not None:
                ok = w in confirm and not (common and len(w) < 3)
            elif common or d > direct:
                ok = False                      # 흔한 말이거나 차이가 크면 다시 들어 보고 정한다
            elif not is_ctx and len(w) >= 3:
                ok = True                       # 내가 정한 세 글자 이상 낱말과 자모 하나 차이
            elif is_ctx and len(w) >= 4:
                ok = True                       # 칸에 적힌 긴 낱말과 자모 하나 차이
            if ok:
                out.append(text[pos:s])
                out.append(w)
                changes.append((text[s:e], w))
                pos = e
        if not changes:
            return text, []
        out.append(text[pos:])
        return "".join(out), changes

    def needs_confirm(self, text):
        """다시 들어 볼 만한 곳이 있는지 (바로 고치지 못한 후보가 있을 때)."""
        fixed, ch = self.fix(text)
        done = {b for _a, b in ch}
        return any(c[2] not in done for c in self.candidates(text))

    def hotwords(self):
        return [w for w, _ in self.words] + [w for w, _ in self.context][:150]
