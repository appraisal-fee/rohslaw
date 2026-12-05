"""파일 형식별로 글을 꺼내고, 바꾸고, 가린다."""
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
from .detect import compact, find_spans, replace_text

TEXT_EXT = {".txt", ".csv", ".tsv", ".log", ".md"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
ZIP_EXT = {".docx", ".xlsx", ".pptx", ".hwpx"}
LEGACY = {".hwp": ".hwpx", ".doc": ".docx", ".xls": ".xlsx", ".ppt": ".pptx"}
PDF_EXT = {".pdf"}
SUPPORTED = TEXT_EXT | IMAGE_EXT | ZIP_EXT | PDF_EXT | set(LEGACY)

OCR_DPI = 200
KFONT = pymupdf.Font("korea")


def session_tmp() -> str:
    global _TMP
    try:
        return _TMP
    except NameError:
        _TMP = tempfile.mkdtemp(prefix="deid_")
        return _TMP


def cleanup_tmp():
    global _TMP
    try:
        shutil.rmtree(_TMP, ignore_errors=True)
        del _TMP
    except NameError:
        pass


# ── 그림 위에 그리기 ─────────────────────────────────
_font_cache: dict[int, ImageFont.FreeTypeFont] = {}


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


@dataclass
class Hit:
    rect: tuple  # 원래 단위(PDF는 pt, 그림은 px)
    rep: str
    method: str


@dataclass
class VBox:
    kind: str  # stamp / signature / barcode / manual
    rect: tuple
    enabled: bool = True


def draw_on_image(img: Image.Image, hits: list[Hit], boxes: list[VBox], scale: float = 1.0,
                  mask_color=(0, 0, 0)) -> Image.Image:
    """scale: 원래 단위 → 이 그림 픽셀"""
    out = img.convert("RGB").copy()
    d = ImageDraw.Draw(out)
    for b in boxes:
        if b.enabled:
            x0, y0, x1, y1 = [v * scale for v in b.rect]
            d.rectangle([x0, y0, x1, y1], fill=mask_color)
    for h in hits:
        x0, y0, x1, y1 = [v * scale for v in h.rect]
        if h.method == "전체 가림":
            d.rectangle([x0, y0, x1, y1], fill=mask_color)
            continue
        d.rectangle([x0, y0, x1, y1], fill=(255, 255, 255))
        hh = max(y1 - y0, 6)
        size = hh * 0.82
        f = pil_font(size)
        tw = d.textlength(h.rep, font=f)
        if tw > (x1 - x0) * 1.15 and tw > 0:
            size = max(size * (x1 - x0) * 1.15 / tw, 6)
            f = pil_font(size)
        d.text((x0, y0 + (hh - size) / 2 - size * 0.1), h.rep, fill=(20, 20, 20), font=f)
    return out


# ── 보이는 쪽(그림·PDF 쪽) ─────────────────────────────
class VPage:
    def __init__(self, label: str, render, native_size, ocr_lines=None, text_page=False):
        self.label = label
        self._render = render  # (zoom) → PIL 그림 ; zoom = 픽셀/원래단위
        self.native_size = native_size
        self.lines = ocr_lines or []  # [(낱말, rect)] 줄 목록, 원래 단위
        self.text_page = text_page
        self.boxes: list[VBox] = []
        self.searcher = None  # PDF 글자 쪽: 값 → rect 목록

    def render(self, zoom: float) -> Image.Image:
        return self._render(zoom)

    def hits(self, mapping: dict) -> list[Hit]:
        out = []
        if self.searcher:
            seen = set()
            for k in sorted(mapping, key=len, reverse=True):
                for r in self.searcher(k):
                    key = tuple(round(v, 1) for v in r)
                    if any(_overlap(key, s) for s in seen):
                        continue
                    seen.add(key)
                    rep, _, m = mapping[k]
                    out.append(Hit(key, rep, m))
        if self.lines:
            cmap = {}
            for k, v in mapping.items():
                cmap.setdefault(compact(k), v)
            for tgt, rect in visual.locate_in_lines(self.lines, list(cmap)):
                rep, _, m = cmap[tgt]
                out.append(Hit(rect, rep, m))
        return out


def _overlap(a, b):
    return a[0] < b[2] - 0.5 and b[0] < a[2] - 0.5 and a[1] < b[3] - 0.5 and b[1] < a[3] - 0.5


def detect_visual(img: Image.Image, scale: float, lines, opts) -> list[VBox]:
    """img 픽셀 → 원래 단위로 바꾸어 돌려준다."""
    boxes = []
    if opts.get("visual", True):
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

    def __init__(self, path: str):
        self.path = path
        self.name = os.path.basename(path)
        self.ext = os.path.splitext(path)[1].lower()
        self.text = ""
        self.vpages: list[VPage] = []
        self.notes: list[str] = []
        self.ocr_used = False

    # 하위 클래스가 구현
    def load(self, opts, progress=None):
        raise NotImplementedError

    def save(self, mapping, out_path, opts):
        raise NotImplementedError

    def preview_text(self) -> str:
        return self.text

    def out_ext(self):
        return self.ext


def _say(progress, msg):
    if progress:
        progress(msg)


# ── 글 파일 ───────────────────────────────────────────
class TextDocument(Document):
    kind = "글 파일"

    def load(self, opts, progress=None):
        raw = open(self.path, "rb").read()
        for enc in ("utf-8-sig", "utf-8", "cp949", "euc-kr", "utf-16"):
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
class ImageDocument(Document):
    kind = "그림"

    def load(self, opts, progress=None):
        im = Image.open(self.path)
        self.frames = []
        try:
            i = 0
            while True:
                im.seek(i)
                self.frames.append(im.convert("RGB").copy())
                i += 1
        except EOFError:
            pass
        texts = []
        for i, fr in enumerate(self.frames):
            _say(progress, f"{self.name} · {i + 1}/{len(self.frames)}쪽 글자 인식")
            lines = ocr.recognize(fr) if not opts.get("no_ocr") else []
            self.ocr_used = self.ocr_used or bool(lines)
            vp = VPage(f"{i + 1}쪽", (lambda z, fr=fr: fr if z == 1 else fr.resize(
                (max(int(fr.width * z), 1), max(int(fr.height * z), 1)))), fr.size, lines)
            vp.boxes = detect_visual(fr, 1.0, lines, opts)
            self.vpages.append(vp)
            texts.append("\n".join(" ".join(w for w, _ in ln) for ln in lines))
        self.text = "\n".join(texts)
        if not ocr.available():
            self.notes.append("글자 인식을 쓸 수 없어 미리보기에서 직접 가려야 합니다.")

    def save(self, mapping, out_path, opts):
        color = tuple(opts.get("mask_color", (0, 0, 0)))
        outs, n = [], 0
        for fr, vp in zip(self.frames, self.vpages):
            hits = vp.hits(mapping)
            n += len(hits)
            outs.append(draw_on_image(fr, hits, vp.boxes, 1.0, color))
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
class PdfDocument(Document):
    kind = "PDF"

    def load(self, opts, progress=None):
        self.doc = pymupdf.open(self.path)
        if self.doc.needs_pass:
            raise ValueError("비밀번호가 걸린 PDF입니다. 비밀번호를 푼 뒤 다시 올려 주세요.")
        texts = []
        scanned = 0
        N = len(self.doc)
        for i, page in enumerate(self.doc):
            _say(progress, f"{self.name} · {i + 1}/{N}쪽 읽는 중")
            t = page.get_text()
            is_scan = opts.get("force_ocr") or (len(t.strip()) < 25 and bool(page.get_images()))

            def render(z, pno=i):
                pix = self.doc[pno].get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
                return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

            z = OCR_DPI / 72
            img = render(z)
            lines = []
            if is_scan:
                scanned += 1
                _say(progress, f"{self.name} · {i + 1}/{N}쪽 글자 인식")
                px_lines = ocr.recognize(img) if not opts.get("no_ocr") else []
                lines = [[(w, tuple(v / z for v in r)) for w, r in ln] for ln in px_lines]
                self.ocr_used = self.ocr_used or bool(lines)
                t = "\n".join(" ".join(w for w, _ in ln) for ln in lines)
                word_lines = lines
            else:
                word_lines = _pdf_word_lines(page)
            vp = VPage(f"{i + 1}쪽", render, (page.rect.width, page.rect.height), lines, text_page=not is_scan)
            if not is_scan:
                vp.searcher = (lambda k, pno=i: [tuple(r) for r in self.doc[pno].search_for(k)])
            vp.boxes = detect_visual(img, z, word_lines, opts)
            self.vpages.append(vp)
            texts.append(t)
            del img
        self.text = "\n".join(texts)
        if scanned and not ocr.available():
            self.notes.append("스캔된 쪽이 있으나 글자 인식을 쓸 수 없어 미리보기에서 직접 가려야 합니다.")

    def save(self, mapping, out_path, opts):
        color = tuple(c / 255 for c in opts.get("mask_color", (0, 0, 0)))
        doc = pymupdf.open(self.path)
        n = 0
        for pno, (page, vp) in enumerate(zip(doc, self.vpages)):
            for a in list(page.annots() or []):
                page.delete_annot(a)
            hits = vp.hits(mapping)
            n += len(hits)
            for b in vp.boxes:
                if b.enabled:
                    page.add_redact_annot(pymupdf.Rect(b.rect), fill=color)
            for h in hits:
                fill = color if h.method == "전체 가림" else (1, 1, 1)
                page.add_redact_annot(pymupdf.Rect(h.rect), fill=fill)
            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS)
            texts = [h for h in hits if h.method != "전체 가림"]
            if texts:
                page.insert_font(fontname="kr", fontbuffer=KFONT.buffer)
                for h in texts:
                    r = pymupdf.Rect(h.rect)
                    size = max(r.height * 0.8, 3)
                    tl = KFONT.text_length(h.rep, size)
                    if tl > r.width * 1.15 and tl > 0:
                        size = max(size * r.width * 1.15 / tl, 3)
                    page.insert_text((r.x0, r.y1 - r.height * 0.22), h.rep, fontname="kr",
                                     fontsize=size, color=(0.08, 0.08, 0.08))
        toc = doc.get_toc(simple=True)
        if toc:
            doc.set_toc([[lv, replace_text(t, mapping)[0], p] for lv, t, p in toc])
        for name in list(doc.embfile_names()):
            doc.embfile_del(name)
        doc.set_metadata({})
        doc.del_xml_metadata()
        doc.save(out_path, garbage=4, deflate=True, clean=True)
        doc.close()
        return n


def _pdf_word_lines(page):
    lines: dict = {}
    for x0, y0, x1, y1, w, b, ln, _ in page.get_text("words"):
        lines.setdefault((b, ln), []).append((w, (x0, y0, x1, y1)))
    return list(lines.values())


# ── docx/xlsx/pptx/hwpx (압축된 XML 문서) ──────────────
GROUP_RULES = {
    ".docx": (re.compile(r"^word/.+\.xml$"), {"p"}, {"t", "delText"}),
    ".pptx": (re.compile(r"^ppt/(slides|notesSlides|slideLayouts|slideMasters|comments)/.+\.xml$"), {"p"}, {"t"}),
    ".hwpx": (re.compile(r"^Contents/.+\.xml$"), {"p"}, {"t"}),
    ".xlsx": (re.compile(r"^xl/(sharedStrings|comments\d*|worksheets/.+|threadedComments/.+)\.xml$"), {"si", "is", "text", "r"}, {"t"}),
}
MEDIA_RE = re.compile(r"^(word/media|ppt/media|xl/media|BinData)/.+\.(png|jpe?g|bmp)$", re.I)
THUMB_RE = re.compile(r"^(docProps/thumbnail\.(jpe?g|png)|Preview/PrvImage\.(png|jpe?g|bmp))$", re.I)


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

    def load(self, opts, progress=None, src=None):
        src = src or self.path
        with zipfile.ZipFile(src) as z:
            self.infos = z.infolist()
            self.data = {i.filename: z.read(i.filename) for i in self.infos}
        rule = GROUP_RULES[self.ext if self.ext in GROUP_RULES else LEGACY.get(self.ext, "")]
        self.rule = rule
        paras = []
        for name in self._xml_parts():
            try:
                root = etree.fromstring(self.data[name])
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
        if self.rule is GROUP_RULES[".xlsx"]:
            self.text = self._xlsx_text() or self.text
        # 문서 안 그림
        self.media = [n for n in self.data if MEDIA_RE.match(n)]
        texts = [self.text]
        for k, name in enumerate(self.media):
            try:
                im = Image.open(io.BytesIO(self.data[name])).convert("RGB")
            except Exception:  # noqa: BLE001
                continue
            if im.width < 120 or im.height < 60:
                continue
            _say(progress, f"{self.name} · 문서 안 그림 {k + 1}/{len(self.media)}")
            lines = ocr.recognize(im) if not opts.get("no_ocr") else []
            self.ocr_used = self.ocr_used or bool(lines)
            vp = VPage(f"그림 {os.path.basename(name)}", (lambda z, im=im: im if z == 1 else im.resize(
                (max(int(im.width * z), 1), max(int(im.height * z), 1)))), im.size, lines)
            vp.media_name = name
            vp.image = im
            vp.boxes = detect_visual(im, 1.0, lines, opts)
            self.vpages.append(vp)
            texts.append("\n".join(" ".join(w for w, _ in ln) for ln in lines))
        self.text = "\n".join(texts)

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

    def preview_text(self):
        return self.text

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
                    if a == "text" and self.ext == ".docx":
                        e.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        return n

    def _xlsx_numbers(self, root, mapping):
        """숫자 칸에 들어 있는 주민번호·등록번호·전화번호를 글자 칸으로 바꾼다."""
        n = 0
        ns = root.nsmap.get(None, "")
        q = (lambda t: f"{{{ns}}}{t}") if ns else (lambda t: t)
        for c in root.iter(q("c")):
            if c.get("t") not in (None, "n"):
                continue
            v = c.find(q("v"))
            if v is None or c.find(q("f")) is not None or not v.text:
                continue
            raw = v.text.strip()
            cands = [raw, "0" + raw]
            hit = next((k for k in mapping if compact(k).replace("-", "") in cands), None)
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
        newdata = dict(self.data)
        handled = set(self._xml_parts())
        for name in handled:
            try:
                root = etree.fromstring(self.data[name])
            except etree.XMLSyntaxError:
                continue
            n += self._replace_groups(root, name, mapping)
            if name.startswith("xl/worksheets/"):
                n += self._xlsx_numbers(root, mapping)
            newdata[name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
        # 나머지 XML(문서 정보 등)은 글자 마디마다 바꾼다
        for name, data in self.data.items():
            if name in handled or not name.lower().endswith((".xml", ".rels", ".hpf")):
                continue
            if name.lower().endswith(".rels"):
                continue
            try:
                root = etree.fromstring(data)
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
            if name == "docProps/core.xml":
                for el in root.iter():
                    if _local(el.tag) in ("creator", "lastModifiedBy") and el.text:
                        el.text, changed = "", True
            if changed:
                newdata[name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
        # 미리보기 글
        if "Preview/PrvText.txt" in self.data:
            raw = self.data["Preview/PrvText.txt"]
            for enc in ("utf-8", "utf-16", "cp949"):
                try:
                    t = raw.decode(enc)
                    newdata["Preview/PrvText.txt"] = replace_text(t, mapping)[0].encode(enc)
                    break
                except UnicodeDecodeError:
                    continue
        # 미리보기 그림은 흰 그림으로
        for name in self.data:
            if THUMB_RE.match(name):
                try:
                    im = Image.open(io.BytesIO(self.data[name]))
                    blank = Image.new("RGB", im.size, (255, 255, 255))
                    buf = io.BytesIO()
                    blank.save(buf, im.format or "PNG")
                    newdata[name] = buf.getvalue()
                except Exception:  # noqa: BLE001
                    pass
        # 문서 안 그림
        for vp in self.vpages:
            hits = vp.hits(mapping)
            if not hits and not any(b.enabled for b in vp.boxes):
                continue
            n += len(hits)
            out = draw_on_image(vp.image, hits, vp.boxes, 1.0, color)
            fmt = Image.open(io.BytesIO(self.data[vp.media_name])).format or "PNG"
            buf = io.BytesIO()
            if fmt == "JPEG":
                out.save(buf, "JPEG", quality=92)
            else:
                out.save(buf, fmt)
            newdata[vp.media_name] = buf.getvalue()
        with zipfile.ZipFile(out_path, "w") as z:
            for info in self.infos:
                zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                zi.compress_type = info.compress_type
                zi.external_attr = info.external_attr
                z.writestr(zi, newdata[info.filename])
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
        self.conv = os.path.join(session_tmp(), f"src_{id(self)}{LEGACY[self.ext]}")
        _com_convert(self.path, self.conv, LEGACY[self.ext])
        self.rule = GROUP_RULES[LEGACY[self.ext]]
        real_ext = self.ext
        self.ext = LEGACY[real_ext]
        try:
            super().load(opts, progress, src=self.conv)
        finally:
            self.ext = real_ext

    def save(self, mapping, out_path, opts):
        tmp_out = os.path.join(session_tmp(), f"out_{id(self)}{LEGACY[self.ext]}")
        real_ext = self.ext
        self.ext = LEGACY[real_ext]
        try:
            n = super().save(mapping, tmp_out, opts)
        finally:
            self.ext = real_ext
        try:
            _com_convert(tmp_out, out_path, real_ext)
        except Exception as e:  # noqa: BLE001
            alt = os.path.splitext(out_path)[0] + LEGACY[real_ext]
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


def recheck(out_path: str, findings, mapping, never_words, opts) -> list[str]:
    """만든 파일을 다시 열어 남은 개인정보가 있는지 본다."""
    from .detect import Collector

    d = open_document(out_path)
    o = dict(opts)
    o["visual"] = False
    d.load(o)
    text = d.text
    warns = []
    for f in findings:
        if f.enabled and f.value in text:
            warns.append(f"남아 있음 · {f.category}: {f.value}")
    reps = {v[0] for v in mapping.values()}
    c = Collector([], never_words)
    c.add_text(out_path, text)
    known = {f.value for f in findings if not f.enabled}
    for f in c.findings():
        if f.value in reps or f.value in known or any(f.value in r for r in reps):
            continue
        if any(f.value == x.value for x in findings if x.enabled):
            continue
        warns.append(f"새로 보임 · {f.category}: {f.value}")
    return warns
