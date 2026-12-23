"""의무기록 비식별 도우미 화면."""
from __future__ import annotations

import datetime as dt
import html
import os
import re
import sys
import traceback

from PIL import Image
from PySide6.QtCore import QObject, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QIcon, QImage, QKeySequence, QPen, QPixmap, QShortcut
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QFileDialog, QFrame, QGraphicsRectItem, QGraphicsScene, QGraphicsView, QGridLayout, QGroupBox,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QScrollArea, QSizePolicy, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QTextEdit, QToolButton, QVBoxLayout, QWidget,
)

from . import audit, engine, guideline, ner, ocr, report, secure, shell
from . import handlers as H
from .config import APP_NAME, APP_VER, DEVELOPER, MASK_COLORS, RULE_VER, Settings, app_dir
from .detect import (CATEGORIES, NAME_CATS, OFF_REASONS, ner_items, NAME_STYLES, VISUAL_KINDS, Collector, age_band, build_mapping,
                     compact, default_method, find_spans, methods_for, replace_text)
from .handlers import SUPPORTED, VBox, cleanup_tmp, draw_on_image, load_mark, session_tmp

NAVY = "#1E3A6E"
SERVER_NAME = "deid_medical_record_single_instance"

QSS = f"""
* {{ font-family: 'Malgun Gothic', '맑은 고딕', sans-serif; font-size: 10pt; color: #1F2430; }}
QMainWindow, QDialog {{ background: #F4F6FA; }}
#Header {{ background: {NAVY}; }}
#Header QLabel {{ color: white; }}
#Title {{ font-size: 15pt; font-weight: bold; }}
#Sub {{ color: #C9D4EA; font-size: 9pt; }}
QGroupBox {{ background: white; border: 1px solid #DDE2EC; border-radius: 8px; margin-top: 14px; padding: 12px 10px 10px 10px; font-weight: bold; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; color: {NAVY}; }}
QPushButton {{ background: white; border: 1px solid #C8D0E0; border-radius: 6px; padding: 5px 12px; min-height: 22px; }}
QPushButton:hover {{ background: #EEF2FA; border-color: {NAVY}; }}
QPushButton:disabled {{ color: #A0A6B2; background: #F2F3F6; }}
QPushButton#Primary {{ background: {NAVY}; color: white; border: none; font-weight: bold; padding: 8px 22px; }}
QPushButton#Primary:hover {{ background: #28498A; }}
QPushButton#Primary:disabled {{ background: #9AA8C4; }}
QPushButton#HeadBtn {{ background: transparent; color: white; border: 1px solid #5470A6; }}
QPushButton#HeadBtn:hover {{ background: #28498A; }}
QComboBox, QLineEdit {{ background: white; border: 1px solid #C8D0E0; border-radius: 5px; padding: 3px 6px; min-height: 22px; }}
QComboBox:focus, QLineEdit:focus {{ border-color: {NAVY}; }}
QListWidget, QTableWidget, QPlainTextEdit, QTextEdit, QGraphicsView {{ background: white; border: 1px solid #DDE2EC; border-radius: 6px; }}
QHeaderView::section {{ background: #EEF2FA; color: {NAVY}; border: none; border-bottom: 1px solid #DDE2EC; padding: 5px; font-weight: bold; }}
QTableWidget {{ gridline-color: #EEF0F4; selection-background-color: #DCE5F7; selection-color: #1F2430; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: #E6EAF2; padding: 7px 18px; margin-right: 2px; border-top-left-radius: 6px; border-top-right-radius: 6px; }}
QTabBar::tab:selected {{ background: white; color: {NAVY}; font-weight: bold; }}
QProgressBar {{ border: 1px solid #DDE2EC; border-radius: 5px; background: white; text-align: center; height: 16px; }}
QProgressBar::chunk {{ background: {NAVY}; border-radius: 4px; }}
#Footer {{ color: #8A90A0; font-size: 8.5pt; }}
#Hint {{ color: #6A7080; font-size: 9pt; }}
"""


def safe_name(name: str) -> str:
    """파일 이름에 쓸 수 없는 글자를 정리한다."""
    for ch in '<>:"/\\|?*[]()':
        name = name.replace(ch, "")
    return name.replace("●", "O").strip(" .") or "파일"


def page_title(vp) -> str:
    if vp.skipped:
        return vp.label
    tag = "" if vp.kind == "의무기록" else f" · {vp.kind}"
    off = "" if vp.target else " (그대로)"
    return f"{vp.label}{tag}{off}"


def words_in_rect(d, vp, rect) -> str:
    """고른 자리 안의 글자(줄 순서대로)"""
    x0, y0, x1, y1 = rect
    lines = vp.lines
    if not lines and vp.src[0] == "pdf" and vp.text_page:
        lines = H._pdf_word_lines(d.doc[vp.src[1]])
    out = []
    for ln in lines:
        ws = [w for w, r in ln if r[0] < x1 and r[2] > x0 and r[1] < y1 and r[3] > y0]
        if ws:
            out.append(" ".join(ws))
    return " ".join(out).strip()


def parse_pages(text: str):
    """'1-5, 8, 10-12' → [0,1,2,3,4,7,9,10,11]. 비우면 [] (모든 쪽). 알아볼 수 없으면 None"""
    out = set()
    for part in re.split(r"[,\s]+", text.strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d+)(?:[-~](\d+))?", part)
        if not m:
            return None
        a = int(m.group(1))
        b = int(m.group(2) or a)
        if a < 1 or b < a or b - a > 5000:
            return None
        out.update(range(a - 1, b))
    return sorted(out)


def pages_to_text(sel) -> str:
    if not sel:
        return ""
    sel = sorted(sel)
    parts, start, prev = [], sel[0], sel[0]
    for x in sel[1:] + [None]:
        if x is not None and x == prev + 1:
            prev = x
            continue
        parts.append(f"{start + 1}" if start == prev else f"{start + 1}-{prev + 1}")
        if x is not None:
            start = prev = x
    return ", ".join(parts)


def fit_to_screen(win, w: int, h: int):
    """창을 원하는 크기로 하되, 쓸 수 있는 화면(작업 표시줄 제외)을 넘지 않게 줄인다."""
    scr = win.screen() if hasattr(win, "screen") and win.screen() else QApplication.primaryScreen()
    if scr is None:
        win.resize(w, h)
        return
    a = scr.availableGeometry()
    win.resize(min(w, a.width() - 16), min(h, a.height() - 48))


def blur_regions(img: Image.Image, rects, zoom: float) -> Image.Image:
    """미리보기 원본에서 개인정보 자리만 알아볼 수 없게 흐린다(화면 캡처·어깨너머 노출 줄이기)"""
    from PIL import ImageFilter

    if not rects:
        return img
    out = img.copy()
    W, H = out.size
    for r in rects:
        x0, y0 = max(0, int(r[0] * zoom) - 2), max(0, int(r[1] * zoom) - 2)
        x1, y1 = min(W, int(r[2] * zoom) + 2), min(H, int(r[3] * zoom) + 2)
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        piece = out.crop((x0, y0, x1, y1))
        k = max(3, (y1 - y0) // 3)
        small = piece.resize((max(1, (x1 - x0) // k), max(1, (y1 - y0) // k)), Image.BILINEAR)
        piece = small.resize(piece.size, Image.NEAREST).filter(ImageFilter.GaussianBlur(max(1.5, k / 2)))
        out.paste(piece, (x0, y0))
    return out


def pil_to_qpixmap(im: Image.Image) -> QPixmap:
    im = im.convert("RGB")
    data = im.tobytes("raw", "RGB")
    qimg = QImage(data, im.width, im.height, im.width * 3, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


# ── 작업 실행기 ─────────────────────────────────────
class Worker(QObject):
    progress = Signal(str, int, int)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn(self.progress.emit))
        except Exception as e:  # noqa: BLE001
            self.failed.emit(f"{e}\n\n{traceback.format_exc()}")


# ── 미리보기 ────────────────────────────────────────
COLORS = {
    "hit": QColor(37, 99, 235),
    "stamp": QColor(220, 38, 38),
    "signature": QColor(217, 119, 6),
    "barcode": QColor(124, 58, 237),
    "manual": QColor(16, 150, 72),
}


class BoxItem(QGraphicsRectItem):
    def __init__(self, rect, box: VBox | None, kind: str):
        super().__init__(rect)
        self.box = box
        self.kind = kind
        self.refresh()

    def refresh(self):
        c = COLORS.get(self.kind, COLORS["hit"])
        on = self.box.enabled if self.box else True
        pen = QPen(c if on else QColor(150, 150, 150), 2, Qt.SolidLine if on else Qt.DashLine)
        self.setPen(pen)
        fill = QColor(c)
        fill.setAlpha(55 if on else 0)
        self.setBrush(QBrush(fill))


class PageView(QGraphicsView):
    changed = Signal()
    zoomRequested = Signal(float, float)  # 원래 단위 좌표
    teachRequested = Signal(tuple)  # Shift+끌기로 고른 자리(원래 단위)
    boxDrawn = Signal(object)  # 직접 그린 가림 상자(VBox)

    def __init__(self, editable: bool):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(self.renderHints())
        self.editable = editable
        self.vpage = None
        self.zoom = 1.0
        self._start = None
        self._rubber = None
        self.setDragMode(QGraphicsView.NoDrag)

    def show_page(self, pixmap: QPixmap, vpage, zoom, hits, overlays: bool):
        sc = self.scene()
        sc.clear()
        self.vpage, self.zoom = vpage, zoom
        sc.addPixmap(pixmap)
        sc.setSceneRect(QRectF(pixmap.rect()))
        if overlays:
            for h in hits:
                r = QRectF(h.rect[0] * zoom, h.rect[1] * zoom, (h.rect[2] - h.rect[0]) * zoom, (h.rect[3] - h.rect[1]) * zoom)
                it = BoxItem(r, None, "hit")
                it.setToolTip(f"→ {h.rep}")
                sc.addItem(it)
            for b in vpage.boxes:
                r = QRectF(b.rect[0] * zoom, b.rect[1] * zoom, (b.rect[2] - b.rect[0]) * zoom, (b.rect[3] - b.rect[1]) * zoom)
                it = BoxItem(r, b, b.kind)
                it.setToolTip(VISUAL_KINDS.get(b.kind, "") + (" · 누르면 켜기/끄기" if b.kind != "manual" else " · 오른쪽 클릭으로 지우기"))
                sc.addItem(it)
        msg = None
        if getattr(vpage, "skipped", False):
            msg = "인식하지 않은 쪽 · [이 쪽 인식]을 누르면 찾습니다"
        elif not getattr(vpage, "target", True):
            msg = f"{vpage.kind}로 보여 그대로 둡니다 · [이 쪽 가림]으로 켤 수 있음"
        if msg:
            t = sc.addText(msg)
            t.setTextWidth(max(sc.sceneRect().width() - 40, 120))
            t.setDefaultTextColor(QColor(NAVY))
            t.setPos(10, 10)
            bg = sc.addRect(t.boundingRect().adjusted(-6, -2, 6, 2).translated(10, 10), QPen(QColor(NAVY)), QBrush(QColor(255, 248, 220)))
            bg.setZValue(1)
            t.setZValue(2)

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
            self.scale(f, f)
        else:
            super().wheelEvent(e)

    def _item_at(self, pos):
        for it in self.items(pos):
            if isinstance(it, BoxItem) and it.box is not None:
                return it
        return None

    def mousePressEvent(self, e):
        if not self.vpage:
            return super().mousePressEvent(e)
        it = self._item_at(e.position().toPoint()) if self.editable else None
        if e.button() == Qt.RightButton:
            if it and it.box.kind == "manual":
                self.vpage.boxes.remove(it.box)
                self.changed.emit()
            else:  # 빈 곳 오른쪽 클릭 → 그 자리를 크게 보기
                p = self.mapToScene(e.position().toPoint())
                self.zoomRequested.emit(p.x() / self.zoom, p.y() / self.zoom)
            return
        if not self.editable:
            return super().mousePressEvent(e)
        if e.button() == Qt.LeftButton:
            self._start = self.mapToScene(e.position().toPoint())
            self._clicked = it
            self._teach = bool(e.modifiers() & Qt.ShiftModifier)
            self._rubber = QGraphicsRectItem(QRectF(self._start, self._start))
            self._rubber.setPen(QPen(QColor(NAVY) if self._teach else COLORS["manual"], 2, Qt.DashLine))
            self.scene().addItem(self._rubber)

    def mouseMoveEvent(self, e):
        if self._rubber is not None:
            p = self.mapToScene(e.position().toPoint())
            self._rubber.setRect(QRectF(self._start, p).normalized())
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._rubber is None:
            return super().mouseReleaseEvent(e)
        r = self._rubber.rect()
        self.scene().removeItem(self._rubber)
        self._rubber = None
        if r.width() < 6 and r.height() < 6:
            if self._clicked is not None:
                self._clicked.box.enabled = not self._clicked.box.enabled
                self.changed.emit()
            return
        z = self.zoom
        rect = (r.left() / z, r.top() / z, r.right() / z, r.bottom() / z)
        if getattr(self, "_teach", False):
            self.teachRequested.emit(rect)
            return
        box = VBox("manual", rect)
        self.vpage.boxes.append(box)
        self.changed.emit()
        self.boxDrawn.emit(box)


class ZoomDialog(QDialog):
    """오른쪽 클릭한 자리를 크게 보여 준다. 여기서도 끌어서 가릴 수 있다."""

    def __init__(self, parent, doc, vp, cx, cy, mapping, mask_rgb, mark):
        super().__init__(parent)
        self.setWindowTitle(f"크게 보기 — {doc.name} · {vp.label}")
        fit_to_screen(self, 1180, 880)
        self.doc, self.vp, self.mapping, self.mask_rgb, self.mark = doc, vp, mapping, mask_rgb, mark
        lay = QVBoxLayout(self)
        bar = QHBoxLayout()
        hint = QLabel("끌어서 상자를 그리면 가려집니다 · 자동 상자는 눌러서 켜고 끄기 · 직접 그린 상자는 오른쪽 클릭으로 지우기 · Ctrl+휠로 더 확대")
        hint.setObjectName("Hint")
        bar.addWidget(hint, 1)
        self.show_res = QCheckBox("결과로 보기")
        self.show_res.toggled.connect(lambda *_: self.redraw(keep=True))
        bar.addWidget(self.show_res)
        for text, f in (("－", 1 / 1.25), ("＋", 1.25)):
            b = QPushButton(text)
            b.setFixedWidth(40)
            b.clicked.connect(lambda _=False, f=f: self.view.scale(f, f))
            bar.addWidget(b)
        close = QPushButton("닫기")
        close.clicked.connect(self.accept)
        bar.addWidget(close)
        lay.addLayout(bar)
        self.view = PageView(True)
        self.view.changed.connect(lambda: self.redraw(keep=True))
        lay.addWidget(self.view, 1)
        # 원래 너비의 약 3배(최대 3600픽셀)로 그린다
        self.z = min(3600 / max(vp.native_size[0], 1), 3.0 if vp.src[0] == "pdf" else 2.0)
        self.z = max(self.z, 1.0)
        self.img = vp.render(self.z)
        self.redraw()
        self.view.centerOn(cx * self.z, cy * self.z)

    def redraw(self, keep=False):
        center = self.view.mapToScene(self.view.viewport().rect().center()) if keep else None
        hits = self.vp.hits(self.mapping)
        if self.show_res.isChecked():
            img = draw_on_image(self.img, hits, self.vp.boxes, self.z, self.mask_rgb, self.mark)
            self.view.show_page(pil_to_qpixmap(img), self.vp, self.z, [], False)
        else:
            self.view.show_page(pil_to_qpixmap(self.img), self.vp, self.z, hits, True)
        if center is not None:
            self.view.centerOn(center)


# ── 대화상자 ────────────────────────────────────────
class WordBookDialog(QDialog):
    def __init__(self, parent, settings: Settings):
        super().__init__(parent)
        self.setWindowTitle("단어장 — 늘 가릴 단어")
        fit_to_screen(self, 640, 440)
        self.s = settings
        lay = QVBoxLayout(self)
        g1 = QGroupBox("늘 가릴 단어")
        v1 = QVBoxLayout(g1)
        v1.addWidget(self._hint("파일에 이 단어가 나오면 항상 가립니다. (예: 자주 나오는 환자·보호자 이름)"))
        self.t1 = QTableWidget(0, 2)
        self.t1.setHorizontalHeaderLabels(["항목", "단어"])
        self.t1.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.t1.setColumnWidth(0, 130)
        self.t1.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.t1.verticalHeader().hide()
        self.t1.setSelectionBehavior(QAbstractItemView.SelectRows)
        for cat, w in settings["always_words"]:
            self._add1(cat, w)
        v1.addWidget(self.t1)
        r1 = QHBoxLayout()
        self.cat = QComboBox()
        self.cat.addItems(CATEGORIES)
        self.cat.setFixedWidth(130)
        self.w1 = QLineEdit()
        self.w1.setPlaceholderText("단어 입력")
        b_add = QPushButton("추가")
        b_del = QPushButton("선택 지우기")
        b_add.clicked.connect(lambda: (self._add1(self.cat.currentText(), self.w1.text().strip()), self.w1.clear()))
        self.w1.returnPressed.connect(b_add.click)
        b_del.clicked.connect(lambda: [self.t1.removeRow(r) for r in sorted({i.row() for i in self.t1.selectedIndexes()}, reverse=True)])
        for w in (self.cat, self.w1, b_add, b_del):
            r1.addWidget(w)
        v1.addLayout(r1)
        lay.addWidget(g1)

        lay.addWidget(self._hint("가리지 않을 정보(의료진 이름, 병원 대표번호·주소 등)는 위쪽 [제외 대상]에서 등록합니다."))
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("저장")
        bb.button(QDialogButtonBox.Cancel).setText("닫기")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _hint(self, t):
        lb = QLabel(t)
        lb.setObjectName("Hint")
        lb.setWordWrap(True)
        return lb

    def _add1(self, cat, w):
        if not w:
            return
        r = self.t1.rowCount()
        self.t1.insertRow(r)
        self.t1.setItem(r, 0, QTableWidgetItem(cat))
        self.t1.setItem(r, 1, QTableWidgetItem(w))

    def accept(self):
        self.s["always_words"] = [[self.t1.item(r, 0).text(), self.t1.item(r, 1).text()] for r in range(self.t1.rowCount())]
        self.s.save()
        super().accept()


EXCL_CATS = ["전체"] + CATEGORIES


class ExclusionDialog(QDialog):
    """제외 대상(가리지 않을 정보)을 미리 등록한다."""

    def __init__(self, parent, settings: Settings):
        super().__init__(parent)
        self.setWindowTitle("제외 대상 — 가리지 않을 정보")
        fit_to_screen(self, 760, 560)
        self.s = settings
        lay = QVBoxLayout(self)
        g = QGroupBox("늘 제외할 정보")
        v = QVBoxLayout(g)
        hint = QLabel("여기 등록한 정보는 개인정보로 잡혀도 가리지 않고 [제외 목록]에 따로 모아 보여 줍니다.\n"
                      "값의 일부만 적어도 됩니다. 예) 032-340-  → 병원 번호 모두 / 소사로 327 → 병원 주소 / 의료진 이름")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        v.addWidget(hint)
        self.t = QTableWidget(0, 3)
        self.t.setHorizontalHeaderLabels(["항목", "값 (일부만 적어도 됨)", "메모"])
        hh = self.t.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed)
        self.t.setColumnWidth(0, 120)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Fixed)
        self.t.setColumnWidth(2, 200)
        self.t.verticalHeader().hide()
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        for e in settings["exclusions"]:
            self._add(e[0], e[1], e[2] if len(e) > 2 else "")
        v.addWidget(self.t)
        r = QHBoxLayout()
        self.cat = QComboBox()
        self.cat.addItems(EXCL_CATS)
        self.cat.setFixedWidth(120)
        self.val = QLineEdit()
        self.val.setPlaceholderText("제외할 값 (예: 032-340-, 의사 이름)")
        self.note = QLineEdit()
        self.note.setPlaceholderText("메모 (예: 병원 대표번호)")
        self.note.setFixedWidth(200)
        b_add = QPushButton("추가")
        b_del = QPushButton("선택 지우기")
        b_add.clicked.connect(self._add_from_inputs)
        self.val.returnPressed.connect(b_add.click)
        self.note.returnPressed.connect(b_add.click)
        b_del.clicked.connect(lambda: [self.t.removeRow(x) for x in sorted({i.row() for i in self.t.selectedIndexes()}, reverse=True)])
        for w in (self.cat, self.val, self.note, b_add, b_del):
            r.addWidget(w)
        v.addLayout(r)
        lay.addWidget(g)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("저장")
        bb.button(QDialogButtonBox.Cancel).setText("닫기")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _add_from_inputs(self):
        if self.val.text().strip():
            self._add(self.cat.currentText(), self.val.text().strip(), self.note.text().strip())
            self.val.clear()
            self.note.clear()
            self.val.setFocus()

    def _add(self, cat, val, note):
        r = self.t.rowCount()
        self.t.insertRow(r)
        cb = QComboBox()
        cb.addItems(EXCL_CATS)
        cb.setCurrentText(cat if cat in EXCL_CATS else "전체")
        self.t.setCellWidget(r, 0, cb)
        self.t.setItem(r, 1, QTableWidgetItem(val))
        self.t.setItem(r, 2, QTableWidgetItem(note))

    def accept(self):
        rows = []
        for r in range(self.t.rowCount()):
            val = (self.t.item(r, 1).text() if self.t.item(r, 1) else "").strip()
            if val:
                note = self.t.item(r, 2).text().strip() if self.t.item(r, 2) else ""
                rows.append([self.t.cellWidget(r, 0).currentText(), val, note])
        self.s["exclusions"] = rows
        self.s.save()
        super().accept()


SHAPES = ["이름", "번호", "날짜", "줄 끝까지"]


class RulesDialog(QDialog):
    """사용자가 가르친 규칙: '이름표' 다음에 오는 값을 찾아 가린다."""

    def __init__(self, parent, settings: Settings):
        super().__init__(parent)
        self.setWindowTitle("학습 규칙 — 이름표 다음 값 찾기")
        fit_to_screen(self, 780, 520)
        self.s = settings
        lay = QVBoxLayout(self)
        hint = QLabel("서식의 이름표(예: 수진자성명, Pt Name, 보호자 연락처)를 등록하면, 그 다음에 오는 값을 찾아 가립니다.\n"
                      "미리보기에서 Shift를 누른 채 이름표와 값을 함께 끌어 고르면 여기에 자동으로 추가됩니다.")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.t = QTableWidget(0, 4)
        self.t.setHorizontalHeaderLabels(["이름표", "항목", "값 모양", "메모"])
        hh = self.t.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for i, w in ((1, 130), (2, 110), (3, 180)):
            hh.setSectionResizeMode(i, QHeaderView.Fixed)
            self.t.setColumnWidth(i, w)
        self.t.verticalHeader().hide()
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        for r in settings.data.get("label_rules", []):
            self._add(*(list(r) + ["", "", "", ""])[:4])
        lay.addWidget(self.t)
        row = QHBoxLayout()
        b_add = QPushButton("빈 줄 추가")
        b_add.clicked.connect(lambda: self._add("", "환자 이름", "이름", ""))
        b_del = QPushButton("선택 지우기")
        b_del.clicked.connect(lambda: [self.t.removeRow(x) for x in sorted({i.row() for i in self.t.selectedIndexes()}, reverse=True)])
        row.addWidget(b_add)
        row.addWidget(b_del)
        row.addStretch(1)
        lay.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("저장")
        bb.button(QDialogButtonBox.Cancel).setText("닫기")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _add(self, label, cat, shape, note):
        r = self.t.rowCount()
        self.t.insertRow(r)
        self.t.setItem(r, 0, QTableWidgetItem(label))
        cb = QComboBox()
        cb.addItems(CATEGORIES)
        cb.setCurrentText(cat if cat in CATEGORIES else "환자 이름")
        self.t.setCellWidget(r, 1, cb)
        sb = QComboBox()
        sb.addItems(SHAPES)
        sb.setCurrentText(shape if shape in SHAPES else "줄 끝까지")
        self.t.setCellWidget(r, 2, sb)
        self.t.setItem(r, 3, QTableWidgetItem(note))

    def accept(self):
        rows = []
        for r in range(self.t.rowCount()):
            lab = (self.t.item(r, 0).text() if self.t.item(r, 0) else "").strip()
            if lab:
                note = self.t.item(r, 3).text().strip() if self.t.item(r, 3) else ""
                rows.append([lab, self.t.cellWidget(r, 1).currentText(), self.t.cellWidget(r, 2).currentText(), note])
        self.s["label_rules"] = rows
        self.s.save()
        super().accept()


def guess_shape(value: str) -> str:
    v = value.strip()
    if re.fullmatch(r"[가-힣]{2,4}|[A-Za-z ,]+", v):
        return "이름"
    if re.search(r"(19|20)\d{2}\s*[./\-년]", v) or re.fullmatch(r"(19|20)\d{6}", v):
        return "날짜"
    if re.fullmatch(r"[A-Za-z]{0,3}[\d\-]+", v):
        return "번호"
    return "줄 끝까지"


def ask_teach(parent, words: str):
    """Shift+끌기로 고른 글에서 이름표와 값을 정한다 → (이름표, 값, 항목, 모양, 규칙 저장 여부) 또는 None"""
    toks = words.split()
    label, value = "", words
    if len(toks) >= 2:
        m = re.match(r"^(.*?[:：])\s*(.+)$", words)
        if m:
            label, value = m.group(1).rstrip(":： "), m.group(2)
        else:
            label, value = " ".join(toks[:-1]), toks[-1]
    d = QDialog(parent)
    d.setWindowTitle("가르치기 — 이름표와 값")
    g = QGridLayout(d)
    g.setColumnMinimumWidth(0, 90)
    g.addWidget(QLabel(f"고른 글: {words[:80]}"), 0, 0, 1, 2)
    e_lab, e_val = QLineEdit(label), QLineEdit(value)
    e_lab.setPlaceholderText("이름표 (예: 수진자성명)")
    cat = QComboBox()
    cat.addItems(CATEGORIES)
    shape = QComboBox()
    shape.addItems(SHAPES)
    shape.setCurrentText(guess_shape(value))
    cat.setCurrentText({"이름": "환자 이름", "번호": "등록번호", "날짜": "날짜"}.get(shape.currentText(), "기타 단어"))
    for i, (t, w) in enumerate((("이름표", e_lab), ("가릴 값", e_val), ("항목", cat), ("값 모양", shape))):
        g.addWidget(QLabel(t), i + 1, 0)
        g.addWidget(w, i + 1, 1)
    keep = QCheckBox("규칙으로 저장 (다음부터 같은 이름표 뒤의 값을 자동으로 찾음)")
    keep.setChecked(True)
    g.addWidget(keep, 5, 1)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText("가리기")
    bb.button(QDialogButtonBox.Cancel).setText("취소")
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    g.addWidget(bb, 6, 0, 1, 2)
    d.resize(520, 0)
    if d.exec() != QDialog.Accepted or not e_val.text().strip():
        return None
    return e_lab.text().strip(), e_val.text().strip(), cat.currentText(), shape.currentText(), keep.isChecked()


def ask_exclude(parent, n: int):
    """선택한 n개를 제외할 방식을 묻는다 → (구분, 메모) 또는 None"""
    d = QDialog(parent)
    d.setWindowTitle("제외 대상으로 지정")
    g = QGridLayout(d)
    g.setColumnMinimumWidth(0, 90)
    g.addWidget(QLabel(f"고른 {n}개를 가리지 않고 제외 목록으로 옮깁니다."), 0, 0, 1, 2)
    r1 = QRadioButton("이번 작업에서만 제외")
    r2 = QRadioButton("늘 제외 (제외 대상에 저장해 다음에도 자동 제외)")
    r1.setChecked(True)
    grp = QButtonGroup(d)
    grp.addButton(r1)
    grp.addButton(r2)
    g.addWidget(QLabel("구분"), 1, 0)
    g.addWidget(r1, 1, 1)
    g.addWidget(r2, 2, 1)
    g.addWidget(QLabel("메모"), 3, 0)
    note = QLineEdit()
    note.setPlaceholderText("제외 사유 (예: 담당 의사, 병원 대표번호)")
    g.addWidget(note, 3, 1)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText("제외")
    bb.button(QDialogButtonBox.Cancel).setText("취소")
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    g.addWidget(bb, 4, 0, 1, 2)
    d.resize(470, 0)
    if d.exec() != QDialog.Accepted:
        return None
    return ("늘 제외" if r2.isChecked() else "이번만"), note.text().strip()


class SettingsDialog(QDialog):
    def __init__(self, parent, settings: Settings):
        super().__init__(parent)
        self.setWindowTitle("설정")
        fit_to_screen(self, 660, 700)
        self.s = settings
        outer = QVBoxLayout(self)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 6, 0)
        sc.setWidget(inner)
        outer.addWidget(sc, 1)
        g = QGroupBox("처리")
        grid = QGridLayout(g)
        grid.setColumnMinimumWidth(0, 120)
        grid.setColumnStretch(1, 1)
        grid.addWidget(self._lab("글자 인식"), 1, 0)
        self.force = QCheckBox("글자가 있는 PDF도 스캔본처럼 글자 인식으로 처리")
        self.force.setChecked(settings["force_ocr"])
        grid.addWidget(self.force, 1, 1)
        st = "사용 가능 (윈도우 내장, 인터넷 연결 없음)" if ocr.available() else ocr.error()
        lb = QLabel(st)
        lb.setObjectName("Hint")
        lb.setWordWrap(True)
        grid.addWidget(lb, 2, 1)
        grid.addWidget(self._lab("가릴 쪽"), 3, 0)
        self.rec_only = QCheckBox("의무기록 쪽만 가리기 (촉탁서 등 법원·기관 서류 쪽은 그대로 둠)")
        self.rec_only.setChecked(settings.data.get("records_only", True))
        grid.addWidget(self.rec_only, 3, 1)
        grid.addWidget(self._lab("의료진 이름"), 4, 0)
        sl = QLabel("주치의·간호사·작성자 등은 '의료인 이름' 항목으로 찾습니다. 가릴지는 ② 처리 방식에서 정합니다.\n"
                    "(법원·경찰 제출용은 기본으로 남기고, 연구·교육용은 가이드라인에 따라 지웁니다)")
        sl.setObjectName("Hint")
        sl.setWordWrap(True)
        grid.addWidget(sl, 4, 1)
        grid.addWidget(self._lab("인공지능 찾기"), 5, 0)
        nl = QLabel(("사용 가능 · PC 안에서만 동작 (KoMask 한국어 개인정보 인식 모델, Apache-2.0, ChungRyeung)")
                    if ner.available() else "이 PC에서는 인공지능 찾기를 쓸 수 없습니다.")
        nl.setObjectName("Hint")
        nl.setWordWrap(True)
        grid.addWidget(nl, 5, 1)
        grid.addWidget(self._lab("문서 속성"), 7, 0)
        self.scrub = QCheckBox("작성자·수정자·회사·메모 작성자 등 문서 정보 지우기 (PDF·한글·워드·엑셀)")
        self.scrub.setChecked(settings.data.get("scrub_meta", True))
        grid.addWidget(self.scrub, 7, 1)
        grid.addWidget(self._lab("미리보기"), 8, 0)
        self.blur = QCheckBox("원본 쪽의 개인정보 자리를 흐리게 (누르고 있는 동안만 원본 보기)")
        self.blur.setChecked(settings.data.get("blur_orig", True))
        grid.addWidget(self.blur, 8, 1)
        self.ask_all = QCheckBox("상자를 그리면 같은 글자를 모든 파일에서 가릴지 묻기")
        self.ask_all.setChecked(settings.data.get("ask_apply_all", True))
        grid.addWidget(self.ask_all, 9, 1)
        lay.addWidget(g)

        ga = QGroupBox("내부 작업 기록")
        al = QGridLayout(ga)
        al.setColumnMinimumWidth(0, 120)
        al.setColumnStretch(1, 1)
        al.addWidget(self._lab("기록 내용"), 0, 0)
        ac = QLabel("처리 일시·규칙 판·항목별 건수·해제 사유·원본과 결과 파일의 해시 (켜고 끄기는 ③ 선택 기능)")
        ac.setObjectName("Hint")
        ac.setWordWrap(True)
        al.addWidget(ac, 0, 1)
        arow = QHBoxLayout()
        self.audit_dir = QLineEdit(settings.data.get("audit_dir", ""))
        self.audit_dir.setPlaceholderText(os.path.join(app_dir(), "작업기록") + " (기본)")
        b_ad = QPushButton("…")
        b_ad.setFixedWidth(34)
        b_ad.clicked.connect(lambda: self.audit_dir.setText(
            QFileDialog.getExistingDirectory(self, "작업 기록 폴더") or self.audit_dir.text()))
        arow.addWidget(self.audit_dir, 1)
        arow.addWidget(b_ad)
        al.addWidget(self._lab("저장 폴더"), 1, 0)
        al.addLayout(arow, 1, 1)
        ah = QLabel("결과 파일에는 남지 않습니다. 개인정보 원문은 적지 않고, 기록 옆 .sha256 파일로 고쳐졌는지 확인할 수 있습니다.")
        ah.setObjectName("Hint")
        ah.setWordWrap(True)
        al.addWidget(ah, 2, 1)
        lay.addWidget(ga)

        gm = QGroupBox("가림 표시와 이름 대신 넣을 모양 — 용도(기관)마다 따로 정할 수 있습니다")
        gl = QGridLayout(gm)
        gl.setColumnMinimumWidth(0, 120)
        gl.setColumnStretch(1, 1)
        self.masks = {k: dict(v) for k, v in settings["preset_masks"].items()}
        self.base = settings.base_mask()
        gl.addWidget(self._lab("용도"), 0, 0)
        self.who = QComboBox()
        self.who.addItem(BASE_MASK)
        self.who.addItems(list(settings.presets()))
        self.who.setFixedWidth(240)
        gl.addWidget(self.who, 0, 1, Qt.AlignLeft)
        self.follow = QCheckBox("기본 가림 표시를 그대로 따름")
        gl.addWidget(self.follow, 1, 1)
        self.r_box = QRadioButton("색 상자만")
        self.r_mark = QRadioButton("마크 넣기 (가린 자리마다 마크 표시)")
        bg = QButtonGroup(self)
        bg.addButton(self.r_box)
        bg.addButton(self.r_mark)
        gl.addWidget(self._lab("표시 방식"), 2, 0)
        gl.addWidget(self.r_box, 2, 1)
        gl.addWidget(self.r_mark, 3, 1)
        gl.addWidget(self._lab("상자 색"), 4, 0)
        self.color = QComboBox()
        self.color.addItems(list(MASK_COLORS))
        self.color.setFixedWidth(160)
        gl.addWidget(self.color, 4, 1, Qt.AlignLeft)
        gl.addWidget(self._lab("마크 그림"), 5, 0)
        mrow = QHBoxLayout()
        self.mark_view = QLabel()
        self.mark_view.setFixedSize(120, 56)
        self.mark_view.setAlignment(Qt.AlignCenter)
        self.b_pick = QPushButton("그림 고르기")
        self.b_pick.clicked.connect(self._pick_mark)
        self.b_clear = QPushButton("지우기")
        self.b_clear.clicked.connect(lambda: self._set_mark(""))
        mrow.addWidget(self.mark_view)
        mrow.addWidget(self.b_pick)
        mrow.addWidget(self.b_clear)
        mrow.addStretch(1)
        gl.addLayout(mrow, 5, 1)
        mh = QLabel("예) 법원 제출용은 병원 UI 마크, 경찰·수사기관 제출용은 검정 상자\n"
                    "기관마다 정해 두면 위쪽 [용도]를 고를 때 자동으로 바뀝니다.\n"
                    "마크는 배경이 투명한 PNG가 가장 잘 어울립니다.\n"
                    "PDF·그림·스캔본에 표시되며, 한글·워드·엑셀은 글자로만 바뀝니다.")
        mh.setObjectName("Hint")
        mh.setWordWrap(True)
        gl.addWidget(mh, 6, 1)
        gl.addWidget(self._lab("이름 대신"), 7, 0)
        self.nstyle = QComboBox()
        self.nstyle.addItems(NAME_STYLES)
        self.nstyle.setFixedWidth(240)
        self.nstyle.setToolTip("처리 방식이 '나이·성별로'인 이름 항목에 넣을 모양입니다 (나이는 나이대만)")
        gl.addWidget(self.nstyle, 7, 1, Qt.AlignLeft)
        nh = QLabel("이름 항목의 처리 방식을 '나이·성별로'로 고르면 이 모양으로 바뀝니다. 나이는 나이대만 적습니다.")
        nh.setObjectName("Hint")
        nh.setWordWrap(True)
        gl.addWidget(nh, 8, 1)
        self.nstyles = dict(settings.data.get("name_styles", {}))
        self.mark_file = ""
        self._cur = BASE_MASK
        cur = settings.cur_preset() if settings.cur_preset() in settings.presets() else BASE_MASK
        self.who.setCurrentText(cur)
        self._load_mask(cur)
        self.who.currentTextChanged.connect(self._who_changed)
        self.follow.toggled.connect(self._follow_toggled)
        self.color.currentTextChanged.connect(self._show_mark)
        lay.addWidget(gm)
        g2 = QGroupBox("탐색기 오른쪽 클릭 메뉴")
        h = QHBoxLayout(g2)
        h.addSpacing(0)
        self.shell_lb = QLabel()
        b_on = QPushButton("등록")
        b_off = QPushButton("해제")
        b_on.clicked.connect(lambda: self._shell(True))
        b_off.clicked.connect(lambda: self._shell(False))
        h.addWidget(self.shell_lb, 1)
        h.addWidget(b_on)
        h.addWidget(b_off)
        self._shell_state()
        lay.addWidget(g2)
        lay.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Save).setText("저장")
        bb.button(QDialogButtonBox.Cancel).setText("닫기")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        outer.addWidget(bb)

    def _lab(self, t):
        lb = QLabel(t)
        lb.setFixedWidth(120)
        return lb

    def _current_conf(self):
        return {"style": "마크" if self.r_mark.isChecked() and self.mark_file else "색 상자",
                "color": self.color.currentText(), "mark": self.mark_file}

    def _store(self, who):
        self.nstyles["기본" if who == BASE_MASK else who] = self.nstyle.currentText()
        if who == BASE_MASK:
            self.base = self._current_conf()
        elif self.follow.isChecked():
            self.masks.pop(who, None)
        else:
            self.masks[who] = self._current_conf()

    def _load_mask(self, who):
        self._cur = who
        self.nstyle.setCurrentText(self.nstyles.get("기본" if who == BASE_MASK else who)
                                   or (self.s.name_style(who) if who != BASE_MASK else NAME_STYLES[1]))
        follow = who != BASE_MASK and who not in self.masks
        conf = self.base if (who == BASE_MASK or follow) else self.masks[who]
        self.follow.blockSignals(True)
        self.follow.setVisible(who != BASE_MASK)
        self.follow.setChecked(follow)
        self.follow.blockSignals(False)
        (self.r_mark if conf.get("style") == "마크" else self.r_box).setChecked(True)
        self.color.blockSignals(True)
        self.color.setCurrentText(conf.get("color", "검정"))
        self.color.blockSignals(False)
        self.mark_file = conf.get("mark", "")
        self._enable(not follow)
        self._show_mark()

    def _enable(self, on):
        for w in (self.r_box, self.r_mark, self.color, self.b_pick, self.b_clear):
            w.setEnabled(on)

    def _who_changed(self, who):
        self._store(self._cur)
        self._load_mask(who)

    def _follow_toggled(self, on):
        if on:
            self.masks.pop(self._cur, None)
            self._load_mask(self._cur)
        else:
            self.masks[self._cur] = dict(self.base)
            self._load_mask(self._cur)

    def _pick_mark(self):
        p, _ = QFileDialog.getOpenFileName(self, "마크 그림 고르기", "", "그림 (*.png *.jpg *.jpeg *.bmp)")
        if not p:
            return
        try:
            from PIL import Image

            im = Image.open(p).convert("RGBA")
            im.thumbnail((800, 800))
            os.makedirs(os.path.join(app_dir(), "marks"), exist_ok=True)
            tag = "기본" if self._cur == BASE_MASK else safe_name(self._cur)
            dst = os.path.join(app_dir(), "marks", f"{tag}.png")
            im.save(dst, "PNG")
            _clear_mark_cache()
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "마크 그림", f"그림을 불러오지 못했습니다.\n{e}")
            return
        self._set_mark(dst)
        self.r_mark.setChecked(True)

    def _set_mark(self, path):
        self.mark_file = path
        self._show_mark()

    def _show_mark(self, *_):
        rgb = MASK_COLORS.get(self.color.currentText(), (0, 0, 0))
        self.mark_view.setStyleSheet(f"background:rgb{rgb};border-radius:6px;color:#C9D4EA;")
        m = load_mark(self.mark_file) if self.mark_file else None
        if not m:
            self.mark_view.setPixmap(QPixmap())
            self.mark_view.setText("마크 없음")
            return
        im = m[0].copy()
        im.thumbnail((104, 44))
        data = im.tobytes("raw", "RGBA")
        q = QImage(data, im.width, im.height, im.width * 4, QImage.Format_RGBA8888).copy()
        self.mark_view.setPixmap(QPixmap.fromImage(q))

    def _shell_state(self):
        if sys.platform != "win32":
            self.shell_lb.setText("윈도우에서만 쓸 수 있습니다.")
        else:
            self.shell_lb.setText("등록됨 — 파일·폴더에서 오른쪽 클릭 → '의무기록 비식별하기'" if shell.is_registered()
                                  else "등록 안 됨")

    def _shell(self, on):
        try:
            shell.register() if on else shell.unregister()
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "탐색기 메뉴", f"처리하지 못했습니다.\n{e}")
        self._shell_state()

    def accept(self):
        self._store(self._cur)
        self.s["mask_color"] = self.base["color"]
        self.s["mark_file"] = self.base["mark"]
        self.s["mask_style"] = self.base["style"]
        self.s["preset_masks"] = self.masks
        self.s["name_styles"] = self.nstyles
        self.s["force_ocr"] = self.force.isChecked()
        self.s["records_only"] = self.rec_only.isChecked()
        self.s["scrub_meta"] = self.scrub.isChecked()
        self.s["blur_orig"] = self.blur.isChecked()
        self.s["ask_apply_all"] = self.ask_all.isChecked()
        self.s["audit_dir"] = self.audit_dir.text().strip()
        self.s.save()
        super().accept()


BASE_MASK = "기본 (따로 정하지 않은 용도)"


def _clear_mark_cache():
    from . import handlers

    handlers._mark_cache.clear()


def ask_new_password(parent) -> str | None:
    d = QDialog(parent)
    d.setWindowTitle("대응표 비밀번호")
    g = QGridLayout(d)
    g.addWidget(QLabel("가명 대응표(원래 값 ↔ 바뀐 값)를 잠글 비밀번호를 정해 주세요.\n비밀번호를 잊으면 열 수 없습니다."), 0, 0, 1, 2)
    p1, p2 = QLineEdit(), QLineEdit()
    for p in (p1, p2):
        p.setEchoMode(QLineEdit.Password)
    g.addWidget(QLabel("비밀번호"), 1, 0)
    g.addWidget(p1, 1, 1)
    g.addWidget(QLabel("한 번 더"), 2, 0)
    g.addWidget(p2, 2, 1)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText("확인")
    bb.button(QDialogButtonBox.Cancel).setText("취소")
    g.addWidget(bb, 3, 0, 1, 2)

    def ok():
        if len(p1.text()) < 6:
            QMessageBox.warning(d, "비밀번호", "6자 이상으로 정해 주세요.")
        elif p1.text() != p2.text():
            QMessageBox.warning(d, "비밀번호", "두 비밀번호가 다릅니다.")
        else:
            d.accept()

    bb.accepted.connect(ok)
    bb.rejected.connect(d.reject)
    return p1.text() if d.exec() == QDialog.Accepted else None


class MapViewDialog(QDialog):
    def __init__(self, parent, data: dict):
        super().__init__(parent)
        self.setWindowTitle("가명 대응표")
        fit_to_screen(self, 760, 520)
        lay = QVBoxLayout(self)
        info = data.get("info", {})
        lay.addWidget(QLabel(f"처리 일시: {info.get('time', '')}    용도: {info.get('preset', '')}"))
        rows = data.get("rows", [])
        t = QTableWidget(len(rows), 4)
        t.setHorizontalHeaderLabels(["항목", "원래 값", "바뀐 값", "파일"])
        t.verticalHeader().hide()
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        for r, row in enumerate(rows):
            for c, k in enumerate(("category", "value", "replacement", "files")):
                t.setItem(r, c, QTableWidgetItem(str(row.get(k, ""))))
        t.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        t.setColumnWidth(0, 110)
        t.setColumnWidth(1, 200)
        t.setColumnWidth(2, 160)
        lay.addWidget(t)
        b = QPushButton("닫기")
        b.clicked.connect(self.accept)
        lay.addWidget(b, 0, Qt.AlignRight)


def doc_ner(d):
    """문서에서 가릴 쪽의 글만 인공지능으로 찾는다. 같은 글이면 지난 결과를 다시 쓴다."""
    import hashlib

    if d.vpages and any(vp.page_text for vp in d.vpages):
        text = "\n".join(vp.page_text for vp in d.vpages if vp.target and not vp.skipped and vp.page_text)
    else:
        text = d.text
    seen, uniq = set(), []
    for ln in text.split("\n"):  # 쪽마다 되풀이되는 머리글·바닥글은 한 번만 본다
        k = ln.strip()
        if k and k not in seen:
            seen.add(k)
            uniq.append(ln)
    text = "\n".join(uniq)
    key = hashlib.sha1(text.encode("utf-8", "ignore")).hexdigest()
    got = getattr(d, "_ner", None)
    if got and got[0] == key:
        return got[1]
    items = ner_items(text, ner.find(text))
    d._ner = (key, items)
    return items


class SmallList(QListWidget):
    def sizeHint(self):
        sh = super().sizeHint()
        sh.setHeight(100)
        return sh


# ── 본 화면 ─────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self, files: list[str]):
        super().__init__()
        self.s = Settings()
        self.setWindowTitle(f"{APP_NAME} {APP_VER}")
        fit_to_screen(self, 1260, 900)
        self.setAcceptDrops(True)
        self.files: list[str] = []
        self.page_sel: dict = {}  # 파일 → 인식할 쪽(0부터)
        self.only_sel: dict = {}  # 파일 → 만들 때 인식한 쪽만 담기
        self.docs: dict = {}
        self.errors: dict = {}
        self.findings = []
        self.collector = None
        self.thread = None
        self._build()
        self._load_settings_to_ui()
        self.add_paths(files)

    # 화면 구성 ---------------------------------------------------
    def _build(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        head = QFrame()
        head.setObjectName("Header")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(20, 12, 20, 12)
        tv = QVBoxLayout()
        t = QLabel(APP_NAME)
        t.setObjectName("Title")
        sub = QLabel("모든 처리는 이 PC 안에서만 이루어지며 인터넷으로 보내지 않습니다.")
        sub.setObjectName("Sub")
        tv.addWidget(t)
        tv.addWidget(sub)
        hl.addLayout(tv, 1)
        lb = QLabel("용도")
        hl.addWidget(lb)
        self.preset = QComboBox()
        self.preset.setFixedWidth(170)
        self.preset.activated.connect(self.apply_preset)
        hl.addWidget(self.preset)
        pb = QToolButton()
        pb.setText("용도 관리 ▾")
        pb.setObjectName("HeadBtn")
        pb.setStyleSheet("QToolButton{color:white;border:1px solid #5470A6;border-radius:6px;padding:5px 10px;}"
                         "QToolButton::menu-indicator{image:none;}")
        pb.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(pb)
        m.addAction("지금 설정을 새 용도로 저장", self.save_preset)
        m.addAction("고른 용도 지우기", self.delete_preset)
        pb.setMenu(m)
        hl.addWidget(pb)
        for text, fn in (("제외 대상", self.open_exclusions), ("학습 규칙", self.open_rules), ("단어장", self.open_wordbook),
                         ("설정", self.open_settings),
                         ("대응표 열기", self.open_map)):
            b = QPushButton(text)
            b.setObjectName("HeadBtn")
            b.clicked.connect(fn)
            hl.addWidget(b)
        outer.addWidget(head)

        body = QSplitter()
        body.setHandleWidth(10)
        outer.addWidget(body, 1)

        # 왼쪽
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(14, 6, 4, 6)
        left_sc = QScrollArea()  # 화면이 작으면 왼쪽 칸만 위아래로 넘겨 보게 한다
        left_sc.setWidgetResizable(True)
        left_sc.setFrameShape(QFrame.NoFrame)
        left_sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left_sc.setStyleSheet("QScrollArea{background:transparent;} QScrollArea > QWidget > QWidget{background:transparent;}")
        g1 = QGroupBox("① 파일")
        v1 = QVBoxLayout(g1)
        self.flist = SmallList()  # 기본 높이를 작게 잡고 남는 높이만 채움(작은 화면에서 넘치지 않게)
        self.flist.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.flist.itemDoubleClicked.connect(self.preview_file_from_list)
        self.flist.setMinimumHeight(90)
        self.flist.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.flist.setContextMenuPolicy(Qt.CustomContextMenu)
        self.flist.customContextMenuRequested.connect(self.file_menu)
        self.flist.setToolTip("오른쪽 클릭: 인식할 쪽 지정(예: 1-5쪽만)")
        v1.addWidget(self.flist)
        hint = QLabel("파일·폴더를 끌어다 놓으세요 (PDF·스캔본·그림·한글·워드·엑셀·텍스트)")
        hint.setObjectName("Hint")
        v1.addWidget(hint)
        r = QGridLayout()
        for i, (text, fn) in enumerate((("파일 추가", self.pick_files), ("폴더 추가", self.pick_folder),
                                        ("선택 빼기", self.remove_selected), ("모두 비우기", self.clear_files))):
            b = QPushButton(text)
            b.clicked.connect(fn)
            r.addWidget(b, 0, i)
        v1.addLayout(r)
        lv.addWidget(g1, 3)

        g2 = QGroupBox("② 항목별 처리 방식")
        grid = QGridLayout(g2)
        grid.setVerticalSpacing(3)
        grid.setHorizontalSpacing(8)
        self.method_box = {}
        for i, c in enumerate(CATEGORIES):
            half = (len(CATEGORIES) + 1) // 2
            r, col = i % half, (i // half) * 2
            lb = QLabel(c)
            lb.setFixedWidth(lb.fontMetrics().horizontalAdvance("주민등록번호") + 8)
            grid.addWidget(lb, r, col)
            cb = QComboBox()
            cb.addItems(methods_for(c))
            cb.setStyleSheet("QComboBox{min-height:18px;padding:1px 6px;}")
            cb.currentTextChanged.connect(self.methods_changed)
            grid.addWidget(cb, r, col + 1)
            self.method_box[c] = cb
        self.example = QLabel("칸에 마우스를 올리면 바뀌는 모양의 예시가 보입니다.")
        self.example.setObjectName("Hint")
        grid.addWidget(self.example, (len(CATEGORIES) + 1) // 2, 0, 1, 4)
        lv.addWidget(g2, 0)

        g3 = QGroupBox("③ 선택 기능")
        v3 = QVBoxLayout(g3)
        cg = QGridLayout()
        cg.setHorizontalSpacing(10)
        cg.setVerticalSpacing(6)
        self.c_visual = QCheckBox("서명·도장·바코드 가림")
        self.c_visual.setToolTip("'(인)'·'서명' 둘레, 붉은 도장, 바코드·QR 자리를 어림으로 찾아 가립니다")
        self.c_recheck = QCheckBox("만든 뒤 다시 검사")
        self.c_recheck.setToolTip("만든 파일을 다시 열어 남은 개인정보가 있으면 경고합니다")
        self.c_report = QCheckBox("처리 보고서 PDF")
        self.c_map = QCheckBox("대응표 암호 저장")
        self.c_map.setToolTip("가명 대응표(원래 값 ↔ 바뀐 값)를 비밀번호로 잠가 따로 저장합니다")
        self.c_ner = QCheckBox("인공지능 이름 찾기")
        self.c_ner.setToolTip("'성명' 같은 이름표가 없는 본문 속 이름·주소도 문맥으로 찾습니다.\n"
                              "인공지능만 찾은 값은 '의심'으로 표시되니 [다음 의심](F3)으로 확인하세요. PC 안에서만 동작합니다.")
        self.c_ner.setEnabled(ner.available())
        self.c_audit = QCheckBox("내부 작업 기록 저장")
        self.c_audit.setToolTip("처리 일시·규칙 판·건수·해제 사유·파일 해시를 결과물과 따로 저장합니다 (개인정보 원문은 적지 않음)")
        for i, c in enumerate((self.c_visual, self.c_recheck, self.c_report, self.c_map, self.c_ner, self.c_audit)):
            cg.addWidget(c, i // 2, i % 2)
        self.c_fast = QCheckBox("빠른 모드 (도장·바코드 찾기·재검사 생략)")
        self.c_fast.setToolTip("스캔본이 많을 때 빠르게 처리합니다. 작은 글씨를 놓칠 가능성이 조금 커지니 미리보기로 꼭 확인하세요.")
        self.c_fast.toggled.connect(self._fast_toggled)
        for c in (self.c_visual, self.c_recheck, self.c_map, self.c_fast, self.c_ner):
            c.toggled.connect(lambda *_: self.fill_guideline())
        cg.addWidget(self.c_fast, 3, 0, 1, 2)
        v3.addLayout(cg)
        mk = QHBoxLayout()
        self.mask_info = QLabel()
        self.mask_info.setObjectName("Hint")
        b_mk = QPushButton("가림 표시 바꾸기")
        b_mk.clicked.connect(self.open_settings)
        mk.addWidget(self.mask_info, 1)
        mk.addWidget(b_mk)
        v3.addLayout(mk)
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color:#E3E7EF")
        v3.addWidget(line)
        self.r_same = QRadioButton("원본 폴더 안 '비식별' 폴더")
        self.r_pick = QRadioButton("직접 고른 폴더")
        grp = QButtonGroup(self)
        grp.addButton(self.r_same)
        grp.addButton(self.r_pick)
        hp = QHBoxLayout()
        hp.addWidget(QLabel("저장"))
        hp.addWidget(self.r_same)
        hp.addWidget(self.r_pick)
        hp.addStretch(1)
        self.out_dir = QLineEdit()
        self.out_dir.setReadOnly(True)
        self.out_dir.setPlaceholderText("저장할 폴더")
        bdir = QPushButton("…")
        bdir.setFixedWidth(34)
        bdir.clicked.connect(self.pick_out_dir)
        v3.addLayout(hp)
        self.out_row = QWidget()
        hp2 = QHBoxLayout(self.out_row)
        hp2.setContentsMargins(0, 0, 0, 0)
        hp2.addWidget(self.out_dir)
        hp2.addWidget(bdir)
        v3.addWidget(self.out_row)
        self.r_pick.toggled.connect(self.out_row.setVisible)
        lv.addWidget(g3, 0)
        left_sc.setWidget(left)
        left_sc.setMinimumWidth(left.sizeHint().width() + 14)
        body.addWidget(left_sc)

        # 오른쪽
        self.tabs = QTabWidget()
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(4, 14, 14, 6)
        rv.addWidget(self.tabs)
        body.addWidget(right)
        body.setSizes([430, 830])

        # 찾은 개인정보
        tf = QWidget()
        tv = QVBoxLayout(tf)
        top = QHBoxLayout()
        self.summary = QLabel("파일을 넣고 [개인정보 찾기]를 누르세요.")
        self.summary.setMinimumWidth(1)
        self.summary.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.summary.setStyleSheet(f"color:{NAVY};font-weight:bold;")
        tv.addWidget(self.summary)  # 요약은 한 줄을 따로 써서 잘리지 않게
        top.addWidget(QLabel("보기"))
        self.filter = QComboBox()
        self.filter.addItems(["전체", "의심만"] + CATEGORIES)
        self.filter.setFixedWidth(112)
        self.filter.currentTextChanged.connect(self.fill_table)
        top.addWidget(self.filter)
        self.b_next = QPushButton("다음 의심")
        self.b_next.setToolTip("검토가 필요한 '의심' 항목으로 차례로 옮겨 갑니다 (F3)\n미리보기 탭에서는 그 자리가 있는 쪽을 보여 줍니다")
        self.b_next.clicked.connect(self.next_suspect)
        top.addWidget(self.b_next)
        self.b_ok = QPushButton("확인함")
        self.b_ok.setToolTip("고른 줄을 사람이 확인했다고 표시합니다 (Ctrl+Enter)")
        self.b_ok.clicked.connect(self.mark_reviewed)
        top.addWidget(self.b_ok)
        QShortcut(QKeySequence("F3"), self, activated=self.next_suspect)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.mark_reviewed)
        top.addStretch(1)
        for text, val in (("모두 선택", True), ("모두 해제", False)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, v=val: self.set_all(v))
            top.addWidget(b)
        self.b_excl = QPushButton("제외 지정")
        self.b_excl.setToolTip("표에서 줄을 골라(Ctrl·Shift로 여러 줄) 가리지 않을 정보로 지정합니다")
        self.b_excl.clicked.connect(self.exclude_selected)
        top.addWidget(self.b_excl)
        tv.addLayout(top)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["가림", "항목", "찾은 내용", "바뀔 내용", "성별·나이", "횟수", "찾은 방법"])
        self.table.horizontalHeaderItem(4).setToolTip("이름 항목: 두 번 눌러 성별·나이를 직접 입력합니다")
        self.table.horizontalHeaderItem(6).setToolTip("노란 줄 = 의심(검토 필요). 찾은 내용을 두 번 누르면 미리보기의 그 자리로 갑니다")
        hh = self.table.horizontalHeader()
        for i, w in enumerate((52, 110, 0, 0, 96, 60, 108)):
            if w:
                hh.setSectionResizeMode(i, QHeaderView.Fixed)
                self.table.setColumnWidth(i, w)
            else:
                hh.setSectionResizeMode(i, QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemChanged.connect(self.table_toggled)
        self.table.cellDoubleClicked.connect(self.table_double)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.table_menu)
        tv.addWidget(self.table)
        add = QHBoxLayout()
        add.addWidget(QLabel("직접 추가"))
        self.add_cat = QComboBox()
        self.add_cat.addItems(CATEGORIES)
        self.add_cat.setFixedWidth(130)
        self.add_word = QLineEdit()
        self.add_word.setPlaceholderText("놓친 이름·번호 등을 입력")
        self.add_keep = QCheckBox("단어장에도 저장")
        b = QPushButton("추가")
        b.clicked.connect(self.add_manual)
        self.add_word.returnPressed.connect(b.click)
        for w in (self.add_cat, self.add_word, self.add_keep, b):
            add.addWidget(w)
        tv.addLayout(add)
        self.tabs.addTab(tf, "찾은 개인정보")

        # 제외 목록
        xf = QWidget()
        xv = QVBoxLayout(xf)
        xtop = QHBoxLayout()
        self.x_summary = QLabel("제외한 정보가 없습니다.")
        self.x_summary.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        xtop.addWidget(self.x_summary, 1)
        for text, fn in (("가림으로 되돌리기", self.unexclude_selected), ("늘 제외로 저장", self.save_selected_exclusions),
                         ("제외 대상 관리", self.open_exclusions)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            xtop.addWidget(b)
        xv.addLayout(xtop)
        self.xtable = QTableWidget(0, 6)
        self.xtable.setHorizontalHeaderLabels(["항목", "제외한 내용", "횟수", "구분", "메모", "파일"])
        xh = self.xtable.horizontalHeader()
        for i, w in enumerate((110, 0, 70, 80, 180, 0)):
            if w:
                xh.setSectionResizeMode(i, QHeaderView.Fixed)
                self.xtable.setColumnWidth(i, w)
            else:
                xh.setSectionResizeMode(i, QHeaderView.Stretch)
        self.xtable.verticalHeader().hide()
        self.xtable.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.xtable.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.xtable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        xv.addWidget(self.xtable)
        xh2 = QLabel("제외한 정보는 비식별 파일에서 원래대로 남습니다. 처리 보고서에는 제외 건수만 적힙니다.")
        xh2.setObjectName("Hint")
        xv.addWidget(xh2)
        self.tabs.addTab(xf, "제외 목록")

        # 가이드라인 점검
        gf = QWidget()
        gv = QVBoxLayout(gf)
        gtop = QHBoxLayout()
        self.g_summary = QLabel()
        self.g_summary.setStyleSheet(f"color:{NAVY};font-weight:bold;")
        self.g_summary.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        gtop.addWidget(self.g_summary, 1)
        b_fit = QPushButton("연구용 기준으로 맞추기")
        b_fit.setToolTip("연구·학회용 용도로 바꾸고, 가이드라인 안전기준에 맞는 처리 방식으로 모두 맞춥니다")
        b_fit.clicked.connect(self.fit_guideline)
        gtop.addWidget(b_fit)
        gv.addLayout(gtop)
        self.gtable = QTableWidget(0, 4)
        self.gtable.setHorizontalHeaderLabels(["점검 항목", "지금 처리", "결과", "기준·설명"])
        gh = self.gtable.horizontalHeader()
        for i, w in enumerate((170, 0, 78, 0)):
            if w:
                gh.setSectionResizeMode(i, QHeaderView.Fixed)
                self.gtable.setColumnWidth(i, w)
            else:
                gh.setSectionResizeMode(i, QHeaderView.Stretch)
        self.gtable.verticalHeader().hide()
        self.gtable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.gtable.setWordWrap(True)
        gv.addWidget(self.gtable)
        gsrc = QLabel(f"기준: {guideline.GUIDE_NAME}의 정형 의료데이터 가명처리 안전기준(보도 내용 기준). "
                      "최종 판단은 병원 DRB·IRB가 합니다.")
        gsrc.setObjectName("Hint")
        gsrc.setWordWrap(True)
        gv.addWidget(gsrc)
        self.tabs.addTab(gf, "가이드라인 점검")

        # 미리보기
        pv = QWidget()
        pl = QVBoxLayout(pv)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("파일"))
        self.pv_file = QComboBox()
        self.pv_file.setMinimumWidth(110)
        self.pv_file.currentIndexChanged.connect(self.pv_file_changed)
        bar.addWidget(self.pv_file, 1)
        bar.addWidget(QLabel("쪽"))
        self.pv_page = QComboBox()
        self.pv_page.setFixedWidth(184)
        self.pv_page.currentIndexChanged.connect(self.render_preview)
        bar.addWidget(self.pv_page)
        for text, d in (("◀", -1), ("▶", 1)):
            b = QPushButton(text)
            b.setFixedWidth(36)
            b.clicked.connect(lambda _=False, d=d: self.pv_page.setCurrentIndex(
                max(0, min(self.pv_page.count() - 1, self.pv_page.currentIndex() + d))))
            bar.addWidget(b)
        self.b_target = QPushButton("이 쪽 가림")
        self.b_target.setCheckable(True)
        self.b_target.setToolTip("켜면 이 쪽을 가리고, 끄면 이 쪽은 그대로 둡니다 (법원 서류 쪽은 자동으로 꺼짐)")
        self.b_target.clicked.connect(self.toggle_target)
        bar.addWidget(self.b_target)
        self.b_recog = QPushButton("이 쪽 인식")
        self.b_recog.setToolTip("인식하지 않은 쪽을 지금 인식해 개인정보를 찾습니다")
        self.b_recog.clicked.connect(self.recognize_current)
        self.b_recog.setEnabled(False)
        bar.addWidget(self.b_recog)
        self.b_peek = QPushButton("원본 보기")
        self.b_peek.setToolTip("원본 쪽의 개인정보 자리는 흐리게 보입니다. 누르고 있는 동안만 원래대로 보여 줍니다.\n(설정에서 흐리게 보기를 끌 수 있습니다)")
        self.b_peek.pressed.connect(lambda: self._peek_set(True))
        self.b_peek.released.connect(lambda: self._peek_set(False))
        bar.addWidget(self.b_peek)
        pl.addLayout(bar)
        self.pv_hint = QLabel("끌기: 가림 상자 · Shift+끌기: 이름표와 값 가르치기 · 오른쪽 클릭: 크게 보기(직접 그린 상자 위에서는 지우기) · Ctrl+휠: 확대")
        self.pv_hint.setObjectName("Hint")
        pl.addWidget(self.pv_hint)
        legend = QLabel(
            "<span style='color:#2563EB'>■</span> 찾은 개인정보 &nbsp; <span style='color:#DC2626'>■</span> 도장 &nbsp; "
            "<span style='color:#D97706'>■</span> 서명 &nbsp; <span style='color:#7C3AED'>■</span> 바코드·QR &nbsp; "
            "<span style='color:#109648'>■</span> 직접 가림 &nbsp; <span style='color:#999'>┅</span> 꺼진 상자")
        legend.setObjectName("Hint")
        pl.addWidget(legend)
        sp = QSplitter()
        self.pv_left = PageView(True)
        self.pv_right = PageView(False)
        self.pv_left.changed.connect(self.render_preview)
        self.pv_left.zoomRequested.connect(self.open_zoom)
        self.pv_left.teachRequested.connect(self.teach_from_rect)
        self.pv_left.boxDrawn.connect(self.box_drawn)
        self.pv_right.zoomRequested.connect(self.open_zoom)
        self._peek = False
        self._syncing = False
        for a, b in ((self.pv_left, self.pv_right), (self.pv_right, self.pv_left)):  # 원본·결과 같이 움직이기
            for get in (lambda v: v.verticalScrollBar(), lambda v: v.horizontalScrollBar()):
                get(a).valueChanged.connect(lambda val, b=b, get=get: self._sync_scroll(get(b), val))
        self.tx_left = QTextEdit()
        self.tx_right = QTextEdit()
        for t in (self.tx_left, self.tx_right):
            t.setReadOnly(True)
        lw = QWidget()
        lwl = QVBoxLayout(lw)
        lwl.setContentsMargins(0, 0, 0, 0)
        lwl.addWidget(self._cap("원본 (개인정보 자리 흐림)"))
        lwl.addWidget(self.pv_left)
        lwl.addWidget(self.tx_left)
        rw = QWidget()
        rwl = QVBoxLayout(rw)
        rwl.setContentsMargins(0, 0, 0, 0)
        rwl.addWidget(self._cap("결과"))
        rwl.addWidget(self.pv_right)
        rwl.addWidget(self.tx_right)
        sp.addWidget(lw)
        sp.addWidget(rw)
        pl.addWidget(sp, 1)
        self.pv_tab = pv
        self.tabs.addTab(pv, "미리보기")

        # 결과
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.tabs.addTab(self.log, "처리 결과")

        # 아래
        foot = QFrame()
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(18, 8, 18, 10)
        self.status = QLabel("준비")
        self.status.setMinimumWidth(320)
        fl.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedWidth(260)
        fl.addWidget(self.bar)
        fl.addStretch(1)
        dev = QLabel(f"개발자 {DEVELOPER}")
        dev.setObjectName("Footer")
        fl.addWidget(dev)
        fl.addSpacing(16)
        self.b_find = QPushButton("개인정보 찾기")
        self.b_find.setObjectName("Primary")
        self.b_find.clicked.connect(self.start_analyze)
        self.b_make = QPushButton("비식별 파일 만들기")
        self.b_make.setObjectName("Primary")
        self.b_make.clicked.connect(self.start_make)
        self.b_make.setEnabled(False)
        fl.addWidget(self.b_find)
        fl.addWidget(self.b_make)
        outer.addWidget(foot)

    def _cap(self, t):
        lb = QLabel(t)
        lb.setStyleSheet(f"color:{NAVY};font-weight:bold;padding:2px 0;")
        return lb

    # 설정 ↔ 화면 ----------------------------------------------------
    def _load_settings_to_ui(self):
        self._refresh_presets()
        for c, cb in self.method_box.items():
            cb.blockSignals(True)
            cb.setCurrentText(self.s["methods"].get(c) or default_method(c))
            cb.blockSignals(False)
        self.c_visual.setChecked(self.s["visual"])
        self.c_recheck.setChecked(self.s["recheck"])
        self.c_fast.setChecked(self.s.data.get("fast", False))
        self.c_report.setChecked(self.s["report"])
        self.c_map.setChecked(self.s["save_map"])
        self.c_ner.setChecked(self.s.data.get("ner", True) and ner.available())
        self.c_audit.setChecked(self.s.data.get("audit_log", True))
        (self.r_pick if self.s["out_mode"] == "pick" else self.r_same).setChecked(True)
        self.out_row.setVisible(self.r_pick.isChecked())
        self.out_dir.setText(self.s["out_dir"])
        self._update_example()
        self._sync_preset()

    def _save_ui_to_settings(self):
        self.s["methods"] = self.methods()
        self.s["visual"] = self.c_visual.isChecked()
        self.s["fast"] = self.c_fast.isChecked()
        self.s["recheck"] = self.c_recheck.isChecked()
        self.s["report"] = self.c_report.isChecked()
        self.s["save_map"] = self.c_map.isChecked()
        self.s["ner"] = self.c_ner.isChecked()
        self.s["audit_log"] = self.c_audit.isChecked()
        self.s["out_mode"] = "pick" if self.r_pick.isChecked() else "same"
        self.s["out_dir"] = self.out_dir.text()
        self.s["preset"] = self.preset.currentText()
        self.s.save()

    def _refresh_presets(self):
        self.preset.blockSignals(True)
        self.preset.clear()
        self.preset.addItems(list(self.s.presets()))
        self.preset.addItem("직접 설정")
        self.preset.setCurrentText(self.s["preset"] if self.s["preset"] in self.s.presets() else "직접 설정")
        self.preset.blockSignals(False)

    def methods(self):
        return {c: cb.currentText() for c, cb in self.method_box.items()}

    def _sync_preset(self):
        self.s["preset"] = self.preset.currentText()
        if self.s["preset"] != "직접 설정":
            self.s["mask_preset"] = self.s["preset"]
        self.mask_info.setText(f"가림 표시: {self.s.mask_label()}")

    def apply_preset(self):
        self._sync_preset()
        p = self.s.presets().get(self.preset.currentText())
        if not p:
            return
        for c, cb in self.method_box.items():
            cb.blockSignals(True)
            cb.setCurrentText(p["methods"].get(c) or default_method(c))
            cb.blockSignals(False)
        self.c_visual.setChecked(p.get("visual", True))
        self.c_recheck.setChecked(p.get("recheck", True))
        self.methods_changed(from_preset=True)

    def save_preset(self):
        name, ok = QInputDialog.getText(self, "용도 저장", "새 용도 이름 (예: 보험사 제출용)")
        name = name.strip()
        if not ok or not name:
            return
        if name in ("직접 설정",):
            return
        up = self.s["user_presets"]
        up[name] = {"methods": self.methods(), "visual": self.c_visual.isChecked(), "recheck": self.c_recheck.isChecked()}
        cur = self.preset.currentText()
        if cur in self.s["preset_masks"]:  # 지금 용도의 가림 표시도 이어받음
            self.s["preset_masks"][name] = dict(self.s["preset_masks"][cur])
        self.s["preset"] = name
        self.s.save()
        self._refresh_presets()
        self.preset.setCurrentText(name)
        self._sync_preset()
        if QMessageBox.question(self, "용도 저장", f"'{name}' 용도의 가림 표시(색·마크)를 지금 정할까요?") == QMessageBox.Yes:
            self.open_settings()

    def delete_preset(self):
        name = self.preset.currentText()
        if name not in self.s["user_presets"]:
            QMessageBox.information(self, "용도 지우기", "직접 저장한 용도만 지울 수 있습니다.")
            return
        del self.s["user_presets"][name]
        self.s["preset_masks"].pop(name, None)
        self.s["preset"] = "직접 설정"
        self.s.save()
        self._refresh_presets()
        self._sync_preset()

    def methods_changed(self, *_a, from_preset=False):
        if not from_preset:
            p = self.s.presets().get(self.preset.currentText())
            if p and {c: p["methods"].get(c) or default_method(c) for c in CATEGORIES} != self.methods():
                self.preset.setCurrentText("직접 설정")
                self._sync_preset()
        self._update_example()
        self.refresh_mapping()

    def _update_example(self):
        """각 칸에 마우스를 올리면 그 항목·방식의 예시를 보여 준다."""
        sample = {"환자 이름": "홍길동", "보호자 이름": "김순자", "당사자 이름": "이몽룡", "제3자 이름": "최목격", "의료인 이름": "박의사",
                  "주민등록번호": "850101-1234567", "생년월일": "1985-01-01", "나이": "M/45", "등록번호": "12345678",
                  "전화번호": "010-1234-5678", "주소": "경기도 부천시 원미구 ○○로 12", "이메일": "abc@mail.com",
                  "계좌·카드번호": "1234-5678-9012-3456", "날짜": "2024-08-14", "사건번호": "2024가단123456",
                  "기타 단어": "홍길동"}
        from .detect import Finding

        for c, cb in self.method_box.items():
            m = cb.currentText()
            f = Finding(c, sample.get(c, "예시"))
            f.sex, f.age = "남", 45
            if m == "경과일로":
                tip = "가장 이른 날을 D+0으로: 2024-08-14 → D+0, 2024-08-26 → D+12"
            elif m == "가리지 않음":
                tip = "찾기만 하고 그대로 둡니다"
            else:
                rep = build_mapping([f], {c: m}, self.s.name_style()).get(f.value, ("",))[0]
                tip = f"예) {f.value} → {rep}"
            cb.setToolTip(f"{c} · {m}\n{tip}")

    def open_wordbook(self):
        if WordBookDialog(self, self.s).exec():
            if self.collector:
                QMessageBox.information(self, "단어장", "단어장이 바뀌었습니다. [개인정보 찾기]를 다시 누르면 반영됩니다.")

    def open_settings(self):
        self.s["preset"] = self.preset.currentText()
        if SettingsDialog(self, self.s).exec():
            self._sync_preset()
            self.apply_targets()
            self.render_preview()

    def open_map(self):
        path, _ = QFileDialog.getOpenFileName(self, "대응표 열기", "", "가명 대응표 (*.deidmap)")
        if not path:
            return
        pw, ok = QInputDialog.getText(self, "대응표 열기", "비밀번호", QLineEdit.Password)
        if not ok:
            return
        try:
            data = secure.load_map(path, pw)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "대응표 열기", str(e))
            return
        MapViewDialog(self, data).exec()

    # 파일 -------------------------------------------------------------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.add_paths([u.toLocalFile() for u in e.mimeData().urls()])

    def add_paths(self, paths):
        added = 0
        skipped = 0
        for p in paths:
            if not p:
                continue
            if os.path.isdir(p):
                for root, _, fns in os.walk(p):
                    if os.path.basename(root) == "비식별":
                        continue
                    for fn in sorted(fns):
                        fp = os.path.join(root, fn)
                        if os.path.splitext(fn)[1].lower() in SUPPORTED and "_비식별" not in fn and not fn.startswith("~$"):
                            added += self._add_one(fp)
                        else:
                            skipped += 1
            elif os.path.isfile(p):
                if os.path.splitext(p)[1].lower() in SUPPORTED:
                    added += self._add_one(p)
                else:
                    skipped += 1
        if added:
            self.invalidate()
        if skipped:
            self.status.setText(f"{added}개 추가 · 지원하지 않는 파일 {skipped}개는 뺐습니다.")
        elif added:
            self.status.setText(f"{added}개 추가했습니다.")
        self.raise_()
        self.activateWindow()

    def _add_one(self, p):
        p = os.path.abspath(p)
        if p in self.files:
            return 0
        self.files.append(p)
        it = QListWidgetItem(os.path.basename(p))
        it.setToolTip(p)
        it.setData(Qt.UserRole, p)
        self.flist.addItem(it)
        return 1

    def file_menu(self, pos):
        items = self.flist.selectedItems() or ([self.flist.itemAt(pos)] if self.flist.itemAt(pos) else [])
        if not items:
            return
        paths = [it.data(Qt.UserRole) for it in items]
        m = QMenu(self)
        a1 = m.addAction("인식할 쪽 지정…")
        a2 = m.addAction("모든 쪽 인식으로 되돌리기")
        m.addSeparator()
        a3 = m.addAction("미리보기 열기")
        a = m.exec(self.flist.viewport().mapToGlobal(pos))
        if a == a1:
            self.ask_pages(paths)
        elif a == a2:
            for p in paths:
                self.page_sel.pop(p, None)
                self.only_sel.pop(p, None)
                self._set_file_status(p, "")
            self.invalidate()
        elif a == a3:
            self.preview_file_from_list(items[0])

    def ask_pages(self, paths):
        counts = []
        for p in paths:
            try:
                ext = os.path.splitext(p)[1].lower()
                if ext == ".pdf":
                    counts.append(H.pdf_page_count(p))
                elif ext in H.IMAGE_EXT:
                    counts.append(H.image_frame_count(p))
            except Exception:  # noqa: BLE001
                pass
        if not counts:
            QMessageBox.information(self, "인식할 쪽", "쪽 지정은 PDF와 그림 파일에서만 쓸 수 있습니다.")
            return
        d = QDialog(self)
        d.setWindowTitle("인식할 쪽 지정")
        g = QGridLayout(d)
        g.setColumnMinimumWidth(0, 90)
        info = f"고른 파일 {len(paths)}개 · " + (f"전체 {counts[0]}쪽" if len(counts) == 1 else f"가장 긴 파일 {max(counts)}쪽")
        g.addWidget(QLabel(info), 0, 0, 1, 2)
        g.addWidget(QLabel("인식할 쪽"), 1, 0)
        ed = QLineEdit(pages_to_text(self.page_sel.get(paths[0])) if self.page_sel.get(paths[0]) else "1-5")
        ed.setPlaceholderText("예: 1-5, 8, 10-12")
        g.addWidget(ed, 1, 1)
        only = QCheckBox("만들 때 이 쪽들만 담기 (나머지 쪽은 결과 파일에서 뺌)")
        only.setChecked(bool(self.only_sel.get(paths[0])))
        g.addWidget(only, 2, 1)
        h = QLabel("인식하지 않은 쪽은 개인정보를 찾지 않습니다. 미리보기에서 [이 쪽 인식]으로 나중에 인식할 수 있습니다.")
        h.setObjectName("Hint")
        h.setWordWrap(True)
        g.addWidget(h, 3, 0, 1, 2)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("지정")
        bb.button(QDialogButtonBox.Cancel).setText("취소")
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        g.addWidget(bb, 4, 0, 1, 2)
        d.resize(480, 0)
        if d.exec() != QDialog.Accepted:
            return
        sel = parse_pages(ed.text())
        if sel is None:
            QMessageBox.warning(self, "인식할 쪽", "쪽 번호를 알아볼 수 없습니다. 예: 1-5, 8, 10-12")
            return
        for p in paths:
            if sel:
                self.page_sel[p] = sel
                self.only_sel[p] = only.isChecked()
            else:
                self.page_sel.pop(p, None)
                self.only_sel.pop(p, None)
            self._set_file_status(p, "")
        self.invalidate()
        self.status.setText(f"인식할 쪽을 지정했습니다: {pages_to_text(sel) if sel else '모든 쪽'}")

    def pick_files(self):
        exts = " ".join("*" + e for e in sorted(SUPPORTED))
        fs, _ = QFileDialog.getOpenFileNames(self, "파일 추가", "", f"지원 파일 ({exts});;모든 파일 (*.*)")
        self.add_paths(fs)

    def pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, "폴더 추가")
        if d:
            self.add_paths([d])

    def remove_selected(self):
        for it in self.flist.selectedItems():
            p = it.data(Qt.UserRole)
            self.files.remove(p)
            self.flist.takeItem(self.flist.row(it))
        self.invalidate()

    def clear_files(self):
        self.__dict__.pop("_dcache", None)
        self.files.clear()
        self.flist.clear()
        self.invalidate()

    def pick_out_dir(self):
        d = QFileDialog.getExistingDirectory(self, "저장 폴더")
        if d:
            self.out_dir.setText(d)
            self.r_pick.setChecked(True)

    def invalidate(self):
        self.docs = {p: d for p, d in self.docs.items() if p in self.files}
        self.b_make.setEnabled(False)
        if self.collector:
            self.summary.setText("파일이 바뀌었습니다. [개인정보 찾기]를 다시 누르세요.")

    def _set_file_status(self, path, text, color=None):
        sel = self.page_sel.get(path)
        tag = f" [{pages_to_text(sel)}쪽{'만 담기' if self.only_sel.get(path) else ''}]" if sel else ""
        for i in range(self.flist.count()):
            it = self.flist.item(i)
            if it.data(Qt.UserRole) == path:
                it.setText(f"{os.path.basename(path)}{tag}" + (f"    — {text}" if text else ""))
                if color:
                    it.setForeground(QColor(color))

    # 찾기 -------------------------------------------------------------
    def opts(self):
        fast = self.c_fast.isChecked()
        return {"visual": self.c_visual.isChecked() and not fast, "force_ocr": self.s["force_ocr"], "fast": fast,
                "records_only": self.s.data.get("records_only", True), "ner": self.c_ner.isChecked(),
                "scrub_meta": self.s.data.get("scrub_meta", True),
                "mask_color": self.s.mask_rgb(), "mark": self.s.mark_path(), "tmp": session_tmp()}

    def _fast_toggled(self, on):
        for c in (self.c_visual, self.c_recheck):
            c.setEnabled(not on)

    def _cache_key(self, p, opts):
        try:
            st = os.stat(p)
        except OSError:
            return None
        return (p, st.st_mtime_ns, st.st_size, opts["visual"], opts["force_ocr"], opts["fast"],
                tuple(self.page_sel.get(p) or ()))

    def _run(self, fn, done):
        self.b_find.setEnabled(False)
        self.b_make.setEnabled(False)
        self.bar.setRange(0, 0)
        self.thread = QThread()
        self.worker = Worker(fn)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._progress, Qt.QueuedConnection)
        self._done_cb = done
        self.worker.done.connect(self._on_done, Qt.QueuedConnection)  # 결과 처리는 늘 화면 쪽에서
        self.worker.failed.connect(self._failed, Qt.QueuedConnection)
        for sig in (self.worker.done, self.worker.failed):
            sig.connect(self.thread.quit)
        self.thread.finished.connect(self._idle)
        self.thread.start()

    def _on_done(self, res):
        cb, self._done_cb = self._done_cb, None
        if cb:
            cb(res)

    def _progress(self, msg, a, b):
        self.status.setText(msg)
        if b > 1:
            self.bar.setRange(0, b)
            self.bar.setValue(min(a, b))

    def _idle(self):
        self.bar.setRange(0, 1)
        self.bar.setValue(1)
        self.b_find.setEnabled(True)
        self.b_make.setEnabled(bool(self.collector and self.docs))

    def _failed(self, msg):
        QMessageBox.critical(self, "오류", msg.split("\n\n")[0])
        self.log.appendPlainText(msg)

    def start_analyze(self):
        if not self.files:
            QMessageBox.information(self, APP_NAME, "먼저 파일이나 폴더를 넣어 주세요.")
            return
        self._save_ui_to_settings()
        files = list(self.files)
        opts = self.opts()
        always = [tuple(x) for x in self.s["always_words"]]
        never = [list(e) for e in self.s["exclusions"]]
        old = self._snapshot()
        old_manual = [(f.category, f.value) for f in self.findings if f.source == "직접"]

        cache = self.__dict__.setdefault("_dcache", {})
        keys = {p: self._cache_key(p, opts) for p in files}
        reuse = {p: cache[k] for p, k in keys.items() if k is not None and k in cache}
        todo = [p for p in files if p not in reuse]
        pages = {p: v for p, v in self.page_sel.items() if v}
        rules = [list(r) for r in self.s.data.get("label_rules", [])]
        staff = self.s.data.get("staff_exclude", True)

        def job(progress):
            docs, errors = engine.analyze(todo, opts, progress, pages=pages) if todo else ({}, {})
            for p, k in keys.items():
                if p in docs and k is not None:
                    cache[k] = docs[p]
            docs.update(reuse)
            col = Collector(always, never, rules=rules, staff_exclude=staff)
            use_ner = opts.get("ner") and ner.available()
            for k, p in enumerate(files):
                if p in docs:
                    found = None
                    if use_ner:
                        progress(f"인공지능으로 이름 찾는 중 · {docs[p].name}", k, len(files))
                        found = doc_ner(docs[p])
                    col.add_text(p, docs[p].text, found)
            for cat, v in old_manual:
                col.add_manual(cat, v)
            return docs, errors, col, old

        self._reused = len(reuse)
        self.status.setText("개인정보를 찾는 중…" + (f" (이전 결과 {len(reuse)}개 다시 씀)" if reuse else ""))
        self._run(job, self._analyzed)

    def _analyzed(self, res):  # noqa: C901
        self.docs, self.errors, self.collector, old = res
        self.__dict__.pop("_rcache", None)
        self.apply_targets()
        QTimer.singleShot(0, self.fill_guideline)
        self.findings = self.collector.findings()
        self._restore_states(old)
        for p in self.files:
            if p in self.errors:
                self._set_file_status(p, "읽기 실패", "#C0392B")
            elif p in self.docs:
                d = self.docs[p]
                n = sum(f.counts.get(p, 0) for f in self.findings)
                boxes = sum(1 for vp in d.vpages for b in vp.boxes)
                extra = f", 자동 상자 {boxes}" if boxes else ""
                self._set_file_status(p, f"{n}곳{extra}", "#1F2430")
        self.fill_table()
        self.fill_preview_files()
        msgs = [f"• {os.path.basename(p)}: {e}" for p, e in self.errors.items()]
        for d in self.docs.values():
            msgs += [f"• {d.name}: {n}" for n in d.notes]
        if msgs:
            self.log.appendPlainText("[찾기 알림]\n" + "\n".join(msgs) + "\n")
            QMessageBox.warning(self, "확인이 필요합니다", "\n".join(msgs[:12]))
        reused = getattr(self, "_reused", 0)
        self.status.setText(f"찾기 완료 · 파일 {len(self.docs)}개" + (f" (이전 결과 {reused}개 다시 씀)" if reused else ""))
        self.tabs.setCurrentIndex(0)

    def _snapshot(self):
        return {f.key: (f.enabled, f.excluded, f.excl, f.excl_note, f.sex, f.age, f.demo_src, f.level, f.off_note)
                for f in self.findings}

    def _restore_states(self, old):
        for f in self.findings:
            if f.key in old:
                en, ex, kind, note = old[f.key][:4]
                f.enabled = en
                if kind in ("이번만", "되돌림"):  # 이번 작업에서 사용자가 정한 것은 그대로
                    f.excluded, f.excl, f.excl_note = ex, kind, note
                if len(old[f.key]) > 4 and old[f.key][6] == "직접":
                    f.sex, f.age, f.demo_src = old[f.key][4:7]
                if len(old[f.key]) > 8:
                    if old[f.key][7] == "확인함":
                        f.level = "확인함"
                    f.off_note = old[f.key][8]

    # 표 ---------------------------------------------------------------
    def mapping(self):
        return build_mapping(self.findings, self.methods(), self.s.name_style())

    def fill_table(self, *_):
        if not self.collector:
            return
        mp = self.mapping()
        flt = self.filter.currentText()
        rows = [f for f in self.findings if not f.excluded and (flt == "전체" or f.category == flt
                                                                 or (flt == "의심만" and f.level == "의심"))]
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for r, f in enumerate(rows):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if f.enabled else Qt.Unchecked)
            chk.setData(Qt.UserRole, f.key)
            chk.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(r, 0, chk)
            rep = mp.get(f.value, ("(가리지 않음)",))[0]
            demo = ""
            if f.category in NAME_CATS[:3]:
                demo = "/".join(x for x in (f.sex, age_band(f.age)) if x) or "입력"
                if f.demo_src == "직접":
                    demo += " ✎"
            how = f.source + {"의심": " · 의심", "확인함": " · 확인"}.get(f.level, "")
            vals = [f.category, f.value, rep, demo, f"{f.total}", how]
            sus = f.level == "의심"
            for c, v in enumerate(vals, start=1):
                it = QTableWidgetItem(v)
                tip = v
                if c == 2:
                    tip = "\n".join(f"{os.path.basename(p)}: {n}곳" for p, n in f.counts.items()) + "\n두 번 누르면 미리보기의 그 자리로"
                elif c == 4 and demo:
                    tip = "두 번 눌러 성별·나이 입력"
                elif c == 6:
                    tip = (f.why or v) + (f"\n가림 해제 사유: {f.off_note}" if f.off_note else "")
                it.setToolTip(tip)
                if sus:
                    it.setBackground(QColor("#FFF4C2"))
                if c == 6 and sus:
                    it.setForeground(QColor("#9A5B00"))
                if c == 4 and demo == "입력":
                    it.setForeground(QColor("#9AA3B5"))
                if c in (4, 5, 6):
                    it.setTextAlignment(Qt.AlignCenter)
                if not f.enabled:
                    it.setForeground(QColor("#A0A6B2"))
                self.table.setItem(r, c, it)
        self.table.blockSignals(False)
        self.fill_xtable()
        self.fill_table_summary_only()

    def fill_xtable(self):
        rows = [f for f in self.findings if f.excluded]
        self.xtable.setRowCount(len(rows))
        for r, f in enumerate(rows):
            vals = [f.category, f.value, f"{f.total}", f.excl, f.excl_note,
                    ", ".join(os.path.basename(p) for p in f.counts)]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                it.setData(Qt.UserRole, f.key)
                it.setToolTip(v)
                if c in (2, 3):
                    it.setTextAlignment(Qt.AlignCenter)
                if c == 3 and v == "늘 제외":
                    it.setForeground(QColor("#1E3A6E"))
                self.xtable.setItem(r, c, it)
        self.x_summary.setText(f"제외한 정보 {len(rows)}개 · {sum(f.total for f in rows)}곳 (가리지 않음)" if rows
                               else "제외한 정보가 없습니다. [찾은 개인정보]에서 줄을 고른 뒤 [제외 지정]을 누르세요.")
        self.tabs.setTabText(self.tabs.indexOf(self.xtable.parentWidget()), f"제외 목록 ({len(rows)})" if rows else "제외 목록")

    def refresh_mapping(self):
        self.fill_table()
        self.render_preview()
        self.fill_guideline()

    def guide_rows(self):
        opts = {"visual": self.c_visual.isChecked() and not self.c_fast.isChecked(),
                "recheck": self.c_recheck.isChecked() and not self.c_fast.isChecked(), "map_saved": self.c_map.isChecked(),
                "ner": self.c_ner.isChecked(), "scrub_meta": self.s.data.get("scrub_meta", True)}
        special = self.collector.special if self.collector else {}
        return guideline.check(self.methods(), self.s.name_style(), self.findings, special, opts)

    def fill_guideline(self):
        if not hasattr(self, "gtable"):
            return
        rows = self.guide_rows()
        self.gtable.setRowCount(len(rows))
        col = {guideline.OK: "#1E7B46", guideline.WARN: "#B26A00", guideline.BAD: "#C0392B"}
        for r, row in enumerate(rows):
            for c, v in enumerate(row):
                it = QTableWidgetItem(v)
                it.setToolTip(v)
                if c == 2:
                    it.setTextAlignment(Qt.AlignCenter)
                    it.setForeground(QColor(col.get(v, "#1F2430")))
                self.gtable.setItem(r, c, it)
        self.gtable.resizeRowsToContents()
        self.g_summary.setText(guideline.summary(rows))
        bad = any(r[2] == guideline.BAD for r in rows)
        i = self.tabs.indexOf(self.gtable.parentWidget())
        self.tabs.setTabText(i, "가이드라인 점검 ✗" if bad else "가이드라인 점검")

    def fit_guideline(self):
        self.preset.setCurrentText("연구·학회용")
        self.apply_preset()
        for c, cb in self.method_box.items():
            cb.blockSignals(True)
            cb.setCurrentText(guideline.RESEARCH_METHODS.get(c, cb.currentText()))
            cb.blockSignals(False)
        self.c_fast.setChecked(False)
        self.c_visual.setChecked(True)
        self.c_recheck.setChecked(True)
        self.methods_changed(from_preset=True)
        self.status.setText("연구·학회용(가이드라인 기준) 처리 방식으로 맞췄습니다.")

    def table_double(self, row, col):
        if col in (1, 2, 3, 6):
            key = tuple(self.table.item(row, 0).data(Qt.UserRole))
            f = next((x for x in self.findings if x.key == key), None)
            if f:
                self.goto_finding(f, switch=True)
            return
        if col != 4:
            return
        key = tuple(self.table.item(row, 0).data(Qt.UserRole))
        f = next((x for x in self.findings if x.key == key), None)
        if not f or f.category not in NAME_CATS[:3]:
            return
        d = QDialog(self)
        d.setWindowTitle("성별·나이 입력")
        g = QGridLayout(d)
        g.setColumnMinimumWidth(0, 70)
        g.addWidget(QLabel(f"{f.category}: {f.value}"), 0, 0, 1, 2)
        sex = QComboBox()
        sex.addItems(["모름", "남", "여"])
        sex.setCurrentText(f.sex or "모름")
        age = QLineEdit("" if f.age is None else str(f.age))
        age.setPlaceholderText("만 나이 (예: 45) — 비우면 모름")
        g.addWidget(QLabel("성별"), 1, 0)
        g.addWidget(sex, 1, 1)
        g.addWidget(QLabel("나이"), 2, 0)
        g.addWidget(age, 2, 1)
        h = QLabel("결과에는 나이대(예: 40대)만 적힙니다.")
        h.setObjectName("Hint")
        g.addWidget(h, 3, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("저장")
        bb.button(QDialogButtonBox.Cancel).setText("취소")
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        g.addWidget(bb, 4, 0, 1, 2)
        d.resize(360, 0)
        if d.exec() != QDialog.Accepted:
            return
        a = age.text().strip()
        f.sex = "" if sex.currentText() == "모름" else sex.currentText()
        f.age = int(a) if a.isdigit() else None
        f.demo_src = "직접"
        if self.methods().get(f.category) != "나이·성별로":
            self.status.setText(f"'{f.category}' 처리 방식을 '나이·성별로'로 고르면 결과에 반영됩니다.")
        self.refresh_mapping()

    def next_suspect(self):
        """다음 '의심' 항목으로: 표에서 고르고, 미리보기 탭이면 그 자리가 있는 쪽을 보여 준다"""
        rows = []
        for r in range(self.table.rowCount()):
            key = tuple(self.table.item(r, 0).data(Qt.UserRole))
            f = next((x for x in self.findings if x.key == key), None)
            if f and f.level == "의심":
                rows.append((r, f))
        if not rows:
            left = sum(1 for f in self.findings if f.level == "의심" and not f.excluded)
            self.status.setText("검토할 의심 항목이 없습니다." if not left else
                                f"이 보기에는 의심 항목이 없습니다 (전체 {left}개 — 보기를 '의심만'으로)")
            return
        cur = self.table.currentRow()
        nxt = next(((r, f) for r, f in rows if r > cur), rows[0])
        self.table.selectRow(nxt[0])
        self.table.scrollToItem(self.table.item(nxt[0], 0))
        f = nxt[1]
        self.status.setText(f"의심 {rows.index(nxt) + 1}/{len(rows)} · {f.category}: {f.why or '확인 필요'}"
                            " — 맞으면 [확인함], 아니면 체크를 끄세요")
        if self.tabs.currentWidget() is self.pv_tab:
            self.goto_finding(f, switch=False)

    def mark_reviewed(self):
        keys = self._selected_keys(self.table, 0)
        n = 0
        for f in self.findings:
            if f.key in keys and f.level == "의심":
                f.level, n = "확인함", n + 1
        if n:
            self.fill_table()
            self.fill_guideline()
            self.status.setText(f"{n}개를 확인함으로 표시했습니다. 남은 의심 "
                                f"{sum(1 for f in self.findings if f.level == '의심' and not f.excluded)}개")
            self.next_suspect()

    def goto_finding(self, f, switch=True):
        """값이 처음 나오는 파일·쪽을 미리보기에 띄운다"""
        cv = compact(f.value)
        for path in self.files:
            d = self.docs.get(path)
            if not d or path not in f.counts:
                continue
            page = -1
            for i, vp in enumerate(d.vpages):
                if not vp.skipped and (f.value in vp.page_text or cv in compact(vp.page_text)):
                    page = i
                    break
            fi = self.pv_file.findData(path)
            if fi < 0:
                continue
            self.pv_file.setCurrentIndex(fi)
            pi = self.pv_page.findData(page)
            if pi >= 0:
                self.pv_page.setCurrentIndex(pi)
            if switch:
                self.tabs.setCurrentWidget(self.pv_tab)
            self.status.setText(f"'{f.category}' 자리: {d.name}" + (f" · {page + 1}쪽" if page >= 0 else ""))
            return

    def ask_off_reason(self, n=1):
        """자동 가림을 끌 때 사유를 고르게 한다. 취소하면 None"""
        d = QDialog(self)
        d.setWindowTitle("가림 해제 사유")
        g = QGridLayout(d)
        g.setColumnMinimumWidth(0, 60)
        g.addWidget(QLabel(f"자동으로 찾은 {n}개의 가림을 끕니다. 사유를 골라 주세요." if n > 1
                           else "자동으로 찾은 값의 가림을 끕니다. 사유를 골라 주세요."), 0, 0, 1, 2)
        cb = QComboBox()
        cb.addItems(OFF_REASONS)
        memo = QLineEdit()
        memo.setPlaceholderText("메모 (선택)")
        g.addWidget(QLabel("사유"), 1, 0)
        g.addWidget(cb, 1, 1)
        g.addWidget(QLabel("메모"), 2, 0)
        g.addWidget(memo, 2, 1)
        h = QLabel("사유는 처리 보고서와 작업 기록에 건수로만 남아, 나중에 규칙을 고치는 데 쓰입니다.")
        h.setObjectName("Hint")
        h.setWordWrap(True)
        g.addWidget(h, 3, 0, 1, 2)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("가림 끄기")
        bb.button(QDialogButtonBox.Cancel).setText("취소")
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        g.addWidget(bb, 4, 0, 1, 2)
        d.resize(380, 0)
        if d.exec() != QDialog.Accepted:
            return None
        return cb.currentText() + (f" · {memo.text().strip()}" if memo.text().strip() else "")

    def table_toggled(self, item):
        if item.column() != 0:
            return
        key = tuple(item.data(Qt.UserRole))
        on = item.checkState() == Qt.Checked
        f = next((x for x in self.findings if x.key == key), None)
        if not f:
            return
        if not on and f.source != "직접":
            why = self.ask_off_reason()
            if why is None:
                self.table.blockSignals(True)
                item.setCheckState(Qt.Checked)
                self.table.blockSignals(False)
                return
            f.off_note = why
        elif on:
            f.off_note = ""
        f.enabled = on
        if f.level == "의심":
            f.level = "확인함"  # 켜든 끄든 사람이 본 것
        self.refresh_mapping()

    def set_all(self, v):
        flt = self.filter.currentText()
        targets = [f for f in self.findings
                   if flt in ("전체", f.category) or (flt == "의심만" and f.level == "의심")]
        why = ""
        if not v and any(f.enabled and f.source != "직접" for f in targets):
            why = self.ask_off_reason(sum(1 for f in targets if f.enabled))
            if why is None:
                return
        for f in targets:
            if f.enabled != v:
                f.off_note = why if not v else ""
            f.enabled = v
        self.refresh_mapping()

    def table_menu(self, pos):
        r = self.table.rowAt(pos.y())
        if r < 0:
            return
        key = tuple(self.table.item(r, 0).data(Qt.UserRole))
        m = QMenu(self)
        a1 = m.addAction("단어장: 늘 가릴 단어로 저장")
        a2 = m.addAction("제외 대상으로 지정…")
        m.addSeparator()
        sub = m.addMenu("항목 바꾸기")
        acts = {sub.addAction(c): c for c in CATEGORIES if c != key[0]}
        a = m.exec(self.table.viewport().mapToGlobal(pos))
        f = next((x for x in self.findings if x.key == key), None)
        if not a or not f:
            return
        if a == a1:
            if [f.category, f.value] not in self.s["always_words"]:
                self.s["always_words"].append([f.category, f.value])
                self.s.save()
            self.status.setText(f"단어장에 저장했습니다: {f.value}")
        elif a == a2:
            sel = self._selected_keys(self.table, 0)
            self.exclude_keys(sel if key in sel else [key])
        elif a in acts:
            f.category = acts[a]
            self.refresh_mapping()

    # 제외 대상 ---------------------------------------------------------
    def _selected_keys(self, table, col):
        keys = []
        for r in sorted({i.row() for i in table.selectedIndexes()}):
            it = table.item(r, col)
            if it is not None and it.data(Qt.UserRole):
                k = tuple(it.data(Qt.UserRole))
                if k not in keys:
                    keys.append(k)
        return keys

    def exclude_selected(self):
        keys = self._selected_keys(self.table, 0)
        if not keys:
            QMessageBox.information(self, "제외 지정", "표에서 제외할 줄을 먼저 고르세요. (Ctrl·Shift로 여러 줄)")
            return
        self.exclude_keys(keys)

    def exclude_keys(self, keys):
        ans = ask_exclude(self, len(keys))
        if not ans:
            return
        kind, note = ans
        changed = False
        for f in self.findings:
            if f.key in keys:
                f.excluded, f.excl, f.excl_note = True, kind, note
                if kind == "늘 제외" and not self._saved_exclusion(f):
                    self.s["exclusions"].append([f.category, f.value, note])
                    changed = True
        if changed:
            self.s.save()
        self.status.setText(f"{len(keys)}개를 제외 대상으로 지정했습니다.")
        self.refresh_mapping()

    def _saved_exclusion(self, f):
        cv = compact(f.value)
        return next((e for e in self.s["exclusions"] if e[0] in ("전체", f.category) and compact(e[1]) == cv), None)

    def unexclude_selected(self):
        keys = self._selected_keys(self.xtable, 0)
        if not keys:
            QMessageBox.information(self, "가림으로 되돌리기", "제외 목록에서 되돌릴 줄을 먼저 고르세요.")
            return
        fs = [f for f in self.findings if f.key in keys]
        saved = [f for f in fs if f.excl == "늘 제외"]
        drop = False
        if saved:
            r = QMessageBox.question(self, "가림으로 되돌리기",
                                     f"'늘 제외'로 저장된 정보가 {len(saved)}개 있습니다.\n제외 대상 목록에서도 지울까요?\n"
                                     "(아니오: 이번 작업에서만 가림)", QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                return
            drop = r == QMessageBox.Yes
        rules_left = []
        for f in fs:
            f.excluded, f.enabled = False, True
            f.excl, f.excl_note = "되돌림", ""
            if drop and f in saved:
                e = self._saved_exclusion(f)
                if e:
                    self.s["exclusions"].remove(e)
                else:  # 값 일부로 등록된 규칙에 걸린 경우
                    cv = compact(f.value)
                    rule = next((x[1] for x in self.s["exclusions"] if compact(x[1]) in cv), None)
                    if rule:
                        rules_left.append(f"{f.value}  ← 규칙 '{rule}'")
        if drop:
            self.s.save()
        if rules_left:
            QMessageBox.information(self, "가림으로 되돌리기",
                                    "아래 값은 일부만 적은 제외 규칙에 걸려 있어 규칙은 남겨 두었습니다.\n"
                                    "규칙을 지우려면 [제외 대상 관리]에서 지워 주세요.\n\n" + "\n".join(rules_left))
        self.refresh_mapping()

    def save_selected_exclusions(self):
        keys = self._selected_keys(self.xtable, 0)
        if not keys:
            QMessageBox.information(self, "늘 제외로 저장", "제외 목록에서 저장할 줄을 먼저 고르세요.")
            return
        n = 0
        for f in self.findings:
            if f.key in keys and f.excluded:
                if not self._saved_exclusion(f):
                    self.s["exclusions"].append([f.category, f.value, f.excl_note])
                    n += 1
                f.excl = "늘 제외"
        self.s.save()
        self.status.setText(f"늘 제외에 {n}개를 저장했습니다.")
        self.fill_xtable()

    def open_exclusions(self):
        if ExclusionDialog(self, self.s).exec() and self.collector:
            # 저장된 목록을 지금 결과에 바로 반영
            probe = Collector([], [list(e) for e in self.s["exclusions"]])
            for f in self.findings:
                note = probe.exclusion_of(f.category, f.value)
                if f.excl in ("이번만", "되돌림"):
                    continue
                if note is not None:
                    f.excluded, f.excl, f.excl_note = True, "늘 제외", note
                elif f.excl == "늘 제외":
                    f.excluded, f.excl, f.excl_note = False, "", ""
            self.refresh_mapping()

    def add_manual(self):
        w = self.add_word.text().strip()
        if not w:
            return
        if not self.collector:
            QMessageBox.information(self, APP_NAME, "먼저 [개인정보 찾기]를 눌러 주세요.")
            return
        cat = self.add_cat.currentText()
        f = self.collector.add_manual(cat, w)
        f.enabled = True
        if f not in self.findings:
            self.findings.append(f)
        if self.add_keep.isChecked() and [cat, w] not in self.s["always_words"]:
            self.s["always_words"].append([cat, w])
            self.s.save()
        self.add_word.clear()
        if f.total == 0:
            self.status.setText(f"'{w}'은(는) 파일에서 찾지 못했습니다. (스캔본은 미리보기에서 직접 가려 주세요)")
        self.refresh_mapping()

    # 미리보기 -----------------------------------------------------------
    def fill_preview_files(self):
        self.pv_file.blockSignals(True)
        self.pv_file.clear()
        for p in self.files:
            if p in self.docs:
                self.pv_file.addItem(os.path.basename(p), p)
        self.pv_file.blockSignals(False)
        self.pv_file_changed()

    def preview_file_from_list(self, item):
        p = item.data(Qt.UserRole)
        i = self.pv_file.findData(p)
        if i >= 0:
            self.pv_file.setCurrentIndex(i)
            self.tabs.setCurrentWidget(self.pv_tab)

    def current_doc(self):
        p = self.pv_file.currentData()
        return self.docs.get(p)

    def pv_file_changed(self, *_):
        d = self.current_doc()
        self.pv_page.blockSignals(True)
        self.pv_page.clear()
        if d:
            if d.vpages:
                for i, vp in enumerate(d.vpages):
                    self.pv_page.addItem(page_title(vp), i)
            if not d.vpages or d.kind.startswith("문서") or d.kind == "글 파일":
                self.pv_page.insertItem(0, "글 내용", -1)
            self.pv_page.setCurrentIndex(0)
        self.pv_page.blockSignals(False)
        self.render_preview()

    def render_preview(self, *_):
        d = self.current_doc()
        if not d or self.pv_page.count() == 0:
            return
        mp = self.mapping()
        idx = self.pv_page.currentData()
        if idx is None or idx < 0:
            self.b_recog.setEnabled(False)
            self.b_target.setEnabled(False)
            self._show_text(d, mp)
            return
        vp = d.vpages[idx]
        self.b_recog.setEnabled(bool(vp.skipped))
        self.b_target.setEnabled(not vp.skipped)
        self.b_target.setChecked(vp.target)
        self.b_target.setText("이 쪽 가림: 켬" if vp.target else "이 쪽 가림: 끔")
        if self.pv_page.currentText() != page_title(vp):
            self.pv_page.setItemText(self.pv_page.currentIndex(), page_title(vp))
        for w in (self.tx_left, self.tx_right):
            w.hide()
        for w in (self.pv_left, self.pv_right):
            w.show()
        target_w = max(self.pv_left.viewport().width() - 6, 320)
        zoom = target_w / max(vp.native_size[0], 1)
        img = self.cached_render(d, vp, zoom)
        hits = vp.hits(mp)
        left = img
        if self.s.data.get("blur_orig", True) and not self._peek:
            left = blur_regions(img, [h.rect for h in hits] + [b.rect for b in vp.boxes if b.enabled], zoom)
        self.pv_left.show_page(pil_to_qpixmap(left), vp, zoom, hits, True)
        res = draw_on_image(img, hits, vp.boxes, zoom, self.s.mask_rgb(), self.s.mark_path())
        self.pv_right.show_page(pil_to_qpixmap(res), vp, zoom, [], False)
        self.fill_table_summary_only()

    def _peek_set(self, on):
        self._peek = on
        if self.s.data.get("blur_orig", True):
            bars = (self.pv_left.verticalScrollBar(), self.tx_left.verticalScrollBar())
            vals = [b.value() for b in bars]
            self.render_preview()
            for b, v in zip(bars, vals):
                b.setValue(v)

    def _sync_scroll(self, bar, val):
        if self._syncing:
            return
        self._syncing = True
        bar.setValue(val)
        self._syncing = False

    def box_drawn(self, box):
        """직접 그린 상자 안의 글자를 모든 파일에서 같이 가릴지 묻는다"""
        if not self.collector or not self.s.data.get("ask_apply_all", True):
            return
        d, vp = self.current_vpage()
        if not vp:
            return
        words = words_in_rect(d, vp, box.rect).strip()
        if not (2 <= len(compact(words)) <= 40):
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("같은 글자 모두 가리기")
        g = QGridLayout(dlg)
        g.setColumnMinimumWidth(0, 60)
        g.addWidget(QLabel("고른 자리의 글자"), 0, 0)
        val = QLineEdit(words)
        g.addWidget(val, 0, 1)
        g.addWidget(QLabel("항목"), 1, 0)
        cat = QComboBox()
        cat.addItems(CATEGORIES)
        cat.setCurrentText("등록번호" if re.fullmatch(r"[\d\-\s]+", words) else
                           ("환자 이름" if re.fullmatch(r"[가-힣]{2,3}", compact(words)) else "기타 단어"))
        g.addWidget(cat, 1, 1)
        again = QCheckBox("다음부터 묻지 않기 (상자만 그림)")
        g.addWidget(again, 2, 1)
        h = QLabel("[모든 파일에 적용]을 누르면 열린 모든 파일·쪽에서 같은 글자를 찾아 같은 방식으로 바꿉니다.")
        h.setObjectName("Hint")
        h.setWordWrap(True)
        g.addWidget(h, 3, 0, 1, 2)
        bb = QDialogButtonBox()
        b_all = bb.addButton("모든 파일에 적용", QDialogButtonBox.AcceptRole)
        bb.addButton("이 자리만", QDialogButtonBox.RejectRole)
        b_all.setDefault(True)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        g.addWidget(bb, 4, 0, 1, 2)
        dlg.resize(420, 0)
        ok = dlg.exec() == QDialog.Accepted
        if again.isChecked():
            self.s["ask_apply_all"] = False
            self.s.save()
        v = val.text().strip()
        if not ok or not v:
            return
        f = self.collector.add_manual(cat.currentText(), v)
        f.enabled, f.excluded, f.level = True, False, "확인함"
        old = self._snapshot()
        self.findings = self.collector.findings()
        self._restore_states(old)
        if f.total and box in vp.boxes and any(H._overlap(tuple(h.rect), tuple(box.rect)) for h in vp.hits(self.mapping())):
            vp.boxes.remove(box)  # 글자로 가려지므로 상자는 지움
        self.refresh_mapping()
        files = len(f.counts)
        self.status.setText(f"'{v}'을(를) {files}개 파일 {f.total}곳에서 가립니다." if f.total
                            else f"'{v}'을(를) 다른 곳에서는 찾지 못해 상자만 남겼습니다.")

    def current_vpage(self):
        d = self.current_doc()
        if not d:
            return None, None
        idx = self.pv_page.currentData()
        return d, (d.vpages[idx] if idx is not None and 0 <= idx < len(d.vpages) else None)

    def toggle_target(self):
        d, vp = self.current_vpage()
        if not vp:
            return
        vp.target_user = not vp.target
        vp.target = vp.target_user
        self.render_preview()

    def apply_targets(self):
        ro = self.s.data.get("records_only", True)
        for d in self.docs.values():
            for vp in d.vpages:
                u = getattr(vp, "target_user", None)
                vp.target = u if u is not None else ((vp.kind != "법원·기관 서류") or not ro)

    def teach_from_rect(self, rect):
        d, vp = self.current_vpage()
        if not vp:
            return
        words = words_in_rect(d, vp, rect)
        if not words:
            QMessageBox.information(self, "가르치기", "고른 자리에서 글자를 찾지 못했습니다.\n(스캔본은 먼저 인식되어 있어야 합니다)")
            return
        ans = ask_teach(self, words)
        if not ans:
            return
        label, value, cat, shape, keep = ans
        if keep and label:
            rules = self.s.data.setdefault("label_rules", [])
            if not any(compact(r[0]) == compact(label) and r[1] == cat for r in rules):
                rules.append([label, cat, shape, "미리보기에서 가르침"])
                self.s.save()
            # 규칙으로 다시 찾아 같은 서식의 다른 값도 잡는다
            from .detect import compile_rules, detect_text

            for p, t in self.collector.texts.items():
                for c2, v2 in detect_text(t, compile_rules([[label, cat, shape]])):
                    if c2 == cat:
                        self.collector.add_manual(cat, v2).source = "학습"
        f = self.collector.add_manual(cat, value)
        f.enabled, f.excluded = True, False
        old = self._snapshot()
        self.findings = self.collector.findings()
        self._restore_states(old)
        self.refresh_mapping()
        self.status.setText(f"'{value}'을(를) {cat}(으)로 가립니다." + (" 규칙도 저장했습니다." if keep and label else ""))

    def open_rules(self):
        if RulesDialog(self, self.s).exec() and self.collector:
            QMessageBox.information(self, "학습 규칙", "규칙이 바뀌었습니다. [개인정보 찾기]를 다시 누르면 반영됩니다.")

    def open_zoom(self, x, y):
        d, vp = self.current_vpage()
        if not vp:
            return
        dlg = ZoomDialog(self, d, vp, x, y, self.mapping(), self.s.mask_rgb(), self.s.mark_path())
        dlg.exec()
        self.render_preview()

    def recognize_current(self):
        d, vp = self.current_vpage()
        if not vp or not vp.skipped:
            return
        idx, opts, path = vp.src[1], self.opts(), d.path
        pos = self.pv_page.currentIndex()

        def job(progress):
            progress(f"{d.name} · {idx + 1}쪽 인식 중", 0, 1)
            text = d.recognize(idx, opts)
            found = ner_items(text, ner.find(text)) if opts.get("ner") else None
            return text, found

        def done(res):
            text, found = res
            old = self._snapshot()
            self.collector.add_text(path, text, found)
            self.findings = self.collector.findings()
            self._restore_states(old)
            self.__dict__.pop("_rcache", None)
            self.fill_table()
            self.pv_file_changed()
            self.pv_page.setCurrentIndex(pos)
            self.apply_targets()
            self.render_preview()
            n = sum(f.counts.get(path, 0) for f in self.findings)
            boxes = sum(1 for v in d.vpages for b in v.boxes)
            self._set_file_status(path, f"{n}곳" + (f", 자동 상자 {boxes}" if boxes else ""))
            self.status.setText(f"{idx + 1}쪽을 인식했습니다.")

        self._run(job, done)

    def cached_render(self, d, vp, zoom):
        key = (d.path, vp.src, round(zoom, 3))
        cache = self.__dict__.setdefault("_rcache", {})
        if key not in cache:
            if len(cache) >= 8:
                cache.pop(next(iter(cache)))
            cache[key] = vp.render(zoom)
        return cache[key]

    def fill_table_summary_only(self):
        on = [f for f in self.findings if f.masked]
        nx = sum(1 for f in self.findings if f.excluded)
        nbox = sum(1 for d in self.docs.values() for vp in d.vpages for b in vp.boxes if b.enabled)
        self.summary.setText(f"찾은 값 {len(self.findings) - nx}개 (가림 {len(on)}개) · 바꿀 곳 {sum(f.total for f in on)}곳"
                             + (f" · 가림 상자 {nbox}개" if nbox else "") + (f" · 제외 {nx}개" if nx else ""))

    def _show_text(self, d, mp):
        for w in (self.pv_left, self.pv_right):
            w.hide()
        for w in (self.tx_left, self.tx_right):
            w.show()
        text = d.preview_text()[:200000]
        spans = find_spans(text, mp)
        a, b, pos = [], [], 0
        for s, e, rep in spans:
            a.append(html.escape(text[pos:s]))
            b.append(html.escape(text[pos:s]))
            orig = text[s:e]
            if self.s.data.get("blur_orig", True) and not self._peek:
                orig = "▒" * max(2, len(orig))  # 원본도 개인정보 자리는 가려 보여 줌
            a.append(f"<span style='background:#DCE6FB;color:#1D3F9A'>{html.escape(orig)}</span>")
            b.append(f"<span style='background:#FFF1C2;color:#7A4B00'>{html.escape(rep)}</span>")
            pos = e
        a.append(html.escape(text[pos:]))
        b.append(html.escape(text[pos:]))
        style = "<div style='font-size:10pt;line-height:150%'>"

        def fmt(parts):
            return style + "".join(parts).replace("\n", "<br>").replace("\t", " &nbsp;&nbsp; ") + "</div>"

        self.tx_left.setHtml(fmt(a))
        self.tx_right.setHtml(fmt(b))

    # 만들기 -------------------------------------------------------------
    def start_make(self):
        if not self.docs:
            return
        self._save_ui_to_settings()
        if self.r_pick.isChecked() and not os.path.isdir(self.out_dir.text()):
            QMessageBox.information(self, APP_NAME, "저장할 폴더를 골라 주세요.")
            return
        password = None
        if self.c_map.isChecked():
            password = ask_new_password(self)
            if password is None:
                return
        mapping = self.mapping()
        findings = list(self.findings)
        opts = self.opts()
        docs = [self.docs[p] for p in self.files if p in self.docs]
        only = dict(self.only_sel)
        out_mode, out_dir = ("pick" if self.r_pick.isChecked() else "same"), self.out_dir.text()
        do_check, do_report = self.c_recheck.isChecked() and not self.c_fast.isChecked(), self.c_report.isChecked()
        never = [list(e) for e in self.s["exclusions"]]
        preset = self.preset.currentText()
        methods = self.methods()
        mask_label = self.s.mask_label().replace(" (기본)", "")
        guide_rows = self.guide_rows()
        name_style = self.s.name_style()
        do_audit = self.c_audit.isChecked()
        audit_dir = self.s.data.get("audit_dir") or os.path.join(app_dir(), "작업기록")
        sus_total = sum(1 for f in findings if f.level in ("의심", "확인함") and not f.excluded)
        sus_done = sum(1 for f in findings if f.level == "확인함" and not f.excluded)
        offs = {}
        for f in findings:
            if not f.enabled and not f.excluded:
                k = (f.off_note or "사유 없음").split(" · ")[0]
                offs[k] = offs.get(k, 0) + 1
        extra_info = [
            ("인공지능 이름 찾기", "사용" if opts.get("ner") else "사용 안 함"),
            ("의심 항목 검토", f"{sus_total}개 중 {sus_done}개 확인" if sus_total else "의심 항목 없음"),
            ("자동 가림 해제", (f"{sum(offs.values())}개 (" + ", ".join(f"{k} {v}" for k, v in offs.items()) + ")")
             if offs else "없음"),
            ("문서 속성(작성자 등)", "지움" if opts.get("scrub_meta", True) else "그대로 둠"),
        ]

        def job(progress):
            now = dt.datetime.now()
            dirs, jobs, used = [], [], set()
            for d in docs:
                folder = out_dir if out_mode == "pick" else os.path.join(os.path.dirname(d.path), "비식별")
                os.makedirs(folder, exist_ok=True)
                if folder not in dirs:
                    dirs.append(folder)
                base = safe_name(replace_text(os.path.splitext(d.name)[0], mapping)[0]) + "_비식별"
                out = os.path.join(folder, base + d.ext)
                k = 2
                while os.path.exists(out) or out in used:
                    out = os.path.join(folder, f"{base}_{k}{d.ext}")
                    k += 1
                used.add(out)
                d.only_selected = bool(only.get(d.path))
                jobs.append((d, out))
            done = engine.make(jobs, mapping, opts, progress, do_check, never,
                               lambda d: [f for f in findings if d.path in f.counts])
            results = []
            for (d, _), r in zip(jobs, done):
                results.append({"name": os.path.basename(r["out"]), "src": d.name, "src_path": d.path,
                                "kind": d.kind, "out": r["out"],
                                "changed": r["changed"], "check": r["check"],
                                "warns": r["warns"] + [f"알림: {n}" for n in r.get("notes", [])]
                                + ([f"인식하지 않은 쪽 {d.skipped_count}쪽은 가리지 않았습니다"]
                                   if d.skipped_count and not d.only_selected else [])})
            stamp = now.strftime("%Y%m%d_%H%M")
            first = dirs[0] if dirs else os.getcwd()
            map_path = rep_path = None
            if password:
                progress("대응표 잠그는 중", 0, 1)
                rows = [{"category": f.category, "value": f.value, "replacement": mapping[f.value][0],
                         "files": ", ".join(os.path.basename(p) for p in f.counts)}
                        for f in findings if f.masked and f.value in mapping]
                map_path = os.path.join(first, f"가명대응표_{stamp}.deidmap")
                secure.save_map(map_path, password, rows, {"time": now.strftime("%Y-%m-%d %H:%M"), "preset": preset})
            if do_report:
                counts = {}
                for f in findings:
                    if f.masked and f.value in mapping:
                        a, b = counts.get(f.category, (0, 0))
                        counts[f.category] = (a + 1, b + f.total)
                boxes = {}
                for d in docs:
                    for vp in d.vpages:
                        for bx in vp.boxes:
                            if bx.enabled:
                                boxes[bx.kind] = boxes.get(bx.kind, 0) + 1
                rep_path = os.path.join(first, f"비식별_처리보고서_{stamp}.pdf")
                report.make_report(rep_path, {"time": now, "preset": preset, "methods": methods, "files": results,
                                              "counts": counts, "boxes": boxes, "visual": opts["visual"],
                                              "recheck": do_check, "map_saved": bool(password), "mask_label": mask_label,
                                              "excluded": (sum(1 for f in findings if f.excluded),
                                                           sum(f.total for f in findings if f.excluded)),
                                              "guide": guide_rows, "extra": extra_info})
            log_path = None
            if do_audit:
                progress("작업 기록 남기는 중", 0, 1)
                try:
                    data = audit.build({"time": now, "app_ver": APP_VER, "rule_ver": RULE_VER, "preset": preset,
                                        "methods": methods, "name_style": name_style, "mask_label": mask_label,
                                        "options": {"서명·도장·바코드 가림": opts["visual"], "재검사": do_check,
                                                    "인공지능 이름 찾기": bool(opts.get("ner")),
                                                    "문서 속성 지우기": bool(opts.get("scrub_meta", True)),
                                                    "빠른 모드": bool(opts.get("fast")),
                                                    "대응표 저장": bool(password), "처리 보고서": do_report},
                                        "files": results, "findings": findings, "guide": guide_rows})
                    log_path = audit.save(audit_dir, data, now.strftime("%Y%m%d_%H%M%S"))
                except Exception as e:  # noqa: BLE001
                    log_path = f"(저장 실패: {e})"
            return results, dirs, map_path, rep_path, log_path

        self.status.setText("비식별 파일을 만드는 중…")
        self._run(job, self._made)

    def _made(self, res):
        results, dirs, map_path, rep_path, log_path = res
        ok = sum(1 for r in results if r["check"] not in ("실패",))
        warn = [r for r in results if r["warns"]]
        lines = [f"[{dt.datetime.now():%Y-%m-%d %H:%M}] 비식별 파일 {ok}/{len(results)}개 완료"]
        for r in results:
            lines.append(f"  • {r['src']} → {os.path.basename(r['out'])}  (바꾼 곳 {r['changed']} · 재검사 {r['check']})")
            for w in r["warns"]:
                lines.append(f"      ! {w}")
        if map_path:
            lines.append(f"  • 가명 대응표: {map_path}")
        if rep_path:
            lines.append(f"  • 처리 보고서: {rep_path}")
        if log_path:
            lines.append(f"  • 작업 기록: {log_path}")
        self.log.appendPlainText("\n".join(lines) + "\n")
        self.tabs.setCurrentWidget(self.log)
        self.status.setText(f"완료 · {ok}개 파일")
        box = QMessageBox(self)
        box.setWindowTitle("완료")
        msg = f"비식별 파일 {ok}개를 만들었습니다."
        if warn:
            msg += f"\n\n다시 검사에서 확인이 필요한 파일이 {len(warn)}개 있습니다.\n[처리 결과] 탭에서 확인해 주세요."
            box.setIcon(QMessageBox.Warning)
        box.setText(msg)
        open_btn = box.addButton("저장 폴더 열기", QMessageBox.AcceptRole)
        box.addButton("닫기", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() == open_btn and dirs:
            if sys.platform == "win32":
                os.startfile(dirs[0])  # noqa: S606

    # 끝낼 때 --------------------------------------------------------------
    def closeEvent(self, e):
        try:
            self._save_ui_to_settings()
        except Exception:  # noqa: BLE001
            pass
        for d in self.docs.values():
            try:
                if hasattr(d, "doc"):
                    d.doc.close()
            except Exception:  # noqa: BLE001
                pass
        self.docs.clear()
        engine.shutdown()
        secure.wipe_dir(session_tmp())
        cleanup_tmp()
        super().closeEvent(e)


def main():
    files = [a for a in sys.argv[1:] if a and not a.startswith("-")]
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    # 이미 켜져 있으면 그 창에 파일을 넘긴다(탐색기에서 여러 파일 선택 시)
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if sock.waitForConnected(300):
        sock.write("\n".join(files).encode("utf-8"))
        sock.waitForBytesWritten(1000)
        sock.disconnectFromServer()
        return 0
    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer()
    server.listen(SERVER_NAME)
    app.setStyleSheet(QSS)
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    icon = os.path.join(base, "assets", "icon.ico")
    if os.path.exists(icon):
        app.setWindowIcon(QIcon(icon))
    f = QFont("Malgun Gothic", 10)
    app.setFont(f)
    w = MainWindow(files)

    def on_conn():
        c = server.nextPendingConnection()

        def read():
            data = bytes(c.readAll()).decode("utf-8")
            w.add_paths([x for x in data.split("\n") if x])

        c.readyRead.connect(read)

    server.newConnection.connect(on_conn)
    scr = app.primaryScreen()
    a = scr.availableGeometry() if scr else None
    if a is not None and (a.width() <= 1400 or a.height() <= 1000):
        w.showMaximized()  # 17인치 등 작은 화면은 꽉 채워 연다
    else:
        w.show()
    QTimer.singleShot(300, engine.warm_up)
    rc = app.exec()
    cleanup_tmp()
    return rc


_unused = (QAction,)
