# -*- coding: utf-8 -*-
"""왕복 편집: 이 프로그램이 만든 PPT를 파워포인트에서 고친 뒤 다시 넣으면, 무엇이 바뀌었는지 찾아 다듬던 내용에 반영한다."""
import difflib
import re

import engine


def sq(s):
    return re.sub(r"\s+", "", engine.plain(str(s)))


def read(path):
    """PPT의 쪽마다 → dict(title, texts=[문단…], tables=[[줄·칸]…])"""
    from pptx import Presentation
    out = []
    for sl in Presentation(path).slides:
        title = ""
        try:
            title = sl.shapes.title.text_frame.text.strip() if sl.shapes.title is not None else ""
        except Exception:
            title = ""
        texts, tables = [], []
        for sh in sl.shapes:
            if getattr(sh, "has_table", False) and sh.has_table:
                tables.append([[c.text.strip() for c in r.cells] for r in sh.table.rows])
            elif sh.has_text_frame:
                for p in sh.text_frame.paragraphs:
                    t = "".join(r.text for r in p.runs).strip()
                    if t:
                        texts.append(t)
        out.append(dict(title=title, texts=texts, tables=tables))
    return out


def expected(page):
    """프로그램이 그 쪽에 넣었던 글 → (제목, [문단…], [표…])"""
    title, texts, tables = "", [], []
    for o in page.ops:
        if o["op"] == "text":
            ls = [engine.plain(str(l)).strip() for l in o.get("lines", []) if str(l).strip()]
            if o.get("role") == "title" and not title:
                title = "".join(ls)
            texts += ls
        elif o["op"] == "table":
            tables.append([[engine.plain(str(c)).strip() for c in r] for r in o["rows"]])
    return title, texts, tables


def align(pages, found):
    """쪽 ↔ PPT의 쪽 짝짓기 → [(쪽 번호 또는 None, PPT 쪽 번호 또는 None)]"""
    if len(pages) == len(found):
        return [(i, i) for i in range(len(pages))]
    a = [sq(expected(p)[0]) or f"#{i}" for i, (_, p) in enumerate(pages)]; b = [sq(f["title"]) or f"@{i}" for i, f in enumerate(found)]
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out += [(i1 + k, j1 + k) for k in range(i2 - i1)]
        else:
            n = min(i2 - i1, j2 - j1)
            out += [(i1 + k, j1 + k) for k in range(n)]
            out += [(i, None) for i in range(i1 + n, i2)] + [(None, j) for j in range(j1 + n, j2)]
    return out


def changes(slides, pages, found):
    """파워포인트에서 고친 것 → [dict(kind='title'|'line'|'add'|'drop'|'table'|'new'|'gone'|'skip', slide, old, new, …)]"""
    out = []; first = {}
    for n, (idx, _) in enumerate(pages):
        first.setdefault(idx, n)
    prev_slide = -1
    for pi, fi in align(pages, found):
        if pi is None:
            f = found[fi]
            out.append(dict(kind="new", slide=prev_slide, title=f["title"] or (f["texts"][0] if f["texts"] else "새 장"), lines=[t for t in f["texts"] if sq(t) != sq(f["title"])])); continue
        idx, page = pages[pi]
        if fi is None:
            if 0 <= idx < len(slides) and first.get(idx) == pi and not getattr(page, "appendix", False):
                out.append(dict(kind="gone", slide=idx, old=slides[idx].get("title", "")))
            continue
        prev_slide = max(prev_slide, idx)
        if not (0 <= idx < len(slides)) or getattr(page, "appendix", False):
            continue
        sl = slides[idx]; f = found[fi]; etitle, etexts, etables = expected(page)
        if f["title"] and sq(f["title"]) != sq(etitle) and first.get(idx) == pi and sq(etitle) == sq(sl.get("title", "")):
            out.append(dict(kind="title", slide=idx, old=sl.get("title", ""), new=f["title"]))
        eset = {sq(t) for t in etexts}; fset = {sq(t) for t in f["texts"]}
        added = [t for t in f["texts"] if sq(t) not in eset and sq(t) != sq(f["title"]) and not re.fullmatch(r"\d{1,3}", t.strip())]
        removed = [t for t in etexts if sq(t) not in fset and sq(t) != sq(etitle) and not re.fullmatch(r"\d{1,3}", t.strip())]
        lines = sl.get("body", "").split("\n")
        def body_line(text):
            hits = [n for n, l in enumerate(lines) if l.strip() and not engine.MEMO.match(l) and sq(engine.strip_mark(l)) == sq(text)]
            return hits[0] if len(hits) == 1 else -1
        for old in list(removed):
            n = body_line(old)
            best = max(added, key=lambda a: difflib.SequenceMatcher(None, sq(old), sq(a)).ratio(), default=None)
            if best is not None and difflib.SequenceMatcher(None, sq(old), sq(best)).ratio() >= 0.45:
                added.remove(best); removed.remove(old)
                out.append(dict(kind="line" if n >= 0 else "skip", slide=idx, line=n, old=old, new=best))
        for old in removed:
            n = body_line(old)
            if n >= 0:
                out.append(dict(kind="drop", slide=idx, line=n, old=old))
        for new in added:
            out.append(dict(kind="add", slide=idx, new=new) if sl.get("kind") in ("목록", "2단 카드", "절차", "일정") else dict(kind="skip", slide=idx, old="", new=new))
        if sl.get("kind") == "표" and len(etables) == 1 and len(f["tables"]) == 1 and etables[0] != f["tables"][0] and sum(1 for i2, _ in pages if i2 == idx) == 1:
            out.append(dict(kind="table", slide=idx, rows=f["tables"][0], old=f"{len(etables[0])}줄", new=f"{len(f['tables'][0])}줄"))
    return out


def apply(slides, chs, drop_gone=False):
    """고친 것을 다듬던 내용에 반영한다. → 새 슬라이드 목록 (줄 번호가 밀리지 않게 뒤에서부터 고친다)"""
    slides = [dict(s) for s in slides]
    for c in chs:
        if c["kind"] == "title":
            slides[c["slide"]]["title"] = c["new"]; slides[c["slide"]]["_mark"] = "갱신"
        elif c["kind"] == "table":
            sl = slides[c["slide"]]; ls = sl.get("body", "").splitlines()
            is_data = lambda l: ("|" in l or "\t" in l) and not l.startswith("메모:") and not l.strip().startswith("[")
            at = next((i for i, l in enumerate(ls) if is_data(l)), len(ls)); head = [l for l in ls[:at] if not is_data(l)]; rest = [l for l in ls if not is_data(l)]
            sl["body"] = "\n".join(head + [" | ".join(r) for r in c["rows"]] + rest[len(head):]); sl["_mark"] = "갱신"
    by = {}
    for c in chs:
        if c["kind"] in ("line", "drop"):
            by.setdefault(c["slide"], []).append(c)
    for i, cs in by.items():
        lines = slides[i].get("body", "").split("\n")
        for c in sorted(cs, key=lambda c: -c["line"]):
            l = lines[c["line"]]; old = engine.strip_mark(l); at = l.rfind(old)
            if c["kind"] == "line":
                lines[c["line"]] = (l[:at] if at >= 0 else "- ") + c["new"]
            else:
                del lines[c["line"]]
        slides[i]["body"] = "\n".join(lines); slides[i]["_mark"] = "갱신"
    for c in chs:
        if c["kind"] == "add":
            sl = slides[c["slide"]]; ls = sl.get("body", "").split("\n")
            at = next((n for n, l in enumerate(ls) if engine.MEMO.match(l)), len(ls))
            ls.insert(at, "- " + c["new"]); sl["body"] = "\n".join(ls); sl["_mark"] = "갱신"
    gone = sorted({c["slide"] for c in chs if c["kind"] == "gone"}) if drop_gone else []
    news = sorted([c for c in chs if c["kind"] == "new"], key=lambda c: -c["slide"])
    for c in news:
        slides.insert(c["slide"] + 1, dict(kind="목록", title=c["title"], body="\n".join("- " + t for t in c["lines"]), _mark="새로"))
    if gone:
        keep_ids = {id(slides[i]) for i in range(len(slides))}
        # 새 장을 끼워 넣어 번호가 밀렸을 수 있으므로 제목으로 다시 찾는다
        titles = {c["old"] for c in chs if c["kind"] == "gone"}
        slides = [s for s in slides if not (s.get("title", "") in titles and s.get("_mark") != "새로")]
    return slides
