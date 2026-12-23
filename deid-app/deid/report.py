"""처리 보고서 PDF (개인정보는 넣지 않는다)."""
from __future__ import annotations

import datetime as dt

import pymupdf

from .config import APP_NAME, APP_VER, DEVELOPER
from .detect import CATEGORIES

FONT = pymupdf.Font("korea")
A4 = pymupdf.paper_rect("a4")
L, R = 56, A4.width - 56


class _Writer:
    def __init__(self):
        self.doc = pymupdf.open()
        self.new_page()

    def new_page(self):
        self.page = self.doc.new_page(width=A4.width, height=A4.height)
        self.page.insert_font(fontname="kr", fontbuffer=FONT.buffer)
        self.y = 60

    def need(self, h):
        if self.y + h > A4.height - 60:
            self.new_page()

    def text(self, x, s, size=10, color=(0.1, 0.1, 0.1)):
        self.page.insert_text((x, self.y), s, fontname="kr", fontsize=size, color=color)

    def fit(self, s, width, size):
        while s and FONT.text_length(s, size) > width:
            s = s[:-2] + "…"
        return s

    def wrap(self, s, width, size):
        """칸 너비에 맞춰 줄을 나눈다"""
        lines, cur = [], ""
        for ch in str(s):
            if FONT.text_length(cur + ch, size) > width and cur:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
        lines.append(cur)
        return lines[:4]

    def table(self, cols, widths, rows, size=9.5):
        rh = 20
        self.need(rh * 2)
        x = L
        self.page.draw_rect(pymupdf.Rect(L, self.y, R, self.y + rh), color=None, fill=(0.91, 0.93, 0.97))
        for c, w in zip(cols, widths):
            self.page.insert_text((x + 6, self.y + 13.5), c, fontname="kr", fontsize=size, color=(0.1, 0.17, 0.35))
            x += w
        self.y += rh
        lh = size * 1.45
        for row in rows:
            cells = [self.wrap(c, w - 12, size) for c, w in zip(row, widths)]
            h = max(rh, int(max(len(c) for c in cells) * lh + 8))
            self.need(h)
            x = L
            for lines, w in zip(cells, widths):
                for k, ln in enumerate(lines):
                    self.page.insert_text((x + 6, self.y + 13.5 + k * lh), ln, fontname="kr", fontsize=size)
                x += w
            self.page.draw_line((L, self.y + h), (R, self.y + h), color=(0.85, 0.85, 0.88), width=0.5)
            self.y += h
        self.y += 14


def make_report(path: str, job: dict):
    w = _Writer()
    p = w.page
    p.draw_rect(pymupdf.Rect(L, 44, R, 46), color=None, fill=(0.12, 0.2, 0.42))
    w.y = 78
    w.text(L, "개인정보 비식별 처리 보고서", 18, (0.12, 0.2, 0.42))
    w.y += 28
    now = job.get("time") or dt.datetime.now()
    info = [
        ("처리 일시", now.strftime("%Y. %m. %d. %H:%M")),
        ("처리 용도", job.get("preset") or "직접 설정"),
        ("처리 파일", f"{len(job['files'])}개"),
        ("가림 표시", job.get("mask_label", "")),
        ("자동 가림(서명·도장·바코드)", "사용" if job.get("visual") else "사용 안 함"),
        ("처리 후 재검사", "사용" if job.get("recheck") else "사용 안 함"),
        ("가명 대응표", "비밀번호로 잠가 따로 저장" if job.get("map_saved") else "저장 안 함"),
        ("제외 지정(가리지 않음)", "{}개 · {}곳".format(*job.get("excluded", (0, 0)))),
    ] + list(job.get("extra", []))
    for k, v in info:
        w.text(L, k, 10, (0.35, 0.38, 0.45))
        w.text(L + 170, w.fit(str(v), R - L - 170, 10), 10)
        w.y += 18
    w.y += 10
    w.text(L, "1. 항목별 처리 방식과 건수", 12, (0.12, 0.2, 0.42))
    w.y += 10
    rows = []
    for c in CATEGORIES:
        cnt = job["counts"].get(c, (0, 0))
        if cnt[0] or c != "기타 단어":
            rows.append((c, job["methods"].get(c, ""), f"{cnt[0]}개", f"{cnt[1]}곳"))
    for k, label in (("stamp", "도장"), ("signature", "서명"), ("barcode", "바코드·QR"), ("manual", "직접 가림")):
        if job["boxes"].get(k):
            rows.append((label, "가림 상자", "-", f"{job['boxes'][k]}곳"))
    w.table(["항목", "처리 방식", "찾은 값", "바꾼 곳"], [150, 140, 90, 103], rows)
    w.need(40)
    w.text(L, "2. 파일별 결과", 12, (0.12, 0.2, 0.42))
    w.y += 10
    frows = []
    for f in job["files"]:
        frows.append((f["name"], f["kind"], f"{f['changed']}곳", f["check"]))
    w.table(["파일 이름", "형식", "바꾼 곳", "재검사"], [230, 70, 70, 113], frows)
    if job.get("guide"):
        from .guideline import GUIDE_NAME, summary

        w.need(60)
        w.text(L, "3. 가이드라인 안전기준 점검", 12, (0.12, 0.2, 0.42))
        w.y += 16
        w.text(L, f"{GUIDE_NAME} · {summary(job['guide'])}", 8.5, (0.35, 0.38, 0.45))
        w.y += 8
        w.table(["점검 항목", "결과", "기준·설명"], [150, 60, 273], [(r[0], r[2], r[3]) for r in job["guide"]], size=8.5)
    w.need(60)
    w.text(L, "※ 이 보고서에는 개인정보 원문을 적지 않았습니다.", 9, (0.4, 0.4, 0.45))
    w.y += 14
    w.text(L, "※ 자동 처리 결과는 담당자가 미리보기로 확인한 뒤 사용해야 합니다.", 9, (0.4, 0.4, 0.45))
    w.y += 40
    w.need(40)
    w.text(L, "확인자:                              (서명)", 10)
    for i, pg in enumerate(w.doc):
        pg.insert_text((L, A4.height - 30), f"{APP_NAME} {APP_VER} · 개발자 {DEVELOPER}", fontname="kr",
                       fontsize=8, color=(0.55, 0.55, 0.6))
        pg.insert_text((R - 40, A4.height - 30), f"{i + 1} / {len(w.doc)}", fontname="kr", fontsize=8,
                       color=(0.55, 0.55, 0.6))
    w.doc.set_metadata({"title": "개인정보 비식별 처리 보고서", "creator": APP_NAME})
    w.doc.save(path, garbage=3, deflate=True)
