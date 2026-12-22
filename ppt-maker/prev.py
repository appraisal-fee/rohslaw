# -*- coding: utf-8 -*-
"""지난 보고와 달라진 점: 지난 문서와 이번 문서에서 같은 이름의 숫자를 찾아 견준다."""
import engine
import numcheck


def table(slides):
    out = {}
    for sl in slides:
        if sl.get("_prev"):
            continue
        for name, v, unit in numcheck.facts(sl)[0]:
            key = (numcheck.norm(name), unit)
            if len(key[0]) >= 2 and not numcheck.SKIP.match(name):
                out.setdefault(key, (engine.plain(name), v))
    return out


def compare(old, new):
    """→ (달라진 것 [(이름, 지난 값, 이번 값, 단위)], 같은 것 수, 이번에 새로 생긴 것 수)"""
    a, b = table(old), table(new)
    changed = [(b[k][0], a[k][1], b[k][1], k[1]) for k in b if k in a and abs(a[k][1] - b[k][1]) > 1e-9]
    same = sum(1 for k in b if k in a and abs(a[k][1] - b[k][1]) <= 1e-9)
    return changed, same, sum(1 for k in b if k not in a)


def slide(changed, label="지난 보고"):
    rows = [f"항목 | {label} | 이번 | 달라진 정도"]
    for name, x, y, unit in changed[:14]:
        d = y - x
        if unit in ("%", "퍼센트"):
            how = f"{'+' if d > 0 else '-'}{numcheck.show(abs(d), '%p')}"
        else:
            how = f"{'+' if d > 0 else '-'}{numcheck.show(abs(d), unit)}" + (f" ({abs(d) / abs(x) * 100:.0f}% {'증가' if d > 0 else '감소'})" if x else "")
        rows.append(f"{name.replace('|', '/')} | {numcheck.show(x, unit)} | {numcheck.show(y, unit)} | {how}")
    return dict(kind="표", title="지난 보고와 달라진 점", body="\n".join(rows), _prev=True)
