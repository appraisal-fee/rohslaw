# -*- coding: utf-8 -*-
"""AI 없이 알아서 다듬기: 문서 종류별 틀, 줄글을 개조식으로, 핵심 낱말, 제목 짓기, 내 PPT에서 배운 버릇.

모두 규칙과 낱말 세기만으로 한다. 글의 뜻을 이해하는 것은 아니므로, 형식이 일정한 문서일수록 잘 맞는다.
"""
import json
import os
import re
from collections import Counter

import engine
import outline

# ───────────────────────── 1. 문서 종류별 틀 ─────────────────────────
# 종류: (알아보는 낱말들, [(장 제목, 그 장으로 모을 소제목 낱말들)…])
FRAMES = {
    "회의록": (("회의록", "안건", "참석자", "참석", "결정 사항", "결정사항", "논의", "회의 일시", "일시", "협의"),
            [("회의 개요", ("일시", "장소", "참석", "회의 일시", "회의 장소", "회의명", "주관", "개요")), ("안건", ("안건", "의안", "회의 안건")),
             ("논의 내용", ("논의", "토의", "협의", "주요 발언", "발언", "의견", "검토")), ("결정 사항", ("결정", "의결", "합의", "결론", "결과")),
             ("앞으로 할 일", ("향후", "후속", "조치", "계획", "담당", "기한", "차기", "다음 회의"))]),
    "판결문": (("주문", "청구취지", "원고", "피고", "판결", "이유", "변론", "선고", "사건"),
            [("사건 개요", ("사건 개요", "사건의 개요", "기초 사실", "기초사실", "인정 사실", "인정사실", "전제 사실", "전제사실")), ("주문", ("주문",)),
             ("청구 취지", ("청구취지", "청구 취지", "항소취지", "항소 취지")), ("쟁점", ("쟁점", "당사자의 주장", "원고의 주장", "피고의 주장", "주장")),
             ("법원의 판단", ("판단", "이유", "관련 법리", "법리")), ("결론", ("결론",))]),
    "공문": (("수신", "경유", "제목", "붙임", "시행", "발신", "협조"),
           [("문서 개요", ("수신", "경유", "제목", "발신", "시행", "관련")), ("요청 · 안내 내용", ("내용", "요청", "협조", "안내", "가.", "나.")), ("붙임", ("붙임", "첨부"))]),
    "개정안": (("개정 이유", "개정이유", "주요 내용", "주요내용", "신·구조문", "신구조문", "현행", "개정안", "부칙", "시행일"),
            [("개정 이유", ("개정 이유", "개정이유", "제안 이유", "제안이유", "배경", "필요성")), ("주요 내용", ("주요 내용", "주요내용", "개정 내용", "개정내용")),
             ("현행과 개정안", ("신·구조문", "신구조문", "대비표", "대조표", "현행")), ("시행", ("부칙", "시행일", "시행", "경과 조치", "경과조치"))]),
    "사고 보고": (("발생 일시", "발생일시", "발생 장소", "발생장소", "경위", "조치", "재발 방지", "재발방지", "원인", "사고"),
              [("사고 개요", ("개요", "발생 일시", "발생일시", "일시", "발생 장소", "발생장소", "장소", "대상", "환자", "보고자")), ("경위", ("경위", "경과", "발생 경위", "사건 경위")),
               ("원인", ("원인", "문제점", "분석")), ("조치한 내용", ("조치", "대응", "처리")), ("재발 방지 대책", ("재발 방지", "재발방지", "대책", "개선", "향후"))]),
}
HEADMARK = re.compile(r"^\s*(?:[□■○●◇◆▶▷※\-–•·*]|\d{1,2}\s*[.)]|[가-하]\s*[.)]|[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+\s*[.．]|\(\d{1,2}\)|제\s*\d+\s*[장절])\s*")


def detect(text):
    """문서 종류를 알아본다. → (종류, 맞은 낱말 수) 또는 ('', 0)"""
    best, score = "", 0
    for kind, (marks, _) in FRAMES.items():
        n = sum(1 for m in marks if re.search(r"(?m)^\s*(?:[□■○●▶※\-•*]|\d{1,2}\s*[.)]|[가-하]\s*[.)])?\s*" + re.escape(m), text))
        if n > score:
            best, score = kind, n
    return (best, score) if score >= 3 else ("", score)


def _head(line, sections):
    """그 줄이 소제목이면 → (틀의 몇 번째 장, 소제목 뒤에 이어진 글) 아니면 None"""
    bare = HEADMARK.sub("", line).strip()
    if not bare or len(bare) > 60:
        return None
    for i, (_, keys) in enumerate(sections):
        for k in sorted(keys, key=len, reverse=True):
            if bare.startswith(k):
                rest = bare[len(k):]
                m = re.match(r"^[가-힣 ]{0,6}\s*[:：]\s*(.*)$", rest)
                if m:
                    return i, m.group(1).strip(), bare
                r = rest.strip()
                if r == "" or (len(r) <= 5 and re.fullmatch(r"[가-힣 ·및]+", r) and r[0] not in "은는이가을를의에와과도" and not re.search(r"[다요음함임됨]$", r)):
                    return i, "", bare
    return None


def frame(text, kind):
    """그 종류의 틀에 맞춰 글을 다시 묶는다. → 슬라이드로 나눌 글 (묶을 수 없으면 '')"""
    sections = FRAMES[kind][1]
    lines = [l.rstrip() for l in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    body = [l for l in lines if l.strip()]
    if not body:
        return ""
    title = body[0].strip() if _head(body[0], sections) is None and len(body[0].strip()) <= 50 else kind
    start = 1 if title != kind else 0
    buckets = [[] for _ in sections]; cur = 0; hits = 0
    for l in body[start:]:
        h = _head(l, sections)
        if h is not None:
            cur = h[0]; hits += 1
            if h[1]:                                   # '일시: 2026. 12. 23.'처럼 소제목과 내용이 한 줄에 있으면 그대로 한 줄로 둔다
                buckets[cur].append("- " + h[2])
            continue
        buckets[cur].append(l if outline_like(l) else "- " + l.strip())
    if hits < 2:
        return ""
    out = [title]
    for (name, _), ls in zip(sections, buckets):
        if ls:
            out += ["", name] + ls
    return "\n".join(out)


def outline_like(l):
    return bool(re.match(r"^\s*(?:[□■○●◇◆▶▷※\-–•·*]|\d{1,2}\s*[.)])", l)) or "\t" in l or "|" in l


# ───────────────────────── 2. 줄글을 개조식으로 ─────────────────────────
LEADS = re.compile(r"^(?:이에 대하여|이에 대해|이와 관련하여|이에 따라|이와 함께|이를 위해|또한|그리고|따라서|한편|아울러|이에|이는|이로써|다만|특히|더불어|나아가|그러나|하지만|즉)\s*,?\s*")
# 문장 가운데의 이음말: (찾는 꼴, 앞 조각 끝에 붙일 말)
JOINS = (("하고자 하며", " 예정"), ("하고 있으며", " 중"), ("하고 있고", " 중"), ("되고 있으며", " 중"), ("되고 있고", " 중"), ("하였으며", "함"), ("했으며", "함"), ("하였고", "함"), ("했고", "함"),
         ("되었으며", "됨"), ("됐으며", "됨"), ("되었고", "됨"), (" 있으며", " 있음"), (" 없으며", " 없음"), (" 있고", " 있음"), (" 없고", " 없음"), ("하며", "함"), ("되며", "됨"), ("이며", "임"), ("으며", "음"))
JOIN = re.compile("(" + "|".join(re.escape(a) for a, _ in JOINS) + r"),?\s+")
SQUEEZE = (
    (re.compile(r"([가-힣]+)(?:한|할|하는) 것으로 (?:판단|사료|보여|보이|생각|나타나|나타났|확인|파악)[가-힣]*$"), r"\1함"),
    (re.compile(r"(.+?)(?:인|이라는) 것으로 (?:판단|사료|보여|보이|생각|나타나|나타났|확인|파악)[가-힣]*$"), r"\1임"),
    (re.compile(r"(.+?)(?:하는|차지하는|되는|있는|없는) 것으로 (?:판단|사료|보여|보이|생각|나타나|나타났|확인|파악)[가-힣]*$"), None),
    (re.compile(r"(.+?)할 것으로 (?:판단|예상|기대|전망|보여|보이|사료)[가-힣]*$"), r"\1 예상"),
    (re.compile(r"(.+?)할 필요가 있(?:음|다|습니다)$"), r"\1 필요"),
    (re.compile(r"(.+?)하도록 (?:함|한다|합니다|하겠음|하겠습니다)$"), r"\1함"),
    (re.compile(r"(.+?)하고자 (?:함|한다|합니다)$"), r"\1 예정"),
)
FILL = ((re.compile(r"에 대하여|에 대해서|에 대해"), "에 대해"), (re.compile(r"에 있어서는?|에 있어"), "에서"), (re.compile(r"(?:을|를) 통하여"), "으로"), (re.compile(r"\s{2,}"), " "))
TAIL = {"차지하는": "차지", "하는": "함", "되는": "됨", "있는": "있음", "없는": "없음"}


def squeeze(s):
    """군말을 빼고 끝말을 짧게: '통일할 필요가 있는 것으로 판단됩니다' → '통일 필요'"""
    s = LEADS.sub("", s.strip().rstrip(".").strip())
    for rx, to in FILL:
        s = rx.sub(to, s)
    s = re.sub(r"\s*(?:인|한|하는|할 필요가 있는) 것으로 (?:판단|사료)(?:됩니다|된다|됨)$", lambda m: {"인": "임", "한": "함", "하는": "함"}.get(m.group(0).strip().split(" ")[0], " 필요"), s)
    m = SQUEEZE[2][0].match(s)
    if m:
        tail = s[len(m.group(1)):].split(" 것으로")[0]
        s = m.group(1) + TAIL.get(tail, tail)
    else:
        for rx, to in SQUEEZE:
            if to and rx.match(s):
                s = rx.sub(to, s); break
    s = re.sub(r"\s+", " ", s).strip()
    return outline.short_ending(s)


def is_prose(line):
    """개조식이 아닌 줄글 문장인가"""
    t = line.strip()
    return len(t) >= 28 and not outline_like(t) and not t.startswith(("메모:", "[")) and bool(re.search(r"(?:[가-힣]다|음|함|임|됨)\.?\s*$|[다요]\.\s", t))


def bulletize(text):
    """줄글 한 덩이 → 개조식 줄들"""
    out = []
    tails = dict(JOINS)
    for sent in [p for p in outline.SENT.split(text.strip()) if p.strip()]:
        parts, at = [], 0
        for m in JOIN.finditer(sent):                  # 이음말에서 끊고, 앞 조각의 끝을 맺는 말로 바꾼다
            left = sent[at:m.start()]
            if len(left.strip()) >= 10 and len(sent[m.end():].strip()) >= 10:
                parts.append(left.rstrip() + tails[m.group(1)]); at = m.end()
        parts.append(sent[at:])
        for p in parts:
            q = squeeze(p)
            if len(engine.plain(q)) >= 4:
                out.append(q)
    return out


# ───────────────────────── 3 · 4. 핵심 낱말과 제목 ─────────────────────────
WORD = re.compile(r"[가-힣A-Za-z]{2,}")
STOP = set("년간 최근 건수 관련 전체 각각 대하여 통해서 그리고 그러나 따라서 또한 대한 대해 위한 위해 통해 통한 관련 경우 때문 이후 이전 현재 최근 우리 이번 지난 모든 각종 여러 일부 다른 같은 있는 없는 하는 되는 있음 없음 합니다 있습니다 됩니다 입니다 것으로 "
           "한다 된다 이다 있다 없다 등의 부터 까지 에서 으로 에게 보다 처럼 만큼 정도 가장 매우 더욱 특히 다만 아울러 한편 나타났습니다 판단됩니다 필요 예정 계획 내용 사항 부분 측면 관련하여".split())
JOSA = re.compile(r"(?:으로써|으로서|에서는|에게는|으로는|이라는|에서|에게|으로|부터|까지|처럼|보다|만큼|이나|에는|과는|와는|이며|하고|하여|하는|되는|된|한|할|은|는|이|가|을|를|의|에|와|과|도|로|만)$")


def stem(w):
    for _ in range(2):
        n = JOSA.sub("", w)
        if n == w or len(n) < 2:
            break
        w = n
    return w


def words_of(text):
    return [s for s in (stem(w) for w in WORD.findall(engine.plain(text))) if len(s) >= 2 and s not in STOP]


def doc_words(slides):
    """문서 전체에서 낱말이 나온 횟수 (여러 장에 걸쳐 나오는 낱말이 그 문서의 중심 낱말이다)"""
    c = Counter()
    for sl in slides:
        if sl.get("kind") in ("표지", "맺음"):
            continue
        c.update(set(words_of(sl.get("title", "") + "\n" + "\n".join(engine.body_lines(sl.get("body", ""))))))
    return c


def make_title(lines, freq, limit=18):
    """제목 없는 문단에 제목을 짓는다: 그 문단에 여러 번 나오고 문서에서도 자주 나오는 낱말 두세 개"""
    text = "\n".join(lines); here = Counter(words_of(text)); order = words_of(text)
    if not here:
        return ""
    rank = sorted(here, key=lambda w: (-(here[w] * 2 + min(freq.get(w, 0), 4)), order.index(w)))
    picked = sorted(rank[:3], key=order.index); title = ""
    for w in picked:
        if len(title) + len(w) + 1 > limit and title:
            break
        title = (title + " " + w).strip()
    return title


# ───────────────────────── 5. 내 PPT에서 배우기 ─────────────────────────
def _median(v):
    v = sorted(v)
    return v[len(v) // 2] if v else 0


def learn_habits(decks):
    """decks: [[dict(title, lines=[…])…]…] 전에 만든 PPT들 → 버릇 dict"""
    per, tlen, llen, polite, terse, n = [], [], [], 0, 0, 0
    for deck in decks:
        for sl in deck[1:]:                           # 표지는 뺀다
            ls = [l for l in sl.get("lines", []) if len(l.strip()) >= 2]
            if not ls:
                continue
            n += 1; per.append(len(ls))
            if sl.get("title"):
                tlen.append(len(sl["title"].strip()))
            for l in ls:
                llen.append(len(l.strip()))
                t = l.strip().rstrip(".")
                polite += bool(re.search(r"(?:니다|세요|시오)$", t)); terse += bool(re.search(r"(?:함|임|됨|음|필요|예정|추진|강화|실시|개선)$", t))
    if n < 3:
        return {}
    per_s = sorted(per)
    return dict(decks=len(decks), slides=n, lines=_median(per), lines_max=per_s[min(len(per_s) - 1, int(len(per_s) * 0.9))], title_len=_median(tlen) or 12,
                line_len=_median(llen), tone="polite" if polite > terse * 1.5 else "terse" if terse > polite * 1.5 else "")


def load_habits(path):
    try:
        v = json.load(open(path, encoding="utf-8"))
        return v if isinstance(v, dict) and v.get("slides") else {}
    except Exception:
        return {}


def save_habits(path, h):
    json.dump(h, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


# ───────────────────────── 6. 내 규칙 ─────────────────────────
RULE = re.compile(r"^\s*(내용\s*[:：]\s*)?(.+?)\s*(?:→|->|=>|⇒)\s*(.+?)\s*$")


def parse_rules(text):
    """한 줄에 하나: '낱말 → 할 일' (제목에 그 낱말이 있으면), '내용: 낱말 → 할 일' (내용에 있으면) → [dict(where, word, do)]"""
    out = []
    for l in text.splitlines():
        m = RULE.match(l)
        if m and not l.strip().startswith("#"):
            out.append(dict(where="body" if m.group(1) else "title", word=m.group(2).strip(), do=m.group(3).strip()))
    return out
