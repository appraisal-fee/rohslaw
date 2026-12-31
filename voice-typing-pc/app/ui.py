"""화면: 항상 위에 떠 있는 작은 막대와 설정 창."""
import math
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

import json

import chartsum
import engine
import engterms
import grammar
import medterms
import mywords
import numfmt
import stats
import store
import tabular
import textproc
import aifix
import tray
import updater
import winio

VERSION = "1.1"
FONT = ("맑은 고딕", 10)
FONT_BOLD = ("맑은 고딕", 10, "bold")
BG, FG, SUB = "#20242B", "#F1F3F6", "#A9B0BC"
KEY, KEY_HOVER, LIVE, ACCENT = "#39404B", "#4A5260", "#15803D", "#3B82F6"
DOT_IDLE, DOT_LISTEN, DOT_SPEECH, DOT_BUSY = "#6B7380", "#22C55E", "#FFC83D", "#3B82F6"
ON_EDGE = "#22C55E"   # 말하기가 켜져 있을 때 막대 테두리
LOCK_FG = "#93C5FD"   # 고정 칸 표시 색
DIM = "#7D8590"       # 꺼져 있을 때 흐린 글자
# 막대 색: 이름 → (바탕, 글자, 단추, 단추 위, 듣는 중 테두리, 고정 칸 표시, 흐린 글자)
THEMES = {
    "dark": ("어두움 (기본)", "#20242B", "#F1F3F6", "#39404B", "#4A5260", "#22C55E", "#93C5FD", "#7D8590"),
    "light": ("밝음", "#F4F6F9", "#1B1F26", "#DDE2EA", "#CBD3DE", "#16A34A", "#1D4ED8", "#6B7380"),
    "blue": ("파랑", "#1E3A8A", "#FFFFFF", "#2D4FAE", "#3D62C4", "#FACC15", "#FDE68A", "#AFC0EA"),
    "green": ("초록", "#14532D", "#FFFFFF", "#1E6B3E", "#2A8150", "#FACC15", "#FDE68A", "#A9CDB6"),
    "orange": ("주황", "#9A3412", "#FFFFFF", "#B4461E", "#C9582B", "#FDE047", "#FEF08A", "#F1C4AC"),
    "contrast": ("높은 대비 (검정·노랑)", "#000000", "#FFFF00", "#262626", "#404040", "#FFFF00", "#00FFFF", "#C8C864"),
    "custom": ("직접 고르기", None, None, None, None, None, None, None),
}
CUSTOM_DEFAULT = {"bg": "#20242B", "fg": "#F1F3F6", "edge": "#22C55E", "lock": "#93C5FD"}


def _mix(a, b, k):
    """색 a와 b를 k만큼 섞는다 (#rrggbb)."""
    a, b = a.lstrip("#"), b.lstrip("#")
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * k) for x, y in zip(ca, cb))


def theme_colors(cfg):
    name = cfg.get("bar_theme", "dark")
    if name == "custom":
        c = dict(CUSTOM_DEFAULT, **(cfg.get("bar_colors") or {}))
        bg, fg = c["bg"], c["fg"]
        return bg, fg, _mix(bg, fg, 0.16), _mix(bg, fg, 0.26), c["edge"], c["lock"], _mix(bg, fg, 0.55)
    return THEMES.get(name, THEMES["dark"])[1:]


def apply_theme(cfg):
    """막대 색을 설정값으로 바꾼다 (모듈 색 값을 바꾸면 막대를 그리는 곳 모두 따라온다)."""
    global BG, FG, KEY, KEY_HOVER, ON_EDGE, LOCK_FG, DIM
    BG, FG, KEY, KEY_HOVER, ON_EDGE, LOCK_FG, DIM = theme_colors(cfg)
STATUS_W = 34         # 막대 안내 글 칸 너비 (글자 수 기준)
# 막대에 놓을 수 있는 단추: 키 → (글자, 설명, 너비)
BAR_BUTTONS = {
    "mode": ("작성 모드", "작성 모드 ↔ 대화 모드 바꾸기", 7),
    "mic": ("말하기", "말하기 켜고 끄기", 5),
    "min": ("—", "막대 최소화: 작은 점으로 접기 (점을 누르면 다시 펼침)", 2),
    "pin": ("칸 지정", "말이 들어갈 칸 지정: 누른 뒤 원하는 입력 칸을 클릭 (Ctrl+Alt+L은 지금 칸을 바로 지정)", 6),
    "phrases": ("문구", "자주 쓰는 문구·서식 단추 열기", 5),
    "log": ("기록", "오늘 넣은 글 보기", 5),
    "settings": ("설정", "설정 열기 (늘 둠)", 5),
    "close": ("닫기", "프로그램 끝내기", 5),
    "undo": ("지우기", "방금 말로 넣은 글 지우기", 5),
    "check": ("검사", "고른 글 맞춤법 검사 (Ctrl+Alt+K와 같음)", 5),
    "lookup": ("용어", "고른 낱말 KMLE에서 찾기 (Ctrl+Alt+M과 같음)", 5),
    "disease": ("상병", "상병 찾기 창 열기", 5),
    "soap": ("SOAP", "SOAP 서식 창 열기", 5),
    "hide": ("숨기기", "막대 숨기기 (알림 영역 아이콘으로 다시 보이기)", 5),
    "register": ("등록", "고른 글을 사전에 등록 (Ctrl+Alt+R과 같음)", 5),
    "redo": ("다시", "방금 넣은 말을 지우고 바로 다시 듣기 (Ctrl+Alt+D와 같음)", 5),
    "capture": ("읽기", "화면·그림의 글자를 읽어 넣기 (Ctrl+Alt+O와 같음)", 5),
    "camera": ("카메라", "카메라 입력 창 열기 (손짓 명령·종이 키보드)", 6),
}
PRESETS = {
    "내과": {
        "templates": [["내과 초진", "주호소:\n현병력:\n과거력:\n복용 약:\n활력징후:\n진찰 소견:\n진단:\n계획:"],
                      ["만성질환 추적", "혈압:\n혈당:\n검사 결과:\n복약 순응:\n생활습관:\n계획:"]],
        "phrases": [["투약 지속", "현재 투약 지속하며 경과 관찰함."], ["검사 예정", "다음 방문 시 혈액검사 예정."],
                    ["생활 교육", "식이·운동 등 생활습관 교육 시행함."]],
        "bar": ["mode", "mic", "phrases", "soap", "disease", "redo", "log", "settings", "close"]},
    "외과": {
        "templates": [["수술 후 경과", "POD:\n상처:\n배액:\n통증:\n식이:\n계획:"],
                      ["드레싱", "부위:\n상처 상태:\n분비물:\n처치:"]],
        "phrases": [["상처 양호", "상처 깨끗하며 발적·부종·분비물 없음."], ["드레싱 시행", "드레싱 시행함."],
                    ["배액관 유지", "배액관 유지하며 배액량 관찰함."]],
        "bar": ["mode", "mic", "phrases", "soap", "disease", "redo", "log", "settings", "close"]},
    "치과의사": {
        "templates": [["치과 초진", "주소:\n치아 번호:\n임상 소견:\n방사선 소견:\n진단:\n치료 계획:"],
                      ["치료 기록", "치아 번호:\n시술:\n마취:\n재료:\n다음 내원:"]],
        "phrases": [["구강위생 교육", "구강위생 교육 시행함."], ["주의사항 설명", "치료 후 주의사항 설명함."],
                    ["경과 관찰", "다음 내원 시 경과 관찰 예정."]],
        "bar": ["mode", "mic", "phrases", "disease", "redo", "log", "settings", "close"]},
    "간호사": {
        "templates": [["간호기록", "시간:\n관찰:\n간호 중재:\n반응:"], ["SBAR", "S:\nB:\nA:\nR:"],
                      ["활력징후", "BP:\nPR:\nRR:\nBT:\nSpO2:"]],
        "phrases": [["라운딩", "{지금} 라운딩 시행, 특이사항 없음."], ["낙상 교육", "낙상 예방 교육 시행함."],
                    ["담당의 보고", "담당의에게 보고함."]],
        "bar": ["mode", "mic", "phrases", "redo", "log", "settings", "close"]},
}
UI_SCALES = (("작게", 0.9), ("보통", 1.0), ("크게", 1.2), ("아주 크게", 1.4))
VITAL_ORDER = "수축기, 이완기, 맥박, 호흡, 체온, 산소포화도"
# 칸 채우기에서 쓸 수 있는 이름 → (활력징후 항목, 혈압이면 앞/뒤 값)
VITAL_SLOTS = {"수축기": ("bp", 0), "이완기": ("bp", 1), "혈압": ("bp", None), "맥박": ("pr", None),
               "호흡": ("rr", None), "체온": ("bt", None), "산소포화도": ("spo2", None), "혈당": ("bst", None),
               "체중": ("bw", None), "키": ("ht", None), "통증": ("nrs", None), "빈칸": (None, None)}
BAR_DEFAULT = ["mode", "mic", "pin", "phrases", "log", "settings", "min", "close"]
BAR_SMALL = ["mic", "min"]     # 작은 막대: 말하기와 최소화만
STATUS_W_SMALL = 16
DOT_PAUSE = "#9AA7BA"


COIN_SIZES = {"small": 58, "medium": 76, "large": 100}
COIN_KEY = "#010203"       # 동전 바깥(투명하게 뚫리는 색)


class CoinBar:
    """동전 모양 막대: 평소엔 작은 동전(누르면 말하기), 오른쪽 단추나 길게 누르면 둘레에 기능 단추가 펼쳐진다.
    기존 막대의 상태 글·점·고정 칸 표시는 그대로 두고(숨김), 동전이 그 상태를 따라 그린다."""

    LONG = 0.45            # 이만큼 누르고 있으면 펼친다 (초)

    def __init__(self, app):
        self.app = app
        root = app.root
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
        self.d = int(COIN_SIZES.get(app.cfg.get("coin_size", "medium"), 76) * self.scale)
        self.cv = tk.Canvas(root, width=self.d + 8, height=self.d + 8, bg=COIN_KEY, highlightthickness=0, cursor="hand2")
        self.bubble = None
        self.petals = None
        self._sig = None
        self._press = None
        self._long_job = None
        self._blink = 0
        self._last_fg = None
        self._fs_hidden = False
        self._hover = False
        self._bubble_job = None
        self.cv.bind("<ButtonPress-1>", self._down)
        self.cv.bind("<B1-Motion>", self._move)
        self.cv.bind("<ButtonRelease-1>", self._up)
        self.cv.bind("<Button-3>", lambda e: self.toggle_petals())
        self.cv.bind("<Enter>", lambda e: self._enter())
        self.cv.bind("<Leave>", lambda e: self._leave())

    # ── 붙이기·떼기 ──
    def attach(self):
        root = self.app.root
        self.app.bar_frame.pack_forget()
        root.configure(bg=COIN_KEY)
        try:
            root.attributes("-transparentcolor", COIN_KEY)
        except tk.TclError:
            pass
        self.cv.pack()
        self.draw(force=True)
        self.app.root.after(300, self._tick)

    def detach(self):
        self.close_petals()
        self._hide_bubble()
        self.cv.pack_forget()
        try:
            self.app.root.attributes("-transparentcolor", "")
        except tk.TclError:
            pass
        self.app.root.configure(bg=BG)
        self.app.bar_frame.pack()

    # ── 그리기 ──
    def _state(self):
        a = self.app
        try:
            dot = a.dot.itemcget(a.dot_id, "fill")
        except tk.TclError:
            dot = DOT_IDLE
        d = getattr(a, "dictation", None)            # 막대는 엔진보다 먼저 만들어진다
        listening = bool(d is not None and d.is_listening())
        lock = getattr(a, "lock", None)
        locked = lock is not None and (listening or lock is getattr(a, "pin", None))
        return (dot, listening, locked, self._blink % 2, BG, FG, LOCK_FG, ON_EDGE)

    def draw(self, force=False):
        sig = self._state()
        if sig == self._sig and not force:
            return
        self._sig = sig
        dot, listening, locked, blink, bg, fg, lock_fg, edge = sig
        c, d = self.cv, self.d
        c.delete("all")
        o = 4
        ring = max(3, d // 14)
        # 테두리 색: 쉬는 중 = 회색, 듣는 중 = 초록(말소리가 들리면 노랑), 창이 바뀌면 잠깐 노랗게 깜빡
        rim = dot
        if listening:
            rim = dot if dot not in (DOT_IDLE, DOT_LISTEN) else edge
        if blink:
            rim = "#FACC15"
        c.create_oval(o, o, o + d, o + d, fill=bg, outline=rim, width=ring)
        # 마이크 모양
        cx, cy = o + d / 2, o + d * 0.37
        w, h = d * 0.10, d * 0.19
        col = fg if listening else DIM
        c.create_oval(cx - w, cy - h, cx + w, cy - h + 2 * w, fill=col, outline="")
        c.create_rectangle(cx - w, cy - h + w, cx + w, cy + h - w, fill=col, outline="")
        c.create_oval(cx - w, cy + h - 2 * w, cx + w, cy + h, fill=col, outline="")
        c.create_arc(cx - w * 1.7, cy - h * 0.2, cx + w * 1.7, cy + h * 1.25, start=200, extent=140, style="arc",
                     outline=col, width=max(2, d // 30))
        c.create_line(cx, cy + h * 1.25, cx, cy + h * 1.55, fill=col, width=max(2, d // 30))
        # 아래 작은 글: 상태
        word = "듣는 중" if listening else "말하기"
        c.create_text(cx, o + d * 0.81, text=word, fill=col, font=("맑은 고딕", max(7, int(d / 12 / self.scale)), "bold"))
        # 고정 표시: 오른쪽 위 빨간 압정 배지 (제목줄 📌 핀과 같은 모양)
        if locked:
            r = d * 0.17
            bx, by = o + d * 0.85, o + d * 0.16
            c.create_oval(bx - r, by - r, bx + r, by + r, fill="#E24B4A", outline=bg, width=2)
            lw = max(2, int(d / 34))
            # 압정: 45도로 기운 바늘 + 몸통 + 머리
            c.create_line(bx - r * 0.55, by + r * 0.55, bx - r * 0.05, by + r * 0.05, fill="#FFFFFF", width=lw)
            c.create_line(bx - r * 0.30, by - r * 0.30 + r * 0.05, bx + r * 0.30 + r * 0.05, by + r * 0.30,
                          fill="#FFFFFF", width=lw + 1)
            hx, hy, hr = bx + r * 0.22, by - r * 0.22, r * 0.30
            c.create_oval(hx - hr, hy - hr, hx + hr, hy + hr, fill="#FFFFFF", outline="")

    # ── 누르기·끌기 ──
    def _down(self, e):
        a = self.app
        self._press = (e.x_root, e.y_root, time.monotonic(), e.x_root - a.root.winfo_x(), e.y_root - a.root.winfo_y(), False)
        self._long_job = a.root.after(int(self.LONG * 1000), self._long)

    def _move(self, e):
        if not self._press:
            return
        x0, y0, t0, dx, dy, moved = self._press
        if moved or abs(e.x_root - x0) > 4 or abs(e.y_root - y0) > 4:
            if self._long_job:
                self.app.root.after_cancel(self._long_job)
                self._long_job = None
            self._press = (x0, y0, t0, dx, dy, True)
            self.app.root.geometry("+%d+%d" % (e.x_root - dx, e.y_root - dy))
            self.close_petals()
            self._hide_bubble()

    def _up(self, e):  # noqa: ARG002
        a = self.app
        if self._long_job:
            a.root.after_cancel(self._long_job)
            self._long_job = None
        p, self._press = self._press, None
        if not p:
            return
        if p[5]:
            a.cfg["pos"] = [a.root.winfo_x(), a.root.winfo_y()]
            store.save(a.cfg)
            return
        if p[2] is None:          # 길게 눌러 이미 펼침
            return
        if self.petals is not None:
            self.close_petals()
            return
        a.toggle_listen()

    def _long(self):
        self._long_job = None
        if self._press and not self._press[5]:
            p = self._press
            self._press = (p[0], p[1], None, p[3], p[4], False)
            self.toggle_petals()

    # ── 둘레 단추 ──
    def petal_keys(self):
        keys = [k for k in self.app.bar_keys() if k not in ("mic", "min", "hide")]
        for must in ("pin", "settings", "close"):
            if must not in keys:
                keys.append(must)
        return keys[:10]

    def toggle_petals(self):
        if self.petals is not None:
            self.close_petals()
        else:
            self.open_petals()

    def open_petals(self):
        a = self.app
        self._hide_bubble()
        keys = self.petal_keys()
        n = len(keys)
        pr = int(max(24, self.d * 0.36) * 1.0 + 6 * self.scale)        # 꽃잎(단추) 반지름
        R = int(self.d / 2 + pr + 6 * self.scale)                       # 가운데에서 꽃잎 중심까지
        size = 2 * (R + pr) + 8
        win = tk.Toplevel(a.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=COIN_KEY)
        try:
            win.attributes("-transparentcolor", COIN_KEY)
        except tk.TclError:
            pass
        cv = tk.Canvas(win, width=size, height=size, bg=COIN_KEY, highlightthickness=0)
        cv.pack()
        cx = a.root.winfo_rootx() + 4 + self.d // 2
        cy = a.root.winfo_rooty() + 4 + self.d // 2
        sw, sh = a.root.winfo_screenwidth(), a.root.winfo_screenheight()
        left = max(0, min(cx - size // 2, sw - size))
        top = max(0, min(cy - size // 2, sh - size))
        win.geometry("%dx%d+%d+%d" % (size, size, left, top))
        mx, my = cx - left, cy - top                     # 창 안에서 동전 가운데
        font = ("맑은 고딕", max(8, int(pr / 3.2 / self.scale)), "bold")
        self._petal_items = []
        for i, key in enumerate(keys):
            ang = -math.pi / 2 + 2 * math.pi * i / n
            px, py = mx + R * math.cos(ang), my + R * math.sin(ang)
            label = BAR_BUTTONS[key][0]
            if key == "mode":
                label = "대화" if a.mode == "작성" else "작성"
            oid = cv.create_oval(px - pr, py - pr, px + pr, py + pr, fill=KEY, outline=BG, width=2)
            tid = cv.create_text(px, py, text=label, fill=FG, font=font, width=pr * 2 - 6, justify="center")
            for item in (oid, tid):
                cv.tag_bind(item, "<Button-1>", lambda e, k=key: self._pick(k))
                cv.tag_bind(item, "<Enter>", lambda e, o=oid: cv.itemconfigure(o, fill=KEY_HOVER))
                cv.tag_bind(item, "<Leave>", lambda e, o=oid: cv.itemconfigure(o, fill=KEY))
        # 가운데: 동전 자리 (누르면 접기)
        r0 = self.d // 2
        hole = cv.create_oval(mx - r0, my - r0, mx + r0, my + r0, fill=BG, outline=ON_EDGE, width=3)
        ht = cv.create_text(mx, my, text="접기", fill=FG, font=("맑은 고딕", max(8, int(self.d / 9 / self.scale)), "bold"))
        for item in (hole, ht):
            cv.tag_bind(item, "<Button-1>", lambda e: self.close_petals())
        cv.bind("<Button-3>", lambda e: self.close_petals())
        winio.make_noactivate(win)
        self.petals = win
        self._petal_box = (left, top, size)
        self._petal_away = 0.0
        self._petal_watch()

    def _petal_watch(self):
        """마우스가 펼친 단추 밖으로 나가 1.5초가 지나면 접는다."""
        if self.petals is None:
            return
        x, y = winio.cursor_pos()
        l, t, s = self._petal_box
        inside = l <= x <= l + s and t <= y <= t + s
        self._petal_away = 0.0 if inside else self._petal_away + 0.2
        if self._petal_away >= 1.5:
            self.close_petals()
            return
        self.app.root.after(200, self._petal_watch)

    def _pick(self, key):
        self.close_petals()
        self.app._bar_action(key)

    def close_petals(self):
        if self.petals is not None:
            try:
                self.petals.destroy()
            except tk.TclError:
                pass
            self.petals = None

    # ── 말풍선: 안내 글을 동전 옆에 잠깐 ──
    def say(self, text, ms=2600):
        a = self.app
        if not text or self.petals is not None or not a.root.winfo_viewable():
            return
        if self.bubble is None:
            b = tk.Toplevel(a.root)
            b.overrideredirect(True)
            b.attributes("-topmost", True)
            lbl = tk.Label(b, text="", bg=BG, fg=FG, font=FONT, padx=10, pady=5, justify="left",
                           highlightthickness=1, highlightbackground=DIM)
            lbl.pack()
            winio.make_noactivate(b)
            self.bubble = (b, lbl)
        b, lbl = self.bubble
        lbl.configure(text=text, bg=BG, fg=FG, wraplength=int(360 * self.scale))
        b.update_idletasks()
        bw, bh = b.winfo_reqwidth(), b.winfo_reqheight()
        rx, ry = a.root.winfo_rootx(), a.root.winfo_rooty()
        sw = a.root.winfo_screenwidth()
        x = rx - bw - 6 if rx + self.d + 14 + bw > sw else rx + self.d + 14
        y = ry + (self.d + 8 - bh) // 2
        b.geometry("+%d+%d" % (max(0, x), max(0, y)))
        b.deiconify()
        b.lift()
        if self._bubble_job:
            a.root.after_cancel(self._bubble_job)
        self._bubble_job = a.root.after(ms, self._hide_bubble)

    def _hide_bubble(self):
        self._bubble_job = None
        if self.bubble is not None and not self._hover:
            try:
                self.bubble[0].withdraw()
            except tk.TclError:
                pass

    def _enter(self):
        self._hover = True
        a = self.app
        text = a.status.cget("text")
        if a.lock is not None and a.lock_lbl.winfo_manager():
            text += "\n" + a.lock_lbl.cget("text")
        text += "\n누르기: 말하기 · 길게/오른쪽: 기능 · 끌기: 옮기기"
        self.say(text, 60000)

    def _leave(self):
        self._hover = False
        self._hide_bubble()

    # ── 화면이 바뀔 때: 맨 위로 다시, 깜빡여 알리기, 전체 화면이면 숨기기 ──
    def _tick(self):
        a = self.app
        if a.coin is not self:
            return
        try:
            self.draw()
            fg = winio.foreground()[0] if not a.headless else None
            mine = fg in (winio.hwnd_of(a.root),) or (self.petals is not None and fg == winio.hwnd_of(self.petals))
            if fg and fg != self._last_fg and not mine:
                self._last_fg = fg
                full = a.cfg.get("coin_hide_full", True) and winio.is_fullscreen(fg)
                if full and a.root.winfo_viewable():
                    self._fs_hidden = True
                    self.close_petals()
                    self._hide_bubble()
                    a.root.withdraw()
                elif not full and self._fs_hidden:
                    self._fs_hidden = False
                    a.root.deiconify()
                    winio.make_noactivate(a.root)
                if not full and a.root.winfo_viewable():
                    if a.cfg.get("coin_raise", True):
                        a.root.attributes("-topmost", False)
                        a.root.attributes("-topmost", True)
                        a.root.lift()
                    if a.cfg.get("coin_blink", True):
                        self._blink = 4
            if self._blink:
                self._blink -= 1
        except Exception:  # noqa: BLE001
            pass
        a.root.after(150 if self._blink else 300, self._tick)


class App:
    def __init__(self, root, headless=False):
        self.root = root
        self.headless = headless
        self.cfg = store.load()
        self.events = queue.Queue()
        self.mode = None
        self.last_out = ""
        self.ready = False
        self.popup = None
        self.settings = None
        self._flash_job = None
        self.history = []          # 이번에 넣은 글 조각들 (말로 고치기에 쓴다)
        self.target = None         # 글자를 넣는 창
        self.target_exe = ""
        self.target_title = ""
        self.editor = None         # 넣기 전 확인 창 / 서식 창
        self.summary = None        # 진료 대화 요약 창
        self._spk = None           # 바로 다음 글의 목소리 특징
        self.log, self.log_day = [], ""   # 오늘 넣은 글 (메모리에만)
        self.log_win = None
        self._shared = None        # 공용 문구·서식 파일
        self.tray = None
        self.new_build = 0
        self.watch = None           # 키보드·마우스 사용 감지
        self.paused = False
        self.hold_target = None
        self.pin = None             # 지정한 칸 (바꿀 때까지 계속): lock과 같은 모양 + "off" (화면 핀 자리)
        self._pin_pick = None       # '칸 지정'을 누르고 클릭을 기다리는 중: [시작 시각, 단추를 뗀 적 있음, 누름]
        self.pin_mark = None
        self.app_lock = None        # 고정한 프로그램: lock과 같은 모양 + "app": True (그 프로그램에서 마지막으로 쓴 창·칸)
        self.tpin = None            # 창 제목줄 핀 단추
        self._tpin_for = None
        self._tpin_tick_at = 0.0
        self.lock = None            # 처음 칸에 고정: {"hwnd", "ctrl", "exe", "title"} (말하기를 켤 때의 칸)
        self.lock_off = False       # 이번에는 고정을 풀었다 (막대의 고정 표시를 오른쪽 단추로)
        self.last_other = None      # 사용자가 지금(마지막으로) 쓰던 다른 프로그램 창
        self.listen_at = 0.0
        self.last_voice = 0.0      # 마지막으로 말소리가 들린 때 (말 없으면 자동 끄기)
        self.active_at = 0.0

        # 실시간 입력 상태
        self.live_typed = ""        # 지금 말하는 덩이에서 실시간으로 넣어 둔 글
        self.live_target = None     # 실시간 글을 넣은 창
        self.live_frozen = False    # 키보드·마우스를 써서 더 고치지 않기로 한 덩이
        self.live_latest = ""       # 아직 넣지 못한 최신 실시간 글
        self.live_pending = None    # 최종 글을 기다리는 실시간 글 (끊긴 덩이)
        self.live_pending_frozen = False
        self._live_erase = None     # 최종 글을 넣을 때 고쳐 쓸 실시간 글
        self.input_at = 0.0         # 사용자가 마지막으로 키보드·마우스를 쓴 때 (뒤에서 고치기를 멈추는 기준)
        self.hist_meta = []         # history와 나란히: (덩이 번호, 넣은 때, 넣은 창)
        self._seg_uid = None        # 지금 들어오는 최종 글의 덩이 번호
        self.editor_uids = {}       # 확인 창에 넣은 덩이 번호 → 글
        self.folded = False
        self.minimized = False      # '—' 단추로 접어 둠 (점을 누를 때까지)
        self._bar_touch = time.monotonic()
        self.side = winio.SideButton()
        self.cursor_dot = None
        self.mic_lost = False

        root.title("말로 쓰는 키보드 PC")
        # 화면 크기 (작게·보통·크게·아주 크게): 글자와 창이 함께 커진다. 바꾸면 다시 켤 때 적용.
        scale = dict(UI_SCALES).get(self.cfg.get("ui_scale", "보통"), 1.0)
        if scale != 1.0:
            try:
                root.tk.call("tk", "scaling", float(root.tk.call("tk", "scaling")) * scale)
            except tk.TclError:
                pass
        root.option_add("*Font", FONT)
        ttk.Style().configure(".", font=FONT)
        self._build_bar()
        try:
            import report
            report.install_hooks(self.root)
        except Exception:  # noqa: BLE001
            pass

        medterms.DRUG_USER_DIR = store.data_dir()
        self.dictation = engine.Dictation(lambda kind, value: self.events.put((kind, value)))
        import collections
        self._ai_ctx = collections.deque(maxlen=2)
        self.dictation.post = self._ai_post
        # 내 단어 살리기 · PC 소리 무시하기 · 말로 쓴 양
        self.fixer = mywords.Fixer()
        self.dictation.fixer = self.fixer
        self._ctx_at = 0.0
        self.stats = stats.Stats(store.data_dir())
        self._spoke = None
        self.pcsound = None
        if not headless:
            try:
                import pcsound
                self.pcsound = pcsound.Loopback()
                if self.cfg.get("pc_sound", True):
                    self.pcsound.start()
            except Exception:  # noqa: BLE001
                self.pcsound = None
        self.dictation.pcsound = self.pcsound
        self._sync_audio()
        self.hotkeys = winio.Hotkeys(lambda kind: self.events.put((kind, None)))
        failed = self._register_hotkeys()
        if headless:
            self.ready = True
            self._show_idle()
        else:
            self._status("인식 엔진을 준비하는 중입니다…", DOT_BUSY)
            engine.THREAD_CAP = 2 if self.cfg.get("save_cpu") else None
            engine.HOTWORDS = self._write_hotwords()
            self.dictation.load(self.cfg["engine"], "" if self.cfg.get("mixed_lang") else "ko")
            if failed:
                root.after(300, lambda: self._warn_hotkeys(failed))
            self.tray = tray.start(lambda action: self.events.put(("tray", action)))
            if self.cfg.get("hide_bar") and self.tray:
                root.withdraw()
            if self.cfg.get("update_check", True):
                root.after(8000, self._check_update)
            root.after(4000, self._cam_autostart)
            root.after(2500, self._update_result)
            root.after(1500, self._show_app_pin)
            if self.cfg.get("phone_link"):
                root.after(3000, lambda: self.set_phone_link(True, quiet=True))
            if not self.cfg.get("first_run_done"):
                root.after(1200, self.open_guide)
        root.after(30, self._poll)

    def _sync_audio(self):
        self.dictation.opts = {"agc": bool(self.cfg.get("agc", True)), "denoise": bool(self.cfg.get("denoise")),
                               "preview": bool(self.cfg.get("preview", True)),
                               "end_wait": float(self.cfg.get("end_wait", 0.7)),
                               "live": bool(self.cfg.get("live_type")) and not self._my_voice_only(),
                               "my_voice": store.load_voice() if self._my_voice_only() else None,
                               "my_voice_only": self._my_voice_only(),
                               "gate_db": self.gate_level(),
                               "speaker": bool(self.cfg.get("speaker_on", True)) and getattr(self, "summary", None) is not None,
                               "refine": self.cfg.get("refine", "auto"), "save_cpu": bool(self.cfg.get("save_cpu")),
                               "mic_warm": bool(self.cfg.get("mic_warm", True)),
                               "confirm": bool(self.cfg.get("hotwords", True)),
                               "pc_sound": bool(self.cfg.get("pc_sound", True)),
                               "early": bool(self.cfg.get("early_text", True))}
        if not self.cfg.get("mic_warm", True) and not self.dictation.is_listening():
            self.dictation.close_mic()

    GATE_OFFSET = {"약하게": -6.0, "보통": -3.0, "강하게": 3.0}

    def gate_level(self):
        """주변 소리 거르기 기준(dB). 마이크 테스트로 맞추지 않았거나 '끔'이면 None."""
        base = self.cfg.get("gate_db")
        level = self.cfg.get("noise_filter", "보통")
        if base is None or level not in self.GATE_OFFSET:
            return None
        return float(base) + self.GATE_OFFSET[level]

    def _register_hotkeys(self):
        self._hk_failed = None
        failed = self._register_hotkeys_raw()
        self._hk_failed = failed
        return failed

    def _register_hotkeys_raw(self):
        return self.hotkeys.register(self.cfg["hotkey_toggle"], self.cfg["hotkey_hold"], self.cfg.get("hotkey_check"),
                                     self.cfg.get("hotkey_lookup"), self.cfg.get("hotkey_register"),
                                     self.cfg.get("hotkey_redo"), self.cfg.get("hotkey_capture"),
                                     self.cfg.get("hotkey_recapture"), self.cfg.get("hotkey_pin"),
                                     self.cfg.get("hotkey_autolock"), self.cfg.get("hotkey_hanen"))

    # ───────────────────────── 떠 있는 막대 ─────────────────────────

    def _build_bar(self):
        apply_theme(self.cfg)
        root = self.root
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=BG)

        frame = tk.Frame(root, bg=BG, padx=10, pady=7, highlightthickness=2, highlightbackground=BG, highlightcolor=BG)
        frame.pack()
        self.bar_frame = frame
        self.dot = tk.Canvas(frame, width=14, height=14, bg=BG, highlightthickness=0)
        self.dot_id = self.dot.create_oval(2, 2, 12, 12, fill=DOT_IDLE, outline="")
        self.dot.grid(row=0, column=0, padx=(0, 8))
        self.status = tk.Label(frame, text="", width=STATUS_W, anchor="w", bg=BG, fg=FG, font=FONT)
        self._status_font = tkfont.Font(root=root, font=FONT)
        self.status.grid(row=0, column=1, padx=(0, 8))
        # 처음 칸에 고정: 말이 들어갈 곳을 작게 보여 준다 (누르면 지금 칸으로 바꾸고, 오른쪽 단추면 풀기)
        self.lock_lbl = tk.Label(frame, text="", width=STATUS_W, anchor="w", bg=LOCK_FG, fg=BG,
                                 font=("맑은 고딕", 9, "bold"), cursor="hand2", padx=6)
        self.lock_lbl.grid(row=1, column=1, padx=(0, 8), pady=(4, 0), sticky="w")
        self.lock_lbl.grid_remove()
        self.lock_lbl.bind("<Button-1>", lambda e: self.relock())
        self.lock_lbl.bind("<Button-3>", lambda e: self.toggle_lock_off())
        # 막대 단추: 설정 › 막대에서 넣고 빼고 차례를 바꾼다. 모두 만들어 두고 고른 것만 놓는다.
        self.bar_btns = {}
        for key, (label, _desc, width) in BAR_BUTTONS.items():
            self.bar_btns[key] = self._button(frame, label, lambda k=key: self._bar_action(k), width=width)
        self.btn_mode = self.bar_btns["mode"]
        self.btn_mic = self.bar_btns["mic"]
        self._side_btns = [b for k, b in self.bar_btns.items() if k != "mic"]   # 꺼져 있을 때 흐리게 ('말하기'는 또렷하게)
        self._active_look = None
        self.layout_bar()

        for widget in (frame, self.dot, self.status):
            widget.bind("<ButtonPress-1>", self._drag_start)
            widget.bind("<B1-Motion>", self._drag_move)
            widget.bind("<ButtonRelease-1>", self._drag_end)
            widget.bind("<Button-3>", lambda e: self.open_settings())   # 오른쪽 단추: 언제나 설정

        root.update_idletasks()
        pos = self.cfg.get("pos")
        if not (isinstance(pos, list) and len(pos) == 2):
            pos = [(root.winfo_screenwidth() - root.winfo_reqwidth()) // 2,
                   root.winfo_screenheight() - root.winfo_reqheight() - 90]
        x = max(0, min(int(pos[0]), root.winfo_screenwidth() - 100))
        y = max(0, min(int(pos[1]), root.winfo_screenheight() - 40))
        root.geometry("+%d+%d" % (x, y))
        winio.make_noactivate(root)
        self.coin = None
        if self.cfg.get("bar_shape", "coin") == "coin":
            try:
                self.set_shape("coin")
            except Exception as e:  # noqa: BLE001
                self.coin = None                 # 동전을 못 그리면 가로 막대로라도 켠다
                try:
                    import report
                    report.log_error("동전 모양 막대", e)
                except Exception:  # noqa: BLE001
                    pass
                self.bar_frame.pack()
        if not self.headless:
            self.root.after(1500, self._watch_show_request)
        if os.environ.get("MALO_AUTOTEST") and not self.headless:
            self.root.after(1000, self._autotest)

    def set_shape(self, shape):
        """막대 모양: 'coin'(동전) / 'bar'(가로 막대)."""
        if shape == "coin":
            if self.coin is not None:
                self.coin.detach()
            self.coin = CoinBar(self)
            self.coin.attach()
        elif self.coin is not None:
            c, self.coin = self.coin, None
            c.detach()
            if self.folded:
                self.unfold()
        self.root.update_idletasks()

    def bar_keys(self):
        keys = [k for k in (self.cfg.get("bar_buttons") or BAR_DEFAULT) if k in BAR_BUTTONS]
        if "settings" not in keys:
            keys.append("settings")      # 설정은 늘 둔다
        return keys

    def layout_bar(self):
        """고른 단추만 고른 차례로 막대에 놓는다."""
        for b in self.bar_btns.values():
            b.grid_forget()
        if self.folded:
            return
        small = self.small_bar()
        width = STATUS_W_SMALL if small else STATUS_W
        self.status.configure(width=width)
        self.lock_lbl.configure(width=width)
        if self.lock is not None and self.lock_lbl.winfo_manager():
            self._show_lock()
        keys = BAR_SMALL if small else self.bar_keys()
        for c, key in enumerate(keys, start=2):
            self.bar_btns[key].grid(row=0, column=c, padx=3)
        self.root.update_idletasks()

    def _bar_action(self, key):
        {"mode": self.toggle_mode, "mic": self.toggle_listen, "phrases": self.toggle_phrases,
         "log": self.toggle_log, "settings": self.open_settings, "close": self.quit,
         "undo": self._undo_last, "pin": self.start_pin_pick, "min": self.toggle_minimize, "check": self.check_selection, "lookup": self.lookup_selection,
         "disease": lambda: (self._note_target(), self.open_disease("")),
         "soap": self._bar_soap, "register": self.register_selection, "redo": self.redo,
         "capture": lambda: self.open_capture(), "camera": lambda: self.open_camera(), "hide": lambda: self.set_bar_visible(False) if self.tray is not None
         else self._notice("알림 영역 아이콘이 없어 숨길 수 없습니다")}[key]()

    def _bar_soap(self):
        self._note_target()
        found = self._find_pair("templates", "SOAP", want_name=True)
        self.open_template(*(found if found else ("SOAP", "S:\nO:\nA:\nP:")))

    def _button(self, parent, text, command, width=5):
        label = tk.Label(parent, text=text, width=width, bg=KEY, fg=FG, font=FONT, padx=3, pady=5, cursor="hand2")
        label.bind("<Button-1>", lambda e: command())
        label.bind("<Enter>", lambda e: label.configure(bg=KEY_HOVER) if label.cget("bg") == KEY else None)
        label.bind("<Leave>", lambda e: label.configure(bg=KEY) if label.cget("bg") == KEY_HOVER else None)
        return label

    def _drag_start(self, event):
        self._drag = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())
        self._drag_from = (event.x_root, event.y_root)

    def _drag_move(self, event):
        dx, dy = getattr(self, "_drag", (0, 0))
        self.root.geometry("+%d+%d" % (event.x_root - dx, event.y_root - dy))
        self._close_popup()

    def _drag_end(self, event):  # noqa: ARG002
        fx, fy = getattr(self, "_drag_from", (event.x_root, event.y_root))
        if self.minimized and abs(event.x_root - fx) < 4 and abs(event.y_root - fy) < 4:
            self.toggle_minimize()           # 최소화한 점을 누르면 다시 펼친다
            return
        self.cfg["pos"] = [self.root.winfo_x(), self.root.winfo_y()]
        store.save(self.cfg)

    # ── 막대 크기·최소화·색 ──
    def small_bar(self):
        return self.cfg.get("bar_size", "normal") == "small"

    def toggle_minimize(self):
        self.minimized = not self.minimized
        if self.minimized:
            self.fold()
            self._notice_min = True
        else:
            self.unfold()

    def recolor_bar(self):
        """설정에서 색을 바꾸면 막대를 바로 다시 칠한다."""
        apply_theme(self.cfg)
        self.root.configure(bg=COIN_KEY if getattr(self, "coin", None) is not None else BG)
        self.bar_frame.configure(bg=BG)
        self.dot.configure(bg=BG)
        self.status.configure(bg=BG)
        self.lock_lbl.configure(bg=LOCK_FG, fg=BG)
        for k, b in self.bar_btns.items():
            if k == "mic" and self.dictation.is_listening():
                continue
            b.configure(bg=KEY, fg=FG)
        self._active_look = None
        self._look(self.dictation.is_listening())
        self.show_mode()

    @property
    def DIM_FG(self):  # noqa: N802
        return DIM

    def _look(self, active):
        """말하기가 꺼져 있으면 막대를 회색으로 흐리게 (비활성처럼), 켜지면 또렷하게."""
        if active == self._active_look:
            return
        self._active_look = active
        fg = FG if active else self.DIM_FG
        self.status.configure(fg=fg)
        edge = ON_EDGE if active else BG
        self.bar_frame.configure(highlightbackground=edge, highlightcolor=edge)
        for b in self._side_btns:
            b.configure(fg=fg)
        if self.summary is None:
            self.btn_mode.configure(fg=fg)
        if not self.headless:
            try:
                self.root.attributes("-alpha", 1.0 if active else 0.82)
            except tk.TclError:
                pass

    def _fit(self, text):
        """막대 안내 글 칸에 들어가도록 줄인다 (넘치면 끝을 …로)."""
        f = self._status_font
        limit = f.measure("0") * (STATUS_W_SMALL if self.small_bar() else STATUS_W)
        if f.measure(text) <= limit:
            return text
        while text and f.measure(text + "…") > limit:
            text = text[:-1]
        return text + "…"

    def _fit_lock(self, text):
        """고정 칸 표시(굵은 작은 글자, 좌우 여백)에 들어가도록 줄인다."""
        if getattr(self, "_lock_font", None) is None:
            self._lock_font = tkfont.Font(root=self.root, font=("맑은 고딕", 9, "bold"))
        f = self._lock_font
        limit = self._status_font.measure("0") * (STATUS_W_SMALL if self.small_bar() else STATUS_W) - 14
        if f.measure(text) <= limit:
            return text
        while text and f.measure(text + "…") > limit:
            text = text[:-1]
        return text + "…"

    def _fit_tail(self, text, prefix):
        """앞말(prefix)을 남기고 뒤쪽 글이 보이도록 줄인다 (미리보기: 최근에 들은 말이 보이게)."""
        f = self._status_font
        limit = f.measure("0") * (STATUS_W_SMALL if self.small_bar() else STATUS_W) - f.measure(prefix)
        if f.measure(text) <= limit:
            return text
        while text and f.measure("…" + text) > limit:
            text = text[1:]
        return "…" + text

    def _say(self, text):
        self.status.configure(text=self._fit(text))
        coin = getattr(self, "coin", None)
        if coin is not None and not getattr(self, "_saying_idle", False):
            coin.say(text)

    def _status(self, text, dot=None):
        self._say(text)
        if dot:
            self.dot.itemconfigure(self.dot_id, fill=dot)

    def _show_idle(self):
        self.btn_mic.configure(text="말하기", bg=KEY)
        who = ""
        try:
            pr = store.profiles()
            if len(pr["names"]) > 1:
                who = " · " + pr["current"]          # 공용 PC: 지금 누구로 쓰는지
        except Exception:  # noqa: BLE001
            pass
        self._saying_idle = True              # 동전: 쉬는 동안 안내는 말풍선으로 띄우지 않는다
        try:
            self._status("대기 중 · 켜고 끄기 %s%s" % (winio.hotkey_label(self.cfg["hotkey_toggle"]), who), DOT_IDLE)
        finally:
            self._saying_idle = False

    def _flash(self, text):
        """방금 넣은 글을 잠깐 보여 준다."""
        shown = text.replace("\n", "↵ ").strip()
        self.status.configure(text="입력함: " + self._fit_tail(shown, "입력함: "))
        if self._flash_job:
            self.root.after_cancel(self._flash_job)
        self._flash_job = self.root.after(2500, self._after_flash)

    def _notice(self, text, ms=3000):
        """잠깐 보이는 안내."""
        self._say(text)
        if self._flash_job:
            self.root.after_cancel(self._flash_job)
        self._flash_job = self.root.after(ms, self._after_flash)
        if self.tray is not None and not self.root.winfo_viewable():
            try:
                self.tray.title = "말로 쓰는 키보드 PC · " + text[:60]
            except Exception:  # noqa: BLE001
                pass

    def _after_flash(self):
        self._flash_job = None
        if self.paused:
            self._show_paused()
        elif self.dictation.is_listening():
            self._status("듣는 중…", DOT_LISTEN)
        elif self.mode is None:
            self._show_idle()

    # ───────────────────────── 받아쓰기 ─────────────────────────

    def _poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                self._handle(kind, value)
        except queue.Empty:
            pass
        self._auto_pause()
        self._idle_check()
        self._talk_check()
        if int(time.monotonic()) != getattr(self, "_clip_tick", None):
            self._clip_tick = int(time.monotonic())
            self._clip_check()
        self._look(self.dictation.is_listening())
        if not self.headless:
            self._fold_check()
            self._cursor_dot_tick()
            self._pin_tick()
            self._app_pin_tick()
            self.side.set(self.cfg.get("side_button", ""), self.cfg.get("side_block", True))
            ev = self.side.poll()
            if ev:
                self._side_event(ev)
            self._esc_tick()
        self.root.after(30, self._poll)

    def _side_event(self, ev):
        """마우스 옆 단추: 누르는 동안 말하기(기본) 또는 누를 때마다 켜고 끄기."""
        if self.cfg.get("side_mode", "hold") == "toggle":
            if ev == "down":
                self.toggle_listen()
            return
        if ev == "down" and not self.dictation.is_listening():
            self.start("hold")
        elif ev == "up" and self.mode == "hold":
            self.stop()

    def _esc_tick(self):
        """말하는 중에 Esc: 방금 말(아직 넣지 않은 말)을 버린다. Esc는 원래 프로그램에도 그대로 간다."""
        down = bool(winio.user32.GetAsyncKeyState(0x1B) & 0x8000)
        was, self._esc_down = getattr(self, "_esc_down", False), down
        if not down or was or not self.cfg.get("esc_discard", True) or not self.dictation.is_listening():
            return
        if self._pin_pick is not None:
            return                                  # 칸 지정 취소용 Esc
        self.discard_speech()

    def discard_speech(self):
        busy = self.dictation.discard()
        typed = bool(self.live_typed) or bool(self._live_erase)
        if typed:
            try:
                if self.live_typed and not self.live_frozen and winio.foreground()[0] == self.live_target:
                    self._live_backspace(self.live_typed)
            except Exception:  # noqa: BLE001
                pass
            self.live_typed = ""
            self._live_flush()
        if busy or typed:
            self._notice("방금 말을 버렸습니다 (이미 넣은 글은 그대로)", 2500)
            if self.cfg.get("sound_on", True) and not self.headless:
                winio.beep("off")

    # ── 쉬는 동안 막대를 작은 점으로 접기 ──
    def _over_bar(self):
        x, y = winio.cursor_pos()
        r = self.root
        return r.winfo_rootx() - 6 <= x <= r.winfo_rootx() + r.winfo_width() + 6 and \
            r.winfo_rooty() - 6 <= y <= r.winfo_rooty() + r.winfo_height() + 6

    def _fold_check(self):
        if getattr(self, "coin", None) is not None:
            return                               # 동전 모양은 접지 않는다
        if self.minimized:
            if not self.folded:
                self.fold()
            return
        now = time.monotonic()
        busy = (self.dictation.is_listening() or self._flash_job is not None or self.popup is not None
                or not self.cfg.get("bar_fold") or not self.root.winfo_viewable())
        over = self._over_bar()
        if busy or over:
            self._bar_touch = now
            if self.folded:
                self.unfold()
        elif not self.folded and now - self._bar_touch > 4.0:
            self.fold()

    def fold(self):
        self.folded = True
        self.status.grid_remove()
        self.lock_lbl.grid_remove()
        for b in self.bar_btns.values():
            b.grid_forget()
        self.bar_frame.configure(padx=5, pady=5)
        self.dot.grid_configure(padx=0)

    def unfold(self):
        if not self.folded:
            return
        self.folded = False
        self.bar_frame.configure(padx=10, pady=7)
        self.dot.grid_configure(padx=(0, 8))
        self.status.grid()
        if self.lock is not None and (self.dictation.is_listening() or self.lock is self.pin):
            self.lock_lbl.grid()
        self.layout_bar()

    # ── 커서 옆 상태 점: 막대를 보지 않아도 듣는 중인지 안다 ──
    def _cursor_dot_tick(self):
        want = bool(self.cfg.get("cursor_dot")) and self.dictation.is_listening()
        if not want:
            if self.cursor_dot is not None:
                self.cursor_dot.withdraw()
            return
        if self.cursor_dot is None:
            d = tk.Toplevel(self.root)
            d.overrideredirect(True)
            d.attributes("-topmost", True)
            d.configure(bg="#010203")
            try:
                d.attributes("-transparentcolor", "#010203")
            except tk.TclError:
                pass
            c = tk.Canvas(d, width=12, height=12, bg="#010203", highlightthickness=0)
            c.pack()
            self._cdot = c.create_oval(1, 1, 11, 11, fill=DOT_LISTEN, outline="#FFFFFF")
            self._cdot_canvas = c
            d.update_idletasks()
            winio.make_click_through(winio.hwnd_of(d))
            self.cursor_dot = d
        d = self.cursor_dot
        if d.state() == "withdrawn":
            d.deiconify()
        x, y = winio.cursor_pos()
        color = DOT_PAUSE if self.paused else self.dot.itemcget(self.dot_id, "fill")
        self._cdot_canvas.itemconfigure(self._cdot, fill=color)
        if (x, y) != getattr(self, "_cdot_pos", None):
            self._cdot_pos = (x, y)
            d.geometry("+%d+%d" % (x + 14, y + 18))

    def _handle(self, kind, value):
        if kind == "ready":
            self.ready = True
            self._show_idle()
            if (self.cfg.get("first_run_done") and self.cfg.get("gate_db") is None and not self.cfg.get("gate_hint")
                    and not self.headless):
                # 이미 쓰던 PC: 목소리 크기를 아직 맞추지 않았으면 한 번 알려 준다.
                self.cfg["gate_hint"] = True
                store.save(self.cfg)
                self._notice("주변 소리가 들어가면: 설정 › 일반 › 마이크 '테스트'로 목소리 크기 맞추기", 9000)
        elif kind == "load_error":
            self._status("인식 엔진을 불러오지 못했습니다", DOT_IDLE)
            messagebox.showerror("말로 쓰는 키보드 PC", "인식 엔진을 불러오지 못했습니다.\n\n%s" % value)
        elif kind == "toggle":
            self.toggle_listen()
        elif kind == "hold_start":
            if not self.dictation.is_listening():
                self.start("hold")
        elif kind == "hold_end":
            if self.mode == "hold":
                self.stop()
        elif kind == "state":
            if value == "speech":
                self.last_voice = time.monotonic()
                self._read_context()
            if self.paused and value in ("listening", "speech"):
                return
            if value == "listening":
                self._status("듣는 중…", DOT_LISTEN)
            elif value == "speech":
                self._status("듣는 중… 말소리가 들립니다", DOT_SPEECH)
            elif value == "busy":
                self._status("글자로 바꾸는 중…", DOT_BUSY)
            elif value == "idle":
                self.mode = None
                if not self._flash_job:
                    self._show_idle()
                else:
                    self.dot.itemconfigure(self.dot_id, fill=DOT_IDLE)
        elif kind == "text":
            self._output(value)
        elif kind == "phone_text":
            self._notice("휴대폰에서 받음: " + value[:30], 2000)
            self._output(value)
        elif kind == "phone":
            state, info = value
            self.phone_state = state
            if state == "connected":
                self._notice("휴대폰이 연결되었습니다 · 휴대폰에서 말하면 여기에 들어갑니다", 4000)
            elif state == "waiting" and getattr(self, "_phone_was", None) == "connected":
                self._notice("휴대폰 연결이 끊겼습니다 (다시 연결을 기다립니다)", 3500)
            self._phone_was = state
        elif kind == "live":
            self._on_live(value)
        elif kind == "live_cut":
            self.live_pending = self.live_typed
            self.live_pending_frozen = self.live_frozen
            self.live_typed, self.live_frozen, self.live_latest = "", False, ""
        elif kind == "live_drop":
            self._live_clear_windows()
            if self.live_typed and not self.live_frozen:
                self._live_backspace(self.live_typed)
            self.live_typed, self.live_frozen, self.live_latest = "", False, ""
        elif kind == "seg_id":
            self._seg_uid = value
        elif kind == "refine":
            self._refine(*value)
        elif kind == "refine_ready":
            pass
        elif kind == "myfix":
            self._fixed_notice(value)
        elif kind == "spoke":
            self._spoke = value
        elif kind == "pc_sound":
            self._notice("PC에서 나는 소리로 보여 넣지 않았습니다 (닮은 정도 %.2f)" % value, 2500)
        elif kind == "other_voice":
            self._notice("다른 사람 목소리로 보여 넣지 않았습니다 (닮은 정도 %.2f)" % value, 2500)
        elif kind == "seg_done":
            if self.live_pending is not None:      # 최종 글 없이 끝난 덩이: 실시간 글을 지운다
                self._live_clear_windows()
                if self.live_pending and not self.live_pending_frozen and not self.live_frozen:
                    self._live_rewrite(self.live_pending, "")
                self.live_pending = None
        elif kind == "mic_error":
            self.mode = None
            self.btn_mic.configure(text="말하기", bg=KEY)
            self._status("마이크를 열 수 없습니다. 설정에서 마이크를 확인해 주세요", DOT_IDLE)
        elif kind == "speaker":
            self._spk = value
        elif kind == "preview":
            if not self._flash_job and self.dictation.is_listening():
                shown = value.replace("\n", " ").strip()
                self.status.configure(text="듣는 중: " + self._fit_tail(shown, "듣는 중: "))
        elif kind == "check":
            self.check_selection()
        elif kind == "lookup":
            self.lookup_selection()
        elif kind == "register":
            self.register_selection()
        elif kind == "redo":
            self.redo()
        elif kind == "capture":
            self.open_capture(region=True)
        elif kind == "pin":
            self.pin_here()
        elif kind == "autolock":
            self.toggle_autolock()
        elif kind == "hanen":
            self.hanen_selection()
        elif kind == "camin":
            self._camin(*value)
        elif kind == "recapture":
            self.recapture()
        elif kind == "recap":
            self._recap_done(*value)
        elif kind == "mic_lost":
            self.mic_lost = True
            self._status("마이크 연결이 끊겼습니다 · 다시 잇는 중…", DOT_IDLE)
            if self.tray is not None:
                try:
                    self.tray.notify("마이크 연결이 끊겼습니다. 다시 연결되면 이어서 듣습니다.", "말로 쓰는 키보드 PC")
                except Exception:  # noqa: BLE001
                    pass
        elif kind == "mic_back":
            self.mic_lost = False
            self._notice("마이크가 다시 연결됐습니다", 4000)
        elif kind == "tray":
            self._tray_action(value)
        elif kind == "update":
            self.new_build = value
            if self.tray is not None:
                try:
                    self.tray.notify("새 버전 1.1.%d이 나왔습니다. 알림 영역 메뉴의 '새 버전 설치'로 바로 설치할 수 있습니다."
                                     % value, "말로 쓰는 키보드 PC")
                except Exception:  # noqa: BLE001
                    pass
            if self.cfg.get("update_ask", True) and getattr(sys, "frozen", False) and not self.dictation.is_listening():
                self.install_update(value)        # 묻고 '예'면 바로 받아 설치
            else:
                self._notice("새 버전 1.1.%d이 나왔습니다 · 알림 영역 메뉴 › 새 버전 설치" % value, 9000)
        elif kind == "upd_status":
            self._notice(value, 4000)
        elif kind == "slow":
            self._flash_job and self.root.after_cancel(self._flash_job)
            self._flash_job = self.root.after(6000, self._after_flash)
            self._say("인식이 느리면 설정 › 소리 › '실시간 입력' 켜기" if not self.cfg.get("live_type")
                      else "이 PC에서 인식이 느립니다 · 설정 › 인식 방식 '빠름'")

    def toggle_listen(self):
        if self.dictation.is_listening():
            self.stop()
        else:
            self.start("toggle")

    def start(self, mode):
        if not self.ready:
            self._status("인식 엔진을 준비하는 중입니다. 잠시만 기다려 주세요…", DOT_BUSY)
            return
        self._close_popup()
        self.last_out = ""
        self._note_target()
        if self.dictation.start(self.cfg.get("mic") or None):
            self._set_lock()
            self.mode = mode
            self.paused = False
            self.listen_at = self.last_voice = time.monotonic()
            if self.watch is not None:
                self.watch.reset()
            self.btn_mic.configure(text="멈춤", bg=LIVE)
            self.unfold()
            if self.cfg.get("sound_on", True) and not self.headless:
                winio.beep("on")

    def stop(self):
        self.paused = False
        if self.pin is None and not (self.lock is not None and self.lock.get("app")):
            self.lock_lbl.grid_remove()    # 남은 마지막 말은 그대로 고정된 칸에 들어간다 (지정한 칸은 계속 보인다)
        self.btn_mic.configure(text="말하기", bg=KEY)
        if self.dictation.is_listening() and self.cfg.get("sound_on", True) and not self.headless:
            winio.beep("off")
        self.dictation.stop()

    def redo(self):
        """다시 말하기: 방금 넣은 말을 지우고 바로 다시 듣는다."""
        had = bool(self.history) or (self.editor is not None)
        if had:
            self._undo_last()
        if not self.dictation.is_listening():
            self.start("toggle")
        self._notice("다시 말씀하세요" if had else "지울 말이 없어 듣기만 켰습니다")

    # ── 처음 칸에 고정: 마우스·키보드로 다른 곳을 써도 말은 말하기를 켤 때의 칸에 ──
    def _set_lock(self):
        """지금 쓰던 칸(창 + 그 안의 입력 칸)을 말이 들어갈 곳으로 정한다. 지정한 칸이 있으면 그 칸."""
        if self.pin is not None:
            if winio.is_window(self.pin["hwnd"]):
                self.lock, self.lock_off = self.pin, False
                self._show_lock()
                return
            self._unpin("지정했던 칸의 창이 닫혀 고정을 풀었습니다")
        ap = self._app_lock_now()
        if ap is not None:
            self.lock, self.lock_off = ap, False
            self._show_lock()
            return
        self.lock = None
        if self.busy_mode() != "lock" or self.headless:
            self.lock_lbl.grid_remove()
            return
        try:
            hwnd, exe, title, pid = winio.foreground()
        except Exception:  # noqa: BLE001
            return
        if not hwnd or pid == os.getpid():
            hwnd, exe, title = self.target, self.target_exe, self.target_title
        if not hwnd:
            self.lock_lbl.grid_remove()
            return
        self.lock = {"hwnd": hwnd, "ctrl": winio.focus_control(hwnd), "exe": exe, "title": title}
        self.lock["uia"] = self._uia_of(hwnd, self.lock["ctrl"])
        self.lock_off = False
        self._show_lock()

    def _uia_of(self, hwnd, ctrl):
        """웹 방식 프로그램의 입력 칸이면 UI 자동화 요소를 기억해 둔다 (창을 바꾸지 않고 넣기 시도용)."""
        if not self.cfg.get("uia_insert", True) or self.headless and not getattr(self, "_uia_test", False):
            return None
        if ctrl and winio.text_length(ctrl) is not None:
            return None                     # 보통 윈도우 칸은 더 확실한 방법이 있다
        try:
            if winio.user32.GetForegroundWindow() != hwnd:
                return None
            import winuia
            return winuia.focused()
        except Exception:  # noqa: BLE001
            return None

    def _show_lock(self):
        lk = self.lock
        if lk is None:
            self.lock_lbl.grid_remove()
            return
        name = (lk["exe"] or "").rsplit(".", 1)[0]
        title = (lk["title"] or "").strip()
        where = (name + (" · " + title if title else "")) if name else (title or "처음 칸")
        if self.lock_off:
            text = "고정 풂 · 커서 자리에 넣음 (오른쪽 단추: 다시 고정)"
        elif lk is self.pin:
            text = "고정 칸 → " + where
        elif lk.get("app"):
            text = "고정 → " + name + (" · " + lk["room"] if lk.get("room") else "")
        else:
            text = "→ " + where
        self.lock_lbl.configure(text=self._fit_lock(text))
        if not self.folded:
            self.lock_lbl.grid()

    def relock(self):
        """막대의 고정 표시를 누름: 지금 쓰는 칸으로 바꾼다 (막대는 포커스를 가져가지 않으므로 지금 창 그대로)."""
        self._set_lock()
        if self.lock:
            self._notice("이제 이 칸에 넣습니다", 2500)

    def toggle_lock_off(self):
        if self.pin is not None and self.lock is self.pin:
            self._unpin("지정한 칸 고정을 풀었습니다")
            return
        if self.lock is not None and self.lock.get("app"):
            self.set_app_pin("")
            return
        if self.lock is None:
            self._set_lock()
            return
        self.lock_off = not self.lock_off
        self._show_lock()
        self._notice("고정을 풀었습니다 · 커서가 있는 곳에 넣습니다" if self.lock_off else "다시 처음 칸에 고정합니다", 3000)

    def toggle_autolock(self):
        """자동 고정(말하기를 켤 때의 칸에) 켜고 끄기. 끄면 전에 쓰던 방식으로 돌아간다."""
        if self.busy_mode() == "lock":
            self.cfg["busy_mode"] = self.cfg.get("busy_prev") or "type"
            if self.lock is not None and self.lock is not self.pin:
                self.lock = None
                self.lock_lbl.grid_remove()
            msg = "자동 고정을 껐습니다 · 말은 커서가 있는 곳에 들어갑니다"
        else:
            self.cfg["busy_prev"] = self.busy_mode()
            self.cfg["busy_mode"] = "lock"
            if self.dictation.is_listening() and self.pin is None:
                self._set_lock()
            msg = "자동 고정을 켰습니다 · 말하기를 켤 때의 칸에 넣습니다"
        store.save(self.cfg)
        self._notice(msg, 3500)

    def _lock_on(self):
        return (self.lock is not None and not self.lock_off and self.summary is None and not self.headless
                and (self.busy_mode() == "lock" or self.lock is self.pin or bool(self.lock.get("app"))))

    # ── 칸 지정: 마우스 커서와 따로, 말이 들어갈 칸을 정해 둔다 (바꿀 때까지) ──
    def start_pin_pick(self):
        """막대의 '칸 지정': 다음에 클릭하는 입력 칸을 넣을 곳으로 정한다."""
        self._pin_pick = [time.monotonic(), False, False]
        self._status("넣을 입력 칸을 클릭하세요 · Esc 취소", DOT_BUSY)

    def _pin_tick(self):
        pick = self._pin_pick
        if pick is not None:
            down = bool(winio.user32.GetAsyncKeyState(0x01) & 0x8000)
            if winio.user32.GetAsyncKeyState(0x1B) & 0x8000 or time.monotonic() - pick[0] > 20:
                self._pin_pick = None
                self._notice("칸 지정을 취소했습니다", 2500)
            elif not down:
                if pick[2]:                       # 눌렀다 뗐다: 그 칸이 선택된 뒤 정한다
                    self._pin_pick = None
                    pt = winio.cursor_pos()
                    self.root.after(150, lambda: self.pin_here(point=pt, picked=True))
                pick[1] = True
            elif pick[1]:
                pick[2] = True
        self._pin_mark_tick()

    def pin_here(self, point=None, picked=False):
        """지금 선택된 입력 칸을 넣을 곳으로 고정한다. 단축키로 같은 칸에서 다시 누르면 푼다."""
        try:
            hwnd, exe, title, pid = winio.foreground()
        except Exception:  # noqa: BLE001
            return
        if not hwnd or pid == os.getpid():
            self._notice("넣을 프로그램의 입력 칸을 먼저 누른 뒤 지정하세요", 3500)
            return
        ctrl = winio.focus_control(hwnd)
        if not picked and self.pin and self.pin["hwnd"] == hwnd and self.pin["ctrl"] == ctrl:
            self._unpin("지정한 칸 고정을 풀었습니다")
            return
        car = winio.caret_screen(hwnd)
        spot = (car[0], car[1]) if car else (point or winio.cursor_pos())
        rect = winio.window_rect(hwnd) or (0, 0, 0, 0)
        self.pin = {"hwnd": hwnd, "ctrl": ctrl, "exe": exe, "title": title,
                    "off": (spot[0] - rect[0], spot[1] - rect[1]), "uia": self._uia_of(hwnd, ctrl)}
        self.target, self.target_exe, self.target_title = hwnd, exe, title
        self.lock, self.lock_off = self.pin, False
        self._show_lock()
        self._notice("이 칸에 넣습니다 · 바꿀 때까지 계속", 4000)
        if self.cfg.get("sound_on", True) and not self.headless:
            winio.beep("on")

    # ── 프로그램 고정: 창 제목줄의 핀 단추로 그 프로그램을 말이 들어갈 곳으로 (꺼도 기억) ──
    @staticmethod
    def _room(title):
        """창 제목에서 대화방 이름만: 안 읽은 수 '(3)'·'[3]', 바뀜 표시 '*'·'●', 앞뒤 빈칸을 뗀다."""
        t = re.sub(r"^[\s*●•]*(?:[\(\[]\d+\+?[\)\]])?[\s*●•]*", "", title or "")     # 앞의 안 읽은 수·바뀜 표시(*)
        return re.sub(r"[\s*●•]+$", "", t).strip()

    def _room_window(self, exe, room):
        """그 프로그램에서 그 대화방(창 제목)인 창. 대화방을 정하지 않았으면 맨 앞 창."""
        for h in winio.windows_of(exe):
            if not room or self._room(winio.window_info(h)[1]) == room:
                return h
        return None

    def _app_lock_now(self):
        exe = self.cfg.get("app_pin") or ""
        if not exe:
            self.app_lock = None
            return None
        room = self.cfg.get("app_pin_room") or ""
        if self.app_lock is None or self.app_lock["exe"] != exe or self.app_lock.get("room") != room:
            self.app_lock = {"app": True, "exe": exe, "room": room, "hwnd": None, "ctrl": None, "uia": None, "title": room}
        lk = self.app_lock
        if not winio.is_window(lk["hwnd"]) or (room and self._room(winio.window_info(lk["hwnd"])[1]) != room):
            h = self._room_window(exe, room)
            lk.update(hwnd=h, ctrl=None, uia=None)
        return lk

    def _show_app_pin(self):
        """켤 때: 고정한 프로그램이 있으면 막대에 보여 준다."""
        if self.pin is None and self._app_lock_now() is not None:
            self.lock, self.lock_off = self.app_lock, False
            self._show_lock()

    def set_app_pin(self, exe, hwnd=None):
        """프로그램(과 그 창의 대화방)을 고정하거나(exe) 푼다(빈 값). 지정한 칸이 있으면 칸 지정은 푼다."""
        self.cfg["app_pin"] = exe or ""
        self.cfg["app_pin_room"] = self._room(winio.window_info(hwnd)[1]) if exe and hwnd else ""
        store.save(self.cfg)
        self.app_lock = None
        if exe:
            if self.pin is not None:
                self._unpin()
            lk = self._app_lock_now()
            if hwnd:
                lk.update(hwnd=hwnd, ctrl=winio.focus_control(hwnd), title=winio.window_info(hwnd)[1])
                lk["uia"] = self._uia_of(hwnd, lk["ctrl"])
            self.lock, self.lock_off = lk, False
            self._show_lock()
            self._notice("이 창(대화방)에 넣습니다 · 프로그램을 꺼도 기억 (핀을 다시 누르면 풀기)", 4000)
            if self.cfg.get("sound_on", True) and not self.headless:
                winio.beep("on")
        else:
            if self.lock is not None and self.lock.get("app"):
                self.lock = None
                if self.dictation.is_listening():
                    self._set_lock()
                else:
                    self.lock_lbl.grid_remove()
            self._notice("프로그램 고정을 풀었습니다", 3000)
        self._tpin_draw(self._tpin_for)

    def _app_pin_tick(self):
        """고정한 프로그램을 쓰는 중이면 그 창·칸을 계속 기억한다. 창 제목줄 핀 단추도 옮긴다."""
        now = time.monotonic()
        if now - self._tpin_tick_at < 0.1:
            return
        self._tpin_tick_at = now
        try:
            fg, exe, title, pid = winio.foreground()
        except Exception:  # noqa: BLE001
            return
        lk = self.app_lock
        if lk is not None and fg and exe == lk["exe"] and (not lk.get("room") or self._room(title) == lk["room"]):
            ctrl = winio.focus_control(fg)
            if fg != lk["hwnd"] or ctrl != lk["ctrl"]:
                lk.update(hwnd=fg, ctrl=ctrl, title=title)
                lk["uia"] = self._uia_of(fg, ctrl)
        self._tpin_place(fg, exe, pid)

    def _tpin_place(self, fg, exe, pid):
        show = (self.cfg.get("title_pin", True) and fg and pid != os.getpid() and exe
                and exe not in ("explorer.exe", "searchhost.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe")
                and winio.has_caption(fg) and not winio.is_iconic(fg))
        pos = None
        if show:
            rect = winio.window_rect(fg)
            if rect and rect[2] - rect[0] > 300 and rect[3] - rect[1] > 80:
                sc = winio.dpi_scale(fg)
                size = int(22 * sc)
                cb = winio.caption_buttons(fg)
                if cb:
                    x, y = cb[0] - size - int(8 * sc), cb[1] + max(0, (cb[3] - cb[1] - size) // 2)
                else:
                    x, y = rect[2] - int(46 * 3 * sc) - size - int(12 * sc), rect[1] + int(5 * sc)
                pos = (x, max(rect[1], y), size)
        if pos is None:
            if self.tpin is not None and self.tpin.state() != "withdrawn":
                self.tpin.withdraw()
            self._tpin_for = None
            return
        if self.tpin is None:
            d = tk.Toplevel(self.root)
            d.overrideredirect(True)
            d.attributes("-topmost", True)
            c = tk.Canvas(d, highlightthickness=0, cursor="hand2", bd=0)
            c.pack(fill="both", expand=True)
            c.bind("<Button-1>", lambda e: self._tpin_click())
            d.update_idletasks()
            winio.make_noactivate(d)
            self.tpin, self._tpin_canvas, self._tpin_size = d, c, 0
        d = self.tpin
        if d.state() == "withdrawn":
            d.deiconify()
        x, y, size = pos
        geo = "%dx%d+%d+%d" % (size, size, x, y)
        if geo != getattr(self, "_tpin_geo", None):
            self._tpin_geo = geo
            d.geometry(geo)
        title = winio.window_info(fg)[1]
        if (fg != self._tpin_for or size != self._tpin_size or exe != getattr(self, "_tpin_exe", None)
                or title != getattr(self, "_tpin_title", None)):
            self._tpin_for, self._tpin_size, self._tpin_exe, self._tpin_title = fg, size, exe, title
            self._tpin_draw(fg)

    def _tpin_draw(self, fg):
        if self.tpin is None or not fg:
            return
        c, n = self._tpin_canvas, self._tpin_size
        pinned = (bool(self.cfg.get("app_pin")) and getattr(self, "_tpin_exe", None) == self.cfg.get("app_pin")
                  and (not self.cfg.get("app_pin_room")
                       or self._room(winio.window_info(fg)[1]) == self.cfg.get("app_pin_room")))
        c.delete("all")
        c.configure(bg="#FDE2E2" if pinned else "#F3F4F6")
        k = n / 22.0
        col = "#DC2626" if pinned else "#6B7280"
        c.create_rectangle(0, 0, n - 1, n - 1, outline=col, width=1)
        c.create_line(11 * k, 12 * k, 11 * k, 20 * k, fill=col, width=max(1, int(2 * k)))           # 핀 바늘
        c.create_oval(5 * k, 3 * k, 17 * k, 14 * k, fill=col if pinned else "", outline=col, width=max(1, int(2 * k)))

    def _tpin_click(self):
        hwnd = self._tpin_for
        if not hwnd:
            return
        exe, title = winio.window_info(hwnd)
        same_room = not self.cfg.get("app_pin_room") or self._room(title) == self.cfg.get("app_pin_room")
        if exe and exe == self.cfg.get("app_pin") and same_room:
            self.set_app_pin("")                 # 같은 대화방의 핀을 다시 누르면 풀기
        elif exe:
            self.set_app_pin(exe, hwnd)          # 다른 프로그램·다른 대화방이면 거기로 바꾸기

    def _unpin(self, msg=None):
        was = self.pin
        self.pin = None
        if self.lock is was:
            self.lock = None
            if self.dictation.is_listening():
                self._set_lock()           # 지금 듣는 중이면 지금 칸으로 (자동 고정)
            else:
                self.lock_lbl.grid_remove()
        if self.pin_mark is not None:
            self.pin_mark.withdraw()
        if msg:
            self._notice(msg, 3000)

    def _pin_mark_tick(self):
        """화면 핀: 지정한 칸이 화면에 보일 때만 그 자리 옆에 작은 핀을 띄운다."""
        pin = self.pin
        show = None
        if pin is not None and not self.headless and winio.is_window(pin["hwnd"]) and not winio.is_iconic(pin["hwnd"]):
            rect = winio.window_rect(pin["hwnd"])
            if rect and winio.user32.GetForegroundWindow() == pin["hwnd"] and winio.focus_control(pin["hwnd"]) == pin["ctrl"]:
                car = winio.caret_screen(pin["hwnd"])       # 그 칸을 쓰는 중이면 글자 커서를 따라간다
                if car:
                    pin["off"] = (car[0] - rect[0], car[1] - rect[1])
            if rect:
                x, y = rect[0] + pin["off"][0], rect[1] + pin["off"][1]
                if winio.root_at(x + 2, y + 6) == pin["hwnd"]:
                    show = (x, y)
        if show is None:
            if self.pin_mark is not None and self.pin_mark.state() != "withdrawn":
                self.pin_mark.withdraw()
            return
        if self.pin_mark is None:
            d = tk.Toplevel(self.root)
            d.overrideredirect(True)
            d.attributes("-topmost", True)
            d.configure(bg="#010203")
            try:
                d.attributes("-transparentcolor", "#010203")
            except tk.TclError:
                pass
            c = tk.Canvas(d, width=20, height=26, bg="#010203", highlightthickness=0)
            c.pack()
            c.create_line(10, 12, 10, 25, fill="#5C6573", width=2)          # 핀 바늘
            c.create_oval(2, 1, 18, 17, fill="#E53E3E", outline="#FFFFFF", width=2)   # 핀 머리
            d.update_idletasks()
            winio.make_click_through(winio.hwnd_of(d))
            self.pin_mark = d
        d = self.pin_mark
        if d.state() == "withdrawn":
            d.deiconify()
        pos = (show[0] - 10, show[1] - 27)         # 글자 위에: 바늘 끝이 글자 커서 바로 위
        if pos != getattr(self, "_pin_pos", None):
            self._pin_pos = pos
            d.geometry("+%d+%d" % pos)


    def _lock_away(self):
        """고정해 둔 칸과 다른 곳이 지금 선택되어 있는가."""
        if not self._lock_on():
            return False
        try:
            fg, _exe, _title, pid = winio.foreground()
        except Exception:  # noqa: BLE001
            return False
        if not fg or pid == os.getpid():
            return False
        if self.lock.get("app"):
            # 고정한 프로그램: 그 대화방(창) 안이면 어느 칸이든 그대로 넣는다
            return _exe != self.lock["exe"] or bool(self.lock.get("room")) and self._room(_title) != self.lock["room"]
        if fg != self.lock["hwnd"]:
            return True
        ctrl = self.lock.get("ctrl")
        now = winio.focus_control(fg)
        # 같은 창이어도 다른 칸(검색창 등)을 눌렀으면 다른 곳 (보통 윈도우 칸일 때만 알 수 있다)
        return bool(ctrl and now and now != ctrl and winio.is_window(ctrl))

    def _use_lock_target(self):
        lk = self.lock
        if lk.get("app"):
            try:
                fg, exe, title, _pid = winio.foreground()
                if exe == lk["exe"] and (not lk.get("room") or self._room(title) == lk["room"]):
                    self.target, self.target_exe, self.target_title = fg, exe, title   # 그 프로그램을 쓰는 중: 지금 창
                    return
            except Exception:  # noqa: BLE001
                pass
        self.target, self.target_exe, self.target_title = lk["hwnd"], lk["exe"], lk["title"]

    def _wait_hands_free(self, limit=2.5):
        """마우스 단추·자판 키를 누르고 있으면 뗄 때까지 기다린다 (끌기·타자 중에 창을 바꾸지 않도록)."""
        end = time.monotonic() + limit
        calm = 0
        while time.monotonic() < end:
            if winio.user_holding():
                calm = 0
            else:
                calm += 1
                if calm >= 3:
                    return True
            time.sleep(0.04)
        return False

    def _deliver_away(self, text, eff, live_old):
        """고정해 둔 칸에 넣고, 쓰던 곳으로 바로 되돌아온다. 넣었으면 True."""
        lk = self.lock
        if lk.get("app") and (not winio.is_window(lk["hwnd"]) or
                              lk.get("room") and self._room(winio.window_info(lk["hwnd"])[1]) != lk["room"]):
            # 프로그램을 다시 켰거나 창이 다른 대화방으로 바뀌었으면, 정한 대화방 창을 다시 찾는다 (없으면 모아 둔다)
            lk.update(hwnd=self._room_window(lk["exe"], lk.get("room")), ctrl=None, uia=None)
        if not winio.is_window(lk["hwnd"]) or winio.blocked_by_admin(lk["hwnd"]):
            return False
        ctrl = lk.get("ctrl")
        # 보통 윈도우 입력 칸이면 창을 바꾸지 않고 그 칸의 커서 자리에 바로 넣는다 (가려지거나 내려 둔 창도)
        if ctrl and winio.is_window(ctrl) and winio.text_length(ctrl) is not None:
            if winio.replace_in_control(ctrl, text, len(live_old) if live_old else 0):
                self._away_how = "보통 칸 직접"
                return True
        # 웹 방식 프로그램: UI 자동화로 칸 끝에 이어 붙여 본다 (확인되면 창을 바꾸지 않고 끝)
        if lk.get("uia") is not None and not live_old and self.cfg.get("uia_insert", True):
            try:
                import winuia
                here = winio.user32.GetForegroundWindow()
                here_ctrl = winio.focus_control(here)
                ok = winuia.append(lk["uia"], text)
                if not ok:
                    v = winuia.value(lk["uia"]) or ""
                    ok = v.replace("\r\n", "\n").rstrip("\n").endswith(text.rstrip("\n"))   # 늦게라도 들어갔으면
                if ok:
                    # 웹 프로그램이 넣으면서 제 창을 앞으로 끌어오면, 쓰던 창으로 바로 돌려놓는다
                    if here and winio.user32.GetForegroundWindow() != here:
                        winio.focus_window(here)
                        winio.set_focus_control(here, here_ctrl)
                    self._away_how = "UI 자동화"
                    return True
            except Exception:  # noqa: BLE001
                pass
        # '붙여넣기 메시지' 방식: 창을 바꾸지 않고 그 칸에 바로 넣는다
        if eff["input_mode"] == "message" and not live_old and ctrl and winio.is_window(ctrl):
            self._clip_put(text)
            if winio.paste_message(ctrl):
                self._away_how = "붙여넣기 메시지"
                return True
        if not self._wait_hands_free():
            return False
        try:
            prev = winio.foreground()[0]
        except Exception:  # noqa: BLE001
            prev = None
        prev_ctrl = winio.focus_control(prev) if prev else None
        try:
            old_clip = self.root.clipboard_get()
        except tk.TclError:
            old_clip = None
        mini = winio.is_iconic(lk["hwnd"])
        if mini:
            winio.show_window(lk["hwnd"], 9)          # 내려 둔 창은 잠깐 올렸다가 다시 내린다
        winio.focus_window(lk["hwnd"])
        winio.set_focus_control(lk["hwnd"], ctrl)
        time.sleep(0.12)
        if winio.user32.GetForegroundWindow() != lk["hwnd"]:
            if prev:
                winio.focus_window(prev)
            return False
        if live_old:
            winio.send_backspaces(len(live_old))      # 말하는 동안 넣어 둔 실시간 글은 정확한 글로 바꾼다
        self._clip_put(text)
        winio.send_paste()                            # 한 번에 넣어야 창을 되돌릴 때 글자가 딴 곳으로 새지 않는다
        time.sleep(0.25)
        if mini:
            winio.show_window(lk["hwnd"], 7)          # SW_SHOWMINNOACTIVE
        if prev and prev != lk["hwnd"]:
            winio.focus_window(prev)
            winio.set_focus_control(prev, prev_ctrl)
        self.root.after(700, lambda: self._restore_clip(old_clip))
        self._away_how = "잠깐 넘어가 붙여넣기"
        return True

    def _hold_away(self, text):
        """고정해 둔 칸에 넣지 못했을 때(창이 닫힘·계속 끌고 있음): '모아 둔 글' 창에 보관하고 고르게 한다."""
        if self.lock:
            self._use_lock_target()
        if self.editor is None:
            self.editor = Editor(self, None, title="모아 둔 글 (넣을 곳을 고르세요)", away=True)
        self.editor.add(text)
        self._notice("원래 칸에 넣지 못해 모아 두었습니다 · 창에서 넣을 곳을 고르세요", 5000)

    # ── 키보드·마우스를 쓰면 잠시 멈춤 ──
    def busy_mode(self):
        """키보드·마우스를 쓸 때: lock(처음 칸에 계속 넣기, 기본) · hold(모아 두기) · drop(버리기) · type(그냥 넣기).
        대화 모드에서는 글이 대화 창에 쌓이므로 늘 그냥 듣는다."""
        if self.summary is not None:
            return "type"
        m = self.cfg.get("busy_mode", "lock")
        return m if m in ("lock", "hold", "drop", "type") else "lock"

    def _unpause(self):
        if self.paused:
            self.paused = False
            self.dictation.resume()

    def _auto_pause(self):
        mode = self.busy_mode()
        if self.lock is not None:
            try:
                hwnd, _exe, _title, pid = winio.foreground()
                if hwnd and pid != os.getpid():
                    self.last_other = hwnd
            except Exception:  # noqa: BLE001
                pass
        if self.headless or mode in ("type", "lock") or self.mode != "toggle" or not self.dictation.is_listening():
            if self.paused and (mode in ("type", "lock") or not self.dictation.is_listening()):
                self._unpause()
                if self.dictation.is_listening() and not self._flash_job:
                    self._status("듣는 중…", DOT_LISTEN)
            return
        if self.watch is None:
            self.watch = winio.ActivityWatch()
        now = time.monotonic()
        if self.watch.poll(bool(self.cfg.get("pause_move_2s", True)), 2.0) and now - self.listen_at > 0.8:
            self.active_at = now
            self.input_at = now
            if not self.paused:
                self.paused = True
                if self.live_typed:
                    self.live_frozen = True      # 커서가 움직였을 수 있으니 실시간 글은 더 고치지 않는다
                if mode == "drop":
                    self.dictation.pause()
                else:
                    self.hold_target = (self.target, self.target_exe, self.target_title)   # 쓰던 창을 기억
                self._show_paused()
        elif self.paused and now - self.active_at >= float(self.cfg.get("pause_secs", 2)):
            self._unpause()
            self.last_voice = now
            if not self._flash_job:
                self._status("듣는 중…", DOT_LISTEN)

    def _show_paused(self):
        if self.busy_mode() == "hold":
            self._status("키보드·마우스 사용 중 · 말은 모아 둡니다", DOT_PAUSE)
        else:
            self._status("잠시 멈춤 · 손 떼면 %s초 뒤 다시 들음" % self.cfg.get("pause_secs", 2), DOT_PAUSE)

    # ───────────────────────── 글자 읽어 넣기 ─────────────────────────

    def open_capture(self, region=False):
        """📷 글자 읽어 넣기 창을 연다. region이면 바로 화면에서 고르기를 시작한다 (단축키)."""
        self._note_target()
        import capture_ui
        win = getattr(self, "capture_win", None)
        if win is None or not win.win.winfo_exists():
            win = self.capture_win = capture_ui.CaptureWindow(self)
        else:
            win.show()
        if region:
            win.pick_region()
        return win

    def _update_result(self):
        """지난번 '새 버전 설치' 결과를 알린다."""
        res = updater.take_result()
        if not res:
            return
        msg, ver = res
        if msg == "ok":
            self._notice("새 버전 %s으로 바꿨습니다 (설정·문구·사전은 그대로)" % (ver or ""), 6000)
        else:
            messagebox.showwarning("말로 쓰는 키보드 PC",
                                   "새 버전을 설치하지 못했습니다: %s\n\n지금 쓰던 버전은 그대로 쓸 수 있습니다. "
                                   "내려받기 페이지에서 설치 프로그램을 받아 '고쳐서 설치'를 고르면 새 버전으로 바뀝니다." % msg,
                                   parent=self.root)

    def install_update(self, build, status=None, ask=True):
        """새 버전(작은 업데이트 파일)을 받아 프로그램을 덮어쓰고 다시 켠다. 설정·사전·문구는 그대로."""
        if not build or not getattr(sys, "frozen", False):
            return False
        if getattr(self, "_updating", False):
            return False
        if ask and not messagebox.askyesno(
                "말로 쓰는 키보드 PC", "새 버전 1.1.%d이 나왔습니다. 지금 받아 설치할까요?\n"
                "바뀐 부분만 받아 보통 1~2분이면 끝나고, 다 받으면 프로그램이 잠깐 꺼졌다가 다시 켜집니다.\n"
                "(설정·문구·사전은 그대로 남습니다)" % build, parent=self.root):
            self._notice("나중에 설치하려면 알림 영역 메뉴 › 새 버전 설치", 6000)
            return False
        self._updating = True
        say = status or (lambda t: self.events.put(("upd_status", t)))

        def progress(done, total):
            say("새 버전 받는 중… %d%%" % (done * 100 // total) if total else "새 버전 받는 중… %d MB" % (done // 1048576))

        def run():
            try:
                src, _size = updater.fetch_update(build, os.path.dirname(sys.executable), progress, say)
                say("새 버전 설치 준비 중… (잠시 뒤 프로그램이 다시 켜집니다)")
                updater.apply_update(None, "1.1.%d" % build, src=src)   # 꺼지면 덮어쓰는 일을 맡긴다
            except Exception as e:  # noqa: BLE001
                self._updating = False
                say("새 버전을 설치하지 못했습니다: %s" % str(e)[:40])
                return
            self.root.after(0, self.quit)
        threading.Thread(target=run, daemon=True).start()
        return True

    def open_camera(self):
        """카메라 입력 창 (손짓 명령 · 종이 문구판 · 종이 키보드)."""
        self._note_target()
        import camin_ui
        win = getattr(self, "camera_win", None)
        if win is None or not win.win.winfo_exists():
            win = self.camera_win = camin_ui.CameraWindow(self)
        else:
            win.show()
        return win

    # 카메라는 앱이 돌린다 (창을 닫아도, 프로그램을 켤 때 자동으로도 돌 수 있게)
    cam = None

    def cam_running(self):
        return self.cam is not None and self.cam.running()

    def _cam_params(self):
        import camin
        cfg = self.cfg
        return dict(mode=cfg.get("cam_mode", "gesture"), camera=int(cfg.get("cam_index", 0)),
                    mapping=camin.gesture_map(cfg.get("gesture_map")), hold=float(cfg.get("gesture_hold", camin.HOLD)),
                    board_n=len(cfg.get("paper_board") or []), away=int(cfg.get("cam_away", 0) or 0))

    def cam_start(self, preview=False):
        import camin
        if not camin.has_model():
            return "손 알아보기 모델 파일이 없습니다. 프로그램을 다시 설치해 주세요."
        if self.cfg.get("cam_mode") == "board" and not self.cfg.get("paper_board"):
            return "종이 문구판을 먼저 인쇄해 주세요 (카메라 입력 창 › 종이 문구판 › 인쇄 파일 만들기)."
        self.cam_stop()
        self.cam = camin.CameraInput(lambda k, v: self.events.put(("camin", (k, v))), **self._cam_params())
        self.cam.preview = preview
        self.cam.start()
        return None

    def cam_stop(self):
        if self.cam is not None:
            self.cam.stop()
        self.cam = None

    def cam_settings_changed(self, restart=False):
        store.save(self.cfg)
        if not self.cam_running():
            return
        p = self._cam_params()
        if restart or p["mode"] != self.cam.mode or p["camera"] != self.cam.camera or p["away"] != self.cam.away \
                or p["board_n"] != self.cam.board_n:
            preview = self.cam.preview
            self.cam_start(preview)
        else:
            self.cam.mapping, self.cam.hold = p["mapping"], p["hold"]

    def _cam_autostart(self):
        if self.cfg.get("cam_autostart") and not self.headless and not self.cam_running():
            err = self.cam_start()
            self._notice(err or "카메라 입력을 켰습니다 (%s)" % {"gesture": "손짓 명령", "board": "종이 문구판",
                                                             "paper": "종이 키보드"}.get(self.cfg.get("cam_mode"), ""), 4000)

    def board_items(self):
        """문구판에 넣을 문구 (내 문구 → 공용 문구, 앞 12개)."""
        mine = [list(x) for x in self.cfg.get("phrases") or []]
        have = {tuple(x) for x in mine}
        try:
            common = [list(x) for x in self.shared()["phrases"] if tuple(x) not in have]
        except Exception:  # noqa: BLE001
            common = []
        return [x for x in mine + common if (x[1] or "").strip()][:12]

    def _camin(self, kind, value):
        import camin
        win = getattr(self, "camera_win", None)
        if kind == "command":
            if value != "none":
                self._notice("손짓: " + camin.COMMAND_NAMES.get(value, value), 2000)
            if value == "listen":
                self.toggle_listen()
            elif value == "stop":
                if self.dictation.is_listening():
                    self.toggle_listen()
            elif value == "enter":
                winio.press(winio.VK_RETURN)
                self._after_keys()
            elif value == "tab":
                winio.press(0x09)
                self._after_keys()
            elif value == "undo":
                self._undo_last()
            elif value == "redo":
                self.redo()
            elif value == "capture":
                self.open_capture(region=True)
            elif value == "recapture":
                self.recapture()
            elif value == "phrases":
                self.toggle_phrases()
        elif kind == "key":
            label, vk = value
            if vk == winio.VK_SHIFT:
                self._paper_shift = not getattr(self, "_paper_shift", False)
                self._notice("종이 키보드: Shift %s" % ("켬" if self._paper_shift else "끔"), 1500)
                return
            winio.press(vk, shift=getattr(self, "_paper_shift", False))
            self._paper_shift = False
            self._after_keys()
            self._notice("종이 키보드: " + label, 1200)
        elif kind == "phrase":
            _num, idx = value
            board = self.cfg.get("paper_board") or []
            if 0 <= idx < len(board):
                title, content = board[idx]
                self._phrase(content)
                self._notice("문구판: " + ((title or content).strip()[:20]), 1500)
        elif kind == "away":
            if value:
                if self.dictation.is_listening():
                    self.toggle_listen()
                    self._away_paused = True
                    self._notice("자리 비움: 말하기를 멈췄습니다", 5000)
            else:
                if getattr(self, "_away_paused", False):
                    self._away_paused = False
                    if self.cfg.get("cam_away_resume") and not self.dictation.is_listening():
                        self.toggle_listen()
                        self._notice("돌아오셨습니다: 말하기를 다시 켰습니다", 3000)
        elif kind == "error":
            self.cam = None
            if win is not None and win.win.winfo_exists():
                win.handle(kind, value)
            else:
                self._notice(value, 6000)
        elif win is not None and win.win.winfo_exists():
            win.handle(kind, value)

    def format_read(self, lines):
        """읽은 줄 → 넣을 글 (설정: 표로 읽기·줄 잇기·의학용어 바로잡기)."""
        import ocr
        if self.cfg.get("ocr_table"):
            text = ocr.to_table(lines)
        else:
            text = ocr.to_text(lines, bool(self.cfg.get("ocr_join", True)))
        if self.cfg.get("ocr_fix", True):
            text = self.fix_read_text(text)
        return text

    def fix_read_text(self, text):
        """읽은 글에 교정 사전·의학용어(약 이름 포함)를 적용한다. 줄·칸 나눔은 그대로 둔다."""
        out = []
        for line in text.split("\n"):
            cells = []
            for cell in line.split("\t"):
                c = textproc.apply(cell, self.cfg.get("dict") or [], False) if cell.strip() else cell
                if c.strip():
                    try:
                        c = self.medpack().apply(c)
                    except Exception:  # noqa: BLE001
                        pass
                cells.append(c)
            out.append("\t".join(cells))
        return "\n".join(out)

    def recapture(self):
        """같은 자리 다시 읽기 (단축키): 마지막에 고른 화면 영역을 찍어 읽고 바로 넣는다."""
        box = self.cfg.get("ocr_region")
        if not box:
            self.open_capture(region=True)
            return
        self._note_target()
        self._notice("같은 자리를 읽는 중…", 2000)

        def work():
            import ocr
            try:
                lines, _lang, _langs = ocr.recognize(ocr.grab_box(box), "ko")
                self.events.put(("recap", (lines, None)))
            except Exception as e:  # noqa: BLE001
                self.events.put(("recap", (None, str(e))))
        threading.Thread(target=work, daemon=True).start()

    def _recap_done(self, lines, err):
        if err:
            self._notice("같은 자리 읽기 실패: " + err, 5000)
            return
        text = self.format_read(lines or [])
        if not text.strip():
            self._notice("같은 자리에서 글자를 찾지 못했습니다", 4000)
            return
        self.put_captured(text)
        self._notice("같은 자리에서 %d자를 읽어 넣었습니다" % len(text), 3000)

    def put_captured(self, text):
        """읽은 글을 기억해 둔 창의 커서 자리에 붙여 넣는다 (여러 줄도 그대로)."""
        target = self.target
        if target:
            self.root.after(10, lambda: winio.focus_window(target))
        self.root.after(250, lambda: (self._paste_text(text), self._record(text)))
        self._after_keys()

    def _note_target(self):
        """글자를 넣을 창(이 프로그램의 창이 아닌 맨 앞 창)을 기억한다. 창이 바뀌면 고치기 기록을 비운다."""
        try:
            hwnd, exe, title, pid = winio.foreground()
        except Exception:  # noqa: BLE001
            return
        if not hwnd or pid == os.getpid():
            return
        if hwnd != self.target:
            self.history = []
            self.last_out = ""
        self.target, self.target_exe, self.target_title = hwnd, exe, title
        recent = self.cfg.setdefault("recent_apps", [])
        if exe and (not recent or recent[0] != exe):
            self.cfg["recent_apps"] = ([exe] + [x for x in recent if x != exe])[:8]
            try:
                store.save(self.cfg)
            except OSError:
                pass

    def rule(self):
        """지금 글자를 넣는 프로그램에 맞는 설정 (프로그램별 자동 설정)."""
        eff = {"medical": bool(self.cfg.get("medical")), "input_mode": self.cfg["input_mode"],
               "newline": self.cfg["newline"], "name": "", "vital_order": self.cfg.get("vital_order") or VITAL_ORDER}
        exe, title = self.target_exe.lower(), self.target_title.lower()
        for r in self.cfg.get("app_rules") or []:
            if len(r) < 4:
                continue
            key = str(r[0]).strip().lower()
            if not key or not (key in exe or key in title):
                continue
            eff["name"] = r[0]
            if r[1] in ("on", "off"):
                eff["medical"] = r[1] == "on"
            if r[2] in ("type", "paste", "message"):
                eff["input_mode"] = r[2]
            if r[3] in ("enter", "shift_enter"):
                eff["newline"] = r[3]
            if len(r) > 4 and str(r[4]).strip():
                eff["vital_order"] = str(r[4]).strip()
            for i, k in ((5, "punct"), (6, "end_dot"), (7, "privacy")):
                if len(r) > i and r[i]:
                    eff[k] = r[i]
            break
        return eff

    # ── AI 교정 (선택) ──
    def ai_key(self):
        return winio.unprotect(self.cfg.get("ai_key", ""))

    def _ai_post(self, text):
        """인식 스레드에서 부른다: 켜져 있으면 Claude로 잘못 들린 낱말만 고친다."""
        if not self.cfg.get("ai_fix") or self.summary is not None:
            return text
        key = self.ai_key()
        if not key or len(text.strip()) < 4 or self._maybe_command(text):
            return text
        terms = [str(x[1]) for x in (self.cfg.get("med_terms") or []) if len(x) > 1]
        out = aifix.fix(text, key, context=list(self._ai_ctx), terms=terms)
        self._ai_ctx.append(out)
        return out

    # ── 실시간 입력 ──
    def live_ok(self):
        return (bool(self.cfg.get("live_type")) and self.summary is None and self.editor is None
                and not self.cfg.get("confirm") and not self.paused and self.mode == "toggle"
                and self.rule()["input_mode"] == "type"
                and not winio.blocked_by_admin(winio.user32.GetForegroundWindow()))

    def _on_live(self, txt):
        """말하는 동안 들어온 글: 넣어 둔 글과 다른 끝부분만 지우고 새로 넣는다."""
        if not self._flash_job:
            self.status.configure(text="듣는 중: " + self._fit_tail(txt, "듣는 중: "))
        self.live_latest = txt
        if self.live_frozen or not self.cfg.get("live_type"):
            return
        # 받아 적을 곳: 대화 요약 창 → 확인 창·서식 창·모아 둔 글 창 → (없으면) 커서 자리에 바로
        if self.summary is not None:
            self.summary.live(txt)
            return
        holding = self.paused and self.busy_mode() == "hold"
        if self.editor is None and (self.cfg.get("confirm") or holding) and not self.live_typed:
            if holding and self.hold_target:
                self.target, self.target_exe, self.target_title = self.hold_target
            else:
                self._note_target()
            self.editor = Editor(self, None, title="모아 둔 글 (마우스·키보드를 쓰는 동안 한 말)" if holding else None)
        if self.editor is not None and not self.live_typed:
            self.editor.live(txt)
            return
        if not self.live_ok():
            if self.live_typed:
                self.live_frozen = True
            return
        try:
            fg = winio.foreground()[0]
        except Exception:  # noqa: BLE001
            fg = None
        if self._lock_away() or self._password_target():
            return            # 다른 곳을 쓰는 중(또는 비밀번호 칸): 실시간 글은 멈추고, 말이 끝나면 처음 칸에 한 번에 넣는다
        if not self.live_typed:
            self._note_target()
            self.live_target = fg
            prev = self.live_pending or self.last_out     # 앞 문장이 아직 확정 전이면 그 실시간 글 뒤에 잇는다
            sep = " " if (prev and not prev[-1].isspace() and not textproc.starts_attached(txt)) else ""
            self._live_sep = sep
        elif self.live_target is not None and fg != self.live_target:
            self.live_frozen = True       # 다른 창으로 옮겨 갔다
            return
        new = self._live_sep + txt
        self._live_replace(self.live_typed, new)
        self.live_typed = new

    @staticmethod
    def _common(a, b):
        n = 0
        for x, y in zip(a, b):
            if x != y:
                break
            n += 1
        return n

    def _live_replace(self, old, new):
        p = self._common(old, new)
        if len(old) > p:
            winio.send_backspaces(len(old) - p)
        if new[p:]:
            winio.type_text(new[p:], self.rule()["newline"])

    def _live_clear_windows(self):
        for w in (self.editor, self.summary):
            if w is not None:
                try:
                    w.live_clear()
                except tk.TclError:
                    pass

    def _live_backspace(self, text):
        try:
            fg = winio.foreground()[0]
        except Exception:  # noqa: BLE001
            fg = None
        if self.live_target is None or fg == self.live_target:
            winio.send_backspaces(len(text))

    def _live_take(self):
        """최종 글이 왔다: 고쳐 쓸 실시간 글을 꺼낸다 (키보드·마우스를 썼던 덩이는 고치지 않음)."""
        pend, frozen = self.live_pending, self.live_pending_frozen
        self.live_pending, self.live_pending_frozen = None, False
        if pend is None and self.live_typed:      # 끊김 알림보다 최종 글이 먼저 온 경우
            pend, frozen = self.live_typed, self.live_frozen
            self.live_typed, self.live_frozen = "", False
        return None if (frozen or not pend) else pend

    def _live_rewrite(self, old, new):
        """앞 문장의 실시간 글(old)을 new로 바꾼다. 그 뒤에 다음 말이 이미 실시간으로 들어가 있으면
        그것까지 지웠다가 다시 쓴다 (모두 커서 바로 앞이라 안전하다)."""
        tail = self.live_typed
        if tail:
            if not new:
                # 앞 글이 없어지면 다음 말의 띄어쓰기도 다시 정한다.
                sep = " " if (self.last_out and not self.last_out[-1].isspace()
                              and not textproc.starts_attached(tail.lstrip())) else ""
                tail_new = sep + tail.lstrip()
            else:
                tail_new = tail
            self._live_replace(old + tail, new + tail_new)
            self.live_typed = tail_new
        else:
            self._live_replace(old, new)

    def _live_flush(self):
        """최종 글을 그대로 넣지 않는 경우(명령·잡음·확인 창 등): 실시간 글을 지운다."""
        pend, self._live_erase = self._live_erase, None
        if pend:
            if self.live_frozen:
                return                      # 뒤에 이어진 말이 이미 고정됐다: 손대지 않는다
            self._live_rewrite(pend, "")

    def _maybe_command(self, t):
        t = t.strip()
        pats = [self.CMD_SUMMARY, self.CMD_MODE_TALK, self.CMD_MODE_WRITE, self.CMD_UNDO, self.CMD_VITALS, self.CMD_WORD,
                self.CMD_DISEASE, self.CMD_LOOKUP, self.CMD_REPLACE, self.CMD_PHRASE, self.CMD_TEMPLATE, self.CMD_INSERT]
        return (any(p.match(t) for p in pats) or any(p.match(t) for p, _a in self.UI_CMDS)
                or self._key_command(t) is not None)

    def _output(self, raw):
        self._live_erase = self._live_take()
        self._cur_uid, self._seg_uid = self._seg_uid, None
        try:
            self._output_main(raw)
        finally:
            self._live_flush()
            self._cur_uid = None

    def _process(self, raw):
        """받아쓴 말 → 넣을 글 (교정 사전·숫자·의학용어·맞춤법)."""
        eff = self.rule()
        punct = self.cfg["punct"] if eff.get("punct") not in ("on", "off") else eff["punct"] == "on"
        out = textproc.apply(textproc.drop_repeat_tail(raw), self.all_dict(), punct)
        if self.cfg.get("numfmt", True):
            out = numfmt.apply(out, self.cfg.get("date_fmt", "dot"))
        if self.cfg.get("imaging_abbr", True):
            out = medterms.fix_imaging(out)        # CT·MRI·MRA·PET-CT (의학용어 모드가 꺼져 있어도)
            out = medterms.fix_spelled(out, eff["medical"])   # 엠씨에이 인팍 → MCA infarction
        if eff["medical"]:
            out = self.medpack().apply(out)
            if self.cfg.get("eng_terms", True):
                out = engterms.terms().apply(out)
        if self.cfg.get("grammar", True):
            out = grammar.fix_text(out)[0]
        if eff.get("end_dot") == "drop":
            out = re.sub(r"(?<=[가-힣a-zA-Z0-9])\.(\s*)$", r"\1", out)        # 메신저: 끝 마침표 빼기
        return out

    def process_for_check(self, raw):
        """인식률 점검용: 실제로 넣을 때처럼 내 단어 살리기와 다듬기를 거친 글."""
        try:
            raw = self.fixer.fix(raw)[0]
        except Exception:  # noqa: BLE001
            pass
        return self._process(raw) if raw else ""

    # ── 내 단어 살리기: 지금 쓰는 칸에 이미 있는 낱말 ──
    def _read_context(self):
        """말이 시작될 때 넣을 칸의 글을 읽어, 그 안의 낱말을 이번에 우대한다 (8초에 한 번까지)."""
        if self.headless or not self.cfg.get("hotwords", True) or not self.cfg.get("field_words", True):
            return
        now = time.monotonic()
        if now - self._ctx_at < 8.0:
            return
        self._ctx_at = now
        try:
            text = None
            lk = self.lock if self._lock_on() else None
            if lk is not None:
                ctrl = lk.get("ctrl")
                if ctrl and not winio.is_password_control(ctrl):
                    text = winio.get_text(ctrl)
                if text is None and lk.get("uia") is not None:
                    import winuia
                    text = winuia.value(lk["uia"])
            else:
                fg = winio.user32.GetForegroundWindow()
                if fg and fg != winio.hwnd_of(self.root):
                    ctrl = winio.focus_control(fg)
                    if ctrl and not winio.is_password_control(ctrl):
                        text = winio.get_text(ctrl)
                    if text is None:
                        import winuia
                        if not winuia.focused_is_password():
                            text = winuia.value(winuia.focused())
            words = mywords.context_words(text or "")
            self.fixer.set_context(words)
            self._ctx_words = len(words)
        except Exception:  # noqa: BLE001
            pass

    # ── 고친 낱말 보이기 ──
    @staticmethod
    def changed_words(old, new):
        import difflib
        a, b = old.split(), new.split()
        out = []
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op != "equal":
                x, y = " ".join(a[i1:i2]), " ".join(b[j1:j2])
                if x.strip(".,?!") != y.strip(".,?!"):
                    out.append((x, y))
        return out

    def _fixed_notice(self, pairs, later=False):
        if not pairs or not self.cfg.get("show_fixes", True):
            return
        shown = ", ".join(("%s→%s" % (a, b)) if a else "+" + b for a, b in pairs[:3])
        self._notice(("뒤에서 고침: " if later else "내 단어 고침: ") + shown, 3500)

    # ── 사용자 바꾸기 (공용 PC) ──
    def switch_user(self, name):
        if name == store.current_user():
            return
        try:
            self.stats.save()
        except Exception:  # noqa: BLE001
            pass
        store.set_user(name)
        if self.headless:
            self.cfg = store.load()
            return
        import subprocess
        if getattr(sys, "frozen", False):
            args = [sys.executable, "--wait-old"]
        else:
            args = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py"), "--wait-old"]
        try:
            subprocess.Popen(args, close_fds=True)
        except OSError as e:
            messagebox.showerror("말로 쓰는 키보드 PC", "다시 켜지 못했습니다: %s" % e)
            return
        self.quit()

    def open_users(self):
        UsersWindow(self)

    def open_stats(self):
        stats.StatsWindow(self, self.stats)

    def open_acccheck(self):
        import acccheck
        if self.ready:
            acccheck.AccuracyWindow(self)
        else:
            self._notice("인식 엔진을 준비하는 중입니다. 잠시 뒤 다시 눌러 주세요", 3000)

    def all_dict(self):
        """교정 사전: 내 사전 + 팀 공용 사전(공유 폴더 파일). 내 것이 앞선다."""
        mine = [list(x) for x in self.cfg.get("dict") or []]
        have = {x[0] for x in mine if x}
        return mine + [list(x) for x in self.shared().get("dict", []) if x and x[0] not in have]

    def add_shared_dict(self, pairs):
        """팀 공용 사전에 낱말을 올린다 (공유 폴더 파일에 더한다). 올린 개수 또는 오류 문장."""
        path = (self.cfg.get("shared_path") or "").strip()
        if not path:
            return "설정 › 문구 탭에서 '공용 파일'(공유 폴더)을 먼저 정해 주세요."
        try:
            try:
                with open(path, encoding="utf-8-sig") as f:
                    obj = json.load(f)
            except FileNotFoundError:
                obj = {"kind": "malo-keyboard-pc-shared", "phrases": [], "templates": []}
            cur = store._pairs(obj.get("dict"))
            have = {x[0] for x in cur}
            new = [list(p) for p in pairs if p and p[0] and p[0] not in have]
            obj["dict"] = cur + new
            tmp = path + ".tmp%d" % os.getpid()
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, indent=2)
            os.replace(tmp, path)          # 다른 PC가 읽다 반쯤 쓴 파일을 보지 않게 한 번에 바꾼다
            self._shared = None
            return len(new)
        except OSError as e:
            return "공용 파일에 쓰지 못했습니다: %s" % e

    def refresh_hotwords_later(self):
        """사전이 바뀌면 잠시 뒤 낱말 목록을 다시 쓰고, '아주 가벼움' 엔진이면 다시 불러 바로 적용한다."""
        if getattr(self, "_hot_job", None):
            self.root.after_cancel(self._hot_job)
        self._hot_job = self.root.after(3000, self._refresh_hotwords)

    def _refresh_hotwords(self):
        self._hot_job = None
        path = os.path.join(store.data_dir(), "hotwords.txt")
        try:
            with open(path, encoding="utf-8") as f:
                old = f.read()
        except OSError:
            old = None
        new_path = self._write_hotwords()
        try:
            with open(path, encoding="utf-8") as f:
                new = f.read() if new_path else None
        except OSError:
            new = None
        if old == new or self.headless or self.dictation.is_listening():
            return
        if engine.resolve_kind(self.cfg["engine"]) == "tiny":
            self.ready = False
            self._status("내 단어를 적용하는 중입니다…", DOT_BUSY)
            engine.HOTWORDS = new_path
            self.dictation.load(self.cfg["engine"], "" if self.cfg.get("mixed_lang") else "ko")

    def _write_hotwords(self):
        """내 단어 우선 인식: 교정 사전(내·팀)의 바꿀 말, 내 의학용어, 원내 약품, 자주 쓰는 약 이름을 목록 파일로.
        같은 낱말로 '내 단어 살리기'(비슷하게 잘못 적힌 말 바로잡기)도 맞춘다."""
        if not self.cfg.get("hotwords", True):
            self.fixer.set_words([])
            self.fixer.set_context([])
            return None
        words = []
        for pair in self.all_dict() + [list(x) for x in self.cfg.get("med_terms") or []]:
            if len(pair) > 1:
                words.append(str(pair[1]))
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(medterms.__file__)))
        for path in (medterms.user_drug_file(store.data_dir()), os.path.join(base, "data", "med_core.txt"),
                     os.path.join(base, "data", "drug_core.txt")):
            try:
                with open(path, encoding="utf-8") as f:
                    for line in f:
                        if line.strip() and not line.startswith("#"):
                            # 기본 의학용어는 한 줄에 여러 낱말, 약 이름은 한 줄에 하나
                            words += line.split() if path.endswith("med_core.txt") else [line.strip()]
            except OSError:
                pass
        seen, out = set(), []
        for w in words:
            w = re.sub(r"[^가-힣a-zA-Z0-9 ]", " ", w).strip()
            w = re.sub(r"\s+", " ", w)
            if 2 <= len(w) <= 20 and re.search(r"[가-힣]", w) and w not in seen:
                seen.add(w)
                out.append(w)
        self.fixer.set_words([w for w in out[:3000] if " " not in w])
        path = os.path.join(store.data_dir(), "hotwords.txt")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(out[:3000]) + "\n")
        except OSError:
            return None
        return path if out else None

    def _refine(self, uid, raw):
        """빠른 인식으로 넣은 글을 정확한 모델이 다시 들은 글로 고친다.
        넣은 뒤 키보드·마우스를 썼거나 다른 창으로 옮겼으면 손대지 않는다 (커서가 움직였을 수 있음)."""
        if self.summary is not None or textproc.is_noise(raw) or self._maybe_command(raw):
            return
        new = self._process(raw)
        if not new:
            return
        if uid in self.editor_uids and self.editor is not None:
            old = self.editor_uids.pop(uid)
            if old.strip() != new.strip():
                self.editor.replace(old.strip(), new.strip())
            return
        idx = next((i for i, m in enumerate(self.hist_meta) if m[0] == uid), None)
        if idx is None or self.editor is not None or self.live_frozen:
            return
        _uid, typed_at, hwnd = self.hist_meta[idx]
        if self.input_at > typed_at:
            return
        try:
            if hwnd is not None and winio.foreground()[0] != hwnd:
                return
        except Exception:  # noqa: BLE001
            return
        old = self.history[idx]
        if old[:1] == " " and new[:1] != " ":
            new = " " + new
        if old == new:
            return
        self._fixed_notice(self.changed_words(old, new), later=True)
        tail = "".join(self.history[idx + 1:]) + (self.live_pending or "") + self.live_typed
        self._live_replace(old + tail, new + tail)
        self.history[idx] = new
        if idx == len(self.history) - 1:
            self.last_out = new
        for j in range(len(self.log) - 1, -1, -1):
            if self.log[j][1] == old.strip():
                self.log[j] = (self.log[j][0], new.strip())
                break
        self._check_alert(new)

    def _output_main(self, raw):
        if textproc.is_noise(raw):
            return
        holding = self.paused and self.busy_mode() == "hold" and self.summary is None
        if holding:
            # 마우스·키보드로 다른 창을 보는 중: 쓰던 창을 그대로 기억하고, 말은 '모아 둔 글' 창에 쌓는다.
            if self.hold_target:
                self.target, self.target_exe, self.target_title = self.hold_target
        elif self._lock_on():
            self._use_lock_target()          # 마우스로 다른 곳을 눌렀어도 말은 처음 칸으로
        else:
            self._note_target()
        if self.summary is not None:
            self._live_flush()
            self._summary_command(raw)
            return
        if not holding and self.cfg.get("voice_cmd", True):
            if self._live_erase and self._maybe_command(raw):
                self._live_flush()            # 말 명령이면 실시간으로 넣은 글을 먼저 지운다
            if self._command(raw):
                return
        out = self._process(raw)
        if not out:
            return
        if holding and self.editor is None:
            self.editor = Editor(self, None, title="모아 둔 글 (마우스·키보드를 쓰는 동안 한 말)")
        self._put(out)

    def _put(self, out, attach=True):
        """글 조각 하나를 넣는다 (확인 창·서식 창이 열려 있으면 그 창의 지금 칸으로)."""
        if self.editor is None and self.cfg.get("confirm"):
            self.editor = Editor(self, None)
        if self.editor is not None:
            self._live_flush()
            self.editor.add(out)
            if getattr(self, "_cur_uid", None):
                self.editor_uids[self._cur_uid] = out
            return
        if attach and self.last_out and not self.last_out[-1].isspace() and not textproc.starts_attached(out):
            out = " " + out
        self._learn_check()
        out = self._privacy_check(out)
        if out is None:
            return
        if self._emit(out) == "held":
            return
        self._learn_snap(out)
        self._record(out)
        try:
            self.stats.add(out, self._spoke)
        except Exception:  # noqa: BLE001
            pass
        self._spoke = None
        self._flash(out)
        self._check_alert(out)

    # ── 안전: 비밀번호 칸 막기 · 메신저로 가는 개인정보 경고 ──
    PRIVATE_PATS = (
        ("주민등록번호", re.compile(r"(?<!\d)(\d{6})\s*-?\s*([1-8])(\d{6})(?!\d)")),
        ("휴대폰 번호", re.compile(r"(?<!\d)(01[016789])\s*-?\s*(\d{3,4})\s*-?\s*(\d{4})(?!\d)")),
        ("카드 번호", re.compile(r"(?<!\d)(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})(?!\d)")),
    )
    MESSENGERS = ("kakaotalk", "naverworks", "lineworks", "line.exe", "telegram", "slack", "teams", "messenger",
                  "메신저", "카카오톡", "네이버웍스", "jandi", "dooray", "flow.exe")

    def _my_voice_only(self):
        return bool(self.cfg.get("my_voice_only")) and store.load_voice() is not None

    def _password_target(self):
        """지금 글이 들어갈 칸이 비밀번호 칸인가 (보통 윈도우 칸의 비밀번호 표시, 웹·새 프로그램은 UI 자동화로)."""
        if not self.cfg.get("block_password", True) or self.headless:
            return False
        try:
            fg = winio.user32.GetForegroundWindow()
            ctrl = winio.focus_control(fg)
            if ctrl and winio.is_password_control(ctrl):
                return True
            import winuia
            return winuia.focused_is_password()
        except Exception:  # noqa: BLE001
            return False

    def _is_messenger(self, eff=None):
        eff = eff or self.rule()
        if eff.get("privacy") in ("on", "off"):
            return eff["privacy"] == "on"
        name = (self.target_exe + " " + self.target_title).lower()
        return eff.get("newline") == "shift_enter" or any(k in name for k in self.MESSENGERS)

    def _privacy_check(self, out):
        """메신저로 가는 글에 주민등록번호·휴대폰·카드 번호 모양이 있으면 넣기 전에 묻는다. 넣을 글(또는 None)."""
        if not self.cfg.get("privacy_warn", True) or self.headless and not getattr(self, "_privacy_test", None):
            return out
        if not self._is_messenger():
            return out
        found = [name for name, pat in self.PRIVATE_PATS if pat.search(out)]
        if not found:
            return out
        masked = out
        for name, pat in self.PRIVATE_PATS:
            if name == "주민등록번호":
                masked = pat.sub(lambda m: "%s-%s******" % (m.group(1), m.group(2)), masked)
            elif name == "휴대폰 번호":
                masked = pat.sub(lambda m: "%s-****-%s" % (m.group(1), m.group(3)), masked)
            else:
                masked = pat.sub(lambda m: "%s-****-****-%s" % (m.group(1), m.group(4)), masked)
        test = getattr(self, "_privacy_test", None)
        choice = test if test else self._ask_privacy(", ".join(found), out, masked)
        if choice == "mask":
            return masked
        if choice == "keep":
            return out
        self._notice("넣지 않았습니다 (개인정보 경고)", 3000)
        return None

    def _ask_privacy(self, what, out, masked):
        win = tk.Toplevel(self.root)
        win.title("개인정보 확인")
        win.attributes("-topmost", True)
        win.resizable(False, False)
        body = ttk.Frame(win, padding=16)
        body.pack()
        ttk.Label(body, text="메신저로 보내려는 글에 %s처럼 보이는 숫자가 있습니다." % what,
                  font=("맑은 고딕", 10, "bold")).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(body, text="받은 글: " + (out.strip() if len(out) < 70 else out.strip()[:69] + "…"),
                  foreground="#5C6573").grid(row=1, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Label(body, text="가린 글: " + (masked.strip() if len(masked) < 70 else masked.strip()[:69] + "…"),
                  foreground="#5C6573").grid(row=2, column=0, columnspan=3, sticky="w", pady=(2, 10))
        res = {"v": "drop"}

        def pick(v):
            res["v"] = v
            win.destroy()
        for c, (text, v) in enumerate((("가려서 넣기", "mask"), ("그대로 넣기", "keep"), ("넣지 않기", "drop"))):
            ttk.Button(body, text=text, width=12, command=lambda v=v: pick(v)).grid(row=3, column=c, padx=4)
        win.bind("<Escape>", lambda e: pick("drop"))
        win.update_idletasks()
        x = self.root.winfo_x()
        y = max(0, self.root.winfo_y() - win.winfo_height() - 12)
        win.geometry("+%d+%d" % (x, y))
        win.grab_set()
        win.focus_force()
        self.root.wait_window(win)
        return res["v"]

    # ── 고친 것 자동 학습: 넣은 뒤 손으로 고친 낱말을 교정 사전에 넣을지 묻는다 ──
    def _learn_read(self, snap):
        if snap["kind"] == "win32":
            return winio.get_text(snap["ctrl"]) if winio.is_window(snap["ctrl"]) else None
        import winuia
        return winuia.value(snap["el"])

    def _learn_snap(self, out):
        self._learn_s = None
        if not self.cfg.get("learn_edits", True) or self.headless and not getattr(self, "_learn_test", False):
            return
        if self._lock_away() or not out.strip():
            return
        try:
            fg = winio.user32.GetForegroundWindow()
            ctrl = winio.focus_control(fg)
            if ctrl and winio.text_length(ctrl) is not None:
                snap = {"kind": "win32", "ctrl": ctrl}
            else:
                import winuia
                el = winuia.focused()
                if el is None:
                    return
                snap = {"kind": "uia", "el": el}
            self.root.update_idletasks()
            time.sleep(0.05)
            snap["v1"] = self._learn_read(snap)
            snap["out"] = out.strip()
            if not snap["v1"] or snap["out"] not in snap["v1"]:
                return
            self._learn_s = snap
            if getattr(self, "_learn_job", None):
                self.root.after_cancel(self._learn_job)
            self._learn_job = self.root.after(20000, self._learn_check)
        except Exception:  # noqa: BLE001
            self._learn_s = None

    def _learn_check(self):
        snap, self._learn_s = getattr(self, "_learn_s", None), None
        if not snap:
            return
        try:
            v2 = self._learn_read(snap)
        except Exception:  # noqa: BLE001
            return
        if not v2 or v2 == snap["v1"]:
            return
        pairs = self.learn_pairs(snap["v1"], v2, snap["out"])
        refused = set(map(tuple, self.cfg.get("learn_no") or []))
        have = {p[0] for p in self.cfg.get("dict") or [] if p}
        pairs = [p for p in pairs if tuple(p) not in refused and p[0] not in have]
        if pairs:
            self._learn_ask(pairs)

    @staticmethod
    def learn_pairs(v1, v2, out):
        """넣은 직후 글(v1)과 지금 글(v2)을 견주어, 넣은 부분에서 손으로 바꾼 낱말 [틀린 말, 고친 말]을 찾는다."""
        import difflib
        idx = v1.rfind(out)
        if idx < 0:
            return []
        tok = lambda t: [(m.group(0), m.start()) for m in re.finditer(r"\S+", t)]
        a, b = tok(v1), tok(v2)
        sm = difflib.SequenceMatcher(None, [w for w, _ in a], [w for w, _ in b], autojunk=False)
        found = []
        strip = lambda w: re.sub(r"^[^\w가-힣]+|[^\w가-힣]+$", "", w)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op != "replace" or not (1 <= i2 - i1 <= 3 and 1 <= j2 - j1 <= 3):
                continue
            start = a[i1][1]
            if not (idx <= start < idx + len(out)):
                continue                                    # 넣은 글 밖에서 고친 것은 보지 않는다
            old = strip(" ".join(w for w, _ in a[i1:i2]))
            new = strip(" ".join(w for w, _ in b[j1:j2]))
            if len(old) < 2 or len(new) < 2 or old == new or not re.search(r"[가-힣A-Za-z]", new):
                continue
            if difflib.SequenceMatcher(None, old, new).ratio() < 0.34:
                continue                                    # 아예 다른 말로 바꿔 쓴 것은 오인식이 아니다
            # 붙은 조사가 같으면 떼고 낱말만 (암노디핀을 → 암로디핀을 ⇒ 암노디핀 → 암로디핀)
            for j in ("으로", "에서", "을", "를", "이", "가", "은", "는", "의", "에", "와", "과", "로", "도"):
                if old.endswith(j) and new.endswith(j) and len(old) > len(j) + 1 and len(new) > len(j) + 1:
                    old, new = old[:-len(j)], new[:-len(j)]
                    break
            if [old, new] not in found:
                found.append([old, new])
        return found[:3]

    def _learn_ask(self, pairs):
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=BG)
        box = tk.Frame(win, bg=BG, padx=12, pady=10, highlightthickness=2, highlightbackground=LOCK_FG)
        box.pack()
        tk.Label(box, text="방금 손으로 고친 말을 교정 사전에 넣을까요?", bg=BG, fg=FG, font=FONT_BOLD).grid(
            row=0, column=0, columnspan=3, sticky="w")
        vars_ = []
        for i, (old, new) in enumerate(pairs, start=1):
            v = tk.BooleanVar(value=True)
            tk.Checkbutton(box, text="%s  →  %s" % (old, new), variable=v, bg=BG, fg=FG, selectcolor=KEY,
                           activebackground=BG, activeforeground=FG, font=FONT, anchor="w").grid(
                row=i, column=0, columnspan=3, sticky="w")
            vars_.append(v)

        def close():
            try:
                win.destroy()
            except tk.TclError:
                pass

        def add():
            picked = [p for p, v in zip(pairs, vars_) if v.get()]
            d = self.cfg.setdefault("dict", [])
            for p in picked:
                if p[0] not in {x[0] for x in d}:
                    d.append(list(p))
            store.save(self.cfg)
            self.refresh_hotwords_later()
            close()
            if picked:
                self._notice("교정 사전에 %d개 넣었습니다 · 다음부터 바로 고쳐 적습니다" % len(picked), 3500)

        def no():
            no_ = self.cfg.setdefault("learn_no", [])
            no_ += [list(p) for p in pairs if list(p) not in no_]
            del no_[:-200]
            store.save(self.cfg)
            close()
        row = len(pairs) + 1
        for c, (text, cmd) in enumerate((("넣기", add), ("아니요", no), ("나중에", close))):
            tk.Button(box, text=text, width=8, command=cmd, bg=KEY, fg=FG, relief="flat", font=FONT,
                      activebackground=KEY_HOVER, activeforeground=FG).grid(row=row, column=c, padx=(0, 6), pady=(8, 0), sticky="w")
        win.update_idletasks()
        x = self.root.winfo_x()
        y = self.root.winfo_y() - win.winfo_height() - 8
        if y < 0:
            y = self.root.winfo_y() + self.root.winfo_height() + 8
        win.geometry("+%d+%d" % (x, y))
        try:
            winio.make_noactivate(win)
        except Exception:  # noqa: BLE001
            pass
        self.root.after(20000, close)
        self._learn_win = win

    def _record(self, out):
        """넣은 글을 기억한다 (말로 고치기, 오늘 넣은 글 목록)."""
        self.last_out = out
        self.history = (self.history + [out])[-30:]
        try:
            hwnd = winio.foreground()[0]
        except Exception:  # noqa: BLE001
            hwnd = None
        self.hist_meta = (self.hist_meta + [(getattr(self, "_cur_uid", None), time.monotonic(), hwnd)])[-30:]
        if self.cfg.get("log_today") and out.strip():
            today = time.strftime("%Y-%m-%d")
            if self.log_day != today:
                self.log, self.log_day = [], today
            self.log = (self.log + [(time.strftime("%H:%M"), out.strip())])[-300:]
            if self.log_win is not None and self.log_win.winfo_exists():
                self._log_fill()

    # ── 말로 고치기·말로 키 누르기 ──
    CMD_UNDO = re.compile(r"^(방금|마지막|조금 전)\s*(말|거|것|문장|내용)?\s*(지워|지우기|삭제|취소|없애)\s*(줘|주세요|해 ?줘|해)?[.!]?$")
    CMD_WORD = re.compile(r"^(한\s*)?(단어|낱말)\s*(지워|삭제)\s*(줘|주세요)?[.!]?$")
    CMD_REPLACE = re.compile(r"^(.{1,20}?)\s*(을|를)\s*(.{1,30}?)\s*(으로|로)\s*(바꿔|고쳐|수정해|변경해)\s*(줘|주세요)?[.!]?$")
    CMD_LOOKUP = re.compile(r"^(의학\s*)?용어\s*찾기\s*(.{1,40})$")
    CMD_PHRASE = re.compile(r"^문구\s*(.{1,20}?)\s*(넣어|입력해)?\s*(줘|주세요)?[.!]?$")
    CMD_TEMPLATE = re.compile(r"^서식\s*(.{1,20}?)\s*(열어|넣어|시작해|시작)?\s*(줘|주세요)?[.!]?$")
    CMD_INSERT = re.compile(r"^(서식\s*)?(넣기|넣어|입력|입력해|확인)\s*(줘|주세요)?[.!]?$")
    CMD_TIMES = re.compile(r"\s*(\d+|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s*번\s*$")
    TIMES = {"한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9, "열": 10}
    # (말, 가상 키, Ctrl, Shift)
    KEY_WORDS = (
        (("다음칸", "다음칸으로", "탭"), 0x09, False, False),
        (("이전칸", "이전칸으로", "앞칸", "앞칸으로"), 0x09, False, True),
        (("엔터",), 0x0D, False, False),
        (("위로", "위쪽", "위쪽으로"), 0x26, False, False),
        (("아래로", "아래쪽", "아래쪽으로"), 0x28, False, False),
        (("왼쪽", "왼쪽으로"), 0x25, False, False),
        (("오른쪽", "오른쪽으로"), 0x27, False, False),
        (("줄처음", "줄처음으로", "줄앞으로", "홈"), 0x24, False, False),
        (("줄끝", "줄끝으로", "엔드"), 0x23, False, False),
        (("지우기", "백스페이스"), 0x08, False, False),
        (("띄어쓰기", "스페이스", "한칸띄워"), 0x20, False, False),
        (("이스케이프", "esc"), 0x1B, False, False),
        (("저장", "저장하기"), ord("S"), True, False),
        (("모두선택", "전체선택"), ord("A"), True, False),
        (("복사", "복사하기"), ord("C"), True, False),
        (("붙여넣기",), ord("V"), True, False),
        (("되돌리기", "실행취소"), ord("Z"), True, False),
    )
    KEY_MAP = {w: (vk, ctrl, shift) for words, vk, ctrl, shift in KEY_WORDS for w in words}
    KEY_HELP = ("다음 칸(Tab) · 이전 칸(Shift+Tab) · 엔터 · 위로 · 아래로 · 왼쪽 · 오른쪽 · 줄 처음 · 줄 끝 · 지우기 · 띄어쓰기\n"
                "저장(Ctrl+S) · 모두 선택 · 복사 · 붙여넣기 · 되돌리기(Ctrl+Z) · 이스케이프\n"
                "'아래로 세 번'처럼 횟수를 붙일 수 있습니다.")

    def _key_command(self, t):
        """말로 키 누르기: (가상 키, Ctrl, Shift, 횟수) 또는 None."""
        times = 1
        m = self.CMD_TIMES.search(t)
        if m:
            g = m.group(1)
            times = int(g) if g.isdigit() else self.TIMES[g]
            t = t[:m.start()]
        w = re.sub(r"[\s.,!?]", "", t).lower()
        for suffix in ("눌러주세요", "눌러줘", "눌러", "해주세요", "해줘", "주세요", "줘", "해"):
            if w.endswith(suffix) and len(w) > len(suffix):
                w = w[:-len(suffix)]
                break
        if w.endswith("키") and len(w) > 1:
            w = w[:-1]
        hit = self.KEY_MAP.get(w)
        return (hit[0], hit[1], hit[2], times) if hit else None

    CMD_SUMMARY = re.compile(r"^(대화|차트|진료|바이탈|활력\s*징후)?\s*요약\s*(시작|열어|해)?\s*(줘|주세요)?[.!]?$")
    CMD_SUMMARY_END = re.compile(r"^(요약\s*)?(넣기|넣어|입력|입력해|끝|마침|완료)\s*(줘|주세요)?[.!]?$")
    CMD_MODE_TALK = re.compile(r"^대화\s*모드(로)?\s*(바꿔|전환|시작)?\s*(줘|주세요)?[.!]?$")
    CMD_MODE_WRITE = re.compile(r"^(작성|받아쓰기)\s*모드(로)?\s*(바꿔|전환)?\s*(줘|주세요)?[.!]?$")
    CMD_SOAP = re.compile(r"^(SOAP|soap|에스오에이피|에스 오 에이 피|소프|솝)\s*(로|으로)?\s*(넣기|보내|만들어|바꿔)?\s*(줘|주세요)?[.!]?$")
    CMD_DISEASE = re.compile(r"^상병\s*(코드)?\s*(찾기|검색)?\s*(.{1,30}?)[.!?]?$")
    # 칸 채우기: "칸 채우기 혈압 120에 80 맥박 80 …" → 정한 칸 순서대로 Tab으로 넘기며 넣는다.
    CMD_VITALS = re.compile(r"^(칸\s*채우기|칸\s*채워\s*줘|바이탈\s*입력|활력\s*징후\s*입력|활력징후\s*넣기|바이탈\s*넣기)[\s,.:]*(.+)$")
    _V = r"\s*(줘|주세요|줄래)?[.!]?$"
    UI_CMDS = ((re.compile(r"^문구\s*(창|단추)?\s*(보여|열어|띄워)" + _V), "phrases"),
               (re.compile(r"^(설정|설정\s*창)\s*(을|좀)?\s*(열어|보여|띄워)" + _V), "settings"),
               (re.compile(r"^(오늘\s*)?(기록|넣은\s*글)\s*(을|좀)?\s*(보여|열어|띄워)" + _V), "log"),
               (re.compile(r"^막대\s*(를|좀)?\s*(숨겨|숨기기|숨겨\s*줘|치워)" + _V), "hide"),
               (re.compile(r"^막대\s*(를|좀)?\s*(보여|보이게\s*해|다시\s*보여)" + _V), "show"),
               (re.compile(r"^(말하기|받아쓰기|듣기)\s*(를|좀)?\s*(멈춰|꺼|끄기|그만|중지|끝)" + _V), "stop"),
               (re.compile(r"^(SOAP|soap|소프|솝)\s*(창|서식)?\s*(열어|보여|띄워)" + _V), "soap"),
               (re.compile(r"^상병\s*(찾기)?\s*(창)?\s*(열어|띄워)" + _V), "disease"))

    def _ui_command(self, action):
        if action == "phrases":
            if self.popup is None:
                self.toggle_phrases()
        elif action == "settings":
            self.open_settings()
        elif action == "log":
            if self.log_win is None or not self.log_win.winfo_exists():
                self.toggle_log()
        elif action == "hide":
            if self.tray is not None:
                self.set_bar_visible(False)
            else:
                self._notice("알림 영역 아이콘이 없어 숨길 수 없습니다")
        elif action == "show":
            self.set_bar_visible(True)
        elif action == "stop":
            self.stop()
        elif action == "soap":
            self._bar_soap()
        elif action == "disease":
            self.open_disease("")

    def fill_vitals(self, said):
        """말한 활력징후를 프로그램별 '칸 순서'대로 Tab으로 넘기며 넣는다 (빈 값은 칸만 넘긴다)."""
        c = chartsum.Collector()
        c.feed(said)
        vals = c.values
        if not vals:
            self._notice("활력징후를 알아듣지 못했습니다 · 예: 칸 채우기 혈압 120에 80 맥박 80")
            return
        eff = self.rule()
        order = [x for x in re.split(r"[,\s/·]+", eff.get("vital_order") or VITAL_ORDER) if x]
        cells = []
        for name in order:
            key, part = VITAL_SLOTS.get(name, (None, None))
            v = vals.get(key, "") if key else ""
            if part is not None and v:
                v = (v.split("/") + [""])[part]
            cells.append(v)
        while cells and not cells[-1]:
            cells.pop()
        if self.editor is not None:
            self.editor.add(c.summary())
            return
        for i, v in enumerate(cells):
            if i:
                winio.press(0x09)
            if v:
                winio.type_text(v, eff["newline"])
        shown = " ".join("%s %s" % (chartsum.NAME[k], vals[k]) for k in chartsum.ORDER if k in vals)
        self.last_out = ""
        self.history = []          # Tab으로 칸을 옮겼으므로 '지워 줘'로 되돌리지 않는다
        if self.cfg.get("log_today") and shown:
            self.log = (self.log + [(time.strftime("%H:%M"), "칸 채우기: " + shown)])[-300:]
        self._notice("칸 채우기: " + shown, 5000)
        self._check_alert(shown)

    # ── 문구·서식 속 자동 채움: {오늘} {지금} {요일} {내 이름} ──
    def fill_vars(self, content):
        if not content or "{" not in content:
            return content
        now = time.localtime()
        today = numfmt.fmt_date(now.tm_year, now.tm_mon, now.tm_mday, self.cfg.get("date_fmt", "dot"))
        day = lambda k: time.localtime(time.time() + k * 86400)
        fmt = lambda t: numfmt.fmt_date(t.tm_year, t.tm_mon, t.tm_mday, self.cfg.get("date_fmt", "dot"))
        try:
            clip = self.root.clipboard_get()
        except tk.TclError:
            clip = ""
        values = {"오늘": today, "날짜": today, "지금": time.strftime("%H:%M", now), "시간": time.strftime("%H:%M", now),
                  "시각": time.strftime("%H:%M", now), "어제": fmt(day(-1)), "내일": fmt(day(1)), "모레": fmt(day(2)),
                  "요일": "월화수목금토일"[now.tm_wday] + "요일", "내 이름": self.cfg.get("my_name", ""),
                  "내이름": self.cfg.get("my_name", ""), "이름": self.cfg.get("my_name", ""),
                  "부서": self.cfg.get("my_dept", ""), "내 부서": self.cfg.get("my_dept", ""),
                  "내 전화": self.cfg.get("my_phone", ""), "전화": self.cfg.get("my_phone", ""),
                  "복사한 글": clip[:2000], "클립보드": clip[:2000]}
        return re.sub(r"\{\s*([^{}]{1,8}?)\s*\}", lambda m: values.get(m.group(1), m.group(0)), content)

    CMD_DIALOG = re.compile(r"^대화\s*(넣기|넣어|입력|입력해)\s*(줘|주세요)?[.!]?$")
    CMD_SUMMARY_CLOSE = re.compile(r"^요약\s*(닫기|닫아|취소)\s*(줘|주세요)?[.!]?$")

    def _summary_command(self, raw):
        """대화 요약 창이 열려 있을 때: 명령이 아니면 말을 요약 창에 넘긴다."""
        t = raw.strip()
        spk, self._spk = self._spk, None
        if self.CMD_MODE_WRITE.match(t):
            self.toggle_mode()
        elif self.CMD_MODE_TALK.match(t):
            pass
        elif self.CMD_DIALOG.match(t):
            self._summary_insert(dialog=True)
        elif self.CMD_SOAP.match(t):
            self._summary_to_soap()
        elif self.CMD_SUMMARY_END.match(t):
            self._summary_insert()
        elif self.CMD_SUMMARY_CLOSE.match(t):
            self.summary.close()
        elif not self.CMD_SUMMARY.match(t):
            self.summary.feed(t, spk)
        return True

    def open_summary(self):
        self._close_popup()
        if self.summary is not None:
            self.summary.win.lift()
            return
        if self.editor is not None:
            self._notice("열린 창을 먼저 넣거나 닫아 주세요")
            return
        self.summary = SummaryWindow(self)
        self._sync_audio()
        self.show_mode()

    # ── 작성 모드 ↔ 대화 모드 ──
    MODE_TALK_BG = "#2563EB"

    def show_mode(self):
        """막대의 모드 단추를 지금 모드에 맞춘다."""
        if self.summary is not None:
            self.btn_mode.configure(text="대화 모드", bg=self.MODE_TALK_BG, fg="white")
        else:
            self.btn_mode.configure(text="작성 모드", bg=KEY, fg=FG if self._active_look else self.DIM_FG)

    def toggle_mode(self):
        if self.summary is None:
            self._note_target()
            self.open_summary()
            if self.summary is not None:
                self._notice("대화 모드: 환자와 대화하면 화자별로 모아 요약합니다", 4000)
            return
        sw = self.summary
        if sw.entries and not messagebox.askyesno(
                "작성 모드로", "대화 모드에 모은 내용이 있습니다.\n넣지 않고 작성 모드로 바꿀까요?\n"
                "('아니요'를 누르면 대화 창에서 '요약 넣기'나 '대화 넣기'를 할 수 있습니다)", parent=sw.win):
            sw.win.lift()
            return
        sw.close()
        self._notice("작성 모드: 말한 글을 바로 넣습니다")

    def _summary_to_soap(self):
        """대화 모드에서 모은 증상(S)·활력징후(O)로 SOAP 서식 창을 연다."""
        sw = self.summary
        if sw is None:
            return
        sym, vit = sw.symptoms(), sw.vitals()
        sw.close()
        found = self._find_pair("templates", "SOAP", want_name=True)
        name, content = found if found else ("SOAP", "S:\nO:\nA:\nP:")
        self.open_template(name, content)
        if self.editor is not None and self.editor.is_template():
            self.editor.fill({"S": sym, "O": vit})
            self.editor.focus(2 if len(self.editor.boxes) > 2 else 0, give=False)
            self._notice("SOAP 서식에 증상(S)·활력징후(O)를 채웠습니다 · A, P를 말하고 '넣기'", 5000)

    # ── 상병 찾기 (상병마스터) ──
    def open_disease(self, query=""):
        self._close_popup()
        if medterms.diseases().count() == 0:
            self._notice("질병명 목록이 없습니다 · 최신 버전을 내려받아 주세요")
            return
        hits = medterms.diseases().search(query) if query else []
        if query and len(hits) == 1:
            self._put_disease(*hits[0])
            return
        if getattr(self, "picker", None) is not None and self.picker.win.winfo_exists():
            self.picker.set_query(query)
            self.picker.win.lift()
            return
        self.picker = DiseasePicker(self, query)

    def _put_disease(self, code, name):
        text = "%s %s" % (code, name)
        if self.editor is not None:
            self.editor.add(text)
            return
        target = self.target
        self.root.after(10, lambda: winio.focus_window(target))
        self.root.after(220, lambda: self._insert_now(text))

    # ── 대화 모드 최대 시간 ──
    def _talk_check(self):
        mins = int(self.cfg.get("talk_max", 15) or 0)
        sw = self.summary
        if mins <= 0 or sw is None or not self.dictation.is_listening():
            return
        if time.monotonic() - sw.opened > mins * 60:
            sw.opened = time.monotonic()      # 다시 켜면 그때부터 다시 센다
            self.stop()
            self._notice("대화 모드 %d분이 지나 듣기를 껐습니다 · 대화 창은 그대로 둡니다" % mins, 8000)

    # ── 말 없으면 자동으로 끄기 ──
    def _idle_check(self):
        secs = int(self.cfg.get("idle_off", 60) or 0)
        if secs <= 0 or self.headless or self.mode != "toggle" or self.paused or not self.dictation.is_listening():
            return
        if time.monotonic() - self.last_voice > secs:
            self.stop()
            self._notice("%s 동안 말이 없어 자동으로 껐습니다" % self._secs_label(secs), 6000)

    @staticmethod
    def _secs_label(secs):
        return "%d분" % (secs // 60) if secs >= 60 and secs % 60 == 0 else "%d초" % secs

    def _summary_insert(self, dialog=False):
        sw = self.summary
        if sw is None:
            return
        line = sw.dialog() if dialog else sw.line()
        sw.close()
        if not line:
            self._notice("넣을 대화가 없습니다" if dialog else "요약할 활력징후가 없습니다")
            return
        target = self.target
        self.root.after(10, lambda: winio.focus_window(target))
        self.root.after(220, lambda: self._insert_now(line))

    def _command(self, raw):
        """말로 한 명령이면 처리하고 True."""
        t = raw.strip()
        if self.summary is not None:
            return self._summary_command(raw)
        if (self.CMD_SUMMARY.match(t) and ("요약" in t)) or self.CMD_MODE_TALK.match(t):
            self.open_summary()
            return True
        if self.CMD_MODE_WRITE.match(t):
            self._notice("지금 작성 모드입니다")
            return True
        ed = self.editor
        if ed is not None and self.CMD_INSERT.match(t):
            self._editor_insert()
            return True
        if self.CMD_UNDO.match(t):
            self._undo_last()
            return True
        m = self.CMD_VITALS.match(t)
        if m:
            self.fill_vitals(m.group(2))
            return True
        for pat, action in self.UI_CMDS:
            if pat.match(t):
                self._ui_command(action)
                return True
        if self.CMD_WORD.match(t):
            if ed is not None:
                ed.delete_word()
            else:
                winio.send_ctrl(winio.VK_BACK)
                if self.history:
                    self.history[-1] = re.sub(r"\S+\s*$", "", self.history[-1])
            self._notice("낱말 하나를 지웠습니다")
            return True
        m = self.CMD_DISEASE.match(t)
        if m and m.group(3).strip():
            self.open_disease(m.group(3).strip())
            return True
        m = self.CMD_LOOKUP.match(t)
        if m:
            self.open_kmle(m.group(2).strip(" .?!"))
            return True
        m = self.CMD_PHRASE.match(t)
        if m:
            content = self._find_pair("phrases", m.group(1))
            if content is None:
                if not m.group(2):
                    return False  # '문구 …'로 시작하는 보통 문장일 수 있다
                self._notice("'%s' 문구를 찾지 못했습니다 · 설정 > 문구의 버튼 이름으로 말해 보세요" % m.group(1))
            else:
                self._put(self.fill_vars(content), attach=False)
            return True
        m = self.CMD_TEMPLATE.match(t)
        if m:
            name = self._find_pair("templates", m.group(1), want_name=True)
            if name is None:
                if not m.group(2):
                    return False
                self._notice("'%s' 서식을 찾지 못했습니다 · 설정 > 서식의 이름으로 말해 보세요" % m.group(1))
                return True
            self.open_template(*name)
            return True
        key = self._key_command(t)
        if key is not None:
            vk, ctrl, shift, times = key
            if ed is not None and ed.is_template() and vk == 0x09 and not ctrl:
                ed.move(-1 if shift else 1)
            elif ed is not None and ed.is_template():
                self._notice("서식 창이 열려 있습니다 · '넣기'라고 말하거나 '닫기'를 누르세요")
            elif ed is not None:
                self._editor_insert((vk, ctrl, shift, False, times))   # 확인 창의 글을 넣고 키를 누른다
            else:
                winio.press(vk, ctrl, shift, False, times)
                self._after_keys()
                self._notice("키를 눌렀습니다: %s" % t.rstrip(".!"))
            return True
        m = self.CMD_REPLACE.match(t)
        if m:
            # 바꿀 말을 찾지 못하면 명령이 아니라 보통 문장('일정을 다음 주로 바꿔 주세요')으로 넣는다.
            return self._replace(m.group(1).strip(), m.group(3).strip())
        return False

    def _undo_last(self):
        if self.editor is None and self._lock_away():
            self._notice("말을 넣은 칸으로 돌아가서 다시 해 주세요")
            return
        if self.editor is not None:
            self._notice("방금 말한 것을 지웠습니다" if self.editor.undo() else "지울 말을 찾지 못했습니다")
            return
        if not self.history:
            self._notice("지울 말을 찾지 못했습니다")
            return
        last = self.history.pop()
        if self.hist_meta:
            self.hist_meta.pop()
        winio.send_backspaces(len(last))
        self.last_out = self.history[-1] if self.history else ""
        if self.log and self.log[-1][1] == last.strip():
            self.log.pop()
        self._notice("방금 말한 것을 지웠습니다")

    def _replace(self, old, new):
        """최근에 넣은 글에서 old를 new로 바꾼다 (커서가 넣은 글 끝에 그대로 있을 때)."""
        if self.editor is None and self._lock_away():
            return False
        if self.editor is not None:
            if not self.editor.replace(old, new):
                return False
        else:
            text = "".join(self.history)
            i = text.rfind(old)
            if i < 0:
                return False
            tail = text[i:]
            new_tail = new + tail[len(old):]
            winio.send_backspaces(len(tail))
            self._emit(new_tail, self.rule())
            self.history = [text[:i] + new_tail]
            self.last_out = self.history[0]
        self._notice("'%s' → '%s' 바꿨습니다" % (old, new))
        self._learn([(old, new)])
        return True

    # ── 문구·서식 (내 것 + 공용) ──
    def shared(self):
        """공유폴더의 공용 문구·서식 파일 (읽기만 한다)."""
        empty = {"phrases": [], "templates": [], "dict": []}
        path = (self.cfg.get("shared_path") or "").strip()
        if not path:
            return empty
        try:
            stamp = (path, os.path.getmtime(path))
        except OSError:
            return empty
        if self._shared and self._shared[0] == stamp:
            return self._shared[1]
        try:
            with open(path, encoding="utf-8-sig") as f:
                obj = json.load(f)
            data = {"phrases": store._pairs(obj.get("phrases")), "templates": store._pairs(obj.get("templates")),
                    "dict": store._pairs(obj.get("dict"))}
        except (OSError, ValueError, AttributeError):
            data = empty
        self._shared = (stamp, data)
        return data

    def all_pairs(self, key):
        mine = [list(x) for x in self.cfg.get(key) or []]
        have = {tuple(x) for x in mine}
        return mine + [x for x in self.shared()[key] if tuple(x) not in have]

    def _find_pair(self, key, name, want_name=False):
        key_n = re.sub(r"\s", "", name or "")
        if not key_n:
            return None
        norm = lambda s: re.sub(r"\s", "", s or "")
        items = self.all_pairs(key)
        tests = [lambda t, c: norm(t) == key_n, lambda t, c: norm(t).startswith(key_n), lambda t, c: key_n in norm(t)]
        if key == "phrases":
            tests.append(lambda t, c: norm(c).startswith(key_n))
        for test in tests:
            for title, content in items:
                if test(title, content):
                    return (title, content) if want_name else content
        return None

    def open_template(self, name, content):
        self._close_popup()
        content = self.fill_vars(content)
        if self.editor is not None:
            if self.editor.is_template() or self.editor.result().strip():
                self._notice("열린 창을 먼저 넣거나 닫아 주세요")
                self.editor.win.lift()
                return
            self.editor.close()
        if not Editor.fields_of(content):
            self._put(content, attach=False)   # 칸이 없는 서식은 문구처럼 바로 넣는다
            return
        self.editor = Editor(self, (name, content))

    # ── 확인 창·서식 창 넣기 ──
    def _editor_insert(self, keys=None):
        ed = self.editor
        if ed is None:
            return
        body = ed.result()
        pairs = ed.pairs()
        attach = not ed.is_template()
        target = ed.target or self.target
        ed.close()
        self._learn(pairs)
        if not body.strip() and not keys:
            return
        self.target = target
        self.root.after(10, lambda: winio.focus_window(target))
        self.root.after(220, lambda: self._insert_now(body, keys, attach))

    def _after_keys(self):
        """키를 누른 뒤에는 커서가 옮겨졌을 수 있으므로 앞 글과 띄어 붙이지 않고, 말로 고치기 기록도 비운다."""
        self.last_out = ""
        self.history = []

    def _insert_now(self, body, keys=None, attach=True):
        if body.strip():
            attach = attach and self.last_out and not self.last_out[-1].isspace() and not textproc.starts_attached(body)
            out = (" " + body) if attach else body
            self._emit(out)
            self._record(out)
            self._flash(out)
            self._check_alert(out)
        if keys:
            winio.press(*keys)
            self._after_keys()

    def _learn(self, pairs):
        """확인 창·서식 창에서 고친 말을 배운다: 같은 고침이 두 번 나오면 교정 사전에 더한다."""
        if not self.cfg.get("learn", True):
            return
        import difflib
        learned = self.cfg.setdefault("learned", {})
        added = []
        for orig, edited in pairs:
            a, b = (orig or "").split(), (edited or "").split()
            if not a or not b or a == b:
                continue
            for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
                if op != "replace" or not (i2 - i1 <= 3 and j2 - j1 <= 3):
                    continue
                src = " ".join(a[i1:i2]).strip(".,?!")
                dst = " ".join(b[j1:j2]).strip(".,?!")
                if not src or not dst or len(src) > 20 or len(dst) > 20 or src.replace(" ", "") == dst.replace(" ", ""):
                    continue
                k = src + "\t" + dst
                learned[k] = learned.get(k, 0) + 1
                if learned[k] >= 2 and [src, dst] not in self.cfg["dict"]:
                    self.cfg["dict"].append([src, dst])
                    added.append("%s → %s" % (src, dst))
        if len(learned) > 300:
            for k in list(learned)[:len(learned) - 300]:
                del learned[k]
        try:
            store.save(self.cfg)
        except OSError:
            pass
        if added:
            self._notice("고친 말을 배웠습니다 (교정 사전에 더함): " + ", ".join(added), 5000)

    # ── 오늘 넣은 글 ──
    def toggle_log(self):
        self._close_popup()
        if self.log_win is not None and self.log_win.winfo_exists():
            self.log_win.destroy()
            self.log_win = None
            return
        win = tk.Toplevel(self.root)
        win.title("오늘 넣은 글")
        win.attributes("-topmost", True)
        win.resizable(False, False)
        body = ttk.Frame(win, padding=12)
        body.pack()
        note = ("말로 넣은 글이 여기에 모입니다. 프로그램을 끄면 지워집니다 (파일로 남기지 않습니다)."
                if self.cfg.get("log_today") else
                "설정 > 편의 기능에서 '오늘 넣은 글 목록'을 켜면 말로 넣은 글이 여기에 모입니다.")
        ttk.Label(body, text=note, foreground="#5C6573").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        lb = tk.Listbox(body, width=72, height=12, font=FONT, activestyle="none", relief="solid", borderwidth=1)
        lb.grid(row=1, column=0, sticky="nsew")
        sb = ttk.Scrollbar(body, orient="vertical", command=lb.yview)
        sb.grid(row=1, column=1, sticky="ns")
        lb.configure(yscrollcommand=sb.set)
        buttons = ttk.Frame(body)
        buttons.grid(row=2, column=0, columnspan=2, sticky="e", pady=(10, 0))

        def picked():
            sel = lb.curselection()
            return self.log[sel[0]][1] if sel and sel[0] < len(self.log) else None

        def again():
            text = picked()
            if text:
                target = self.target
                self.root.after(10, lambda: winio.focus_window(target))
                self.root.after(220, lambda: self._insert_now(text))

        def copy():
            text = picked()
            if text:
                self._clip_put(text, mine=True)
                secs = int(self.cfg.get("clip_clear", 30) or 0)
                self._notice("복사했습니다" + (" · %s 뒤 지웁니다" % self._secs_label(secs) if secs else ""))

        def clear():
            self.log = []
            self._log_fill()

        for c, (text, command) in enumerate((("다시 넣기", again), ("복사", copy), ("모두 지우기", clear), ("닫기", win.destroy))):
            ttk.Button(buttons, text=text, width=10, command=command).grid(row=0, column=c, padx=4)
        lb.bind("<Double-1>", lambda e: again())
        self.log_win, self.log_list = win, lb
        self._log_fill()
        win.update_idletasks()
        x = self.root.winfo_x() if self.root.winfo_viewable() else (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2
        y = (self.root.winfo_y() if self.root.winfo_viewable() else win.winfo_screenheight() - 120) - win.winfo_reqheight() - 40
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))

    def _log_fill(self):
        lb = self.log_list
        lb.delete(0, "end")
        for when, text in self.log:
            shown = text.replace("\n", " ↵ ")
            lb.insert("end", "%s   %s" % (when, shown if len(shown) <= 64 else shown[:63] + "…"))
        lb.see("end")

    # ── 고른 글 맞춤법 검사 ──
    def check_selection(self):
        """다른 프로그램에서 고른 글을 복사해 맞춤법을 다듬고 그 자리에 다시 붙여 넣는다."""
        try:
            old = self.root.clipboard_get()
        except tk.TclError:
            old = None
        self.root.clipboard_clear()
        self.root.update()
        winio.send_ctrl(ord("C"))
        self.root.after(300, lambda: self._check_after(old))

    def hanen_selection(self):
        """고른 글을 한영 자판으로 바꾼다 (영문으로 잘못 친 한글 dkssud → 안녕, 그 반대도). 고른 글이 없으면 커서 앞 낱말."""
        try:
            old = self.root.clipboard_get()
        except tk.TclError:
            old = None
        self.root.clipboard_clear()
        self.root.update()
        winio.wait_modifiers_released()
        winio.send_ctrl(ord("C"))
        self.root.after(300, lambda: self._hanen_after(old))

    def _hanen_after(self, old):
        import hanen
        try:
            sel = self.root.clipboard_get()
        except tk.TclError:
            sel = ""
        if not sel.strip():
            self._restore_clip(old)
            self._notice("바꿀 글을 마우스로 고른 뒤 %s를 누르세요" % winio.hotkey_label(self.cfg["hotkey_hanen"]))
            return
        new = hanen.convert(sel)
        if new == sel:
            self._restore_clip(old)
            self._notice("바꿀 것이 없습니다")
            return
        self._clip_put(new)
        winio.send_paste()
        self.root.after(700, lambda: self._restore_clip(old))
        self._notice("한영을 바꿨습니다: " + new[:20] + " · 되돌리려면 Ctrl+Z", 3500)

    def _restore_clip(self, old):
        """원래 클립보드 내용으로 되돌린다 (원래 비어 있었으면 비운다: 넣은 글이 남지 않게)."""
        self._clip_put(old, mine=False) if old is not None else self._clip_put(None)

    def _check_after(self, old):
        try:
            sel = self.root.clipboard_get()
        except tk.TclError:
            sel = ""
        if not sel.strip():
            self._restore_clip(old)
            self._notice("고칠 글을 마우스로 먼저 고른 뒤 %s를 누르세요" % winio.hotkey_label(self.cfg["hotkey_check"]))
            return
        fixed, n = grammar.fix_text(sel)
        fixed = textproc.apply(fixed, self.cfg["dict"], False) if self.cfg["dict"] else fixed
        if fixed == sel:
            self._restore_clip(old)
            self._notice("맞춤법을 확인했습니다 · 고칠 곳이 없습니다")
            return
        self._clip_put(fixed)
        winio.send_paste()
        self.root.after(700, lambda: self._restore_clip(old))
        self._notice("맞춤법을 %d곳 고쳤습니다 · 되돌리려면 Ctrl+Z" % max(n, 1), 4000)

    # ── 알림 영역·새 버전 ──
    def _watch_show_request(self):
        """다시 켜기(두 번째 실행)가 '화면에 보여 달라'고 부탁하면 막대·동전을 화면 안으로 다시 띄운다."""
        try:
            req = os.path.join(store.data_dir(), "show.request")
            if os.path.exists(req):
                os.remove(req)
                self.bring_back()
        except Exception:  # noqa: BLE001
            pass
        self.root.after(700, self._watch_show_request)

    def _autotest(self, step=0):
        """빌드 서버 시험: 실제 실행 상태에서 설정을 바꿔 저장해도 꺼지지 않는지 (엔진 바꾸기·막대·안전 탭)."""
        out = os.environ.get("MALO_AUTOTEST")

        def log(t):
            with open(out, "a", encoding="utf-8") as f:
                f.write(time.strftime("%H:%M:%S ") + t + "\n")
        try:
            if step == 0:
                if not self.ready:
                    self.root.after(1000, lambda: self._autotest(0))
                    return
                log("준비됨, 동전 %s" % (self.coin is not None))
                messagebox.showinfo = lambda *a, **k: None
                self.open_settings()
                st = self.settings
                st.v_engine.set("lean")
                st._save()
                log("일반 저장(가벼움)")
                st._bar_save()
                log("막대 저장")
                st._save_safety()
                log("안전 저장")
                st.destroy()
                self.root.after(15000, lambda: self._autotest(1))
            elif step == 1:
                log("15초 뒤 살아 있음, 준비 %s, 보임 %s" % (self.ready, self.root.winfo_viewable()))
                self.open_settings()
                st = self.settings
                st.v_engine.set("auto")
                st._save()
                st.destroy()
                self.root.after(15000, lambda: self._autotest(2))
            elif step == 2:
                log("다시 자동으로 바꾼 뒤 살아 있음, 준비 %s" % self.ready)
                self.root.after(20000, lambda: self._autotest(3))
            elif step == 3:
                log("끝 (정상 종료)")
                self.quit()
        except Exception as e:  # noqa: BLE001
            import traceback
            log("오류 %r %s" % (e, traceback.format_exc()))

    def bring_back(self):
        coin = getattr(self, "coin", None)
        if coin is not None:
            coin._fs_hidden = False
            coin._blink = 6
        self.root.deiconify()
        winio.make_noactivate(self.root)
        self.root.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x, y = self.root.winfo_x(), self.root.winfo_y()
        w, h = self.root.winfo_width(), self.root.winfo_height()
        if x < 0 or y < 0 or x + w > sw or y + h > sh:          # 화면 밖에 있으면 안으로
            self.root.geometry("+%d+%d" % (max(0, (sw - w) // 2), max(0, sh - h - 90)))
        self.root.attributes("-topmost", False)
        self.root.attributes("-topmost", True)
        self.root.lift()
        self._notice("여기 있습니다 — 이미 켜져 있었습니다", 4000)

    def set_bar_visible(self, show):
        if show:
            self.root.deiconify()
            winio.make_noactivate(self.root)
        elif self.tray is not None:
            self.root.withdraw()

    def _tray_action(self, action):
        if action == "listen":
            self.toggle_listen()
        elif action == "bar":
            self.set_bar_visible(not self.root.winfo_viewable())
        elif action == "mode":
            self.toggle_mode()
        elif action == "log":
            self.toggle_log()
        elif action == "capture":
            self.open_capture()
        elif action == "camera":
            self.open_camera()
        elif action == "phone":
            self.set_phone_link(not self.cfg.get("phone_link"))
        elif action == "guide":
            self.open_guide()
        elif action == "users":
            self.open_users()
        elif action == "stats":
            self.open_stats()
        elif action == "acccheck":
            self.open_acccheck()
        elif action == "report":
            self.make_report()
        elif action == "fixapp":
            self.fix_app_input()
        elif action == "admin":
            self.restart_as_admin()
        elif action == "update":
            if self.new_build:
                self.install_update(self.new_build)
            else:
                self._notice("새 버전을 확인하는 중…", 3000)
                self._check_update(manual=True)
        elif action == "settings":
            self.open_settings()
        elif action == "quit":
            self.quit()

    def _check_update(self, manual=False):
        current = updater.current_build()
        if not current:
            if manual:
                self._notice("버전 정보를 알 수 없습니다", 3000)
            return

        def run():
            try:
                latest = updater.latest_build()
            except Exception:  # noqa: BLE001
                if manual:
                    self.events.put(("upd_status", "새 버전을 확인하지 못했습니다 (인터넷 연결 확인)"))
                return
            if latest > current:
                self.events.put(("update", latest))
            elif manual:
                self.events.put(("upd_status", "지금 쓰는 1.1.%d이 최신입니다" % current))
        threading.Thread(target=run, daemon=True).start()

    # ── 클립보드 (환자 정보가 남지 않도록) ──
    def _clip_put(self, text, mine=False):
        """클립보드에 글을 넣는다. 설정에 따라 윈도우 클립보드 기록에 남기지 않고, mine이면 정한 시간 뒤 지운다."""
        done = False
        if not self.headless:
            try:
                done = winio.set_clipboard(text, private=bool(self.cfg.get("clip_private", True)))
            except Exception:  # noqa: BLE001
                done = False
        if not done:
            self.root.clipboard_clear()
            if text is not None:
                self.root.clipboard_append(text)
        self.root.update()
        if mine and text:
            self._clip_mark = (text, time.monotonic())

    def _clip_check(self):
        """'복사한 글 자동 지우기': 이 프로그램이 복사해 준 글이 그대로 남아 있으면 정한 시간 뒤 지운다."""
        mark = getattr(self, "_clip_mark", None)
        secs = int(self.cfg.get("clip_clear", 30) or 0)
        if not mark or secs <= 0 or time.monotonic() - mark[1] < secs:
            return
        self._clip_mark = None
        try:
            if self.root.clipboard_get() == mark[0]:
                self._clip_put(None)
        except tk.TclError:
            pass

    def _emit(self, text, eff=None):
        """지금 선택된 프로그램의 커서 자리에 글자를 넣는다."""
        eff = eff or self.rule()
        if not self._lock_away() and self._password_target():
            self._live_erase = None
            self._notice("🔒 비밀번호 칸에는 말을 넣지 않습니다", 3000)
            return "held"
        live, self._live_erase = self._live_erase, None
        if self._lock_away():
            old = live if (live and not self.live_frozen) else None
            if self._deliver_away(text, eff, old):
                if old:
                    self.live_typed = ""
                return None
            self._hold_away(text)
            return "held"
        if live and eff["input_mode"] == "type" and not self.live_frozen:
            # 실시간으로 넣어 둔 글을 정확한 최종 글로 고친다: 달라진 끝부분만 지우고 다시 쓴다.
            self._live_rewrite(live, text)
            return
        if live and not self.live_frozen:
            self._live_rewrite(live, "")
        fg = winio.user32.GetForegroundWindow()
        if winio.blocked_by_admin(fg):
            # 관리자 권한으로 실행된 프로그램(병원 메신저 등)에는 윈도우가 자판 입력을 막는다: 복사해 두고 알린다
            self._clip_put(text)
            self._notice("이 프로그램은 관리자 권한이라 직접 못 넣어 복사해 두었습니다 · Ctrl+V로 붙여 넣으세요 "
                         "(알림 영역 메뉴 › 관리자 권한으로 다시 켜기)", 9000)
            return
        if eff["input_mode"] == "message":
            ctrl = winio.focus_control(fg)
            self._clip_put(text)
            if not winio.paste_message(ctrl):
                winio.send_paste()
            return
        if eff["input_mode"] == "paste":
            try:
                old = self.root.clipboard_get()
            except tk.TclError:
                old = None
            self._clip_put(text)
            winio.send_paste()
            self.root.after(500, lambda: self._restore_clip(old))
        else:
            ctrl = winio.focus_control(fg)
            before = winio.text_length(ctrl)
            winio.type_text(text, eff["newline"])
            if before is not None:
                # 보통 글 칸인데 글자 수가 그대로면 자판 입력이 막힌 것 (자판 보안 프로그램 등): 붙여넣기로 다시
                self.root.after(250, lambda: self._verify_typed(ctrl, before, text, eff))

    def _verify_typed(self, ctrl, before, text, eff):
        after = winio.text_length(ctrl)
        if after is None or after != before:
            return
        self._clip_put(text)
        if not winio.paste_message(ctrl):
            winio.send_paste()
        self._remember_mode("message")
        self._notice("자판 입력이 막혀 붙여넣기로 넣었습니다 · 이 프로그램은 다음부터 붙여넣기로 넣습니다", 5000)

    def _remember_mode(self, mode, newline=None):
        """지금 프로그램의 넣는 방식을 '프로그램별 자동 설정'에 적어 둔다."""
        exe = (self.target_exe or "").strip()
        if not exe:
            return None
        rules = [list(r) for r in self.cfg.get("app_rules") or []]
        for r in rules:
            if len(r) >= 4 and str(r[0]).strip().lower() == exe.lower():
                r[2] = mode
                if newline:
                    r[3] = newline
                break
        else:
            rules.append([exe, "", mode, newline or ""])
        self.cfg["app_rules"] = rules
        store.save(self.cfg)
        return exe

    def open_guide(self):
        import guide
        g = getattr(self, "guide", None)
        if g is not None:
            try:
                g.win.lift()
                return g
            except tk.TclError:
                pass
        self.guide = guide.GuideWindow(self)
        return self.guide

    def make_report(self):
        import report
        try:
            path = report.make(self)
        except Exception as e:  # noqa: BLE001
            messagebox.showwarning("문제 보고서", "만들지 못했습니다: %s" % e, parent=self.root)
            return None
        messagebox.showinfo("문제 보고서", "바탕 화면에 만들었습니다:\n%s\n\n음성·받아쓴 글·API 키는 들어 있지 않습니다.\n"
                            "이 파일을 개발자에게 보내 주세요." % os.path.basename(path), parent=self.root)
        try:
            os.startfile(os.path.dirname(path))
        except Exception:  # noqa: BLE001
            pass
        return path

    def set_phone_link(self, on, quiet=False):
        """휴대폰 '말로 쓰는 키보드' 앱이 휴대폰 음성 인식으로 받아 적은 글을 블루투스로 받는다."""
        import btlink
        if on:
            if getattr(self, "phone", None) is None:
                self.phone = btlink.PhoneLink(lambda t: self.events.put(("phone_text", t)),
                                              lambda st, info=None: self.events.put(("phone", (st, info))))
            ok = self.phone.start()
            if not ok:
                err = self.phone.error or "블루투스를 쓸 수 없습니다"
                self.phone = None
                self.cfg["phone_link"] = False
                store.save(self.cfg)
                if not quiet:
                    messagebox.showwarning("말로 쓰는 키보드 PC", "휴대폰에서 받기를 켜지 못했습니다.\n\n%s\n\n"
                                           "PC에 블루투스가 없으면 USB 블루투스 동글을 꽂아 주세요." % err)
                return False
            self.cfg["phone_link"] = True
            store.save(self.cfg)
            if not quiet:
                self._notice("휴대폰에서 받기를 켰습니다 · 휴대폰 앱 › 'PC에 말하기'에서 이 PC를 고르세요", 6000)
            return True
        if getattr(self, "phone", None) is not None:
            self.phone.stop()
            self.phone = None
        self.cfg["phone_link"] = False
        store.save(self.cfg)
        if not quiet:
            self._notice("휴대폰에서 받기를 껐습니다", 3000)
        return False

    def fix_app_input(self):
        """'이 프로그램에 글이 안 들어가요': 마지막에 글을 넣으려던 프로그램을 살펴 알맞게 바꾼다."""
        target, exe = self.target, (self.target_exe or "")
        if not target or not exe:
            messagebox.showinfo("말로 쓰는 키보드 PC", "글을 넣을 프로그램(메신저 등)의 입력 칸을 한 번 누른 뒤, 막대의 마이크를 켰다 끄고 다시 해 보세요.",
                                parent=self.root)
            return
        if winio.blocked_by_admin(target):
            if messagebox.askyesno(
                    "말로 쓰는 키보드 PC",
                    "'%s'은(는) 관리자 권한으로 실행 중이라, 윈도우가 일반 프로그램의 자판 입력을 막습니다.\n\n"
                    "말로 쓰는 키보드도 관리자 권한으로 다시 켜면 넣을 수 있습니다. 지금 다시 켤까요?\n"
                    "(윈도우가 '이 앱이 변경하도록 허용할까요?'를 물으면 '예')" % exe, parent=self.root):
                self.restart_as_admin()
            return
        cur = self.rule()["input_mode"]
        nxt = {"type": "paste", "paste": "message"}.get(cur, "type")
        self._remember_mode(nxt, "shift_enter")
        names = {"paste": "붙여넣기 (Ctrl+V)", "message": "붙여넣기 메시지 (자판 보안 프로그램이 있을 때)", "type": "직접 입력"}
        messagebox.showinfo("말로 쓰는 키보드 PC",
                            "'%s'에 글을 넣는 방식을 '%s'(으)로 바꾸고, 줄바꿈은 Shift+Enter로 해 두었습니다 (메신저에서 말하다 보내지지 않게).\n\n"
                            "다시 해 보고도 안 들어가면 이 메뉴를 한 번 더 누르세요. 다른 방식으로 바꿉니다.\n"
                            "(설정 › 프로그램별 에서 고치거나 지울 수 있습니다)" % (exe, names[nxt]), parent=self.root)

    def restart_as_admin(self):
        if winio.self_elevated():
            self._notice("이미 관리자 권한으로 켜져 있습니다", 3000)
            return
        if winio.relaunch_as_admin("--wait-old"):
            self.quit()
        else:
            self._notice("관리자 권한으로 켜지 못했습니다 (병원 PC는 전산팀 허가가 필요할 수 있습니다)", 6000)

    # ── 넣은 글 확인 알림: 숫자·좌우·부정어 ──
    ALERTS = (("숫자", re.compile(r"\d")),
              ("좌우", re.compile(r"(좌측|우측|왼쪽|오른쪽|양측|좌우|\bRt\b|\bLt\b|\bRight\b|\bLeft\b|#\d{2})", re.I)),
              ("부정어", re.compile(r"(없음|없고|없었|없다|없어|없이|않|아니|안\s|못\s|음성|negative|\(-\)|무증상)", re.I)))

    def _check_alert(self, text):
        if not self.cfg.get("check_alert", True) or not text:
            return
        found = [name for name, pat in self.ALERTS if pat.search(text)]
        if not found:
            return
        self._notice("확인 필요: %s" % "·".join(found), 5000)
        self.dot.itemconfigure(self.dot_id, fill=DOT_SPEECH)
        self.bar_frame.configure(highlightbackground=DOT_SPEECH, highlightcolor=DOT_SPEECH)
        self._active_look = None          # 다음 확인 때 테두리를 원래 색으로 되돌린다
        self.root.after(5000, lambda: self._look(self.dictation.is_listening()))

    # ───────────────────────── 문구 버튼 ─────────────────────────

    def medpack(self):
        """의학용어 팩 (처음 쓸 때 한 번 읽는다). 내 용어·공용 용어 파일이 바뀌면 다시 맞춘다."""
        if getattr(self, "_medpack", None) is None:
            self._medpack = medterms.Pack(store.data_dir())
            self._med_sig = None
        shared, stamp = [], None
        path = (self.cfg.get("med_shared") or "").strip()
        if path:
            try:
                stamp = (path, os.path.getmtime(path))
            except OSError:
                stamp = None
        sig = (tuple(tuple(x) for x in self.cfg.get("med_terms") or []), stamp)
        if sig != self._med_sig:
            if stamp:
                try:
                    shared = tabular.read_pairs(path)
                except Exception:  # noqa: BLE001
                    shared = []
            self._med_shared_n = len(shared)
            self._medpack.set_user(list(self.cfg.get("med_terms") or []) + shared)
            self._med_sig = sig
        return self._medpack

    # ── 고른 낱말 의학용어 찾기 (KMLE 검색 결과를 브라우저로 연다) ──
    KMLE = "https://www.kmle.co.kr/search.php?Search="

    def open_kmle(self, word):
        import urllib.parse
        import webbrowser
        word = re.sub(r"\s+", " ", word or "").strip()[:60]
        if not word:
            return
        try:
            q = urllib.parse.quote(word.encode("cp949"))   # KMLE는 EUC-KR로 검색어를 받는다
        except UnicodeEncodeError:
            q = urllib.parse.quote(word.encode("utf-8"))
        webbrowser.open(self.KMLE + q)
        self._notice("KMLE에서 찾는 중: %s" % word)

    # ── 고른 글을 사전에 등록 ──
    def register_selection(self):
        """다른 프로그램에서 고른 (잘못 적힌) 글을 복사해 '무엇으로 바꿀까요?' 창을 띄운다."""
        self._note_target()
        target = self.target
        try:
            old = self.root.clipboard_get()
        except tk.TclError:
            old = None
        self.root.clipboard_clear()
        self.root.update()
        winio.send_ctrl(ord("C"))

        def after():
            try:
                sel = self.root.clipboard_get()
            except tk.TclError:
                sel = ""
            self._restore_clip(old)
            sel = sel.strip().splitlines()[0].strip()[:40] if sel.strip() else ""

            def saved(spoken, written, where, replace_now):
                self.add_term(spoken, written, where)
                self._notice("등록했습니다: %s → %s" % (spoken, written), 4000)
                if replace_now and sel:
                    self.root.after(10, lambda: winio.focus_window(target))
                    self.root.after(250, lambda: self._paste_text(written))
            TermDialog(self.root, "사전에 등록", sel, "", on_save=saved, where="med" if self.cfg.get("medical") else "dict",
                       replace_option=bool(sel))
        self.root.after(300, after)

    def _paste_text(self, text):
        try:
            old = self.root.clipboard_get()
        except tk.TclError:
            old = None
        self._clip_put(text)
        winio.send_paste()
        self.root.after(700, lambda: self._restore_clip(old))

    def add_term(self, spoken, written, where="med"):
        """의학용어(내 용어) 또는 교정 사전에 더한다. 같은 '들리는 말'이 있으면 바꾼다."""
        key = "med_terms" if where == "med" else "dict"
        items = [list(x) for x in self.cfg.get(key) or [] if list(x)[0] != spoken]
        items.append([spoken, written])
        self.cfg[key] = items
        store.save(self.cfg)

    def lookup_selection(self):
        try:
            old = self.root.clipboard_get()
        except tk.TclError:
            old = None
        self.root.clipboard_clear()
        self.root.update()
        winio.send_ctrl(ord("C"))

        def after():
            try:
                sel = self.root.clipboard_get()
            except tk.TclError:
                sel = ""
            self._restore_clip(old)
            sel = sel.strip().splitlines()[0].strip() if sel.strip() else ""
            if not sel:
                self._notice("찾을 낱말을 마우스로 먼저 고른 뒤 %s를 누르세요" % winio.hotkey_label(self.cfg["hotkey_lookup"]))
                return
            self.open_kmle(sel)
        self.root.after(300, after)

    def _close_popup(self):
        if self.popup is not None and self.popup.winfo_exists():
            self.popup.destroy()
        self.popup = None

    def toggle_phrases(self):
        if self.popup is not None and self.popup.winfo_exists():
            self._close_popup()
            return
        pop = tk.Toplevel(self.root)
        pop.overrideredirect(True)
        pop.attributes("-topmost", True)
        pop.configure(bg=BG, padx=8, pady=8)
        mine = [list(x) for x in self.cfg["phrases"]]
        have = {tuple(x) for x in mine}
        shared = self.shared()
        common = [x for x in shared["phrases"] if tuple(x) not in have]
        templates = self.all_pairs("templates")
        sections = [("내 문구", mine, False), ("공용 문구", common, False),
                    ("서식·요약", templates + [["대화 요약", None], ["상병 찾기", "__disease__"]], True)]
        row = 0
        if not (mine or common):
            tk.Label(pop, text="설정의 '문구'에서 자주 쓰는 문구를 등록하세요", bg=BG, fg=SUB, font=FONT, anchor="w").grid(
                row=0, column=0, columnspan=3, sticky="w", padx=3)
            row = 1
        for title, items, is_template in sections:
            if not items:
                continue
            if title:
                tk.Label(pop, text=title, bg=BG, fg=SUB, font=FONT, anchor="w").grid(
                    row=row, column=0, columnspan=3, sticky="w", padx=3, pady=(4 if row else 0, 0))
                row += 1
            for i, (name, content) in enumerate(items):
                label = (name or content).strip()
                if len(label) > 10:
                    label = label[:9] + "…"
                if is_template and content is None:
                    command = lambda: (self._note_target(), self.open_summary())
                elif is_template and content == "__disease__":
                    command = lambda: (self._note_target(), self.open_disease(""))
                elif is_template:
                    command = lambda n=name, c=content: (self._note_target(), self.open_template(n, c))
                else:
                    command = lambda c=content: self._phrase(c)
                self._button(pop, label, command, width=14).grid(row=row + i // 3, column=i % 3, padx=3, pady=3, sticky="ew")
            row += (len(items) + 2) // 3
        pop.update_idletasks()
        x = self.root.winfo_x()
        y = self.root.winfo_y() - pop.winfo_reqheight() - 6
        if y < 0:
            y = self.root.winfo_y() + self.root.winfo_height() + 6
        pop.geometry("+%d+%d" % (x, y))
        winio.make_noactivate(pop)
        self.popup = pop

    def _phrase(self, content):
        self._close_popup()
        self._note_target()
        self._put(self.fill_vars(content), attach=False)

    # ───────────────────────── 설정 창 ─────────────────────────

    def open_settings(self, first_run=False):
        self._close_popup()
        if self.settings is not None and self.settings.winfo_exists():
            self.settings.lift()
            self.settings.focus_force()
            return
        self.settings = SettingsWindow(self, first_run)

    def apply_settings(self, new):
        engine_changed = (new.get("engine", self.cfg["engine"]) != self.cfg["engine"]
                          or bool(new.get("mixed_lang", self.cfg.get("mixed_lang"))) != bool(self.cfg.get("mixed_lang"))
                          or new.get("refine", self.cfg.get("refine", "auto")) != self.cfg.get("refine", "auto")
                          or bool(new.get("save_cpu", self.cfg.get("save_cpu"))) != bool(self.cfg.get("save_cpu")))
        self.cfg.update(new)
        store.save(self.cfg)
        self._sync_audio()
        failed = self._register_hotkeys()
        if engine_changed and not self.headless:
            self.dictation.stop()
            self.ready = False
            self._status("인식 엔진을 바꾸는 중입니다…", DOT_BUSY)
            engine.THREAD_CAP = 2 if self.cfg.get("save_cpu") else None
            engine.HOTWORDS = self._write_hotwords()
            self.dictation.load(self.cfg["engine"], "" if self.cfg.get("mixed_lang") else "ko")
        elif not self.dictation.is_listening():
            self._show_idle()
        if failed:
            self._warn_hotkeys(failed)

    def _warn_hotkeys(self, failed):
        names = {"toggle": "켜고 끄는 단축키", "hold": "누르고 말하기 단축키", "check": "맞춤법 검사 단축키",
                 "lookup": "의학용어 찾기 단축키", "register": "사전 등록 단축키", "redo": "다시 말하기 단축키",
                 "capture": "글자 읽어 넣기 단축키", "recapture": "같은 자리 다시 읽기 단축키",
                 "pin": "넣을 칸 고정 단축키", "autolock": "자동 고정 켜고 끄기 단축키", "hanen": "한영 바꾸기 단축키"}
        messagebox.showwarning(
            "말로 쓰는 키보드 PC",
            "%s를 등록하지 못했습니다.\n다른 프로그램이 이미 쓰는 단축키일 수 있습니다. 설정에서 다른 키로 바꿔 주세요."
            % ", ".join(names[f] for f in failed))

    def quit(self):
        if self.tray is not None:
            try:
                self.tray.stop()
            except Exception:  # noqa: BLE001
                pass
        if self.editor is not None:
            self.editor.close()
        if self.summary is not None:
            self.summary.close()
        self.hotkeys.stop()
        self.cam_stop()
        try:
            self.stats.save()
            if self.pcsound is not None:
                self.pcsound.stop()
        except Exception:  # noqa: BLE001
            pass
        self.dictation.close_mic()
        self.dictation.stop()
        self.root.destroy()


class UsersWindow:
    """공용 PC: 사람마다 목소리 등록·교정 사전·설정을 따로 쓴다. 바꾸면 프로그램이 그 사람 것으로 다시 켜진다."""

    def __init__(self, app):
        self.app = app
        w = self.win = tk.Toplevel(app.root)
        w.title("말로 쓰는 키보드 PC · 사용자")
        w.resizable(False, False)
        w.attributes("-topmost", True)
        body = ttk.Frame(w, padding=(20, 16))
        body.pack()
        tk.Label(body, text="이 PC를 쓰는 사람", font=("맑은 고딕", 13, "bold"), fg="#1E3A8A").grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Label(body, text="사람마다 목소리 등록·교정 사전·문구·설정을 따로 둡니다.",
                 font=FONT, fg="#5C6573", justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 8))
        self.lst = tk.Listbox(body, height=7, width=30, font=FONT, activestyle="none", exportselection=False)
        self.lst.grid(row=2, column=0, rowspan=4, sticky="nwe")
        self.lst.bind("<Double-Button-1>", lambda e: self.use())
        ttk.Button(body, text="이 사람으로 쓰기", width=16, command=self.use).grid(row=2, column=1, sticky="nw", padx=(12, 0))
        ttk.Button(body, text="사람 추가", width=16, command=self.add).grid(row=3, column=1, sticky="nw", padx=(12, 0), pady=(6, 0))
        ttk.Button(body, text="지우기", width=16, command=self.remove).grid(row=4, column=1, sticky="nw", padx=(12, 0), pady=(6, 0))
        self.name = ttk.Entry(body, width=32)
        self.name.grid(row=6, column=0, sticky="we", pady=(10, 0))
        tk.Label(body, text="← 추가할 이름", font=FONT, fg="#5C6573").grid(row=6, column=1, sticky="w", padx=(12, 0), pady=(10, 0))
        self.msg = tk.Label(body, text="", font=FONT, fg="#B91C1C", anchor="w")
        self.msg.grid(row=7, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Button(body, text="닫기", width=10, command=w.destroy).grid(row=8, column=1, sticky="e", pady=(8, 0))
        self.refresh()
        w.update_idletasks()
        w.geometry("+%d+%d" % ((w.winfo_screenwidth() - w.winfo_width()) // 2, 160))

    def refresh(self):
        pr = store.profiles()
        self.lst.delete(0, "end")
        for i, n in enumerate(pr["names"]):
            self.lst.insert("end", n + ("   (지금 사용 중)" if n == pr["current"] else ""))
            if n == pr["current"]:
                self.lst.selection_set(i)
        self.names = pr["names"]

    def _picked(self):
        sel = self.lst.curselection()
        return self.names[sel[0]] if sel else None

    def use(self):
        n = self._picked()
        if n and n != store.current_user():
            self.win.destroy()
            self.app.switch_user(n)

    def add(self):
        err = store.add_user(self.name.get())
        if err:
            self.msg.configure(text=err)
            return
        self.msg.configure(text="추가했습니다. 고르고 '이 사람으로 쓰기'를 누른 뒤, 그 사람 목소리로 마이크 테스트를 해 주세요.", fg="#15803D")
        self.name.delete(0, "end")
        self.refresh()

    def remove(self):
        n = self._picked()
        if not n:
            return
        if n == store.DEFAULT_USER:
            self.msg.configure(text="'기본' 사용자는 지울 수 없습니다.", fg="#B91C1C")
            return
        if n == store.current_user():
            self.msg.configure(text="지금 쓰는 사람은 지울 수 없습니다. 다른 사람으로 바꾼 뒤 지워 주세요.", fg="#B91C1C")
            return
        if messagebox.askyesno("사용자 지우기", "'%s'의 목소리 등록·사전·설정을 모두 지울까요?" % n, parent=self.win):
            store.remove_user(n)
            self.refresh()


class Editor:
    """넣기 전 확인 창과 서식 창. 말한 글은 지금 칸(파란 테두리)에 들어가고, '넣기'를 누르면 원래 프로그램에 들어간다."""

    LABEL_MAX = 15

    @classmethod
    def fields_of(cls, content):
        """서식 내용을 줄별로 나눈다: ('칸', 이름) 또는 ('글', 줄). 칸이 하나도 없으면 빈 목록."""
        lines = []
        for line in (content or "").replace("\r\n", "\n").split("\n"):
            m = re.match(r"^\s*([^:：]{1,%d}?)\s*[:：]\s*$" % cls.LABEL_MAX, line)
            lines.append(("field", m.group(1)) if m else ("text", line))
        return lines if any(kind == "field" for kind, _ in lines) else []

    def __init__(self, app, template, title=None, away=False):
        self.app = app
        self.template = template
        self.target = app.target          # 이 창의 글을 넣을 곳 (창을 연 때의 쓰던 창)
        self.lines = self.fields_of(template[1]) if template else [("field", None)]
        self.boxes, self.chunks, self.cur = [], [], 0
        win = tk.Toplevel(app.root)
        win.title(title or (("서식 · %s" % template[0]) if template else "넣기 전 확인"))
        win.attributes("-topmost", True)
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self.close)
        self.win = win
        body = ttk.Frame(win, padding=12)
        body.pack()
        target = app.rule()["name"] or app.target_exe or "선택된 프로그램"
        ttk.Label(body, text="넣을 곳: %s" % target, width=60).grid(row=0, column=0, columnspan=2, sticky="w")
        row = 1
        for kind, value in self.lines:
            if kind == "text":
                if template:
                    ttk.Label(body, text=value or " ", foreground="#5C6573").grid(row=row, column=1, sticky="w", pady=1)
                    row += 1
                continue
            box = tk.Text(body, width=66 if not template else 54, height=6 if not template else 2, font=FONT,
                          wrap="word", relief="flat", borderwidth=0, highlightthickness=2,
                          highlightbackground="#C9CED6", highlightcolor=ACCENT)
            if template:
                ttk.Label(body, text=value, width=12).grid(row=row, column=0, sticky="w", pady=4)
                box.grid(row=row, column=1, sticky="we", pady=4)
            else:
                box.grid(row=row, column=0, columnspan=2, sticky="we", pady=(6, 6))
            i = len(self.boxes)
            box.bind("<FocusIn>", lambda e, i=i: self.focus(i, give=False))
            box.bind("<Tab>", lambda e: (self.move(1), "break")[1])
            box.bind("<Shift-Tab>", lambda e: (self.move(-1), "break")[1])
            box.bind("<Control-Return>", lambda e: (self.app._editor_insert(), "break")[1])
            self.boxes.append(box)
            self.chunks.append([])
            row += 1
        hint = ("원래 칸에 넣지 못한 말입니다. 고칠 곳은 고친 뒤 넣을 곳을 고르세요. '여기에 넣기'는 지금 쓰던 창에 넣습니다."
                if away else
                "고칠 곳이 있으면 고친 뒤 '넣기'(Ctrl+Enter)를 누르세요. 계속 말하면 뒤에 이어 붙습니다."
                if not template else
                "말하면 파란 테두리 칸에 들어갑니다. '다음 칸', '이전 칸', '넣기'라고 말해도 됩니다.")
        ttk.Label(body, text=hint, foreground="#5C6573").grid(row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))
        buttons = ttk.Frame(body)
        buttons.grid(row=row + 1, column=0, columnspan=2, sticky="e", pady=(10, 0))
        items = [("넣기", self.app._editor_insert)]
        if away:
            # 고정해 둔 칸에 못 넣었을 때: 원래 칸 / 지금 쓰던 곳 / 버리기
            items = [("원래 칸에 넣기", self.app._editor_insert),
                     ("여기에 넣기", self._insert_here), ("버리기", self.close)]
        elif template:
            items += [("이전 칸", lambda: self.move(-1)), ("다음 칸", lambda: self.move(1))]
        else:
            items += [("비우기", self.clear)]
        if not away:
            items += [("닫기", self.close)]
        for c, (text, command) in enumerate(items):
            ttk.Button(buttons, text=text, width=13 if away else 10, command=command).grid(row=0, column=c, padx=4)
        self.focus(0, give=False)
        win.update_idletasks()
        root = app.root
        if root.winfo_viewable():
            x, y = root.winfo_x(), root.winfo_y() - win.winfo_reqheight() - 40
        else:
            x, y = (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2, win.winfo_screenheight() - win.winfo_reqheight() - 160
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))

    def _insert_here(self):
        """'여기에 넣기': 이 창을 열기 직전까지 쓰던 프로그램 창에 넣는다."""
        here = self.app.last_other
        if here and winio.is_window(here):
            self.target = here
        self.app._editor_insert()

    def is_template(self):
        return self.template is not None

    def fill(self, values):
        """칸 이름으로 미리 채운다: {'S': …, 'O': …} (이름은 대소문자·별칭을 넓게 본다)."""
        alias = {"s": "S", "주호소": "S", "c/c": "S", "cc": "S", "증상": "S", "subjective": "S",
                 "o": "O", "활력징후": "O", "v/s": "O", "vs": "O", "objective": "O"}
        i = 0
        for kind, label in self.lines:
            if kind != "field":
                continue
            key = alias.get(str(label).strip().lower())
            if key and values.get(key):
                self.set(values[key], i)
            i += 1

    def box(self):
        return self.boxes[self.cur]

    def focus(self, i, give=True):
        if not self.boxes:
            return
        self.cur = max(0, min(i, len(self.boxes) - 1))
        for j, b in enumerate(self.boxes):
            b.configure(highlightbackground=ACCENT if j == self.cur else "#C9CED6")
        if give:
            self.box().focus_set()
            self.box().mark_set("insert", "end")

    def move(self, step):
        self.focus(self.cur + step, give=self.win.focus_displayof() is not None)

    def get(self, i=None):
        return self.boxes[self.cur if i is None else i].get("1.0", "end-1c")

    def set(self, body, i=None):
        b = self.boxes[self.cur if i is None else i]
        b.delete("1.0", "end")
        b.insert("1.0", body)

    def live(self, txt):
        """말하는 동안 받아 적는 글을 지금 칸 끝에 회색으로 보여 준다 (말이 끝나면 최종 글로 바뀐다)."""
        box = self.box()
        self.live_clear()
        body = self.get()
        sep = " " if body and not body[-1].isspace() and not textproc.starts_attached(txt) else ""
        box.tag_configure("live", foreground="#7A8494")
        box.insert("end", sep + txt, ("live",))
        box.see("end")

    def live_clear(self):
        for box in self.boxes:
            ranges = box.tag_ranges("live")
            for i in range(len(ranges) - 2, -1, -2):
                box.delete(ranges[i], ranges[i + 1])

    def add(self, out):
        self.live_clear()
        body = self.get()
        if body and not body[-1].isspace() and not textproc.starts_attached(out):
            out = " " + out
        self.chunks[self.cur].append(out)
        self.box().insert("end", out)
        self.box().see("end")

    def clear(self):
        self.set("")
        self.chunks[self.cur] = []

    def undo(self):
        body, chunks = self.get(), self.chunks[self.cur]
        last = chunks[-1] if chunks else ""
        if last and body.endswith(last):
            chunks.pop()
            self.set(body[:-len(last)])
            return True
        return False

    def delete_word(self):
        body = self.get().rstrip()
        cut = body.rfind(" ")
        self.set(body[:cut + 1] if cut >= 0 else "")

    def replace(self, old, new):
        order = [self.cur] + [i for i in range(len(self.boxes)) if i != self.cur]
        for i in order:
            body = self.get(i)
            k = body.rfind(old)
            if k >= 0:
                self.set(body[:k] + new + body[k + len(old):], i)
                return True
        return False

    def result(self):
        if not self.template:
            return self.get(0)
        out, i = [], 0
        for kind, value in self.lines:
            if kind == "text":
                out.append(value)
            else:
                out.append(("%s: %s" % (value, self.get(i).strip())).rstrip())
                i += 1
        return "\n".join(out).strip("\n")

    def pairs(self):
        """(말로 넣은 글, 고친 뒤 글) 칸마다 — 고친 말 배우기에 쓴다."""
        return [("".join(c).strip(), self.get(i).strip()) for i, c in enumerate(self.chunks) if c]

    def close(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        if self.app.editor is self:
            self.app.editor = None


class SummaryWindow:
    """진료 대화 요약 창: 묻고 답한 말에서 활력징후만 골라 칸에 채운다. '넣기'를 누르면 한 줄로 넣는다."""

    def __init__(self, app):
        self.app = app
        self.opened = time.monotonic()
        self.col = chartsum.Collector()
        self.entries = []      # [화자 묶음 번호 또는 None, 말]
        self.groups = []       # {"name": 이름, "vec": 목소리 특징, "fixed": 등록한 목소리인지}
        voice = store.load_voice()
        self.speaker_on = bool(app.cfg.get("speaker_on", True)) and app.dictation.speakers.available()
        if self.speaker_on and voice:
            import numpy as np
            v = np.array(voice, dtype=np.float32)
            self.groups.append({"name": "의사", "vec": v / max(float(np.linalg.norm(v)), 1e-6), "fixed": True})
        win = tk.Toplevel(app.root)
        win.title("진료 대화 요약")
        win.attributes("-topmost", True)
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self.close)
        self.win = win
        body = ttk.Frame(win, padding=12)
        body.pack()
        target = app.rule()["name"] or app.target_exe or "선택된 프로그램"
        ttk.Label(body, text="넣을 곳: %s" % target).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(body, text=("환자와 대화하세요. 묻는 말은 빼고, 답한 수와 증상만 골라 적습니다. 칸은 직접 고쳐도 됩니다.\n"
                              "말로도 됩니다: 요약 넣기 · 대화 넣기 · SOAP로"),
                  foreground="#5C6573", justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 8))
        names = {"bp": "혈압", "pr": "맥박", "rr": "호흡", "bt": "체온", "spo2": "산소포화도",
                 "bst": "혈당", "bw": "체중", "ht": "키", "nrs": "통증 점수"}
        table = ttk.Frame(body)
        table.grid(row=2, column=0, sticky="nw")
        self.vars = {}
        for r, key in enumerate(chartsum.ORDER):
            ttk.Label(table, text=chartsum.NAME[key], width=6).grid(row=r, column=0, sticky="w", pady=2)
            ttk.Label(table, text=names[key], width=10, foreground="#5C6573").grid(row=r, column=1, sticky="w", pady=2)
            var = tk.StringVar()
            var.trace_add("write", lambda *a: self._refresh())
            ttk.Entry(table, textvariable=var, width=12).grid(row=r, column=2, sticky="w", pady=2)
            ttk.Label(table, text=chartsum.UNIT[key], width=7).grid(row=r, column=3, sticky="w", padx=(6, 0), pady=2)
            self.vars[key] = var
        side = ttk.Frame(body)
        side.grid(row=2, column=1, sticky="nsew", padx=(16, 0))
        if not self.speaker_on:
            who = "들은 말 (✓ = 칸에 넣은 말)"
        elif voice:
            who = "들은 말 (✓ = 칸에 넣은 말 · 두 번 누르면 화자 바꾸기)"
        else:
            who = "들은 말 (내 목소리 미등록 · 두 번 눌러 의사·환자 정하기)"
        ttk.Label(side, text=who, foreground="#5C6573").grid(row=0, column=0, sticky="w")
        self.heard = tk.Listbox(side, width=46, height=11, font=FONT, activestyle="none", relief="solid", borderwidth=1)
        self.heard.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.heard.bind("<Double-1>", lambda e: self._cycle_role())
        ttk.Label(body, text="증상 (환자가 말한 증상 · 주호소 후보)", foreground="#5C6573").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(10, 2))
        self.symptom = tk.Text(body, height=3, font=FONT, wrap="word", relief="solid", borderwidth=1)
        self.symptom.grid(row=4, column=0, columnspan=2, sticky="we")
        self.symptom.bind("<KeyRelease>", lambda e: self._refresh())
        self.preview = ttk.Label(body, text="")
        self.preview.grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))
        foot = ttk.Frame(body)
        foot.grid(row=6, column=0, columnspan=2, sticky="e", pady=(10, 0))
        for c, (text, command) in enumerate((("요약 넣기", self.app._summary_insert),
                                             ("대화 넣기", lambda: self.app._summary_insert(dialog=True)),
                                             ("SOAP로", self.app._summary_to_soap),
                                             ("비우기", self.clear), ("닫기", self.close))):
            ttk.Button(foot, text=text, width=10, command=command).grid(row=0, column=c, padx=4)
        self._refresh()
        win.update_idletasks()
        root = app.root
        if root.winfo_viewable():
            x, y = root.winfo_x(), root.winfo_y() - win.winfo_reqheight() - 40
        else:
            x, y = (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2, win.winfo_screenheight() - win.winfo_reqheight() - 160
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))

    SAME = 0.45   # 목소리 특징이 이만큼 비슷하면 같은 사람

    def _group_of(self, vec):
        """목소리 특징으로 화자 묶음을 고른다 (없으면 새로 만든다)."""
        if vec is None:
            return self.entries[-1][0] if self.entries else None
        best, bs = None, -1.0
        for i, g in enumerate(self.groups):
            sim = float((g["vec"] * vec).sum())
            if sim > bs:
                best, bs = i, sim
        if best is not None and bs >= self.SAME:
            g = self.groups[best]
            if not g["fixed"]:
                v = g["vec"] * 0.8 + vec * 0.2
                g["vec"] = v / max(float((v * v).sum()) ** 0.5, 1e-6)
            return best
        has_doctor = any(g["name"] == "의사" for g in self.groups)
        names = [g["name"] for g in self.groups]
        if has_doctor:
            name = next((n for n in ("환자", "보호자") if n not in names), "화자 %d" % (len(self.groups) + 1))
        else:
            name = "화자 %d" % (len(self.groups) + 1)
        self.groups.append({"name": name, "vec": vec, "fixed": False})
        return len(self.groups) - 1

    def _name(self, g):
        return self.groups[g]["name"] if g is not None and g < len(self.groups) else ""

    def feed(self, text, vec=None):
        g = self._group_of(vec) if self.speaker_on else None
        name = self._name(g)
        role = "doctor" if name == "의사" else ("patient" if name in ("환자", "보호자") else None)
        before = dict(self.col.values)
        took = self.col.feed(text, role)
        for key, value in self.col.values.items():
            if before.get(key) != value:
                self.vars[key].set(value)
        if role != "doctor" and chartsum.is_symptom(text):
            cur = self.symptom.get("1.0", "end-1c").rstrip()
            self.symptom.insert("end", (", " if cur else "") + chartsum.chart_style(text))
            took = True
            self._refresh()
        self.entries.append([g, text, took])
        self._show()

    def _show(self):
        self.heard.delete(0, "end")
        for g, text, took in self.entries:
            name = self._name(g)
            self.heard.insert("end", ("✓ " if took else "   ") + (name + ": " if name else "") + text)
        self.heard.see("end")

    def live(self, txt):
        """말하는 동안 받아 적는 말을 목록 맨 아래에 회색으로 보여 준다."""
        self._show()
        self.heard.insert("end", "   … " + txt)
        self.heard.itemconfigure("end", foreground="#7A8494")
        self.heard.see("end")

    def live_clear(self):
        self._show()

    def _cycle_role(self):
        """고른 줄의 화자를 의사 → 환자 → 보호자 차례로 바꾼다 (같은 목소리 묶음 전체)."""
        sel = self.heard.curselection()
        if not sel or not self.speaker_on:
            return
        g = self.entries[sel[0]][0]
        if g is None:
            return
        order = ["의사", "환자", "보호자"]
        cur = self.groups[g]["name"]
        new = order[(order.index(cur) + 1) % 3] if cur in order else "의사"
        for other in self.groups:       # 이름은 한 묶음만 갖는다: 바꿔치기
            if other is not self.groups[g] and other["name"] == new:
                other["name"] = cur if cur in order else "화자 %d" % (self.groups.index(other) + 1)
        self.groups[g]["name"] = new
        self._show()
        self.heard.selection_set(sel[0])

    def dialog(self):
        """화자별 대화: 같은 사람이 이어 말한 것은 한 줄로."""
        lines = []
        for g, text, _took in self.entries:
            name = self._name(g) or "말"
            if lines and lines[-1][0] == name:
                lines[-1][1] += " " + text
            else:
                lines.append([name, text])
        return "\n".join("%s: %s" % (n, t) for n, t in lines)

    def _values(self):
        return {k: v.get() for k, v in self.vars.items()}

    def vitals(self):
        return chartsum.Collector().summary(self._values())

    def symptoms(self):
        return re.sub(r"\s+", " ", self.symptom.get("1.0", "end-1c")).strip(" ,")

    def line(self):
        vit, sym = self.vitals(), self.symptoms()
        if sym and vit:
            return "증상: %s\n활력징후: %s" % (sym, vit)
        return ("증상: " + sym) if sym else vit

    def _refresh(self):
        line = self.line().replace("\n", " / ")
        self.preview.config(text="넣을 글: " + (line if len(line) <= 90 else line[:89] + "…") if line else "넣을 글: (아직 없음)")

    def clear(self):
        self.col = chartsum.Collector()
        for v in self.vars.values():
            v.set("")
        self.entries = []
        self.groups = [g for g in self.groups if g["fixed"]]
        self.heard.delete(0, "end")
        self.symptom.delete("1.0", "end")
        self._refresh()

    def close(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        if self.app.summary is self:
            self.app.summary = None
            self.app._sync_audio()
            self.app.show_mode()


class DiseasePicker:
    """상병 찾기 창: 질병명이나 상병기호로 찾아 골라 넣는다."""

    def __init__(self, app, query=""):
        self.app = app
        win = tk.Toplevel(app.root)
        win.title("상병 찾기")
        win.attributes("-topmost", True)
        win.resizable(False, False)
        self.win = win
        body = ttk.Frame(win, padding=12)
        body.pack()
        ttk.Label(body, text="질병명이나 상병기호를 적으세요 (예: 위장염, 폐렴 상세불명, K52)", foreground="#5C6573").grid(
            row=0, column=0, columnspan=2, sticky="w")
        self.var = tk.StringVar(value=query)
        entry = ttk.Entry(body, textvariable=self.var, width=40, font=FONT)
        entry.grid(row=1, column=0, columnspan=2, sticky="we", pady=(6, 6))
        self.list = ttk.Treeview(body, columns=("c", "n"), show="headings", height=12, selectmode="browse")
        self.list.heading("c", text="상병기호")
        self.list.heading("n", text="질병명")
        self.list.column("c", width=90, anchor="w")
        self.list.column("n", width=520, anchor="w")
        self.list.grid(row=2, column=0, sticky="nsew")
        sb = ttk.Scrollbar(body, orient="vertical", command=self.list.yview)
        sb.grid(row=2, column=1, sticky="ns")
        self.list.configure(yscrollcommand=sb.set)
        foot = ttk.Frame(body)
        foot.grid(row=3, column=0, columnspan=2, sticky="we", pady=(10, 0))
        foot.columnconfigure(0, weight=1)
        self.count = ttk.Label(foot, text="", foreground="#5C6573")
        self.count.grid(row=0, column=0, sticky="w")
        ttk.Button(foot, text="넣기", width=10, command=self.pick).grid(row=0, column=1, padx=4)
        ttk.Button(foot, text="닫기", width=10, command=win.destroy).grid(row=0, column=2, padx=4)
        self.var.trace_add("write", lambda *a: self.search())
        self.list.bind("<Double-1>", lambda e: self.pick())
        entry.bind("<Return>", lambda e: self.pick())
        entry.bind("<Down>", lambda e: self.list.focus_set())
        self.list.bind("<Return>", lambda e: self.pick())
        self.hits = []
        self.search()
        win.update_idletasks()
        root = app.root
        x = root.winfo_x() if root.winfo_viewable() else (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2
        y = (root.winfo_y() if root.winfo_viewable() else win.winfo_screenheight() - 120) - win.winfo_reqheight() - 40
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))
        entry.focus_set()

    def set_query(self, q):
        self.var.set(q)

    def search(self):
        q = self.var.get().strip()
        self.hits = medterms.diseases().search(q, 200) if q else []
        self.list.delete(*self.list.get_children())
        for i, (code, name) in enumerate(self.hits):
            self.list.insert("", "end", iid=str(i), values=(code, name))
        if self.hits:
            self.list.selection_set("0")
            self.list.focus("0")
        self.count.config(text=("%d개 찾음" % len(self.hits)) if q else "")

    def pick(self):
        sel = self.list.selection()
        if not sel or int(sel[0]) >= len(self.hits):
            return
        code, name = self.hits[int(sel[0])]
        self.win.destroy()
        self.app._put_disease(code, name)


class TermDialog:
    """'들리는 말 → 바뀔 말' 한 줄을 적는 작은 창 (사전 등록·의학용어 추가·수정)."""

    def __init__(self, parent, title, spoken="", written="", on_save=None, where=None, replace_option=False):
        self.on_save = on_save
        win = tk.Toplevel(parent)
        win.title(title)
        win.attributes("-topmost", True)
        win.resizable(False, False)
        self.win = win
        body = ttk.Frame(win, padding=16)
        body.pack()
        ttk.Label(body, text="들리는 말", width=12).grid(row=0, column=0, sticky="w", pady=6)
        self.spoken = ttk.Entry(body, width=38, font=FONT)
        self.spoken.insert(0, spoken)
        self.spoken.grid(row=0, column=1, sticky="we", pady=6)
        ttk.Label(body, text="바뀔 말", width=12).grid(row=1, column=0, sticky="w", pady=6)
        self.written = ttk.Entry(body, width=38, font=FONT)
        self.written.insert(0, written)
        self.written.grid(row=1, column=1, sticky="we", pady=6)
        r = 2
        self.where = tk.StringVar(value=where or "med")
        if where is not None:
            ttk.Label(body, text="넣을 곳", width=12).grid(row=r, column=0, sticky="w", pady=6)
            box = ttk.Frame(body)
            box.grid(row=r, column=1, sticky="w", pady=6)
            ttk.Radiobutton(box, text="의학용어 (의학용어 모드에서)", value="med", variable=self.where).grid(row=0, column=0, sticky="w")
            ttk.Radiobutton(box, text="교정 사전 (늘)", value="dict", variable=self.where).grid(row=0, column=1, sticky="w", padx=(14, 0))
            r += 1
        self.replace_now = tk.BooleanVar(value=True)
        if replace_option:
            ttk.Checkbutton(body, text="고른 글도 지금 바꾸기", variable=self.replace_now).grid(row=r, column=1, sticky="w", pady=6)
            r += 1
        buttons = ttk.Frame(body)
        buttons.grid(row=r, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="저장", width=10, command=self.save).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="취소", width=10, command=win.destroy).grid(row=0, column=1, padx=4)
        for e in (self.spoken, self.written):
            e.bind("<Return>", lambda ev: self.save())
        win.bind("<Escape>", lambda ev: win.destroy())
        win.update_idletasks()
        x = (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2
        y = (win.winfo_screenheight() - win.winfo_reqheight()) // 3
        win.geometry("+%d+%d" % (x, y))
        win.focus_force()
        (self.written if spoken else self.spoken).focus_set()
        self.replace_option = replace_option

    def save(self):
        spoken, written = self.spoken.get().strip(), self.written.get().strip()
        if not spoken or not written:
            messagebox.showwarning("사전", "'들리는 말'과 '바뀔 말'을 모두 적어 주세요.", parent=self.win)
            return
        if spoken == written:
            messagebox.showwarning("사전", "두 말이 같습니다.", parent=self.win)
            return
        self.win.destroy()
        if self.on_save:
            self.on_save(spoken, written, self.where.get(), self.replace_option and bool(self.replace_now.get()))


def mic_names():
    try:
        import sounddevice as sd
        api = sd.default.hostapi
        api_name = sd.query_hostapis(api)["name"]
        return ["%s, %s" % (d["name"], api_name) for d in sd.query_devices()
                if d["max_input_channels"] > 0 and d["hostapi"] == api]
    except Exception:  # noqa: BLE001
        return []


class SettingsWindow(tk.Toplevel):
    DEFAULT_MIC = "기본 마이크"
    TEST_SECONDS = 15
    QUIET_SECONDS = 6
    TEST_IDLE = ("마이크를 고르고 '테스트'를 누르세요.\n"
                 "6초 동안 주변 소리(옆 사람 말소리 포함)를 재고, 15초 동안 문장을 읽으면\n"
                 "주변 목소리는 거르고 내 목소리만 듣도록 맞춥니다.")
    TEST_LINES = ("오늘 오후 두 시에 회의가 있습니다.",
                  "환자분 혈압은 백이십에 팔십입니다.",
                  "확인 후 다시 연락드리겠습니다.",
                  "자료는 공유 폴더에 올려 두었습니다.",
                  "내일 오전 진료는 아홉 시에 시작합니다.")

    def __init__(self, app, first_run=False):
        super().__init__(app.root)
        self.app = app
        self._test = None
        self.first_run = first_run
        self.title("말로 쓰는 키보드 PC 설정" + (" · 처음 설정" if first_run else ""))
        self.resizable(False, False)
        self.attributes("-topmost", True)
        if first_run:
            self._first_run_banner()
            self.protocol("WM_DELETE_WINDOW", self._first_run_later)
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=(8, 0))
        ttk.Label(top, text="🔍 설정 찾기").pack(side="left")
        self.find_var = tk.StringVar()
        find = ttk.Entry(top, textvariable=self.find_var, width=30)
        find.pack(side="left", padx=(6, 0))
        ttk.Label(top, text="예: 핀, 엔터, 마이크, 비밀번호, 색", foreground="#5C6573").pack(side="left", padx=(8, 0))
        self.find_var.trace_add("write", lambda *a: self._find())
        find.bind("<Down>", lambda e: self._find_list.focus_set() if getattr(self, "_find_list", None) else None)
        find.bind("<Return>", lambda e: self._find_go(0))
        self._find_entry = find
        book = ttk.Notebook(self)
        book.pack(fill="both", expand=True, padx=10, pady=(6, 10))
        self.book = book
        self._tab_general(book)
        self._tab_extra(book)
        self._tab_keys(book)
        self._tab_sound(book)
        self._tab_apps(book)
        self._tab_bar(book)
        self._tab_safety(book)
        self._tab_list(book, "문구", "phrases", ("버튼 이름", "입력될 문구"), multiline=True,
                       hint="막대의 '문구'를 누르면 버튼으로 나옵니다. 버튼을 누르면 커서 자리에 바로 입력됩니다.")
        self._tab_list(book, "서식", "templates", ("서식 이름", "서식 내용"), multiline=True,
                       hint="줄 끝이 ':'인 줄이 칸이 됩니다 (예: 주호소:). '서식 SOAP'처럼 말하거나 막대의 '문구'에서 열고, 칸마다 말한 뒤 '넣기'.")
        self._tab_list(book, "교정 사전", "dict", ("잘못 인식되는 말", "바꿀 말"), multiline=False,
                       hint="자주 틀리게 인식되는 말을 올바른 말로 자동으로 바꿉니다. 세 글자 이상이면 띄어쓰기가 달라도 찾아 바꿉니다.")
        self._tab_medical(book)
        self._tab_ai(book)
        self._tab_move(book)
        self._tab_about(book)
        self.update_idletasks()
        x = (self.winfo_screenwidth() - self.winfo_reqwidth()) // 2
        y = (self.winfo_screenheight() - self.winfo_reqheight()) // 3
        self.geometry("+%d+%d" % (max(0, x), max(0, y)))

    # ── 일반 ──
    def _tab_general(self, book):
        cfg = self.app.cfg
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" 일반 ")
        for col in (1, 2, 3):
            tab.columnconfigure(col, minsize=84)
        tab.columnconfigure(4, minsize=150)

        self.hk = {}
        rows = [("켜고 끄는 단축키", "hotkey_toggle"), ("누르고 말하기 단축키", "hotkey_hold")]
        for r, (label, key) in enumerate(rows):
            ttk.Label(tab, text=label, width=20).grid(row=r, column=0, sticky="w", pady=6)
            vars_ = {}
            for c, (mod, name) in enumerate((("ctrl", "Ctrl"), ("alt", "Alt"), ("shift", "Shift"))):
                vars_[mod] = tk.BooleanVar(value=mod in cfg[key]["mods"])
                ttk.Checkbutton(tab, text=name, variable=vars_[mod]).grid(row=r, column=c + 1, sticky="w", pady=6)
            combo = ttk.Combobox(tab, values=winio.KEY_NAMES, state="readonly", width=14)
            combo.set(cfg[key]["key"])
            combo.grid(row=r, column=4, sticky="w", pady=6)
            self.hk[key] = (vars_, combo)

        self.v_engine = tk.StringVar(value=cfg["engine"])
        ttk.Label(tab, text="인식 방식", width=20).grid(row=2, column=0, sticky="w", pady=6)
        self.engine_combo = ttk.Combobox(tab, values=[t for _v, t in self.ENGINE_CHOICES], state="readonly")
        self.engine_combo.set(dict(self.ENGINE_CHOICES).get(cfg["engine"], self.ENGINE_CHOICES[0][1]))
        self.engine_combo.grid(row=2, column=1, columnspan=3, sticky="we", pady=6, padx=(0, 8))
        ttk.Button(tab, text="인식률 점검", command=self.app.open_acccheck).grid(row=2, column=4, sticky="we", pady=6)
        self.engine_combo.bind("<<ComboboxSelected>>", lambda e: self.v_engine.set(
            {t: v for v, t in self.ENGINE_CHOICES}.get(self.engine_combo.get(), "auto")))
        self.v_input = tk.StringVar(value=cfg["input_mode"])
        self._radio_row(tab, 3, "글자 넣는 방식", self.v_input,
                        (("type", "직접 입력 (기본)"), ("paste", "붙여넣기")))
        self.v_newline = tk.StringVar(value=cfg["newline"])
        self._radio_row(tab, 4, "줄바꿈 키", self.v_newline,
                        (("enter", "Enter (기본)"), ("shift_enter", "Shift+Enter")))

        ttk.Label(tab, text="말로 문장부호", width=20).grid(row=5, column=0, sticky="w", pady=6)
        self.v_punct = tk.BooleanVar(value=bool(cfg["punct"]))
        ttk.Checkbutton(tab, text="'마침표', '쉼표', '물음표', '느낌표', '줄바꿈', '문단바꿈'을 기호로 바꾸기",
                        variable=self.v_punct).grid(row=5, column=1, columnspan=4, sticky="w", pady=6)

        ttk.Label(tab, text="마이크", width=20).grid(row=6, column=0, sticky="w", pady=6)
        self.mic = ttk.Combobox(tab, values=[self.DEFAULT_MIC] + mic_names(), state="readonly")
        self.mic.set(cfg.get("mic") or self.DEFAULT_MIC)
        self.mic.grid(row=6, column=1, columnspan=3, sticky="we", pady=6, padx=(0, 8))
        self.test_button = ttk.Button(tab, text="테스트", command=self._mic_test)
        self.test_button.grid(row=6, column=4, sticky="we", pady=6)

        ttk.Label(tab, text="마이크 테스트", width=20).grid(row=7, column=0, sticky="nw", pady=6)
        self.meter = ttk.Progressbar(tab, maximum=100, value=0)
        self.meter.grid(row=7, column=1, columnspan=4, sticky="we", pady=(10, 2))
        self.test_text = ttk.Label(tab, text=self.TEST_IDLE, justify="left", wraplength=545)
        self.test_text.grid(row=8, column=1, columnspan=4, sticky="w", pady=(0, 6))

        hint = ("· 단축키는 이 프로그램이 켜져 있는 동안 다른 프로그램보다 먼저 받습니다.\n"
                "· 글자가 들어가지 않는 프로그램에서는 글자 넣는 방식을 '붙여넣기'로 바꿔 보세요.\n"
                "· 메신저처럼 Enter가 '보내기'인 곳에서는 줄바꿈 키를 'Shift+Enter'로 바꿔 쓰세요.\n"
                "· 인식 방식 '자동': 말이 끝나면 빠른 인식으로 바로 넣고, 뒤에서 정확한 모델이 다시 들어 틀린 곳만 그 자리에서 고칩니다.\n"
                "  어느 방식이 내 목소리에 맞는지 모르겠으면 '인식률 점검'(문장 6개, 약 1분)을 해 보세요.\n"
                "  (넣은 뒤 키보드·마우스를 쓰면 그 글은 더 고치지 않습니다) 이 PC: %s\n"
                "· 마이크를 바꾼 뒤에는 '저장'을 눌러야 적용됩니다.")
        ram = engine.total_ram_gb()
        auto = {"light": "가벼움", "accurate": "정확"}.get(engine.refine_kind(), "정확")
        pc = ("메모리 %.0fGB → 고칠 때 '%s' 모델" % (ram, auto)) if ram else ("고칠 때 '%s' 모델" % auto)
        ttk.Label(tab, text="사용자", width=20).grid(row=9, column=0, sticky="w", pady=6)
        pr = store.profiles()
        ttk.Label(tab, text="%s  (이 PC 사용자 %d명 · 사람마다 목소리·사전·설정 따로)" % (pr["current"], len(pr["names"]))).grid(
            row=9, column=1, columnspan=3, sticky="w", pady=6)
        ttk.Button(tab, text="사용자 바꾸기", command=self.app.open_users).grid(row=9, column=4, sticky="we", pady=6)
        ttk.Label(tab, text=hint % pc, foreground="#5C6573", justify="left").grid(
            row=10, column=0, columnspan=5, sticky="w", pady=(10, 10))

        buttons = ttk.Frame(tab)
        buttons.grid(row=11, column=0, columnspan=5, sticky="e")
        ttk.Button(buttons, text="저장", width=10, command=self._save).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="닫기", width=10, command=self.destroy).grid(row=0, column=1, padx=4)

    def _radio_row(self, tab, row, label, var, options):
        ttk.Label(tab, text=label, width=20).grid(row=row, column=0, sticky="w", pady=6)
        # 첫 선택지는 열 1~2, 둘째는 열 3, 셋째는 열 4: 단축키 줄의 칸과 세로로 맞는다.
        places = {2: ((1, 2), (3, 2)), 3: ((1, 2), (3, 1), (4, 1))}.get(len(options), [(c, 1) for c in range(1, len(options) + 1)])
        for (value, text), (col, span) in zip(options, places):
            ttk.Radiobutton(tab, text=text, value=value, variable=var).grid(
                row=row, column=col, columnspan=span, sticky="w", pady=6)

    # ── 처음 실행 안내 ──
    # ── 설정 찾기: 모든 탭의 글자에서 찾아 그 탭으로 데려간다 ──
    def _find_index(self):
        if getattr(self, "_findx", None) is None:
            items = []

            def walk(w, tab):
                for c in w.winfo_children():
                    try:
                        t = c.cget("text")
                    except tk.TclError:
                        t = ""
                    if isinstance(t, str) and t.strip() and c.winfo_class() in (
                            "TLabel", "Label", "TCheckbutton", "TRadiobutton", "TButton", "TLabelframe"):
                        items.append((tab, c, re.sub(r"\s+", " ", t.strip())))
                    walk(c, tab)
            for i, tab_id in enumerate(self.book.tabs()):
                walk(self.nametowidget(tab_id), i)
            self._findx = items
        return self._findx

    def _find(self):
        q = re.sub(r"\s", "", self.find_var.get()).lower()
        lst = getattr(self, "_find_list", None)
        if not q:
            if lst is not None:
                lst.destroy()
                self._find_list = None
            return
        hits = []
        for tab, w, t in self._find_index():
            if q in re.sub(r"\s", "", t).lower():
                name = self.book.tab(tab, "text").strip()
                hits.append((tab, w, "%s › %s" % (name, t if len(t) <= 60 else t[:59] + "…")))
        self._find_hits = hits[:12]
        if lst is None:
            lst = self._find_list = tk.Listbox(self, height=8, width=80, font=FONT, activestyle="dotbox")
            lst.bind("<Return>", lambda e: self._find_go(lst.curselection()[0] if lst.curselection() else 0))
            lst.bind("<Double-1>", lambda e: self._find_go(lst.curselection()[0] if lst.curselection() else 0))
            lst.bind("<Escape>", lambda e: self.find_var.set(""))
        lst.delete(0, "end")
        for _t, _w, label in self._find_hits:
            lst.insert("end", label)
        if not self._find_hits:
            lst.insert("end", "찾는 설정이 없습니다")
        e = self._find_entry
        lst.place(x=e.winfo_x() + 10, y=e.winfo_y() + e.winfo_height() + 10)
        lst.lift()

    def _find_go(self, i):
        hits = getattr(self, "_find_hits", [])
        if not hits or i >= len(hits):
            return
        tab, w, _label = hits[i]
        self.find_var.set("")
        self.book.select(tab)
        self.update_idletasks()
        try:
            w.focus_set()
        except tk.TclError:
            pass
        mark = tk.Label(self, text="▶", bg="#FDE047", fg="#000000", font=FONT_BOLD)
        x = w.winfo_rootx() - self.winfo_rootx() - 24       # 항목 바로 왼쪽에 (가리지 않게)
        y = w.winfo_rooty() - self.winfo_rooty() + max(0, (w.winfo_height() - 22) // 2)
        mark.place(x=max(2, x), y=y)
        self.after(2500, mark.destroy)

    def _first_run_banner(self):
        banner = tk.Frame(self, bg="#E8EFFD", padx=14, pady=10)
        banner.pack(fill="x", padx=10, pady=(10, 0))
        banner.columnconfigure(0, weight=1)
        tk.Label(banner, text="처음 설정 · 마이크부터 맞춥니다", bg="#E8EFFD", fg="#1E3A8A",
                 font=FONT_BOLD, anchor="w").grid(row=0, column=0, sticky="w")
        tk.Label(banner, text="① 마이크 고르기  →  ② '테스트' 누르고 6초 그대로, 15초 문장 읽기  →  ③ 글이 나오면 '저장'\n"
                              "④ '옮기기' 탭의 직종별 시작 세트(내과·외과·치과의사·간호사)로 서식·문구를 한 번에 넣을 수 있습니다",
                 bg="#E8EFFD", fg="#28467E", font=FONT, anchor="w", justify="left").grid(row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Button(banner, text="나중에 하기", width=12, command=self._first_run_later).grid(row=0, column=1, rowspan=2, sticky="e")

    def _first_run_finish(self):
        self.app.cfg["first_run_done"] = True
        store.save(self.app.cfg)

    def _first_run_later(self):
        if self.first_run:
            self._first_run_finish()
            self.first_run = False
            messagebox.showinfo("처음 설정", "마이크 설정은 나중에 막대의 '설정' › 일반에서 할 수 있습니다.\n"
                                "고르지 않으면 윈도우의 기본 마이크를 씁니다.", parent=self)
        self.destroy()

    def _save(self):
        new = {}
        for key, (vars_, combo) in self.hk.items():
            new[key] = {"mods": [m for m in ("ctrl", "alt", "shift") if vars_[m].get()], "key": combo.get()}
        if new["hotkey_toggle"] == new["hotkey_hold"]:
            messagebox.showwarning("설정", "두 단축키를 서로 다르게 정해 주세요.", parent=self)
            return
        new["engine"] = self.v_engine.get()
        new["input_mode"] = self.v_input.get()
        new["newline"] = self.v_newline.get()
        new["punct"] = bool(self.v_punct.get())
        mic = self.mic.get()
        new["mic"] = "" if mic == self.DEFAULT_MIC else mic
        if getattr(self, "_calib", None) is not None:
            new["gate_db"] = self._calib          # 마이크 테스트로 맞춘 주변 소리 거르기 기준
        self.app.apply_settings(new)
        if self.first_run:
            self.first_run = False
            self._first_run_finish()
            messagebox.showinfo("처음 설정", (
                "준비가 끝났습니다.\n\n"
                "글을 넣을 곳(메모장, 한글, 전자의무기록 등)을 누르고 %s 를 누른 뒤 말해 보세요.\n"
                "말을 잠시 멈출 때마다 글자가 들어가고, 다시 누르면 멈춥니다.\n\n"
                "말 명령은 설정 › 편의 기능 › '말 명령 모두 보기'에서 볼 수 있습니다."
            ) % winio.hotkey_label(self.app.cfg["hotkey_toggle"]), parent=self)
            self.destroy()
            return
        messagebox.showinfo("설정", "저장했습니다.", parent=self)

    # ── 마이크 테스트 ──
    def _mic_test(self):
        """주변 소리를 6초 재고, 15초 동안 문장을 읽게 해 주변 목소리를 거를 기준을 맞추고 내 목소리를 등록한다."""
        if self._test is not None:
            return
        app = self.app
        if app.dictation.is_listening():
            app.stop()
        name = self.mic.get()
        audio = queue.Queue()
        try:
            stream, src = engine.open_mic("" if name == self.DEFAULT_MIC else name, audio)
        except Exception:  # noqa: BLE001
            self.meter.configure(value=0)
            self.test_text.configure(text="이 마이크를 열 수 없습니다.\n다른 마이크를 고르거나, 마이크가 꽂혀 있는지 확인해 주세요.")
            return
        self._test = {"stream": stream, "src": src, "audio": audio, "chunks": [], "quiet": [], "peak": 0.0,
                      "start": time.time(), "result": None, "phase": "quiet"}
        self.test_button.configure(state="disabled")
        self._test_tick()

    def _test_tick(self):
        test = self._test
        if test is None:
            return
        level = 0.0
        quiet = test["phase"] == "quiet"
        try:
            while True:
                chunk = test["audio"].get_nowait()
                test["quiet" if quiet else "chunks"].append(chunk)
                if len(chunk):
                    level = max(level, float(abs(chunk).max()))
        except queue.Empty:
            pass
        if not quiet:
            test["peak"] = max(test["peak"], level)
        # 소리 크기를 0~100으로: -50dB 이하는 0, 0dB는 100.
        self.meter.configure(value=max(0.0, min(100.0, (20 * math.log10(level + 1e-6) + 50) * 2)))
        if quiet:
            left = self.QUIET_SECONDS - (time.time() - test["start"])
            if left > 0:
                self.test_text.configure(text="① 주변 소리 재는 중… 말하지 말고 %d초만 그대로 계세요.\n"
                                              "(옆 사람 대화·전화 소리도 평소처럼 그대로 두세요. 그 소리를 거르도록 맞춥니다)" % math.ceil(left))
                self.after(50, self._test_tick)
                return
            test["phase"], test["start"] = "voice", time.time()
            self.after(50, self._test_tick)
            return
        left = self.TEST_SECONDS - (time.time() - test["start"])
        if left > 0:
            line = self.TEST_LINES[min(len(self.TEST_LINES) - 1, int((self.TEST_SECONDS - left) / 3))]
            self.test_text.configure(text="② 평소 크기로 읽어 주세요 (%d초 남음):  「%s」\n막대가 움직이면 이 마이크로 소리가 들어오는 것입니다."
                                          % (math.ceil(left), line))
            self.after(50, self._test_tick)
            return
        self._close_test_stream()
        self.meter.configure(value=0)
        if test["peak"] < 0.02:
            self._test_done("소리가 거의 들리지 않습니다.\n다른 마이크를 골라 다시 테스트해 보세요.")
            return
        import numpy as np
        quiet_s = engine.resample(np.concatenate(test["quiet"]), test["src"]) if test["quiet"] else np.zeros(0, np.float32)
        voice_s = engine.resample(np.concatenate(test["chunks"]), test["src"]) if test["chunks"] else np.zeros(0, np.float32)
        gate, noise, talk = engine.calibrate(quiet_s, voice_s)
        self._calib = gate
        test["level"] = "주변 소리 %.0fdB · 목소리 %.0fdB → %.0fdB보다 작은 소리는 거릅니다." % (noise, talk, gate)
        if talk - noise < 10:
            test["level"] += "\n주변 소리가 커서 목소리와 잘 구분되지 않습니다. 마이크를 입 가까이 대 보세요."
        rec = self.app.dictation.rec
        if rec is None or not test["chunks"]:
            self._test_done("소리가 들립니다. 이 마이크를 쓰려면 '저장'을 누르세요.\n" + test["level"])
            return
        self.test_text.configure(text="소리가 들립니다.\n글자로 바꾸는 중…")

        def work():
            try:
                # 읽은 소리로 내 목소리도 등록한다 (다른 사람 목소리 거르기·대화 모드 화자 구분)
                try:
                    segs0 = engine.split_speech(engine.new_vad(), voice_s)
                    speech = np.concatenate(segs0) if segs0 else np.zeros(0, np.float32)
                    if len(speech) >= engine.RATE * 4 and self.app.dictation.speakers.available():
                        vec = self.app.dictation.speakers.embed(speech)
                        if vec is not None:
                            test["voice_vec"] = vec
                except Exception:  # noqa: BLE001
                    pass
                samples = engine.NoiseGate(gate).process(voice_s)    # 실제 쓸 때처럼 주변 소리를 거른 뒤 인식
                opts = self.app.dictation.opts
                parts = [engine.recognize(rec, engine.prepare(seg, opts.get("agc", True), opts.get("denoise", False)))
                         for seg in engine.split_speech(engine.new_vad(), samples)]
                test["result"] = " ".join(p for p in parts if p and not textproc.is_noise(p)) or ""
            except Exception:  # noqa: BLE001
                test["result"] = ""

        threading.Thread(target=work, daemon=True).start()
        self.after(100, self._test_wait)

    def _test_wait(self):
        test = self._test
        if test is None:
            return
        if test["result"] is None:
            self.after(100, self._test_wait)
            return
        if test.get("voice_vec") is not None:
            store.save_voice(test["voice_vec"])
            test["level"] += "\n내 목소리도 등록했습니다 (설정 › 안전에서 '다른 사람 목소리 넣지 않기'를 켜면 거릅니다)."
            try:
                self._voice_status()
            except Exception:  # noqa: BLE001
                pass
        if test["result"]:
            shown = test["result"] if len(test["result"]) <= 60 else test["result"][:59] + "…"
            self._test_done("이 마이크를 쓰려면 '저장'을 누르세요. 인식된 글: %s\n%s" % (shown, test["level"]))
        else:
            self._test_done("소리는 들리지만 말을 알아듣지 못했습니다. 마이크에 조금 더 가까이 대고 다시 테스트해 보세요.\n"
                            + test["level"])

    # ── 내 목소리 등록 (화자 구분) ──
    ENROLL_SECONDS = 10

    def _voice_status(self, text=None):
        if text is None:
            text = "등록됨 (이 PC에만 저장)" if store.load_voice() else "등록 안 됨"
        self.voice_label.config(text=text)

    def _clear_voice(self):
        if store.load_voice() and messagebox.askyesno("내 목소리", "등록한 목소리 특징을 지울까요?", parent=self):
            store.clear_voice()
            self._voice_status()

    def _enroll(self):
        if self._enrolling is not None:
            return
        sp = self.app.dictation.speakers
        if not sp.available():
            messagebox.showwarning("내 목소리", "화자 구분 모델이 없습니다. 최신 버전을 내려받아 주세요.", parent=self)
            return
        if self.app.dictation.is_listening():
            self.app.stop()
        audio = queue.Queue()
        try:
            stream, src = engine.open_mic(self.app.cfg.get("mic") or "", audio)
        except Exception:  # noqa: BLE001
            self._voice_status("마이크를 열 수 없습니다 (설정 › 일반에서 마이크 확인)")
            return
        self._enrolling = {"stream": stream, "src": src, "audio": audio, "chunks": [], "start": time.time(), "vec": "wait"}
        self.voice_btn.configure(state="disabled")
        self._enroll_tick()

    def _enroll_tick(self):
        job = self._enrolling
        try:
            while True:
                job["chunks"].append(job["audio"].get_nowait())
        except queue.Empty:
            pass
        left = self.ENROLL_SECONDS - (time.time() - job["start"])
        if left > 0:
            self._voice_status("평소처럼 아무 말이나 해 주세요… %d초" % math.ceil(left))
            self.after(100, self._enroll_tick)
            return
        try:
            job["stream"].stop()
            job["stream"].close()
        except Exception:  # noqa: BLE001
            pass
        self._voice_status("목소리 특징을 뽑는 중…")

        def work():
            try:
                import numpy as np
                samples = engine.resample(np.concatenate(job["chunks"]), job["src"])
                segs = engine.split_speech(engine.new_vad(), samples)
                speech = np.concatenate(segs) if segs else np.zeros(0, dtype=np.float32)
                job["vec"] = self.app.dictation.speakers.embed(speech) if len(speech) >= engine.RATE * 3 else None
            except Exception:  # noqa: BLE001
                job["vec"] = None
        threading.Thread(target=work, daemon=True).start()
        self.after(100, self._enroll_wait)

    def _enroll_wait(self):
        job = self._enrolling
        if isinstance(job["vec"], str):
            self.after(100, self._enroll_wait)
            return
        self._enrolling = None
        self.voice_btn.configure(state="normal")
        if job["vec"] is None:
            self._voice_status("말소리가 너무 짧습니다. 다시 등록해 주세요.")
            return
        store.save_voice(job["vec"])
        self._voice_status("등록했습니다 (이 PC에만 저장)")

    def _close_test_stream(self):
        test = self._test
        if test and test.get("stream") is not None:
            try:
                test["stream"].stop()
                test["stream"].close()
            except Exception:  # noqa: BLE001
                pass
            test["stream"] = None

    def _test_done(self, message):
        self._test = None
        self.test_text.configure(text=message)
        self.test_button.configure(state="normal")

    def destroy(self):
        self._close_test_stream()
        self._test = None
        super().destroy()

    # ── 문구 / 교정 사전 ──
    def _tab_list(self, book, title, key, headings, multiline, hint):
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" %s " % title)
        ttk.Label(tab, text=hint, foreground="#5C6573", wraplength=560, justify="left").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        tree = ttk.Treeview(tab, columns=("a", "b"), show="headings", height=11, selectmode="browse")
        tree.heading("a", text=headings[0])
        tree.heading("b", text=headings[1])
        tree.column("a", width=170, anchor="w")
        tree.column("b", width=330, anchor="w")
        tree.grid(row=1, column=0, sticky="nsew")
        side = ttk.Frame(tab)
        side.grid(row=1, column=1, sticky="n", padx=(10, 0))

        items = self.app.cfg[key]

        def refresh(select=None):
            tree.delete(*tree.get_children())
            for i, (a, b) in enumerate(items):
                tree.insert("", "end", iid=str(i), values=(a, b.replace("\n", " ↵ ")))
            if select is not None and 0 <= select < len(items):
                tree.selection_set(str(select))
            store.save(self.app.cfg)
            if key == "dict":
                self.app.refresh_hotwords_later()

        def current():
            sel = tree.selection()
            return int(sel[0]) if sel else None

        def add():
            self._edit_dialog(headings, multiline, None, lambda pair: (items.append(pair), refresh(len(items) - 1)))

        def edit():
            i = current()
            if i is not None:
                self._edit_dialog(headings, multiline, items[i],
                                  lambda pair: (items.__setitem__(i, pair), refresh(i)))

        def delete():
            i = current()
            if i is not None:
                del items[i]
                refresh(min(i, len(items) - 1))

        def move(step):
            i = current()
            if i is None or not 0 <= i + step < len(items):
                return
            items[i], items[i + step] = items[i + step], items[i]
            refresh(i + step)

        for r, (text, command) in enumerate((("추가", add), ("수정", edit), ("삭제", delete),
                                             ("위로", lambda: move(-1)), ("아래로", lambda: move(1)))):
            ttk.Button(side, text=text, width=10, command=command).grid(row=r, column=0, pady=3)
        tree.bind("<Double-1>", lambda e: edit())
        if key == "dict":
            def share():
                i = current()
                pairs = [items[i]] if i is not None else list(items)
                if not pairs:
                    return
                if i is None and not messagebox.askyesno("팀 공용 사전", "내 교정 사전 %d개를 모두 팀 공용 사전에 올릴까요?" % len(pairs),
                                                         parent=self):
                    return
                res = self.app.add_shared_dict(pairs)
                if isinstance(res, int):
                    messagebox.showinfo("팀 공용 사전", "%d개를 올렸습니다 (이미 있던 것은 건너뜀).\n같은 공용 파일을 쓰는 PC에 곧 적용됩니다." % res,
                                        parent=self)
                    team.config(text="팀 공용 사전: %d개" % len(self.app.shared().get("dict", [])))
                else:
                    messagebox.showwarning("팀 공용 사전", res, parent=self)
            ttk.Button(side, text="팀에 올리기", width=10, command=share).grid(row=6, column=0, pady=(14, 3))
            team = ttk.Label(side, text="팀 공용 사전: %d개" % len(self.app.shared().get("dict", [])), foreground="#5C6573")
            team.grid(row=7, column=0, pady=3)
            self.v_hot = tk.BooleanVar(value=bool(self.app.cfg.get("hotwords", True)))

            def hot():
                self.app.cfg["hotwords"] = bool(self.v_hot.get())
                store.save(self.app.cfg)
                self.app.refresh_hotwords_later()
            ttk.Checkbutton(tab, text="내 단어 살리기: 바꿀 말·의학용어·약 이름과 비슷하게 잘못 적힌 말을 바로잡기",
                            variable=self.v_hot, command=hot).grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
            self.v_field = tk.BooleanVar(value=bool(self.app.cfg.get("field_words", True)))
            self.v_showfix = tk.BooleanVar(value=bool(self.app.cfg.get("show_fixes", True)))

            def opt():
                self.app.cfg["field_words"] = bool(self.v_field.get())
                self.app.cfg["show_fixes"] = bool(self.v_showfix.get())
                store.save(self.app.cfg)
            ttk.Checkbutton(tab, text="지금 쓰는 칸에 이미 적힌 낱말(세 글자 이상)도 우대하기",
                            variable=self.v_field, command=opt).grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
            ttk.Checkbutton(tab, text="고친 낱말을 막대에 잠깐 보이기 (내 단어로 고침 · 뒤에서 고침)",
                            variable=self.v_showfix, command=opt).grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
            ttk.Label(tab, text="· 차이가 조금 큰 말은 가벼운 엔진이 내 단어를 우대해 한 번 더 들어 본 뒤 맞을 때만 고칩니다 (약 0.5초, 뒤에서).\n"
                                "· 흔한 낱말(예: 하는, 있지)은 바로 고치지 않습니다.",
                      foreground="#5C6573", justify="left").grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))
        refresh()

    def _edit_dialog(self, headings, multiline, pair, on_save):
        win = tk.Toplevel(self)
        win.title("수정" if pair else "추가")
        win.resizable(False, False)
        win.attributes("-topmost", True)
        win.transient(self)
        body = ttk.Frame(win, padding=16)
        body.pack()
        ttk.Label(body, text=headings[0], width=16).grid(row=0, column=0, sticky="nw", pady=6)
        first = ttk.Entry(body, width=46)
        first.grid(row=0, column=1, sticky="w", pady=6)
        ttk.Label(body, text=headings[1], width=16).grid(row=1, column=0, sticky="nw", pady=6)
        if multiline:
            second = tk.Text(body, width=46, height=5, font=FONT, relief="solid", borderwidth=1)
        else:
            second = ttk.Entry(body, width=46)
        second.grid(row=1, column=1, sticky="w", pady=6)
        if pair:
            first.insert(0, pair[0])
            second.insert("1.0" if multiline else 0, pair[1])

        def save():
            a = first.get().strip()
            b = second.get("1.0", "end-1c") if multiline else second.get().strip()
            if (multiline and not b.strip()) or (not multiline and not a):
                messagebox.showwarning("입력", "'%s'을(를) 적어 주세요." % headings[1 if multiline else 0], parent=win)
                return
            win.destroy()
            on_save([a, b])

        buttons = ttk.Frame(body)
        buttons.grid(row=2, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="저장", width=10, command=save).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="취소", width=10, command=win.destroy).grid(row=0, column=1, padx=4)
        first.focus_set()

    # ── 편의 기능 ──
    def _tab_extra(self, book):
        cfg = self.app.cfg
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" 편의 기능 ")
        for col in (1, 2, 3):
            tab.columnconfigure(col, minsize=84)
        tab.columnconfigure(4, minsize=150)

        self.v_confirm = tk.BooleanVar(value=bool(cfg.get("confirm")))
        self.v_grammar = tk.BooleanVar(value=bool(cfg.get("grammar", True)))
        self.v_cmd = tk.BooleanVar(value=bool(cfg.get("voice_cmd", True)))
        self.v_auto = tk.BooleanVar(value=winio.get_autostart())
        self.v_hide = tk.BooleanVar(value=bool(cfg.get("hide_bar")))
        self.v_update = tk.BooleanVar(value=bool(cfg.get("update_check", True)))
        self.v_upd_ask = tk.BooleanVar(value=bool(cfg.get("update_ask", True)))
        self.v_learn = tk.BooleanVar(value=bool(cfg.get("learn", True)))
        self.v_num = tk.BooleanVar(value=bool(cfg.get("numfmt", True)))
        self.v_log = tk.BooleanVar(value=bool(cfg.get("log_today")))
        rows = [
            ("넣기 전 확인", self.v_confirm, "말한 글을 바로 넣지 않고 확인 창에서 보고 고친 뒤 넣기"),
            ("고친 말 배우기", self.v_learn, "확인 창·서식 창에서 같은 말을 두 번 고치면 교정 사전에 더하기"),
            ("맞춤법 다듬기", self.v_grammar, "됬→됐, 할께→할게, 학생와→학생과, 할수있다→할 수 있다처럼 고쳐서 넣기"),
            ("날짜·숫자 정리", self.v_num, "이천이십육 년 십이월 오일, 20261205 → 날짜 / 삼만 오천 원 → 35,000원 / 전화번호"),
            ("말로 명령", self.v_cmd, "'방금 거 지워', '○○를 △△로 바꿔', '문구 ○○', '서식 ○○', '다음 칸', '저장' 알아듣기"),
            ("오늘 넣은 글", self.v_log, "막대의 '기록'에 오늘 말로 넣은 글을 모으기 (끄면 지워지고 파일로 남기지 않음)"),
            ("자동 실행", self.v_auto, "윈도우를 켤 때 이 프로그램을 자동으로 실행"),
            ("막대 숨기기", self.v_hide, "화면의 막대를 숨기고 알림 영역(시계 옆) 아이콘으로만 쓰기"),
            ("새 버전 알림", self.v_update, "새 버전이 나오면 알려 주기 (인터넷이 막힌 PC에서는 조용히 넘어갑니다)"),
            ("새 버전 바로 설치", self.v_upd_ask, "새 버전이 나오면 '지금 설치할까요?'를 물어 '예' 한 번으로 받아 설치하기"),
        ]
        for r, (label, var, text) in enumerate(rows):
            ttk.Label(tab, text=label, width=20).grid(row=r, column=0, sticky="w", pady=6)
            ttk.Checkbutton(tab, text=text, variable=var).grid(row=r, column=1, columnspan=4, sticky="w", pady=6)

        r = len(rows)
        ttk.Label(tab, text="날짜 꼴", width=20).grid(row=r, column=0, sticky="w", pady=6)
        self.date_combo = ttk.Combobox(tab, values=[t for _v, t in numfmt.FORMATS], state="readonly", width=20)
        self.date_combo.set(dict(numfmt.FORMATS).get(cfg.get("date_fmt", "dot"), "2026. 12. 5."))
        self.date_combo.grid(row=r, column=1, columnspan=3, sticky="w", pady=6)
        r += 1
        ttk.Label(tab, text="내 이름", width=20).grid(row=r, column=0, sticky="w", pady=6)
        self.name_entry = ttk.Entry(tab, width=22)
        self.name_entry.insert(0, cfg.get("my_name", ""))
        self.name_entry.grid(row=r, column=1, columnspan=3, sticky="w", pady=6)
        ttk.Label(tab, text="문구·서식의 {내 이름}에 들어갑니다", foreground="#5C6573").grid(row=r, column=4, sticky="w", pady=6)
        r += 1
        ttk.Label(tab, text="부서 · 전화", width=20).grid(row=r, column=0, sticky="w", pady=6)
        dp = ttk.Frame(tab)
        dp.grid(row=r, column=1, columnspan=3, sticky="w", pady=6)
        self.dept_entry = ttk.Entry(dp, width=12)
        self.dept_entry.insert(0, cfg.get("my_dept", ""))
        self.dept_entry.grid(row=0, column=0)
        self.phone_entry = ttk.Entry(dp, width=9)
        self.phone_entry.insert(0, cfg.get("my_phone", ""))
        self.phone_entry.grid(row=0, column=1, padx=(4, 0))
        ttk.Label(tab, text="{부서} {내 전화}에 들어갑니다", foreground="#5C6573").grid(row=r, column=4, sticky="w", pady=6)

        hint = ("· 문구·서식에 {오늘} {어제} {내일} {지금} {요일} {내 이름} {부서} {내 전화} {복사한 글}을 넣어 두면 넣을 때 바뀝니다.\n"
                "· 말로 고치기는 이번에 말로 넣은 글 안에서만 됩니다. 단축키는 '단축키' 탭에서 바꿉니다.")
        ttk.Label(tab, text=hint, foreground="#5C6573", justify="left").grid(
            row=r + 1, column=0, columnspan=5, sticky="w", pady=(10, 10))
        ttk.Button(tab, text="말 명령 모두 보기", width=18, command=self._show_commands).grid(row=r + 2, column=0, columnspan=2, sticky="w")
        buttons = ttk.Frame(tab)
        buttons.grid(row=r + 2, column=2, columnspan=3, sticky="e")
        ttk.Button(buttons, text="저장", width=10, command=self._save_extra).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="닫기", width=10, command=self.destroy).grid(row=0, column=1, padx=4)

    def _show_commands(self):
        messagebox.showinfo("말 명령", (
            "[고치기]\n방금 거 지워 · 한 단어 지워 · ○○를 △△로 바꿔\n\n"
            "[넣기]\n문구 ○○ (문구 단추 이름) · 서식 ○○ (서식 이름) · 넣기 (확인 창·서식 창의 글 넣기)\n\n"
            "[상병 코드]\n상병 위장염 → 상병마스터에서 찾아 'K52.9 상세불명의 …' 꼴로 넣습니다 (여럿이면 고르기)\n\n"
            "[의학용어 찾기]\n용어 찾기 ○○ (KMLE 검색 결과를 브라우저로 엽니다)\n\n"
            "[작성 모드 · 대화 모드]\n막대의 '작성 모드' 단추를 누르거나 '대화 모드' · '작성 모드'라고 말해 바꿉니다 (기본: 작성 모드).\n"
            "대화 모드: (환자와 대화) → 요약 넣기 · 대화 넣기 · SOAP로 · 요약 닫기\n"
            "묻는 말은 적지 않고 답한 활력징후만 한 줄로 넣습니다 (예: BP 120/80 mmHg, BT 36.5℃).\n\n"
            "[키 누르기]\n" + App.KEY_HELP + "\n\n"
            "[칸 채우기]\n칸 채우기 혈압 120에 80 맥박 80 체온 36.5 → 프로그램별 '칸 순서'대로 Tab으로 넘기며 넣습니다.\n\n"
            "[화면 다루기]\n문구 보여 줘 · 설정 열어 · 기록 보여 줘 · 막대 숨겨 · 막대 보여 줘 · SOAP 열어 · 상병 찾기 열어 · 말하기 멈춰\n\n"
            "[자동 채움]\n문구·서식 속 {오늘} {지금} {요일} {내 이름}은 넣을 때 바뀝니다.\n\n"
            "[문장부호]\n마침표 · 쉼표 · 물음표 · 느낌표 · 줄바꿈 · 문단바꿈\n\n"
            "말 명령은 그 말만 따로 말해야 알아듣습니다 (문장 가운데의 '저장'은 글로 들어갑니다)."), parent=self)

    def _save_extra(self):
        note = ""
        want_auto = bool(self.v_auto.get())
        if want_auto != winio.get_autostart():
            if getattr(sys, "frozen", False):
                try:
                    winio.set_autostart(want_auto, sys.executable)
                except OSError as e:
                    note = "\n자동 실행을 바꾸지 못했습니다: %s" % e
            else:
                note = "\n자동 실행은 설치된 프로그램(exe)에서만 정할 수 있습니다."
        new = {"confirm": bool(self.v_confirm.get()), "grammar": bool(self.v_grammar.get()),
               "voice_cmd": bool(self.v_cmd.get()), "hide_bar": bool(self.v_hide.get()),
               "update_check": bool(self.v_update.get()), "update_ask": bool(self.v_upd_ask.get()), "my_name": self.name_entry.get().strip(),
               "my_dept": self.dept_entry.get().strip(), "my_phone": self.phone_entry.get().strip(),
               "learn": bool(self.v_learn.get()), "numfmt": bool(self.v_num.get()), "log_today": bool(self.v_log.get()),
               "date_fmt": {t: v for v, t in numfmt.FORMATS}.get(self.date_combo.get(), "dot")}
        if not new["log_today"]:
            self.app.log = []
        self.app.apply_settings(new)
        self.app.set_bar_visible(not new["hide_bar"])
        if new["hide_bar"] and self.app.tray is None:
            note += "\n알림 영역 아이콘을 만들 수 없어 막대는 그대로 둡니다."
        messagebox.showinfo("설정", "저장했습니다." + note, parent=self)

    # ── AI 교정 ──
    def _tab_ai(self, book):
        cfg = self.app.cfg
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" AI 교정 ")
        top = ttk.Frame(tab)                 # 위쪽 입력 칸은 따로 묶어 긴 안내 글 때문에 칸이 벌어지지 않게 한다
        top.grid(row=0, column=0, sticky="w")
        self.v_ai = tk.BooleanVar(value=bool(cfg.get("ai_fix")))
        ttk.Label(top, text="AI 교정", width=20).grid(row=0, column=0, sticky="w", pady=6)
        ttk.Checkbutton(top, variable=self.v_ai, command=self._ai_toggle,
                        text="말이 끝나면 Claude가 문맥을 보고 잘못 들린 낱말만 고치기").grid(row=0, column=1, columnspan=2, sticky="w", pady=6)
        ttk.Label(top, text="Anthropic API 키", width=20).grid(row=1, column=0, sticky="w", pady=6)
        self.ai_entry = ttk.Entry(top, width=46, show="•")
        self.ai_entry.insert(0, self.app.ai_key())
        self.ai_entry.grid(row=1, column=1, sticky="w", pady=6)
        ttk.Button(top, text="연결 시험", width=12, command=self._ai_check).grid(row=1, column=2, sticky="w", padx=(8, 0), pady=6)
        self.ai_status = ttk.Label(top, text="", foreground="#5C6573")
        self.ai_status.grid(row=2, column=1, columnspan=2, sticky="w")
        hint = ("· 기본 받아쓰기는 이 PC 안에서만 합니다. AI 교정을 켜면 받아 적은 문장(바로 앞 두 문장 포함)이\n"
                "  인터넷으로 Anthropic(Claude) 서버에 보내집니다. 주민등록번호·전화번호·긴 번호는 가린 뒤 보냅니다.\n"
                "· 환자 이름 등 다른 개인정보는 그대로 갈 수 있습니다. 병원 정보보호 담당 부서의 승인을 받은 뒤 켜세요.\n"
                "· API 키는 console.anthropic.com에서 만들고, 쓴 만큼 요금이 나갑니다. 키는 이 PC의 이 사용자만 풀 수 있게 잠가 저장합니다.\n"
                "· 인터넷이 안 되거나 4초 안에 답이 없으면 받아 적은 그대로 넣습니다. 말 명령과 대화 요약 창의 말은 보내지 않습니다.\n"
                "· '의학용어' 탭에 넣은 용어를 함께 보내 그 낱말로 고치기 쉽게 합니다.")
        ttk.Label(tab, text=hint, foreground="#5C6573", justify="left").grid(row=1, column=0, sticky="w", pady=(12, 10))
        buttons = ttk.Frame(tab)
        buttons.grid(row=2, column=0, sticky="e")
        ttk.Button(buttons, text="저장", width=10, command=self._ai_save).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="닫기", width=10, command=self.destroy).grid(row=0, column=1, padx=4)

    def _ai_toggle(self):
        if self.v_ai.get() and not messagebox.askyesno("AI 교정", (
                "AI 교정을 켜면 받아 적은 문장이 인터넷으로 Anthropic 서버에 보내집니다.\n"
                "환자 개인정보가 담길 수 있으므로 병원의 승인을 받은 경우에만 켜세요.\n\n켤까요?"), parent=self):
            self.v_ai.set(False)

    def _ai_check(self):
        key = self.ai_entry.get().strip()
        if not key:
            self.ai_status.config(text="API 키를 넣어 주세요.")
            return
        self.ai_status.config(text="확인 중…")

        def work():
            ok, msg = aifix.check(key)
            self.app.root.after(0, lambda: self.winfo_exists() and self.ai_status.config(text=msg))
        threading.Thread(target=work, daemon=True).start()

    def _ai_save(self):
        key = self.ai_entry.get().strip()
        if self.v_ai.get() and not key:
            messagebox.showwarning("AI 교정", "AI 교정을 쓰려면 API 키를 넣어 주세요.", parent=self)
            return
        self.app.cfg["ai_key"] = winio.protect(key) if key else ""
        self.app.cfg["ai_fix"] = bool(self.v_ai.get())
        store.save(self.app.cfg)
        messagebox.showinfo("AI 교정", "저장했습니다.", parent=self)

    # ── 단축키 ──
    HOTKEYS = (("hotkey_check", "맞춤법 검사", "K", "고른 글의 맞춤법을 다듬어 그 자리에 바꿔 넣기"),
               ("hotkey_lookup", "의학용어 찾기", "M", "고른 낱말을 KMLE에서 찾기"),
               ("hotkey_register", "사전 등록", "R", "잘못 적힌 글을 고르고 바꿀 말을 적어 등록"),
               ("hotkey_redo", "다시 말하기", "D", "방금 넣은 말을 지우고 바로 다시 듣기"),
               ("hotkey_capture", "글자 읽어 넣기", "O", "화면에서 끌어 고른 곳의 글자를 읽어 커서 자리에 넣기"),
               ("hotkey_recapture", "같은 자리 다시 읽기", "P", "마지막에 고른 화면 자리를 다시 읽어 바로 넣기"),
               ("hotkey_pin", "넣을 칸 고정", "L", "지금 커서가 있는 칸을 말이 들어갈 곳으로 고정 (같은 칸에서 다시 누르면 풀기)"),
               ("hotkey_autolock", "자동 고정 켜고 끄기", "J", "말하기를 켤 때의 칸에 자동으로 고정하는 기능을 켜고 끄기"),
               ("hotkey_hanen", "잘못 친 한영 바꾸기", "H", "고른 글을 한글↔영문 자판으로 바꾸기 (dkssud → 안녕)"))
    SIDE_CHOICES = (("", "쓰지 않음"), ("x1", "뒤로 단추 (엄지 아래쪽)"), ("x2", "앞으로 단추 (엄지 위쪽)"))
    SIDE_MODES = (("hold", "누르는 동안만 말하기"), ("toggle", "누를 때마다 켜고 끄기"))

    def _tab_keys(self, book):
        cfg = self.app.cfg
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" 단축키 ")
        for col in (1, 2, 3):
            tab.columnconfigure(col, minsize=84)
        tab.columnconfigure(4, minsize=150)
        self.key_vars = {}
        r = 0
        for key, label, default, desc in self.HOTKEYS:
            hk = cfg.get(key) or {"mods": ["ctrl", "alt"], "key": default}
            ttk.Label(tab, text=label, width=20).grid(row=r, column=0, sticky="w", pady=(6, 0))
            mods = {}
            for c, (mod, name) in enumerate((("ctrl", "Ctrl"), ("alt", "Alt"), ("shift", "Shift"))):
                mods[mod] = tk.BooleanVar(value=mod in hk["mods"])
                ttk.Checkbutton(tab, text=name, variable=mods[mod]).grid(row=r, column=c + 1, sticky="w", pady=(6, 0))
            combo = ttk.Combobox(tab, values=winio.KEY_NAMES, state="readonly", width=20)
            combo.set(hk["key"])
            combo.grid(row=r, column=4, sticky="w", pady=(6, 0))
            ttk.Label(tab, text=desc, foreground="#5C6573").grid(row=r + 1, column=1, columnspan=4, sticky="w", pady=(0, 6))
            self.key_vars[key] = (mods, combo)
            r += 2
        ttk.Label(tab, text="마우스 옆 단추", width=20).grid(row=r, column=0, sticky="w", pady=6)
        self.side_combo = ttk.Combobox(tab, values=[t for _v, t in self.SIDE_CHOICES], state="readonly", width=26)
        self.side_combo.set(dict(self.SIDE_CHOICES).get(cfg.get("side_button", ""), "쓰지 않음"))
        self.side_combo.grid(row=r, column=1, columnspan=3, sticky="w", pady=6)
        self.side_mode_combo = ttk.Combobox(tab, values=[t for _v, t in self.SIDE_MODES], state="readonly", width=20)
        self.side_mode_combo.set(dict(self.SIDE_MODES).get(cfg.get("side_mode", "hold"), self.SIDE_MODES[0][1]))
        self.side_mode_combo.grid(row=r, column=4, sticky="w", pady=6)
        self.v_side_block = tk.BooleanVar(value=bool(cfg.get("side_block", True)))
        ttk.Checkbutton(tab, text="옆 단추 본래 동작(브라우저 뒤로 가기 등) 막기", variable=self.v_side_block).grid(
            row=r + 1, column=1, columnspan=4, sticky="w")
        self.v_esc = tk.BooleanVar(value=bool(cfg.get("esc_discard", True)))
        ttk.Label(tab, text="Esc", width=20).grid(row=r + 2, column=0, sticky="w", pady=(6, 0))
        ttk.Checkbutton(tab, text="말하는 중에 Esc를 누르면 방금 말 버리기 (이미 넣은 글은 그대로)", variable=self.v_esc).grid(
            row=r + 2, column=1, columnspan=4, sticky="w", pady=(6, 0))
        hint = ("· USB 발판(풋 스위치)은 보통 키보드 키를 보냅니다. 발판을 F13~F24나 Pause로 정해 두고, '일반' 탭의 '누르고 말하기'\n"
                "  단축키를 그 키로 고르면 밟는 동안만 듣습니다 (켜고 끄는 단축키로 고르면 밟을 때마다 켜고 끔. Ctrl·Alt·Shift는 끄세요).")
        ttk.Label(tab, text=hint, foreground="#5C6573", justify="left").grid(row=r + 3, column=0, columnspan=5, sticky="w", pady=(10, 10))
        buttons = ttk.Frame(tab)
        buttons.grid(row=r + 4, column=0, columnspan=5, sticky="e")
        ttk.Button(buttons, text="저장", width=10, command=self._save_keys).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="닫기", width=10, command=self.destroy).grid(row=0, column=1, padx=4)

    def _save_keys(self):
        cfg = self.app.cfg
        new = {}
        for key, label, _d, _desc in self.HOTKEYS:
            mods, combo = self.key_vars[key]
            new[key] = {"mods": [m for m in ("ctrl", "alt", "shift") if mods[m].get()], "key": combo.get()}
            k = new[key]["key"]
            alone_ok = k in ("Pause", "ScrollLock", "Insert") or (k.startswith("F") and k[1:].isdigit() and int(k[1:]) >= 13)
            if not new[key]["mods"] and not alone_ok:
                messagebox.showwarning("단축키", "'%s' 단축키에는 Ctrl·Alt·Shift 가운데 하나 이상을 골라 주세요.\n"
                                       "(F13~F24·Pause는 혼자 써도 됩니다)" % label, parent=self)
                return
        keys = [cfg["hotkey_toggle"], cfg["hotkey_hold"]] + [new[k] for k, *_ in self.HOTKEYS]
        if any(keys[i] == keys[j] for i in range(len(keys)) for j in range(i + 1, len(keys))):
            messagebox.showwarning("단축키", "단축키를 서로 다르게 정해 주세요 (켜고 끄기·누르고 말하기 포함).", parent=self)
            return
        new["side_button"] = {t: v for v, t in self.SIDE_CHOICES}.get(self.side_combo.get(), "")
        new["side_mode"] = {t: v for v, t in self.SIDE_MODES}.get(self.side_mode_combo.get(), "hold")
        new["side_block"] = bool(self.v_side_block.get())
        new["esc_discard"] = bool(self.v_esc.get())
        self.app.apply_settings(new)
        messagebox.showinfo("단축키", "저장했습니다.", parent=self)

    # ── 안전 ──
    CLIP_CHOICES = ((0, "지우지 않음"), (10, "10초"), (30, "30초"), (60, "1분"), (300, "5분"))
    TALK_CHOICES = ((0, "끄지 않음"), (5, "5분"), (10, "10분"), (15, "15분"), (30, "30분"), (60, "1시간"))

    def _tab_safety(self, book):
        cfg = self.app.cfg
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" 안전 ")
        tab.columnconfigure(1, weight=1)
        self.v_alert = tk.BooleanVar(value=bool(cfg.get("check_alert", True)))
        self.v_private = tk.BooleanVar(value=bool(cfg.get("clip_private", True)))
        ttk.Label(tab, text="넣은 글 확인 알림", width=20).grid(row=0, column=0, sticky="w", pady=6)
        ttk.Checkbutton(tab, text="숫자·좌우·부정어(없음·않음)가 든 글을 넣으면 막대를 노랗게 알리기",
                        variable=self.v_alert).grid(row=0, column=1, sticky="w", pady=6)
        ttk.Label(tab, text="클립보드 기록", width=20).grid(row=1, column=0, sticky="w", pady=6)
        ttk.Checkbutton(tab, text="이 프로그램이 넣는 글은 윈도우 클립보드 기록(Win+V)에 남기지 않기",
                        variable=self.v_private).grid(row=1, column=1, sticky="w", pady=6)
        ttk.Label(tab, text="복사한 글 지우기", width=20).grid(row=2, column=0, sticky="w", pady=6)
        self.clip_combo = ttk.Combobox(tab, values=[t for _v, t in self.CLIP_CHOICES], state="readonly", width=12)
        self.clip_combo.set(dict(self.CLIP_CHOICES).get(int(cfg.get("clip_clear", 30) or 0), "30초"))
        self.clip_combo.grid(row=2, column=1, sticky="w", pady=6)
        ttk.Label(tab, text="대화 모드 최대 시간", width=20).grid(row=3, column=0, sticky="w", pady=6)
        self.talk_combo = ttk.Combobox(tab, values=[t for _v, t in self.TALK_CHOICES], state="readonly", width=12)
        self.talk_combo.set(dict(self.TALK_CHOICES).get(int(cfg.get("talk_max", 15) or 0), "15분"))
        self.talk_combo.grid(row=3, column=1, sticky="w", pady=6)
        self.v_pw = tk.BooleanVar(value=bool(cfg.get("block_password", True)))
        self.v_pv = tk.BooleanVar(value=bool(cfg.get("privacy_warn", True)))
        self.v_mine = tk.BooleanVar(value=bool(cfg.get("my_voice_only")))
        ttk.Label(tab, text="비밀번호 칸", width=20).grid(row=4, column=0, sticky="w", pady=6)
        ttk.Checkbutton(tab, text="커서가 비밀번호 칸에 있으면 말을 넣지 않기 (🔒 표시)",
                        variable=self.v_pw).grid(row=4, column=1, sticky="w", pady=6)
        ttk.Label(tab, text="개인정보 경고", width=20).grid(row=5, column=0, sticky="w", pady=6)
        ttk.Checkbutton(tab, text="메신저로 가는 글에 주민등록번호·휴대폰·카드 번호가 있으면 넣기 전에 묻기",
                        variable=self.v_pv).grid(row=5, column=1, sticky="w", pady=6)
        ttk.Label(tab, text="다른 사람 목소리", width=20).grid(row=6, column=0, sticky="w", pady=6)
        ttk.Checkbutton(tab, text="등록한 내 목소리와 다른 말은 넣지 않기 (켜면 실시간 입력은 쉼)",
                        variable=self.v_mine).grid(row=6, column=1, sticky="w", pady=6)
        self.v_pcs = tk.BooleanVar(value=bool(cfg.get("pc_sound", True)))
        ttk.Label(tab, text="PC에서 나는 소리", width=20).grid(row=7, column=0, sticky="w", pady=6)
        ttk.Checkbutton(tab, text="동영상·화상회의처럼 스피커로 나온 소리가 마이크에 들어오면 넣지 않기",
                        variable=self.v_pcs).grid(row=7, column=1, sticky="w", pady=6)
        hint = ("· 받아쓰기는 '없음'을 '있음'으로, 15를 50으로 잘못 적을 수 있습니다.\n"
                "  노란 알림이 뜨면 저장 전에 꼭 읽어 보세요.\n"
                "· 복사한 글 지우기: '기록'에서 복사한 글 등을 정한 시간 뒤 클립보드에서 지웁니다.\n"
                "  (붙여넣기·맞춤법 검사·사전 등록에 잠깐 쓴 클립보드는 늘 원래대로 되돌립니다.)\n"
                "· 대화 모드 최대 시간: 켜 둔 채 잊어 다른 대화가 들어가지 않도록 듣기를 끕니다.\n"
                "· 다인실·처치실에서는 다른 사람끼리의 대화도 받아 적힐 수 있으니 쓰지 않을 때는 꺼 두세요.\n"
                "· 대화 모드로 환자 말을 받아 적을 때는 미리 알려 주세요. 소리는 저장하지 않습니다.")
        hint += ("\n· 다른 사람 목소리: '일반 › 마이크 테스트'나 '소리 › 내 목소리 등록'으로 내 목소리를 먼저 등록하세요."
                 "\n  메신저는 프로그램별 설정에서 따로 정할 수 있습니다 (개인정보 경고 켜기·끄기)."
                 "\n· PC에서 나는 소리: 스피커 소리의 크기 흐름만 잠깐 견주고 저장하지 않습니다. 이어폰을 쓰면 필요 없습니다.")
        ttk.Label(tab, text=hint, foreground="#5C6573", justify="left").grid(row=8, column=0, columnspan=2, sticky="w", pady=(10, 10))
        buttons = ttk.Frame(tab)
        buttons.grid(row=9, column=0, columnspan=2, sticky="e")
        ttk.Button(buttons, text="저장", width=10, command=self._save_safety).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="닫기", width=10, command=self.destroy).grid(row=0, column=1, padx=4)

    def _save_safety(self):
        self.app.apply_settings({
            "check_alert": bool(self.v_alert.get()), "clip_private": bool(self.v_private.get()),
            "clip_clear": {t: v for v, t in self.CLIP_CHOICES}.get(self.clip_combo.get(), 30),
            "talk_max": {t: v for v, t in self.TALK_CHOICES}.get(self.talk_combo.get(), 15),
            "block_password": bool(self.v_pw.get()), "privacy_warn": bool(self.v_pv.get()),
            "my_voice_only": bool(self.v_mine.get()), "pc_sound": bool(self.v_pcs.get())})
        pcs = self.app.pcsound
        if pcs is not None:
            if self.v_pcs.get():
                pcs.start()
            else:
                pcs.stop()
        if self.v_mine.get() and store.load_voice() is None:
            messagebox.showinfo("다른 사람 목소리", "내 목소리가 아직 등록되지 않아 지금은 거르지 않습니다.\n"
                                "'일반 › 마이크 테스트'를 하면 함께 등록됩니다.", parent=self)
        messagebox.showinfo("설정", "저장했습니다.", parent=self)

    # ── 막대 단추 ──
    def _tab_bar(self, book):
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" 막대 ")
        ttk.Label(tab, text="막대(동전이면 둘레)에 놓을 단추를 고르고 차례를 정합니다. 동전은 위쪽부터 시계 방향으로 놓입니다.",
                  foreground="#5C6573").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))

        def tree(parent, title, cols):
            t = ttk.Treeview(parent, columns=[c for c, _w in cols], show="headings", height=8, selectmode="browse")
            for (c, w), head in zip(cols, title):
                t.heading(c, text=head, anchor="w")
                t.column(c, width=w, anchor="w")
            return t
        ttk.Label(tab, text="막대에 있는 단추 (위 = 왼쪽)").grid(row=1, column=0, sticky="w", pady=(0, 4))
        ttk.Label(tab, text="넣을 수 있는 단추").grid(row=1, column=2, sticky="w", pady=(0, 4))
        self.bar_on = tree(tab, ("단추",), [("n", 170)])
        self.bar_on.grid(row=2, column=0, sticky="ns")
        mid = ttk.Frame(tab)
        mid.grid(row=2, column=1, sticky="n", padx=12, pady=(30, 0))
        for r, (text, command) in enumerate((("← 넣기", self._bar_add), ("빼기 →", self._bar_remove),
                                             ("위로", lambda: self._bar_move(-1)), ("아래로", lambda: self._bar_move(1)))):
            ttk.Button(mid, text=text, width=10, command=command).grid(row=r, column=0, pady=4)
        self.bar_off = tree(tab, ("단추", "하는 일"), [("n", 70), ("d", 380)])
        self.bar_off.grid(row=2, column=2, sticky="ns")
        self.bar_on.bind("<Double-1>", lambda e: self._bar_remove())
        self.bar_off.bind("<Double-1>", lambda e: self._bar_add())
        ttk.Label(tab, text="'설정'은 늘 막대에 둡니다. 막대를 마우스 오른쪽 단추로 눌러도 설정이 열립니다.",
                  foreground="#5C6573").grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 8))
        look = ttk.LabelFrame(tab, text="보기와 소리", padding=10)
        look.grid(row=4, column=0, columnspan=3, sticky="we", pady=(0, 10))
        cfg = self.app.cfg
        ttk.Label(look, text="화면 크기", width=14).grid(row=0, column=0, sticky="w", pady=4)
        self.scale_combo = ttk.Combobox(look, values=[n for n, _f in UI_SCALES], state="readonly", width=20)
        self.scale_combo.set(cfg.get("ui_scale", "보통"))
        self.scale_combo.grid(row=0, column=1, sticky="w", pady=4)
        ttk.Label(look, text="막대·설정 창 글자가 함께 커집니다 (프로그램을 다시 켜면 적용)",
                  foreground="#5C6573").grid(row=0, column=2, sticky="w", padx=(10, 0), pady=4)
        self.v_tpin = tk.BooleanVar(value=bool(cfg.get("title_pin", True)))
        ttk.Checkbutton(look, text="창 제목줄에 핀 단추 보이기 (누르면 그 프로그램에 말을 넣음, 꺼도 기억)",
                        variable=self.v_tpin).grid(row=6, column=0, columnspan=3, sticky="w", pady=4)
        ttk.Label(look, text="모양", width=14).grid(row=7, column=0, sticky="w", pady=4)
        shp = ttk.Frame(look)
        shp.grid(row=7, column=1, columnspan=2, sticky="w", pady=4)
        self.shape_combo = ttk.Combobox(shp, values=[t for _v, t in self.SHAPE_CHOICES], state="readonly", width=20)
        self.shape_combo.set(dict(self.SHAPE_CHOICES).get(cfg.get("bar_shape", "coin"), self.SHAPE_CHOICES[0][1]))
        self.shape_combo.grid(row=0, column=0, sticky="w")
        ttk.Label(shp, text="동전 크기").grid(row=0, column=1, sticky="w", padx=(18, 8))
        self.coin_combo = ttk.Combobox(shp, values=[t for _v, t in self.COIN_CHOICES], state="readonly", width=8)
        self.coin_combo.set(dict(self.COIN_CHOICES).get(cfg.get("coin_size", "medium"), "중간"))
        self.coin_combo.grid(row=0, column=2, sticky="w")
        ttk.Label(shp, text="누르면 말하기 · 길게 누르면 기능",
                  foreground="#5C6573").grid(row=0, column=3, sticky="w", padx=(18, 0))
        self.v_craise = tk.BooleanVar(value=bool(cfg.get("coin_raise", True)))
        self.v_cblink = tk.BooleanVar(value=bool(cfg.get("coin_blink", True)))
        self.v_cfull = tk.BooleanVar(value=bool(cfg.get("coin_hide_full", True)))
        cb = ttk.Frame(look)
        cb.grid(row=8, column=0, columnspan=3, sticky="w", pady=2)
        for c, (var, text) in enumerate(((self.v_craise, "창이 바뀌면 맨 위로 다시 올리기"),
                                         (self.v_cblink, "창이 바뀌면 깜빡여 알리기"),
                                         (self.v_cfull, "전체 화면일 땐 숨기기"))):
            ttk.Checkbutton(cb, text=text, variable=var).grid(row=0, column=c, sticky="w", padx=(0, 18))
        ttk.Label(look, text="막대 크기", width=14).grid(row=4, column=0, sticky="w", pady=4)
        self.size_combo = ttk.Combobox(look, values=[t for _v, t in self.SIZE_CHOICES], state="readonly", width=20)
        self.size_combo.set(dict(self.SIZE_CHOICES).get(cfg.get("bar_size", "normal"), self.SIZE_CHOICES[0][1]))
        self.size_combo.grid(row=4, column=1, sticky="w", pady=4)
        ttk.Label(look, text="'작게'는 안내 글과 말하기·최소화(—) 단추만 둡니다", foreground="#5C6573").grid(
            row=4, column=2, sticky="w", padx=(10, 0), pady=4)
        ttk.Label(look, text="막대 색", width=14).grid(row=5, column=0, sticky="w", pady=4)
        self.theme_combo = ttk.Combobox(look, values=[v[0] for v in THEMES.values()], state="readonly", width=20)
        self.theme_combo.set(THEMES.get(cfg.get("bar_theme", "dark"), THEMES["dark"])[0])
        self.theme_combo.grid(row=5, column=1, sticky="w", pady=4)
        self.theme_combo.bind("<<ComboboxSelected>>", lambda e: self._theme_preview())
        self._custom = dict(CUSTOM_DEFAULT, **(cfg.get("bar_colors") or {}))
        sw = ttk.Frame(look)
        sw.grid(row=5, column=2, sticky="w", padx=(10, 0), pady=4)
        self._swatches = {}
        for c, (key, name) in enumerate((("bg", "바탕"), ("fg", "글자"), ("edge", "듣는 중 테두리"), ("lock", "고정 칸 표시"))):
            b = tk.Label(sw, text=name, width=len(name) + 3, relief="ridge", cursor="hand2", font=("맑은 고딕", 9))
            b.grid(row=0, column=c, padx=(0, 6))
            b.bind("<Button-1>", lambda e, k=key: self._pick_color(k))
            self._swatches[key] = b
        self._theme_preview()
        self.v_fold = tk.BooleanVar(value=bool(cfg.get("bar_fold")))
        self.v_sound = tk.BooleanVar(value=bool(cfg.get("sound_on", True)))
        self.v_cdot = tk.BooleanVar(value=bool(cfg.get("cursor_dot")))
        for r, (var, text) in enumerate(((self.v_fold, "쉬는 동안 막대를 작은 점으로 접기 (마우스를 올리거나 듣기 시작하면 펼침)"),
                                         (self.v_sound, "말하기를 켜고 끌 때 짧은 소리 내기"),
                                         (self.v_cdot, "듣는 동안 마우스 커서 옆에 작은 점 보이기 (초록 = 듣는 중, 회색 = 잠시 멈춤)")), start=1):
            ttk.Checkbutton(look, text=text, variable=var).grid(row=r, column=0, columnspan=3, sticky="w", pady=2)
        buttons = ttk.Frame(tab)
        buttons.grid(row=5, column=0, columnspan=3, sticky="e")
        for c, (text, command) in enumerate((("처음대로", self._bar_reset), ("저장", self._bar_save), ("닫기", self.destroy))):
            ttk.Button(buttons, text=text, width=10, command=command).grid(row=0, column=c, padx=4)
        self._bar_keys = list(self.app.bar_keys())
        self._bar_fill()

    def _bar_fill(self, select=None):
        self.bar_on.delete(*self.bar_on.get_children())
        self.bar_off.delete(*self.bar_off.get_children())
        for k in self._bar_keys:
            self.bar_on.insert("", "end", iid=k, values=(BAR_BUTTONS[k][0],))
        for k, (label, desc, _w) in BAR_BUTTONS.items():
            if k not in self._bar_keys:
                self.bar_off.insert("", "end", iid=k, values=(label, desc))
        if select and self.bar_on.exists(select):
            self.bar_on.selection_set(select)

    def _bar_add(self):
        sel = self.bar_off.selection()
        if sel:
            self._bar_keys.append(sel[0])
            self._bar_fill(sel[0])

    def _bar_remove(self):
        sel = self.bar_on.selection()
        if not sel:
            return
        if sel[0] == "settings":
            messagebox.showinfo("막대", "'설정' 단추는 뺄 수 없습니다.", parent=self)
            return
        self._bar_keys.remove(sel[0])
        self._bar_fill()

    def _bar_move(self, step):
        sel = self.bar_on.selection()
        if not sel:
            return
        i = self._bar_keys.index(sel[0])
        j = i + step
        if 0 <= j < len(self._bar_keys):
            self._bar_keys[i], self._bar_keys[j] = self._bar_keys[j], self._bar_keys[i]
            self._bar_fill(sel[0])

    SIZE_CHOICES = (("normal", "보통"), ("small", "작게"))
    SHAPE_CHOICES = (("coin", "동전 (둘레에 기능 단추)"), ("bar", "가로 막대"))
    COIN_CHOICES = (("small", "작게"), ("medium", "중간"), ("large", "크게"))

    def _theme_key(self):
        name = self.theme_combo.get()
        return next((k for k, v in THEMES.items() if v[0] == name), "dark")

    def _theme_preview(self):
        """색 이름 옆 칸에 지금 고른 색을 보여 준다 ('직접 고르기'면 눌러서 바꿀 수 있다)."""
        key = self._theme_key()
        fake = {"bar_theme": key, "bar_colors": self._custom}
        bg, fg, _k, _h, edge, lock, _d = theme_colors(fake)
        cols = {"bg": bg, "fg": fg, "edge": edge, "lock": lock}
        for k, b in self._swatches.items():
            text_col = "#000000" if sum(int(cols[k][i:i + 2], 16) for i in (1, 3, 5)) > 380 else "#FFFFFF"
            b.configure(bg=cols[k], fg=text_col, cursor="hand2" if key == "custom" else "arrow")

    def _pick_color(self, k):
        from tkinter import colorchooser
        if self._theme_key() != "custom":
            self.theme_combo.set(THEMES["custom"][0])
            base = theme_colors({"bar_theme": "dark"} if not self.app.cfg.get("bar_theme") else self.app.cfg)
            self._custom = {"bg": base[0], "fg": base[1], "edge": base[4], "lock": base[5]}
        got = colorchooser.askcolor(color=self._custom[k], parent=self, title="색 고르기")
        if got and got[1]:
            self._custom[k] = got[1].upper()
        self._theme_preview()

    def _bar_reset(self):
        self._bar_keys = list(BAR_DEFAULT)
        self._bar_fill()

    def _bar_save(self):
        cfg = self.app.cfg
        scale_changed = self.scale_combo.get() != cfg.get("ui_scale", "보통")
        cfg.update({"bar_buttons": list(self._bar_keys), "ui_scale": self.scale_combo.get(), "bar_fold": bool(self.v_fold.get()),
                    "sound_on": bool(self.v_sound.get()), "cursor_dot": bool(self.v_cdot.get()),
                    "bar_size": {t: v for v, t in self.SIZE_CHOICES}.get(self.size_combo.get(), "normal"),
                    "bar_theme": self._theme_key(), "bar_colors": dict(self._custom),
                    "title_pin": bool(self.v_tpin.get()),
                    "coin_raise": bool(self.v_craise.get()), "coin_blink": bool(self.v_cblink.get()),
                    "coin_hide_full": bool(self.v_cfull.get())})
        shape = {t: v for v, t in self.SHAPE_CHOICES}.get(self.shape_combo.get(), "coin")
        size = {t: v for v, t in self.COIN_CHOICES}.get(self.coin_combo.get(), "medium")
        reshape = shape != cfg.get("bar_shape", "coin") or (shape == "coin" and size != cfg.get("coin_size", "medium"))
        cfg.update({"bar_shape": shape, "coin_size": size})
        store.save(cfg)
        self.app.minimized = False
        self.app.unfold()
        self.app.recolor_bar()
        self.app.layout_bar()
        if reshape:
            self.app.set_shape(shape)
        messagebox.showinfo("막대", "저장했습니다." + ("\n화면 크기는 프로그램을 다시 켜면 바뀝니다." if scale_changed else ""), parent=self)

    # ── 소리 ──
    def _tab_sound(self, book):
        cfg = self.app.cfg
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" 소리 ")
        tab.columnconfigure(1, weight=1)
        self.v_agc = tk.BooleanVar(value=bool(cfg.get("agc", True)))
        self.v_denoise = tk.BooleanVar(value=bool(cfg.get("denoise")))
        self.v_preview = tk.BooleanVar(value=bool(cfg.get("preview", True)))
        self.v_live = tk.BooleanVar(value=bool(cfg.get("live_type")))
        self.v_moves = tk.BooleanVar(value=bool(cfg.get("pause_move_2s", True)))
        ttk.Label(tab, text="키보드·마우스 쓸 때", width=20).grid(row=0, column=0, sticky="w", pady=6)
        self.busy_combo = ttk.Combobox(tab, values=[t for _v, t in self.BUSY_CHOICES], state="readonly", width=34)
        self.busy_combo.set(dict(self.BUSY_CHOICES).get(cfg.get("busy_mode", "lock"), self.BUSY_CHOICES[0][1]))
        self.busy_combo.grid(row=0, column=1, sticky="w", pady=6)
        rows = [
            ("마우스 움직임", self.v_moves, "마우스를 2초 넘게 계속 움직일 때도 키보드·마우스 쓰는 것으로 보기"),
            ("음량 자동 조절", self.v_agc, "작게 말하거나 마이크가 멀어도 알맞은 크기로 키워서 인식하기"),
            ("잡음 줄이기", self.v_denoise, "창구·복도처럼 시끄러운 곳에서 배경 소리를 줄여서 인식하기"),
            ("말하는 중 미리보기", self.v_preview, "말을 멈추기 전에도 막대에 지금까지 들은 글을 보여 주기"),
            ("실시간 입력", self.v_live, "말하는 동안 바로 받아 적고, 말이 끝나면 정확한 인식으로 그 자리에서 고치기 (기본)"),
        ]
        for r, (label, var, text) in enumerate(rows, start=1):
            ttk.Label(tab, text=label, width=20).grid(row=r, column=0, sticky="w", pady=6)
            ttk.Checkbutton(tab, text=text, variable=var).grid(row=r, column=1, sticky="w", pady=6)
        r = len(rows) + 1
        ttk.Label(tab, text="주변 소리 거르기", width=20).grid(row=r, column=0, sticky="w", pady=6)
        grow = ttk.Frame(tab)
        grow.grid(row=r, column=1, sticky="w", pady=6)
        self.gate_combo = ttk.Combobox(grow, values=["끔", "약하게", "보통", "강하게"], state="readonly", width=10)
        self.gate_combo.set(cfg.get("noise_filter", "보통"))
        self.gate_combo.grid(row=0, column=0, sticky="w")
        base = cfg.get("gate_db")
        ttk.Label(grow, foreground="#5C6573", text=("맞춘 기준 %.0fdB · 다시 맞추기: 일반 탭 '테스트'" % base) if base is not None
                  else "아직 맞추지 않음 · 일반 탭에서 '테스트'를 누르면 맞춰집니다").grid(row=0, column=1, sticky="w", padx=(10, 0))
        r += 1
        ttk.Label(tab, text="말 끝 기다림", width=20).grid(row=r, column=0, sticky="w", pady=6)
        self.end_combo = ttk.Combobox(tab, values=[t for _v, t in self.END_CHOICES], state="readonly", width=10)
        self.end_combo.set(min(self.END_CHOICES, key=lambda c: abs(c[0] - float(cfg.get("end_wait", 0.7))))[1])
        self.end_combo.grid(row=r, column=1, sticky="w", pady=6)
        r += 1
        ttk.Label(tab, text="손 뗀 뒤 기다림", width=20).grid(row=r, column=0, sticky="w", pady=6)
        self.pause_combo = ttk.Combobox(tab, values=["1초", "2초", "3초", "5초"], state="readonly", width=10)
        self.pause_combo.set("%s초" % cfg.get("pause_secs", 2))
        self.pause_combo.grid(row=r, column=1, sticky="w", pady=6)
        r += 1
        ttk.Label(tab, text="말 없으면 끄기", width=20).grid(row=r, column=0, sticky="w", pady=6)
        self.idle_combo = ttk.Combobox(tab, values=[t for _v, t in self.IDLE_CHOICES], state="readonly", width=10)
        self.idle_combo.set(dict(self.IDLE_CHOICES).get(int(cfg.get("idle_off", 60) or 0), "1분"))
        self.idle_combo.grid(row=r, column=1, sticky="w", pady=6)
        r += 1
        self.v_spk = tk.BooleanVar(value=bool(cfg.get("speaker_on", True)))
        ttk.Label(tab, text="화자 구분", width=20).grid(row=r, column=0, sticky="w", pady=6)
        ttk.Checkbutton(tab, text="대화 요약에서 목소리로 의사·환자를 나눠 적기", variable=self.v_spk).grid(row=r, column=1, sticky="w", pady=6)
        r += 1
        ttk.Label(tab, text="내 목소리", width=20).grid(row=r, column=0, sticky="w", pady=6)
        vrow = ttk.Frame(tab)
        vrow.grid(row=r, column=1, sticky="w", pady=6)
        self.voice_label = ttk.Label(vrow, text="", width=40)
        self.voice_label.grid(row=0, column=0, sticky="w")
        self.voice_btn = ttk.Button(vrow, text="등록 (10초)", width=12, command=self._enroll)
        self.voice_btn.grid(row=0, column=1, padx=(8, 0))
        ttk.Button(vrow, text="지우기", width=10, command=self._clear_voice).grid(row=0, column=2, padx=(6, 0))
        self._enrolling = None
        self._voice_status()
        r += 1
        ttk.Label(tab, text="뒤에서 다시 고치기", width=20).grid(row=r, column=0, sticky="w", pady=6)
        self.refine_combo = ttk.Combobox(tab, values=[t for _v, t in self.REFINE_CHOICES], state="readonly", width=34)
        self.refine_combo.set(dict(self.REFINE_CHOICES).get(cfg.get("refine", "auto"), self.REFINE_CHOICES[0][1]))
        self.refine_combo.grid(row=r, column=1, sticky="w", pady=6)
        r += 1
        self.v_save = tk.BooleanVar(value=bool(cfg.get("save_cpu")))
        ttk.Label(tab, text="아껴 쓰기", width=20).grid(row=r, column=0, sticky="w", pady=6)
        ttk.Checkbutton(tab, text="다른 프로그램이 느려지지 않게: 뒤에서 고치기 끄고 인식에 코어 2개만 쓰기",
                        variable=self.v_save).grid(row=r, column=1, columnspan=3, sticky="w", pady=6)
        r += 1
        self.v_warm = tk.BooleanVar(value=bool(cfg.get("mic_warm", True)))
        ttk.Label(tab, text="마이크 미리 열기", width=20).grid(row=r, column=0, sticky="w", pady=6)
        ttk.Checkbutton(tab, text="누르자마자 듣도록 마이크를 열어 둡니다 (윈도우에 마이크 사용 표시가 계속 보임)",
                        variable=self.v_warm).grid(row=r, column=1, sticky="w", pady=6)
        r += 1
        self.v_early = tk.BooleanVar(value=bool(cfg.get("early_text", True)))
        ttk.Label(tab, text="빨리 넣기", width=20).grid(row=r, column=0, sticky="w", pady=6)
        ttk.Checkbutton(tab, text="말이 멎으면 미리 글자로 바꿔 두고, 문장이 끝났으면 바로 넣습니다 (약 0.4초 빨라짐)",
                        variable=self.v_early).grid(row=r, column=1, sticky="w", pady=6)
        hint = ("· 버벅이면 '아껴 쓰기'를 켜세요. 주변 소리 거르기: 내 말이 빠지면 '약하게', 옆 사람 말이 들어가면 '강하게'.\n"
                "· 내 목소리: 대화 모드에서 내 말은 '의사', 다른 목소리는 '환자'로 적습니다 (이 PC에만 저장).")
        ttk.Label(tab, text=hint, foreground="#5C6573", justify="left").grid(row=r + 1, column=0, columnspan=2, sticky="w", pady=(10, 10))
        buttons = ttk.Frame(tab)
        buttons.grid(row=r + 2, column=0, columnspan=2, sticky="e")
        ttk.Button(buttons, text="저장", width=10, command=self._save_sound).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="닫기", width=10, command=self.destroy).grid(row=0, column=1, padx=4)

    END_CHOICES = ((0.45, "짧게"), (0.7, "보통 (기본)"), (1.0, "길게"), (1.3, "아주 길게"))
    ENGINE_CHOICES = (("auto", "자동 — 빠르게 넣고, 좋은 PC면 뒤에서 고침 (기본)"),
                      ("lean", "가벼움 — 의학용어도 잘 받음 (메모리 4GB 추천)"),
                      ("sensevoice", "빠름 — 빠른 엔진만"),
                      ("tiny", "아주 가벼움 — 메모리 가장 적게 (의학용어 약함)"),
                      ("light", "가벼움 — 위스퍼 작은 모델 (느림)"),
                      ("accurate", "정확 — 위스퍼 큰 모델 (무거움)"))
    REFINE_CHOICES = (("auto", "자동 (성능 좋은 PC에서만, 기본)"), ("on", "늘 고치기 (정확, 느린 PC는 버벅임)"),
                      ("off", "안 함 (가장 빠름)"))
    IDLE_CHOICES = ((0, "끄지 않음"), (30, "30초"), (60, "1분"), (120, "2분"), (300, "5분"), (600, "10분"))
    BUSY_CHOICES = (("lock", "처음 칸에 계속 넣기 (추천)"), ("hold", "모아 두기 (나중에 넣을지 고름)"),
                    ("drop", "버리기 (마이크 잠시 멈춤)"),
                    ("type", "그냥 넣기 (멈추지 않음)"))

    def _save_sound(self):
        self.app.apply_settings({"agc": bool(self.v_agc.get()), "denoise": bool(self.v_denoise.get()),
                                 "preview": bool(self.v_preview.get()),
                                 "end_wait": {t: v for v, t in self.END_CHOICES}.get(self.end_combo.get(), 0.7),
                                 "live_type": bool(self.v_live.get()),
                                 "noise_filter": self.gate_combo.get(),
                                 "busy_mode": {t: v for v, t in self.BUSY_CHOICES}.get(self.busy_combo.get(), "lock"),
                                 "pause_move_2s": bool(self.v_moves.get()),
                                 "pause_secs": int(self.pause_combo.get().rstrip("초") or 2),
                                 "speaker_on": bool(self.v_spk.get()),
                                 "refine": {t: v for v, t in self.REFINE_CHOICES}.get(self.refine_combo.get(), "auto"),
                                 "save_cpu": bool(self.v_save.get()),
                                 "mic_warm": bool(self.v_warm.get()),
                                 "early_text": bool(self.v_early.get()),
                                 "idle_off": {t: v for v, t in self.IDLE_CHOICES}.get(self.idle_combo.get(), 60)})
        if self.app.paused:
            self.app._unpause()
        messagebox.showinfo("설정", "저장했습니다.", parent=self)

    # ── 프로그램별 자동 설정 ──
    APP_CHOICES = {
        "medical": (("", "그대로"), ("on", "켜기"), ("off", "끄기")),
        "input": (("", "그대로"), ("type", "직접 입력"), ("paste", "붙여넣기")),
        "newline": (("", "그대로"), ("enter", "Enter"), ("shift_enter", "Shift+Enter")),
        "punct": (("", "그대로"), ("on", "기호로 바꾸기"), ("off", "바꾸지 않기")),
        "end_dot": (("", "그대로"), ("drop", "빼기")),
        "privacy": (("", "자동 (메신저면)"), ("on", "켜기"), ("off", "끄기")),
    }

    def _tab_apps(self, book):
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" 프로그램별 ")
        ttk.Label(tab, text=("글자를 넣는 프로그램에 따라 설정을 자동으로 바꿉니다. 예: 전자의무기록 프로그램에서는 의학용어 켜기,\n"
                             "메신저에서는 줄바꿈 키 Shift+Enter. 프로그램은 실행 파일 이름이나 창 제목에 들어간 말로 찾습니다."),
                  foreground="#5C6573", justify="left").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        tree = ttk.Treeview(tab, columns=("a", "b", "c", "d", "f", "e"), show="headings", height=10, selectmode="browse")
        for col, head, width in (("a", "프로그램", 170), ("b", "의학용어", 70), ("c", "글자 넣는 방식", 100), ("d", "줄바꿈 키", 90),
                                 ("f", "그 밖", 130), ("e", "칸 순서", 110)):
            tree.heading(col, text=head)
            tree.column(col, width=width, anchor="w")
        tree.grid(row=1, column=0, sticky="nsew")
        side = ttk.Frame(tab)
        side.grid(row=1, column=1, sticky="n", padx=(10, 0))
        rules = self.app.cfg.setdefault("app_rules", [])
        label = lambda kind, value: dict(self.APP_CHOICES[kind]).get(value, "그대로")

        def refresh(select=None):
            tree.delete(*tree.get_children())
            for i, r in enumerate(rules):
                extra = []
                if len(r) > 5 and r[5]:
                    extra.append("부호 " + ("켬" if r[5] == "on" else "끔"))
                if len(r) > 6 and r[6]:
                    extra.append("끝 . 뺌")
                if len(r) > 7 and r[7]:
                    extra.append("개인정보 " + ("켬" if r[7] == "on" else "끔"))
                tree.insert("", "end", iid=str(i), values=(r[0], label("medical", r[1]), label("input", r[2]), label("newline", r[3]),
                                                           " · ".join(extra) or "-", (r[4] if len(r) > 4 and r[4] else "기본")))
            if select is not None and 0 <= select < len(rules):
                tree.selection_set(str(select))
            store.save(self.app.cfg)

        def current():
            sel = tree.selection()
            return int(sel[0]) if sel else None

        def add():
            self._app_dialog(None, lambda r: (rules.append(r), refresh(len(rules) - 1)))

        def edit():
            i = current()
            if i is not None:
                self._app_dialog(rules[i], lambda r: (rules.__setitem__(i, r), refresh(i)))

        def delete():
            i = current()
            if i is not None:
                del rules[i]
                refresh(min(i, len(rules) - 1))

        for r, (text, command) in enumerate((("추가", add), ("수정", edit), ("삭제", delete))):
            ttk.Button(side, text=text, width=10, command=command).grid(row=r, column=0, pady=3)
        tree.bind("<Double-1>", lambda e: edit())
        refresh()

    def _app_dialog(self, rule, on_save):
        win = tk.Toplevel(self)
        win.title("수정" if rule else "추가")
        win.resizable(False, False)
        win.attributes("-topmost", True)
        win.transient(self)
        body = ttk.Frame(win, padding=16)
        body.pack()
        ttk.Label(body, text="프로그램", width=16).grid(row=0, column=0, sticky="w", pady=6)
        name = ttk.Combobox(body, values=self.app.cfg.get("recent_apps") or [], width=34)
        name.grid(row=0, column=1, sticky="w", pady=6)
        ttk.Label(body, text="최근에 글자를 넣은 프로그램을 고르거나, 창 제목에 들어간 말을 적으세요.",
                  foreground="#5C6573").grid(row=1, column=1, sticky="w", pady=(0, 6))
        combos = {}
        for r, (kind, head) in enumerate((("medical", "의학용어"), ("input", "글자 넣는 방식"), ("newline", "줄바꿈 키"),
                                          ("punct", "말로 문장부호"), ("end_dot", "끝 마침표"), ("privacy", "개인정보 경고")), start=7):
            ttk.Label(body, text=head, width=16).grid(row=r, column=0, sticky="w", pady=6)
            combo = ttk.Combobox(body, values=[t for _v, t in self.APP_CHOICES[kind]], state="readonly", width=14)
            combo.grid(row=r, column=1, sticky="w", pady=6)
            combos[kind] = combo
        ttk.Label(body, text="칸 순서", width=16).grid(row=13, column=0, sticky="w", pady=(6, 0))
        order = ttk.Entry(body, width=36)
        order.grid(row=13, column=1, sticky="w", pady=(6, 0))
        ttk.Label(body, text="'칸 채우기' 말 명령에서 Tab으로 넘어갈 칸의 차례. 비우면 기본\n(%s)\n"
                             "쓸 수 있는 이름: 수축기 이완기 혈압 맥박 호흡 체온 산소포화도 혈당 체중 키 통증 빈칸" % VITAL_ORDER,
                  foreground="#5C6573", justify="left").grid(row=14, column=1, sticky="w", pady=(0, 6))
        values = list(rule or ["", "", "", ""]) + [""] * 8
        name.set(values[0])
        order.insert(0, values[4])
        for kind, value in zip(("medical", "input", "newline"), values[1:]):
            combos[kind].set(dict(self.APP_CHOICES[kind]).get(value, "그대로"))
        for kind, value in zip(("punct", "end_dot", "privacy"), values[5:8]):
            combos[kind].set(dict(self.APP_CHOICES[kind]).get(value, self.APP_CHOICES[kind][0][1]))

        def save():
            key = name.get().strip()
            if not key:
                messagebox.showwarning("입력", "'프로그램'을 적어 주세요.", parent=win)
                return
            back = lambda kind: {t: v for v, t in self.APP_CHOICES[kind]}[combos[kind].get()]
            bad = [x for x in re.split(r"[,\s/·]+", order.get().strip()) if x and x not in VITAL_SLOTS]
            if bad:
                messagebox.showwarning("입력", "칸 순서에 모르는 이름이 있습니다: %s" % ", ".join(bad), parent=win)
                return
            win.destroy()
            on_save([key, back("medical"), back("input"), back("newline"), order.get().strip(),
                     back("punct"), back("end_dot"), back("privacy")])

        buttons = ttk.Frame(body)
        buttons.grid(row=15, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="저장", width=10, command=save).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="취소", width=10, command=win.destroy).grid(row=0, column=1, padx=4)
        name.focus_set()

    # ── 의학용어 ──
    def _tab_medical(self, book):
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" 의학용어 ")
        self.v_medical = tk.BooleanVar(value=bool(self.app.cfg.get("medical")))

        def toggle():
            self.app.cfg["medical"] = bool(self.v_medical.get())
            store.save(self.app.cfg)

        self.v_eng = tk.BooleanVar(value=bool(self.app.cfg.get("eng_terms", True)))
        self.v_mixed = tk.BooleanVar(value=bool(self.app.cfg.get("mixed_lang")))

        def toggle_eng():
            self.app.cfg["eng_terms"] = bool(self.v_eng.get())
            store.save(self.app.cfg)

        def toggle_mixed():
            on = bool(self.v_mixed.get())
            if on and not messagebox.askyesno("영어 섞어 말하기", (
                    "켜면 인식 엔진이 말마다 한국어·영어를 스스로 판단합니다.\n"
                    "영어로 길게 말한 부분은 영어로 적히지만, 짧은 우리말을 영어로 잘못 알아들을 수 있습니다.\n\n켤까요?"),
                    parent=self):
                self.v_mixed.set(False)
                return
            self.app.apply_settings({"mixed_lang": on})

        row0 = ttk.Frame(tab)
        row0.grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Checkbutton(row0, text="의학용어 모드 (의무기록용)", variable=self.v_medical, command=toggle).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(row0, text="한글 발음 영어 용어 → 영어", variable=self.v_eng, command=toggle_eng).grid(
            row=0, column=1, sticky="w", padx=(18, 0))
        ttk.Checkbutton(row0, text="영어 섞어 말하기", variable=self.v_mixed, command=toggle_mixed).grid(
            row=0, column=2, sticky="w", padx=(18, 0))
        self.v_img = tk.BooleanVar(value=bool(self.app.cfg.get("imaging_abbr", True)))

        def toggle_img():
            self.app.cfg["imaging_abbr"] = bool(self.v_img.get())
            store.save(self.app.cfg)
        ttk.Checkbutton(row0, text="CT·MRI·약어 바로잡기", variable=self.v_img, command=toggle_img).grid(
            row=0, column=3, sticky="w", padx=(18, 0))
        ttk.Label(tab, text=("켜면 의학 약어를 의무기록 꼴로 바꿉니다: 씨티 → CT, 혈압 120에 80 → 120/80, 100밀리그램 → 100mg\n"
                             "영어 용어: 어큐트 어펜디사이티스 → acute appendicitis, 뉴모니아로 → pneumonia로 (약 500개)\n"
                             "질병명을 한 글자 틀리게 받아 적으면 바로잡습니다 (위장엄 → 위장염)."),
                  foreground="#5C6573", justify="left").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(6, 10))

        pack = self.app.medpack()
        top2 = ttk.Frame(tab)
        top2.grid(row=2, column=0, columnspan=4, sticky="we")
        top2.columnconfigure(0, weight=1)
        self.med_info = ttk.Label(top2, text="")
        self.med_info.grid(row=0, column=0, sticky="w")
        ttk.Button(top2, text="최신 용어 팩 받기", width=18, command=self._update_medical).grid(row=0, column=1, sticky="e", padx=(4, 0))
        ttk.Button(top2, text="의무기록 문구 넣기", width=18, command=self._add_record_phrases).grid(row=0, column=2, sticky="e", padx=(6, 0))

        mine = ttk.Frame(tab)
        mine.grid(row=3, column=0, columnspan=4, sticky="we", pady=(8, 0))
        for c, (text, command) in enumerate((("엑셀·CSV 불러오기", self._import_med), ("양식 파일 만들기", self._med_template),
                                             ("공용 용어 파일", self._pick_med_shared), ("원내 약품 목록", self._import_drugs),
                                             ("내 용어 비우기", self._clear_med))):
            mine.columnconfigure(c, weight=1, uniform="med")
            ttk.Button(mine, text=text, command=command).grid(row=0, column=c, sticky="we", padx=(0 if c == 0 else 6, 0))

        tree = ttk.Treeview(tab, columns=("a", "b", "c"), show="headings", height=8, selectmode="browse")
        tree.heading("a", text="들리는 말")
        tree.heading("b", text="바뀌는 말")
        tree.heading("c", text="출처")
        tree.column("a", width=300, anchor="w")
        tree.column("b", width=160, anchor="w")
        tree.column("c", width=70, anchor="w")
        tree.grid(row=4, column=0, columnspan=3, sticky="nsew", pady=(10, 0))
        side = ttk.Frame(tab)
        side.grid(row=4, column=3, sticky="n", padx=(8, 0), pady=(10, 0))
        for r, (text, command) in enumerate((("추가", self._med_add), ("수정", self._med_edit), ("삭제", self._med_delete))):
            ttk.Button(side, text=text, width=8, command=command).grid(row=r, column=0, pady=(0, 6))
        tree.bind("<Double-1>", lambda e: self._med_edit())
        self.med_tree = tree
        self._fill_medical(pack)

    def _fill_medical(self, pack):
        mine = self.app.cfg.get("med_terms") or []
        shared_n = getattr(self.app, "_med_shared_n", 0)
        self.med_info.config(text="약어 %d · 내 용어 %d · 공용 %d · 질병명 %d · 약 이름 %d" % (
            pack.count(), len(mine), shared_n, medterms.diseases().count(), medterms.drugs().count()))
        self.med_tree.delete(*self.med_tree.get_children())
        for i, (spoken, abbr) in enumerate(pack.user):
            iid = ("u:%d" % i) if i < len(mine) else ("s:%d" % i)
            self.med_tree.insert("", "end", iid=iid, values=(spoken.replace("|", ", "), abbr, "내 용어" if i < len(mine) else "공용"))
        for i, (spoken, abbr) in enumerate(pack.abbr):
            self.med_tree.insert("", "end", iid="b:%d" % i, values=(spoken.replace("|", ", "), abbr, "기본"))

    def _med_selected(self):
        sel = self.med_tree.selection()
        if not sel:
            return None, None
        kind, _, i = sel[0].partition(":")
        return kind, int(i)

    def _med_saved(self, spoken, written, _where, _replace, old=None):
        terms = [list(x) for x in self.app.cfg.get("med_terms") or []]
        if old is not None and 0 <= old < len(terms):
            terms[old] = [spoken, written]
        else:
            terms = [t for t in terms if t[0] != spoken] + [[spoken, written]]
        self.app.cfg["med_terms"] = terms
        store.save(self.app.cfg)
        self._fill_medical(self.app.medpack())

    def _med_add(self):
        TermDialog(self, "의학용어 추가", on_save=self._med_saved)

    def _med_edit(self):
        kind, i = self._med_selected()
        if kind is None:
            return
        spoken, written = self.med_tree.item(self.med_tree.selection()[0], "values")[:2]
        if kind == "u":
            TermDialog(self, "의학용어 수정", spoken, written, on_save=lambda *a: self._med_saved(*a, old=i))
        elif kind == "b":
            # 기본 용어는 그대로 두고, 같은 '들리는 말'로 내 용어를 만들어 덮어쓴다.
            TermDialog(self, "기본 용어 바꾸기 (내 용어로 저장)", spoken.split(", ")[0], written, on_save=self._med_saved)
        else:
            messagebox.showinfo("의학용어", "공용 용어는 공유폴더의 파일에서 고쳐 주세요.", parent=self)

    def _med_delete(self):
        kind, i = self._med_selected()
        if kind is None:
            return
        if kind != "u":
            messagebox.showinfo("의학용어", "내 용어만 지울 수 있습니다. (기본 용어는 '수정'으로 다르게 바꿀 수 있습니다.)", parent=self)
            return
        terms = [list(x) for x in self.app.cfg.get("med_terms") or []]
        if 0 <= i < len(terms) and messagebox.askyesno("의학용어", "'%s → %s'를 지울까요?" % tuple(terms[i]), parent=self):
            del terms[i]
            self.app.cfg["med_terms"] = terms
            store.save(self.app.cfg)
            self._fill_medical(self.app.medpack())

    def _import_med(self):
        path = filedialog.askopenfilename(parent=self, title="의학용어 엑셀·CSV 불러오기",
                                          filetypes=[("엑셀·CSV", "*.xlsx *.csv *.txt"), ("모든 파일", "*.*")])
        if not path:
            return
        try:
            pairs = tabular.read_pairs(path)
        except Exception as e:  # noqa: BLE001
            messagebox.showwarning("의학용어", "읽지 못했습니다.\n%s" % e, parent=self)
            return
        have = {tuple(x) for x in self.app.cfg.get("med_terms") or []}
        new = [p for p in pairs if tuple(p) not in have]
        self.app.cfg["med_terms"] = list(self.app.cfg.get("med_terms") or []) + new
        store.save(self.app.cfg)
        self._fill_medical(self.app.medpack())
        messagebox.showinfo("의학용어", "용어 %d개를 더했습니다 (같은 것 %d개는 건너뜀).\n"
                            "첫째 칸은 들리는 말, 둘째 칸은 바뀌는 말입니다." % (len(new), len(pairs) - len(new)), parent=self)

    def _import_drugs(self):
        path = filedialog.askopenfilename(parent=self, title="원내 약품 목록(엑셀·CSV) 불러오기",
                                          filetypes=[("엑셀·CSV", "*.xlsx *.csv *.txt"), ("모든 파일", "*.*")])
        if not path:
            return
        try:
            n = medterms.save_user_drugs(store.data_dir(), tabular.read_column(path))
        except Exception as e:  # noqa: BLE001
            messagebox.showwarning("원내 약품 목록", "읽지 못했습니다.\n%s" % e, parent=self)
            return
        self._fill_medical(self.app.medpack())
        messagebox.showinfo("원내 약품 목록", "약 이름 낱말 %d개를 넣었습니다.\n"
                            "첫째 칸(상품명)과 둘째 칸(성분명)을 읽습니다. 의학용어 모드에서 약 이름이 한 글자 틀리면 바로잡습니다." % n,
                            parent=self)

    def _med_template(self):
        path = filedialog.asksaveasfilename(parent=self, title="의학용어 양식 파일 만들기", defaultextension=".csv",
                                            initialfile="의학용어_양식.csv", filetypes=[("CSV (엑셀에서 열림)", "*.csv")])
        if not path:
            return
        try:
            tabular.write_template(path)
        except OSError as e:
            messagebox.showwarning("의학용어", "만들지 못했습니다.\n%s" % e, parent=self)
            return
        messagebox.showinfo("의학용어", "양식을 만들었습니다. 엑셀로 열어 '들리는 말 | 바뀌는 말'을 채운 뒤\n"
                            "'엑셀·CSV 불러오기'로 넣으세요. 엑셀(.xlsx)로 저장해도 됩니다.", parent=self)

    def _pick_med_shared(self):
        cur = self.app.cfg.get("med_shared") or ""
        if cur and messagebox.askyesno("공용 용어 파일", "지금 공용 용어 파일:\n%s\n\n끊을까요? ('아니요'를 누르면 다른 파일을 고릅니다)" % cur, parent=self):
            self.app.cfg["med_shared"] = ""
        else:
            path = filedialog.askopenfilename(parent=self, title="공유폴더의 공용 의학용어 파일 고르기",
                                              filetypes=[("엑셀·CSV", "*.xlsx *.csv *.txt"), ("모든 파일", "*.*")])
            if not path:
                return
            self.app.cfg["med_shared"] = path
        store.save(self.app.cfg)
        self._fill_medical(self.app.medpack())
        if self.app.cfg["med_shared"]:
            messagebox.showinfo("공용 용어 파일", "공용 용어 %d개를 읽었습니다. 누가 파일을 고치면 다음 받아쓰기부터 바로 반영됩니다."
                                % getattr(self.app, "_med_shared_n", 0), parent=self)

    def _clear_med(self):
        if not self.app.cfg.get("med_terms"):
            return
        if messagebox.askyesno("의학용어", "엑셀·CSV로 넣은 내 용어 %d개를 모두 지울까요?" % len(self.app.cfg["med_terms"]), parent=self):
            self.app.cfg["med_terms"] = []
            store.save(self.app.cfg)
            self._fill_medical(self.app.medpack())

    def _update_medical(self):
        pack = self.app.medpack()
        try:
            added = pack.update()
        except Exception as e:  # noqa: BLE001
            messagebox.showwarning("의학용어", "용어 팩을 받지 못했습니다 (인터넷 연결을 확인하세요).\n%s" % e, parent=self)
            return
        self._fill_medical(pack)
        messagebox.showinfo("의학용어", "최신 용어 팩(%s)을 받았습니다. 새 약어 %d개." % (pack.version, added), parent=self)

    def _add_record_phrases(self):
        have = {tuple(x) for x in self.app.cfg["phrases"]}
        new = [list(x) for x in medterms.RECORD_PHRASES if tuple(x) not in have]
        self.app.cfg["phrases"] += new
        store.save(self.app.cfg)
        messagebox.showinfo("의학용어", "의무기록 문구 %d개를 문구에 더했습니다 (SOAP, 주호소, 현병력, 과거력, 활력징후 등).\n"
                            "설정 창을 다시 열면 문구 탭에 보입니다." % len(new), parent=self)

    # ── 옮기기 ──
    def _tab_move(self, book):
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" 옮기기 ")
        tab.columnconfigure(0, weight=1)

        allf = ttk.LabelFrame(tab, text="설정 통째로 옮기기", padding=10)
        allf.grid(row=0, column=0, sticky="we")
        ttk.Label(allf, text=("설정·문구·교정 사전·서식·프로그램별 설정을 파일 하나로 내보냅니다. 다른 PC에서 '가져오기'로 열면\n"
                              "설정은 그대로 바뀌고, 문구·사전·서식은 그 PC에 있던 것에 더해집니다."),
                  foreground="#5C6573", justify="left").grid(row=0, column=0, sticky="w", pady=(0, 8))
        r = ttk.Frame(allf)
        r.grid(row=1, column=0, sticky="w")
        ttk.Button(r, text="설정 내보내기", width=20, command=self._export_all).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(r, text="설정 가져오기", width=20, command=self._import_all).grid(row=0, column=1)

        sync = ttk.LabelFrame(tab, text="휴대폰과 주고받기", padding=10)
        sync.grid(row=1, column=0, sticky="we", pady=(14, 0))
        ttk.Label(sync, text=("휴대폰 '말로 쓰는 키보드'의 설정 > 백업 파일로 저장 파일을 불러오면 문구와 교정 사전을 더합니다.\n"
                              "'휴대폰용 파일 저장'으로 만든 파일은 휴대폰의 백업 파일 불러오기로 읽을 수 있습니다."),
                  foreground="#5C6573", justify="left").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        row = ttk.Frame(sync)
        row.grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Button(row, text="휴대폰 백업 불러오기", width=20, command=self._import_phone).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(row, text="휴대폰용 파일 저장", width=20, command=self._export_phone).grid(row=0, column=1)

        preset = ttk.LabelFrame(tab, text="직종별 시작 세트", padding=10)
        preset.grid(row=3, column=0, sticky="we", pady=(14, 0))
        ttk.Label(preset, text=("직종에 맞는 서식·문구·막대 단추를 한 번에 넣고 의학용어를 켭니다. 같은 이름의 서식·문구는 건드리지 않고 더하기만 합니다."),
                  foreground="#5C6573", justify="left").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        r = ttk.Frame(preset)
        r.grid(row=1, column=0, columnspan=3, sticky="w")
        for c, name in enumerate(PRESETS):
            ttk.Button(r, text=name + " 세트", width=20, command=lambda n=name: self._apply_preset(n)).grid(
                row=0, column=c, padx=(0, 8))

        common = ttk.LabelFrame(tab, text="공용 문구·서식 (공유폴더)", padding=10)
        common.grid(row=2, column=0, sticky="we", pady=(14, 0))
        ttk.Label(common, text=("부서 공유폴더에 공용 문구 파일을 두고 고르면, 그 파일의 문구와 서식이 '문구' 단추에 함께 나옵니다.\n"
                                "파일은 읽기만 하며, 누가 파일을 고치면 다음에 '문구'를 열 때 바로 반영됩니다."),
                  foreground="#5C6573", justify="left").grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.shared_label = ttk.Label(common, text="", width=86)
        self.shared_label.grid(row=1, column=0, sticky="w", pady=(0, 8))
        r = ttk.Frame(common)
        r.grid(row=2, column=0, sticky="w")
        ttk.Button(r, text="공용 파일 고르기", width=20, command=self._pick_shared).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(r, text="공용 파일 끊기", width=20, command=lambda: self._set_shared("")).grid(row=0, column=1, padx=(0, 8))
        ttk.Button(r, text="공용 파일 만들기", width=20, command=self._make_shared).grid(row=0, column=2)
        self._set_shared(self.app.cfg.get("shared_path") or "", save=False)

    def _apply_preset(self, name):
        p = PRESETS.get(name)
        if not p:
            return
        if not messagebox.askyesno("직종별 시작 세트", "'%s' 세트를 넣을까요?\n\n서식 %d개 · 문구 %d개를 더하고, 막대 단추를 바꾸고, 의학용어를 켭니다."
                                   % (name, len(p["templates"]), len(p["phrases"])), parent=self):
            return
        cfg = self.app.cfg
        added = 0
        for key in ("templates", "phrases"):
            have = {str(x[0]) for x in cfg.get(key) or []}
            for title, content in p[key]:
                if title not in have:
                    cfg.setdefault(key, []).append([title, content])
                    added += 1
        cfg["bar_buttons"] = list(p["bar"])
        cfg["medical"] = True
        store.save(cfg)
        self.app.layout_bar()
        messagebox.showinfo("직종별 시작 세트", "서식·문구 %d개를 더하고 막대 단추를 바꿨습니다." % added, parent=self)
        self.destroy()
        self.app.open_settings()

    def _set_shared(self, path, save=True):
        self.app.cfg["shared_path"] = path
        self.app._shared = None
        if save:
            store.save(self.app.cfg)
        if not path:
            text = "공용 파일: 쓰지 않음"
        else:
            data = self.app.shared()
            text = "공용 파일: %s (문구 %d개, 서식 %d개)" % (path, len(data["phrases"]), len(data["templates"]))
        self.shared_label.config(text=text if len(text) <= 90 else "공용 파일: …" + text[-80:])

    def _pick_shared(self):
        path = filedialog.askopenfilename(parent=self, title="공용 문구 파일 고르기",
                                          filetypes=[("문구 파일", "*.json"), ("모든 파일", "*.*")])
        if path:
            self._set_shared(path)

    def _make_shared(self):
        path = filedialog.asksaveasfilename(parent=self, title="공용 문구 파일 만들기", defaultextension=".json",
                                            initialfile="공용문구.json", filetypes=[("문구 파일", "*.json")])
        if not path:
            return
        try:
            store.export_shared(path, self.app.cfg)
        except OSError as e:
            messagebox.showwarning("공용 문구", "만들지 못했습니다.\n%s" % e, parent=self)
            return
        messagebox.showinfo("공용 문구", "지금 PC의 문구와 서식으로 공용 파일을 만들었습니다.\n"
                            "이 파일을 부서 공유폴더에 두고, 각 PC에서 '공용 파일 고르기'로 고르세요.", parent=self)

    def _export_all(self):
        path = filedialog.asksaveasfilename(parent=self, title="설정 내보내기", defaultextension=".json",
                                            initialfile="말로쓰는키보드PC_설정.json", filetypes=[("설정 파일", "*.json")])
        if not path:
            return
        try:
            store.export_all(path, self.app.cfg)
        except OSError as e:
            messagebox.showwarning("설정 옮기기", "저장하지 못했습니다.\n%s" % e, parent=self)
            return
        messagebox.showinfo("설정 옮기기", "내보냈습니다. 다른 PC에서 '설정 가져오기'로 여세요.", parent=self)

    def _import_all(self):
        path = filedialog.askopenfilename(parent=self, title="설정 가져오기",
                                          filetypes=[("설정 파일", "*.json"), ("모든 파일", "*.*")])
        if not path:
            return
        try:
            added = store.import_all(path, self.app.cfg)
        except (OSError, ValueError) as e:
            messagebox.showwarning("설정 옮기기", "가져오지 못했습니다.\n%s" % e, parent=self)
            return
        self.app.apply_settings({})
        messagebox.showinfo("설정 옮기기", "가져왔습니다. 문구·사전·서식 등 %d개를 더했습니다." % added, parent=self)
        self.destroy()
        self.app.open_settings()

    # ── 정보 ──
    def _tab_about(self, book):
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text=" 정보 ")
        build = updater.current_build()
        ttk.Label(tab, text="말로 쓰는 키보드 PC  %s" % ("%s.%d" % (VERSION, build) if build else VERSION),
                  font=FONT_BOLD).grid(row=0, column=0, sticky="w")
        text = ("개발자 노상엽\n\n"
                "· 음성 인식은 이 PC 안에서만 이루어집니다. 음성 인식에는 인터넷을 쓰지 않습니다.\n"
                "  (새 버전 확인과 용어 팩 받기만 인터넷을 쓰며, 말한 내용은 보내지 않습니다.)\n"
                "· 음성은 저장하지 않으며, 글자로 바꾼 뒤 바로 버립니다.\n"
                "· 문구와 교정 사전, 설정은 이 PC의 사용자 폴더에만 저장됩니다.\n\n"
                "쓰는 법\n"
                "1. 글자를 넣을 프로그램에서 커서를 원하는 자리에 둡니다.\n"
                "2. 켜고 끄는 단축키를 누르고 말합니다. 말을 잠시 멈출 때마다 글자가 들어갑니다.\n"
                "3. 같은 단축키를 다시 누르면 끝납니다.\n"
                "   짧게 말할 때는 '누르고 말하기 단축키'를 누른 채 말하고 떼면 됩니다.\n\n"
                "사용한 공개 소프트웨어: sherpa-onnx (Apache-2.0), OpenAI Whisper 모델 (MIT),\n"
                "Silero VAD (MIT), ONNX Runtime (MIT), PortAudio·sounddevice (MIT), pystray (LGPL-3.0),\n"
                "맞춤법 다듬기의 낱말 빈도: wordfreq (CC BY-SA 4.0, Robyn Speer)\n"
                "질병명: 건강보험심사평가원_상병마스터 (공공데이터포털, 공공누리 제1유형)\n"
                "화자 구분: 3D-Speaker CAM++ (Apache-2.0), 한국어 빠른 인식: k2-fsa Zipformer (Apache-2.0),\n"
                   "빠른 인식: SenseVoice Small (Alibaba Group · FunASR, FunASR Model License v1.1)")
        ttk.Label(tab, text=text, justify="left").grid(row=1, column=0, sticky="w", pady=(10, 0))

        upd = ttk.LabelFrame(tab, text="새 버전", padding=10)
        upd.grid(row=2, column=0, sticky="we", pady=(14, 0))
        upd.columnconfigure(0, weight=1)
        self.upd_label = ttk.Label(upd, text=("새 버전 1.1.%d이 나왔습니다." % self.app.new_build) if self.app.new_build
                                   else "내려받기 페이지에서 최신 버전을 받을 수 있습니다.", width=52)
        self.upd_label.grid(row=0, column=0, sticky="w")
        ttk.Button(upd, text="지금 확인", width=12, command=self._check_now).grid(row=0, column=1, padx=(8, 8))
        ttk.Button(upd, text="내려받기 페이지", width=16, command=self._open_page).grid(row=0, column=2)
        self.upd_btn = ttk.Button(upd, text="업데이트 설치", width=16, command=self._install_update)
        self.upd_btn.grid(row=1, column=2, pady=(8, 0))
        ttk.Label(upd, text="음성 모델은 그대로 두고 프로그램만 받습니다 (설정·사전은 지워지지 않음).",
                  foreground="#5C6573").grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))
        if not self.app.new_build:
            self.upd_btn.state(["disabled"])

        rm = ttk.LabelFrame(tab, text="프로그램 지우기", padding=10)
        rm.grid(row=3, column=0, sticky="we", pady=(14, 0))
        rm.columnconfigure(0, weight=1)
        ttk.Label(rm, text="이 PC에서 프로그램을 지웁니다 (윈도우 '설치된 앱'에서도 가능).").grid(row=0, column=0, sticky="w")
        ttk.Button(rm, text="프로그램 지우기", width=16, command=self._uninstall).grid(row=0, column=1, sticky="e", padx=(8, 0))

    def _uninstall(self):
        import uninstall
        unins = uninstall.installed_by_setup()
        if unins:
            # 설치 프로그램으로 깐 경우: 그 제거 프로그램을 띄운다 (설정까지 지울지는 거기서 묻는다).
            if not messagebox.askyesno("프로그램 지우기", "말로 쓰는 키보드 PC를 지울까요?\n프로그램을 끈 뒤 제거 창이 열립니다.", parent=self):
                return
            import subprocess
            app = self.app
            self.destroy()
            subprocess.Popen([unins])
            app.quit()
            return
        go, remove_data = uninstall.ask(self)
        if not go:
            return
        app = self.app
        self.destroy()
        uninstall.run(remove_data)
        app.quit()

    def _install_update(self):
        build = self.app.new_build
        if not build or not getattr(sys, "frozen", False):
            return
        if not messagebox.askyesno("업데이트", "1.1.%d을 받아 설치할까요?\n받은 뒤 프로그램이 잠깐 꺼졌다가 다시 켜집니다." % build, parent=self):
            return
        self.upd_btn.state(["disabled"])
        app = self.app

        def status(text):
            app.root.after(0, lambda: self.winfo_exists() and self.upd_label.config(text=text))
            if text.startswith("새 버전을 받지 못했"):
                app.root.after(0, lambda: self.winfo_exists() and self.upd_btn.state(["!disabled"]))
        app.install_update(build, status=status, ask=False)

    def _check_now(self):
        current = updater.current_build()
        try:
            latest = updater.latest_build()
        except Exception:  # noqa: BLE001
            self.upd_label.config(text="확인하지 못했습니다 (인터넷 연결을 확인하세요).")
            return
        if current and latest > current:
            self.app.new_build = latest
            self.upd_label.config(text="새 버전 1.1.%d이 나왔습니다. '업데이트 설치'를 누르세요." % latest)
            self.upd_btn.state(["!disabled"])
        elif current:
            self.upd_label.config(text="지금 최신 버전(1.1.%d)을 쓰고 있습니다." % current)
        else:
            self.upd_label.config(text="최신 버전은 1.1.%d입니다." % latest)

    def _open_page(self):
        import webbrowser
        webbrowser.open(updater.PAGE)

    def _import_phone(self):
        path = filedialog.askopenfilename(parent=self, title="휴대폰 백업 파일 고르기",
                                          filetypes=[("백업 파일", "*.json"), ("모든 파일", "*.*")])
        if not path:
            return
        try:
            phrases, words = store.import_phone(path, self.app.cfg)
            store.save(self.app.cfg)
        except (OSError, ValueError) as e:
            messagebox.showwarning("휴대폰과 주고받기", "불러오지 못했습니다.\n%s" % e, parent=self)
            return
        messagebox.showinfo("휴대폰과 주고받기", "문구 %d개, 교정 사전 %d개를 더했습니다." % (phrases, words), parent=self)
        # 목록 탭을 새로 그리려고 설정 창을 다시 연다
        self.destroy()
        self.app.open_settings()

    def _export_phone(self):
        path = filedialog.asksaveasfilename(parent=self, title="휴대폰용 파일 저장", defaultextension=".json",
                                            initialfile="말로쓰는키보드_PC.json",
                                            filetypes=[("백업 파일", "*.json")])
        if not path:
            return
        try:
            store.export_phone(path, self.app.cfg)
        except OSError as e:
            messagebox.showwarning("휴대폰과 주고받기", "저장하지 못했습니다.\n%s" % e, parent=self)
            return
        messagebox.showinfo("휴대폰과 주고받기", "저장했습니다. 이 파일을 휴대폰으로 옮겨 '백업 파일 불러오기'로 여세요.", parent=self)
