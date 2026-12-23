# -*- coding: utf-8 -*-
"""숫자 계보: 표 · 차트의 숫자(원본)를 기억해 두었다가, 원본이 바뀌면 그 숫자를 옮겨 쓴 다른 장까지 따라 고친다.

· 원본: 표 · 차트 · 대시보드 장의 칸 하나하나 (장 제목 + 줄 이름 + 칸 이름으로 알아본다)
· 따라 고치는 곳: 같은 항목 이름이 나오고 예전 숫자가 그대로 적힌 줄 (목록 · 지표 · 제목 · 그래프 장 · 메모)
· 손으로 다른 숫자를 적어 둔 곳은 고치지 않고 '원본과 다름'으로 알려 준다.
"""
import re

import engine
import insight
import numcheck

norm = numcheck.norm


def cells(sl):
    """그 장의 원본 숫자들 → [(줄 이름, 칸 이름, 값, 단위)]"""
    kind = sl.get("kind"); ls = engine.body_lines(sl.get("body", ""))
    blocks = []
    if kind == "표":
        blocks.append([l for l in ls if ("|" in l or "\t" in l)])
    elif kind == "차트":
        for g in engine.chart_groups(ls)[0]:
            blocks.append([l for l in g if "|" in l or "\t" in l])
    elif kind == "대시보드":
        cur = None
        for l in ls:
            if engine.PANEL.match(l):
                cur = []; blocks.append(cur)
            elif engine.KPI.match(l):
                cur = None
            elif cur is not None and ("|" in l or "\t" in l):
                cur.append(l)
    out = []
    for b in blocks:
        rows = engine.parse_rows(b)
        if len(rows) < 2:
            continue
        head = rows[0] if all(numcheck.num(c) is None for c in rows[0][1:]) else None
        for r in (rows[1:] if head else rows):
            for c in range(1, len(r)):
                v = numcheck.num(r[c])
                if v and str(r[0]).strip():
                    out.append((str(r[0]).strip(), (head[c].strip() if head and c < len(head) else ""), v[0], v[1]))
    return out


def key_of(title, row, col):
    return "|".join((norm(title.split(":")[0].replace("(그래프)", "")), norm(row), norm(col)))


def snapshot(slides):
    """지금 원본 숫자를 모두 적어 둔다. → {열쇠: [값, 단위]}  (그래프 장처럼 표를 옮긴 장은 같은 열쇠가 된다)"""
    out = {}
    for sl in slides:
        if sl.get("kind") == "표":
            for row, col, v, u in cells(sl):
                out[key_of(sl.get("title", ""), row, col)] = [v, u]
    for sl in slides:                       # 표가 없는 차트 · 대시보드의 숫자
        if sl.get("kind") in ("차트", "대시보드"):
            for row, col, v, u in cells(sl):
                out.setdefault(key_of(sl.get("title", ""), row, col), [v, u])
    return out


def changes(slides, ledger):
    """적어 둔 값과 달라진 원본 → [dict(key, title, row, col, old, new, unit, slide)]  (표가 먼저, 그다음 차트 · 대시보드)"""
    out, seen = [], set()
    order = [i for i, s in enumerate(slides) if s.get("kind") == "표"] + [i for i, s in enumerate(slides) if s.get("kind") in ("차트", "대시보드")]
    for i in order:
        sl = slides[i]
        for row, col, v, u in cells(sl):
            k = key_of(sl.get("title", ""), row, col)
            if k in seen:
                continue
            seen.add(k)
            if k in ledger and abs(ledger[k][0] - v) > 1e-9:
                out.append(dict(key=k, title=sl.get("title", "").split(":")[0].replace("(그래프)", "").strip(), row=row, col=col, old=ledger[k][0], new=v, unit=u, slide=i))
    return out


def _token(v):
    g = f"{v:g}" if abs(v) < 1e15 else str(v)
    whole, _, frac = g.partition(".")
    comma = f"{int(whole):,}" if whole.lstrip("-").isdigit() else whole
    body = "(?:" + re.escape(whole) + "|" + re.escape(comma) + ")" + (re.escape("." + frac) if frac else r"(?:\.0+)?")
    return re.compile(r"(?<![\d.,])" + body + r"(?![\d]|[.,]\d)")


def _show(v, like):
    g = f"{v:g}"
    if "," in like:
        whole, _, frac = g.partition(".")
        g = f"{int(whole):,}" + ("." + frac if frac else "")
    return g


def propagate(slides, chs):
    """바뀐 원본을 따라 다른 곳의 숫자를 고친다. → dict(fixed=[(장, 항목, 예전, 새)], differ=[(장, 줄)], redone=해석을 다시 쓴 장 수, titles=다시 쓴 제목 수)"""
    fixed, differ, touched = [], [], set()
    had = {}                                       # 프로그램이 넣은 해석은 먼저 걷어 내고, 숫자를 고친 뒤 새 숫자로 다시 쓴다
    for j, sl in enumerate(slides):
        if sl.get("kind") in ("표", "차트") and (sl.get("_ins") or any(l.startswith(insight.NOTE_TAG) for l in sl.get("body", "").splitlines())):
            had[j] = bool(sl.get("_ins")); insight.apply([sl], facts=False)
    for ch in chs:
        tok = _token(ch["old"]); row = norm(ch["row"]); col = norm(ch["col"])
        words = [w for w in re.findall(r"[가-힣A-Za-z]{2,}", ch["title"])]
        if len(row) < 2:
            continue
        for j, sl in enumerate(slides):
            near = j == ch["slide"] or any(w in sl.get("title", "") for w in words)
            lines = sl.get("body", "").split("\n"); hit = False
            for n, l in enumerate(lines):
                if row not in norm(l):
                    continue
                if not (near or (col and col in norm(l)) or any(w in l for w in words)):
                    continue
                if j == ch["slide"] and ("|" in l or "\t" in l):
                    continue                                   # 원본 표의 줄 자신
                if tok.search(l):
                    lines[n] = tok.sub(lambda m: _show(ch["new"], m.group(0)), l, count=1); hit = True
                    fixed.append((j, ch["row"] + (" " + ch["col"] if ch["col"] else ""), ch["old"], ch["new"]))
                else:
                    a, b = engine.split_pair(l) if not engine.MEMO.match(l) and "|" not in l and "\t" not in l else ("", "")
                    vb = numcheck.num(b) if b else None
                    if vb and norm(engine.strip_mark(a)) in (row, row + col, col + row) and abs(vb[0] - ch["new"]) > 1e-9:
                        differ.append((j, engine.plain(engine.strip_mark(l))))
            if hit:
                sl["body"] = "\n".join(lines); touched.add(j)
            t = sl.get("title", "")
            if row in norm(t) and near and tok.search(t.split(":", 1)[-1] if ":" in t else ""):
                head, _, tail = t.partition(":")
                sl["title"] = head + ":" + tok.sub(lambda m: _show(ch["new"], m.group(0)), tail, count=1); touched.add(j)
        touched.add(ch["slide"])
    redone = titles = 0
    for j, side in had.items():
        insight.apply([slides[j]], facts=True, on_slide=side); redone += 1 if j in touched else 0
    for j in sorted(touched):
        sl = slides[j]
        t = sl.get("title", "")
        if sl.get("kind") in ("표", "차트", "숫자") and ":" in t:
            h = insight.headline(dict(sl, title=t.split(":")[0].strip()))
            if h and h != t:
                sl["title"] = h; titles += 1
    return dict(fixed=fixed, differ=differ, redone=redone, titles=titles)
