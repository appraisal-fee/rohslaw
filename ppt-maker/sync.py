# -*- coding: utf-8 -*-
"""원본과 슬라이드 묶기: 원문 묶음과 슬라이드의 대응을 기억해 두고, 개정본이 오면 바뀐 곳만 갱신한다.

사람이 손본 슬라이드는 덮어쓰지 않는다. 원문도 바뀌고 슬라이드도 손봤으면 '충돌'로 두어 사람이 고르게 한다.
"""
import difflib

import outline


def edited(sl):
    """자동으로 만든 뒤 사람이 손봤는가"""
    return "_auto" in sl and [sl.get("kind", "목록"), sl.get("title", ""), sl.get("body", "")] != sl["_auto"]


def _norm(s):
    return " ".join((s or "").split())


def merge(old, new_text, finalize):
    """개정본을 반영한다.

    old: 지금 슬라이드 목록 (각 장의 '_src'에 만들 때의 원문 묶음이 들어 있음)
    new_text: 개정된 원문
    finalize(slides): 새로 나눈 슬라이드에 기억한 고침·기준 상태를 입히는 함수
    → (새 슬라이드 목록, 결과 dict)
    """
    new = outline.parse_outline(new_text)
    finalize(new)
    used = set()
    rep = dict(same=0, updated=0, added=0, removed=0, conflict=0, kept_deleted=0)
    pairs = []                                   # (새 슬라이드, 맞는 옛 슬라이드 번호 또는 None)

    def pick(test):
        for j, o in enumerate(old):
            if j not in used and "_src" in o and test(o):
                used.add(j)
                return j
        return None

    for n in new:                                # 1) 원문이 그대로인 묶음
        j = pick(lambda o: _norm(o["_src"]) == _norm(n["_src"]))
        pairs.append([n, j, j is not None])
    for p in pairs:                              # 2) 제목이 같은 묶음
        if p[1] is None:
            t = _norm(p[0]["_src"].split("\n")[0])
            p[1] = pick(lambda o: _norm(o["_src"].split("\n")[0]) == t)
    for p in pairs:                              # 3) 내용이 많이 닮은 묶음
        if p[1] is None:
            best, score = None, 0.6
            for j, o in enumerate(old):
                if j not in used and "_src" in o:
                    r = difflib.SequenceMatcher(None, _norm(o["_src"]), _norm(p[0]["_src"])).ratio()
                    if r > score:
                        best, score = j, r
            if best is not None:
                used.add(best); p[1] = best

    out, where = [], {}                          # where: 옛 슬라이드 번호 → 결과에서의 자리
    for n, j, same in pairs:
        if j is None:
            n["_mark"] = "새로"; rep["added"] += 1; out.append(n)
            continue
        o = old[j]
        if same:
            o.pop("_mark", None); o.pop("_new", None); rep["same"] += 1; out.append(o)
        elif edited(o):
            o["_new"] = {k: v for k, v in n.items()}; o["_mark"] = "충돌"; rep["conflict"] += 1; out.append(o)
        else:
            n["_mark"] = "갱신"; rep["updated"] += 1; out.append(n)
        where[j] = len(out) - 1

    # 개정본에 없는 옛 슬라이드: 손수 추가했거나 손본 것은 남기고, 손대지 않은 것은 뺀다
    offset = 0
    last = -1
    for j, o in enumerate(old):
        if j in where:
            last = where[j] + offset
            continue
        manual = "_src" not in o
        if manual or edited(o):
            if not manual:
                o["_mark"] = "원문 삭제"; rep["kept_deleted"] += 1
            out.insert(last + 1, o); offset += 1; last += 1
        else:
            rep["removed"] += 1
    return out, rep


def resolve(slides, i, take_new):
    """충돌을 정리한다. take_new=True면 개정본 내용으로, False면 내가 손본 내용을 그대로 둔다."""
    sl = slides[i]
    new = sl.pop("_new", None)
    if new is None:
        return
    if take_new:
        new["_mark"] = "갱신"; slides[i] = new
    else:
        sl["_src"] = new["_src"]; sl.pop("_mark", None)
