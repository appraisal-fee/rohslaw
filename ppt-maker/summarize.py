# -*- coding: utf-8 -*-
"""내용 줄이기(요약): 장마다 중요한 줄만 남기고, 줄인 줄은 발표자 메모로 옮긴다.

규칙 방식(이 파일)은 뜻을 이해하지 않는다. 숫자가 있는 줄, 제목의 낱말이 든 줄, 맨 앞 줄, 결론을 나타내는 말이 든 줄에 점수를 준다.
AI 방식은 ai.py가 맡는다. 어느 쪽이든 원래 내용은 '_full'에 간직해 되돌릴 수 있다.
"""
import re

import engine

CUT_TAG = "메모: [줄인 내용] "
SRC_TAG = "메모: [원문] "
KEY = re.compile(r"따라서|그러므로|결과|결론|필요|요청|목표|계획|예정|개선|증가|감소|단축|절감|문제|원인|대책|방안|핵심|중요|반드시|우선")
WORD = re.compile(r"[가-힣A-Za-z]{2,}")


def split_body(body):
    """→ (항목 줄들, 그 밖의 줄들: [꼬리표] · 메모)"""
    items, rest = [], []
    for l in body.splitlines():
        if not l.strip():
            continue
        (rest if l.startswith("메모:") or l.strip().startswith("[") else items).append(l)
    return items, rest


def groups(items):
    """큰 항목과 그에 딸린 아래 항목을 묶는다. → [[큰 항목 줄, 아래 줄…]…]"""
    parsed = engine.parse_items(items)
    if len(parsed) != len(items):
        return [[l] for l in items]
    out = []
    for (lvl, _), raw in zip(parsed, items):
        if lvl == 0 or not out:
            out.append([raw])
        else:
            out[-1].append(raw)
    return out


DOC = {}          # 문서 전체에서 낱말이 나온 장 수 (알아서 다듬기가 채워 준다). 여러 장에 걸쳐 나오는 낱말이 든 줄이 핵심 줄이다.
SIGNAL = re.compile(r"따라서|결론|핵심|중요|반드시|필요|문제|원인|대책|목표|우선|시급|위험|개선|결정|확정")


def score(text, title_words, pos, n):
    t = engine.plain(engine.strip_mark(text))
    s = 0.0
    if DOC:
        ws = [w for w in WORD.findall(t) if len(w) >= 2]
        s += min(2.0, sum(min(DOC.get(w, 0), 4) for w in set(ws)) / 6.0)
    if SIGNAL.search(t):
        s += 0.8
    if re.search(r"\d", t):
        s += 2.0
    if re.search(r"\d\s*(%|퍼센트|배|건|명|원|억|만)", t):
        s += 0.5
    s += min(2.0, sum(1.0 for w in title_words if w in t))
    if KEY.search(t):
        s += 1.0
    if pos == 0:
        s += 1.5
    elif pos == n - 1:
        s += 0.5
    if len(t) > 70:
        s -= 0.5
    if len(t) < 6:
        s -= 1.0
    return s - pos * 0.05


def can_cut(sl, keep):
    if sl.get("kind") != "목록" or any(sl.get(k) for k in ("_sum", "_qa", "_gl", "_prev")):
        return False
    items, _ = split_body(sl.get("_full", sl.get("body", "")))
    return len(groups(items)) > keep


def cut_rule(sl, keep=4, kids=2):
    """규칙으로 줄인다. → 줄인 큰 항목 수 (0이면 그대로)"""
    if not can_cut(sl, keep):
        return 0
    full = sl.get("_full", sl["body"])
    items, rest = split_body(full)
    rest = [l for l in rest if not l.startswith(CUT_TAG) and not l.startswith(SRC_TAG)]
    gs = groups(items)
    words = [w for w in WORD.findall(sl.get("title", "")) if len(w) >= 2]
    ranked = sorted(range(len(gs)), key=lambda i: -score(" ".join(gs[i]), words, i, len(gs)))
    chosen = sorted(ranked[:keep])
    lines, dropped = [], []
    for i, g in enumerate(gs):
        if i in chosen:
            lines += g[:1 + kids]; dropped += g[1 + kids:]
        else:
            dropped += g
    sl["_full"] = full
    sl["body"] = "\n".join(lines + rest + [CUT_TAG + engine.plain(engine.strip_mark(l)) for l in dropped])
    return len(gs) - len(chosen)


def restore(sl):
    if "_full" in sl:
        sl["body"] = sl.pop("_full"); return True
    return False


def apply_ai(sl, bullets):
    """AI가 만든 요약 줄로 바꾼다. 원래 줄은 발표자 메모로 옮긴다."""
    full = sl.get("_full", sl["body"])
    items, rest = split_body(full)
    rest = [l for l in rest if not l.startswith(CUT_TAG) and not l.startswith(SRC_TAG)]
    sl["_full"] = full
    sl["body"] = "\n".join(["- " + b for b in bullets] + rest + [SRC_TAG + engine.plain(engine.strip_mark(l)) for l in items])
