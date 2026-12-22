# -*- coding: utf-8 -*-
"""숫자 어긋남 감시: 장마다 다른 숫자, 틀린 합계, 100이 안 되는 비율을 찾는다."""
import re

import engine

NUM = re.compile(r"^\s*([-+]?\d[\d,]*\.?\d*)\s*([^\d\s]{0,4})\s*$")
TOTAL = re.compile(r"^\s*(합계|총계|총합|계)\s*$")
SKIP = re.compile(r"^\s*(합계|총계|총합|소계|계|평균|기타|그 외|구분|항목)\s*$")


def num(cell):
    m = NUM.match(engine.plain(str(cell)).replace("**", ""))
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", "")), m.group(2)
    except ValueError:
        return None


def show(v, unit):
    return (f"{v:,.2f}".rstrip("0").rstrip(".")) + unit


def norm(label):
    return re.sub(r"[\s·:：()\[\]]", "", engine.plain(label).replace("**", ""))


def facts(sl):
    """→ (낱낱 사실 [(이름, 값, 단위)], 표 [줄…])"""
    kind = sl.get("kind", "목록"); ls = engine.body_lines(sl.get("body", ""))
    out, rows = [], []
    if kind == "표":
        rows = engine.parse_rows([l for l in ls if not (engine.DASH.match(l) and "|" not in l and "\t" not in l)])
        if rows:
            head = rows[0]
            for r in rows[1:]:
                for c in range(1, len(r)):
                    v = num(r[c])
                    if v and c < len(head):
                        out.append((f"{r[0]} {head[c]}" if len(head) > 2 else r[0], v[0], v[1]))
    elif kind in ("목록", "숫자", "차트"):
        pairs = []
        for l in ls:
            if l.strip().startswith("["):
                continue
            a, b = engine.split_pair(l)
            a, b = engine.strip_mark(a), b
            if not b:
                continue
            va, vb = num(a), num(b)
            if vb and not va:
                out.append((a, vb[0], vb[1])); pairs.append([a, b])
            elif va and not vb:
                out.append((b, va[0], va[1])); pairs.append([b, a])
        rows = [["항목", "값"]] + pairs if pairs else []
    return out, rows


def find(slides):
    """→ {슬라이드 번호: [알림…]}"""
    out = {}
    seen = {}                                  # (이름, 단위) → {값: [슬라이드 번호]}
    for i, sl in enumerate(slides):
        fs, rows = facts(sl)
        m = []
        for name, v, unit in fs:
            key = norm(name)
            if len(key) >= 3 and not SKIP.match(name) and not engine.WHEN.match(name):
                seen.setdefault((key, unit), {}).setdefault(v, []).append((i, name))
        if len(rows) >= 4:                     # 합계 줄 확인
            body = [r for r in rows[1:] if r and not SKIP.match(str(r[0]))]
            for r in rows[1:]:
                if r and TOTAL.match(str(r[0])):
                    for c in range(1, len(r)):
                        t = num(r[c]); vals = [num(b[c]) for b in body if c < len(b)]
                        if t and len(vals) >= 2 and all(vals) and all(v[1] == t[1] for v in vals) and t[1] != "%":
                            total = sum(v[0] for v in vals)
                            if abs(total - t[0]) > 0.51:
                                col = rows[0][c] if c < len(rows[0]) and len(rows[0]) > 2 else ""
                                m.append(f"합계가 맞지 않습니다: {col + ' ' if col else ''}적힌 값 {show(*t)}, 더한 값 {show(total, t[1])}")
        if len(rows) >= 3:                     # 비율의 합
            for c in range(1, max(len(r) for r in rows)):
                vals = [num(r[c]) for r in rows[1:] if c < len(r) and not SKIP.match(str(r[0]))]
                if len(vals) >= 2 and all(vals) and all(v[1] in ("%", "퍼센트") for v in vals):
                    total = sum(v[0] for v in vals)
                    if 95 <= total <= 105 and abs(total - 100) > 0.11:
                        m.append(f"비율을 더하면 {show(total, '%')}입니다 (100%가 아님)")
        if m:
            out[i] = m
    for (key, unit), vals in seen.items():
        where = sorted({i for v in vals.values() for i, _ in v})
        if len(vals) > 1 and len(where) > 1:
            name = next(iter(vals.values()))[0][1]
            text = ", ".join(f"{min(i for i, _ in v) + 1}장 {show(val, unit)}" for val, v in sorted(vals.items(), key=lambda x: min(i for i, _ in x[1])))
            for i in where:
                out.setdefault(i, []).append(f"'{engine.plain(name)}' 숫자가 장마다 다릅니다: {text}")
    return out
