"""의무기록 비식별 도우미 화면."""
from __future__ import annotations

import datetime as dt
import html
import os
import sys
import traceback

from PIL import Image
from PySide6.QtCore import QObject, QRectF, Qt, QThread, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QIcon, QImage, QPen, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QFileDialog, QFrame, QGraphicsRectItem, QGraphicsScene, QGraphicsView, QGridLayout, QGroupBox,
    QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QTextEdit, QToolButton, QVBoxLayout, QWidget,
)

from . import engine, ocr, report, secure, shell
from .config import APP_NAME, APP_VER, DEVELOPER, MASK_COLORS, Settings, app_dir
from .detect import CATEGORIES, METHODS, VISUAL_KINDS, Collector, build_mapping, find_spans, replace_text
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
        if not self.editable or not self.vpage:
            return super().mousePressEvent(e)
        it = self._item_at(e.position().toPoint())
        if e.button() == Qt.RightButton:
            if it and it.box.kind == "manual":
                self.vpage.boxes.remove(it.box)
                self.changed.emit()
            return
        if e.button() == Qt.LeftButton:
            self._start = self.mapToScene(e.position().toPoint())
            self._clicked = it
            self._rubber = QGraphicsRectItem(QRectF(self._start, self._start))
            self._rubber.setPen(QPen(COLORS["manual"], 2, Qt.DashLine))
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
        self.vpage.boxes.append(VBox("manual", (r.left() / z, r.top() / z, r.right() / z, r.bottom() / z)))
        self.changed.emit()


# ── 대화상자 ────────────────────────────────────────
class WordBookDialog(QDialog):
    def __init__(self, parent, settings: Settings):
        super().__init__(parent)
        self.setWindowTitle("단어장")
        self.resize(640, 520)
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

        g2 = QGroupBox("가리지 않을 단어")
        v2 = QVBoxLayout(g2)
        v2.addWidget(self._hint("병원 대표번호·병원 주소·진료과 이름처럼 잡히면 안 되는 말을 넣어 두세요. 이 말이 들어간 값은 찾지 않습니다."))
        self.l2 = QListWidget()
        self.l2.addItems(settings["never_words"])
        v2.addWidget(self.l2)
        r2 = QHBoxLayout()
        self.w2 = QLineEdit()
        self.w2.setPlaceholderText("단어 입력 (예: 032-340-)")
        b2 = QPushButton("추가")
        b2d = QPushButton("선택 지우기")
        b2.clicked.connect(lambda: (self.w2.text().strip() and self.l2.addItem(self.w2.text().strip()), self.w2.clear()))
        self.w2.returnPressed.connect(b2.click)
        b2d.clicked.connect(lambda: [self.l2.takeItem(self.l2.row(i)) for i in self.l2.selectedItems()])
        for w in (self.w2, b2, b2d):
            r2.addWidget(w)
        v2.addLayout(r2)
        lay.addWidget(g2)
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
        self.s["never_words"] = [self.l2.item(i).text() for i in range(self.l2.count())]
        self.s.save()
        super().accept()


class SettingsDialog(QDialog):
    def __init__(self, parent, settings: Settings):
        super().__init__(parent)
        self.setWindowTitle("설정")
        self.resize(620, 560)
        self.s = settings
        lay = QVBoxLayout(self)
        g = QGroupBox("처리")
        grid = QGridLayout(g)
        grid.setColumnMinimumWidth(0, 120)
        grid.setColumnStretch(1, 1)
        grid.addWidget(self._lab("가림 상자 색"), 0, 0)
        self.color = QComboBox()
        self.color.addItems(list(MASK_COLORS))
        self.color.setCurrentText(settings["mask_color"])
        self.color.setFixedWidth(160)
        grid.addWidget(self.color, 0, 1, Qt.AlignLeft)
        grid.addWidget(self._lab("글자 인식"), 1, 0)
        self.force = QCheckBox("글자가 있는 PDF도 스캔본처럼 글자 인식으로 처리")
        self.force.setChecked(settings["force_ocr"])
        grid.addWidget(self.force, 1, 1)
        st = "사용 가능 (윈도우 내장, 인터넷 연결 없음)" if ocr.available() else ocr.error()
        lb = QLabel(st)
        lb.setObjectName("Hint")
        lb.setWordWrap(True)
        grid.addWidget(lb, 2, 1)
        lay.addWidget(g)

        gm = QGroupBox("가림 표시")
        gl = QGridLayout(gm)
        gl.setColumnMinimumWidth(0, 120)
        gl.setColumnStretch(1, 1)
        self.r_box = QRadioButton("색 상자만")
        self.r_mark = QRadioButton("마크 넣기 (가린 자리마다 마크 표시)")
        bg = QButtonGroup(self)
        bg.addButton(self.r_box)
        bg.addButton(self.r_mark)
        (self.r_mark if settings["mask_style"] == "마크" else self.r_box).setChecked(True)
        gl.addWidget(self._lab("표시 방식"), 0, 0)
        gl.addWidget(self.r_box, 0, 1)
        gl.addWidget(self.r_mark, 1, 1)
        gl.addWidget(self._lab("마크 그림"), 2, 0)
        mrow = QHBoxLayout()
        self.mark_view = QLabel()
        self.mark_view.setFixedSize(120, 56)
        self.mark_view.setAlignment(Qt.AlignCenter)
        self.mark_view.setStyleSheet("background:#1E3A6E;border-radius:6px;color:#C9D4EA;")
        b_pick = QPushButton("그림 고르기")
        b_pick.clicked.connect(self._pick_mark)
        b_clear = QPushButton("지우기")
        b_clear.clicked.connect(lambda: self._set_mark(""))
        mrow.addWidget(self.mark_view)
        mrow.addWidget(b_pick)
        mrow.addWidget(b_clear)
        mrow.addStretch(1)
        gl.addLayout(mrow, 2, 1)
        mh = QLabel("병원 UI 마크처럼 배경이 투명한 PNG 그림이 가장 잘 어울립니다. 마크는 위의 상자 색 위에 얹힙니다.\n"
                    "PDF·그림·스캔본의 가린 자리에 표시되며, 한글·워드·엑셀 글자 문서는 글자로만 바뀝니다.")
        mh.setObjectName("Hint")
        mh.setWordWrap(True)
        gl.addWidget(mh, 3, 1)
        self.mark_file = settings["mark_file"]
        self._show_mark()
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
        lay.addWidget(bb)

    def _lab(self, t):
        lb = QLabel(t)
        lb.setFixedWidth(120)
        return lb

    def _pick_mark(self):
        p, _ = QFileDialog.getOpenFileName(self, "마크 그림 고르기", "", "그림 (*.png *.jpg *.jpeg *.bmp)")
        if not p:
            return
        try:
            from PIL import Image

            im = Image.open(p).convert("RGBA")
            im.thumbnail((800, 800))
            dst = os.path.join(app_dir(), "mark.png")
            im.save(dst, "PNG")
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
        self.s["mask_color"] = self.color.currentText()
        self.s["force_ocr"] = self.force.isChecked()
        self.s["mark_file"] = self.mark_file
        self.s["mask_style"] = "마크" if self.r_mark.isChecked() and self.mark_file else "색 상자"
        self.s.save()
        super().accept()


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
        self.resize(760, 520)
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


# ── 본 화면 ─────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self, files: list[str]):
        super().__init__()
        self.s = Settings()
        self.setWindowTitle(f"{APP_NAME} {APP_VER}")
        self.resize(1260, 900)
        self.setAcceptDrops(True)
        self.files: list[str] = []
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
        for text, fn in (("단어장", self.open_wordbook), ("설정", self.open_settings), ("대응표 열기", self.open_map)):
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
        g1 = QGroupBox("① 파일")
        v1 = QVBoxLayout(g1)
        self.flist = QListWidget()
        self.flist.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.flist.itemDoubleClicked.connect(self.preview_file_from_list)
        self.flist.setMinimumHeight(130)
        v1.addWidget(self.flist)
        hint = QLabel("파일이나 폴더를 끌어다 놓으세요.\nPDF · 스캔본 · 그림 · 한글 · 워드 · 엑셀 · 파워포인트 · 텍스트")
        hint.setObjectName("Hint")
        v1.addWidget(hint)
        r = QGridLayout()
        for i, (text, fn) in enumerate((("파일 추가", self.pick_files), ("폴더 추가", self.pick_folder),
                                        ("선택 빼기", self.remove_selected), ("모두 비우기", self.clear_files))):
            b = QPushButton(text)
            b.clicked.connect(fn)
            r.addWidget(b, i // 2, i % 2)
        v1.addLayout(r)
        lv.addWidget(g1, 3)

        g2 = QGroupBox("② 항목별 처리 방식")
        grid = QGridLayout(g2)
        grid.setVerticalSpacing(5)
        grid.setHorizontalSpacing(8)
        self.method_box = {}
        for i, c in enumerate(CATEGORIES):
            r, col = i % 4, (i // 4) * 2
            lb = QLabel(c)
            lb.setFixedWidth(78)
            grid.addWidget(lb, r, col)
            cb = QComboBox()
            cb.addItems(METHODS)
            cb.currentTextChanged.connect(self.methods_changed)
            grid.addWidget(cb, r, col + 1)
            self.method_box[c] = cb
        self.example = QLabel()
        self.example.setObjectName("Hint")
        self.example.setWordWrap(True)
        grid.addWidget(self.example, 4, 0, 1, 4)
        lv.addWidget(g2, 0)

        g3 = QGroupBox("③ 선택 기능")
        v3 = QVBoxLayout(g3)
        self.c_visual = QCheckBox("서명·도장·바코드 자리 자동 가림")
        self.c_recheck = QCheckBox("만든 뒤 다시 검사해 남은 개인정보 경고")
        self.c_report = QCheckBox("처리 보고서 PDF 만들기")
        self.c_map = QCheckBox("가명 대응표를 비밀번호로 잠가 저장")
        for c in (self.c_visual, self.c_recheck, self.c_report, self.c_map):
            v3.addWidget(c)
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color:#E3E7EF")
        v3.addWidget(line)
        self.r_same = QRadioButton("원본 폴더 안 '비식별' 폴더에 저장")
        self.r_pick = QRadioButton("저장 폴더 직접 고르기")
        grp = QButtonGroup(self)
        grp.addButton(self.r_same)
        grp.addButton(self.r_pick)
        v3.addWidget(self.r_same)
        hp = QHBoxLayout()
        hp.addWidget(self.r_pick)
        self.out_dir = QLineEdit()
        self.out_dir.setReadOnly(True)
        bdir = QPushButton("…")
        bdir.setFixedWidth(34)
        bdir.clicked.connect(self.pick_out_dir)
        v3.addLayout(hp)
        hp2 = QHBoxLayout()
        hp2.addWidget(self.out_dir)
        hp2.addWidget(bdir)
        v3.addLayout(hp2)
        lv.addWidget(g3, 0)
        body.addWidget(left)

        # 오른쪽
        self.tabs = QTabWidget()
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(4, 14, 14, 6)
        rv.addWidget(self.tabs)
        body.addWidget(right)
        body.setSizes([420, 840])

        # 찾은 개인정보
        tf = QWidget()
        tv = QVBoxLayout(tf)
        top = QHBoxLayout()
        self.summary = QLabel("파일을 넣고 [개인정보 찾기]를 누르세요.")
        top.addWidget(self.summary, 1)
        top.addWidget(QLabel("보기"))
        self.filter = QComboBox()
        self.filter.addItems(["전체"] + CATEGORIES)
        self.filter.setFixedWidth(130)
        self.filter.currentTextChanged.connect(self.fill_table)
        top.addWidget(self.filter)
        for text, val in (("모두 선택", True), ("모두 해제", False)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, v=val: self.set_all(v))
            top.addWidget(b)
        tv.addLayout(top)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["가림", "항목", "찾은 내용", "바뀔 내용", "횟수", "찾은 방법"])
        hh = self.table.horizontalHeader()
        for i, w in enumerate((52, 110, 0, 0, 70, 90)):
            if w:
                hh.setSectionResizeMode(i, QHeaderView.Fixed)
                self.table.setColumnWidth(i, w)
            else:
                hh.setSectionResizeMode(i, QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemChanged.connect(self.table_toggled)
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

        # 미리보기
        pv = QWidget()
        pl = QVBoxLayout(pv)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("파일"))
        self.pv_file = QComboBox()
        self.pv_file.setMinimumWidth(260)
        self.pv_file.currentIndexChanged.connect(self.pv_file_changed)
        bar.addWidget(self.pv_file, 1)
        bar.addWidget(QLabel("쪽"))
        self.pv_page = QComboBox()
        self.pv_page.setFixedWidth(150)
        self.pv_page.currentIndexChanged.connect(self.render_preview)
        bar.addWidget(self.pv_page)
        for text, d in (("◀", -1), ("▶", 1)):
            b = QPushButton(text)
            b.setFixedWidth(36)
            b.clicked.connect(lambda _=False, d=d: self.pv_page.setCurrentIndex(
                max(0, min(self.pv_page.count() - 1, self.pv_page.currentIndex() + d))))
            bar.addWidget(b)
        pl.addLayout(bar)
        self.pv_hint = QLabel("왼쪽(원본)에서 끌어서 상자를 그리면 가려집니다 · 자동 상자는 눌러서 켜고 끄기 · 직접 그린 상자는 오른쪽 클릭으로 지우기 · Ctrl+휠로 확대")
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
        self.tx_left = QTextEdit()
        self.tx_right = QTextEdit()
        for t in (self.tx_left, self.tx_right):
            t.setReadOnly(True)
        lw = QWidget()
        lwl = QVBoxLayout(lw)
        lwl.setContentsMargins(0, 0, 0, 0)
        lwl.addWidget(self._cap("원본"))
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
            cb.setCurrentText(self.s["methods"].get(c, "전체 가림"))
            cb.blockSignals(False)
        self.c_visual.setChecked(self.s["visual"])
        self.c_recheck.setChecked(self.s["recheck"])
        self.c_report.setChecked(self.s["report"])
        self.c_map.setChecked(self.s["save_map"])
        (self.r_pick if self.s["out_mode"] == "pick" else self.r_same).setChecked(True)
        self.out_dir.setText(self.s["out_dir"])
        self._update_example()

    def _save_ui_to_settings(self):
        self.s["methods"] = self.methods()
        self.s["visual"] = self.c_visual.isChecked()
        self.s["recheck"] = self.c_recheck.isChecked()
        self.s["report"] = self.c_report.isChecked()
        self.s["save_map"] = self.c_map.isChecked()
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

    def apply_preset(self):
        p = self.s.presets().get(self.preset.currentText())
        if not p:
            return
        for c, cb in self.method_box.items():
            cb.blockSignals(True)
            cb.setCurrentText(p["methods"].get(c, "전체 가림"))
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
        self.s["preset"] = name
        self.s.save()
        self._refresh_presets()
        self.preset.setCurrentText(name)

    def delete_preset(self):
        name = self.preset.currentText()
        if name not in self.s["user_presets"]:
            QMessageBox.information(self, "용도 지우기", "직접 저장한 용도만 지울 수 있습니다.")
            return
        del self.s["user_presets"][name]
        self.s["preset"] = "직접 설정"
        self.s.save()
        self._refresh_presets()

    def methods_changed(self, *_a, from_preset=False):
        if not from_preset:
            p = self.s.presets().get(self.preset.currentText())
            if p and p["methods"] != self.methods():
                self.preset.setCurrentText("직접 설정")
        self._update_example()
        self.refresh_mapping()

    def _update_example(self):
        ex = {"부분 가림": "홍○동 · 850101-1****** · 010-****-5678",
              "전체 가림": "●●● · ******-******* · 검정 상자",
              "가명": "환자A · [주민번호-1] · [연락처-1]"}
        used = sorted(set(self.methods().values()), key=METHODS.index)
        self.example.setText("예) " + "\n예) ".join(f"{m}: {ex[m]}" for m in used))

    def open_wordbook(self):
        if WordBookDialog(self, self.s).exec():
            if self.collector:
                QMessageBox.information(self, "단어장", "단어장이 바뀌었습니다. [개인정보 찾기]를 다시 누르면 반영됩니다.")

    def open_settings(self):
        if SettingsDialog(self, self.s).exec():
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
        for i in range(self.flist.count()):
            it = self.flist.item(i)
            if it.data(Qt.UserRole) == path:
                it.setText(f"{os.path.basename(path)}    — {text}")
                if color:
                    it.setForeground(QColor(color))

    # 찾기 -------------------------------------------------------------
    def opts(self):
        return {"visual": self.c_visual.isChecked(), "force_ocr": self.s["force_ocr"], "mask_color": self.s.mask_rgb(),
                "mark": self.s.mark_path(), "tmp": session_tmp()}

    def _run(self, fn, done):
        self.b_find.setEnabled(False)
        self.b_make.setEnabled(False)
        self.bar.setRange(0, 0)
        self.thread = QThread()
        self.worker = Worker(fn)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._progress)
        self.worker.done.connect(done)
        self.worker.failed.connect(self._failed)
        for sig in (self.worker.done, self.worker.failed):
            sig.connect(self.thread.quit)
        self.thread.finished.connect(self._idle)
        self.thread.start()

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
        never = list(self.s["never_words"])
        old = {f.key: f.enabled for f in self.findings}
        old_manual = [(f.category, f.value) for f in self.findings if f.source == "직접"]

        def job(progress):
            docs, errors = engine.analyze(files, opts, progress)
            col = Collector(always, never)
            for p in files:
                if p in docs:
                    col.add_text(p, docs[p].text)
            for cat, v in old_manual:
                col.add_manual(cat, v)
            return docs, errors, col, old

        self.status.setText("개인정보를 찾는 중…")
        self._run(job, self._analyzed)

    def _analyzed(self, res):
        self.docs, self.errors, self.collector, old = res
        self.__dict__.pop("_rcache", None)
        self.findings = self.collector.findings()
        for f in self.findings:
            if f.key in old:
                f.enabled = old[f.key]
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
        self.status.setText(f"찾기 완료 · 파일 {len(self.docs)}개")
        self.tabs.setCurrentIndex(0)

    # 표 ---------------------------------------------------------------
    def mapping(self):
        return build_mapping(self.findings, self.methods())

    def fill_table(self, *_):
        if not self.collector:
            return
        mp = self.mapping()
        flt = self.filter.currentText()
        rows = [f for f in self.findings if flt == "전체" or f.category == flt]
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
            vals = [f.category, f.value, rep, f"{f.total}", f.source]
            for c, v in enumerate(vals, start=1):
                it = QTableWidgetItem(v)
                it.setToolTip("\n".join(f"{os.path.basename(p)}: {n}곳" for p, n in f.counts.items()) if c == 2 else v)
                if c in (4, 5):
                    it.setTextAlignment(Qt.AlignCenter)
                if not f.enabled:
                    it.setForeground(QColor("#A0A6B2"))
                self.table.setItem(r, c, it)
        self.table.blockSignals(False)
        on = [f for f in self.findings if f.enabled]
        nbox = sum(1 for d in self.docs.values() for vp in d.vpages for b in vp.boxes if b.enabled)
        self.summary.setText(f"찾은 값 {len(self.findings)}개 (가림 {len(on)}개) · 바꿀 곳 {sum(f.total for f in on)}곳"
                             + (f" · 가림 상자 {nbox}개" if nbox else ""))

    def refresh_mapping(self):
        self.fill_table()
        self.render_preview()

    def table_toggled(self, item):
        if item.column() != 0:
            return
        key = item.data(Qt.UserRole)
        for f in self.findings:
            if f.key == tuple(key):
                f.enabled = item.checkState() == Qt.Checked
        self.refresh_mapping()

    def set_all(self, v):
        for f in self.findings:
            if self.filter.currentText() in ("전체", f.category):
                f.enabled = v
        self.refresh_mapping()

    def table_menu(self, pos):
        r = self.table.rowAt(pos.y())
        if r < 0:
            return
        key = tuple(self.table.item(r, 0).data(Qt.UserRole))
        m = QMenu(self)
        a1 = m.addAction("단어장: 늘 가릴 단어로 저장")
        a2 = m.addAction("단어장: 가리지 않을 단어로 저장 (목록에서 뺌)")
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
            if f.value not in self.s["never_words"]:
                self.s["never_words"].append(f.value)
                self.s.save()
            self.findings.remove(f)
            self.refresh_mapping()
        elif a in acts:
            f.category = acts[a]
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
            self.tabs.setCurrentIndex(1)

    def current_doc(self):
        p = self.pv_file.currentData()
        return self.docs.get(p)

    def pv_file_changed(self, *_):
        d = self.current_doc()
        self.pv_page.blockSignals(True)
        self.pv_page.clear()
        if d:
            if d.vpages:
                for vp in d.vpages:
                    self.pv_page.addItem(vp.label)
            if not d.vpages or d.kind.startswith("문서") or d.kind == "글 파일":
                self.pv_page.insertItem(0, "글 내용")
            self.pv_page.setCurrentIndex(0)
        self.pv_page.blockSignals(False)
        self.render_preview()

    def render_preview(self, *_):
        d = self.current_doc()
        if not d or self.pv_page.count() == 0:
            return
        mp = self.mapping()
        label = self.pv_page.currentText()
        if label == "글 내용":
            self._show_text(d, mp)
            return
        vp = next((v for v in d.vpages if v.label == label), None)
        if not vp:
            return
        for w in (self.tx_left, self.tx_right):
            w.hide()
        for w in (self.pv_left, self.pv_right):
            w.show()
        target_w = max(self.pv_left.viewport().width() - 6, 320)
        zoom = target_w / max(vp.native_size[0], 1)
        img = self.cached_render(d, vp, zoom)
        hits = vp.hits(mp)
        self.pv_left.show_page(pil_to_qpixmap(img), vp, zoom, hits, True)
        res = draw_on_image(img, hits, vp.boxes, zoom, self.s.mask_rgb(), self.s.mark_path())
        self.pv_right.show_page(pil_to_qpixmap(res), vp, zoom, [], False)
        self.fill_table_summary_only()

    def cached_render(self, d, vp, zoom):
        key = (d.path, vp.src, round(zoom, 3))
        cache = self.__dict__.setdefault("_rcache", {})
        if key not in cache:
            if len(cache) >= 8:
                cache.pop(next(iter(cache)))
            cache[key] = vp.render(zoom)
        return cache[key]

    def fill_table_summary_only(self):
        on = [f for f in self.findings if f.enabled]
        nbox = sum(1 for d in self.docs.values() for vp in d.vpages for b in vp.boxes if b.enabled)
        self.summary.setText(f"찾은 값 {len(self.findings)}개 (가림 {len(on)}개) · 바꿀 곳 {sum(f.total for f in on)}곳"
                             + (f" · 가림 상자 {nbox}개" if nbox else ""))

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
            a.append(f"<span style='background:#DCE6FB;color:#1D3F9A'>{html.escape(text[s:e])}</span>")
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
        out_mode, out_dir = ("pick" if self.r_pick.isChecked() else "same"), self.out_dir.text()
        do_check, do_report = self.c_recheck.isChecked(), self.c_report.isChecked()
        never = list(self.s["never_words"])
        preset = self.preset.currentText()
        methods = self.methods()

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
                jobs.append((d, out))
            done = engine.make(jobs, mapping, opts, progress, do_check, never,
                               lambda d: [f for f in findings if d.path in f.counts])
            results = []
            for (d, _), r in zip(jobs, done):
                results.append({"name": os.path.basename(r["out"]), "src": d.name, "kind": d.kind, "out": r["out"],
                                "changed": r["changed"], "check": r["check"],
                                "warns": r["warns"] + [f"알림: {n}" for n in r.get("notes", [])]})
            stamp = now.strftime("%Y%m%d_%H%M")
            first = dirs[0] if dirs else os.getcwd()
            map_path = rep_path = None
            if password:
                progress("대응표 잠그는 중", 0, 1)
                rows = [{"category": f.category, "value": f.value, "replacement": mapping[f.value][0],
                         "files": ", ".join(os.path.basename(p) for p in f.counts)}
                        for f in findings if f.enabled and f.value in mapping]
                map_path = os.path.join(first, f"가명대응표_{stamp}.deidmap")
                secure.save_map(map_path, password, rows, {"time": now.strftime("%Y-%m-%d %H:%M"), "preset": preset})
            if do_report:
                counts = {}
                for f in findings:
                    if f.enabled:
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
                                              "recheck": do_check, "map_saved": bool(password)})
            return results, dirs, map_path, rep_path

        self.status.setText("비식별 파일을 만드는 중…")
        self._run(job, self._made)

    def _made(self, res):
        results, dirs, map_path, rep_path = res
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
        self.log.appendPlainText("\n".join(lines) + "\n")
        self.tabs.setCurrentIndex(2)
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
    w.show()
    from PySide6.QtCore import QTimer

    QTimer.singleShot(300, engine.warm_up)
    rc = app.exec()
    cleanup_tmp()
    return rc


_unused = (QAction,)
