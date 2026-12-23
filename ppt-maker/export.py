# -*- coding: utf-8 -*-
"""발표 원고·요약 문서 내보내기 (인터넷을 쓰지 않음)"""
import engine


def notes_text(slides):
    """슬라이드 제목과 발표자 메모만 모은 발표 원고"""
    out = []
    for i, sl in enumerate(slides, 1):
        ls, notes = engine.body_lines(sl.get("body", ""), True)
        out.append(f"[{i:02d}] {sl.get('title', '').strip() or '(제목 없음)'}")
        out.append(notes if notes else "(메모 없음)")
        out.append("")
    return "\n".join(out)


def summary_docx(slides, path):
    """슬라이드 내용을 글 위주의 요약 문서(워드)로 만든다."""
    import docx
    d = docx.Document()
    first = True
    for sl in slides:
        kind = sl.get("kind", "목록"); title = engine.plain(sl.get("title", "").strip())
        ls = engine.body_lines(sl.get("body", ""))
        if kind == "표지" and first:
            d.add_heading(title or "발표 자료", 0)
            for l in ls[:3]:
                d.add_paragraph(engine.fmt_date(engine.strip_mark(l)))
        elif kind == "간지":
            d.add_heading(title, 1)
        elif kind == "맺음":
            continue
        else:
            d.add_heading(title or "(제목 없음)", 2)
            if kind in ("표", "차트"):
                rows = engine.parse_rows([l for l in ls if not engine.CHART.match(l) and not engine.UNIT.match(l)
                                          and not engine.HILITE.match(l) and not (engine.DASH.match(l) and "|" not in l and "\t" not in l)])
                for l in ls:
                    if engine.DASH.match(l) and "|" not in l and "\t" not in l:
                        d.add_paragraph(engine.plain(engine.strip_mark(l)), style="List Bullet")
                if rows:
                    nc = max(len(r) for r in rows)
                    tb = d.add_table(rows=len(rows), cols=nc); tb.style = "Table Grid"
                    for r, row in enumerate(rows):
                        for c in range(nc):
                            tb.cell(r, c).text = row[c] if c < len(row) else ""
            elif kind == "그림":
                paths, items = engine.picture_paths(ls)
                for it in items:
                    d.add_paragraph(engine.plain(it), style="List Bullet")
                d.add_paragraph(f"(그림 {len(paths)}장)")
            else:
                for lvl, it in engine.parse_items(ls):
                    d.add_paragraph(engine.plain(it), style=("List Bullet", "List Bullet 2", "List Bullet 3")[lvl])
        first = False
    d.save(path)


def onepage(slides, headline=None):
    """한 장 요약본에 실을 내용. → dict(title, meta=[줄…], groups=[(큰 장 이름, [(장 제목, [줄…])…])…], count)
    headline: 표 · 차트 · 숫자 장에서 '핵심이 담긴 제목'을 만들어 주는 함수 (없으면 제목만 싣는다)"""
    title, meta, groups, cur = "", [], [], None
    for sl in slides:
        kind = sl.get("kind", "목록"); t = engine.plain(sl.get("title", "").strip())
        ls = engine.body_lines(sl.get("body", ""))
        if kind == "표지":
            if not title:
                title = t; meta = [engine.fmt_date(engine.strip_mark(l)) for l in ls[:3] if l.strip()]
            continue
        if kind == "맺음" or sl.get("_qa") or sl.get("_sum") or sl.get("_gl") or not t:
            continue
        if kind == "간지":
            cur = [t, []]; groups.append(cur); continue
        if cur is None:
            cur = ["", []]; groups.append(cur)
        lines = []
        if kind in ("표", "차트", "숫자"):
            h = headline(sl) if headline else ""
            if h and ":" in h:
                lines.append(h.split(":", 1)[1].strip())
            if not lines:
                lines += [engine.plain(engine.strip_mark(l)) for l in ls if engine.DASH.match(l) and "|" not in l and "\t" not in l][:2]
        elif kind == "그림":
            lines += [engine.plain(x) for x in engine.picture_paths(ls)[1]][:2]
        elif kind == "2단 카드":
            lines += [engine.plain(hd) + (": " + engine.plain(its[0]) if its else "") for hd, its in engine.parse_cards(ls)][:3]
        else:
            items = engine.parse_items(ls)
            tops = [engine.plain(x) for l, x in items if l == 0] or [engine.plain(x) for _, x in items]
            lines += tops[:3]
        cur[1].append((t, [l if len(l) <= 70 else l[:69] + "…" for l in lines if l]))
    groups = [(g[0], g[1]) for g in groups if g[1]]
    return dict(title=title or "발표 자료", meta=meta, groups=groups, count=len(slides))
