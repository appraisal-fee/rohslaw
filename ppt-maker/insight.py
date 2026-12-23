# -*- coding: utf-8 -*-
"""설명 자동 넣기: 표·차트의 숫자를 읽어 해석 문장을 만들고, 장마다 발표할 말을 만든다. (규칙으로만 동작, 인터넷·AI 없음)

해석은 숫자에서 바로 확인되는 사실(가장 큰 값, 늘고 줄어든 정도, 합계, 비중)만 적는다. 좋다·나쁘다 같은 평가는 하지 않는다.
"""
import re

import engine
import numcheck

NOTE_TAG = "메모: [해석] "
TALK_TAG = "메모: [말] "
ORD = ["첫째", "둘째", "셋째", "넷째", "다섯째"]


def fmt(v, unit=""):
    return numcheck.show(v, unit)


def josa(word, with_final, without):
    """받침에 맞는 토씨를 고른다. (한글로 끝나지 않으면 받침 없는 쪽)"""
    c = str(word).strip()[-1:] if str(word).strip() else ""
    return with_final if "가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 else without


def pct(a, b):
    return abs(b - a) / abs(a) * 100 if a else None


OTHER_OK = re.compile(r"^\s*(합계|총계|총합|소계|계|평균|구분|항목)\s*$")


def series_of(sl, other=False):
    """→ (항목 이름들, [(값 이름, 값들, 단위)], 시기 순서인가)"""
    skip = OTHER_OK if other else numcheck.SKIP            # other: 그래프용 — '기타'도 한 항목으로 센다
    kind = sl.get("kind"); ls = engine.body_lines(sl.get("body", ""))
    if kind == "차트":
        groups, _ = engine.chart_groups(ls)
        if not groups:
            return [], [], False
        c = engine.parse_chart(groups[0])
        cats, ser = c["cats"], [(n, list(v), c["unit"]) for n, v in c["series"]]
    elif kind == "표":
        rows = engine.parse_rows([l for l in ls if not (engine.DASH.match(l) and "|" not in l and "\t" not in l)])
        if len(rows) < 3:
            return [], [], False
        head, body = rows[0], [r for r in rows[1:] if r and not skip.match(str(r[0]))]
        cats, ser = [r[0] for r in body], []
        for c in range(1, len(head)):
            vals = [numcheck.num(r[c]) if c < len(r) else None for r in body]
            if len(vals) >= 2 and all(vals) and len({v[1] for v in vals}) == 1:
                ser.append((head[c], [v[0] for v in vals], vals[0][1]))
    else:
        return [], [], False
    keep = [i for i, c in enumerate(cats) if not skip.match(str(c))]
    cats = [cats[i] for i in keep]; ser = [(n, [v[i] for i in keep if i < len(v)], u) for n, v, u in ser]
    ser = [s for s in ser if len(s[1]) == len(cats)]
    timed = len(cats) >= 2 and sum(1 for c in cats if engine.WHEN.match(str(c))) >= len(cats) * 0.7
    return cats, ser, timed


def one(cats, name, vals, unit, timed, many):
    """한 가지 값에 대한 해석 문장들"""
    out = []; who = f"{name}: " if many else ""
    hi = max(range(len(vals)), key=lambda i: vals[i]); lo = min(range(len(vals)), key=lambda i: vals[i])
    if timed and len(vals) >= 2:
        a, b = vals[0], vals[-1]; p = pct(a, b)
        if a == b:
            out.append(f"{who}{cats[0]} {fmt(a, unit)} → {cats[-1]} {fmt(b, unit)}, 변동 없음")
        else:
            word = "증가" if b > a else "감소"
            size = f"{p:.0f}% {word}" if p is not None and unit not in ("%", "퍼센트") else f"{fmt(abs(b - a), '%p' if unit in ('%', '퍼센트') else unit)} {word}"
            out.append(f"{who}{cats[0]} {fmt(a, unit)} → {cats[-1]} {fmt(b, unit)}, {size}")
        if len(vals) >= 3:
            steps = [vals[i + 1] - vals[i] for i in range(len(vals) - 1)]
            k = max(range(len(steps)), key=lambda i: abs(steps[i]))
            if steps[k]:
                out.append(f"{who}가장 크게 변한 구간은 {cats[k]} → {cats[k + 1]} ({'+' if steps[k] > 0 else '-'}{fmt(abs(steps[k]), unit)})")
            if hi not in (0, len(vals) - 1) or lo not in (0, len(vals) - 1):
                out.append(f"{who}가장 높은 때는 {cats[hi]} ({fmt(vals[hi], unit)}), 가장 낮은 때는 {cats[lo]} ({fmt(vals[lo], unit)})")
    elif len(vals) >= 2 and vals[hi] != vals[lo]:
        out.append(f"{who}가장 높은 항목은 {cats[hi]} ({fmt(vals[hi], unit)}), 가장 낮은 항목은 {cats[lo]} ({fmt(vals[lo], unit)})")
        total = sum(vals)
        if unit not in ("%", "퍼센트") and total > 0 and all(v >= 0 for v in vals) and len(vals) >= 3:
            out.append(f"{who}{cats[hi]} 항목이 전체 {fmt(total, unit)}의 {vals[hi] / total * 100:.0f}%를 차지")
        elif vals[lo] > 0 and vals[hi] / vals[lo] >= 1.5:
            out.append(f"{who}가장 높은 항목이 가장 낮은 항목의 {vals[hi] / vals[lo]:.1f}배")
    if unit not in ("%", "퍼센트") and len(vals) >= 3 and timed:
        out.append(f"{who}합계 {fmt(sum(vals), unit)}, 평균 {fmt(sum(vals) / len(vals), unit)}")
    return out


def describe(sl, limit=3):
    """표·차트 슬라이드의 해석 문장 (limit개까지)"""
    cats, ser, timed = series_of(sl)
    if len(cats) < 2 or not ser:
        return []
    if any(u not in ("%", "퍼센트") for _, _, u in ser):          # 건수와 비율이 함께 있으면 건수로 말한다
        ser = [x for x in ser if x[2] not in ("%", "퍼센트")]
    out = []
    many = len(ser) > 1
    lists = [one(cats, n, v, u, timed, many) for n, v, u in ser[:3]]
    for k in range(3):                               # 값마다 첫 문장부터 고루 싣는다
        for l in lists:
            if k < len(l):
                out.append(l[k])
    if many and ser[0][2] == ser[1][2]:
        (n1, v1, u), (n2, v2, _) = ser[0], ser[1]
        gap = [abs(a - b) for a, b in zip(v1, v2)]; k = max(range(len(gap)), key=lambda i: gap[i])
        if gap[k]:
            out.insert(min(2, len(out)), f"{n1}{josa(n1, '과', '와')} {n2}의 차이가 가장 큰 항목은 {cats[k]} ({fmt(gap[k], u)} 차이)")
    return out[:limit]


def talk(sl, facts=None):
    """이 장에서 할 말 (발표자 메모용)"""
    kind = sl.get("kind", "목록"); title = sl.get("title", "").strip()
    ls = [l for l in engine.body_lines(sl.get("body", "")) if not l.strip().startswith("[")]
    name = f"'{title}'" if title else "이 장"
    if kind == "표지":
        return ""
    if kind == "간지":
        return f"지금부터 {name}에 대해 말씀드리겠습니다."
    if kind == "맺음":
        return "이상으로 발표를 마치겠습니다. 감사합니다."
    if kind in ("표", "차트"):
        facts = describe(sl) if facts is None else facts
        return f"{name}입니다. " + (" ".join(f + "입니다." if not f.endswith(("없음", "차지", "감소", "증가", "배")) else f + "." for f in facts) if facts else "표의 내용을 차례로 말씀드리겠습니다.")
    if kind == "목록":
        tops = [engine.plain(x) for l, x in engine.parse_items(ls) if l == 0]
        if not tops:
            return f"{name}입니다."
        if len(tops) == 1:
            return f"{name}입니다. {tops[0]}."
        head = f"{name}입니다. 모두 {len(tops)}가지를 말씀드리겠습니다. "
        return head + " ".join(f"{ORD[i]}, {t}." for i, t in enumerate(tops[:5])) + (f" 그 밖에 {len(tops) - 5}가지가 더 있습니다." if len(tops) > 5 else "")
    pairs = [engine.split_pair(engine.strip_mark(l)) for l in ls]
    if kind == "절차":
        steps = [a for a, _ in pairs if a]
        return f"{name}입니다. 모두 {len(steps)}단계이며, " + ", ".join(steps[:8]) + " 순서로 진행합니다." if steps else f"{name}입니다."
    if kind == "일정":
        return f"{name}입니다. " + " ".join(f"{a}에는 {b}." for a, b in pairs[:6] if a and b)
    if kind == "숫자":
        return f"{name}입니다. 핵심 숫자는 " + ", ".join(f"{b} {a}" for a, b in pairs[:4] if a and b) + "입니다."
    if kind == "2단 카드":
        cards = [hd for hd, _ in engine.parse_cards(ls)]
        return f"{name}입니다. " + ", ".join(cards[:4]) + ", 이렇게 나누어 말씀드리겠습니다." if cards else f"{name}입니다."
    return f"{name}입니다."


def apply(slides, facts=True, speech=False, on_slide=True):
    """해석(표·차트)과 발표 말을 넣는다. 전에 자동으로 넣은 것은 새것으로 바꾼다. → (해석을 넣은 장 수, 말을 넣은 장 수)"""
    nf = ns = 0
    for sl in slides:
        old = set(sl.get("_ins", []))
        lines = [l for l in sl.get("body", "").splitlines() if l not in old and not l.startswith(NOTE_TAG) and not l.startswith(TALK_TAG)]
        sl.pop("_ins", None)
        found = describe({**sl, "body": "\n".join(lines)}) if sl.get("kind") in ("표", "차트") else []
        if facts and found:
            has_side = any(engine.DASH.match(l) and "|" not in l and "\t" not in l for l in lines)
            wide = sl.get("kind") == "표" and (any(engine.LEAD.match(l) or engine.FOOT.match(l) for l in lines)
                                              or max((len(r) for r in engine.parse_rows([l for l in lines if "|" in l or "\t" in l])), default=0) >= 4)
            if on_slide and not has_side and not wide:    # 내가 쓴 옆 설명이 있으면 건드리지 않는다. 넓은 표는 옆에 두지 않고 메모에만 넣는다
                ins = ["- " + f for f in found]; lines += ins; sl["_ins"] = ins
            if not speech:                                # 발표 말을 넣을 때는 그 안에 해석이 들어간다
                lines += [NOTE_TAG + f for f in found]
            nf += 1
        if speech:
            t = talk({**sl, "body": "\n".join(l for l in lines if not l.startswith("메모:"))}, found if sl.get("kind") in ("표", "차트") else None)
            if t:
                lines.append(TALK_TAG + t); ns += 1
        sl["body"] = "\n".join(lines)
    return nf, ns


def headline(sl):
    """표·차트·숫자 장의 주제어 제목을 '핵심이 담긴 제목'으로 바꾼 것. 만들 수 없으면 ''"""
    title = sl.get("title", "").strip()
    if not title or ":" in title or "→" in title or len(title) > 22:
        return ""
    if sl.get("kind") == "숫자":
        pairs = [engine.split_pair(engine.strip_mark(l)) for l in engine.body_lines(sl.get("body", ""))]
        pairs = [(a, b) for a, b in pairs if a and b]
        return f"{title}: {pairs[0][1]} {pairs[0][0]}" if pairs and len(pairs[0][0]) + len(pairs[0][1]) <= 24 else ""
    cats, ser, timed = series_of(sl)
    if len(cats) < 2 or not ser:
        return ""
    if any(u not in ("%", "퍼센트") for _, _, u in ser):
        ser = [x for x in ser if x[2] not in ("%", "퍼센트")]
    name, vals, unit = ser[0]
    who = f"{name} " if len(ser) > 1 else ""
    if timed:
        a, b = vals[0], vals[-1]; p = pct(a, b)
        if a == b:
            return f"{title}: {who}{cats[0]}부터 {cats[-1]}까지 변동 없음"
        word = "증가" if b > a else "감소"
        size = f"{p:.0f}%" if p is not None and unit not in ("%", "퍼센트") else fmt(abs(b - a), "%p" if unit in ("%", "퍼센트") else unit)
        return f"{title}: {who}{cats[0]} 대비 {cats[-1]} {size} {word}"
    hi = max(range(len(vals)), key=lambda i: vals[i])
    if len(set(vals)) == 1:
        return ""
    total = sum(vals)
    if unit not in ("%", "퍼센트") and total > 0 and all(v >= 0 for v in vals) and len(vals) >= 3:
        return f"{title}: {who}{cats[hi]}{josa(cats[hi], '이', '가')} {vals[hi] / total * 100:.0f}%로 가장 많음"
    return f"{title}: {who}{cats[hi]}{josa(cats[hi], '이', '가')} {fmt(vals[hi], unit)}로 가장 높음"


def chart_type(cats, ser, timed):
    """숫자 모양을 보고 어울리는 그래프를 고른다. → (종류, 까닭)"""
    n = len(cats); vals = ser[0][1] if ser else []; unit = ser[0][2] if ser else ""
    if timed:
        return ("꺾은선", "시기 순서로 이어지는 숫자라 흐름이 보이는 꺾은선이 어울립니다.") if n >= 5 else ("막대", "시기가 몇 개뿐이라 크기를 견주기 쉬운 막대가 어울립니다.")
    if len(ser) == 1 and 2 <= n <= 6 and all(v >= 0 for v in vals) and sum(vals) > 0 and (unit not in ("%", "퍼센트") or 98 <= sum(vals) <= 102):
        return "도넛", "전체에서 차지하는 몫을 보여 주는 숫자라 도넛이 어울립니다."
    if len(ser) > 1 and all(u == ser[0][2] for _, _, u in ser) and all(v >= 0 for _, vs, _ in ser for v in vs) and n <= 6:
        return "누적", "여러 값이 한 항목을 이루고 있어 쌓아 보이는 누적 막대가 어울립니다."
    if n > 6 or max((len(str(c)) for c in cats), default=0) > 6:
        return "가로막대", "항목 이름이 길거나 많아 가로 막대가 읽기 좋습니다."
    return "막대", "항목끼리 크기를 견주는 숫자라 막대가 어울립니다."


def chart_body(cats, ser, ctype):
    """차트 장의 내용 글을 만든다."""
    g = lambda v: f"{v:g}"
    unit = ser[0][2] if ser and all(u == ser[0][2] for _, _, u in ser) else ""
    use = ser[:1] if ctype in ("원", "도넛") else ser[:4]
    out = [f"[{ctype}]"] + ([f"[단위] {unit}"] if unit else [])
    out.append(" | ".join(["구분"] + [n for n, _, _ in use]))
    out += [" | ".join([str(c)] + [g(v[i]) for _, v, _ in use]) for i, c in enumerate(cats)]
    return "\n".join(out)
