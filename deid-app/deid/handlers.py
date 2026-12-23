"""파일 형식별로 글을 꺼내고, 바꾸고, 가린다.

속도를 위해
- 쪽·파일 단위 작업은 engine.py 가 여러 CPU 코어에 나눠 돌린다(여기 함수들은 그대로 다른 프로세스에서 불린다).
- 글자 PDF 쪽은 그림·도형이 있을 때만 도장·바코드를 찾고, 낮은 해상도로 본다.
- 무거운 원본(열린 PDF, 그림, 압축 안의 파일)은 들고 다니지 않고 필요할 때 다시 연다.
"""
from __future__ import annotations

import io
import os
import re
import shutil
import sys
import tempfile
import zipfile
from dataclasses import dataclass

import pymupdf
from lxml import etree
from PIL import Image, ImageDraw, ImageFont

from . import ocr, visual
from .detect import classify_page, compact, count_in, find_spans, replace_text

TEXT_EXT = {".txt", ".csv", ".tsv", ".log", ".md"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
ZIP_EXT = {".docx", ".xlsx", ".pptx", ".hwpx"}
LEGACY = {".hwp": ".hwpx", ".doc": ".docx", ".xls": ".xlsx", ".ppt": ".pptx"}
PDF_EXT = {".pdf"}
SUPPORTED = TEXT_EXT | IMAGE_EXT | ZIP_EXT | PDF_EXT | set(LEGACY)

OCR_DPI = 200  # 스캔 쪽 글자 인식 해상도
FAST_OCR_DPI = 150  # 빠른 모드
FAST_MAX_PX = 1800  # 빠른 모드에서 그림 파일 글자 인식 최대 크기
VIS_DPI = 100  # 글자 PDF 쪽 도장·바코드 찾기 해상도
KFONT = pymupdf.Font("korea")
_REDACT_LINE_NONE = getattr(pymupdf, "PDF_REDACT_LINE_ART_NONE", 0)

_TMP = None


def session_tmp() -> str:
    global _TMP
    if _TMP is None or not os.path.isdir(_TMP):
        _TMP = tempfile.mkdtemp(prefix="deid_")
    return _TMP


def tmp_dir(opts) -> str:
    d = opts.get("tmp") if opts else None
    if d:
        os.makedirs(d, exist_ok=True)
        return d
    return session_tmp()


def cleanup_tmp():
    global _TMP
    if _TMP:
        shutil.rmtree(_TMP, ignore_errors=True)
    _TMP = None


# ── 마크·글꼴 ────────────────────────────────────────
_font_cache: dict[int, ImageFont.FreeTypeFont] = {}
_mark_cache: dict[str, tuple] = {}


def pil_font(size: int):
    size = max(int(size), 6)
    if size not in _font_cache:
        f = None
        for p in (r"C:\Windows\Fonts\malgun.ttf", r"C:\Windows\Fonts\gulim.ttc"):
            if os.path.exists(p):
                try:
                    f = ImageFont.truetype(p, size)
                    break
                except Exception:  # noqa: BLE001
                    pass
        if f is None:
            f = ImageFont.truetype(io.BytesIO(KFONT.buffer), size)
        _font_cache[size] = f
    return _font_cache[size]


def load_mark(path: str | None):
    """(PIL RGBA 그림, PNG 바이트) 또는 None"""
    if not path or not os.path.exists(path):
        return None
    key = f"{path}|{os.path.getmtime(path)}"
    if key not in _mark_cache:
        im = Image.open(path).convert("RGBA")
        bbox = im.getchannel("A").getbbox()
        if bbox:
            im = im.crop(bbox)
        buf = io.BytesIO()
        im.save(buf, "PNG")
        _mark_cache.clear()
        _mark_cache[key] = (im, buf.getvalue())
    return _mark_cache[key]


def _fit(mw, mh, bw, bh, ratio=0.86):
    s = min(bw * ratio / mw, bh * ratio / mh)
    return max(int(mw * s), 1), max(int(mh * s), 1)


@dataclass
class Hit:
    rect: tuple  # 원래 단위(PDF는 pt, 그림은 px)
    rep: str
    method: str
    max_x: float | None = None  # 바뀐 글자를 이어 쓸 수 있는 오른쪽 끝(다음 낱말 앞)


@dataclass
class VBox:
    kind: str  # stamp / signature / barcode / manual
    rect: tuple
    enabled: bool = True


def draw_on_image(img: Image.Image, hits: list[Hit], boxes: list[VBox], scale: float = 1.0,
                  mask_color=(0, 0, 0), mark_path: str | None = None) -> Image.Image:
    """scale: 원래 단위 → 이 그림 픽셀"""
    out = img.convert("RGB").copy()
    d = ImageDraw.Draw(out)
    mark = load_mark(mark_path)

    def stamp(x0, y0, x1, y1, ratio=0.86):
        if not mark:
            return
        mi = mark[0]
        w, h = _fit(mi.width, mi.height, x1 - x0, y1 - y0, ratio)
        if w < 3 or h < 3:
            return
        m = mi.resize((w, h), Image.LANCZOS)
        out.paste(m, (int(x0 + (x1 - x0 - w) / 2), int(y0 + (y1 - y0 - h) / 2)), m)

    for b in boxes:
        if b.enabled:
            x0, y0, x1, y1 = [v * scale for v in b.rect]
            d.rectangle([x0, y0, x1, y1], fill=mask_color)
            stamp(x0, y0, x1, y1)
    for h in hits:
        x0, y0, x1, y1 = [v * scale for v in h.rect]
        if h.method == "전체 가림":
            d.rectangle([x0, y0, x1, y1], fill=mask_color)
            stamp(x0, y0, x1, y1)
            continue
        d.rectangle([x0, y0, x1, y1], fill=(255, 255, 255))
        hh = max(y1 - y0, 6)
        tx = x0
        if mark:
            sw = min(hh * 0.85, (x1 - x0) * 0.4)
            d.rectangle([x0, y0, x0 + sw, y1], fill=mask_color)
            stamp(x0, y0, x0 + sw, y1, 0.9)
            tx = x0 + sw + hh * 0.06
        size = hh * 0.82
        f = pil_font(size)
        tw = d.textlength(h.rep, font=f)
        right = max(x1, h.max_x * scale) if h.max_x else x1  # 다음 낱말 앞까지는 써도 된다
        room = (right - tx) * 1.02
        if tw > room > 0:
            size = max(size * room / tw, 6)
        if tw > (x1 - tx) and right > x1:  # 넓혀 쓴 만큼 흰 바탕도 넓힌다
            d.rectangle([x1, y0, min(right, tx + d.textlength(h.rep, font=pil_font(size)) + 2), y1], fill=(255, 255, 255))
            f = pil_font(size)
            f = pil_font(size)
        d.text((tx, y0 + (hh - size) / 2 - size * 0.1), h.rep, fill=(20, 20, 20), font=f)
    return out


# ── 보이는 쪽(그림·PDF 쪽) ─────────────────────────────
class VPage:
    def __init__(self, label: str, src: tuple, native_size, lines=None, text_page=False, text=""):
        self.label = label
        self.src = src  # ("pdf", 쪽) / ("img", 장) / ("media", 이름)
        self.native_size = native_size
        self.lines = lines or []  # [(낱말, rect)] 줄 목록, 원래 단위 (스캔 쪽만)
        self.text_page = text_page
        self.text = text  # 글자 PDF 쪽의 글 (찾을 값 거르기용)
        self.boxes: list[VBox] = []
        self.owner = None
        self.skipped = False  # 인식하지 않은 쪽
        self.page_text = text  # 이 쪽에서 읽은 글
        self.kind = "의무기록"  # 쪽 종류: 의무기록 / 법원·기관 서류 / 기타
        self.target = True  # 가릴 쪽인지

    def render(self, zoom: float) -> Image.Image:
        return self.owner.render_src(self.src, zoom)

    def hits(self, mapping: dict) -> list[Hit]:
        out = []
        if self.skipped or not self.target:
            return out
        if self.text_page:
            ctext = compact(self.text)
            keys = [k for k in mapping if k and (k in self.text or compact(k) in ctext)]
            seen = []
            for k in sorted(keys, key=len, reverse=True):
                for r in self.owner.search(self.src[1], k):
                    key = tuple(round(v, 1) for v in r)
                    if any(_overlap(key, s) for s in seen):
                        continue
                    seen.append(key)
                    rep, _, m = mapping[k]
                    out.append(Hit(key, rep, m))
        if self.lines:
            cmap = {}
            for k, v in mapping.items():
                cmap.setdefault(compact(k), v)
            for tgt, rect in visual.locate_in_lines(self.lines, list(cmap)):
                rep, _, m = cmap[tgt]
                out.append(Hit(rect, rep, m))
        self._room(out)
        return out

    def _room(self, hits):
        """바뀐 글자가 길면 같은 줄 다음 낱말 앞까지 이어 쓰게 한다."""
        if not any(h.method not in ("전체 가림",) for h in hits):
            return
        words = []
        if self.lines:
            words = [r for ln in self.lines for _, r in ln]
        elif self.text_page and self.src[0] == "pdf":
            try:
                words = [w[:4] for w in self.owner.doc[self.src[1]].get_text("words")]
            except Exception:  # noqa: BLE001
                words = []
        width = self.native_size[0]
        for h in hits:
            x0, y0, x1, y1 = h.rect
            cy, hh = (y0 + y1) / 2, max(y1 - y0, 1)
            nxt = width - 8
            for wx0, wy0, wx1, wy1 in words:
                if abs((wy0 + wy1) / 2 - cy) >= hh * 0.5:
                    continue
                if wx0 >= x1 - 0.5 and wx0 < nxt:
                    nxt = wx0
                elif wx0 < x1 - 0.5 and wx1 > x1 + 0.5:  # 같은 낱말이 뒤로 이어지면(예: 김순자(처)) 넓힐 수 없음
                    nxt = min(nxt, x1 + hh * 0.25)
            for o in hits:  # 다른 바뀐 자리도 장애물
                ox0, oy0, ox1, oy1 = o.rect
                if o is not h and ox0 >= x1 - 0.5 and abs((oy0 + oy1) / 2 - cy) < hh * 0.5 and ox0 < nxt:
                    nxt = ox0
            h.max_x = max(x1, nxt - hh * 0.25)


def set_kind(vp, kind, records_only=True):
    vp.kind = kind or "의무기록"
    vp.target = (vp.kind != "법원·기관 서류") or not records_only


def _overlap(a, b):
    return a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5


def detect_visual(img: Image.Image | None, scale: float, lines, opts) -> list[VBox]:
    """img 픽셀 → 원래 단위로 바꾸어 돌려준다. img 가 없으면 서명 자리만 찾는다."""
    boxes = []
    if not opts.get("visual", True):
        return boxes
    if img is not None:
        for r in visual.find_stamps(img):
            boxes.append(VBox("stamp", tuple(v / scale for v in r)))
        for r in visual.find_codes(img):
            boxes.append(VBox("barcode", tuple(v / scale for v in r)))
    for r in visual.find_signatures(lines):
        boxes.append(VBox("signature", r))
    return boxes


# ── 문서 공통 ────────────────────────────────────────
class Document:
    kind = ""
    _heavy: tuple = ()  # 다른 프로세스로 넘길 때 빼는 무거운 속성

    def __init__(self, path: str):
        self.path = path
        self.name = os.path.basename(path)
        self.ext = os.path.splitext(path)[1].lower()
        self.text = ""
        self.vpages: list[VPage] = []
        self.notes: list[str] = []
        self.ocr_used = False

    def __getstate__(self):
        st = self.__dict__.copy()
        for k in self._heavy:
            st.pop(k, None)
        return st

    def __setstate__(self, st):
        self.__dict__.update(st)
        for vp in self.vpages:
            vp.owner = self

    def adopt(self):
        for vp in self.vpages:
            vp.owner = self

    def load(self, opts, progress=None):
        raise NotImplementedError

    def save(self, mapping, out_path, opts):
        raise NotImplementedError

    def preview_text(self) -> str:
        return self.text

    def render_src(self, src, zoom):
        raise NotImplementedError

    def rebuild_text(self):
        self.text = "\n".join(vp.page_text for vp in self.vpages if not vp.skipped)

    @property
    def skipped_count(self):
        return sum(1 for vp in self.vpages if vp.skipped)

    def release(self):
        for k in self._heavy:
            self.__dict__.pop(k, None)

    @property
    def page_units(self) -> int:
        return 1


def _say(progress, msg):
    if progress:
        progress(msg)


# ── 글 파일 ───────────────────────────────────────────
class TextDocument(Document):
    kind = "글 파일"

    def load(self, opts, progress=None):
        raw = open(self.path, "rb").read()
        encs = ("utf-8-sig",) if raw.startswith(b"\xef\xbb\xbf") else ("utf-8", "cp949", "euc-kr", "utf-16")
        for enc in encs:
            try:
                self.text = raw.decode(enc)
                self.enc = enc
                break
            except UnicodeDecodeError:
                continue
        else:
            self.text = raw.decode("cp949", errors="replace")
            self.enc = "cp949"

    def save(self, mapping, out_path, opts):
        new, n = replace_text(self.text, mapping)
        with open(out_path, "w", encoding=self.enc, newline="") as f:
            f.write(new)
        return n


# ── 그림 파일 ─────────────────────────────────────────
def _resize(im, z):
    return im if z == 1 else im.resize((max(int(im.width * z), 1), max(int(im.height * z), 1)), Image.BILINEAR)


def image_frame_count(path) -> int:
    with Image.open(path) as im:
        return getattr(im, "n_frames", 1)


def _read_frame(path, i) -> Image.Image:
    with Image.open(path) as im:
        im.seek(i)
        return im.convert("RGB")


def analyze_image_frames(path, idxs, opts):
    """(다른 프로세스에서도 불림) 그림 장마다 글자 인식·자동 상자"""
    res = []
    for i in idxs:
        fr = _read_frame(path, i)
        lines = []
        if not opts.get("no_ocr"):
            src, k = fr, 1.0
            if opts.get("fast") and max(fr.size) > FAST_MAX_PX:
                k = FAST_MAX_PX / max(fr.size)
                src = _resize(fr, k)
            lines = ocr.recognize(src)
            if k != 1.0:
                lines = [[(w, tuple(v / k for v in r)) for w, r in ln] for ln in lines]
        boxes = detect_visual(_resize(fr, 0.5) if max(fr.size) > 2400 else fr,
                              0.5 if max(fr.size) > 2400 else 1.0, lines, opts)
        txt = "\n".join(" ".join(w for w, _ in ln) for ln in lines)
        res.append({"i": i, "size": fr.size, "lines": lines, "boxes": boxes, "text": txt, "kind": classify_page(txt)})
    return res


class ImageDocument(Document):
    kind = "그림"
    _heavy = ("_frames",)

    def frame(self, i):
        fr = self.__dict__.setdefault("_frames", {})
        if i not in fr:
            if len(fr) > 4:
                fr.clear()
            fr[i] = _read_frame(self.path, i)
        return fr[i]

    @property
    def page_units(self):
        return image_frame_count(self.path)

    def load(self, opts, progress=None, results=None):
        if results is None:
            results = analyze_image_frames(self.path, range(image_frame_count(self.path)), opts)
        self.assemble(results)

    def assemble(self, results, total=None):
        got = {r["i"]: r for r in results}
        n = total if total is not None else (max(got) + 1 if got else 0)
        for i in range(n):
            r = got.get(i)
            if r is None:  # 인식하지 않은 장
                vp = VPage(f"{i + 1}쪽 (인식 안 함)", ("img", i), self.frame(i).size)
                vp.skipped = True
            else:
                vp = VPage(f"{i + 1}쪽", ("img", i), r["size"], r["lines"], text=r["text"])
                vp.boxes = r["boxes"]
                set_kind(vp, r.get("kind"))
                self.ocr_used = self.ocr_used or bool(r["lines"])
            vp.owner = self
            self.vpages.append(vp)
        self.rebuild_text()
        if not ocr.available():
            self.notes.append("글자 인식을 쓸 수 없어 미리보기에서 직접 가려야 합니다.")

    def render_src(self, src, zoom):
        return _resize(self.frame(src[1]), zoom)

    def recognize(self, idx, opts):
        r = analyze_image_frames(self.path, [idx], opts)[0]
        vp = self.vpages[idx]
        vp.label, vp.lines, vp.boxes, vp.skipped = f"{idx + 1}쪽", r["lines"], r["boxes"], False
        vp.page_text = vp.text = r["text"]
        set_kind(vp, r.get("kind"), opts.get("records_only", True))
        self.rebuild_text()
        return r["text"]

    def save(self, mapping, out_path, opts):
        color = tuple(opts.get("mask_color", (0, 0, 0)))
        outs, n = [], 0
        for vp in self.vpages:
            if vp.skipped and getattr(self, "only_selected", False):
                continue
            if not vp.target:  # 가리지 않는 쪽은 그대로
                outs.append(self.frame(vp.src[1]).copy())
                continue
            hits = vp.hits(mapping)
            n += len(hits)
            outs.append(draw_on_image(self.frame(vp.src[1]), hits, vp.boxes, 1.0, color, opts.get("mark")))
        ext = self.ext
        if ext in (".jpg", ".jpeg"):
            outs[0].save(out_path, "JPEG", quality=95)
        elif ext in (".tif", ".tiff"):
            outs[0].save(out_path, "TIFF", save_all=len(outs) > 1, append_images=outs[1:], compression="tiff_lzw")
        elif ext == ".bmp":
            outs[0].save(out_path, "BMP")
        else:
            outs[0].save(out_path, "PNG")
        return n


# ── PDF ───────────────────────────────────────────────
def pdf_page_count(path) -> int:
    with pymupdf.open(path) as d:
        if d.needs_pass:
            raise ValueError("비밀번호가 걸린 PDF입니다. 비밀번호를 푼 뒤 다시 올려 주세요.")
        return len(d)


def _pix_to_pil(pix):
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def _pdf_word_lines(page):
    lines: dict = {}
    for x0, y0, x1, y1, w, b, ln, _ in page.get_text("words"):
        lines.setdefault((b, ln), []).append((w, (x0, y0, x1, y1)))
    return list(lines.values())


def analyze_pdf_pages(path, pnos, opts):
    """(다른 프로세스에서도 불림) 쪽마다 글·스캔 여부·글자 인식·자동 상자"""
    res = []
    with pymupdf.open(path) as doc:
        for pno in pnos:
            page = doc[pno]
            t = page.get_text()
            has_img = bool(page.get_images())
            is_scan = opts.get("force_ocr") or (len(t.strip()) < 25 and has_img)
            lines = []
            if is_scan:
                z = (FAST_OCR_DPI if opts.get("fast") else OCR_DPI) / 72
                img = _pix_to_pil(page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False))
                px = ocr.recognize(img) if not opts.get("no_ocr") else []
                lines = [[(w, tuple(v / z for v in r)) for w, r in ln] for ln in px]
                t = "\n".join(" ".join(w for w, _ in ln) for ln in lines)
                boxes = detect_visual(img, z, lines, opts)
            else:
                word_lines = _pdf_word_lines(page)
                img, z = None, VIS_DPI / 72
                if opts.get("visual", True):
                    busy = has_img
                    if not busy:
                        try:
                            busy = len(page.get_cdrawings()) > 25
                        except Exception:  # noqa: BLE001
                            busy = True
                    if busy:
                        img = _pix_to_pil(page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False))
                boxes = detect_visual(img, z, word_lines, opts)
            res.append({"pno": pno, "text": t, "scan": is_scan, "lines": lines, "boxes": boxes,
                        "size": (page.rect.width, page.rect.height), "kind": classify_page(t)})
    return res


def apply_pdf_page(page, vp, mapping, opts, mark_xref: list):
    """쪽 하나에 가림을 적용한다. 바꾼 곳 수를 돌려준다."""
    if not vp.target:  # 법원·기관 서류 등 가리지 않는 쪽
        return 0
    color = tuple(c / 255 for c in opts.get("mask_color", (0, 0, 0)))
    mark = load_mark(opts.get("mark"))
    for a in list(page.annots() or []):
        page.delete_annot(a)
    hits = vp.hits(mapping)
    boxes = [b for b in vp.boxes if b.enabled]
    if not hits and not boxes:
        return 0
    for b in boxes:
        page.add_redact_annot(pymupdf.Rect(b.rect), fill=color)
    for h in hits:
        fill = color if h.method == "전체 가림" else (1, 1, 1)
        page.add_redact_annot(pymupdf.Rect(h.rect), fill=fill)
    has_img = bool(page.get_images())
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS if has_img else pymupdf.PDF_REDACT_IMAGE_NONE,
                          graphics=_REDACT_LINE_NONE)

    marks: list[pymupdf.Rect] = []  # 마크 자리
    squares: list[pymupdf.Rect] = []  # 글자 앞 작은 색 칸

    def put_mark(r: pymupdf.Rect, ratio=0.86):
        if not mark or r.width < 2 or r.height < 2:
            return
        mi = mark[0]
        w, h = _fit(mi.width, mi.height, r.width, r.height, ratio)
        rr = pymupdf.Rect(r.x0 + (r.width - w) / 2, r.y0 + (r.height - h) / 2, 0, 0)
        rr.x1, rr.y1 = rr.x0 + w, rr.y0 + h
        marks.append(rr)

    for b in boxes:
        put_mark(pymupdf.Rect(b.rect))
    texts = []
    for h in hits:
        if h.method == "전체 가림":
            put_mark(pymupdf.Rect(h.rect))
        else:
            texts.append(h)
    if texts:
        tw = pymupdf.TextWriter(page.rect, color=(0.08, 0.08, 0.08))
        for h in texts:
            r = pymupdf.Rect(h.rect)
            x = r.x0
            if mark:
                sw = min(r.height * 0.85, r.width * 0.4)
                sq = pymupdf.Rect(r.x0, r.y0, r.x0 + sw, r.y1)
                squares.append(sq)
                put_mark(sq, 0.9)
                x = sq.x1 + r.height * 0.06
            size = max(r.height * 0.8, 3)
            tl = KFONT.text_length(h.rep, size)
            right = max(r.x1, h.max_x) if h.max_x else r.x1  # 다음 낱말 앞까지는 써도 된다
            room = (right - x) * 1.02
            if tl > room > 0:
                size = max(size * room / tl, 3)
            tw.append((x, r.y1 - r.height * 0.22), h.rep, font=KFONT, fontsize=size)
        tw.write_text(page)
    if marks:
        _draw_marks(page, marks, squares, color, mark, mark_xref)
    return len(hits)


def _draw_marks(page, marks, squares, color, mark, mark_xref):
    """마크를 쪽마다 한 번에 그린다(하나씩 넣으면 매우 느림)."""
    doc = page.parent
    if page.rotation or len(marks) < 3:
        for sq in squares:
            page.draw_rect(sq, color=None, fill=color)
        for rr in marks:
            if mark_xref and mark_xref[0]:
                page.insert_image(rr, xref=mark_xref[0])
            else:
                mark_xref[:] = [page.insert_image(rr, stream=mark[1])]
        return
    # 그림을 쪽 자원에 한 번 올리고 이름을 알아낸다
    if mark_xref and mark_xref[0]:
        x = page.insert_image(marks[0], xref=mark_xref[0])
    else:
        x = page.insert_image(marks[0], stream=mark[1])
        mark_xref[:] = [x]
    name = next((i[7] for i in page.get_images(full=True) if i[0] == x), None)
    if not name:
        for rr in marks[1:]:
            page.insert_image(rr, xref=x)
        return
    inv = ~page.transformation_matrix
    ops = ["q"]
    if squares:
        ops.append("%.4f %.4f %.4f rg" % color)
        for sq in squares:
            r = sq * inv
            ops.append("%.3f %.3f %.3f %.3f re f" % (r.x0, r.y0, r.width, r.height))
    for rr in marks:
        r = rr * inv
        ops.append("q %.3f 0 0 %.3f %.3f %.3f cm /%s Do Q" % (r.width, r.height, r.x0, r.y0, name))
    ops.append("Q")
    sx = doc.get_new_xref()
    doc.update_object(sx, "<<>>")
    doc.update_stream(sx, "\n".join(ops).encode())
    kind, val = doc.xref_get_key(page.xref, "Contents")
    if kind == "array":
        arr = val.strip()[1:-1]
    elif kind == "xref":
        arr = val
    else:
        arr = ""
    doc.xref_set_key(page.xref, "Contents", f"[{arr} {sx} 0 R]")


def save_pdf_part(doc_state, mapping, pnos, out_path, opts):
    """(다른 프로세스에서 불림) 큰 PDF의 일부 쪽만 처리해 따로 저장"""
    d = doc_state
    src = pymupdf.open(d.path)
    n = 0
    xref = []
    for pno in pnos:
        n += apply_pdf_page(src[pno], d.vpages[pno], mapping, opts, xref)
    src.select(list(pnos))
    src.save(out_path, garbage=1, deflate=True)
    src.close()
    return n


class PdfDocument(Document):
    kind = "PDF"
    _heavy = ("_doc",)

    @property
    def doc(self):
        if "_doc" not in self.__dict__:
            self._doc = pymupdf.open(self.path)
        return self._doc

    @property
    def page_units(self):
        return pdf_page_count(self.path)

    def load(self, opts, progress=None, results=None):
        if results is None:
            results = analyze_pdf_pages(self.path, range(pdf_page_count(self.path)), opts)
        self.assemble(results)

    def assemble(self, results, total=None):
        got = {r["pno"]: r for r in results}
        n = total if total is not None else (max(got) + 1 if got else 0)
        scanned = 0
        for pno in range(n):
            r = got.get(pno)
            if r is None:  # 인식하지 않은 쪽
                pr = self.doc[pno].rect
                vp = VPage(f"{pno + 1}쪽 (인식 안 함)", ("pdf", pno), (pr.width, pr.height))
                vp.skipped = True
            else:
                vp = self._vp_from(r)
                scanned += bool(r["scan"])
                self.ocr_used = self.ocr_used or bool(r["lines"])
            vp.owner = self
            self.vpages.append(vp)
        self.rebuild_text()
        if scanned and not ocr.available():
            self.notes.append("스캔된 쪽이 있으나 글자 인식을 쓸 수 없어 미리보기에서 직접 가려야 합니다.")

    def _vp_from(self, r):
        vp = VPage(f"{r['pno'] + 1}쪽", ("pdf", r["pno"]), r["size"], r["lines"],
                   text_page=not r["scan"], text="" if r["scan"] else r["text"])
        vp.page_text = r["text"]
        vp.boxes = r["boxes"]
        set_kind(vp, r.get("kind"))
        return vp

    def recognize(self, pno, opts):
        r = analyze_pdf_pages(self.path, [pno], opts)[0]
        vp = self._vp_from(r)
        set_kind(vp, r.get("kind"), opts.get("records_only", True))
        vp.owner = self
        self.vpages[pno] = vp
        self.rebuild_text()
        return r["text"]

    def search(self, pno, key):
        return [tuple(r) for r in self.doc[pno].search_for(key)]

    def render_src(self, src, zoom):
        return _pix_to_pil(self.doc[src[1]].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False))

    def save(self, mapping, out_path, opts, parts=None):
        """parts: 다른 프로세스에서 미리 만든 쪽 묶음 PDF 경로 목록(순서대로)"""
        if parts:
            doc = pymupdf.open()
            for p in parts:
                with pymupdf.open(p) as part:
                    doc.insert_pdf(part)
            n = 0
        else:
            doc = pymupdf.open(self.path)
            n, xref = 0, []
            for page, vp in zip(doc, self.vpages):
                n += apply_pdf_page(page, vp, mapping, opts, xref)
            if getattr(self, "only_selected", False) and self.skipped_count:
                doc.select([i for i, vp in enumerate(self.vpages) if not vp.skipped])
        toc = self.doc.get_toc(simple=True)
        if toc and not (getattr(self, "only_selected", False) and self.skipped_count):
            try:
                doc.set_toc([[lv, replace_text(t, mapping)[0], p] for lv, t, p in toc])
            except Exception:  # noqa: BLE001
                pass
        for name in list(doc.embfile_names()):
            doc.embfile_del(name)
        doc.set_metadata({})
        doc.del_xml_metadata()
        doc.save(out_path, garbage=3, deflate=True)
        doc.close()
        return n


# ── docx/xlsx/pptx/hwpx (압축된 XML 문서) ──────────────
GROUP_RULES = {
    ".docx": (re.compile(r"^word/.+\.xml$"), {"p"}, {"t", "delText"}),
    ".pptx": (re.compile(r"^ppt/(slides|notesSlides|slideLayouts|slideMasters|comments)/.+\.xml$"), {"p"}, {"t"}),
    ".hwpx": (re.compile(r"^Contents/.+\.xml$"), {"p"}, {"t"}),
    ".xlsx": (re.compile(r"^xl/(sharedStrings|comments\d*|worksheets/.+|threadedComments/.+)\.xml$"), {"si", "is", "text", "r"}, {"t"}),
}
MEDIA_RE = re.compile(r"^(word/media|ppt/media|xl/media|BinData)/.+\.(png|jpe?g|bmp)$", re.I)
THUMB_RE = re.compile(r"^(docProps/thumbnail\.(jpe?g|png)|Preview/PrvImage\.(png|jpe?g|bmp))$", re.I)


_META_TEXT = {  # 지울 문서 속성(글)
    "docProps/core.xml": {"creator", "lastModifiedBy", "title", "subject", "keywords", "description", "category",
                          "contentStatus", "lastPrinted", "revision", "identifier"},
    "docProps/app.xml": {"Company", "Manager", "HyperlinkBase"},
}
_META_ATTR = {"author", "initials", "userName", "name"}  # 고친 사람·메모 작성자 등


def _scrub_meta(name: str, root) -> int:
    """문서 속성(작성자·수정자·회사·제목 등)과 메모·변경 내용 작성자 이름을 지운다. 지운 개수"""
    n = 0
    low = name.lower()
    tags = _META_TEXT.get(name)
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        tag = _local(el.tag)
        if tags and tag in tags and (el.text or "").strip():
            el.text, n = "", n + 1
        elif name == "docProps/custom.xml" and len(el) == 0 and (el.text or "").strip():
            el.text, n = "", n + 1
        elif low.endswith(".hpf") and ((tag == "meta" and (el.get("name") or "").lower() in
                                         ("creator", "lastsaveby", "subject", "description", "keyword", "date"))
                                        or tag == "title") and (el.text or "").strip():
            el.text, n = "", n + 1
        elif "comments" in low and tag == "author" and (el.text or "").strip():  # 엑셀 메모 작성자
            el.text, n = "작성자", n + 1
        for k in list(el.attrib):
            lk = _local(k)
            if lk not in _META_ATTR or not el.get(k):
                continue
            if lk == "name" and not ("commentauthors" in low or "people.xml" in low):
                continue  # 다른 'name' 속성(글꼴·스타일 이름)은 그대로
            if lk == "userName" and not low.endswith("workbook.xml"):
                continue
            el.set(k, "작성자" if lk != "initials" else "-")
            n += 1
    return n


def _local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _row_of(el):
    g = el.getparent()
    while g is not None:
        if _local(g.tag) == "tr":
            return g
        g = g.getparent()
    return None


class ZipXmlDocument(Document):
    kind = "문서"
    _heavy = ("_data", "_imgs")

    @property
    def zsrc(self):
        return getattr(self, "conv", None) or self.path

    @property
    def zext(self):
        return LEGACY.get(self.ext, self.ext)

    @property
    def data(self):
        if "_data" not in self.__dict__:
            with zipfile.ZipFile(self.zsrc) as z:
                self.infos = z.infolist()
                self._data = {i.filename: z.read(i.filename) for i in self.infos}
        return self._data

    @property
    def rule(self):
        return GROUP_RULES[self.zext]

    def media_image(self, name):
        imgs = self.__dict__.setdefault("_imgs", {})
        if name not in imgs:
            imgs[name] = Image.open(io.BytesIO(self.data[name])).convert("RGB")
        return imgs[name]

    def render_src(self, src, zoom):
        return _resize(self.media_image(src[1]), zoom)

    def load(self, opts, progress=None):
        data = self.data
        paras = []
        for name in self._xml_parts():
            try:
                root = etree.fromstring(data[name])
            except etree.XMLSyntaxError:
                continue
            prev_row = None
            for slots in self._groups(root, name):
                t = "".join(("\t" if a == "tail" else "") + (getattr(e, a) or "") for e, a in slots)
                row = _row_of(slots[0][0])
                if row is not None and row is prev_row and paras:
                    paras[-1] += "\t" + t  # 표의 같은 줄은 탭으로 잇는다
                else:
                    paras.append(t)
                prev_row = row
        self.text = "\n".join(p for p in paras if p.strip())
        if self.zext == ".xlsx":
            self.text = self._xlsx_text() or self.text
        # 문서 안 그림
        media = [n for n in data if MEDIA_RE.match(n)]
        texts = [self.text]
        for k, name in enumerate(media):
            try:
                im = self.media_image(name)
            except Exception:  # noqa: BLE001
                continue
            if im.width < 120 or im.height < 60:
                continue
            _say(progress, f"{self.name} · 문서 안 그림 {k + 1}/{len(media)}")
            lines = ocr.recognize(im) if not opts.get("no_ocr") else []
            self.ocr_used = self.ocr_used or bool(lines)
            vp = VPage(f"그림 {os.path.basename(name)}", ("media", name), im.size, lines,
                       text="\n".join(" ".join(w for w, _ in ln) for ln in lines))
            vp.owner = self
            vp.boxes = detect_visual(im, 1.0, lines, opts)
            self.vpages.append(vp)
            texts.append("\n".join(" ".join(w for w, _ in ln) for ln in lines))
        self.text = "\n".join(texts)
        self.__dict__.pop("_imgs", None)

    def _xlsx_text(self):
        """시트를 줄마다 칸을 탭으로 이어 읽는다(이름표 옆 칸의 값을 찾기 위해)."""
        shared = []
        if "xl/sharedStrings.xml" in self.data:
            root = etree.fromstring(self.data["xl/sharedStrings.xml"])
            for si in root:
                shared.append("".join(t.text or "" for t in si.iter() if _local(t.tag) == "t"))
        rows = []
        for name in sorted(n for n in self.data if n.startswith("xl/worksheets/") and n.endswith(".xml")):
            try:
                root = etree.fromstring(self.data[name])
            except etree.XMLSyntaxError:
                continue
            for row in root.iter():
                if _local(row.tag) != "row":
                    continue
                cells = []
                for c in row:
                    if _local(c.tag) != "c":
                        continue
                    t = c.get("t")
                    v = next((x.text for x in c if _local(x.tag) == "v"), None)
                    if t == "s" and v is not None and v.isdigit() and int(v) < len(shared):
                        cells.append(shared[int(v)])
                    elif t == "inlineStr":
                        cells.append("".join(x.text or "" for x in c.iter() if _local(x.tag) == "t"))
                    elif v is not None:
                        cells.append(v)
                rows.append("\t".join(cells))
        return "\n".join(rows)

    def _xml_parts(self):
        pat = self.rule[0]
        return [n for n in self.data if pat.match(n)]

    def _groups(self, root, name):
        _, gnames, tnames = self.rule
        groups: dict = {}
        order = []
        for el in root.iter():
            if _local(el.tag) not in tnames:
                continue
            g = el.getparent()
            while g is not None and _local(g.tag) not in gnames:
                g = g.getparent()
            key = g if g is not None else el  # 요소 자체를 열쇠로 써서 살아 있게 둔다
            if key not in groups:
                groups[key] = []
                order.append(key)
            slots = groups[key]
            slots.append((el, "text"))
            for ch in el:  # 한글: <hp:t>글<hp:tab/>글</hp:t>
                slots.append((ch, "tail"))
        return [groups[k] for k in order]

    def _replace_groups(self, root, name, mapping):
        n = 0
        for slots in self._groups(root, name):
            vals = [getattr(e, a) or "" for e, a in slots]
            full = "".join(vals)
            spans = find_spans(full, mapping)
            if not spans:
                continue
            n += len(spans)
            owner = []
            for i, v in enumerate(vals):
                owner += [i] * len(v)
            new = [""] * len(vals)
            pos = 0
            si = 0
            while pos < len(full):
                if si < len(spans) and spans[si][0] == pos:
                    s, e, rep = spans[si]
                    new[owner[s]] += rep
                    pos = e
                    si += 1
                else:
                    new[owner[pos]] += full[pos]
                    pos += 1
            for (e, a), v, old in zip(slots, new, vals):
                if v != old:
                    setattr(e, a, v)
                    if a == "text" and self.zext == ".docx":
                        e.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        return n

    def _xlsx_numbers(self, root, mapping):
        """숫자 칸에 들어 있는 주민번호·등록번호·전화번호를 글자 칸으로 바꾼다."""
        n = 0
        ns = root.nsmap.get(None, "")
        q = (lambda t: f"{{{ns}}}{t}") if ns else (lambda t: t)
        digits = {compact(k).replace("-", ""): k for k in mapping}
        for c in root.iter(q("c")):
            if c.get("t") not in (None, "n"):
                continue
            v = c.find(q("v"))
            if v is None or c.find(q("f")) is not None or not v.text:
                continue
            raw = v.text.strip()
            hit = digits.get(raw) or digits.get("0" + raw)
            if not hit:
                continue
            c.remove(v)
            c.set("t", "inlineStr")
            is_ = etree.SubElement(c, q("is"))
            t = etree.SubElement(is_, q("t"))
            t.text = mapping[hit][0]
            n += 1
        return n

    def save(self, mapping, out_path, opts):
        color = tuple(opts.get("mask_color", (0, 0, 0)))
        n = 0
        data = self.data
        newdata = dict(data)
        handled = set(self._xml_parts())
        scrub = opts.get("scrub_meta", True)
        self.meta_cleared = 0
        for name in handled:
            raw = data[name]
            try:
                root = etree.fromstring(raw)
            except etree.XMLSyntaxError:
                continue
            k = self._replace_groups(root, name, mapping)
            if name.startswith("xl/worksheets/"):
                k += self._xlsx_numbers(root, mapping)
            mk = _scrub_meta(name, root) if scrub else 0
            self.meta_cleared += mk
            if k or mk:
                n += k
                newdata[name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
        # 나머지 XML(문서 정보 등)은 글자 마디마다 바꾼다
        for name, raw in data.items():
            if name in handled or not name.lower().endswith((".xml", ".hpf")):
                continue
            try:
                root = etree.fromstring(raw)
            except etree.XMLSyntaxError:
                continue
            changed = False
            for el in root.iter():
                if not isinstance(el.tag, str):
                    continue
                if el.text and el.text.strip():
                    t, k = replace_text(el.text, mapping)
                    if k:
                        el.text, changed, n = t, True, n + k
            if scrub:
                mk = _scrub_meta(name, root)
                self.meta_cleared += mk
                changed = changed or bool(mk)
            elif name == "docProps/core.xml":
                for el in root.iter():
                    if _local(el.tag) in ("creator", "lastModifiedBy") and el.text:
                        el.text, changed = "", True
            if changed:
                newdata[name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
        if "Preview/PrvText.txt" in data:
            raw = data["Preview/PrvText.txt"]
            for enc in ("utf-8", "utf-16", "cp949"):
                try:
                    t = raw.decode(enc)
                    newdata["Preview/PrvText.txt"] = replace_text(t, mapping)[0].encode(enc)
                    break
                except UnicodeDecodeError:
                    continue
        for name in data:
            if THUMB_RE.match(name):
                try:
                    im = Image.open(io.BytesIO(data[name]))
                    blank = Image.new("RGB", im.size, (255, 255, 255))
                    buf = io.BytesIO()
                    blank.save(buf, im.format or "PNG")
                    newdata[name] = buf.getvalue()
                except Exception:  # noqa: BLE001
                    pass
        for vp in self.vpages:
            hits = vp.hits(mapping)
            if not hits and not any(b.enabled for b in vp.boxes):
                continue
            n += len(hits)
            name = vp.src[1]
            out = draw_on_image(self.media_image(name), hits, vp.boxes, 1.0, color, opts.get("mark"))
            fmt = Image.open(io.BytesIO(data[name])).format or "PNG"
            buf = io.BytesIO()
            if fmt == "JPEG":
                out.save(buf, "JPEG", quality=92)
            else:
                out.save(buf, fmt)
            newdata[name] = buf.getvalue()
        with zipfile.ZipFile(out_path, "w") as z:
            for info in self.infos:
                zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                zi.compress_type = info.compress_type
                zi.external_attr = info.external_attr
                z.writestr(zi, newdata[info.filename], compresslevel=1 if info.compress_type == zipfile.ZIP_DEFLATED else None)
        if self.meta_cleared:
            self.notes.append(f"문서 속성·작성자 정보 {self.meta_cleared}곳을 지웠습니다.")
        return n


# ── 한글(hwp)·구형 오피스: PC에 깔린 프로그램으로 바꾸어 처리 ─────
def _com_convert(src: str, dst: str, to_ext: str):
    if sys.platform != "win32":
        raise RuntimeError("윈도우에서만 변환할 수 있습니다.")
    import pythoncom
    import win32com.client as win32

    pythoncom.CoInitialize()
    src, dst = os.path.abspath(src), os.path.abspath(dst)
    try:
        src_ext = os.path.splitext(src)[1].lower()
        if ".hwp" in (src_ext, to_ext) or ".hwpx" in (src_ext, to_ext):
            try:
                hwp = win32.DispatchEx("HWPFrame.HwpObject")
            except Exception as e:  # noqa: BLE001
                raise RuntimeError("한글(한컴오피스)이 설치되어 있지 않아 hwp 파일을 처리할 수 없습니다. "
                                   "한글에서 hwpx로 저장해 올려 주세요.") from e
            try:
                try:
                    hwp.XHwpWindows.Item(0).Visible = False
                except Exception:  # noqa: BLE001
                    pass
                try:
                    hwp.RegisterModule("FilePathCheckDLL", "FilePathCheckerModule")
                except Exception:  # noqa: BLE001
                    pass
                try:
                    hwp.SetMessageBoxMode(0x00020021)
                except Exception:  # noqa: BLE001
                    pass
                fmt_in = "HWPX" if src_ext == ".hwpx" else "HWP"
                fmt_out = "HWPX" if to_ext == ".hwpx" else "HWP"
                if not hwp.Open(src, fmt_in, "forceopen:true"):
                    raise RuntimeError("한글에서 파일을 열지 못했습니다.")
                hwp.SaveAs(dst, fmt_out, "")
                hwp.Clear(1)
            finally:
                try:
                    hwp.Quit()
                except Exception:  # noqa: BLE001
                    pass
        elif to_ext in (".docx", ".doc"):
            app = win32.DispatchEx("Word.Application")
            app.Visible = False
            app.DisplayAlerts = 0
            try:
                d = app.Documents.Open(src, ReadOnly=True, AddToRecentFiles=False)
                d.SaveAs2(dst, FileFormat=16 if to_ext == ".docx" else 0)
                d.Close(False)
            finally:
                app.Quit()
        elif to_ext in (".xlsx", ".xls"):
            app = win32.DispatchEx("Excel.Application")
            app.Visible = False
            app.DisplayAlerts = False
            try:
                wb = app.Workbooks.Open(src, ReadOnly=True, AddToMru=False)
                wb.SaveAs(dst, FileFormat=51 if to_ext == ".xlsx" else 56)
                wb.Close(False)
            finally:
                app.Quit()
        elif to_ext in (".pptx", ".ppt"):
            app = win32.DispatchEx("PowerPoint.Application")
            try:
                p = app.Presentations.Open(src, ReadOnly=True, WithWindow=False)
                p.SaveAs(dst, 24 if to_ext == ".pptx" else 1)
                p.Close()
            finally:
                app.Quit()
        if not os.path.exists(dst):
            raise RuntimeError("파일 변환에 실패했습니다.")
    finally:
        pythoncom.CoUninitialize()


class LegacyDocument(ZipXmlDocument):
    kind = "문서(변환)"

    def load(self, opts, progress=None):
        _say(progress, f"{self.name} · 변환 중")
        self.conv = os.path.join(tmp_dir(opts), f"src_{abs(hash(self.path))}{LEGACY[self.ext]}")
        _com_convert(self.path, self.conv, LEGACY[self.ext])
        super().load(opts, progress)

    def save(self, mapping, out_path, opts):
        tmp_out = os.path.join(tmp_dir(opts), f"out_{abs(hash(out_path))}{LEGACY[self.ext]}")
        n = super().save(mapping, tmp_out, opts)
        try:
            _com_convert(tmp_out, out_path, self.ext)
        except Exception as e:  # noqa: BLE001
            alt = os.path.splitext(out_path)[0] + LEGACY[self.ext]
            shutil.copy(tmp_out, alt)
            self.notes.append(f"원래 형식으로 되돌리지 못해 {os.path.basename(alt)}로 저장했습니다. ({e})")
            self.saved_as = alt
        return n


def open_document(path: str) -> Document:
    ext = os.path.splitext(path)[1].lower()
    if ext in TEXT_EXT:
        return TextDocument(path)
    if ext in IMAGE_EXT:
        return ImageDocument(path)
    if ext in PDF_EXT:
        return PdfDocument(path)
    if ext in ZIP_EXT:
        return ZipXmlDocument(path)
    if ext in LEGACY:
        return LegacyDocument(path)
    raise ValueError("지원하지 않는 파일 형식입니다.")


def load_whole(path, opts):
    """(다른 프로세스에서도 불림) 파일 하나를 통째로 읽는다."""
    d = open_document(path)
    d.load(opts)
    d.release()
    return d


def meta_left(path: str) -> list[str]:
    """만든 파일에 작성자 등 문서 속성이 남았는지"""
    out = []
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == ".pdf":
            with pymupdf.open(path) as d:
                md = d.metadata or {}
                left = [k for k in ("author", "title", "subject", "keywords") if (md.get(k) or "").strip()]
                if left:
                    out.append("문서 속성 남음 · PDF " + ", ".join(left))
        elif ext in (".docx", ".xlsx", ".pptx", ".hwpx"):
            with zipfile.ZipFile(path) as z:
                names = set(z.namelist())
                for name in ("docProps/core.xml", "Contents/content.hpf"):
                    if name not in names:
                        continue
                    root = etree.fromstring(z.read(name))
                    for el in root.iter():
                        if not isinstance(el.tag, str):
                            continue
                        tag = _local(el.tag)
                        key = (el.get("name") or "").lower() if tag == "meta" else tag
                        if key in ("creator", "lastModifiedBy", "lastsaveby") and (el.text or "").strip():
                            out.append(f"문서 속성 남음 · {key}")
    except Exception:  # noqa: BLE001
        pass
    return out


def recheck(out_path: str, findings, mapping, never_words, opts, keep_text: str = "") -> list[str]:
    """만든 파일을 다시 열어 남은 개인정보가 있는지 본다. (빠르게: 글자 층만 본다)"""
    from .detect import Collector

    d = open_document(out_path)
    o = dict(opts)
    o["visual"] = False
    o["no_ocr"] = True
    o["force_ocr"] = False
    if isinstance(d, LegacyDocument):  # 변환본은 저장 전 단계 파일로 이미 확인됨
        return []
    d.load(o)
    text = d.text
    d.release()
    warns = meta_left(out_path) if opts.get("scrub_meta", True) else []
    for f in findings:
        if f.masked and f.value in mapping and f.value in text:
            # 가리지 않기로 한 쪽(법원 서류 등)에 원래 있던 만큼은 괜찮다
            if count_in(text, f.value) <= count_in(keep_text, f.value):
                continue
            warns.append(f"남아 있음 · {f.category}: {f.value}")
    reps = {v[0] for v in mapping.values()}
    c = Collector([], never_words)
    c.add_text(out_path, text)
    known = {f.value for f in findings if not f.masked or f.value not in mapping}
    skip_cats = {f.category for f in findings if f.masked and f.value not in mapping}  # '가리지 않음' 항목
    for f in c.findings():
        if f.category in skip_cats or f.value in reps or f.value in known or any(f.value in r for r in reps):
            continue
        if c.exclusion_of(f.category, f.value) is not None:
            continue
        if keep_text and f.value in keep_text:
            continue
        if any(f.value == x.value for x in findings if x.masked):
            continue
        warns.append(f"새로 보임 · {f.category}: {f.value}")
    return warns
