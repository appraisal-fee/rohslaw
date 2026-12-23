# -*- coding: utf-8 -*-
"""환자 정보 저장 전 검사: 주민등록번호·전화번호·등록번호·이름 꼴을 찾아 가린다."""
import re

RULES = [
    ("주민등록번호", re.compile(r"(?<!\d)(\d{6})\s*-\s*[1-8]\d{6}(?!\d)"), lambda m: m.group(1) + "-*******"),
    ("전화번호", re.compile(r"(?<!\d)(01[016789])[-.\s]?\d{3,4}[-.\s]?(\d{4})(?!\d)"), lambda m: f"{m.group(1)}-****-{m.group(2)}"),
    ("등록번호", re.compile(r"((?:등록|환자|병록|차트|수진자)\s*번호\s*[:：]?\s*)\d{5,10}"), lambda m: m.group(1) + "********"),
    ("이름", re.compile(r"((?:환자명?|성명|이름|보호자|수진자)\s*[:：]\s*)([가-힣])[가-힣]{1,3}(?![가-힣])"), lambda m: m.group(1) + m.group(2) + "○○"),
    ("이름", re.compile(r"(?<![가-힣])([가-힣])[가-힣]{1,3}(\s*\((?:남|여|M|F)\s*[/,·]\s*\d{1,3}\s*세?\))"), lambda m: m.group(1) + "○○" + m.group(2)),
]


def find(text):
    """→ [(종류, 찾은 글)]"""
    return [(name, m.group(0)) for name, rx, _ in RULES for m in rx.finditer(text or "")]


def mask(text):
    for _, rx, fn in RULES:
        text = rx.sub(fn, text or "")
    return text


def scan(slides):
    """→ {슬라이드 번호: [(종류, 찾은 글)]}"""
    out = {}
    for i, sl in enumerate(slides):
        hits = find(sl.get("title", "")) + find(sl.get("body", ""))
        if hits:
            out[i] = hits
    return out


# ── 일관 가명 처리: 같은 사람은 모든 장에서 같은 가명으로 바꾼다 (사례의 흐름은 읽히고, 누구인지는 드러나지 않게)
NAMES = [
    ("보호자", re.compile(r"(?:보호자)\s*[:：]\s*([가-힣]{2,4})(?![가-힣])")),
    ("환자", re.compile(r"(?:환자명?|성명|이름|수진자)\s*[:：]\s*([가-힣]{2,4})(?![가-힣])")),
    ("환자", re.compile(r"(?<![가-힣])([가-힣]{2,4})\s*\((?:남|여|M|F)\s*[/,·]\s*\d{1,3}\s*세?\)")),
]
IDS = re.compile(r"(?:등록|환자|병록|차트|수진자)\s*번호\s*[:：]?\s*(\d{5,10})")
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"


def people(slides, extra=()):
    """나오는 차례대로 → [(구분, 실제 이름)]  extra: 따로 넣은 이름들"""
    out, seen = [], set()
    for sl in slides:
        text = sl.get("title", "") + "\n" + sl.get("body", "")
        found = sorted(((m.start(1), kind, m.group(1)) for kind, rx in NAMES for m in rx.finditer(text)))
        for _, kind, name in found:
            if name not in seen:
                seen.add(name); out.append((kind, name))
    for name in extra:
        name = name.strip()
        if len(name) >= 2 and name not in seen:
            seen.add(name); out.append(("환자", name))
    return out


def alias_table(slides, extra=(), known=None):
    """→ {실제 이름이나 번호: 가명}  known: 전에 정한 대응표 (같은 사람은 같은 가명을 이어 쓴다)"""
    table = dict(known or {}); count = {}
    for v in table.values():
        kind = v.split(" ")[0]; count[kind] = count.get(kind, 0) + 1
    def nxt(kind):
        k = count.get(kind, 0); count[kind] = k + 1
        return f"{kind} {LETTERS[k % len(LETTERS)]}" + (str(k // len(LETTERS) + 1) if k >= len(LETTERS) else "")
    for kind, name in people(slides, extra):
        if name not in table:
            table[name] = nxt(kind)
    for sl in slides:
        for m in IDS.finditer(sl.get("title", "") + "\n" + sl.get("body", "")):
            if m.group(1) not in table:
                table[m.group(1)] = nxt("번호").replace("번호 ", "번호-")
    return table


def pseudonymize(slides, table):
    """대응표대로 모든 장의 이름과 번호를 바꾼다. 화면에 나오는 글뿐 아니라 장에 딸린 기록(원문 · 줄이기 전 내용 등)도 함께 바꾼다. → 화면 글에서 바꾼 곳 수"""
    keys = sorted(table, key=len, reverse=True)
    def swap(text):
        c = 0
        for k in keys:
            if k in text:
                if k.isdigit():
                    text, n = re.subn(r"(?<!\d)" + re.escape(k) + r"(?!\d)", table[k], text)
                else:
                    text, n = re.subn(r"(?<![가-힣])" + re.escape(k) + r"(?=(?:님|씨)?(?:께서|에게|한테|으로|은|는|이|가|을|를|의|와|과|도|께|로)?(?![가-힣]))", table[k], text)
                c += n
        return text, c
    def deep(v):
        if isinstance(v, str):
            return swap(v)[0]
        if isinstance(v, list):
            return [deep(x) for x in v]
        if isinstance(v, dict):
            return {k: deep(x) for k, x in v.items()}
        return v
    n = 0
    for sl in slides:
        for f in list(sl):
            if f in ("title", "body") and isinstance(sl[f], str):
                sl[f], c = swap(sl[f]); n += c
            elif f not in ("kind", "_xl", "_xl_dash"):
                sl[f] = deep(sl[f])
    return n
