# -*- coding: utf-8 -*-
"""서식 따오기: 다른 PPT 파일에서 색 · 글꼴 · 표지/맺음 그림만 읽어 '내 서식'으로 만든다.

글과 표 같은 내용은 가져오지 않는다. 인터넷을 쓰지 않는다.
"""
import colorsys
import io
import json
import os
import re
from collections import Counter

from pptx.oxml.ns import qn

A = qn("a:t")[:-1]            # 그리기 요소 이름 앞에 붙는 머리말
RASTER = ("jpg", "jpeg", "png", "bmp", "gif", "tif", "tiff")


def _hls(c):
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return colorsys.rgb_to_hls(r, g, b)          # (색상, 밝기, 채도)


def _mix(a, b, r):
    return "".join(f"{round(int(a[i:i + 2], 16) * (1 - r) + int(b[i:i + 2], 16) * r):02X}" for i in (0, 2, 4))


def colored(c):
    h, l, s = _hls(c)
    return s >= 0.18 and 0.12 <= l <= 0.82


def far(a, b):
    ha, la, sa = _hls(a); hb, lb, sb = _hls(b)
    dh = min(abs(ha - hb), 1 - abs(ha - hb))
    return dh > 0.08 or abs(la - lb) > 0.22


def _scheme(prs):
    """테마에 적힌 색과 글꼴 → ({이름: 색}, 본문 글꼴, 제목 글꼴)"""
    cols, body, head = {}, "", ""
    try:
        master = prs.slide_masters[0].part
        theme = next(r.target_part for r in master.rels.values() if r.reltype.endswith("/theme"))
        from lxml import etree
        root = etree.fromstring(theme.blob)
        for el in root.iter(A + "clrScheme"):
            for c in el:
                name = c.tag.split("}")[1]
                for v in c:
                    val = v.get("val") if v.tag == A + "srgbClr" else v.get("lastClr")
                    if val and re.fullmatch(r"[0-9A-Fa-f]{6}", val):
                        cols[name] = val.upper()
        def face(tag):
            for el in root.iter(A + tag):
                for f in el.iter(A + "font"):
                    if f.get("script") == "Hang" and f.get("typeface"):
                        return f.get("typeface")
                for k in ("ea", "latin"):
                    f = el.find(A + k)
                    if f is not None and f.get("typeface"):
                        return f.get("typeface")
            return ""
        body, head = face("minorFont"), face("majorFont")
    except Exception:
        pass
    return cols, body, head


def alarm(c):
    """빨강 계열 — 흔히 강조에 쓰는 색이라 서식의 주색으로는 뒤로 미룬다."""
    h, l, s = _hls(c)
    return (h < 0.04 or h > 0.96) and s > 0.75


def _master_colors(prs, cols):
    """슬라이드 바탕(마스터 · 배치)에 정해 둔 제목 색과 도형 색"""
    out = []
    names = dict(tx1="dk1", tx2="dk2", bg1="lt1", bg2="lt2")
    try:
        from lxml import etree
        parts = [prs.slide_masters[0]] + list(prs.slide_layouts)
        for part in parts:
            el = part._element
            for st in el.iter(qn("p:titleStyle")):
                for fill in st.iter(A + "solidFill"):
                    for v in fill:
                        c = v.get("val", "")
                        c = c.upper() if v.tag == A + "srgbClr" else cols.get(names.get(c, c), "")
                        if c:
                            out.append(c)
            for s in _walk(part.shapes):
                try:
                    c = _rgb(s.fill) if s.shape_type != 13 else ""
                    if c and s.width * s.height > 0:
                        out.append(c)
                    if s.has_text_frame and "title" in (s.name or "").lower() + str(getattr(s, "placeholder_format", None) and s.placeholder_format.type).lower():
                        for para in s.text_frame.paragraphs:
                            for r in list(para.runs):
                                c = str(r.font.color.rgb) if r.font.color is not None and r.font.color.type is not None else ""
                                if c:
                                    out.append(c)
                except Exception:
                    continue
    except Exception:
        pass
    return [c for c in out if re.fullmatch(r"[0-9A-F]{6}", c)]


def _rgb(fmt):
    try:
        if fmt.type is not None and fmt.fore_color is not None and fmt.fore_color.type is not None:
            return str(fmt.fore_color.rgb)
    except Exception:
        pass
    return ""


def _walk(shapes):
    for sh in shapes:
        if sh.shape_type == 6:                   # 묶음
            yield from _walk(sh.shapes)
        else:
            yield sh


def _picture(slide, sw, sh_, least):
    """그 쪽에서 가장 큰 그림 (쪽 넓이의 least 이상) → (그림 바이트, 차지하는 넓이 비율) 또는 None"""
    best = None
    groups = [slide.shapes]
    try:
        groups.append(slide.slide_layout.shapes)
    except Exception:
        pass
    for shapes in groups:
        for s in _walk(shapes):
            try:
                if s.shape_type != 13 or s.image.ext.lower() not in RASTER:
                    continue
                area = (s.width * s.height) / (sw * sh_)
                if area >= least and (best is None or area > best[1]):
                    best = (s.image.blob, area)
            except Exception:
                continue
    return best


def read(path):
    """PPT 파일을 읽어 서식 정보를 돌려준다.
    → dict(theme=서식 값, font, title_font, cover=그림 바이트 또는 None, closing=…, found=[찾아낸 것 설명])"""
    from pptx import Presentation
    from pptx.util import Pt
    prs = Presentation(path)
    sw, sh_ = prs.slide_width, prs.slide_height
    cols, body_font, head_font = _scheme(prs)
    slides = list(prs.slides)
    fills, title_cols, text_cols, fonts = Counter(), Counter(), Counter(), Counter()
    top_band = side_band = 0
    for i, sl in enumerate(slides):
        biggest = (0, "")
        for s in _walk(sl.shapes):
            try:
                if s.shape_type == 13:
                    continue
                c = _rgb(s.fill) if hasattr(s, "fill") else ""
                wide = s.width / sw; tall = s.height / sh_
                if c and wide * tall >= 0.01:
                    fills[c] += wide * tall
                    if 0 < i < len(slides) - 1 and colored(c):
                        if wide >= 0.8 and tall <= 0.3 and s.top / sh_ <= 0.12:
                            top_band += 1
                        if tall >= 0.8 and wide <= 0.4 and s.left / sw <= 0.05:
                            side_band += 1
                if not s.has_text_frame:
                    continue
                for para in s.text_frame.paragraphs:
                    for r in para.runs:
                        n = len(r.text.strip())
                        if not n:
                            continue
                        c = ""
                        try:
                            if r.font.color is not None and r.font.color.type is not None:
                                c = str(r.font.color.rgb)
                        except Exception:
                            c = ""
                        size = r.font.size.pt if r.font.size else 0
                        if c:
                            text_cols[c] += n
                            if size > biggest[0]:
                                biggest = (size, c)
                        rpr = r._r.find(A + "rPr")
                        if rpr is not None:
                            for k in ("ea", "latin"):
                                f = rpr.find(A + k)
                                if f is not None and f.get("typeface") and not f.get("typeface").startswith("+"):
                                    fonts[f.get("typeface")] += n; break
            except Exception:
                continue
        if biggest[1]:
            title_cols[biggest[1]] += 1
    # ── 바탕색
    bg = ""
    try:
        for part in ([slides[len(slides) // 2]] if slides else []) + [prs.slide_masters[0]]:
            c = _rgb(part.background.fill)
            if c:
                bg = c; break
    except Exception:
        pass
    bg = bg or cols.get("lt1", "FFFFFF")
    dark = _hls(bg)[1] < 0.35
    # ── 주색 · 강조색
    cand = [c for c in _master_colors(prs, cols) if colored(c)] + [c for c, _ in title_cols.most_common() if colored(c)] + [c for c, _ in fills.most_common() if colored(c)] \
        + [c for c, _ in text_cols.most_common() if colored(c)] + [cols[k] for k in ("accent1", "dk2", "accent2", "accent3") if k in cols and colored(cols[k])]
    cand = list(dict.fromkeys(cand))
    cand = [c for c in cand if not alarm(c)] + [c for c in cand if alarm(c)]
    primary = cand[0] if cand else "1F5F9E"
    accent = next((c for c in cand[1:] if far(c, primary)), "")
    if not accent:
        h, l, s = _hls(primary)
        r, g, b = colorsys.hls_to_rgb((h + 0.08) % 1, min(0.62, l + 0.2), max(0.45, s))
        accent = f"{round(r * 255):02X}{round(g * 255):02X}{round(b * 255):02X}"
    found = [f"주색 #{primary}", f"강조색 #{accent}"]
    # ── 그림
    cover = _picture(slides[0], sw, sh_, 0.2) if slides else None
    closing = _picture(slides[-1], sw, sh_, 0.15) if len(slides) > 1 else None
    if cover and closing and cover[0] == closing[0] and cover[1] > 0.9:
        closing = None
    if cover:
        found.append("표지 그림")
    if closing:
        found.append("맺음 그림")
    # ── 구도
    body_n = max(1, len(slides) - 2)
    if cover and not dark:
        layout = "photo"
    elif dark:
        layout = "dark"
    elif top_band >= body_n * 0.5:
        layout = "band"
    elif side_band >= body_n * 0.5:
        layout = "side"
    else:
        layout = "panel"
    if dark:
        ink = "E8EAF0"; light = primary if _hls(primary)[1] > 0.6 else _mix(primary, "FFFFFF", 0.7)
        theme = dict(layout=layout, bg=bg, surface=_mix(bg, "FFFFFF", 0.1), primary=light, accent=accent, title="FFFFFF", text=ink, muted=_mix(ink, bg, 0.4), on_primary=bg)
    else:
        darks = [c for c, _ in text_cols.most_common() if _hls(c)[1] < 0.3 and not colored(c)]
        ink = darks[0] if darks else "222222"
        if _hls(ink)[1] < 0.06:
            ink = "222222"
        on_p = "FFFFFF" if _hls(primary)[1] < 0.6 else "1A1A1A"
        surface = "F2F2F2" if layout == "photo" else _mix(primary, bg, 0.9)
        theme = dict(layout=layout, bg=bg, surface=surface, primary=primary, accent=accent, title=on_p if layout in ("band", "side") else primary,
                     text=ink, muted=_mix(ink, bg, 0.45), on_primary=on_p)
    theme["marker"] = "square"
    heavy = re.compile(r"extra\s*bold|black|heavy|bold", re.I)
    plainf = [f for f, _ in fonts.most_common() if not heavy.search(f)]
    font = plainf[0] if plainf else (body_font or (fonts.most_common(1)[0][0] if fonts else ""))
    if fonts and heavy.search(fonts.most_common(1)[0][0]):
        head_font = fonts.most_common(1)[0][0]
    if font:
        found.append(f"글꼴 {font}")
    return dict(theme=theme, font=font or "", title_font=head_font if head_font and head_font != font else "", cover=cover[0] if cover else None,
                closing=closing[0] if closing else None, found=found, wide=sw / sh_ > 1.5)


def safe(name):
    return re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", name).strip()[:24] or "따온 서식"


def save(info, name, folder):
    """읽은 서식을 '내 서식' 폴더에 넣는다. → 서식 폴더"""
    from PIL import Image
    name = safe(name); d = os.path.join(folder, name); k = 2
    while os.path.exists(d):
        d = os.path.join(folder, f"{name} {k}"); k += 1
    os.makedirs(d)
    for which, blob in (("표지", info.get("cover")), ("맺음", info.get("closing"))):
        if blob:
            try:
                im = Image.open(io.BytesIO(blob)).convert("RGB"); im.thumbnail((1920, 1920)); im.save(os.path.join(d, which + ".jpg"), quality=86)
            except Exception:
                pass
    v = dict(info["theme"], name=os.path.basename(d), font=info.get("font", ""), title_font=info.get("title_font", ""))
    json.dump(v, open(os.path.join(d, "서식.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return d
