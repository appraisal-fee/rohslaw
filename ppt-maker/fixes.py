# -*- coding: utf-8 -*-
"""고칠 방법 고르기: 문제가 있는 장을 고치는 방법 몇 가지를 실제로 만들어 보여 준다."""
import engine
import outline


def _with(sl, **kw):
    n = {k: v for k, v in sl.items() if not k.startswith("_new")}
    n.update(kw)
    return n


def _shape(sl, shape):
    lines = [l for l in sl.get("body", "").splitlines() if not engine.SHAPE.match(l)]
    return _with(sl, body="\n".join((["[모양] " + shape] if shape else []) + lines))


def options(sl):
    """→ [(이름, 설명, [대신 넣을 슬라이드…])]. 첫 번째는 언제나 '그대로 두기'."""
    kind = sl.get("kind", "목록")
    ls = engine.body_lines(sl.get("body", ""))
    extra = [l for l in sl.get("body", "").splitlines() if engine.MEMO.match(l) or engine.ART.match(l)]
    out = [("그대로 두기", "바꾸지 않습니다.", [dict(sl)])]
    if kind == "목록":
        items = engine.parse_items(ls)
        flat = all(l == 0 for l, _ in items)
        if flat and 2 <= len(items) <= 14:
            out.append(("두 줄(2열)로 놓기", "항목을 왼쪽·오른쪽 두 줄로 나눠 한 장에 담습니다.", [_shape(sl, "2열")]))
        if flat and 2 <= len(items) <= 6:
            out.append(("카드로 놓기", "항목마다 카드 하나로 놓습니다.", [_shape(sl, "카드")]))
        tops = [i for i, (l, _) in enumerate(items) if l == 0]
        if len(tops) >= 4:
            cut = tops[len(tops) // 2]
            raw = [l for l in ls]
            # 원래 줄(기호·들여쓰기 포함)을 그대로 둘로 나눈다
            a, b = raw[:cut], raw[cut:]
            if len(raw) == len(items):
                t = sl.get("title", "")
                out.append(("두 장으로 나누기", "내용을 반씩 두 장에 나눕니다.",
                            [_with(sl, title=f"{t} (1)", body="\n".join(a + extra)), _with(sl, title=f"{t} (2)", body="\n".join(b))]))
        tidy = []
        for l in sl.get("body", "").splitlines():
            if engine.MEMO.match(l) or engine.ART.match(l) or engine.SHAPE.match(l) or not l.strip():
                tidy.append(l)
            else:
                head = l[:len(l) - len(l.lstrip())] + (engine.LVL.match(l).group(2) or "-") + " "
                tidy += [head + p for p in outline.tidy_line(engine.strip_mark(l))]
        if "\n".join(tidy) != sl.get("body", ""):
            out.append(("문장 다듬기", "긴 문장을 문장마다 나누고 '~합니다'를 '~함'으로 줄입니다.", [_with(sl, body="\n".join(tidy))]))
        sug = engine.suggest(sl)
        if sug:
            out.append((f"'{sug}'(으)로 바꾸기", f"내용 모양이 '{sug}'에 어울립니다.", [_with(sl, kind=sug)]))
    elif kind == "2단 카드":
        cards = engine.parse_cards(ls)
        if len(cards) > 4:
            half = (len(cards) + 1) // 2
            def text(cs):
                return "\n".join([c for hd, its in cs for c in [hd] + ["- " + i for i in its]])
            t = sl.get("title", "")
            out.append(("두 장으로 나누기", "카드를 반씩 두 장에 나눕니다.", [_with(sl, title=f"{t} (1)", body=text(cards[:half])), _with(sl, title=f"{t} (2)", body=text(cards[half:]))]))
        out.append(("목록으로 바꾸기", "카드 제목과 내용을 단계가 있는 목록으로 놓습니다.",
                    [_with(sl, kind="목록", body="\n".join([c for hd, its in cards for c in ["□ " + hd] + ["  ○ " + i for i in its]] + extra))]))
    elif kind == "표":
        rows = engine.parse_rows(ls)
        if rows and len(rows[0]) == 2 and sum(1 for r in rows[1:] if len(r) > 1 and engine.to_num(r[1]) is not None) >= max(2, len(rows) - 2):
            out.append(("차트로 바꾸기", "숫자를 막대 차트로 보여 줍니다.", [_with(sl, kind="차트")]))
            out.append(("표와 차트를 나란히", "표는 그대로 두고 다음 장에 차트를 넣습니다.", [dict(sl), _with(sl, kind="차트", title=sl.get("title", "") + " (차트)")]))
    return out
