# -*- coding: utf-8 -*-
"""글 → 슬라이드 나누기, 파일(한글·워드·PDF·PPT·텍스트) 읽기, 자동 정리 — 모두 인터넷 없이 동작"""
import os
import re
import struct
import tempfile
import zipfile
import zlib

from engine import DASH, PIC

HEAD = re.compile(r"^\s*#{1,3}\s+")
NUMHEAD = re.compile(r"^\s*(?:\d{1,2}\.|[IVXⅠ-Ⅹ]{1,4}\.|제\s*\d+\s*[장절]|[가-하]\.)\s+\S")
CLOSE = re.compile(r"^(감사합니다|고맙습니다|끝|질의\s*응답|Q\s*&\s*A)", re.I)


def split_blocks(text):
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks, cur = [], []
    for l in lines:
        if not l.strip():
            if cur:
                blocks.append(cur); cur = []
        elif HEAD.match(l):
            if cur:
                blocks.append(cur)
            cur = [HEAD.sub("", l).strip()]
        else:
            cur.append(l.rstrip())
    if cur:
        blocks.append(cur)
    # 빈 줄 없이 길게 이어진 글은 '1. 제목' 같은 번호 줄에서 나눈다
    out = []
    for b in blocks:
        if len(b) > 9 and sum(1 for l in b[1:] if NUMHEAD.match(l) and len(l) < 45) >= 2:
            cur = [b[0]]
            for l in b[1:]:
                if NUMHEAD.match(l) and len(l) < 45:
                    out.append(cur); cur = [l.strip()]
                else:
                    cur.append(l)
            out.append(cur)
        else:
            out.append(b)
    return out


def guess_kind(body):
    if not body:
        return "간지"
    if any(PIC.match(l) for l in body):
        return "그림"
    tab = sum(1 for l in body if "\t" in l or l.count("|") >= 2)
    if tab >= 2 and tab >= len(body) * 0.6:
        return "표"
    heads = [i for i, l in enumerate(body) if not DASH.match(l)]
    dashed = len(body) - len(heads)
    if 2 <= len(heads) <= 4 and dashed >= len(heads) and heads[0] == 0 \
            and all(i + 1 < len(body) and DASH.match(body[i + 1]) for i in heads):
        return "2단 카드"
    return "목록"


def parse_outline(text):
    """붙여넣은 글을 슬라이드 목록으로 바꾼다.

    규칙: 빈 줄마다 새 슬라이드, 묶음의 첫 줄이 제목, 나머지가 내용.
    첫 묶음은 표지, 제목만 있는 묶음은 간지.
    """
    slides = []
    blocks = split_blocks(text)
    for i, b in enumerate(blocks):
        title, body = b[0].strip(), b[1:]
        if i == 0:
            kind = "표지"
        elif i == len(blocks) - 1 and CLOSE.match(title):
            kind = "맺음"
        else:
            kind = guess_kind(body)
        slides.append(dict(kind=kind, title=title, body="\n".join(body)))
    return slides


# ───────────────────────── 파일 읽기 ─────────────────────────
def read_txt(path):
    data = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp949", "utf-16"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", "replace")


def read_docx(path):
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = docx.Document(path)
    out = []
    for el in d.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p":
            p = Paragraph(el, d)
            t = p.text.strip()
            if not t:
                continue
            style = (p.style.name or "") if p.style is not None else ""
            if style.lower().startswith(("heading", "title")) or style.startswith(("제목", "표제")):
                out += ["", t]
            else:
                out.append("- " + t)
        elif tag == "tbl":
            for row in Table(el, d).rows:
                seen, cells = set(), []
                for c in row.cells:
                    if id(c._tc) not in seen:
                        seen.add(id(c._tc)); cells.append(c.text.strip().replace("\n", " "))
                out.append("\t".join(cells))
    return _tidy(out)


def read_pdf(path):
    from pypdf import PdfReader
    lines = []
    for page in PdfReader(path).pages:
        lines += [l.strip() for l in (page.extract_text() or "").splitlines() if l.strip()]
    lines = [l for l in lines if not re.fullmatch(r"[-–]?\s*\d{1,3}\s*[-–]?", l)]     # 쪽 번호 줄 제외
    return _plain(lines, short_heads=True)


def read_hwpx(path):
    import xml.etree.ElementTree as ET
    out = []
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n))
        for n in names:
            root = ET.fromstring(z.read(n))
            for p in root.iter():
                if p.tag.endswith("}p"):
                    t = "".join(x.text or "" for x in p.iter() if x.tag.endswith("}t")).strip()
                    if t:
                        out.append(t)
    return _plain(out)


def read_hwp(path):
    import olefile
    ole = olefile.OleFileIO(path)
    try:
        header = ole.openstream("FileHeader").read()
        packed = bool(header[36] & 1)
        if header[36] & 2:
            raise ValueError("암호가 걸린 한글 파일은 읽을 수 없습니다.")
        secs = sorted((e for e in ole.listdir() if e[0] == "BodyText"), key=lambda e: int(re.sub(r"\D", "", e[1]) or 0))
        out = []
        for e in secs:
            data = ole.openstream(e).read()
            if packed:
                data = zlib.decompress(data, -15)
            i = 0
            while i + 4 <= len(data):
                h = struct.unpack_from("<I", data, i)[0]; i += 4
                tag, size = h & 0x3FF, (h >> 20) & 0xFFF
                if size == 0xFFF:
                    size = struct.unpack_from("<I", data, i)[0]; i += 4
                if tag == 67:       # 문단 글자
                    out.append(_hwp_text(data[i:i + size]))
                i += size
    finally:
        ole.close()
    return _plain([t for t in (x.strip() for x in out) if t])


def _hwp_text(raw):
    chars, i, n = [], 0, len(raw) // 2
    u = struct.unpack("<%dH" % n, raw[:n * 2])
    while i < n:
        c = u[i]
        if c >= 32:
            chars.append(chr(c)); i += 1
        elif c in (9,):
            chars.append("\t"); i += 8
        elif c in (0, 10, 13, 24, 25, 26, 27, 28, 29, 30, 31):
            if c == 10:
                chars.append(" ")
            i += 1
        else:
            i += 8          # 표·그림 같은 조판 부호는 건너뜀
    return "".join(chars)


def read_pptx(path):
    from pptx import Presentation
    from pptx.util import Emu
    prs = Presentation(path)
    tmp = tempfile.mkdtemp(prefix="pptmaker_")
    out = []
    for si, s in enumerate(prs.slides, 1):
        title = s.shapes.title.text_frame.text.strip() if s.shapes.title is not None and s.shapes.title.has_text_frame else ""
        body, pics = [], []
        def walk(shapes):
            for sh in shapes:
                if sh.shape_type == 6:      # 묶음
                    walk(sh.shapes); continue
                if sh.shape_type == 13:     # 그림
                    try:
                        img = sh.image
                        if img.ext in ("png", "jpg", "jpeg", "gif", "bmp") and sh.width * sh.height > Emu(prs.slide_width) * Emu(prs.slide_height) * 0.04:
                            f = os.path.join(tmp, f"slide{si}_{len(pics) + 1}.{img.ext}")
                            open(f, "wb").write(img.blob); pics.append(f)
                    except Exception:
                        pass
                    continue
                if getattr(sh, "has_table", False) and sh.has_table:
                    for r in sh.table.rows:
                        body.append("\t".join(c.text.strip().replace("\n", " ") for c in r.cells))
                    continue
                if sh.has_text_frame and sh != s.shapes.title:
                    for p in sh.text_frame.paragraphs:
                        t = "".join(r.text for r in p.runs).strip()
                        if t and not re.fullmatch(r"\d{1,3}", t):
                            body.append("- " + t)
        walk(s.shapes)
        if not title and body:
            title = body.pop(0).lstrip("- ")
        if pics:
            body.insert(0, "[그림] " + pics[0])
        if title or body:
            out += ["", title or f"슬라이드 {si}"] + body
    return _tidy(out)


def _tidy(lines):
    text = "\n".join(lines).strip()
    return re.sub(r"\n{3,}", "\n\n", text)


def _plain(paras, short_heads=False):
    """구조 정보가 없는 글: 번호가 붙은 짧은 줄(PDF는 짧은 줄도)을 제목으로 보고 묶는다."""
    out = []
    for i, t in enumerate(paras):
        nxt = paras[i + 1] if i + 1 < len(paras) else ""
        short = short_heads and i > 1 and len(t) <= 22 and not re.search(r"[.,:;다요음함임]$", t) and len(nxt) > len(t) \
            and not engine_mark(t)
        if i == 0:
            out.append(t)
        elif (NUMHEAD.match(t) and len(t) < 45) or short:
            out += ["", t]
        elif "\t" in t:
            out.append(t)
        else:
            out.append(t if (i == 1 and not out[-1].startswith("-")) and len(t) < 30 else "- " + t.lstrip("-•·▪ "))
    return _tidy(out)


def engine_mark(t):
    return bool(DASH.match(t))


READERS = {".txt": read_txt, ".md": read_txt, ".docx": read_docx, ".pdf": read_pdf,
           ".hwpx": read_hwpx, ".hwp": read_hwp, ".pptx": read_pptx}


def read_file(path):
    ext = os.path.splitext(path)[1].lower()
    if ext not in READERS:
        raise ValueError(f"읽을 수 없는 파일 형식입니다: {ext}")
    return READERS[ext](path)


# ───────────────────────── 자동 정리 (인터넷을 쓰지 않음) ─────────────────────────
SENT = re.compile(r"(?<=[다요음함임됨])\.\s+")
PAST = re.compile(r"([았었였했겠있없])(?:습니다|다)$")


def short_ending(s):
    """'~합니다 / ~한다'를 '~함'처럼 짧은 끝말로 바꾼다."""
    s = s.strip().rstrip(".").strip()
    if PAST.search(s):
        return PAST.sub(r"\1음", s)
    if s.endswith("습니다"):
        return s[:-3] + "음"
    for tail, jong in (("니다", 17), ("다", 4)):          # 합니다→함, 한다→함
        if s.endswith(tail) and len(s) > len(tail):
            c = ord(s[-len(tail) - 1])
            if 0xAC00 <= c <= 0xD7A3 and (c - 0xAC00) % 28 == jong:
                return s[:-len(tail) - 1] + chr(c - jong + 16)
    if s.endswith("이다") and len(s) > 3:
        return s[:-2] + "임"
    return s


def tidy_line(l):
    return [short_ending(p) for p in SENT.split(l.strip()) if p.strip()]


def tidy_text(text):
    """긴 문장을 문장 단위 항목으로 나누고 끝말을 짧게 다듬는다. 표지·표·그림 줄은 그대로 둔다."""
    out = []
    for i, b in enumerate(split_blocks(text)):
        title, body = b[0], b[1:]
        kind = guess_kind(body)
        if i == 0 or kind in ("표", "그림", "간지"):
            out.append("\n".join(b)); continue
        lines = [title.strip()]
        for l in body:
            if kind == "2단 카드" and not DASH.match(l):
                lines.append(l.strip())
            else:
                lines += ["- " + p for p in tidy_line(DASH.sub("", l))]
        out.append("\n".join(lines))
    return "\n\n".join(out)
