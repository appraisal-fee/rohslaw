# -*- coding: utf-8 -*-
"""글 → 슬라이드 나누기, 파일(한글·워드·PDF·PPT·텍스트) 읽기, 자동 정리 — 모두 인터넷 없이 동작"""
import os
import re
import struct
import tempfile
import zipfile
import zlib

from engine import CHART, DASH, PIC

KEEP = re.compile(r"^\s*[-•*·▪○●□■▶◆‣–—◦∙❍◇▷▸]")
HEAD = re.compile(r"^\s*#{1,3}\s+")
NUMHEAD = re.compile(r"^\s*(?:\d{1,2}\.|[IVXⅠ-Ⅹ]{1,4}\.|제\s*\d+\s*[장절]|[가-하]\.)\s+\S")
CLOSE = re.compile(r"^(감사합니다|고맙습니다|끝|질의\s*응답|Q\s*&\s*A)", re.I)


TBL = "[표]"                                   # 파일에서 읽은 표가 시작되는 자리 (붙어 있는 두 표를 가르는 데 씀)
NOTHEAD = re.compile(r"(것|다)\s*[.。]?\s*$")      # '~할 것', '~한다.'로 끝나는 번호 줄은 제목이 아니라 조문·항목이다


def is_numhead(l):
    return bool(NUMHEAD.match(l)) and len(l) < 45 and not NOTHEAD.search(l)


def is_row(l):
    return "\t" in l or l.count("|") >= 2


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
        elif l.strip() == TBL and not cur:
            continue                              # 제목 자리에 표 표시가 오면 버린다 (제목을 표 안에 쓴 문서)
        else:
            cur.append(l.rstrip())
    if cur:
        blocks.append(cur)
    # 빈 줄 없이 길게 이어진 글은 '1. 제목' 같은 번호 줄에서 나눈다
    out = []
    for b in blocks:
        if len(b) > 9 and sum(1 for l in b[1:] if is_numhead(l)) >= 2:
            cur = [b[0]]
            for l in b[1:]:
                if is_numhead(l):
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
    if any(CHART.match(l) for l in body):
        return "차트"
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


def runs_of(body):
    """내용 줄을 차례대로 글 묶음('글', 줄들)과 표 묶음('표', 줄들)으로 가른다."""
    runs, fresh = [], False
    for l in body:
        if l.strip() == TBL:
            fresh = True; continue
        if is_row(l):
            if runs and runs[-1][0] == "표" and not fresh:
                runs[-1][1].append(l)
            else:
                runs.append(["표", [l]])
        else:
            if runs and runs[-1][0] == "글":
                runs[-1][1].append(l)
            else:
                runs.append(["글", [l]])
        fresh = False
    cells = lambda l: len(l.split("\t")) if "\t" in l else len(l.strip().strip("|").split("|"))
    joined = []
    for k, ls in runs:                           # 글 없이 바로 이어진 두 표가 칸 수가 같으면 쪽이 넘어가며 갈린 한 표로 본다
        if joined and k == "표" and joined[-1][0] == "표" and max(map(cells, joined[-1][1])) == max(map(cells, ls)) and ls[0] != joined[-1][1][0]:
            joined[-1][1] += ls
        else:
            joined.append([k, ls])
    runs = joined
    for r in runs:                               # 한 줄짜리 '표'는 그냥 글이다
        if r[0] == "표" and len(r[1]) < 2:
            r[0] = "글"
    merged = []
    for k, ls in runs:
        if merged and merged[-1][0] == "글" and k == "글":
            merged[-1][1] += ls
        else:
            merged.append([k, list(ls)])
    return merged


INTRO = re.compile(r"같음|같다|다음|아래|현황|결과|정리|비교")
NOTE = re.compile(r"^\s*(?:[-–—○·]\s*)?[※*]")


def split_mixed(title, body):
    """글과 표가 섞인 묶음을, 쓰인 순서대로 여러 장으로 나눈다. → [(종류, 제목, 내용 줄들)] 섞이지 않았으면 None

    표 바로 앞의 짧은 안내 글은 표 위에, 바로 뒤의 ※ 붙임 글은 표 아래에 놓는다.
    """
    if any(CHART.match(l) or PIC.match(l) for l in body):
        return None
    runs = runs_of(body)
    tables = [r for r in runs if r[0] == "표"]
    if not tables or (len(runs) == 1):
        return None
    mark = lambda l: KEEP.sub('', l, 1).strip() if KEEP.match(l) else l.strip()
    out, pend = [], []
    def flush():
        nonlocal pend
        if pend:
            out.append((guess_kind(pend), pend)); pend = []
    i = 0
    while i < len(runs):
        kind, ls = runs[i]
        if kind == "글":
            pend += ls; i += 1; continue
        lead = []
        if pend and len(pend) <= 2 and sum(len(mark(l)) for l in pend) <= 170:
            lead, pend = pend, []
        elif pend and len(mark(pend[-1])) <= 110 and INTRO.search(pend[-1]):
            lead, pend = [pend[-1]], pend[:-1]
        flush()
        foot = []
        if i + 1 < len(runs) and runs[i + 1][0] == "글":
            nxt = runs[i + 1][1]
            if len(nxt) <= 2 and sum(len(mark(l)) for l in nxt) <= 200 and (i + 2 >= len(runs)):
                foot = list(nxt); del nxt[:]                             # 표 뒤에 짧은 글만 남았으면 표 아래에 붙인다
            while nxt and len(foot) < 2 and NOTE.match(nxt[0]) and len(nxt[0]) <= 160:
                foot.append(nxt.pop(0))
        out.append(("표", ls + ["[위] " + mark(l) for l in lead] + ["[아래] " + mark(l) for l in foot]))
        i += 1
    flush()
    return [(k, title if n == 0 else f"{title} ({n + 1})", ls) for n, (k, ls) in enumerate(out)]


def parse_outline(text):
    """붙여넣은 글을 슬라이드 목록으로 바꾼다.

    규칙: 빈 줄마다 새 슬라이드, 묶음의 첫 줄이 제목, 나머지가 내용.
    첫 묶음은 표지, 제목만 있는 묶음은 간지. 글과 표가 섞인 묶음은 쓰인 순서대로 여러 장으로 나눈다.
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
            parts = split_mixed(title, body)
            if parts and len(parts) > 1 or (parts and parts[0][2] != body):
                for k, tt, ls in parts:
                    slides.append(dict(kind=k, title=tt, body="\n".join(ls), _src="\n".join([tt] + ls)))
                continue
            body = [l for l in body if l.strip() != TBL]
            kind = guess_kind(body)
        body = [l for l in body if l.strip() != TBL]
        slides.append(dict(kind=kind, title=title, body="\n".join(body), _src="\n".join([title] + body)))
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
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = docx.Document(path)
    out = []
    for el in d.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p":
            p = Paragraph(el, d)
            for blip in el.iter(qn("a:blip")):
                rid = blip.get(qn("r:embed"))
                part = d.part.related_parts.get(rid) if rid else None
                if part is not None and part.partname.ext.lower() in ("png", "jpg", "jpeg", "gif", "bmp"):
                    out.append("[그림] " + _keep(part.blob, part.partname.ext))
            t = p.text.strip()
            if not t:
                continue
            style = (p.style.name or "") if p.style is not None else ""
            if style.lower().startswith(("heading", "title")) or style.startswith(("제목", "표제")):
                out += ["", t]
            else:
                lv = re.search(r"(\d)\s*$", style) if "list" in style.lower() or "목록" in style else None
                out.append("  " * (int(lv.group(1)) - 1 if lv else 0) + (t if KEEP.match(t) else "- " + t))
        elif tag == "tbl":
            out.append(TBL)
            for row in Table(el, d).rows:
                seen, cells = set(), []
                for c in row.cells:
                    if id(c._tc) not in seen:
                        seen.add(id(c._tc)); cells.append(c.text.strip().replace("\n", " "))
                out.append("\t".join(cells))
    return _tidy(out)


_PICDIR = []


def _keep(blob, ext):
    """문서 속 그림을 임시 폴더에 꺼내 두고 경로를 돌려준다."""
    if not _PICDIR:
        _PICDIR.append(tempfile.mkdtemp(prefix="pptmaker_pic_"))
    path = os.path.join(_PICDIR[0], f"문서그림_{len(os.listdir(_PICDIR[0])) + 1}.{ext.lower()}")
    open(path, "wb").write(blob)
    return path


def _pic_blocks(paths):
    return "".join(f"\n\n문서 속 그림 {i}\n[그림] {p}" for i, p in enumerate(paths[:12], 1))


def read_xlsx(path):
    """엑셀: 시트마다 표 슬라이드 하나 (40줄, 8칸까지)"""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = [os.path.splitext(os.path.basename(path))[0]]
    for ws in wb.worksheets:
        rows = []
        for row in ws.iter_rows(max_row=200, max_col=12, values_only=True):
            cells = ["" if v is None else (f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) and abs(v) >= 1000
                                             else f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)).strip()
                     for v in row]
            while cells and not cells[-1]:
                cells.pop()
            if any(cells):
                rows.append(cells[:8])
            if len(rows) >= 40:
                break
        if rows:
            out += ["", ws.title] + ["\t".join(r) for r in rows]
    wb.close()
    return _tidy(out)


def read_pdf(path):
    from collections import Counter
    from pypdf import PdfReader
    rows = []                                   # (글, 글자 크기)
    for page in PdfReader(path).pages:
        cur = {}                                # 줄 높이 → [글 조각, 가장 큰 글자 크기]
        def visit(text, cm, tm, font, size):
            if not text.strip():
                return
            scale = abs(tm[3]) or abs(tm[0]) or 1
            y = round(tm[5] * (abs(cm[3]) or 1) + cm[5])
            item = cur.setdefault(y, ["", 0.0])
            item[0] += text; item[1] = max(item[1], (size or 0) * scale)
        try:
            plain = page.extract_text(visitor_text=visit) or ""
        except Exception:
            plain = page.extract_text() or ""; cur = {}
        if cur:
            rows += [(v[0].strip(), v[1]) for _, v in sorted(cur.items(), key=lambda kv: -kv[0]) if v[0].strip()]
        else:
            rows += [(l.strip(), 0.0) for l in plain.splitlines() if l.strip()]
    rows = [r for r in rows if not re.fullmatch(r"[-–]?\s*\d{1,3}\s*[-–]?", r[0])]      # 쪽 번호 줄 제외
    if not rows:
        return ""
    sizes = Counter()
    for t, sz in rows:
        sizes[round(sz, 1)] += len(t)
    base = sizes.most_common(1)[0][0]
    if base > 0 and any(sz >= base * 1.15 for _, sz in rows[1:]):
        out = []
        for i, (t, sz) in enumerate(rows):
            if i == 0:
                out.append(t)
            elif sz >= base * 1.15 and len(t) < 60:
                out += ["", t]
            else:
                out.append("- " + t.lstrip("-•·▪ "))
        return _tidy(out)
    return _plain([t for t, _ in rows], short_heads=True)


def read_hwpx(path):
    import xml.etree.ElementTree as ET
    def tag(e):
        return e.tag.rsplit("}", 1)[-1]
    def words(e):
        return "".join(x.text or "" for x in e.iter() if tag(x) == "t").strip()
    out = []
    def walk(e, in_table=False):
        for c in e:
            k = tag(c)
            if k == "tbl":
                out.append(TBL)
                for tr in c.iter():
                    if tag(tr) == "tr":
                        cells = [words(tc).replace("\n", " ") for tc in tr if tag(tc) == "tc"]
                        if any(cells):
                            out.append("\t".join(cells))
            elif k == "p":
                own = "".join(x.text or "" for r in c if tag(r) == "run" for x in r if tag(x) == "t").strip()
                if own:
                    out.append(own)
                walk(c)
            else:
                walk(c)
    with zipfile.ZipFile(path) as z:
        for n in sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n)):
            walk(ET.fromstring(z.read(n)))
        pics = [_keep(z.read(n), n.rsplit(".", 1)[-1]) for n in sorted(z.namelist())
                if n.startswith("BinData/") and n.lower().endswith(IMAGES)][:12]
    return _plain(out) + _pic_blocks(pics)


def read_hwp(path):
    import olefile
    ole = olefile.OleFileIO(path)
    try:
        header = ole.openstream("FileHeader").read()
        packed = bool(header[36] & 1)
        if header[36] & 2:
            raise ValueError("암호가 걸린 한글 파일은 읽을 수 없습니다.")
        if header[36] & 4:
            raise ValueError("배포용(읽기 전용)으로 저장된 한글 파일은 읽을 수 없습니다. 한글에서 일반 문서로 다시 저장해 주세요.")
        secs = sorted((e for e in ole.listdir() if e[0] == "BodyText"), key=lambda e: int(re.sub(r"\D", "", e[1]) or 0))
        out = []
        for e in secs:
            data = ole.openstream(e).read()
            if packed:
                data = zlib.decompress(data, -15)
            table = None            # 표를 읽는 중이면 dict(level, cells={(줄, 칸): 글}, cur)
            i = 0
            def flush():
                nonlocal table
                if table and table["cells"]:
                    nr = max(r for r, _ in table["cells"]) + 1; nc = max(c for _, c in table["cells"]) + 1
                    if nr * nc <= 400:
                        out.append(TBL)
                        for r in range(nr):
                            row = [table["cells"].get((r, c), "").strip() for c in range(nc)]
                            if any(row):
                                out.append("\t".join(row))
                table = None
            while i + 4 <= len(data):
                h = struct.unpack_from("<I", data, i)[0]; i += 4
                tag, level, size = h & 0x3FF, (h >> 10) & 0x3FF, (h >> 20) & 0xFFF
                if size == 0xFFF:
                    size = struct.unpack_from("<I", data, i)[0]; i += 4
                rec = data[i:i + size]; i += size
                if table and level < table["level"]:
                    flush()
                if tag == 77 and table is None:                 # 표
                    table = dict(level=level, cells={}, cur=None)
                elif tag == 72 and table and level == table["level"] and len(rec) >= 12:      # 표의 칸
                    col, row = struct.unpack_from("<HH", rec, 8)
                    table["cur"] = (row, col); table["cells"].setdefault((row, col), "")
                elif tag == 67:                                 # 문단 글자
                    txt = _hwp_text(rec)
                    if table and table["cur"] is not None:
                        table["cells"][table["cur"]] = (table["cells"][table["cur"]] + " " + txt.strip()).strip()
                    else:
                        out.append(txt)
            flush()
        pics = []
        for e in ole.listdir():
            if e[0] == "BinData" and len(e) == 2 and e[1].lower().endswith(IMAGES) and len(pics) < 12:
                blob = ole.openstream(e).read()
                try:
                    blob = zlib.decompress(blob, -15)
                except zlib.error:
                    pass
                pics.append(_keep(blob, e[1].rsplit(".", 1)[-1]))
    finally:
        ole.close()
    return _plain([t for t in (x.strip() for x in out) if t]) + _pic_blocks(pics)


def _hwp_text(raw):
    chars, i, n = [], 0, len(raw) // 2
    u = struct.unpack("<%dH" % n, raw[:n * 2])
    while i < n:
        c = u[i]
        if c >= 32:
            if not 0xE000 <= c <= 0xF8FF:       # 한글 전용 기호(다른 프로그램에서 깨지는 글자)는 뺌
                chars.append(chr(c))
            i += 1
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
    """기존 PPT를 장 순서대로 읽는다. 목록의 단계·굵은 글씨·표·차트·그림(4장까지)·그림 위치·발표자 메모를 살린다."""
    from pptx import Presentation
    prs = Presentation(path)
    tmp = tempfile.mkdtemp(prefix="pptmaker_")
    W_, H_ = prs.slide_width, prs.slide_height
    out = []
    for si, s in enumerate(prs.slides, 1):
        if s._element.get("show") == "0":           # 숨긴 슬라이드는 건너뜀
            continue
        tsh = s.shapes.title
        title = tsh.text_frame.text.strip().replace("\n", " ").replace("\x0b", " ") if tsh is not None and tsh.has_text_frame else ""
        body, pics = [], []
        def para_text(p):
            runs = [r for r in p.runs if r.text]
            if not runs:
                return ""
            bold = [bool(r.font.bold) for r in runs]
            if any(bold) and not all(bold):          # 일부만 굵으면 강조로 옮김
                return "".join(f"**{r.text.strip()}**" + (" " if r.text.endswith(" ") else "") if b and r.text.strip() else r.text for r, b in zip(runs, bold)).strip()
            return "".join(r.text for r in runs).strip()
        def walk(shapes):
            for sh in shapes:
                if sh.shape_type == 6:      # 묶음
                    walk(sh.shapes); continue
                if sh.shape_type == 13:     # 그림
                    try:
                        img = sh.image
                        if img.ext in ("png", "jpg", "jpeg", "gif", "bmp") and sh.width * sh.height > W_ * H_ * 0.04:
                            f = os.path.join(tmp, f"slide{si}_{len(pics) + 1}.{img.ext}")
                            open(f, "wb").write(img.blob); pics.append((f, sh.left + sh.width / 2))
                    except Exception:
                        pass
                    continue
                if getattr(sh, "has_chart", False) and sh.has_chart:
                    try:
                        plot = sh.chart.plots[0]
                        cats = [str(c) for c in plot.categories]
                        sers = [(s2.name or "값", list(s2.values)) for s2 in plot.series]
                        name = type(plot).__name__
                        body.append("[도넛]" if "Doughnut" in name else "[원]" if "Pie" in name else "[꺾은선]" if "Line" in name else "[막대]")
                        body.append("\t".join(["항목"] + [n for n, _ in sers]))
                        for i, c in enumerate(cats):
                            body.append("\t".join([c] + [f"{v[i]:g}" if i < len(v) and v[i] is not None else "" for _, v in sers]))
                    except Exception:
                        pass
                    continue
                if getattr(sh, "has_table", False) and sh.has_table:
                    for r in sh.table.rows:
                        body.append("\t".join(c.text.strip().replace("\n", " ") for c in r.cells))
                    continue
                if sh.has_text_frame and sh != tsh:
                    for p in sh.text_frame.paragraphs:
                        t = para_text(p)
                        if t and not re.fullmatch(r"\d{1,3}", t):
                            body.append("  " * min(2, p.level or 0) + (t if KEEP.match(t) else "- " + t))
        walk(s.shapes)
        if not title and body:
            title = engine_plain(body.pop(0).strip().lstrip("- "))
        text_lines = [l for l in body if not l.startswith("[")]
        if len(pics) == 1 and text_lines and pics[0][1] < W_ / 2:
            body.insert(0, "[그림위치] 왼쪽")
        for f, _ in reversed(pics[:4]):
            body.insert(0, "[그림] " + f)
        if s.has_notes_slide:
            for l in s.notes_slide.notes_text_frame.text.splitlines():
                if l.strip():
                    body.append("메모: " + l.strip())
        if title or body:
            out += ["", title or f"슬라이드 {si}"] + body
    return _tidy(out)


def engine_plain(s):
    return re.sub(r"\*\*(.+?)\*\*", r"\1", s)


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
        elif t == TBL:
            out.append(t)
        elif is_numhead(t) or short:
            out += ["", t]
        elif "\t" in t:
            out.append(t)
        elif KEEP.match(t):
            out.append(t)                       # □ ○ - 같은 기호는 그대로 둔다 (단계 인식에 씀)
        else:
            out.append(t if (i == 1 and not KEEP.match(out[-1])) and len(t) < 30 else "- " + t)
    return _tidy(out)


def engine_mark(t):
    return bool(DASH.match(t))


READERS = {".txt": read_txt, ".md": read_txt, ".docx": read_docx, ".pdf": read_pdf, ".xlsx": read_xlsx, ".xlsm": read_xlsx,
           ".hwpx": read_hwpx, ".hwp": read_hwp, ".pptx": read_pptx}


IMAGES = (".png", ".jpg", ".jpeg", ".bmp", ".gif")


def read_files(paths):
    """여러 파일을 차례로 읽어 하나의 글로 잇는다. 그림 파일은 그림 슬라이드가 된다."""
    parts, errors = [], []
    for p in paths:
        name = os.path.splitext(os.path.basename(p))[0]
        try:
            if p.lower().endswith(IMAGES):
                parts.append(f"{name}\n[그림] {p}")
            else:
                t = read_file(p).strip()
                if t:
                    parts.append(t)
                else:
                    errors.append(f"{os.path.basename(p)}: 글자를 찾지 못했습니다")
        except Exception as e:
            errors.append(f"{os.path.basename(p)}: {e}")
    return "\n\n".join(parts), errors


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
