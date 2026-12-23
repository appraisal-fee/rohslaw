# -*- coding: utf-8 -*-
"""PPT 자동 만들기 - 슬라이드 생성 엔진 (디자인 14종)

슬라이드를 '그리기 명령' 목록으로 만든 뒤, 같은 명령으로
PPT 파일(python-pptx)과 화면 미리보기(app.py)를 모두 그린다.
"""
import math
import os
import re
import sys

import art

W, H = 13.333, 7.5
FONT = "맑은 고딕"
KINDS = ["표지", "간지", "목록", "2단 카드", "표", "차트", "대시보드", "절차", "일정", "숫자", "그림", "맺음"]

# 일괄 설정 (모든 슬라이드에 한꺼번에 적용)
DEFAULT_OPT = dict(font="맑은 고딕", scale=1.0, spacing=1.1, title_align="l", body_align="l", marker="",
                   # spacing: 본문 줄 간격 — 기본은 발표용(조금 넓게)
                   animate="",            # 목록을 누를 때마다 한 줄씩: "" 없음 · "fade" 서서히 · "appear" 바로
                   title_shadow=False,    # 제목 글자에 옅은 그림자
                   primary="", accent="", footer="", show_no=True, pdf=False,
                   deco_art=True, auto_art=True, toc=True, show_sec=False, logo="", ratio="16:9", emph_num=False,
                   vary=True, transition="",
                   # 글자: 제목 · 소제목 따로 (비워 두면 본문 글꼴을 따름)
                   progress=False,     # 쪽마다 맨 아래에 '지금 어디쯤인지' 보여 주는 진행 막대
                   appendix=True,      # 상세도로 접은 내용을 부록 장으로 만들고, 본문↔부록을 오가는 단추를 단다
                   detail=2,           # 상세도: 2 모두 보임 · 1 큰·가운데 항목만 · 0 큰 항목만 (접은 내용은 발표자 메모로)
                   title_bold="", sub_bold="", body_bold="",     # 굵기: "" 서식대로 · "on" 진하게 · "off" 보통 굵기
                   title_font="", sub_font="", title_scale=1.0, sub_scale=1.0, title_spacing=1.0, sub_spacing=1.0)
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


def T(name, layout, bg, surface, primary, accent, title, text, muted, on_primary="FFFFFF", marker="square", deco=""):
    return dict(name=name, layout=layout, bg=bg, surface=surface, primary=primary, accent=accent,
                title=title, text=text, muted=muted, on_primary=on_primary, marker=marker, deco=deco)


PHOTO_DIR = ""          # '사진' 구도가 쓰는 표지 · 맺음 사진을 바꿔 넣은 폴더 (프로그램이 정해 준다)
BUILTIN_PHOTOS = {"표지": "cover.jpg", "맺음": "closing.jpg"}   # 프로그램에 든 병원 사진


def builtin_photo(which):
    base = getattr(sys, "_MEIPASS", "") or os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(base, "photos", BUILTIN_PHOTOS.get(which, ""))
    return p if os.path.isfile(p) else ""
IMG_EXT = (".jpg", ".jpeg", ".png", ".bmp")


def theme_photo(which, w, h, t=None):
    """'표지' 또는 '맺음' 사진을 w:h로 잘라 낸 파일. 없으면 ''"""
    if t and t.get("photos"):                 # 따온 서식: 그 서식 폴더의 사진만 쓴다
        d = t["photos"]
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if os.path.splitext(f)[0] == which and f.lower().endswith(IMG_EXT):
                return art.cropped(os.path.join(d, f), w, h)
        return ""
    if PHOTO_DIR and os.path.isdir(PHOTO_DIR):
        for f in sorted(os.listdir(PHOTO_DIR)):
            if os.path.splitext(f)[0] == which and f.lower().endswith(IMG_EXT):
                return art.cropped(os.path.join(PHOTO_DIR, f), w, h)
    p = builtin_photo(which)
    return art.cropped(p, w, h) if p else ""


def deco_pic(s, t, x, y, w, h, soft=0.0, on=None):
    """꽃 · 자연 장식을 놓는다. soft: 바탕색 쪽으로 옅게 하는 정도(0~1) · on: 놓이는 바탕색"""
    if not t.get("deco"):
        return
    back = on or t["bg"]
    fade = lambda c: mix(c, back, soft) if soft else c
    main = fade(t["primary"] if on is None else mix(back, t["on_primary"], 0.45))
    tint = fade(mix(t["primary"], back, 0.55) if on is None else mix(back, t["on_primary"], 0.25))
    acc = fade(t["accent"])
    path = art.deco(t["deco"], main, tint, acc, round(w * 150), round(h * 150))
    if path:
        s.ops.append(dict(op="pic", x=x, y=y, w=w, h=h, path=path, role="art"))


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
    # 5.1에서 더한 서식 (같은 여덟 가지 구도에 다른 색과 글머리표)
    T("병원 청색",      "panel",   "FFFFFF", "E9F1F8", "0B4F8A", "2BB3A3", "0B4F8A", "24303B", "76879A", marker="square"),
    T("모래와 숯",      "panel",   "FFFFFF", "F3EFE8", "3B3A36", "C7772E", "3B3A36", "2E2D2A", "8A857B", marker="dash"),
    T("남색 금장",      "dark",    "0F1B2D", "1B2A44", "E8D9B0", "D4A94A", "FFFFFF", "E6E9F0", "97A3B8", on_primary="0F1B2D", marker="square"),
    T("숲속 밤",        "dark",    "10241C", "1B3529", "CFE8D5", "F0B429", "FFFFFF", "E2EFE6", "94AD9E", on_primary="10241C", marker="dot"),
    T("자주 띠",        "band",    "FFFFFF", "F5EDF4", "6A2C70", "E9A23B", "FFFFFF", "33283A", "85778C", marker="square"),
    T("솔빛 띠",        "band",    "FFFFFF", "EAF3EE", "1E5B4A", "E07A3F", "FFFFFF", "24332E", "708579", marker="num"),
    T("복숭아 동그라미", "circle", "FFF8F1", "FFFFFF", "E07A5F", "3D405B", "3D405B", "37394A", "8D8FA3", marker="dot"),
    T("라벤더 동그라미", "circle", "F6F4FC", "FFFFFF", "6C5CE7", "F29E4C", "3B2F8F", "2F2C45", "8581A3", marker="num"),
    T("민트 카드",      "card",    "E3F5F1", "FFFFFF", "0E9F8E", "F2784B", "0B5A52", "23403B", "6C8C86", marker="square"),
    T("살구 카드",      "card",    "FBEDE3", "FFFFFF", "C8553D", "2F6690", "7A2E1E", "3B2B26", "957F77", marker="dot"),
    T("쪽빛 옆단",      "side",    "FFFFFF", "EAF0F8", "1F4E79", "F2A33A", "FFFFFF", "26303C", "74839A", marker="num"),
    T("올리브 옆단",    "side",    "FFFFFF", "F1F3E6", "5B6B2F", "C2703D", "FFFFFF", "2F3324", "858A72", marker="square"),
    T("남색 굵은 글씨", "minimal", "FFFFFF", "EEF1F7", "14213D", "FCA311", "14213D", "1F2937", "8792A6", marker="dash"),
    T("청록 모서리",    "corner",  "FFFFFF", "E6F3F3", "0F4C5C", "E36414", "0F4C5C", "22373C", "728A90", marker="square"),
    # 5.2: 꽃 · 자연 서식 (장식은 프로그램이 직접 그린다)
    T("벚꽃 봄",        "nature",  "FFFBFC", "FBEFF3", "B5536C", "E8A0B4", "8E3B52", "3A2A30", "9A858C", marker="dot", deco="벚꽃"),
    T("초록 잎새",      "nature",  "FBFDF9", "EEF5E8", "3F7D4E", "9CC77B", "2F5E3B", "2A3328", "7E8C78", marker="dot", deco="잎새"),
    T("산과 해",        "nature",  "FFFFFF", "EAF1F6", "2F5D7C", "F2A65A", "24475F", "26323A", "7A8B96", marker="square", deco="산"),
    T("푸른 물결",      "nature",  "FAFEFF", "E4F3F6", "1F7A8C", "7FC8D6", "185E6C", "22363A", "74909A", marker="dot", deco="물결"),
    T("노란 들꽃",      "nature",  "FFFEF8", "FBF5DD", "8A6D1D", "F2C94C", "6E5615", "37301E", "968A68", marker="dot", deco="들꽃"),
    T("가을 단풍",      "nature",  "FFFCF9", "FAEDE3", "A6492B", "E58A3C", "843820", "3A2A23", "9A8378", marker="dash", deco="단풍"),
    # 5.2: 사진 서식 — 표지와 맺음에 사진을 쓴다. 사진은 [도구] → 서식 사진 넣기로 넣는다 (없으면 색 면으로 대신한다)
    T("병원 보고",      "photo",   "FFFFFF", "F2F2F2", "1F5F9E", "5B9BD5", "1F5F9E", "222222", "7F7F7F", marker="square"),
    # 5.5: 일터별 서식 (장식은 프로그램이 직접 그린다)
    T("의료 진료",      "nature",  "FBFEFE", "E6F4F4", "0E7C86", "E4572E", "0A5C63", "22343A", "71898F", marker="square", deco="심전도"),
    T("간호 돌봄",      "nature",  "FFFBFB", "FBEDEF", "C2506B", "5BA8A0", "97384F", "3A2B30", "9A868C", marker="dot", deco="돌봄"),
    T("금융 재무",      "nature",  "FFFFFF", "EAF0F7", "12355B", "C9A227", "12355B", "222B36", "76859A", marker="square", deco="오름"),
    T("교육 연수",      "nature",  "FFFEFA", "FCF1DE", "B5651D", "2E86AB", "8A4B12", "372D22", "968A7A", marker="num", deco="책"),
    T("연구 학술",      "nature",  "FDFCFF", "EFEBF8", "4A3B8F", "2FA39A", "382B70", "2B2840", "8480A0", marker="num", deco="분자"),
    T("법무 감사",      "nature",  "FFFFFF", "F4ECEC", "6E1F2A", "B08D3C", "6E1F2A", "30252A", "8C7A7E", marker="dash", deco="저울"),
    T("행정 총무",      "panel",   "FFFFFF", "EDF0F3", "37474F", "00897B", "37474F", "263238", "78868C", marker="square"),
    T("홍보 행사",      "band",    "FFFFFF", "FFF0EA", "E4572E", "17BEBB", "FFFFFF", "33272A", "8C7B78", marker="dot"),
]


BUILTIN_COUNT = len(THEMES)
THEME_KEYS = ("name", "layout", "bg", "surface", "primary", "accent", "title", "text", "muted", "on_primary", "marker")
USER_LAYOUTS = ("panel", "dark", "band", "side", "minimal", "photo")


def load_user_themes(folder):
    """'내 서식' 폴더(서식마다 폴더 하나: 서식.json + 표지·맺음 사진)를 읽어 디자인 목록 뒤에 붙인다. → 붙인 개수"""
    import json
    del THEMES[BUILTIN_COUNT:]
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        d = os.path.join(folder, name)
        try:
            v = json.load(open(os.path.join(d, "서식.json"), encoding="utf-8"))
            t = {k: str(v[k]) for k in THEME_KEYS}
            if t["layout"] not in USER_LAYOUTS or any(not re.fullmatch(r"[0-9A-Fa-f]{6}", t[k]) for k in THEME_KEYS[2:10]):
                continue
            t.update(deco="", user=d, photos=d, font=str(v.get("font", "")), title_font=str(v.get("title_font", "")))
            THEMES.append(t)
        except Exception:
            continue
    return len(THEMES) - BUILTIN_COUNT

# ───────────────────────── 그리기 명령 ─────────────────────────
class Page:
    def __init__(self, bg):
        self.bg = bg
        self.ops = []
        self.notes = ""


def box(s, x, y, w, h, fill, kind="rect", radius=0.05, flip="", role=""):
    s.ops.append(dict(op="box", x=x, y=y, w=w, h=h, fill=fill, kind=kind, radius=radius, flip=flip, role=role))


def text(s, x, y, w, h, value, size, color, bold=False, align="l", anchor="t", spacing=1.1, role="", em=""):
    """role: 'title'(제목) · 'sub'(소제목) · ''(본문) — 일괄 설정의 글꼴·크기·줄 간격을 역할별로 입힌다."""
    lines = value if isinstance(value, list) else [value]
    font = OPT["font"]
    if role == "title":
        size = max(10, round(size * OPT["title_scale"])); spacing *= OPT["title_spacing"]; font = OPT["title_font"] or font
    elif role == "sub":
        size = max(9, round(size * OPT["sub_scale"])); spacing *= OPT["sub_spacing"]; font = OPT["sub_font"] or font
    weight = OPT.get({"title": "title_bold", "sub": "sub_bold", "": "body_bold"}.get(role, ""), "")
    if weight:
        bold = weight == "on"
    s.ops.append(dict(op="text", x=x, y=y, w=w, h=h, lines=[str(v) for v in lines], size=size, font=font,
                      color=color, bold=bold, align=align, anchor=anchor, spacing=spacing, role=role, em=em))
    if role == "title" and OPT.get("title_shadow"):
        s.ops[-1]["shadow"] = True


def jump_button(s, t, label, target, x=None):
    """누르면 다른 쪽으로 건너가는 작은 단추 (target: 건너갈 쪽의 순번)"""
    w = 1.9
    if x is None:
        x = (4.9 + (W - 0.9 - 4.9 - w) / 2) if t["layout"] == "side" else (W - w) / 2
    y = H - 0.7
    fill = t["accent"] if t["layout"] == "dark" else t["primary"]
    s.ops.append(dict(op="box", x=x, y=y, w=w, h=0.4, fill=fill, kind="round", radius=0.3, flip="", role="jump", link=target))
    s.ops.append(dict(op="text", x=x, y=y, w=w, h=0.4, lines=[label], size=11, font=OPT["font"], color=t["bg"] if t["layout"] == "dark" else t["on_primary"],
                      bold=True, align="c", anchor="m", spacing=1.0, role="jump", em="", link=target))


def emc(t):
    """글 안 강조에 쓰는 색"""
    return t["accent"] if t["layout"] == "dark" else t["primary"]


def num_text(s, *a, **k):
    if OPT["show_no"]:
        text(s, *a, **k)


def chart(s, x, y, w, h, c, t, back=None):
    pie = c["ctype"] in ("원", "도넛")
    k = len(c["cats"]) if pie else len(c["series"])
    cols = palette(t, max(1, k))
    points = []
    if c["hi"] >= 0 and not pie and len(c["series"]) == 1:      # 한 항목만 강조
        base = mix(t["muted"], t["bg"], 0.45)
        points = [emc(t) if i == c["hi"] else base for i in range(len(c["cats"]))]
    s.ops.append(dict(op="chart", back=back or t["bg"], x=x, y=y, w=w, h=h, ctype=c["ctype"], cats=c["cats"], series=c["series"], unit=c["unit"],
                      colors=cols, points=points, color=t["text"], grid=mix(t["muted"], t["bg"], 0.6), size=S(14)))


def picture(s, x, y, w, h, path, stretch=False):
    """stretch: 화면 비율이 바뀌면 폭만 따라 줄인다 (화면 가득 깐 사진). 사진은 그 비율로 미리 잘라 둔다."""
    s.ops.append(dict(op="pic", x=x, y=y, w=w, h=h, path=path, **(dict(stretch=True) if stretch else {})))


NUMCELL = re.compile(r"^\s*[-+]?[\d,.]+\s*(%|퍼센트|건|명|원|일|개|회|배|점|세|시간|분|억|만|천|장|곳)?\s*$")
TOTAL = re.compile(r"^\s*(합계|총계|소계|계|평균|총합)\s*$")


def col_widths(rows, w, size):
    """내용 길이에 맞춘 칸 너비. 짧은 칸은 필요한 만큼만, 긴 칸은 남은 폭을 글 길이에 따라 나눠 갖는다."""
    nc = len(rows[0]); pad = 0.42
    need = [max(text_w(r[c], size) for r in rows) + pad for c in range(nc)]
    floor = min(w / nc, text_w("가나다라", size) + pad)              # 아무리 좁아도 네 글자는 한 줄에
    if sum(need) <= w:
        extra = (w - sum(need)) / nc
        return [v + extra for v in need]
    widths = [None] * nc; left = w; open_ = list(range(nc))
    while open_:                                                  # 고르게 나눈 몫보다 덜 필요한 칸부터 확정
        share = left / len(open_)
        small = [c for c in open_ if need[c] <= share]
        if not small:
            break
        for c in small:
            widths[c] = need[c]; left -= need[c]; open_.remove(c)
    if open_:
        weight = [max(floor, need[c]) ** 0.6 for c in open_]       # 긴 칸끼리는 글 길이에 따라 (너무 쏠리지 않게)
        for c, wt in zip(open_, weight):
            widths[c] = max(floor, left * wt / sum(weight))
        k = w / sum(widths)
        widths = [v * k for v in widths]
    return widths


def row_heights(rows, widths, size):
    """글이 몇 줄로 접히는지에 맞춘 줄 높이"""
    line = size / 72 * 1.28
    out = []
    for r in rows:
        n = max(nlines(c, size, max(0.3, widths[j] - 0.36)) for j, c in enumerate(r))
        out.append(max(0.44, n * line + 0.2))
    return out


def table(s, x, y, w, h, rows, t, size, widths=None, heights=None):
    dark = t["layout"] == "dark"
    nc = len(rows[0])
    widths = widths or col_widths(rows, w, size)
    extra = dict(heights=heights) if heights else {}
    body = rows[1:] or rows
    aligns = []
    for c in range(nc):
        cells = [r[c] for r in body if r[c].strip()]
        num = sum(1 for v in cells if NUMCELL.match(v))
        aligns.append("r" if cells and num >= len(cells) * 0.7 else "l")
    s.ops.append(dict(extra, op="table", x=x, y=y, w=w, h=h, rows=rows, size=size, widths=widths, aligns=aligns,
                      bold_rows=[i for i, r in enumerate(rows) if i and TOTAL.match(r[0])],
                      head_fill=t["accent"] if dark else t["primary"],
                      head_color=t["bg"] if dark else t["on_primary"],
                      fill_a=t["bg"] if dark else "FFFFFF",
                      fill_b=t["bg"] if t["surface"] == "FFFFFF" else t["surface"],
                      color=t["text"]))


# ───────────────────────── 글자 폭 어림 ─────────────────────────
MEASURE = None      # (글, 글꼴) → 글자 크기 100pt일 때의 폭(pt). 없으면 글자 수로 어림한다.
XF = 1.0            # 4:3 비율일 때 가로 줄임 비율
_wcache = {}
EM = re.compile(r"\*\*(.+?)\*\*")       # **강조**
UL = re.compile(r"__(.+?)__")             # __밑줄__
HL = re.compile(r"==(.+?)==")             # ==형광펜==
MARKS = re.compile(r"(\*\*.+?\*\*|__.+?__|==.+?==)")
HL_COLOR = "FFF176"


def plain(s):
    return HL.sub(r"\1", UL.sub(r"\1", EM.sub(r"\1", s)))


def wlen(s):
    return sum(0.93 if ord(c) > 0x2E80 else (0.3 if c == " " else 0.56) for c in plain(s))


def text_w(s, size, font=None):
    """글의 폭(인치)"""
    s = plain(s)
    if MEASURE:
        key = (font or OPT["font"], s)
        v = _wcache.get(key)
        if v is None:
            if len(_wcache) > 30000:
                _wcache.clear()
            v = _wcache[key] = MEASURE(s, key[0])
        return v * size / 100 / 72
    return wlen(s) * size * 0.97 / 72


def nlines(s, size, w, font=None):
    return max(1, math.ceil(text_w(s, size, font) / max(0.3, w * XF * 0.96)))


def fit_title(title, w, sizes):
    """한 줄에 들어가는 가장 큰 제목 크기 (제목 글꼴·크기 설정을 반영해 잰다)"""
    ts, f = OPT["title_scale"], OPT["title_font"] or OPT["font"]
    for sz in sizes:
        if nlines(title, sz * ts, w, f) <= 1:
            return sz
    return sizes[-1]


def page_no(s, t, n, color=None, x=W - 1.6, y=H - 0.62):
    num_text(s, x, y, 0.7, 0.3, f"{n:02d}", 11, color or t["muted"], align="r")


# ───────────────────────── 표지 ─────────────────────────
TITLE_ART = {   # 틀 모양 → (x, y, 크기, 바탕색 열쇠)
    "panel": (1.0, 2.3, 2.6, "primary"), "dark": (W - 2.75, 0.15, 2.1, "surface"), "band": (W - 4.0, 1.0, 2.7, "primary"),
    "circle": (W - 4.3, 0.5, 3.4, "primary"), "card": (W - 4.6, 2.2, 2.4, "surface"), "side": (1.85, 2.3, 2.9, "bg"),
    "minimal": (W - 3.9, 1.5, 2.6, "bg"), "corner": (W - 4.7, 0.7, 2.2, "bg"),
}       # 'nature' · 'photo' 구도는 표지에 장식 · 사진이 있어 그림을 따로 놓지 않는다


def title_art(s, t, name):
    if t["layout"] not in TITLE_ART:
        return
    x, y, size, key = TITLE_ART[t["layout"]]
    back = t[key]
    fore = t["on_primary"] if key == "primary" else (t["accent"] if t["layout"] == "dark" else t["primary"])
    art_pic(s, name, x, y, size, mix(back, fore, 0.55 if key == "primary" else 0.8), mix(back, fore, 0.22 if key == "primary" else 0.3))


CUR = dict(sec="")      # 지금 만들고 있는 장(간지) 이름


def put_logo(s, x, y, hgt, right=False):
    """기관 로고를 놓고 폭을 돌려준다. right=True면 x를 오른쪽 끝으로 본다."""
    path = OPT["logo"]
    sz = image_size(path) if path and os.path.exists(path) else None
    if not sz:
        return 0
    wv = min(3.2, hgt * sz[0] / sz[1])
    picture(s, x - wv if right else x, y, wv, wv * sz[1] / sz[0], path)
    return wv


def title_page(t, title, sub="", meta="", pic=""):
    s = _title_page(t, title, sub, meta, bool(pic))
    if pic:
        title_art(s, t, pic)
    put_logo(s, W - 0.9, 0.5 if t["layout"] == "corner" else H - 1.15, 0.6, right=True)
    return s


def _title_page(t, title, sub, meta, pic):
    s = Page(t["bg"]); lay = t["layout"]
    P, A = t["primary"], t["accent"]
    if lay == "panel":
        box(s, 0, 0, 4.6, H, P)
        box(s, 0.7, 0.7, 0.5, 0.5, A)
        text(s, 0.7, H - 1.2, 3.4, 0.4, meta, 13, t["on_primary"], anchor="b")
        text(s, 5.4, 1.6, 7.2, 2.6, title, 40, t["title"], True, anchor="b", role="title")
        text(s, 5.4, 4.5, 7.2, 0.8, sub, 18, t["muted"])
    elif lay == "dark":
        box(s, W - 3.4, -1.2, 4.6, 4.6, t["surface"], "oval")
        box(s, W - 2.2, 2.6, 0.9, 0.9, A, "oval")
        text(s, 0.9, 1.7, 9.0, 2.6, title, 44, t["title"], True, anchor="b", role="title")
        text(s, 0.9, 4.6, 9.0, 0.8, sub, 18, t["muted"])
        text(s, 0.9, H - 1.0, 6.0, 0.4, meta, 13, t["primary"])
    elif lay == "band":
        box(s, 0, 0, W, 4.7, P)
        text(s, 0.9, 1.2, 8.0 if pic else 11.5, 3.0, title, 44, t["on_primary"], True, anchor="b", role="title")
        box(s, 0.9, 5.25, 0.32, 0.32, A, "oval")
        text(s, 1.45, 5.15, 8.5, 0.5, sub, 18, t["text"], anchor="m")
        text(s, 1.45, 5.85, 8.5, 0.4, meta, 13, t["muted"])
    elif lay == "circle":
        box(s, W - 5.6, -1.6, 7.6, 7.6, P, "oval")
        box(s, W - 6.6, 4.9, 1.5, 1.5, A, "oval")
        text(s, 0.9, 1.3, 6.4, 3.0, title, 40, t["title"], True, anchor="b", role="title")
        text(s, 0.9, 4.6, 6.0, 0.8, sub, 18, t["muted"])
        text(s, 0.9, H - 1.0, 6.0, 0.4, meta, 13, t["muted"])
    elif lay == "card":
        s.bg = P
        box(s, 1.4, 1.5, W - 2.8, H - 3.0, t["surface"], "round", 0.07)
        box(s, 2.1, 2.05, 0.42, 0.42, A, "oval")
        text(s, 2.1, 2.6, W - (7.2 if pic else 4.2), 1.6, title, 38, t["title"], True, anchor="b", role="title")
        text(s, 2.1, 4.4, W - 4.2, 0.5, sub, 18, t["muted"])
        text(s, 2.1, 5.15, W - 4.2, 0.4, meta, 13, t["muted"])
    elif lay == "side":
        box(s, W / 2, 0, W / 2, H, P)
        box(s, W / 2 + 0.9, 0.9, 0.5, 0.5, A, "oval")
        text(s, W / 2 + 0.9, 1.6, W / 2 - 1.8, 2.8, title, 38, t["on_primary"], True, anchor="b", role="title")
        text(s, W / 2 + 0.9, 4.7, W / 2 - 1.8, 0.8, sub, 17, t["on_primary"])
        if not pic:
            box(s, 0.9, 0.9, 2.2, 2.2, t["surface"], "oval")
        text(s, 0.9, H - 1.3, 5.0, 0.4, meta, 13, t["muted"], anchor="b")
    elif lay == "minimal":
        box(s, 0.9, 1.0, 0.55, 0.55, A, "oval")
        text(s, 0.9, 1.9, 8.0 if pic else 11.5, 2.6, title, 54, t["title"], True, anchor="b", role="title")
        text(s, 0.9, 4.8, 9.0, 0.6, sub, 20, t["muted"])
        text(s, 0.9, H - 1.0, 6.0, 0.4, meta, 13, t["text"], True)
    elif lay == "corner":
        box(s, W - 6.0, H - 6.0, 6.0, 6.0, P, "tri", flip="h")
        box(s, W - 2.6, H - 2.6, 2.6, 2.6, A, "tri", flip="h")
        text(s, 0.9, 1.5, 7.6 if pic else 8.0, 2.6, title, 42, t["title"], True, anchor="b", role="title")
        text(s, 0.9, 4.4, 7.0, 0.8, sub, 18, t["muted"])
        text(s, 0.9, H - 1.0, 6.0, 0.4, meta, 13, t["muted"])
    elif lay == "nature":
        deco_pic(s, t, W - 6.3, 0.0, 6.3, H)
        box(s, 0.9, 1.25, 0.42, 0.42, A, "oval")
        text(s, 0.9, 1.9, 7.0, 2.4, title, 42, t["title"], True, anchor="b", role="title")
        text(s, 0.9, 4.6, 6.6, 0.8, sub, 18, t["muted"])
        text(s, 0.9, H - 1.0, 6.0, 0.4, meta, 13, t["muted"])
    elif lay == "photo":
        ph = 4.35
        img = theme_photo("표지", W * XF, ph, t)
        if img:
            picture(s, 0, 0, W, ph, img, stretch=True)
        else:
            box(s, 0, 0, W, ph, P); box(s, 0, ph - 0.12, W, 0.12, A)
        bw = min(W - 2.4, 8.4)
        box(s, (W - bw) / 2, 1.45, bw, 1.45, "F4F0E4", "round", 0.08)
        text(s, (W - bw) / 2 + 0.3, 1.45, bw - 0.6, 1.45, title, fit_title(title, bw - 0.6, (40, 34, 28, 24)), "1A1A1A", True, align="c", anchor="m", role="title")
        box(s, 0.12, ph + 0.1, W - 0.24, 0.03, P); box(s, 0.12, H - 0.15, W - 0.24, 0.03, P)
        box(s, 0.12, ph + 0.1, 0.03, H - ph - 0.25, P); box(s, W - 0.15, ph + 0.1, 0.03, H - ph - 0.25, P)
        text(s, 1.0, ph + 0.55, W - 2.0, 0.6, sub, 20, t["title"], True, align="c", anchor="m")
        text(s, 1.0, H - 1.25, W - 1.6, 0.8, meta, 16, t["title"], True, align="r", anchor="b")
    return s


# ───────────────────────── 간지 · 맺음 ─────────────────────────
def section_page(t, title, label="", sub="", pic=""):
    lay = t["layout"]
    if lay == "photo" and not label:                      # 사진 서식의 맺음 쪽: 오른쪽에 사진, 왼쪽에 인사말
        s = Page(t["bg"]); pw = W * 0.52
        img = theme_photo("맺음", pw * XF, H, t)
        if img:
            picture(s, W - pw, 0, pw, H, img, stretch=True)
        else:
            box(s, W - pw, 0, pw, H, t["primary"])
        box(s, 1.0, 2.75, 0.9, 0.04, "1A1A1A")
        text(s, 0.9, 2.9, W - pw - 1.3, 1.4, title, 40, "1A1A1A", True, anchor="m", role="title")
        box(s, W - pw - 1.6, 4.45, 0.9, 0.04, "1A1A1A")
        if sub:
            text(s, 0.9, 4.7, W - pw - 1.3, 0.6, sub, 18, t["muted"])
        return s
    if lay in ("dark", "minimal"):
        bg, fg, soft, deco = t["bg"], t["title"], t["muted"], t["surface"]
    else:
        bg, fg, soft, deco = t["primary"], t["on_primary"], t["on_primary"], None
    s = Page(bg)
    A = t["accent"]
    if lay == "nature":
        deco_pic(s, t, W - 5.2, H - 5.2, 5.2, 5.2, on=bg); pic = ""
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
    text(s, 0.9, 3.1, 7.6 if pic else 10.0, 1.8, title, 40, fg, True, role="title")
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
    elif lay == "nature":
        deco_pic(s, t, W - 2.9, H - 2.9, 2.9, 2.9, soft=0.72)                     # 글을 가리지 않게 아주 옅게, 맨 밑에 깐다
        box(s, 0.9, 0.76, 0.34, 0.34, A, "oval", role="deco")
        text(s, 1.45, 0.6, 10.2, 0.7, title, fit_title(title, 10.2, (30, 26, 22)), t["title"], True, anchor="m", role="title")
        box(s, 0.9, 1.5, W - 1.8, 0.025, mix(t["primary"], t["bg"], 0.6))
        page_no(s, t, n)
    elif lay == "photo":
        box(s, 0, 0, W, 1.25, t["surface"]); box(s, 0, 1.25, W, 0.025, "BFBFBF")
        text(s, 0.6, 0.25, W - 2.4, 0.75, title, fit_title(title, W - 2.4, (30, 26, 22)), t["title"], True, anchor="m", role="title")
        num_text(s, W - 1.5, 0.45, 0.7, 0.35, f"{n:02d}", 12, t["muted"], align="r", anchor="m")
        area = (0.8, 1.75, W - 1.6, 4.85)
    if OPT["title_align"] == "c" and lay not in ("side", "minimal"):
        s.ops = [o for o in s.ops if o["role"] != "deco"]
        for o in s.ops:
            if o["role"] == "title":
                o.update(x=1.7, w=W - 3.4, align="c")
    fx = 4.9 if lay == "side" else 0.9
    lw = put_logo(s, fx, H - 0.68, 0.4)
    foot = " · ".join(v for v in (OPT["footer"], CUR["sec"] if OPT["show_sec"] else "") if v)
    if foot:
        text(s, fx + (lw + 0.2 if lw else 0), H - 0.5, 7.0, 0.3, foot, 10, t["muted"])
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
LVL = re.compile(r"^(\s*)(?:([-•*·▪○●□■▶◆‣–—◦∙❍◇▷▸])|(\d{1,2}[.)])|([가-하][.)])|([①-⑳]))?\s*(.*)$")
NUMEM = re.compile(r"(?<![\w*])(\d[\d,.]*\s?(?:%|퍼센트|건|명|원|일|개|회|배|시간|분|억|만|천|년|월|주|장|곳)?)")


def parse_items(ls):
    """내용 줄 → [(단계, 글)]. 기호가 처음 나온 순서와 들여쓰기로 단계를 정한다. (□ → ○ → - 등, 최대 3단계)"""
    order, out = [], []
    for l in ls:
        m = LVL.match(l)
        indent = len(m.group(1).replace("\t", "  ")) // 2
        key = m.group(2) or ("num" if m.group(3) else "han" if m.group(4) else "circ" if m.group(5) else "none")
        if key not in order:
            order.append(key)
        if m.group(6).strip():
            out.append((min(2, max(indent, order.index(key))), m.group(6).strip()))
    low = min((l for l, _ in out), default=0)
    return [(l - low, x) for l, x in out]


def as_items(items):
    return [(0, it) if isinstance(it, str) else it for it in items]


def lsize(base, lvl):
    return base if lvl == 0 else max(S(13), base - round((3 if lvl == 1 else 5) * OPT["scale"]))


def layout_bullets(items, w, h):
    """글자 크기와 쪽 나눔을 정한다. → (크기, [[(단계, 항목, 높이), ...], ...])"""
    items = as_items(items)
    sp = OPT["spacing"]
    for size in (S(22), S(20), S(18)):
        rows = []
        for lvl, it in items:
            sz = lsize(size, lvl)
            n = nlines(it, sz, w - 0.75 - 0.5 * lvl)
            rows.append((lvl, it, max(0.8, n * sz * 1.3 * sp / 72 + 0.35) if lvl == 0 else n * sz * 1.3 * sp / 72 + 0.2))
        if sum(r[2] for r in rows) <= h:
            return size, [rows]
    pages, cur, used = [], [], 0.0
    for r in rows:
        if cur and used + r[2] > h:
            pages.append(cur); cur, used = [], 0.0
        cur.append(r); used += r[2]
    if cur:
        pages.append(cur)
    return size, pages


def draw_bullets(s, t, rows, size, area, start=1, center=False):
    x, y, w, h = area
    total = sum(r[2] for r in rows)
    tops = [r for r in rows if r[0] == 0]
    if tops and len(tops) <= 5 and total < h * 0.7:      # 항목이 적으면 줄 간격을 넉넉하게
        extra = min(0.3, (h * 0.8 - total) / len(tops))
        rows = [(l, it, hh + (extra if l == 0 else 0)) for l, it, hh in rows]; total = sum(r[2] for r in rows)
    cy = y + (h - total) / 2 if center else y
    sp = 1.15 * OPT["spacing"]; num = start; step = -1
    for lvl, it, hh in rows:
        sz = lsize(size, lvl); at = len(s.ops)
        if lvl == 0 or OPT["body_align"] == "c" or step < 0:
            step += 1
        if OPT["body_align"] == "c":
            text(s, x, cy, w, hh, it, sz, t["text"], bold=False, align="c", anchor="m", spacing=sp, em=emc(t))
        elif lvl == 0:
            marker(s, t, x, cy + hh / 2, num); num += 1
            text(s, x + 0.75, cy, w - 0.75, hh, it, sz, t["text"], anchor="m", spacing=sp, em=emc(t))
        else:
            ix = x + 0.75 + 0.5 * lvl
            first = cy + min(hh / 2, sz * 0.65 * OPT["spacing"] / 72 + 0.1)
            if lvl == 1:
                box(s, ix - 0.3, first - 0.02, 0.14, 0.04, t["muted"])
            else:
                box(s, ix - 0.26, first - 0.035, 0.07, 0.07, t["muted"], "oval")
            text(s, ix, cy, w - 0.75 - 0.5 * lvl, hh, it, sz, t["text"] if lvl == 1 else mix(t["text"], t["bg"], 0.25), anchor="m", spacing=sp, em=emc(t))
        for o in s.ops[at:]:
            o["step"] = step                   # 같이 나타날 묶음 (큰 항목과 그 아래 항목)
        cy += hh


def bullets_pages(t, title, items, n, pic=""):
    out = []
    items = as_items(items)
    if OPT["emph_num"]:
        items = [(l, x if "**" in x else NUMEM.sub(r"**\1**", x)) for l, x in items]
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
        start += sum(1 for r in rows if r[0] == 0)
        out.append(s)
    return out


def twocol_pages(t, title, items, n):
    """목록을 두 줄(2열)로 나눠 놓는다. 한 장에 다 안 들어가면 기본 모양으로 돌아간다."""
    items = as_items(items)
    s, (x, y, w, h), _ = content_frame(t, title, n)
    half = math.ceil(len(items) / 2); cw = (w - 0.6) / 2
    a, b = layout_bullets(items[:half], cw, h), layout_bullets(items[half:], cw, h)
    if len(items) < 2 or len(a[1]) > 1 or len(b[1]) > 1:
        return bullets_pages(t, title, items, n)
    size = min(a[0], b[0])
    draw_bullets(s, t, layout_bullets(items[:half], cw, h)[1][0], size, (x, y, cw, h), 1)
    draw_bullets(s, t, layout_bullets(items[half:], cw, h)[1][0], size, (x + cw + 0.6, y, cw, h), half + 1)
    return [s]


def grid_pages(t, title, items, n):
    """목록을 카드 격자로 놓는다. 낱말에 맞는 그림이 있으면 번호 대신 그림을 넣는다. (6개까지)"""
    items = as_items(items)
    k = len(items)
    if not 2 <= k <= 6:
        return bullets_pages(t, title, items, n)
    s, (x, y, w, h), inner = content_frame(t, title, n)
    cols = k if k <= 3 else (2 if k == 4 else 3); rows = math.ceil(k / cols); gap = 0.35
    pairs = [split_pair(it) for _, it in items]
    simple = not any(d for _, d in pairs)                    # 설명 없이 낱말만 있는 카드
    cw = (w - gap * (cols - 1)) / cols
    ch = min(2.2 if simple else (2.6 if rows == 1 else 2.1), (h - gap * (rows - 1)) / rows)
    y0 = y + (h - (ch * rows + gap * (rows - 1))) / 2
    ink = t["accent"] if t["layout"] == "dark" else t["primary"]
    for i, (_, it) in enumerate(items):
        r, c = divmod(i, cols)
        cx, cy = x + (cw + gap) * c, y0 + (ch + gap) * r
        box(s, cx, cy, cw, ch, inner, "round", 0.07)
        hd, desc = pairs[i]
        name = art.pick(hd) if OPT["auto_art"] else ""
        if simple:                                           # 그림(또는 번호)을 가운데 크게, 글은 그 아래 가운데
            d = min(0.95, ch * 0.42); ix = cx + (cw - d) / 2
            if name:
                art_pic(s, name, ix, cy + 0.3, d, ink, mix(inner, ink, 0.4))
            else:
                box(s, ix, cy + 0.3, d, d, t["primary"], "oval")
                text(s, ix, cy + 0.3, d, d, str(i + 1), 22, t["on_primary"], True, "c", "m")
            text(s, cx + 0.25, cy + 0.4 + d, cw - 0.5, ch - d - 0.55, hd, S(18), t["text"], True, align="c", anchor="m", spacing=1.15, em=emc(t))
            continue
        if name:
            art_pic(s, name, cx + 0.3, cy + 0.3, 0.62, ink, mix(inner, ink, 0.4))
        else:
            box(s, cx + 0.3, cy + 0.32, 0.5, 0.5, t["primary"], "oval")
            text(s, cx + 0.3, cy + 0.32, 0.5, 0.5, str(i + 1), 15, t["on_primary"], True, "c", "m")
        if desc:
            text(s, cx + 0.3, cy + 1.0, cw - 0.6, 0.45, hd, 18, ink, True, anchor="m", em=emc(t), role="sub")
            text(s, cx + 0.3, cy + 1.5, cw - 0.6, ch - 1.65, desc, S(15), t["text"], spacing=1.2 * OPT["spacing"], em=emc(t))
        else:
            text(s, cx + 0.3, cy + 1.0, cw - 0.6, ch - 1.15, hd, S(17), t["text"], spacing=1.2 * OPT["spacing"], em=emc(t))
    return [s]


def toc_page(t, sections, n):
    s, (x, y, w, h), _ = content_frame(t, "목차", n)
    sections = sections[:8]
    rh = min(0.85, h / len(sections)); y0 = y + (h - rh * len(sections)) / 2 if t["layout"] == "side" else y
    for i, sec in enumerate(sections):
        text(s, x, y0 + rh * i, 1.0, rh, f"{i + 1:02d}", S(26), emc(t) if t["layout"] != "minimal" else t["accent"], True, anchor="m")
        s.ops[-1]["toc"] = i
        text(s, x + 1.2, y0 + rh * i, w - 1.2, rh, sec, S(22), t["text"], anchor="m")
        s.ops[-1]["toc"] = i
    return s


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
        text(s, cx + 0.4, y + 0.35, cw - 0.8, 0.5, hd, 22 if k <= 2 else 20, head, True, align=al, anchor="m", role="sub")
        text(s, cx + 0.4, y + 1.1, cw - 0.8, h - 1.4, ls or [""], size, t["text"], align=al, spacing=sp, em=emc(t))
    return [s]


# ───────────────────────── 표 ─────────────────────────
def side_text(s, t, side, area):
    """왼쪽에 설명 글을 놓고, 남은 오른쪽 영역을 돌려준다."""
    x, y, w, h = area
    if not side:
        return area
    lw = w * 0.36
    size, pages = layout_bullets(side, lw, h)
    draw_bullets(s, t, pages[0], min(size, S(20)), (x, y, lw, h))
    return (x + lw + 0.45, y, w - lw - 0.45, h)


def table_pages(t, title, rows, n, per=7, side=(), lead=(), foot=()):
    """표 슬라이드. lead: 표 위에 놓는 글 · foot: 표 아래에 놓는 글 · side: 표 왼쪽에 놓는 설명

    줄 높이는 글이 접히는 줄 수에 맞추고, 높이가 넘치면 다음 쪽으로 넘긴다. (머리글은 쪽마다 되풀이)
    """
    lead, foot, side = list(lead), list(foot), list(side)
    if not rows:
        return bullets_pages(t, title, lead + side + foot, n)
    cols = max(len(r) for r in rows)
    rows = [r + [""] * (cols - len(r)) for r in rows]
    head, body = rows[0], rows[1:] or [[""] * cols]
    long_cells = max(wlen(c) for r in rows for c in r) > 26
    if side and (cols >= 4 or lead or long_cells):            # 칸이 많거나 글이 긴 표는 옆 설명을 두지 않는다 (표가 좁아져 글자가 세로로 쪼개짐)
        foot = side + foot; side = []
    _, area, _ = content_frame(t, title, n)
    base = {1: 16, 2: 16, 3: 16, 4: 14, 5: 13}.get(cols, 12)
    tw = area[2] - (area[2] * 0.36 + 0.45 if side else 0)
    lsize = S(15)
    def block_h(lines, w):
        return sum(nlines(l, lsize, w) * lsize / 72 * 1.3 + 0.08 for l in lines) + (0.12 if lines else 0)
    lead_h = block_h(lead, area[2]); foot_h = block_h(foot, area[2])
    plan = None
    for size in dict.fromkeys(S(v) for v in range(16, 10, -1)):  # 한 쪽에 다 들어가는 가장 큰 글자를 고른다
        widths = col_widths(rows, tw, size); hs = row_heights(rows, widths, size)
        if sum(hs) + lead_h <= area[3]:
            plan = (size, widths, hs); break
    if plan is None:                                           # 한 쪽에 안 들어가면: 칸 수에 맞는 크기에서, 한 줄이 쪽 높이의 절반을 넘지 않을 때까지 줄인다
        for size in dict.fromkeys(S(v) for v in range(base, 10, -1)):
            widths = col_widths(rows, tw, size); hs = row_heights(rows, widths, size)
            plan = (size, widths, hs)
            if max(hs[1:] or hs) <= area[3] * 0.5:
                break
    size, widths, hs = plan
    # 쪽 나누기
    chunks, cur, used = [], [], 0.0
    for r, h in zip(body, hs[1:] or [0.44]):
        room = area[3] - hs[0] - (lead_h if not chunks else 0)
        if cur and used + h > room:
            chunks.append(cur); cur, used = [], 0.0
        cur.append((r, h)); used += h
    chunks.append(cur)
    out = []
    for i, ch in enumerate(chunks):
        tt = title if i == 0 else f"{title} (계속)"
        s, area, _ = content_frame(t, tt, n + i)
        x, y, w, h = side_text(s, t, side if i == 0 else (), area)
        if i == 0 and lead:
            yy = y
            for l in lead:
                k = nlines(l, lsize, w)
                text(s, x, yy, w, k * lsize / 72 * 1.3, l, lsize, t["text"], spacing=1.2); yy += k * lsize / 72 * 1.3 + 0.08
            y += lead_h; h -= lead_h
        heights = [hs[0]] + [hh for _, hh in ch]
        scale = min(1.0, h / sum(heights))                       # 한 줄이 쪽보다 큰 드문 경우에만 줄인다
        heights = [v * scale for v in heights]
        table(s, x, y, w, sum(heights), [head] + [r for r, _ in ch], t, size, widths=widths, heights=heights)
        if i == len(chunks) - 1 and foot:
            if sum(heights) + foot_h <= h:
                yy = y + sum(heights) + 0.14
                for l in foot:
                    k = nlines(l, lsize, w)
                    text(s, x, yy, w, k * lsize / 72 * 1.3, l, lsize, t["muted"] if l.lstrip().startswith(("※", "*")) else t["text"], spacing=1.2); yy += k * lsize / 72 * 1.3 + 0.08
                foot = []
        out.append(s)
    if foot:                                                    # 표 아래에 자리가 없으면 다음 쪽에 목록으로
        out += bullets_pages(t, f"{title} (계속)", foot, n + len(out))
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


PICLEFT = re.compile(r"^\s*\[그림위치\]\s*왼쪽\s*$")


def image_pages(t, title, paths, items, n, left=False):
    s, area, inner = content_frame(t, title, n)
    x, y, w, h = area
    paths = paths[:4]
    if len(paths) <= 1:
        if items:
            lw = w * 0.44
            size, pages = layout_bullets(items, lw, h)
            if left:                    # 원래 PPT에서 그림이 왼쪽에 있었으면 그대로 왼쪽에
                draw_bullets(s, t, pages[0], size, (x + w - lw, y, lw, h))
                w = w - lw - 0.4
            else:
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
CHART = re.compile(r"^\s*\[(막대|가로막대|누적|꺾은선|원|도넛)\]\s*$")
UNIT = re.compile(r"^\s*\[단위\]\s*(.*)$")
HILITE = re.compile(r"^\s*\[강조\]\s*(.*)$")


def to_num(c):
    m = re.search(r"-?\d[\d,]*\.?\d*", c or "")
    try:
        return float(m.group().replace(",", "")) if m else None
    except ValueError:
        return None


def parse_chart(ls):
    """→ dict(ctype, cats, series, unit, hi)"""
    ctype, unit, hi, rest = "막대", "", "", []
    for l in ls:
        if CHART.match(l):
            ctype = CHART.match(l).group(1)
        elif UNIT.match(l):
            unit = UNIT.match(l).group(1).strip()
        elif HILITE.match(l):
            hi = HILITE.match(l).group(1).strip()
        else:
            rest.append(l)
    rows = [r for r in parse_rows(rest) if len(r) >= 2]
    cats, series = [], []
    if rows:
        head = None
        if all(to_num(c) is None for c in rows[0][1:]):
            head, rows = rows[0], rows[1:]
        cats = [r[0] for r in rows]
        ncol = max((len(r) for r in rows), default=0)
        for j in range(1, ncol):
            vals = [to_num(r[j]) if j < len(r) else None for r in rows]
            if any(v is not None for v in vals):
                name = head[j] if head and j < len(head) and head[j] else ("값" if ncol == 2 else f"값 {j}")
                series.append((name, [v or 0 for v in vals]))
        if ctype in ("원", "도넛"):
            series = series[:1]
    return dict(ctype=ctype, cats=cats, series=series, unit=unit, hi=cats.index(hi) if hi in cats else -1)


def chart_groups(ls):
    """내용을 차트별로 나눈다. ([차트 내용 줄 묶음…], 옆 설명)"""
    side = [strip_mark(l) for l in ls if DASH.match(l) and "|" not in l and "\t" not in l]
    rest = [l for l in ls if not (DASH.match(l) and "|" not in l and "\t" not in l)]
    groups = []
    for l in rest:
        if CHART.match(l) or not groups:
            groups.append([])
        groups[-1].append(l)
    return groups[:2], side


def chart_pages(t, title, ls, n):
    groups, side = chart_groups(ls)
    charts = [c for c in (parse_chart(g) for g in groups) if c["cats"] and c["series"]]
    s, area, inner = content_frame(t, title, n)
    x, y, w, h = side_text(s, t, side, area)
    if not charts:
        box(s, x, y, w, h, inner, "round", 0.04)
        text(s, x, y, w, h, "차트로 그릴 숫자가 없습니다 (예: 1분기 | 120)", 16, t["muted"], align="c", anchor="m")
    else:
        gap = 0.5; cw = (w - gap * (len(charts) - 1)) / len(charts)
        for i, c in enumerate(charts):
            chart(s, x + (cw + gap) * i, y, cw, h, c, t)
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
            text(s, cx + 0.3, cy + 0.95, cw - 0.6, 0.5, hd, 18, head, True, anchor="m", role="sub")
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
                text(s, x, cy, lw, rh, when, 18, head, True, align="r", anchor="m", role="sub")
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


# ───────────────────────── 대시보드: 지표 카드 + 차트 여러 개를 한 장에 ─────────────────────────
KPI = re.compile(r"^\s*\[지표\]\s*(.*)$")
PANEL = re.compile(r"^\s*\[(막대|가로막대|누적|꺾은선|원|도넛)\]\s*(.*)$")


def parse_dashboard(ls):
    """→ ([(이름, 값, 덧말)…], [(차트 제목, 차트)…])   차트: parse_chart 결과"""
    kpis, panels, cur = [], [], None
    for l in ls:
        if KPI.match(l):
            p = [x.strip() for x in re.split(r"\s*(?:\||\t)\s*", KPI.match(l).group(1))]
            if p and p[0]:
                kpis.append((p[0], p[1] if len(p) > 1 else "", p[2] if len(p) > 2 else ""))
            cur = None
        elif PANEL.match(l):
            m = PANEL.match(l); cur = [m.group(2).strip(), [f"[{m.group(1)}]"]]; panels.append(cur)
        elif cur is not None:
            cur[1].append(l)
    charts = [(name, c) for name, c in ((name, parse_chart(rows)) for name, rows in panels) if c["cats"] and c["series"]]
    return kpis, charts


def dashboard_pages(t, title, ls, n):
    kpis, charts = parse_dashboard(ls)
    kpis = kpis[:4]; out = []
    per = 3 if kpis else 4
    chunks = [charts[i:i + per] for i in range(0, len(charts), per)] or [[]]
    head = t["accent"] if t["layout"] == "dark" else t["primary"]
    for pi, ch in enumerate(chunks[:3]):
        s, (x, y, w, h), inner = content_frame(t, title if pi == 0 else f"{title} (계속)", n + pi)
        s.ops = [o for o in s.ops if not (o["op"] == "pic" and o.get("role") == "art")]      # 차트를 가리지 않게 구석 장식은 뺀다
        top = y
        if kpis and pi == 0:
            k = len(kpis); gap = 0.3; cw = (w - gap * (k - 1)) / k; kh = 1.3 if ch else min(3.0, h)
            ky = y if ch else y + (h - kh) / 2
            for i, (name, val, note) in enumerate(kpis):
                cx = x + (cw + gap) * i
                box(s, cx, ky, cw, kh, inner, "round", 0.06)
                text(s, cx + 0.2, ky + 0.1, cw - 0.4, 0.34, name, 13, t["muted"], anchor="m")
                big = 30 if kh < 2 else 44
                vs = next((z for z in (big, big - 6, big - 10) if nlines(val, z, cw - 0.4) <= 1), big - 12)
                text(s, cx + 0.2, ky + 0.42, cw - 0.4, kh - (0.82 if note else 0.52), val, vs, head, True, anchor="m")
                if note:
                    up = re.search(r"[+▲↑]|증가|늘", note); down = re.search(r"(?<![\d\w])-\s*\d|[▼↓]|감소|줄", note)
                    text(s, cx + 0.2, ky + kh - 0.42, cw - 0.4, 0.32, note, 12, emc(t) if (up or down) else t["muted"], bool(up or down), anchor="m")
            top = ky + kh + 0.25
        if ch:
            hh = y + h - top; m = len(ch)
            cols = 2 if m == 4 else m; rows = 2 if m == 4 else 1
            gap = 0.35; cw = (w - gap * (cols - 1)) / cols; chh = (hh - gap * (rows - 1)) / rows
            for i, (name, c) in enumerate(ch):
                r, col = divmod(i, cols); cx = x + (cw + gap) * col; cy = top + (chh + gap) * r
                box(s, cx, cy, cw, chh, inner, "round", 0.04)
                th = 0.4 if name else 0.08
                if name:
                    text(s, cx + 0.2, cy + 0.06, cw - 0.4, 0.36, name, 14, head, True, anchor="m", role="sub")
                chart(s, cx + 0.12, cy + th, cw - 0.24, chh - th - 0.08, c, t, back=inner)
                s.ops[-1]["size"] = min(s.ops[-1].get("size", 12), 10 if cols >= 3 else 12)        # 좁은 칸에서는 차트 글자를 줄인다
        elif not kpis:
            box(s, x, y, w, h, inner, "round", 0.04)
            text(s, x, y, w, h, "[지표] 이름 | 값 | 덧말,  [막대] 차트 제목 처럼 적어 주세요", 16, t["muted"], align="c", anchor="m")
        out.append(s)
    return out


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


SHAPE = re.compile(r"^\s*\[모양\]\s*(.*)$")
SHAPES = ("기본", "2열", "카드")


def slide_shape(body):
    for l in (body or "").splitlines():
        m = SHAPE.match(l)
        if m:
            return m.group(1).strip()
    return ""


def body_lines(body, with_notes=False):
    ls = [l.rstrip() for l in (body or "").splitlines() if l.strip() and not ART.match(l) and not SHAPE.match(l)]
    notes = [MEMO.match(l).group(1) for l in ls if MEMO.match(l)]
    ls = [l for l in ls if not MEMO.match(l)]
    return (ls, "\n".join(notes)) if with_notes else ls


def picture_paths(ls):
    ls = [l for l in ls if not PICLEFT.match(l)]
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


LEAD = re.compile(r"^\s*\[위\]\s*(.*)$")          # 표 위에 놓는 글
FOOT = re.compile(r"^\s*\[아래\]\s*(.*)$")       # 표 아래에 놓는 글
ROMAN = re.compile(r"^\s*(?:[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩⅪⅫ]+|[IVX]{1,4})\s*[.．]\s*\S")
PART = re.compile(r"\s*\(\d+\)$")                # 한 묶음을 여러 장으로 나눴을 때 붙는 (2) (3)


def parse_rows(lines):
    rows = []
    for l in lines:
        if set(l.strip()) <= set("|-: ") or LEAD.match(l) or FOOT.match(l):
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


def canvas_w():
    return W * (0.75 if OPT["ratio"] == "4:3" else 1.0)


def fit_ratio(page, f):
    """16:9로 짠 쪽을 4:3 폭에 맞춘다. 원·그림은 모양을 지키고, 글 칸은 폭만 줄인다."""
    for o in page.ops:
        keep = (o["op"] == "pic" and not o.get("stretch")) or (o["op"] == "box" and (o["kind"] in ("oval", "tri") or (o["w"] <= 0.6 and o["h"] <= 0.6)))
        if keep:
            nw, nh = o["w"] * f, o["h"] * f
            if o["y"] <= 0.01:
                ny = o["y"]
            elif o["y"] + o["h"] >= H - 0.01:
                ny = H - nh
            else:
                ny = o["y"] + (o["h"] - nh) / 2
            if o["x"] + o["w"] >= W - 0.01:
                nx = W * f - nw
            elif o["x"] <= 0.01:
                nx = o["x"] * f
            else:
                nx = (o["x"] + o["w"] / 2) * f - nw / 2
            o.update(x=nx, y=ny, w=nw, h=nh)
        else:
            o["x"] *= f; o["w"] *= f
            if o["op"] == "text" and o["size"] >= 34:
                o["size"] = round(o["size"] * 0.85)
            if o["op"] == "table":
                o["widths"] = [v * f for v in o["widths"]]


def build_pages(slides, t):
    """슬라이드 목록 → [(원본 슬라이드 번호, Page), ...]"""
    global XF
    XF = 0.75 if OPT["ratio"] == "4:3" else 1.0
    t = themed(t)
    out = []; sec = 0; last_shape = ""; hidden = []; sec_at = {}
    CUR["sec"] = ""
    sections = [sl.get("title", "").strip() for sl in slides if sl.get("kind") == "간지" and sl.get("title", "").strip()]
    roman = list(dict.fromkeys(sl.get("title", "").strip() for sl in slides if sl.get("kind") not in ("표지", "맺음")
                               and ROMAN.match(sl.get("title", "")) and not PART.search(sl.get("title", ""))))
    by_roman = len(roman) >= 3                 # 'Ⅰ. Ⅱ. Ⅲ.'으로 짠 문서는 간지가 아니어도 그 제목들을 목차로 삼는다
    if by_roman:
        sections = roman
    toc_done = not (OPT["toc"] and len(sections) >= 2)
    for idx, sl in enumerate(slides):
        kind = sl.get("kind", "목록"); title = sl.get("title", "").strip()
        ls, notes = body_lines(sl.get("body", ""), True)
        n = len(out) + 1
        shape = ""
        if by_roman and title in sections and sections.index(title) not in sec_at and kind != "표지":
            sec_at[sections.index(title)] = len(out); CUR["sec"] = title
        if kind == "표지":
            ls = [fmt_date(strip_mark(l)) for l in ls]
            pic = choose_art(sl, OPT["deco_art"]) or ("발표" if OPT["deco_art"] and slide_art(sl.get("body", "")) is None else "")
            pages = [title_page(t, title, ls[0] if ls else "", " · ".join(ls[1:3]), pic)]
            if not toc_done:
                pages.append(toc_page(t, sections, n + 1)); toc_done = True
        elif kind == "간지":
            sec += 1; CUR["sec"] = title
            if title and not by_roman:
                sec_at[len(sec_at)] = len(out)
            label = sections.index(title) + 1 if by_roman and title in sections else sec
            pages = [section_page(t, title, "" if by_roman and title not in sections else f"{label:02d}", ls[0] if ls else "", choose_art(sl, OPT["deco_art"]))]
        elif kind == "맺음":
            pages = [section_page(t, title or "감사합니다", "", ls[0] if ls else "", choose_art(sl, False))]
        elif kind == "2단 카드":
            cards = parse_cards(ls)
            pages = cards_pages(t, title, cards, n) if cards else bullets_pages(t, title, [], n)
        elif kind == "표":
            side = [strip_mark(l) for l in ls if DASH.match(l) and "|" not in l and "\t" not in l]
            rows = parse_rows([l for l in ls if not (DASH.match(l) and "|" not in l and "\t" not in l)])
            pages = table_pages(t, title, rows, n, side=side, lead=[LEAD.match(l).group(1) for l in ls if LEAD.match(l)],
                                foot=[FOOT.match(l).group(1) for l in ls if FOOT.match(l)])
        elif kind == "차트":
            pages = chart_pages(t, title, ls, n)
        elif kind == "대시보드":
            pages = dashboard_pages(t, title, ls, n)
        elif kind == "절차":
            pages = steps_pages(t, title, [split_pair(l) for l in ls], n)
        elif kind == "일정":
            pages = timeline_pages(t, title, [split_pair(l) for l in ls], n)
        elif kind == "숫자":
            pages = numbers_pages(t, title, [split_pair(l) for l in ls], n)
        elif kind == "그림":
            left = any(PICLEFT.match(l) for l in ls)
            paths, items = picture_paths(ls)
            pages = image_pages(t, title, paths, items, n, left)
        else:
            items = parse_items(ls)
            if OPT["detail"] < 2:               # 상세도 다이얼: 깊은 단계는 접어서 발표자 메모로 옮긴다 (지우지 않음)
                folded = [x for l, x in items if l > OPT["detail"]]
                items = [(l, x) for l, x in items if l <= OPT["detail"]]
                if folded:
                    notes = "\n".join(v for v in (notes, "[접어 둔 내용]", *("· " + plain(x) for x in folded)) if v)
                    if OPT["appendix"]:
                        hidden.append((idx, len(out), title, parse_items(ls)))
            flat = all(l == 0 for l, _ in items)
            shape = slide_shape(sl.get("body", ""))
            if shape not in SHAPES:        # 자동: 같은 모양이 이어지면 카드 모양으로 바꿔 준다
                shape = "카드" if (OPT["vary"] and flat and last_shape == "기본" and 3 <= len(items) <= 6
                                 and all(wlen(x) <= 34 for _, x in items)) else "기본"
            if not flat:
                shape = "기본"
            if shape == "카드":
                pages = grid_pages(t, title, items, n)
            elif shape == "2열":
                pages = twocol_pages(t, title, items, n)
            else:
                pages = bullets_pages(t, title, items, n, choose_art(sl, OPT["auto_art"]))
        last_shape = shape
        if pages and notes:
            pages[0].notes = notes
        out += [(idx, p) for p in pages]
    for idx, at, title, items in hidden:        # 숨은 부록: 접은 내용을 뒤쪽 부록 장으로 만들고, 서로 오가는 단추를 단다
        keep = CUR["sec"]; CUR["sec"] = "부록"
        pages = bullets_pages(t, f"부록 · {title}", items, len(out) + 1)
        CUR["sec"] = keep
        jump_button(out[at][1], t, "자세히 보기 ▸", len(out))
        for p in pages:
            jump_button(p, t, "◂ 본문으로", at); p.appendix = True
        out += [(idx, p) for p in pages]
    for _, p in out:                            # 목차의 장 이름을 누르면 그 장으로 건너간다
        for o in p.ops:
            if "toc" in o and o["toc"] in sec_at:
                o["link"] = sec_at[o["toc"]]
    if OPT["progress"] and len(out) > 2:        # 진행 막대
        for i, (idx, p) in enumerate(out):
            if slides[idx].get("kind") not in ("표지", "맺음"):
                p.ops.append(dict(op="box", x=0, y=H - 0.07, w=W * (i + 1) / len(out), h=0.07, fill=t["accent"], kind="rect", radius=0, flip="", role="deco"))
    if XF != 1.0:
        for _, p in out:
            fit_ratio(p, XF)
    for idx, p in out:
        p.kind = slides[idx].get("kind", "목록"); p.hidden = bool(slides[idx].get("_hide"))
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
            items = parse_items(ls)
            if not items:
                m.append("내용이 없습니다")
            else:
                shape = slide_shape(sl.get("body", ""))
                _, pages = layout_bullets(items, W - 1.8, 4.5)
                if len(pages) > 1 and shape not in ("2열", "카드"):
                    m.append(f"내용이 많아 {len(pages)}장으로 나뉩니다")
                if shape == "카드" and not 2 <= len(items) <= 6:
                    m.append("카드 모양은 항목이 2~6개일 때만 됩니다")
                if any(wlen(it) > 75 for _, it in items):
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
            groups, _ = chart_groups(ls)
            cs = [parse_chart(g) for g in groups] or [parse_chart([])]
            if not any(c["series"] for c in cs):
                m.append("차트로 그릴 숫자가 없습니다")
            elif max(len(c["cats"]) for c in cs) > 10:
                m.append("항목이 10개를 넘어 차트가 빽빽합니다")
        elif kind == "대시보드":
            kp, ch = parse_dashboard(ls)
            if not kp and not ch:
                m.append("대시보드에 놓을 지표나 차트가 없습니다")
            elif len(kp) > 4:
                m.append("지표 카드는 4개까지만 놓입니다")
            elif any(len(c["cats"]) > 8 for _, c in ch):
                m.append("항목이 8개를 넘는 차트는 대시보드에서 빽빽합니다")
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
        vals = both[1:] if to_num(both[0][1]) is None and to_num(both[0][0]) is None else both      # 첫 줄이 머리글(구분 | 건수)이어도 차트로 본다
        if all(to_num(p[1]) is not None and len(p[1]) <= 12 for p in vals) and len(vals) >= 3:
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
def _font(run, size, color, bold, font=None):
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    from pptx.oxml.ns import qn
    font = font or OPT["font"]
    f = run.font; f.size = Pt(size); f.bold = bold; f.color.rgb = RGBColor.from_string(color); f.name = font
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = rPr.makeelement(qn("a:ea"), {}); rPr.append(ea)
    ea.set("typeface", font)


def _chart(s, o, g):
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
    ct = o["ctype"]
    kind = {"막대": XL_CHART_TYPE.COLUMN_CLUSTERED, "가로막대": XL_CHART_TYPE.BAR_CLUSTERED, "누적": XL_CHART_TYPE.COLUMN_STACKED,
            "꺾은선": XL_CHART_TYPE.LINE_MARKERS, "원": XL_CHART_TYPE.PIE, "도넛": XL_CHART_TYPE.DOUGHNUT}[ct]
    flip = ct == "가로막대"                      # 가로 막대는 첫 항목이 맨 위에 오도록 순서를 뒤집어 넣는다
    order = list(range(len(o["cats"])))[::-1] if flip else list(range(len(o["cats"])))
    cd = CategoryChartData(); cd.categories = [o["cats"][i] for i in order]
    for name, vals in o["series"]:
        cd.add_series(name, [vals[i] for i in order])
    ch = s.shapes.add_chart(kind, *g, cd).chart
    ch.font.size = Pt(o["size"]); ch.font.name = OPT["font"]; ch.font.color.rgb = RGBColor.from_string(o["color"])
    ch.has_title = False
    pie = ct in ("원", "도넛")
    ch.has_legend = pie or len(o["series"]) > 1
    if ch.has_legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False
    plot = ch.plots[0]
    plot.has_data_labels = True
    whole = all(float(v).is_integer() for _, vals in o["series"] for v in vals)
    unit = o["unit"].replace('"', "")
    plot.data_labels.number_format = ("#,##0" if whole else "#,##0.0") + (f'"{unit}"' if unit else "")
    plot.data_labels.number_format_is_linked = False
    plot.data_labels.font.size = Pt(max(9, o["size"] - 2))
    if pie:
        for i in range(len(o["cats"])):
            pt = plot.series[0].points[i]
            pt.format.fill.solid(); pt.format.fill.fore_color.rgb = RGBColor.from_string(o["colors"][i])
    else:
        for i, ser in enumerate(plot.series):
            c = RGBColor.from_string(o["colors"][i])
            if ct == "꺾은선":
                ser.format.line.color.rgb = c; ser.format.line.width = Pt(2.5); ser.smooth = False
                ser.marker.format.fill.solid(); ser.marker.format.fill.fore_color.rgb = c
            else:
                ser.format.fill.solid(); ser.format.fill.fore_color.rgb = c
        if o["points"]:
            for k, i in enumerate(order):
                pt = plot.series[0].points[k]
                pt.format.fill.solid(); pt.format.fill.fore_color.rgb = RGBColor.from_string(o["points"][i])
        if ct in ("막대", "가로막대", "누적"):
            plot.gap_width = 90
        if ct == "누적":
            plot.overlap = 100
        va = ch.value_axis
        va.has_major_gridlines = True
        va.major_gridlines.format.line.color.rgb = RGBColor.from_string(o["grid"])
        va.format.line.fill.background()
        ch.category_axis.format.line.color.rgb = RGBColor.from_string(o["grid"])


def _after_fill(rPr, el):
    """글자 속성에서 채우기 다음, 글꼴 이름 앞 자리에 넣는다. (순서가 틀리면 파워포인트가 파일을 고치려 든다)"""
    from pptx.oxml.ns import qn
    for tag in ("a:effectDag", "a:effectLst", "a:pattFill", "a:gradFill", "a:solidFill", "a:noFill", "a:ln"):
        prev = rPr.find(qn(tag))
        if prev is not None:
            prev.addnext(el); return
    rPr.insert(0, el)


def _runs(p, line, o, color=None, bold=None):
    """**강조**는 굵은 강조색, __밑줄__은 밑줄, ==형광펜==은 노란 바탕으로 바꿔 넣는다."""
    from pptx.oxml import parse_xml
    from pptx.oxml.ns import nsdecls
    for part in MARKS.split(line):
        if not part:
            continue
        kind = "em" if EM.fullmatch(part) else "ul" if UL.fullmatch(part) else "hl" if HL.fullmatch(part) else ""
        r = p.add_run(); r.text = part[2:-2] if kind else part
        em = kind == "em"
        _font(r, o["size"], (o.get("em") or color or o["color"]) if em else ("222222" if kind == "hl" else (color or o["color"])), True if em else (o["bold"] if bold is None else bold), o.get("font"))
        rPr = r._r.get_or_add_rPr()
        if kind == "ul":
            r.font.underline = True
        if kind == "hl":
            _after_fill(rPr, parse_xml('<a:highlight %s><a:srgbClr val="%s"/></a:highlight>' % (nsdecls("a"), HL_COLOR)))
        if o.get("shadow"):
            _after_fill(rPr, parse_xml('<a:effectLst %s><a:outerShdw blurRad="38100" dist="25400" dir="2700000" algn="tl" rotWithShape="0"><a:srgbClr val="000000"><a:alpha val="35000"/></a:srgbClr></a:outerShdw></a:effectLst>' % nsdecls("a")))
    if not p.runs:
        _font(p.add_run(), o["size"], color or o["color"], False, o.get("font"))


def _timing(groups, effect):
    """누를 때마다 한 묶음씩 나타나게 하는 움직임 정보. groups: [[도형 번호…]…]"""
    n = [2]
    def nid():
        n[0] += 1; return n[0]
    clicks = []
    for g in groups:
        kids = []; o1, o2 = nid(), nid()          # 번호는 문서에 나오는 차례대로 매긴다
        for k, spid in enumerate(g):
            a, b_ = nid(), nid()
            body = ('<p:set><p:cBhvr><p:cTn id="%d" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="%d"/></p:tgtEl>'
                    '<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>' % (b_, spid))
            if effect == "fade":
                body += '<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="%d" dur="500"/><p:tgtEl><p:spTgt spid="%d"/></p:tgtEl></p:cBhvr></p:animEffect>' % (nid(), spid)
            kids.append('<p:par><p:cTn id="%d" presetID="%d" presetClass="entr" presetSubtype="0" fill="hold" nodeType="%s"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>%s</p:childTnLst></p:cTn></p:par>'
                        % (a, 10 if effect == "fade" else 1, "clickEffect" if k == 0 else "withEffect", body))
        clicks.append('<p:par><p:cTn id="%d" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst><p:par><p:cTn id="%d" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst>'
                      '<p:childTnLst>%s</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>' % (o1, o2, "".join(kids)))
    return ('<p:timing %s><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst><p:seq concurrent="1" nextAc="seek">'
            '<p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>%s</p:childTnLst></p:cTn>'
            '<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
            '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq></p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>') % ("%s", "".join(clicks))


def render_pptx(prs, page, links=None):
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
    from pptx.oxml.ns import qn
    SH = dict(rect=MSO_SHAPE.RECTANGLE, round=MSO_SHAPE.ROUNDED_RECTANGLE, oval=MSO_SHAPE.OVAL, tri=MSO_SHAPE.RIGHT_TRIANGLE,
              arrow=MSO_SHAPE.RIGHT_ARROW)
    AL = dict(l=PP_ALIGN.LEFT, c=PP_ALIGN.CENTER, r=PP_ALIGN.RIGHT)
    AN = dict(t=MSO_ANCHOR.TOP, m=MSO_ANCHOR.MIDDLE, b=MSO_ANCHOR.BOTTOM)
    has_title = any(o["op"] == "text" and o["role"] == "title" and any(l.strip() for l in o["lines"]) for o in page.ops)
    s = prs.slides.add_slide(prs.slide_layouts[5 if has_title else 6])       # 5: 제목만 있는 틀
    title_ph = s.shapes.title if has_title else None
    bg = s.background.fill; bg.solid(); bg.fore_color.rgb = RGBColor.from_string(page.bg)
    steps = {}
    for o in page.ops:
        g = [Inches(o[k]) for k in ("x", "y", "w", "h")]
        if o["op"] == "box":
            sh = s.shapes.add_shape(SH[o["kind"]], *g)
            if "step" in o:
                steps.setdefault(o["step"], []).append(sh.shape_id)
            sh.fill.solid(); sh.fill.fore_color.rgb = RGBColor.from_string(o["fill"])
            sh.line.fill.background(); sh.shadow.inherit = False
            if o["kind"] == "round":
                sh.adjustments[0] = o["radius"]
            if o["flip"]:
                sh._element.spPr.find(qn("a:xfrm")).set("flipH" if o["flip"] == "h" else "flipV", "1")
            if links is not None and "link" in o:
                links.append((sh, o["link"]))
        elif o["op"] == "text":
            if not any(l.strip() for l in o["lines"]):
                continue
            if o["role"] == "title" and title_ph is not None:
                # 진짜 제목 칸에 넣는다 (파워포인트 개요 보기에 제목이 나옴). 겹치는 순서는 그린 순서대로.
                tb, title_ph = title_ph, None
                el = tb._element; tree = el.getparent(); tree.remove(el); tree.append(el)
                tb.left, tb.top, tb.width, tb.height = g
            else:
                tb = s.shapes.add_textbox(*g)
            tf = tb.text_frame; tf.word_wrap = True; tf.auto_size = MSO_AUTO_SIZE.NONE; tf.vertical_anchor = AN[o["anchor"]]
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            for i, line in enumerate(o["lines"]):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.alignment = AL[o["align"]]; p.line_spacing = o["spacing"]
                p.space_before = Pt(o["size"] * 0.45 if i else 0)
                _runs(p, line, o)
            if "step" in o:
                steps.setdefault(o["step"], []).append(tb.shape_id)
            if links is not None and "link" in o:
                links.append((tb, o["link"]))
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
            for c in range(nc):
                tbl.columns[c].width = Inches(o["widths"][c])
            hts = o.get("heights")
            for r in range(nr):
                tbl.rows[r].height = Inches(hts[r]) if hts else int(g[3] / nr)
                for c in range(nc):
                    cell = tbl.cell(r, c)
                    cell.fill.solid()
                    fill = o["head_fill"] if r == 0 else (o["fill_a"] if r % 2 else o["fill_b"])
                    cell.fill.fore_color.rgb = RGBColor.from_string(fill)
                    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                    cell.margin_left = cell.margin_right = Inches(0.18)
                    p = cell.text_frame.paragraphs[0]
                    p.alignment = AL["c" if r == 0 and o["aligns"][c] == "r" else o["aligns"][c]]
                    _runs(p, rows[r][c], o, o["head_color"] if r == 0 else o["color"], r == 0 or r in o["bold_rows"])
    if title_ph is not None:
        title_ph._element.getparent().remove(title_ph._element)
    if page.notes:
        s.notes_slide.notes_text_frame.text = page.notes
    from pptx.oxml import parse_xml
    from pptx.oxml.ns import nsdecls
    def put(el):                                   # 슬라이드 정보 뒤, 정해진 차례(화면 전환 → 움직임)대로 넣는다
        anchor = s._element.find(qn("p:clrMapOvr"))
        anchor = anchor if anchor is not None else s._element.find(qn("p:cSld"))
        anchor.addnext(el)
    if OPT.get("animate") in ("fade", "appear") and len(steps) >= 2:
        put(parse_xml(_timing([steps[k] for k in sorted(steps)], OPT["animate"]) % nsdecls("p")))
    kind = getattr(page, "kind", "")
    move = OPT["transition"]
    if move == "auto":                             # 장의 성격에 맞게: 표지 · 맺음은 서서히, 간지는 밀기, 내용은 빠르게 서서히
        move, spd = ("push", "med") if kind == "간지" else ("fade", "slow") if kind in ("표지", "맺음") else ("fade", "fast")
    else:
        spd = "med"
    if move in TRANSITIONS:
        put(parse_xml('<p:transition %s spd="%s">%s</p:transition>' % (nsdecls("p"), spd, TRANSITIONS[move])))
    if getattr(page, "hidden", False):
        s._element.set("show", "0")                # 숨긴 장: 파일에는 있지만 슬라이드 쇼에서는 건너뛴다
    return s


TRANSITIONS = {"fade": "<p:fade/>", "push": '<p:push dir="l"/>', "wipe": '<p:wipe dir="r"/>', "split": '<p:split orient="vert" dir="out"/>',
               "cover": '<p:cover dir="l"/>', "dissolve": "<p:dissolve/>", "zoom": '<p:zoom dir="in"/>'}      # 화면 전환
WORK_PART = "/customXml/pptmaker.xml"


def save_pptx(slides, theme, path, state=None):
    """PPT로 저장한다. state를 주면 다듬던 작업 내용을 파일 안에 함께 넣어, 나중에 그대로 다시 불러올 수 있다."""
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation(); prs.slide_width = Inches(canvas_w()); prs.slide_height = Inches(H)
    links = []
    made = [render_pptx(prs, page, links) for _, page in build_pages(slides, theme)]
    for shape, target in links:                 # 본문 ↔ 부록을 오가는 단추
        if 0 <= target < len(made):
            shape.click_action.target_slide = made[target]
    if state is not None:
        import base64
        import json
        from pptx.opc.package import Part
        from pptx.opc.packuri import PackURI
        blob = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><pptmaker xmlns="urn:pptmaker:work">%s</pptmaker>'
                % base64.b64encode(json.dumps(state, ensure_ascii=False).encode("utf-8")).decode("ascii")).encode("utf-8")
        from pptx.opc.constants import RELATIONSHIP_TYPE as RT
        prs.part.relate_to(Part(PackURI(WORK_PART), "application/xml", prs.part.package, blob), RT.CUSTOM_XML)
    prs.save(path)
    return len(prs.slides._sldIdLst)


def read_work(path):
    """이 프로그램으로 만든 PPT 안에 들어 있는 작업 내용을 꺼낸다. 없으면 None."""
    import base64
    import json
    import zipfile
    try:
        with zipfile.ZipFile(path) as z:
            raw = z.read(WORK_PART.lstrip("/")).decode("utf-8")
        return json.loads(base64.b64decode(re.search(r">([A-Za-z0-9+/=]+)</pptmaker>", raw).group(1)).decode("utf-8"))
    except Exception:
        return None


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
            r = p.add_run(); r.text = plain(txt)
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
                c = parse_chart(chart_groups(ls)[0][0]) if chart_groups(ls)[0] else parse_chart([])
                if c["cats"] and c["series"]:
                    from pptx.chart.data import CategoryChartData
                    from pptx.enum.chart import XL_CHART_TYPE
                    cd = CategoryChartData(); cd.categories = c["cats"]
                    for name, vals in c["series"]:
                        cd.add_series(name, vals)
                    ct = {"막대": XL_CHART_TYPE.COLUMN_CLUSTERED, "가로막대": XL_CHART_TYPE.BAR_CLUSTERED, "누적": XL_CHART_TYPE.COLUMN_STACKED,
                          "꺾은선": XL_CHART_TYPE.LINE_MARKERS, "원": XL_CHART_TYPE.PIE, "도넛": XL_CHART_TYPE.DOUGHNUT}[c["ctype"]]
                    s.shapes.add_chart(ct, g[0], g[1], g[2], g[3], cd)
            else:
                img = next((PIC.match(l).group(1).strip().strip('"') for l in ls if PIC.match(l)), "")
                sz = image_size(img) if img and os.path.exists(img) else None
                if sz:
                    r = min(g[2] / sz[0], g[3] / sz[1])
                    pw, ph_ = int(sz[0] * r), int(sz[1] * r)
                    s.shapes.add_picture(img, g[0] + (g[2] - pw) // 2, g[1] + (g[3] - ph_) // 2, pw, ph_)
        else:
            items = parse_items(ls)
            for i in range(0, max(1, len(items)), 7):
                s = prs.slides.add_slide(l_content); set_title(s, title if i == 0 else f"{title} (계속)")
                fill(body_ph(s), [(it, lvl, False) for lvl, it in items[i:i + 7]])
        if notes and len(prs.slides._sldIdLst) > first:
            prs.slides[first].notes_slide.notes_text_frame.text = notes
    prs.save(path)
    return len(prs.slides._sldIdLst)
