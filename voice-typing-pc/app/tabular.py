"""엑셀(.xlsx)·CSV에서 '들리는 말 | 바뀌는 말' 두 칸을 읽는다 (추가 프로그램 없이)."""
import csv
import io
import re
import zipfile
import xml.etree.ElementTree as ET

_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_HEAD = re.compile(r"들리는|소리|말하는|발음|바뀌는|표기|약어|원래|고칠|spoken|abbr", re.I)


def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _xlsx_rows(path):
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", _NS):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % _NS["m"])))
        sheets = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        if not sheets:
            return []
        root = ET.fromstring(z.read(sheets[0]))
        rows = []
        for row in root.iter("{%s}row" % _NS["m"]):
            cells = {}
            for c in row.findall("m:c", _NS):
                v = c.find("m:v", _NS)
                kind = c.get("t")
                if kind == "inlineStr":
                    text = "".join(t.text or "" for t in c.iter("{%s}t" % _NS["m"]))
                elif v is None:
                    continue
                elif kind == "s":
                    text = shared[int(v.text)]
                else:
                    text = v.text or ""
                cells[_col(c.get("r", "A1"))] = text
            if cells:
                rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
        return rows


def _csv_rows(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp949"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", "replace")
    sample = text[:2000]
    delim = "\t" if sample.count("\t") > sample.count(",") else ","
    return list(csv.reader(io.StringIO(text), delimiter=delim))


def read_pairs(path):
    """파일에서 (들리는 말, 바뀌는 말) 짝을 읽는다. 첫 줄이 제목이면 건너뛴다."""
    rows = _xlsx_rows(path) if path.lower().endswith((".xlsx", ".xlsm")) else _csv_rows(path)
    out, seen = [], set()
    for i, row in enumerate(rows):
        cells = [str(c).strip() for c in row if str(c).strip()]
        if len(cells) < 2:
            continue
        if i == 0 and (_HEAD.search(cells[0]) or _HEAD.search(cells[1])):
            continue
        pair = (cells[0], cells[1])
        if pair[0] != pair[1] and pair not in seen:
            seen.add(pair)
            out.append([pair[0], pair[1]])
    return out


def read_column(path):
    """첫째 칸(약 이름 등)을 줄마다 읽는다. 제목 줄은 건너뛴다."""
    rows = _xlsx_rows(path) if path.lower().endswith((".xlsx", ".xlsm")) else _csv_rows(path)
    out = []
    for i, row in enumerate(rows):
        cells = [str(c).strip() for c in row if str(c).strip()]
        if not cells:
            continue
        if i == 0 and re.search(r"약품명|제품명|품목명|약 이름|이름", cells[0]):
            continue
        out.extend(cells[:2])   # 상품명·성분명 두 칸까지
    return out


def write_template(path):
    """엑셀에서 바로 열리는 양식 (CSV, 한글이 깨지지 않게 BOM 포함)."""
    rows = [["들리는 말", "바뀌는 말"], ["에이치티엔", "HTN"], ["씨티", "CT"], ["엠알아이", "MRI"],
            ["알오", "R/O"], ["피오", "PO"], ["큐디", "qd"]]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)
