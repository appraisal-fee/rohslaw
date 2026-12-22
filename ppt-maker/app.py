# -*- coding: utf-8 -*-
"""PPT 자동 만들기 - 화면"""
import json
import os
import sys

from PySide6.QtCore import Qt, QRectF, QPointF, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap, QPolygonF, QTextCursor
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget, QGridLayout, QTreeWidget, QTreeWidgetItem, QHeaderView)

import engine
import outline

APP = "PPT 자동 만들기"
VERSION = "1.1"
FILTER = "읽을 수 있는 파일 (*.txt *.md *.hwp *.hwpx *.docx *.pdf *.pptx);;모든 파일 (*.*)"

HINTS = {
    "표지": "제목 칸: 발표 제목\n내용 1째 줄: 부제 · 2째 줄: 소속 · 3째 줄: 날짜 (숫자 8자리만 넣어도 날짜로 바뀝니다)",
    "간지": "제목 칸: 장 이름\n내용 1째 줄: 짧은 설명 (비워도 됩니다)",
    "목록": "내용 한 줄이 항목 하나입니다.\n항목이 많으면 다음 장으로 자동으로 넘어갑니다.",
    "2단 카드": "카드 제목은 그냥 쓰고, 그 아래 내용은 '-'로 시작합니다.\n카드는 2~4개까지 나란히 놓입니다.",
    "표": "한 줄이 표의 한 줄입니다. 칸은 Tab 또는 | 로 나눕니다.\n첫 줄이 머리줄이 되며, 엑셀에서 복사해 붙여도 됩니다.",
    "그림": "[그림 고르기]로 그림을 넣습니다.\n아래에 줄을 쓰면 그림 옆 설명이 됩니다.",
    "맺음": "제목 칸: 맺음말 (비우면 '감사합니다')\n내용 1째 줄: 덧붙이는 말",
}

GUIDE = """여기에 발표 내용을 붙여넣으세요.

· 빈 줄마다 새 슬라이드가 됩니다.
· 묶음의 첫 줄이 제목, 나머지가 내용입니다.
· 맨 처음 묶음은 표지가 됩니다.

예)
2027년 업무 개선 계획 보고
원무팀
20261222

추진 배경과 방향
- 반복 업무에 드는 시간을 줄임
- 서식과 절차를 하나로 맞춤

한글·워드·PDF·기존 PPT 파일은 [파일 불러오기]를 누르거나 이 창에 끌어다 놓으면 됩니다."""

SELFTEST = """점검용 발표\n원무팀\n20270101\n\n첫 장\n- 내용을 확인합니다. 저장을 확인합니다.\n\n표\n가\t나\n1\t2\n\n감사합니다"""

DEMO = [
    dict(kind="표지", title="발표 제목이 들어갑니다", body="부제 또는 소속\n20270101"),
    dict(kind="목록", title="슬라이드 제목", body="- 첫째 내용이 들어갑니다\n- 둘째 내용이 들어갑니다\n- 셋째 내용이 들어갑니다"),
]

STYLE = """
* { font-family: '맑은 고딕', 'Malgun Gothic', 'Noto Sans CJK KR'; font-size: 10pt; color: #1F2937; }
QMainWindow, QWidget#root { background: #F3F5F9; }
QGroupBox { background: #FFFFFF; border: 1px solid #D9DEE8; border-radius: 10px; margin-top: 14px; padding: 14px 12px 12px 12px; font-weight: bold; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; color: #1E2761; font-size: 11pt; }
QPushButton { background: #FFFFFF; border: 1px solid #C5CCDA; border-radius: 6px; min-height: 30px; padding: 0 12px; font-weight: normal; }
QPushButton:hover { background: #EEF2FB; }
QPushButton:disabled { color: #A8AFBD; background: #F3F5F9; }
QPushButton#primary { background: #1E2761; color: #FFFFFF; border: 1px solid #1E2761; font-weight: bold; min-height: 38px; }
QPushButton#primary:hover { background: #2B3785; }
QPlainTextEdit, QLineEdit, QListWidget, QTreeWidget, QComboBox { background: #FFFFFF; border: 1px solid #C5CCDA; border-radius: 6px; padding: 5px; font-weight: normal; selection-background-color: #1E2761; selection-color: #FFFFFF; }
QLineEdit, QComboBox { min-height: 24px; }
QListWidget::item, QTreeWidget::item { padding: 5px 4px; }
QListWidget::item:selected, QTreeWidget::item:selected { background: #1E2761; color: #FFFFFF; }
QHeaderView::section { background: #EEF2FB; border: none; border-bottom: 1px solid #D9DEE8; padding: 5px 6px; font-weight: bold; color: #374151; }
QLabel { font-weight: normal; }
QLabel#hint { color: #6B7280; font-size: 9pt; }
QLabel#field { color: #374151; font-weight: bold; }
"""


def config_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "PPT자동만들기")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "config.json")


def load_config():
    try:
        return json.load(open(config_path(), encoding="utf-8"))
    except Exception:
        return {}


def save_config(cfg):
    json.dump(cfg, open(config_path(), "w", encoding="utf-8"), ensure_ascii=False)


# ───────────────────────── 미리보기 ─────────────────────────
class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.page = None
        self.note = ""
        self.pix = {}
        self.setMinimumSize(400, 225)

    def heightForWidth(self, w):
        return int(w * 9 / 16)

    def hasHeightForWidth(self):
        return True

    def show_page(self, page, note=""):
        self.page, self.note = page, note
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        k = min(self.width() / engine.W, self.height() / engine.H)
        ox, oy = (self.width() - engine.W * k) / 2, (self.height() - engine.H * k) / 2
        frame = QRectF(ox, oy, engine.W * k, engine.H * k)
        p.setClipRect(frame)
        if self.page is None:
            p.fillRect(frame, QColor("#FFFFFF"))
            p.setPen(QColor("#6B7280"))
            p.drawText(frame, Qt.AlignCenter | Qt.TextWordWrap, self.note)
            return
        p.fillRect(frame, QColor("#" + self.page.bg))
        for o in self.page.ops:
            r = QRectF(ox + o["x"] * k, oy + o["y"] * k, o["w"] * k, o["h"] * k)
            if o["op"] == "box":
                p.setPen(Qt.NoPen); p.setBrush(QColor("#" + o["fill"]))
                if o["kind"] == "oval":
                    p.drawEllipse(r)
                elif o["kind"] == "round":
                    rad = o["radius"] * min(r.width(), r.height())
                    p.drawRoundedRect(r, rad, rad)
                elif o["kind"] == "tri":
                    a, b, c = r.topLeft(), r.bottomLeft(), r.bottomRight()
                    if o["flip"] == "h":
                        a, b, c = r.topRight(), r.bottomRight(), r.bottomLeft()
                    elif o["flip"] == "v":
                        a, b, c = r.bottomLeft(), r.topLeft(), r.topRight()
                    p.drawPolygon(QPolygonF([QPointF(a), QPointF(b), QPointF(c)]))
                else:
                    p.drawRect(r)
            elif o["op"] == "text":
                self._text(p, r, "\n".join(o["lines"]), o["size"], o["color"], o["bold"], o["align"], o["anchor"], k)
            elif o["op"] == "pic":
                pm = self.pix.get(o["path"])
                if pm is None:
                    pm = self.pix[o["path"]] = QPixmap(o["path"])
                p.drawPixmap(r, pm, QRectF(pm.rect()))
            elif o["op"] == "table":
                rows = o["rows"]; nr, nc = len(rows), len(rows[0])
                ch, cw = r.height() / nr, r.width() / nc
                for i in range(nr):
                    fill = o["head_fill"] if i == 0 else (o["fill_a"] if i % 2 else o["fill_b"])
                    p.setPen(Qt.NoPen); p.setBrush(QColor("#" + fill))
                    p.drawRect(QRectF(r.x(), r.y() + ch * i, r.width(), ch))
                    for j in range(nc):
                        cell = QRectF(r.x() + cw * j + 0.18 * k, r.y() + ch * i, cw - 0.36 * k, ch)
                        self._text(p, cell, rows[i][j], o["size"], o["head_color"] if i == 0 else o["color"], i == 0, "l", "m", k)

    def _text(self, p, r, value, size, color, bold, align, anchor, k):
        f = QFont(engine.FONT); f.setPixelSize(max(1, round(size / 72 * k))); f.setBold(bold)
        p.setFont(f); p.setPen(QColor("#" + color))
        flags = Qt.TextWordWrap | {"l": Qt.AlignLeft, "c": Qt.AlignHCenter, "r": Qt.AlignRight}[align] \
            | {"t": Qt.AlignTop, "m": Qt.AlignVCenter, "b": Qt.AlignBottom}[anchor]
        p.drawText(r.adjusted(0, -40, 0, 40) if anchor == "m" else r, flags, value)


class SlideList(QTreeWidget):
    """번호 · 종류 · 제목을 칸에 맞춰 보여 주는 슬라이드 목록"""
    currentRowChanged = Signal(int)

    def __init__(self):
        super().__init__()
        self.setColumnCount(3); self.setHeaderLabels(["번호", "종류", "제목"])
        self.setRootIsDecorated(False); self.setUniformRowHeights(True); self.setAllColumnsShowFocus(True)
        hd = self.header(); hd.setStretchLastSection(True); hd.setSectionsMovable(False)
        hd.setSectionResizeMode(0, QHeaderView.Fixed); hd.setSectionResizeMode(1, QHeaderView.Fixed)
        self.setColumnWidth(0, 48); self.setColumnWidth(1, 84)
        self.currentItemChanged.connect(lambda cur, _: self.currentRowChanged.emit(self.indexOfTopLevelItem(cur) if cur else -1))

    def add_row(self, i, s):
        self.addTopLevelItem(QTreeWidgetItem(self.row_text(i, s)))

    def set_row(self, r, s):
        it = self.topLevelItem(r)
        for c, v in enumerate(self.row_text(r + 1, s)):
            it.setText(c, v)

    @staticmethod
    def row_text(i, s):
        return [f"{i:02d}", s["kind"], s["title"] or "(제목 없음)"]

    def currentRow(self):
        it = self.currentItem()
        return self.indexOfTopLevelItem(it) if it else -1

    def setCurrentRow(self, r):
        self.setCurrentItem(self.topLevelItem(r))


# ───────────────────────── 본 창 ─────────────────────────
class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP} {VERSION}")
        self.resize(1260, 720)
        self.setAcceptDrops(True)
        self.slides = []
        self.pages = []
        self.page_i = 0
        self.template = ""
        self.loading = False
        self.cfg = load_config()

        root = QWidget(objectName="root"); self.setCentralWidget(root)
        row = QHBoxLayout(root); row.setContentsMargins(14, 8, 14, 10); row.setSpacing(12)
        row.addWidget(self._left(), 30); row.addWidget(self._middle(), 34); row.addWidget(self._right(), 36)
        self.statusBar().addPermanentWidget(QLabel("인터넷 없이 동작  ·  개발: 노상엽  "))
        self.statusBar().showMessage("내용을 붙여넣거나 파일을 끌어다 놓으세요.")
        self.refresh_list(); self.rebuild()

    # ── 왼쪽: 내용 넣기
    def _left(self):
        g = QGroupBox("① 내용 넣기"); v = QVBoxLayout(g); v.setSpacing(8)
        h = QHBoxLayout(); h.setSpacing(6)
        b1 = QPushButton("파일 불러오기"); b1.clicked.connect(self.pick_file)
        self.b_ai = QPushButton("자동 정리"); self.b_ai.clicked.connect(self.auto_tidy)
        self.b_ai.setToolTip("긴 문장을 문장마다 항목으로 나누고 '~합니다'를 '~함'으로 바꿉니다. (인터넷을 쓰지 않습니다)")
        b3 = QPushButton("비우기"); b3.clicked.connect(lambda: self.src.clear())
        for b in (b1, self.b_ai, b3):
            h.addWidget(b, 1)
        v.addLayout(h)
        self.src = QPlainTextEdit(); self.src.setPlaceholderText(GUIDE); self.src.setAcceptDrops(False)
        v.addWidget(self.src, 1)
        hint = QLabel("빈 줄마다 새 슬라이드 · 첫 줄이 제목 · '-'로 시작하면 내용", objectName="hint")
        v.addWidget(hint)
        go = QPushButton("슬라이드로 나누기  ▶", objectName="primary"); go.clicked.connect(self.split)
        v.addWidget(go)
        return g

    # ── 가운데: 슬라이드 다듬기
    def _middle(self):
        g = QGroupBox("② 슬라이드 다듬기"); v = QVBoxLayout(g); v.setSpacing(8)
        self.lst = SlideList(); self.lst.currentRowChanged.connect(self.select)
        v.addWidget(self.lst, 4)
        h = QHBoxLayout(); h.setSpacing(6)
        for name, fn in (("위로", lambda: self.move(-1)), ("아래로", lambda: self.move(1)), ("추가", self.add),
                         ("복제", self.clone), ("삭제", self.delete)):
            b = QPushButton(name); b.clicked.connect(fn); h.addWidget(b, 1)
        v.addLayout(h)
        form = QGridLayout(); form.setHorizontalSpacing(8); form.setVerticalSpacing(6); form.setColumnStretch(1, 1)
        self.kind = QComboBox(); self.kind.addItems(engine.KINDS); self.kind.currentTextChanged.connect(self.edited)
        self.b_pic = QPushButton("그림 고르기"); self.b_pic.clicked.connect(self.pick_picture)
        self.title = QLineEdit(); self.title.textEdited.connect(self.edited)
        self.body = QPlainTextEdit(); self.body.textChanged.connect(self.edited); self.body.setTabChangesFocus(False)
        form.addWidget(QLabel("종류", objectName="field"), 0, 0); form.addWidget(self.kind, 0, 1); form.addWidget(self.b_pic, 0, 2)
        form.addWidget(QLabel("제목", objectName="field"), 1, 0); form.addWidget(self.title, 1, 1, 1, 2)
        form.addWidget(QLabel("내용", objectName="field"), 2, 0, Qt.AlignTop); form.addWidget(self.body, 2, 1, 1, 2)
        v.addLayout(form, 5)
        self.hint = QLabel("", objectName="hint"); self.hint.setWordWrap(True); self.hint.setMinimumHeight(34)
        v.addWidget(self.hint)
        return g

    # ── 오른쪽: 디자인 · 저장
    def _right(self):
        g = QGroupBox("③ 디자인 고르기 · 저장"); v = QVBoxLayout(g); v.setSpacing(8)
        self.prev = Preview(); v.addWidget(self.prev, 5)
        h = QHBoxLayout(); h.setSpacing(6)
        b1 = QPushButton("◀ 앞 장"); b1.clicked.connect(lambda: self.flip(-1))
        b2 = QPushButton("뒷 장 ▶"); b2.clicked.connect(lambda: self.flip(1))
        self.pos = QLabel("", alignment=Qt.AlignCenter)
        h.addWidget(b1, 1); h.addWidget(self.pos, 1); h.addWidget(b2, 1)
        v.addLayout(h)
        self.designs = QListWidget()
        for i, t in enumerate(engine.THEMES, 1):
            self.designs.addItem(f"{i:02d}  {t['name']}")
        self.designs.addItem("내 양식  (불러온 파일 없음)")
        self.designs.setCurrentRow(0); self.designs.currentRowChanged.connect(self.design_changed)
        v.addWidget(self.designs, 4)
        b3 = QPushButton("내 양식 불러오기 (.pptx)"); b3.clicked.connect(self.pick_template)
        v.addWidget(b3)
        save = QPushButton("PPT로 저장", objectName="primary"); save.clicked.connect(self.save)
        v.addWidget(save)
        return g

    # ── 내용 넣기
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.load_file(paths[0])

    def pick_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "파일 불러오기", self.cfg.get("dir", ""), FILTER)
        if path:
            self.load_file(path)

    def load_file(self, path):
        if os.path.splitext(path)[1].lower() in (".png", ".jpg", ".jpeg", ".bmp", ".gif"):
            self.add(); self.kind.setCurrentText("그림"); self.body.setPlainText("[그림] " + path)
            return
        try:
            text = outline.read_file(path)
        except Exception as e:
            QMessageBox.warning(self, APP, f"파일을 읽지 못했습니다.\n\n{e}")
            return
        if not text.strip():
            QMessageBox.information(self, APP, "파일에서 글자를 찾지 못했습니다.\n스캔한 그림으로만 된 파일은 글자를 읽을 수 없습니다.")
            return
        self.cfg["dir"] = os.path.dirname(path); save_config(self.cfg)
        self.set_source(text)
        self.split()
        self.statusBar().showMessage(f"불러옴: {os.path.basename(path)}  →  슬라이드 {len(self.slides)}장")

    def set_source(self, text):
        c = self.src.textCursor(); c.select(QTextCursor.Document); c.insertText(text)   # Ctrl+Z로 되돌릴 수 있게

    def split(self):
        text = self.src.toPlainText()
        if not text.strip():
            QMessageBox.information(self, APP, "먼저 왼쪽 칸에 내용을 넣어 주세요.")
            return
        if self.slides and QMessageBox.question(self, APP, "지금 다듬고 있는 슬라이드를 지우고 왼쪽 글로 다시 나눌까요?") != QMessageBox.Yes:
            return
        self.slides = outline.parse_outline(text)
        self.refresh_list(0); self.rebuild()
        self.statusBar().showMessage(f"슬라이드 {len(self.slides)}장으로 나눴습니다.")

    def auto_tidy(self):
        text = self.src.toPlainText()
        if not text.strip():
            QMessageBox.information(self, APP, "먼저 왼쪽 칸에 정리할 내용을 넣어 주세요.")
            return
        self.set_source(outline.tidy_text(text))
        self.statusBar().showMessage("긴 문장을 항목으로 나누고 끝말을 짧게 다듬었습니다. 되돌리려면 왼쪽 칸에서 Ctrl+Z를 누르세요.")
        self.split()

    # ── 슬라이드 목록
    def refresh_list(self, row=None):
        self.loading = True
        self.lst.clear()
        for i, s in enumerate(self.slides, 1):
            self.lst.add_row(i, s)
        self.loading = False
        has = bool(self.slides)
        for w in (self.kind, self.title, self.body):
            w.setEnabled(has)
        if has:
            self.lst.setCurrentRow(min(row or 0, len(self.slides) - 1))
        else:
            self.loading = True; self.title.clear(); self.body.clear(); self.loading = False
            self.hint.setText("왼쪽에서 [슬라이드로 나누기]를 누르거나 [추가]로 한 장씩 만들 수 있습니다.")
            self.b_pic.setEnabled(False)

    def cur(self):
        r = self.lst.currentRow()
        return r if 0 <= r < len(self.slides) else -1

    def select(self, r):
        if self.loading or r < 0 or r >= len(self.slides):
            return
        s = self.slides[r]
        self.loading = True
        self.kind.setCurrentText(s["kind"]); self.title.setText(s["title"]); self.body.setPlainText(s["body"])
        self.loading = False
        self.hint.setText(HINTS[s["kind"]]); self.b_pic.setEnabled(s["kind"] == "그림")
        self.goto_slide(r)

    def edited(self, *_):
        r = self.cur()
        if self.loading or r < 0:
            return
        s = self.slides[r]
        s["kind"], s["title"], s["body"] = self.kind.currentText(), self.title.text(), self.body.toPlainText()
        self.lst.set_row(r, s)
        self.hint.setText(HINTS[s["kind"]]); self.b_pic.setEnabled(s["kind"] == "그림")
        self.rebuild(); self.goto_slide(r)

    def move(self, d):
        r = self.cur(); n = r + d
        if r < 0 or not 0 <= n < len(self.slides):
            return
        self.slides[r], self.slides[n] = self.slides[n], self.slides[r]
        self.refresh_list(n); self.rebuild(); self.goto_slide(n)

    def add(self):
        r = self.cur() + 1 if self.slides else 0
        self.slides.insert(r, dict(kind="목록" if self.slides else "표지", title="", body=""))
        self.refresh_list(r); self.rebuild(); self.goto_slide(r); self.title.setFocus()

    def clone(self):
        r = self.cur()
        if r >= 0:
            self.slides.insert(r + 1, dict(self.slides[r])); self.refresh_list(r + 1); self.rebuild(); self.goto_slide(r + 1)

    def delete(self):
        r = self.cur()
        if r >= 0:
            del self.slides[r]; self.refresh_list(max(0, r - 1)); self.rebuild(); self.goto_slide(max(0, r - 1))

    def pick_picture(self):
        path, _ = QFileDialog.getOpenFileName(self, "그림 고르기", self.cfg.get("dir", ""), "그림 (*.png *.jpg *.jpeg *.bmp *.gif)")
        if not path:
            return
        keep = [l for l in self.body.toPlainText().splitlines() if not engine.PIC.match(l)]
        self.body.setPlainText("\n".join(["[그림] " + path] + keep))

    # ── 디자인 · 미리보기
    def theme(self):
        r = self.designs.currentRow()
        return engine.THEMES[r] if 0 <= r < len(engine.THEMES) else None

    def design_changed(self, r):
        if r == len(engine.THEMES) and not self.template:
            self.pick_template()
            if not self.template:
                self.designs.setCurrentRow(0)
                return
        self.rebuild()

    def pick_template(self):
        path, _ = QFileDialog.getOpenFileName(self, "내 양식 불러오기", self.cfg.get("dir", ""), "파워포인트 (*.pptx)")
        if not path:
            return
        self.template = path
        self.designs.item(len(engine.THEMES)).setText(f"내 양식  {os.path.basename(path)}")
        self.designs.setCurrentRow(len(engine.THEMES)); self.rebuild()

    def rebuild(self):
        t = self.theme()
        if t is None:
            self.pages = []
            self.prev.show_page(None, "내 양식을 쓰면 미리보기는 나오지 않습니다.\n저장한 뒤 파워포인트에서 확인해 주세요.")
            self.pos.setText("")
            return
        try:
            self.pages = engine.build_pages(self.slides or DEMO, t)
        except Exception as e:
            self.pages = []; self.prev.show_page(None, f"미리보기를 그리지 못했습니다.\n{e}")
            return
        self.page_i = min(self.page_i, max(0, len(self.pages) - 1))
        self.show_page()

    def goto_slide(self, r):
        for i, (idx, _) in enumerate(self.pages):
            if idx == r:
                self.page_i = i; break
        self.show_page()

    def flip(self, d):
        if self.pages:
            self.page_i = max(0, min(len(self.pages) - 1, self.page_i + d)); self.show_page()

    def show_page(self):
        if not self.pages:
            return
        self.prev.show_page(self.pages[self.page_i][1])
        self.pos.setText(f"{self.page_i + 1} / {len(self.pages)} 장" + ("" if self.slides else "  (견본)"))

    # ── 저장
    def save(self):
        if not self.slides:
            QMessageBox.information(self, APP, "저장할 슬라이드가 없습니다.\n먼저 내용을 넣고 [슬라이드로 나누기]를 눌러 주세요.")
            return
        name = "".join(c for c in (self.slides[0]["title"] or "발표 자료") if c not in '\\/:*?"<>|').strip() or "발표 자료"
        start = os.path.join(self.cfg.get("out", os.path.expanduser("~")), name + ".pptx")
        path, _ = QFileDialog.getSaveFileName(self, "PPT로 저장", start, "파워포인트 (*.pptx)")
        if not path:
            return
        if not path.lower().endswith(".pptx"):
            path += ".pptx"
        try:
            t = self.theme()
            n = engine.save_pptx(self.slides, t, path) if t else engine.save_with_template(self.slides, self.template, path)
        except PermissionError:
            QMessageBox.warning(self, APP, "저장하지 못했습니다.\n같은 이름의 파일이 파워포인트에 열려 있으면 닫고 다시 저장해 주세요.")
            return
        except Exception as e:
            QMessageBox.warning(self, APP, f"저장하지 못했습니다.\n\n{e}")
            return
        self.cfg["out"] = os.path.dirname(path); save_config(self.cfg)
        self.statusBar().showMessage(f"저장했습니다: {path}  ({n}장)")
        if QMessageBox.question(self, APP, f"{n}장으로 저장했습니다.\n지금 열어 볼까요?") == QMessageBox.Yes and hasattr(os, "startfile"):
            os.startfile(path)


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    w = Main()
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest":   # 빌드한 실행 파일 자가 점검
        import tempfile
        try:
            w.src.setPlainText(SELFTEST)
            w.slides = outline.parse_outline(outline.tidy_text(SELFTEST)); w.refresh_list(0); w.rebuild()
            out = os.path.join(tempfile.mkdtemp(), "selftest.pptx")
            n = sum(engine.save_pptx(w.slides, t, out) for t in engine.THEMES)
            w.show(); app.processEvents(); ok = not w.grab().isNull()
            msg = f"OK 슬라이드 {len(w.slides)}장, 디자인 {len(engine.THEMES)}종 저장 {n}쪽, 화면 {'정상' if ok else '실패'}"
            code = 0 if ok else 1
        except Exception as e:
            msg, code = f"실패: {e!r}", 1
        open(sys.argv[2], "w", encoding="utf-8").write(msg)
        sys.exit(code)
    if len(sys.argv) >= 3 and sys.argv[1] == "--shot":      # 화면 점검용
        if len(sys.argv) >= 4:
            w.src.setPlainText(open(sys.argv[3], encoding="utf-8").read())
            w.slides = outline.parse_outline(w.src.toPlainText()); w.refresh_list(int(sys.argv[4]) if len(sys.argv) > 4 else 0); w.rebuild()
            if len(sys.argv) > 5:
                w.designs.setCurrentRow(int(sys.argv[5]))
            w.goto_slide(w.cur())
        w.show(); app.processEvents(); w.grab().save(sys.argv[2])
        return
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
