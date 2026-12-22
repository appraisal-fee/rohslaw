# -*- coding: utf-8 -*-
"""용어 통일: 같은 말인데 띄어쓰기가 다른 것(환자 안전 / 환자안전)을 찾아 한쪽으로 맞춘다."""
import re

WORD = re.compile(r"[가-힣A-Za-z0-9]+")
KOR = re.compile(r"^[가-힣]{2,}$")


def _lines(slides):
    for sl in slides:
        for l in [sl.get("title", "")] + sl.get("body", "").splitlines():
            if not l.strip().startswith("[그림"):
                yield l


def find(slides):
    """→ [(붙여 쓴 꼴, 띄어 쓴 꼴, 붙여 쓴 횟수, 띄어 쓴 횟수)]"""
    text = "\n".join(_lines(slides))
    tokens = set(WORD.findall(text))
    out, seen = [], set()
    for l in text.splitlines():
        ws = WORD.findall(l)
        for a, b in zip(ws, ws[1:]):
            if not (KOR.match(a) and KOR.match(b)) or (a, b) in seen or not re.search(re.escape(a) + r"[ \t]+" + re.escape(b), l):
                continue
            joined = a + b
            if any(t.startswith(joined) for t in tokens):
                seen.add((a, b))
                nj = len(re.findall(r"(?<![가-힣])" + re.escape(joined), text))
                ns = len(re.findall(r"(?<![가-힣])" + re.escape(a) + r"[ \t]+" + re.escape(b), text))
                if nj and ns:
                    out.append((joined, f"{a} {b}", nj, ns))
    return out


def unify(slides, pairs, choose=None):
    """많이 쓴 쪽으로 맞춘다. choose: {붙여 쓴 꼴: True(붙여 쓰기)/False(띄어 쓰기)} → 고친 곳 수"""
    n = 0
    for joined, spaced, nj, ns in pairs:
        a, b = spaced.split(" ")
        to_joined = (choose or {}).get(joined, nj >= ns)
        rx = re.compile(r"(?<![가-힣])" + re.escape(a) + r"[ \t]+" + re.escape(b)) if to_joined else re.compile(r"(?<![가-힣])" + re.escape(joined))
        new = joined if to_joined else spaced
        for sl in slides:
            for key in ("title", "body"):
                lines = sl.get(key, "").split("\n")
                for i, l in enumerate(lines):
                    if not l.strip().startswith("[그림"):
                        lines[i], k = rx.subn(new, l); n += k
                sl[key] = "\n".join(lines)
    return n
