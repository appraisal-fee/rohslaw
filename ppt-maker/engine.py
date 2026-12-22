# -*- coding: utf-8 -*-
"""PPT 자동 만들기 - 슬라이드 생성 엔진 (디자인 14종)

슬라이드를 '그리기 명령' 목록으로 만든 뒤, 같은 명령으로
PPT 파일(python-pptx)과 화면 미리보기(app.py)를 모두 그린다.
"""
import math
import os
import re

import art

W, H = 13.333, 7.5
FONT = "맑은 고딕"
KINDS = ["표지", "간지", "목록", "2단 카드", "표", "차트", "절차", "일정", "숫자", "그림", "맺음"]

# 일괄 설정 (모든 슬라이드에 한꺼번에 적용)
DEFAULT_OPT = dict(font="맑은 고딕", scale=1.0, spacing=1.0, title_align="l", body_align="l", marker="",
                   primary="", accent="", footer="", show_no=True, pdf=False,
                   deco_art=True, auto_art=True)
OPT = dict(DEFAULT_OPT)


def set_opt(opt=None):
    OPT.clear(); OPT.update(DEFAULT_OPT); OPT.update(opt or {})


def S(size):
    """내용 글자 크기에 '글자 크기' 설정을 곱한다."""
    return max(9, round(size * OPT["scale"]))


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def mix(a, b, r):
    """색 a에 색 b를 r만큼 섞는다."""
    return "".join(f"{round(x + (y - x) * r):02X}" for x, y in zip(_rgb(a), _rgb(b)))


def contrast(h):
    r, g, b = _rgb(h)
    return "FFFFFF" if (r * 299 + g * 587 + b * 114) / 1000 < 150 else "1F2326"


def themed(t):
    """디자인에 일괄 설정(글머리표·색)을 입힌다."""
    t = dict(t)
    if OPT["marker"]:
        t["marker"] = OPT["marker"]
    if OPT["accent"]:
        t["accent"] = OPT["accent"]
    p = OPT["primary"]
    if p and t["layout"] != "dark":
        old = t["primary"]; t["primary"] = p; t["on_primary"] = contrast(p)
        if t["title"] == old:
            t["title"] = p
        elif t["title"] != "FFFFFF":
            t["title"] = mix(p, "000000", 0.35)
        if t["surface"] != "FFFFFF":
            t["surface"] = mix(p, "FFFFFF", 0.92)
        if t["bg"] != "FFFFFF":
            t["bg"] = mix(p, "FFFFFF", 0.93)
    return t


def palette(t, k):
    dark = t["layout"] == "dark"
    base = [t["accent"], t["primary"]] if dark else [t["primary"], t["accent"]]
    base += [t["muted"], mix(base[0], t["bg"], 0.45), mix(base[1], t["bg"], 0.45), mix(t["muted"], t["bg"], 0.5)]
    return [base[i % len(base)] for i in range(k)]


def T(name, layout, bg, surface, primary, accent, title, text, muted, on_primary="FFFFFF", marker="square"):
    return dict(name=name, layout=layout, bg=bg, surface=surface, primary=primary, accent=accent,
                title=title, text=text, muted=muted, on_primary=on_primary, marker=marker)


THEMES = [
    T("단정한 남색",    "panel",   "FFFFFF", "EEF2FB", "1E2761", "E0A526", "1E2761", "2B2F3A", "7A8194", marker="square"),
    T("숲과 이끼",      "panel",   "FFFFFF", "EEF4E6", "2C5F2D", "97BC62", "23482A", "2B332B", "76836F", marker="num"),
    T("한밤 보고",      "dark",    "141A33", "222A4D", "CADCFC", "F2B544", "FFFFFF", "E3E8F5", "9AA5C4", on_primary="141A33", marker="dot"),
    T("먹색 간결",      "dark",    "1F2326", "2E3438", "E8E8E8", "FF6B4A", "FFFFFF", "E6E6E6", "9BA3A8", on_primary="1F2326", marker="num"),
    T("깊은 바다",      "band",    "FFFFFF", "E8F2F7", "065A82", "F28C28", "FFFFFF", "23323B", "6F8591", marker="square"),
    T("버건디 정장",    "band",    "FFFFFF", "F6ECEE", "7A1F2B", "C9A14A", "FFFFFF", "33262A", "8A7479", marker="num"),
    T("청록 신뢰",      "circle",  "F3FAFA", "FFFFFF", "028090", "F45B69", "03515B", "263A3D", "6E8B8F", marker="num"),
    T("산호 활기",      "circle",  "FFF7F5", "FFFFFF", "F96167", "2F3C7E", "2F3C7E", "33364A", "8A8DA3", marker="dot"),
    T("하늘 카드",      "card",    "E6F0FA", "FFFFFF", "2A6FDB", "FF8A3D", "173A6E", "26364D", "6F84A3", marker="square"),
    T("세이지 차분",    "card",    "E4EEE9", "FFFFFF", "4F7F73", "D9793B", "2E4D45", "2C3A36", "74897F", marker="dot"),
    T("보라 저녁",      "side",    "FFFFFF", "F2EEFA", "4B2E83", "F2A541", "FFFFFF", "2E2A3A", "827A99", marker="num"),
    T("테라코타",       "side",    "FFFFFF", "F7EEEA", "B85042", "3D5A6C", "FFFFFF", "3A2C29", "917D77", marker="square"),
    T("흑백 굵은 글씨", "minimal", "FFFFFF", "F2F2F2", "111111", "E63946", "111111", "222222", "8C8C8C", marker="dash"),
    T("금빛 모서리",    "corner",  "FFFFFF", "F5F1E6", "1F3A4D", "D4A017", "1F3A4D", "2A3A44", "7C8A93", marker="square"),
]


# ───────────────────────── 그리기 명령 ─────────────────────────
class Page:
    def __init__(self, bg):
        self.bg = bg
        self.ops = []
        self.notes = ""


def box(s, x, y, w, h, fill, kind="rect", radius=0.05, flip="", role=""):
    s.ops.append(dict(op="box", x=x, y=y, w=w, h=h, fill=fill, kind=kind, radius=radius, flip=flip, role=role))


def text(s, x, y, w, h, value, size, color, bold=False, align="l", anchor="t", spacing=1.1, role=""):
    lines = value if isinstance(value, list) else [value]
    s.ops.append(dict(op="text", x=x, y=y, w=w, h=h, lines=[str(v) for v in lines], size=size,
                      color=color, bold=bold, align=align, anchor=anchor, spacing=spacing, role=role))


def num_text(s, *a, **k):
    if OPT["show_no"]:
        text(s, *a, **k)


def chart(s, x, y, w, h, ctype, cats, series, t):
    k = len(cats) if ctype == "원" else len(series)
    s.ops.append(dict(op="chart", x=x, y=y, w=w, h=h, ctype=ctype, cats=cats, series=series,
                      colors=palette(t, max(1, k)), color=t["text"], grid=mix(t["muted"], t["bg"], 0.6), size=S(14)))


def picture(s, x, y, w, h, path):
    s.ops.append(dict(op="pic", x=x, y=y, w=w, h=h, path=path))


def table(s, x, y, w, h, rows, t, size):
    dark = t["layout"] == "dark"
    s.ops.append(dict(op="table", x=x, y=y, w=w, h=h, rows=rows, size=size,
                      head_fill=t["accent"] if dark else t["primary"],
                      head_color=t["bg"] if dark else t["on_primary"],
                      fill_a=t["bg"] if dark else "FFFFFF",
                      fill_b=t["bg"] if t["surface"] == "FFFFFF" else t["surface"],
                      color=t["text"]))


# ───────────────────────── 글자 폭 어림 ─────────────────────────
def wlen(s):
    return sum(0.93 if ord(c) > 0x2E80 else (0.3 if c == " " else 0.56) for c in s)


def nlines(s, size, w):
    cap = max(1.0, w * 72 / (size * 0.97))
    return max(1, math.ceil(wlen(s) / cap))


def fit_title(title, w, sizes):
    for sz in sizes:
        if nlines(title, sz, w) <= 1:
            return sz
    return sizes[-1]


def page_no(s, t, n, color=None, x=W - 1.6, y=H - 0.62):
    num_text(s, x, y, 0.7, 0.3, f"{n:02d}", 11, color or t["muted"], align="r")


# ───────────────────────── 표지 ─────────────────────────
TITLE_ART = {   # 틀 모양 → (x, y, 크기, 바탕색 열쇠)
    "panel": (1.0, 2.3, 2.6, "primary"), "dark": (W - 2.75, 0.15, 2.1, "surface"), "band": (W - 4.0, 1.0, 2.7, "primary"),
    "circle": (W - 4.3, 0.5, 3.4, "primary"), "card": (W - 4.6, 2.2, 2.4, "surface"), "side": (1.85, 2.3, 2.9, "bg"),
    "minimal": (W - 3.9, 1.5, 2.6, "bg"), "corner": (W - 4.7, 0.7, 2.2, "bg"),
}


def title_art(s, t, name):
    x, y, size, key = TITLE_ART[t["layout"]]
    back = t[key]
    fore = t["on_primary"] if key == "primary" else (t["accent"] if t["layout"] == "dark" else t["primary"])
    art_pic(s, name, x, y, size, mix(back, fore, 0.55 if key == "primary" else 0.8), mix(back, fore, 0.22 if key == "primary" else 0.3))


def title_page(t, title, sub="", meta="", pic=""):
    s = _title_page(t, title, sub, meta, bool(pic))
    if pic:
        title_art(s, t, pic)
    return s


def _title_page(t, title, sub, meta, pic):
    s = Page(t["bg"]); lay = t["layout"]
    P, A = t["primary"], t["accent"]
    if lay == "panel":
        box(s, 0, 0, 4.6, H, P)
        box(s, 0.7, 0.7, 0.5, 0.5, A)
        text(s, 0.7, H - 1.2, 3.4, 0.4, meta, 13, t["on_primary"], anchor="b")
        text(s, 5.4, 1.6, 7.2, 2.6, title, 40, t["title"], True, anchor="b")
        text(s, 5.4, 4.5, 7.2, 0.8, sub, 18, t["muted"])
    elif lay == "dark":
        box(s, W - 3.4, -1.2, 4.6, 4.6, t["surface"], "oval")
        box(s, W - 2.2, 2.6, 0.9, 0.9, A, "oval")
        text(s, 0.9, 1.7, 9.0, 2.6, title, 44, t["title"], True, anchor="b")
        text(s, 0.9, 4.6, 9.0, 0.8, sub, 18, t["muted"])
        text(s, 0.9, H - 1.0, 6.0, 0.4, meta, 13, t["primary"])
    elif lay == "band":
        box(s, 0, 0, W, 4.7, P)
        text(s, 0.9, 1.2, 8.0 if pic else 11.5, 3.0, title, 44, t["on_primary"], True, anchor="b")
        box(s, 0.9, 5.25, 0.32, 0.32, A, "oval")
        text(s, 1.45, 5.15, 8.5, 0.5, sub, 18, t["text"], anchor="m")
        text(s, 1.45, 5.85, 8.5, 0.4, meta, 13, t["muted"])
    elif lay == "circle":
        box(s, W - 5.6, -1.6, 7.6, 7.6, P, "oval")
        box(s, W - 6.6, 4.9, 1.5, 1.5, A, "oval")
        text(s, 0.9, 1.3, 6.4, 3.0, title, 40, t["title"], True, anchor="b")
        text(s, 0.9, 4.6, 6.0, 0.8, sub, 18, t["muted"])
        text(s, 0.9, H - 1.0, 6.0, 0.4, meta, 13, t["muted"])
    elif lay == "card":
        s.bg = P
        box(s, 1.4, 1.5, W - 2.8, H - 3.0, t["surface"], "round", 0.07)
        box(s, 2.1, 2.05, 0.42, 0.42, A, "oval")
        text(s, 2.1, 2.6, W - (7.2 if pic else 4.2), 1.6, title, 38, t["title"], True, anchor="b")
        text(s, 2.1, 4.4, W - 4.2, 0.5, sub, 18, t["muted"])
        text(s, 2.1, 5.15, W - 4.2, 0.4, meta, 13, t["muted"])
    elif lay == "side":
        box(s, W / 2, 0, W / 2, H, P)
        box(s, W / 2 + 0.9, 0.9, 0.5, 0.5, A, "oval")
        text(s, W / 2 + 0.9, 1.6, W / 2 - 1.8, 2.8, title, 38, t["on_primary"], True, anchor="b")
        text(s, W / 2 + 0.9, 4.7, W / 2 - 1.8, 0.8, sub, 17, t["on_primary"])
        if not pic:
            box(s, 0.9, 0.9, 2.2, 2.2, t["surface"], "oval")
        text(s, 0.9, H - 1.3, 5.0, 0.4, meta, 13, t["muted"], anchor="b")
    elif lay == "minimal":
        box(s, 0.9, 1.0, 0.55, 0.55, A, "oval")
        text(s, 0.9, 1.9, 8.0 if pic else 11.5, 2.6, title, 54, t["title"], True, anchor="b")
        text(s, 0.9, 4.8, 9.0, 0.6, sub, 20, t["muted"])
        text(s, 0.9, H - 1.0, 6.0, 0.4, meta, 13, t["text"], True)
    elif lay == "corner":
        box(s, W - 6.0, H - 6.0, 6.0, 6.0, P, "tri", flip="h")
        box(s, W - 2.6, H - 2.6, 2.6, 2.6, A, "tri", flip="h")
        text(s, 0.9, 1.5, 7.6 if pic else 8.0, 2.6, title, 42, t["title"], True, anchor="b")
        text(s, 0.9, 4.4, 7.0, 0.8, sub, 18, t["muted"])
        text(s, 0.9, H - 1.0, 6.0, 0.4, meta, 13, t["muted"])
    return s


# ───────────────────────── 간지 · 맺음 ─────────────────────────
def section_page(t, title, label="", sub="", pic=""):
    lay = t["layout"]
    if lay in ("dark", "minimal"):
        bg, fg, soft, deco = t["bg"], t["title"], t["muted"], t["surface"]
    else:
        bg, fg, soft, deco = t["primary"], t["on_primary"], t["on_primary"], None
    s = Page(bg)
    A = t["accent"]
    if lay in ("circle", "dark"):
        box(s, W - 4.2, H - 4.2, 6.0, 6.0, deco or t["accent"], "oval")
    elif lay == "corner":
        box(s, W - 3.4, H - 3.4, 3.4, 3.4, A, "tri", flip="h")
    elif lay in ("card", "side"):
        box(s, W - 2.6, 0.9, 1.7, 1.7, deco or t["accent"], "oval")
    else:
        box(s, W - 1.7, 0.9, 0.8, 0.8, A, "rect" if t["marker"] == "square" else "oval")
    if pic:
        if lay in ("circle", "dark"):
            ring = deco or t["accent"]; ink = contrast(ring) if lay == "circle" else fg
            art_pic(s, pic, W - 3.45, H - 3.35, 2.5, mix(ring, ink, 0.75), mix(ring, ink, 0.3))
        else:
            art_pic(s, pic, W - 4.6, 2.5, 3.0, mix(bg, fg, 0.6), mix(bg, fg, 0.25))
    if label:
        text(s, 0.9, 1.9, 4.0, 1.0, label, 54, A, True, anchor="b")
    two = nlines(title, 40, 7.6 if pic else 10.0) > 1
    text(s, 0.9, 3.1, 7.6 if pic else 10.0, 1.8, title, 40, fg, True)
    if sub:
        text(s, 0.9, 5.0 if two else 4.2, 10.0, 0.6, sub, 18, soft)
    return s


# ───────────────────────── 내용 슬라이드 틀 ─────────────────────────
def content_frame(t, title, n):
    """틀을 그리고 (쪽, 본문 영역, 안쪽 카드색)을 돌려준다."""
    s = Page(t["bg"]); lay = t["layout"]
    P, A = t["primary"], t["accent"]; inner = t["surface"]
    area = (0.9, 1.9, W - 1.8, 4.7)
    if lay == "panel":
        box(s, 0.9, 0.78, 0.3, 0.3, A, role="deco")
        text(s, 1.4, 0.6, 10.3, 0.7, title, fit_title(title, 10.3, (30, 26, 22)), t["title"], True, anchor="m", role="title")
        page_no(s, t, n)
    elif lay == "dark":
        text(s, 0.9, 0.6, 10.3, 0.7, title, fit_title(title, 10.3, (30, 26, 22)), t["title"], True, anchor="m", role="title")
        box(s, 0.9, 1.7, W - 1.8, 5.0, t["surface"], "round", 0.04)
        area = (1.4, 2.0, W - 2.8, 4.4); inner = t["bg"]
        page_no(s, t, n, y=0.8)
    elif lay == "band":
        box(s, 0, 0, W, 1.45, P)
        text(s, 0.9, 0.35, 10.3, 0.75, title, fit_title(title, 10.3, (30, 26, 22)), t["on_primary"], True, anchor="m", role="title")
        num_text(s, W - 1.6, 0.55, 0.7, 0.35, f"{n:02d}", 13, t["on_primary"], align="r", anchor="m")
        area = (0.9, 2.0, W - 1.8, 4.7)
    elif lay == "circle":
        box(s, W - 1.9, -1.3, 3.2, 3.2, P, "oval")
        box(s, W - 2.7, 1.2, 0.5, 0.5, A, "oval")
        text(s, 0.9, 0.6, 9.3, 0.7, title, fit_title(title, 9.3, (30, 26, 22)), t["title"], True, anchor="m", role="title")
        page_no(s, t, n)
    elif lay == "card":
        box(s, 0.9, 0.74, 0.38, 0.38, A, "oval", role="deco")
        text(s, 1.5, 0.58, 9.8, 0.7, title, fit_title(title, 9.8, (30, 26, 22)), t["title"], True, anchor="m", role="title")
        box(s, 0.9, 1.6, W - 1.8, 5.2, t["surface"], "round", 0.04)
        area = (1.4, 1.95, W - 2.8, 4.5); inner = t["bg"]
        num_text(s, W - 1.6, 0.75, 0.7, 0.35, f"{n:02d}", 12, t["muted"], align="r", anchor="m")
    elif lay == "side":
        box(s, 0, 0, 4.2, H, P)
        num_text(s, 0.7, 0.9, 2.8, 0.6, f"{n:02d}", 30, t["surface"], True)
        ts = 28 if nlines(title, 28, 2.9) <= 3 else 22
        text(s, 0.7, 1.9, 2.9, 4.5, title, ts, t["on_primary"], True, spacing=1.2, role="title")
        area = (4.9, 1.0, W - 5.8, 5.5)
    elif lay == "minimal":
        num_text(s, 0.9, 0.6, 1.2, 0.8, f"{n:02d}", 34, A, True, anchor="m")
        text(s, 2.1, 0.6, 10.0, 0.8, title, fit_title(title, 10.0, (32, 28, 24)), t["title"], True, anchor="m", role="title")
        area = (2.1, 1.9, W - 3.0, 4.7)
    elif lay == "corner":
        box(s, 0, 0, 1.5, 1.5, P, "tri", flip="v")
        box(s, W - 1.2, H - 1.2, 1.2, 1.2, A, "tri", flip="h")
        text(s, 1.5, 0.6, 10.3, 0.7, title, fit_title(title, 10.3, (30, 26, 22)), t["title"], True, anchor="m", role="title")
        page_no(s, t, n, x=W - 2.3)
    if OPT["title_align"] == "c" and lay not in ("side", "minimal"):
        s.ops = [o for o in s.ops if o["role"] != "deco"]
        for o in s.ops:
            if o["role"] == "title":
                o.update(x=1.7, w=W - 3.4, align="c")
    if OPT["footer"]:
        fx = 4.9 if lay == "side" else 0.9
        text(s, fx, H - 0.5, 8.0, 0.3, OPT["footer"], 10, t["muted"])
    return s, area, inner


def marker(s, t, x, cy, num):
    P, A = t["primary"], t["accent"]; kind = t["marker"]
    if kind == "num":
        d = 0.46
        box(s, x, cy - d / 2, d, d, P, "oval")
        text(s, x, cy - d / 2, d, d, str(num), 14, t["on_primary"], True, "c", "m")
    elif kind == "dot":
        box(s, x + 0.12, cy - 0.11, 0.22, 0.22, A, "oval")
    elif kind == "dash":
        box(s, x, cy - 0.03, 0.36, 0.06, A)
    else:
        box(s, x + 0.12, cy - 0.11, 0.22, 0.22, A)


# ───────────────────────── 목록 ─────────────────────────
def layout_bullets(items, w, h):
    """글자 크기와 쪽 나눔을 정한다. → (크기, [[(항목, 높이), ...], ...])"""
    tw = w - 0.75
    sp = OPT["spacing"]
    for size in (S(22), S(20), S(18)):
        hs = [max(0.8, nlines(it, size, tw) * size * 1.3 * sp / 72 + 0.35) for it in items]
        if sum(hs) <= h:
            return size, [list(zip(items, hs))]
    pages, cur, used = [], [], 0.0
    for it, hh in zip(items, hs):
        if cur and used + hh > h:
            pages.append(cur); cur, used = [], 0.0
        cur.append((it, hh)); used += hh
    if cur:
        pages.append(cur)
    return size, pages


def draw_bullets(s, t, rows, size, area, start=1, center=False):
    x, y, w, h = area
    total = sum(hh for _, hh in rows)
    if len(rows) <= 5 and total < h * 0.7:      # 항목이 적으면 줄 간격을 넉넉하게
        extra = min(0.3, (h * 0.8 - total) / len(rows))
        rows = [(it, hh + extra) for it, hh in rows]; total = sum(hh for _, hh in rows)
    cy = y + (h - total) / 2 if center else y
    for i, (it, hh) in enumerate(rows):
        if OPT["body_align"] == "c":
            text(s, x, cy, w, hh, it, size, t["text"], align="c", anchor="m", spacing=1.15 * OPT["spacing"])
        else:
            marker(s, t, x, cy + hh / 2, start + i)
            text(s, x + 0.75, cy, w - 0.75, hh, it, size, t["text"], anchor="m", spacing=1.15 * OPT["spacing"])
        cy += hh


def bullets_pages(t, title, items, n, pic=""):
    out = []
    if not items:
        s, _, _ = content_frame(t, title, n)
        return [s]
    _, area, _ = content_frame(t, title, n)
    aw = 2.9 if pic and OPT["body_align"] != "c" else 0          # 오른쪽에 그림 자리
    size, pages = layout_bullets(items, area[2] - (aw + 0.4 if aw else 0), area[3])
    start = 1
    for i, rows in enumerate(pages):
        tt = title if i == 0 else f"{title} (계속)"
        s, area, inner = content_frame(t, tt, n + i)
        if aw:
            x, y, w, h = area
            cx, cy = x + w - aw, y + (h - aw) / 2
            back = inner
            ink = t["accent"] if t["layout"] == "dark" else t["primary"]
            box(s, cx, cy, aw, aw, back, "oval")
            art_pic(s, pic, cx + aw * 0.21, cy + aw * 0.21, aw * 0.58, ink, mix(back, ink, 0.4))
            area = (x, y, w - aw - 0.4, h)
        draw_bullets(s, t, rows, size, area, start, center=t["layout"] == "side")
        start += len(rows)
        out.append(s)
    return out


# ───────────────────────── 2단 카드 ─────────────────────────
def cards_pages(t, title, cards, n):
    cards = cards[:4]
    s, (x, y, w, h), inner = content_frame(t, title, n)
    k = len(cards); gap = 0.4; cw = (w - gap * (k - 1)) / k
    head = t["accent"] if t["layout"] == "dark" else t["primary"]
    sp = 1.2 * OPT["spacing"]; al = OPT["body_align"]
    for size in (S(18), S(16), S(14)):
        need = max(sum(nlines(l, size, cw - 0.8) * size * sp / 72 + size * 0.45 / 72 for l in ls) for _, ls in cards)
        if need <= h - 1.45:
            break
    for i, (hd, ls) in enumerate(cards):
        cx = x + (cw + gap) * i
        box(s, cx, y, cw, h, inner, "round", 0.05)
        text(s, cx + 0.4, y + 0.35, cw - 0.8, 0.5, hd, S(22 if k <= 2 else 20), head, True, align=al, anchor="m")
        text(s, cx + 0.4, y + 1.1, cw - 0.8, h - 1.4, ls or [""], size, t["text"], align=al, spacing=sp)
    return [s]


# ───────────────────────── 표 ─────────────────────────
def table_pages(t, title, rows, n, per=7):
    if not rows:
        return bullets_pages(t, title, [], n)
    cols = max(len(r) for r in rows)
    rows = [r + [""] * (cols - len(r)) for r in rows]
    head, body = rows[0], rows[1:] or [[""] * cols]
    out = []
    chunks = [body[i:i + per] for i in range(0, len(body), per)]
    for i, ch in enumerate(chunks):
        tt = title if i == 0 else f"{title} (계속)"
        s, (x, y, w, h), _ = content_frame(t, tt, n + i)
        rh = min(0.72, h / (len(ch) + 1))
        table(s, x, y, w, rh * (len(ch) + 1), [head] + ch, t, S(16 if cols <= 4 else 14))
        out.append(s)
    return out


# ───────────────────────── 그림 ─────────────────────────
def image_size(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def fit_picture(s, t, inner, x, y, w, h, path):
    sz = image_size(path) if path and os.path.exists(path) else None
    if not sz:
        box(s, x, y, w, h, inner, "round", 0.04)
        text(s, x, y, w, h, "그림 파일을 찾을 수 없습니다" if path else "그림을 넣어 주세요", 16, t["muted"], align="c", anchor="m")
        return
    r = min(w / sz[0], h / sz[1])
    pw, ph = sz[0] * r, sz[1] * r
    picture(s, x + (w - pw) / 2, y + (h - ph) / 2, pw, ph, path)


def image_pages(t, title, paths, items, n):
    s, area, inner = content_frame(t, title, n)
    x, y, w, h = area
    paths = paths[:4]
    if len(paths) <= 1:
        if items:
            lw = w * 0.44
            size, pages = layout_bullets(items, lw, h)
            draw_bullets(s, t, pages[0], size, (x, y, lw, h))
            x, w = x + lw + 0.4, w - lw - 0.4
        fit_picture(s, t, inner, x, y, w, h, paths[0] if paths else "")
        return [s]
    cap = 0.5 if items else 0
    cols = 2; rows = 1 if len(paths) == 2 else 2; gap = 0.3
    cw, ch = (w - gap) / cols, (h - cap - gap * (rows - 1)) / rows
    for i, p in enumerate(paths):
        r, c = divmod(i, cols)
        fit_picture(s, t, inner, x + (cw + gap) * c, y + (ch + gap) * r, cw, ch, p)
    if items:
        text(s, x, y + h - 0.4, w, 0.4, items[0], S(15), t["muted"], align="c", anchor="m")
    return [s]


# ───────────────────────── 차트 ─────────────────────────
CHART = re.compile(r"^\s*\[(막대|꺾은선|원)\]\s*$")


def to_num(c):
    m = re.search(r"-?\d[\d,]*\.?\d*", c or "")
    try:
        return float(m.group().replace(",", "")) if m else None
    except ValueError:
        return None


def parse_chart(ls):
    ctype, rest = "막대", []
    for l in ls:
        m = CHART.match(l)
        if m:
            ctype = m.group(1)
        else:
            rest.append(l)
    rows = [r for r in parse_rows(rest) if len(r) >= 2]
    if not rows:
        return ctype, [], []
    head = None
    if all(to_num(c) is None for c in rows[0][1:]):
        head, rows = rows[0], rows[1:]
    cats = [r[0] for r in rows]
    ncol = max((len(r) for r in rows), default=0)
    series = []
    for j in range(1, ncol):
        vals = [to_num(r[j]) if j < len(r) else None for r in rows]
        if any(v is not None for v in vals):
            name = head[j] if head and j < len(head) and head[j] else ("값" if ncol == 2 else f"값 {j}")
            series.append((name, [v or 0 for v in vals]))
    if ctype == "원":
        series = series[:1]
    return ctype, cats, series


def chart_pages(t, title, ls, n):
    ctype, cats, series = parse_chart(ls)
    s, (x, y, w, h), inner = content_frame(t, title, n)
    if not cats or not series:
        box(s, x, y, w, h, inner, "round", 0.04)
        text(s, x, y, w, h, "차트로 그릴 숫자가 없습니다 (예: 1분기 | 120)", 16, t["muted"], align="c", anchor="m")
    else:
        chart(s, x, y, w, h, ctype, cats, series, t)
    return [s]


# ───────────────────────── 절차 · 일정 · 숫자 ─────────────────────────
PAIR = re.compile(r"\s*(?:\t|\||:\s|→|=>)\s*")


def split_pair(l):
    p = PAIR.split(strip_mark(l), 1)
    return (p[0].strip(), p[1].strip()) if len(p) == 2 else (p[0].strip(), "")


def steps_pages(t, title, items, n):
    items = items[:8]
    s, (x, y, w, h), inner = content_frame(t, title, n)
    k = len(items)
    if not k:
        return [s]
    per = k if k <= 4 else math.ceil(k / 2); rows = 1 if k <= 4 else 2
    gap, vgap = 0.6, 0.35
    cw = (w - gap * (per - 1)) / per
    ch = min(2.9, (h - vgap * (rows - 1)) / rows)
    y0 = y + (h - (ch * rows + vgap * (rows - 1))) / 2
    head = t["accent"] if t["layout"] == "dark" else t["primary"]
    for i, (hd, desc) in enumerate(items):
        r, c = divmod(i, per)
        cx, cy = x + (cw + gap) * c, y0 + (ch + vgap) * r
        box(s, cx, cy, cw, ch, inner, "round", 0.06)
        box(s, cx + 0.3, cy + 0.28, 0.5, 0.5, t["primary"], "oval")
        text(s, cx + 0.3, cy + 0.28, 0.5, 0.5, str(i + 1), 15, t["on_primary"], True, "c", "m")
        if desc:
            text(s, cx + 0.3, cy + 0.95, cw - 0.6, 0.5, hd, S(18), head, True, anchor="m")
            text(s, cx + 0.3, cy + 1.5, cw - 0.6, ch - 1.7, desc, S(15), t["text"], spacing=1.2 * OPT["spacing"])
        else:
            text(s, cx + 0.3, cy + 0.95, cw - 0.6, ch - 1.15, hd, S(18), t["text"], True, spacing=1.2)
        if c < per - 1 and i < k - 1:
            box(s, cx + cw + 0.14, cy + ch / 2 - 0.17, gap - 0.28, 0.34, t["accent"], "arrow")
    return [s]


def timeline_pages(t, title, items, n, per=6):
    out = []
    chunks = [items[i:i + per] for i in range(0, len(items), per)] or [[]]
    head = t["accent"] if t["layout"] == "dark" else t["primary"]
    for pi, ch in enumerate(chunks):
        s, (x, y, w, h), inner = content_frame(t, title if pi == 0 else f"{title} (계속)", n + pi)
        if ch:
            rh = min(0.95, h / len(ch))
            lw = min(2.8, w * 0.3, max(1.0, max(wlen(a) for a, _ in ch) * S(18) / 72 + 0.15))
            box(s, x + lw + 0.37, y + rh / 2, 0.04, rh * (len(ch) - 1), mix(t["muted"], t["bg"], 0.5))
            for i, (when, what) in enumerate(ch):
                cy = y + rh * i
                text(s, x, cy, lw, rh, when, S(18), head, True, align="r", anchor="m")
                box(s, x + lw + 0.28, cy + rh / 2 - 0.11, 0.22, 0.22, t["accent"], "oval")
                text(s, x + lw + 0.85, cy, w - lw - 0.85, rh, what, S(18), t["text"], anchor="m", spacing=1.15)
        out.append(s)
    return out


def numbers_pages(t, title, items, n):
    items = items[:4]
    s, (x, y, w, h), inner = content_frame(t, title, n)
    k = len(items)
    if not k:
        return [s]
    gap = 0.4; cw = (w - gap * (k - 1)) / k; ch = min(3.4, h); cy = y + (h - ch) / 2
    head = t["accent"] if t["layout"] == "dark" else t["primary"]
    for i, (val, label) in enumerate(items):
        cx = x + (cw + gap) * i
        box(s, cx, cy, cw, ch, inner, "round", 0.06)
        vs = 54 if nlines(val, 54, cw - 0.6) <= 1 else (40 if nlines(val, 40, cw - 0.6) <= 1 else 30)
        text(s, cx + 0.3, cy + 0.3, cw - 0.6, ch * 0.5, val, vs, head, True, align="c", anchor="b")
        text(s, cx + 0.3, cy + ch * 0.5 + 0.35, cw - 0.6, ch * 0.5 - 0.6, label, S(17), t["text"], align="c", spacing=1.2)
    return [s]


# ───────────────────────── 내용 해석 ─────────────────────────
MARK = re.compile(r"^\s*(?:[-•*·▪○●□■▶◆‣–—]|\d{1,2}[.)]|[①-⑳])\s*")
DASH = re.compile(r"^\s*[-•*·▪○●□■▶◆‣–—]\s*")
PIC = re.compile(r"^\s*\[그림\]\s*(.+)$")


MEMO = re.compile(r"^\s*(?:\[메모\]|메모\s*[:：])\s*(.*)$")


ART = re.compile(r"^\s*\[삽화\]\s*(.*)$")


def slide_art(body):
    """'[삽화] 이름' 줄이 있으면 이름을, 없으면 None을 돌려준다. ('없음'이면 그림을 넣지 않음)"""
    for l in (body or "").splitlines():
        m = ART.match(l)
        if m:
            return m.group(1).strip() or "없음"
    return None


def choose_art(sl, auto):
    """슬라이드에 넣을 그림 이름. 직접 고른 것이 먼저, 없으면 제목 낱말로 자동 선택."""
    name = slide_art(sl.get("body", ""))
    if name is not None:
        return name if name in art.ICONS else ""
    return art.pick(sl.get("title", "")) if auto else ""


def art_pic(s, name, x, y, size, color, tint):
    path = art.icon(name, color, tint)
    if path:
        picture(s, x, y, size, size, path)


def body_lines(body, with_notes=False):
    ls = [l.rstrip() for l in (body or "").splitlines() if l.strip() and not ART.match(l)]
    notes = [MEMO.match(l).group(1) for l in ls if MEMO.match(l)]
    ls = [l for l in ls if not MEMO.match(l)]
    return (ls, "\n".join(notes)) if with_notes else ls


def picture_paths(ls):
    paths = [PIC.match(l).group(1).strip().strip('"') for l in ls if PIC.match(l)]
    return paths, [strip_mark(l) for l in ls if not PIC.match(l)]


def strip_mark(l):
    return MARK.sub("", l).strip()


def parse_cards(lines):
    cards = []
    for l in lines:
        if DASH.match(l) and cards:
            cards[-1][1].append(DASH.sub("", l).strip())
        else:
            cards.append([strip_mark(l), []])
    return [(a, b) for a, b in cards]


def parse_rows(lines):
    rows = []
    for l in lines:
        if set(l.strip()) <= set("|-: "):
            continue
        if "\t" in l:
            cells = l.split("\t")
        else:
            cells = l.strip().strip("|").split("|")
        rows.append([c.strip() for c in cells])
    return rows


def fmt_date(l):
    """숫자 8자리(20240814)를 날짜(2024. 8. 14.)로 바꾼다."""
    m = re.fullmatch(r"\s*(\d{4})(\d{2})(\d{2})\s*", l)
    if m and 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(3)) <= 31:
        return f"{m.group(1)}. {int(m.group(2))}. {int(m.group(3))}."
    return l


def build_pages(slides, t):
    """슬라이드 목록 → [(원본 슬라이드 번호, Page), ...]"""
    t = themed(t)
    out = []; sec = 0
    for idx, sl in enumerate(slides):
        kind = sl.get("kind", "목록"); title = sl.get("title", "").strip()
        ls, notes = body_lines(sl.get("body", ""), True)
        n = len(out) + 1
        if kind == "표지":
            ls = [fmt_date(strip_mark(l)) for l in ls]
            pic = choose_art(sl, OPT["deco_art"]) or ("발표" if OPT["deco_art"] and slide_art(sl.get("body", "")) is None else "")
            pages = [title_page(t, title, ls[0] if ls else "", " · ".join(ls[1:3]), pic)]
        elif kind == "간지":
            sec += 1
            pages = [section_page(t, title, f"{sec:02d}", ls[0] if ls else "", choose_art(sl, OPT["deco_art"]))]
        elif kind == "맺음":
            pages = [section_page(t, title or "감사합니다", "", ls[0] if ls else "", choose_art(sl, False))]
        elif kind == "2단 카드":
            cards = parse_cards(ls)
            pages = cards_pages(t, title, cards, n) if cards else bullets_pages(t, title, [], n)
        elif kind == "표":
            pages = table_pages(t, title, parse_rows(ls), n)
        elif kind == "차트":
            pages = chart_pages(t, title, ls, n)
        elif kind == "절차":
            pages = steps_pages(t, title, [split_pair(l) for l in ls], n)
        elif kind == "일정":
            pages = timeline_pages(t, title, [split_pair(l) for l in ls], n)
        elif kind == "숫자":
            pages = numbers_pages(t, title, [split_pair(l) for l in ls], n)
        elif kind == "그림":
            paths, items = picture_paths(ls)
            pages = image_pages(t, title, paths, items, n)
        else:
            pages = bullets_pages(t, title, [strip_mark(l) for l in ls], n, choose_art(sl, OPT["auto_art"]))
        if pages and notes:
            pages[0].notes = notes
        out += [(idx, p) for p in pages]
    return out


# ───────────────────────── 점검 · 추천 ─────────────────────────
def check(slides):
    """저장 전 점검. → {슬라이드 번호: [알림, ...]}"""
    out = {}
    for i, sl in enumerate(slides):
        kind = sl.get("kind", "목록"); title = sl.get("title", "").strip(); ls = body_lines(sl.get("body", ""))
        m = []
        if not title and kind != "맺음":
            m.append("제목이 비어 있습니다")
        chosen = slide_art(sl.get("body", ""))
        if chosen not in (None, "없음") and chosen not in art.ICONS:
            m.append(f"그림 모음에 '{chosen}' 그림이 없습니다")
        if kind == "목록":
            items = [strip_mark(l) for l in ls]
            if not items:
                m.append("내용이 없습니다")
            else:
                _, pages = layout_bullets(items, W - 1.8, 4.5)
                if len(pages) > 1:
                    m.append(f"내용이 많아 {len(pages)}장으로 나뉩니다")
                if any(wlen(it) > 75 for it in items):
                    m.append("한 줄이 길어 읽기 어렵습니다")
        elif kind == "2단 카드":
            k = len(parse_cards(ls))
            if k > 4:
                m.append("카드는 4개까지만 놓입니다")
            elif k < 2:
                m.append("카드가 2개 이상이어야 보기 좋습니다")
        elif kind == "표":
            rows = parse_rows(ls)
            if not rows:
                m.append("표 내용이 없습니다")
            elif max(len(r) for r in rows) > 6:
                m.append("칸이 6개를 넘어 글자가 빽빽합니다")
            if len(rows) > 8:
                m.append("줄이 많아 여러 장으로 나뉩니다")
        elif kind == "차트":
            ctype, cats, series = parse_chart(ls)
            if not series:
                m.append("차트로 그릴 숫자가 없습니다")
            elif len(cats) > 10:
                m.append("항목이 10개를 넘어 차트가 빽빽합니다")
        elif kind == "절차" and len(ls) > 8:
            m.append("절차는 8단계까지만 놓입니다")
        elif kind == "숫자" and len(ls) > 4:
            m.append("숫자 카드는 4개까지만 놓입니다")
        elif kind == "그림":
            paths, _ = picture_paths(ls)
            if not paths:
                m.append("그림이 없습니다")
            elif any(not os.path.exists(p) for p in paths):
                m.append("그림 파일을 찾을 수 없습니다")
            if len(paths) > 4:
                m.append("그림은 4장까지만 놓입니다")
        if m:
            out[i] = m
    return out


WHEN = re.compile(r"^\s*(?:\d{1,4}\s*(?:년|월|일|분기|주|차|시|단계)|\d{1,2}[./]\d{1,2}|\d{1,2}:\d{2}|(?:상|하)반기|[월화수목금토일]요일)")


def suggest(sl):
    """'목록' 슬라이드에 더 어울리는 종류가 있으면 알려 준다."""
    if sl.get("kind") != "목록":
        return ""
    ls = [strip_mark(l) for l in body_lines(sl.get("body", ""))]
    if len(ls) < 2:
        return ""
    pairs = [split_pair(l) for l in ls]
    both = [p for p in pairs if p[1]]
    if len(both) >= len(ls) * 0.8:
        if all(to_num(p[1]) is not None and len(p[1]) <= 12 for p in both) and len(both) >= 3:
            return "차트"
        if sum(1 for p in both if WHEN.match(p[0])) >= len(both) * 0.6:
            return "일정"
        if len(both) <= 4 and all(to_num(p[0]) is not None and len(p[0]) <= 10 for p in both):
            return "숫자"
    raw = body_lines(sl.get("body", ""))
    if sum(1 for l in raw if "\t" in l or l.count("|") >= 2) >= max(2, len(raw) * 0.7):
        return "표"
    if 3 <= len(ls) <= 8 and re.search(r"절차|단계|순서|흐름|과정", sl.get("title", "")):
        return "절차"
    if 3 <= len(ls) <= 8 and sum(1 for l in ls if re.match(r"^\s*\d+\s*단계", l) or "→" in l) >= len(ls) * 0.6:
        return "절차"
    return ""


# ───────────────────────── PPT 파일로 쓰기 ─────────────────────────
def _font(run, size, color, bold):
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    from pptx.oxml.ns import qn
    f = run.font; f.size = Pt(size); f.bold = bold; f.color.rgb = RGBColor.from_string(color); f.name = OPT["font"]
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = rPr.makeelement(qn("a:ea"), {}); rPr.append(ea)
    ea.set("typeface", OPT["font"])


def _chart(s, o, g):
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
    kind = {"막대": XL_CHART_TYPE.COLUMN_CLUSTERED, "꺾은선": XL_CHART_TYPE.LINE_MARKERS, "원": XL_CHART_TYPE.PIE}[o["ctype"]]
    cd = CategoryChartData(); cd.categories = o["cats"]
    for name, vals in o["series"]:
        cd.add_series(name, vals)
    ch = s.shapes.add_chart(kind, *g, cd).chart
    ch.font.size = Pt(o["size"]); ch.font.name = OPT["font"]; ch.font.color.rgb = RGBColor.from_string(o["color"])
    ch.has_title = False
    pie = o["ctype"] == "원"
    ch.has_legend = pie or len(o["series"]) > 1
    if ch.has_legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False
    plot = ch.plots[0]
    plot.has_data_labels = True
    whole = all(float(v).is_integer() for _, vals in o["series"] for v in vals)
    plot.data_labels.number_format = "#,##0" if whole else "#,##0.0"; plot.data_labels.number_format_is_linked = False
    plot.data_labels.font.size = Pt(max(9, o["size"] - 2))
    if pie:
        for i in range(len(o["cats"])):
            pt = plot.series[0].points[i]
            pt.format.fill.solid(); pt.format.fill.fore_color.rgb = RGBColor.from_string(o["colors"][i])
    else:
        for i, ser in enumerate(plot.series):
            c = RGBColor.from_string(o["colors"][i])
            if o["ctype"] == "꺾은선":
                ser.format.line.color.rgb = c; ser.format.line.width = Pt(2.5); ser.smooth = False
                ser.marker.format.fill.solid(); ser.marker.format.fill.fore_color.rgb = c
            else:
                ser.format.fill.solid(); ser.format.fill.fore_color.rgb = c
        if o["ctype"] == "막대":
            plot.gap_width = 90
        va = ch.value_axis
        va.has_major_gridlines = True
        va.major_gridlines.format.line.color.rgb = RGBColor.from_string(o["grid"])
        va.format.line.fill.background()
        ch.category_axis.format.line.color.rgb = RGBColor.from_string(o["grid"])


def render_pptx(prs, page):
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    from pptx.oxml.ns import qn
    SH = dict(rect=MSO_SHAPE.RECTANGLE, round=MSO_SHAPE.ROUNDED_RECTANGLE, oval=MSO_SHAPE.OVAL, tri=MSO_SHAPE.RIGHT_TRIANGLE,
              arrow=MSO_SHAPE.RIGHT_ARROW)
    AL = dict(l=PP_ALIGN.LEFT, c=PP_ALIGN.CENTER, r=PP_ALIGN.RIGHT)
    AN = dict(t=MSO_ANCHOR.TOP, m=MSO_ANCHOR.MIDDLE, b=MSO_ANCHOR.BOTTOM)
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.background.fill; bg.solid(); bg.fore_color.rgb = RGBColor.from_string(page.bg)
    for o in page.ops:
        g = [Inches(o[k]) for k in ("x", "y", "w", "h")]
        if o["op"] == "box":
            sh = s.shapes.add_shape(SH[o["kind"]], *g)
            sh.fill.solid(); sh.fill.fore_color.rgb = RGBColor.from_string(o["fill"])
            sh.line.fill.background(); sh.shadow.inherit = False
            if o["kind"] == "round":
                sh.adjustments[0] = o["radius"]
            if o["flip"]:
                sh._element.spPr.find(qn("a:xfrm")).set("flipH" if o["flip"] == "h" else "flipV", "1")
        elif o["op"] == "text":
            if not any(l.strip() for l in o["lines"]):
                continue
            tb = s.shapes.add_textbox(*g)
            tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = AN[o["anchor"]]
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            for i, line in enumerate(o["lines"]):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.alignment = AL[o["align"]]; p.line_spacing = o["spacing"]
                if i:
                    p.space_before = Pt(o["size"] * 0.45)
                _font(p.add_run(), o["size"], o["color"], o["bold"])
                p.runs[0].text = line
        elif o["op"] == "pic":
            s.shapes.add_picture(o["path"], *g)
        elif o["op"] == "chart":
            _chart(s, o, g)
        elif o["op"] == "table":
            rows = o["rows"]; nr, nc = len(rows), len(rows[0])
            tbl = s.shapes.add_table(nr, nc, *g).table
            tblPr = tbl._tbl.tblPr
            for a in ("bandRow", "firstRow"):
                tblPr.set(a, "0")
            for r in range(nr):
                tbl.rows[r].height = int(g[3] / nr)
                for c in range(nc):
                    cell = tbl.cell(r, c)
                    cell.fill.solid()
                    fill = o["head_fill"] if r == 0 else (o["fill_a"] if r % 2 else o["fill_b"])
                    cell.fill.fore_color.rgb = RGBColor.from_string(fill)
                    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                    cell.margin_left = cell.margin_right = Inches(0.18)
                    p = cell.text_frame.paragraphs[0]
                    _font(p.add_run(), o["size"], o["head_color"] if r == 0 else o["color"], r == 0)
                    p.runs[0].text = rows[r][c]
    if page.notes:
        s.notes_slide.notes_text_frame.text = page.notes
    return s


def save_pptx(slides, theme, path):
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation(); prs.slide_width = Inches(W); prs.slide_height = Inches(H)
    for _, page in build_pages(slides, theme):
        render_pptx(prs, page)
    prs.save(path)
    return len(prs.slides._sldIdLst)


# ───────────────────────── 내 양식(.pptx)에 채우기 ─────────────────────────
def save_with_template(slides, template, path):
    from pptx import Presentation
    from pptx.util import Pt
    from pptx.enum.shapes import PP_PLACEHOLDER as PH
    prs = Presentation(template)
    ids = prs.slides._sldIdLst
    for sid in list(ids):
        prs.part.drop_rel(sid.rId); ids.remove(sid)

    def types(lay):
        return [p.placeholder_format.type for p in lay.placeholders]

    lays = list(prs.slide_layouts)
    def pick(test, default):
        for l in lays:
            if test(types(l)):
                return l
        return default
    body_types = (PH.BODY, PH.OBJECT)
    l_content = pick(lambda ts: PH.TITLE in ts and any(x in ts for x in body_types), lays[min(1, len(lays) - 1)])
    l_title = pick(lambda ts: PH.CENTER_TITLE in ts, lays[0])
    l_section = next((l for l in lays if "구역" in l.name or "Section" in l.name), l_title)
    l_only = pick(lambda ts: PH.TITLE in ts and not any(x in ts for x in body_types + (PH.SUBTITLE, PH.CENTER_TITLE)), l_content)

    def body_ph(s):
        for p in s.placeholders:
            if p.placeholder_format.type in body_types + (PH.SUBTITLE,):
                return p
        return None

    def set_title(s, v):
        if s.shapes.title is not None:
            s.shapes.title.text_frame.text = v

    def fill(ph, paras):
        if ph is None:
            return
        tf = ph.text_frame
        for i, (txt, lvl, bold) in enumerate(paras):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.level = lvl
            r = p.add_run(); r.text = txt
            if bold:
                r.font.bold = True

    for sl in slides:
        kind = sl.get("kind", "목록"); title = sl.get("title", "").strip()
        ls, notes = body_lines(sl.get("body", ""), True)
        first = len(prs.slides._sldIdLst)
        if kind in ("표지", "간지", "맺음"):
            s = prs.slides.add_slide(l_title if kind != "간지" else l_section)
            set_title(s, title or ("감사합니다" if kind == "맺음" else ""))
            fill(body_ph(s), [(fmt_date(l), 0, False) for l in ls[:3]])
        elif kind == "2단 카드":
            s = prs.slides.add_slide(l_content); set_title(s, title)
            paras = []
            for hd, items in parse_cards(ls):
                paras.append((hd, 0, True)); paras += [(i, 1, False) for i in items]
            fill(body_ph(s), paras)
        elif kind in ("표", "그림", "차트"):
            s = prs.slides.add_slide(l_content); set_title(s, title)
            ph = body_ph(s)
            if ph is not None:
                g = (ph.left, ph.top, ph.width, ph.height)
                ph._element.getparent().remove(ph._element)
            else:
                g = (int(prs.slide_width * 0.07), int(prs.slide_height * 0.27), int(prs.slide_width * 0.86), int(prs.slide_height * 0.62))
            if kind == "표":
                rows = parse_rows(ls)
                if rows:
                    nc = max(len(r) for r in rows)
                    tbl = s.shapes.add_table(len(rows), nc, g[0], g[1], g[2], min(g[3], Pt(34) * len(rows))).table
                    for r, row in enumerate(rows):
                        for c in range(nc):
                            tbl.cell(r, c).text = row[c] if c < len(row) else ""
            elif kind == "차트":
                ctype, cats, series = parse_chart(ls)
                if cats and series:
                    from pptx.chart.data import CategoryChartData
                    from pptx.enum.chart import XL_CHART_TYPE
                    cd = CategoryChartData(); cd.categories = cats
                    for name, vals in series:
                        cd.add_series(name, vals)
                    ct = {"막대": XL_CHART_TYPE.COLUMN_CLUSTERED, "꺾은선": XL_CHART_TYPE.LINE_MARKERS, "원": XL_CHART_TYPE.PIE}[ctype]
                    s.shapes.add_chart(ct, g[0], g[1], g[2], g[3], cd)
            else:
                img = next((PIC.match(l).group(1).strip().strip('"') for l in ls if PIC.match(l)), "")
                sz = image_size(img) if img and os.path.exists(img) else None
                if sz:
                    r = min(g[2] / sz[0], g[3] / sz[1])
                    pw, ph_ = int(sz[0] * r), int(sz[1] * r)
                    s.shapes.add_picture(img, g[0] + (g[2] - pw) // 2, g[1] + (g[3] - ph_) // 2, pw, ph_)
        else:
            items = [strip_mark(l) for l in ls]
            for i in range(0, max(1, len(items)), 6):
                s = prs.slides.add_slide(l_content); set_title(s, title if i == 0 else f"{title} (계속)")
                fill(body_ph(s), [(it, 0, False) for it in items[i:i + 6]])
        if notes and len(prs.slides._sldIdLst) > first:
            prs.slides[first].notes_slide.notes_text_frame.text = notes
    prs.save(path)
    return len(prs.slides._sldIdLst)
