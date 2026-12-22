# -*- coding: utf-8 -*-
"""이미 만들어진 PPT를 원래 모양 그대로 둔 채 한꺼번에 손질한다. (인터넷을 쓰지 않음)

배치와 도형은 건드리지 않고, 글꼴·글자 크기·줄 간격·정렬을 제목 / 소제목 / 본문으로 나눠 맞추고,
낱말 바꾸기·자주 틀리는 표기 고치기·날짜 형식 맞추기·바닥글·쪽 번호·로고 넣기를 한다.
원본은 절대 덮어쓰지 않고 새 파일로 저장한다.
"""
import os
import re
from collections import Counter

import spell

DEFAULT = dict(
    font=dict(title="", sub="", body=""),          # 비우면 그대로 둠
    size=dict(title=0, sub=0, body=0),             # 0이면 그대로 둠 (pt)
    spacing=dict(title=0, sub=0, body=0),          # 0이면 그대로 둠 (배)
    align=dict(title="", body=""),                 # "" 그대로 · "l" 왼쪽 · "c" 가운데
    replace=[],                                    # [(찾을 말, 바꿀 말)]
    spell=False, dates=False, page_no=False, footer="", logo="",
)
DATE = re.compile(r"(?<!\d)(20\d{2})\s*[-./]\s*(\d{1,2})\s*[-./]\s*(\d{1,2})\.?(?!\d)")


def _title_shape(slide, height):
    """슬라이드의 제목 칸을 찾는다. 제목 틀이 없으면 맨 위쪽의 짧고 큰 글상자를 제목으로 본다."""
    t = slide.shapes.title
    if t is not None and t.has_text_frame and t.text_frame.text.strip():
        return t
    best = None
    for sh in slide.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip() and sh.top is not None and sh.top < height * 0.25 \
                and len(sh.text_frame.text.strip()) <= 60:
            size = max([r.font.size or 0 for p in sh.text_frame.paragraphs for r in p.runs] or [0])
            if best is None or (size, -sh.top) > best[0]:
                best = ((size, -sh.top), sh)
    return best[1] if best else None


def _role(shape, para, title):
    from pptx.enum.shapes import PP_PLACEHOLDER as PH
    if title is not None and shape._element is title._element:
        return "title"
    if shape.is_placeholder and shape.placeholder_format.type == PH.SUBTITLE:
        return "sub"
    txt = "".join(r.text for r in para.runs).strip()
    runs = [r for r in para.runs if r.text.strip()]
    if txt and len(txt) <= 30 and runs and all(r.font.bold for r in runs) and len(shape.text_frame.paragraphs) > 1:
        return "sub"
    return "body"


def _walk(shapes):
    for sh in shapes:
        if sh.shape_type == 6:
            yield from _walk(sh.shapes)
        else:
            yield sh


def _paras(slide, height):
    """→ (칸, 문단, 역할, 표 안인가)"""
    title = _title_shape(slide, height)
    for sh in _walk(slide.shapes):
        if getattr(sh, "has_table", False) and sh.has_table:
            for row in sh.table.rows:
                for cell in row.cells:
                    for p in cell.text_frame.paragraphs:
                        yield sh, p, "body", True
        elif sh.has_text_frame:
            for p in sh.text_frame.paragraphs:
                yield sh, p, _role(sh, p, title), False


def _set_font(run, name):
    from pptx.oxml.ns import qn
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    ea = rPr.find(qn("a:ea"))
    if ea is None:
        ea = rPr.makeelement(qn("a:ea"), {}); rPr.append(ea)
    ea.set("typeface", name)


def _fonts(run):
    from pptx.oxml.ns import qn
    rPr = run._r.rPr
    ea = rPr.find(qn("a:ea")) if rPr is not None else None
    return (ea.get("typeface") if ea is not None else None) or run.font.name


def analyze(path):
    """손대지 않고 점검만 한다. → dict(slides, fonts, issues=[(장, 알림)], spelling=[(장, 틀린 꼴, 고칠 꼴, 설명, 확실한가)])"""
    from pptx import Presentation
    prs = Presentation(path)
    fonts = Counter(); issues = []; spelling = []
    for n, slide in enumerate(prs.slides, 1):
        if _title_shape(slide, prs.slide_height) is None:
            issues.append((n, "제목이 없습니다"))
        seen = set(); small = False
        for sh, p, role, in_table in _paras(slide, prs.slide_height):
            txt = "".join(r.text for r in p.runs)
            for r in p.runs:
                if r.text.strip():
                    f = _fonts(r)
                    if f:
                        fonts[f] += len(r.text); seen.add(f)
                    if r.font.size is not None and r.font.size.pt < 12:
                        small = True
            for bad, good, why, sure in spell.find(txt):
                spelling.append((n, bad, good, why, sure))
        if len(seen) >= 3:
            issues.append((n, f"글꼴이 {len(seen)}가지 섞여 있습니다 ({', '.join(sorted(seen))})"))
        if small:
            issues.append((n, "12pt보다 작은 글자가 있습니다"))
        for sh in _walk(slide.shapes):
            if sh.has_text_frame and sh.height and sh.width and not (getattr(sh, "has_table", False) and sh.has_table):
                est = 0.0
                for p in sh.text_frame.paragraphs:
                    size = max([r.font.size.pt for r in p.runs if r.font.size is not None] or [0])
                    if size:
                        chars = sum(0.95 if ord(c) > 0x2E80 else 0.55 for c in "".join(r.text for r in p.runs))
                        lines = max(1, -(-chars * size // max(1.0, sh.width / 12700 - 14)))
                        est += lines * size * 1.2
                if est and est > sh.height / 12700 * 1.25:
                    issues.append((n, "글이 칸을 넘칠 수 있습니다")); break
    return dict(slides=len(prs.slides._sldIdLst), fonts=fonts.most_common(), issues=issues, spelling=spelling)


def retouch(path, out, opt):
    """손질해서 새 파일로 저장한다. → dict(slides, changed={항목: 고친 곳 수})"""
    from pptx import Presentation
    from pptx.util import Pt, Inches
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from pptx.enum.shapes import PP_PLACEHOLDER as PH
    if os.path.abspath(path) == os.path.abspath(out):
        raise ValueError("원본 파일은 덮어쓸 수 없습니다. 다른 이름으로 저장해 주세요.")
    o = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULT.items()}
    for k, v in (opt or {}).items():
        if isinstance(o.get(k), dict):
            o[k].update(v)
        else:
            o[k] = v
    prs = Presentation(path)
    done = Counter()
    AL = dict(l=PP_ALIGN.LEFT, c=PP_ALIGN.CENTER)
    for n, slide in enumerate(prs.slides, 1):
        for sh, p, role, in_table in _paras(slide, prs.slide_height):
            if not "".join(r.text for r in p.runs).strip():
                continue
            if o["spacing"][role]:
                p.line_spacing = float(o["spacing"][role]); done["줄 간격"] += 1
            al = o["align"].get("title" if role == "title" else "body", "")
            if al and not in_table and role != "sub":
                p.alignment = AL[al]; done["정렬"] += 1
            for r in p.runs:
                txt = r.text
                for a, b in o["replace"]:
                    if a and a in txt:
                        done["낱말 바꾸기"] += txt.count(a); txt = txt.replace(a, b)
                if o["spell"]:
                    fixed = spell.fix(txt)
                    if fixed != txt:
                        done["표기 고치기"] += 1; txt = fixed
                if o["dates"]:
                    fixed = DATE.sub(lambda m: f"{m.group(1)}. {int(m.group(2))}. {int(m.group(3))}.", txt)
                    if fixed != txt:
                        done["날짜 형식"] += 1; txt = fixed
                if txt != r.text:
                    r.text = txt
                if not r.text.strip():
                    continue
                if o["font"][role]:
                    _set_font(r, o["font"][role]); done["글꼴"] += 1
                if o["size"][role]:          # 본문은 단계가 깊을수록 2pt씩 작게
                    r.font.size = Pt(max(10, o["size"][role] - (2 * (p.level or 0) if role == "body" and not in_table else 0)))
                    done["글자 크기"] += 1
        W_, H_ = prs.slide_width, prs.slide_height
        gray = RGBColor(0x6B, 0x72, 0x80)
        def note(x, y, w, txt, align):
            tb = slide.shapes.add_textbox(x, y, w, Inches(0.3))
            tf = tb.text_frame; tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            pp = tf.paragraphs[0]; pp.alignment = align
            r = pp.add_run(); r.text = txt; r.font.size = Pt(10); r.font.color.rgb = gray
            if o["font"]["body"]:
                _set_font(r, o["font"]["body"])
        if o["footer"]:
            note(Inches(0.5), H_ - Inches(0.42), int(W_ * 0.6), o["footer"], PP_ALIGN.LEFT); done["바닥글"] += 1
        has_no = any(sh.is_placeholder and sh.placeholder_format.type == PH.SLIDE_NUMBER for sh in slide.shapes)
        if o["page_no"] and not has_no:
            note(W_ - Inches(1.5), H_ - Inches(0.42), Inches(1.0), str(n), PP_ALIGN.RIGHT); done["쪽 번호"] += 1
        if o["logo"] and os.path.exists(o["logo"]):
            try:
                pic = slide.shapes.add_picture(o["logo"], 0, Inches(0.25), height=Inches(0.42))
                pic.left = W_ - pic.width - Inches(0.4); done["로고"] += 1
            except Exception:
                pass
    prs.save(out)
    return dict(slides=len(prs.slides._sldIdLst), changed=dict(done))
