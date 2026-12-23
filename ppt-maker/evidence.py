# -*- coding: utf-8 -*-
"""근거 추적: 슬라이드의 문장마다 원문 어느 줄에서 왔는지 찾아 달고, 근거가 없는 문장을 가려낸다."""
import difflib
import re

import engine

TAG = "메모: [근거] "
NONE = "메모: [근거 없음] "
STATES = ("원문 그대로", "다듬은 문장", "프로그램이 만든 것", "근거 없음")


def squeeze(s):
    return re.sub(r"[\s·,.:：()\[\]\-–—•▪○●□■▶◆|]", "", engine.plain(str(s)))


def shown_lines(sl):
    """화면에 나오는 내용 줄 (꼬리표 · 메모 · 표의 숫자 줄은 뺀다)"""
    out = []
    for l in engine.body_lines(sl.get("body", "")):
        if l.strip().startswith("[") or not l.strip():
            continue
        if ("|" in l or "\t" in l) and sl.get("kind") in ("표", "차트", "대시보드"):
            continue
        out.append(l)
    return out


def trace(slides, source=""):
    """→ [dict(slide, text, state, source)]"""
    pool = [l.strip() for l in source.splitlines() if l.strip()]
    pool_sq = {squeeze(l): l for l in pool if len(squeeze(l)) >= 2}
    out = []
    for i, sl in enumerate(slides):
        if sl.get("kind") in ("표지", "간지", "맺음"):
            continue
        own = [l.strip() for l in sl.get("_src", "").splitlines() if l.strip()]
        own_sq = {squeeze(l): l for l in own if len(squeeze(l)) >= 2}
        made = set(sl.get("_ins", []))
        auto = bool(sl.get("_sum") or sl.get("_qa") or sl.get("_gl")) or sl.get("title", "").endswith("(그래프)")
        if auto:                                          # 다른 장을 모아 프로그램이 만든 장은 한 줄로만 적는다
            out.append(dict(slide=i, text="(이 장 전체)", state=STATES[2], source="", whole=True)); continue
        for l in shown_lines(sl):
            text = engine.plain(engine.strip_mark(l)); sq = squeeze(text)
            if len(sq) < 2:
                continue
            if l in made:
                out.append(dict(slide=i, text=text, state=STATES[2], source="")); continue
            if sq in own_sq or sq in pool_sq:
                out.append(dict(slide=i, text=text, state=STATES[0], source=own_sq.get(sq) or pool_sq[sq])); continue
            best, score = "", 0.0
            for cand in own + ([] if own else pool):
                cs = squeeze(cand)
                if not cs:
                    continue
                r = 1.0 if (sq in cs or cs in sq) and min(len(sq), len(cs)) >= 4 else difflib.SequenceMatcher(None, sq, cs).ratio()
                if r > score:
                    best, score = cand, r
            if score < 0.55 and own:                      # 그 장의 원문에 없으면 문서 전체에서 한 번 더 찾는다
                for cand in pool:
                    cs = squeeze(cand)
                    r = 1.0 if (sq in cs or cs in sq) and min(len(sq), len(cs)) >= 4 else difflib.SequenceMatcher(None, sq, cs).ratio()
                    if r > score:
                        best, score = cand, r
            if score >= 0.55:
                out.append(dict(slide=i, text=text, state=STATES[1], source=best))
            else:
                out.append(dict(slide=i, text=text, state=STATES[3], source=""))
    return out


def clear(sl):
    sl["body"] = "\n".join(l for l in sl.get("body", "").split("\n") if not l.startswith(TAG) and not l.startswith(NONE))


def annotate(slides, rows):
    """발표자 메모에 근거를 단다. → 메모를 단 장 수"""
    by = {}
    for r in rows:
        by.setdefault(r["slide"], []).append(r)
    for sl in slides:
        clear(sl)
    for i, rs in by.items():
        add = []
        same = sum(1 for r in rs if r["state"] == STATES[0])
        if same:
            add.append(f"{TAG}원문 그대로 옮긴 줄 {same}개")
        cut = lambda s, n=46: s if len(s) <= n else s[:n - 1] + "…"
        for r in rs:
            if r["state"] == STATES[1]:
                add.append(f"{TAG}{cut(r['text'], 30)}  ←  원문: {cut(engine.plain(engine.strip_mark(r['source'])))}")
            elif r["state"] == STATES[2] and r.get("whole"):
                add.append(f"{TAG}이 장은 프로그램이 다른 장의 내용을 모아 만든 장입니다. 근거는 해당 장을 보세요.")
            elif r["state"] == STATES[2]:
                add.append(f"{TAG}{cut(r['text'], 30)}  ←  프로그램이 표 · 차트의 숫자에서 만든 문장")
            elif r["state"] == STATES[3]:
                add.append(f"{NONE}{cut(r['text'], 40)}  (원문에서 찾지 못함 · 직접 넣은 문장이면 출처를 준비하세요)")
        slides[i]["body"] = (slides[i].get("body", "").rstrip("\n") + "\n" + "\n".join(add)).strip("\n")
    return len(by)


def to_docx(path, slides, rows, title=""):
    """근거 대조표 (워드)"""
    import docx
    d = docx.Document(); d.add_heading((title or "발표 자료") + " 근거 대조표", 1)
    counts = {s: sum(1 for r in rows if r["state"] == s) for s in STATES}
    d.add_paragraph(" · ".join(f"{s} {n}개" for s, n in counts.items()))
    tb = d.add_table(rows=1, cols=4); tb.style = "Table Grid"
    for c, name in enumerate(("장", "슬라이드의 문장", "근거 (원문)", "구분")):
        tb.cell(0, c).text = name
    for r in rows:
        cs = tb.add_row().cells
        cs[0].text = f"{r['slide'] + 1:02d} {engine.plain(slides[r['slide']].get('title', ''))[:20]}"; cs[1].text = r["text"]
        cs[2].text = engine.plain(engine.strip_mark(r["source"])) if r["source"] else ("(프로그램이 숫자에서 만든 문장)" if r["state"] == STATES[2] else "(원문에서 찾지 못함)")
        cs[3].text = r["state"]
    d.save(path)
