"""화면: 항상 위에 떠 있는 작은 막대와 설정 창."""
import math
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import engine
import grammar
import medterms
import store
import textproc
import tray
import updater
import winio

VERSION = "1.1"
FONT = ("맑은 고딕", 10)
FONT_BOLD = ("맑은 고딕", 10, "bold")
BG, FG, SUB = "#20242B", "#F1F3F6", "#A9B0BC"
KEY, KEY_HOVER, LIVE, ACCENT = "#39404B", "#4A5260", "#C62828", "#3B82F6"
DOT_IDLE, DOT_LISTEN, DOT_SPEECH, DOT_BUSY = "#6B7380", "#E25555", "#FFC83D", "#3B82F6"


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
        self.confirm = None        # 넣기 전 확인 창
        self.tray = None
        self.new_build = 0

        root.title("말로 쓰는 키보드 PC")
        root.option_add("*Font", FONT)
        ttk.Style().configure(".", font=FONT)
        self._build_bar()

        self.dictation = engine.Dictation(lambda kind, value: self.events.put((kind, value)))
        self.hotkeys = winio.Hotkeys(lambda kind: self.events.put((kind, None)))
        failed = self._register_hotkeys()
        if headless:
            self.ready = True
            self._show_idle()
        else:
            self._status("인식 엔진을 준비하는 중입니다…", DOT_BUSY)
            self.dictation.load(self.cfg["engine"])
            if failed:
                root.after(300, lambda: self._warn_hotkeys(failed))
            self.tray = tray.start(lambda action: self.events.put(("tray", action)))
            if self.cfg.get("hide_bar") and self.tray:
                root.withdraw()
            if self.cfg.get("update_check", True):
                root.after(8000, self._check_update)
        root.after(30, self._poll)

    def _register_hotkeys(self):
        return self.hotkeys.register(self.cfg["hotkey_toggle"], self.cfg["hotkey_hold"], self.cfg.get("hotkey_check"))

    # ───────────────────────── 떠 있는 막대 ─────────────────────────

    def _build_bar(self):
        root = self.root
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=BG)

        frame = tk.Frame(root, bg=BG, padx=10, pady=7)
        frame.pack()
        self.dot = tk.Canvas(frame, width=14, height=14, bg=BG, highlightthickness=0)
        self.dot_id = self.dot.create_oval(2, 2, 12, 12, fill=DOT_IDLE, outline="")
        self.dot.grid(row=0, column=0, padx=(0, 8))
        self.status = tk.Label(frame, text="", width=58, anchor="w", bg=BG, fg=FG, font=FONT)
        self.status.grid(row=0, column=1, padx=(0, 8))
        self.btn_mic = self._button(frame, "말하기", self.toggle_listen)
        self.btn_mic.grid(row=0, column=2, padx=3)
        self._button(frame, "문구", self.toggle_phrases).grid(row=0, column=3, padx=3)
        self._button(frame, "설정", self.open_settings).grid(row=0, column=4, padx=3)
        self._button(frame, "닫기", self.quit).grid(row=0, column=5, padx=3)

        for widget in (frame, self.dot, self.status):
            widget.bind("<ButtonPress-1>", self._drag_start)
            widget.bind("<B1-Motion>", self._drag_move)
            widget.bind("<ButtonRelease-1>", self._drag_end)

        root.update_idletasks()
        pos = self.cfg.get("pos")
        if not (isinstance(pos, list) and len(pos) == 2):
            pos = [(root.winfo_screenwidth() - root.winfo_reqwidth()) // 2,
                   root.winfo_screenheight() - root.winfo_reqheight() - 90]
        x = max(0, min(int(pos[0]), root.winfo_screenwidth() - 100))
        y = max(0, min(int(pos[1]), root.winfo_screenheight() - 40))
        root.geometry("+%d+%d" % (x, y))
        winio.make_noactivate(root)

    def _button(self, parent, text, command, width=7):
        label = tk.Label(parent, text=text, width=width, bg=KEY, fg=FG, font=FONT, padx=4, pady=5, cursor="hand2")
        label.bind("<Button-1>", lambda e: command())
        label.bind("<Enter>", lambda e: label.configure(bg=KEY_HOVER) if label.cget("bg") == KEY else None)
        label.bind("<Leave>", lambda e: label.configure(bg=KEY) if label.cget("bg") == KEY_HOVER else None)
        return label

    def _drag_start(self, event):
        self._drag = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def _drag_move(self, event):
        dx, dy = getattr(self, "_drag", (0, 0))
        self.root.geometry("+%d+%d" % (event.x_root - dx, event.y_root - dy))
        self._close_popup()

    def _drag_end(self, event):  # noqa: ARG002
        self.cfg["pos"] = [self.root.winfo_x(), self.root.winfo_y()]
        store.save(self.cfg)

    def _status(self, text, dot=None):
        self.status.configure(text=text)
        if dot:
            self.dot.itemconfigure(self.dot_id, fill=dot)

    def _show_idle(self):
        self.btn_mic.configure(text="말하기", bg=KEY)
        self._status("대기 중 · 켜고 끄기 %s · 누르고 말하기 %s" % (
            winio.hotkey_label(self.cfg["hotkey_toggle"]), winio.hotkey_label(self.cfg["hotkey_hold"])), DOT_IDLE)

    def _flash(self, text):
        """방금 넣은 글을 잠깐 보여 준다."""
        shown = text.replace("\n", "↵ ").strip()
        if len(shown) > 36:
            shown = "…" + shown[-35:]
        self.status.configure(text="입력함: " + shown)
        if self._flash_job:
            self.root.after_cancel(self._flash_job)
        self._flash_job = self.root.after(2500, self._after_flash)

    def _notice(self, text, ms=3000):
        """잠깐 보이는 안내."""
        self.status.configure(text=text)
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
        if self.dictation.is_listening():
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
        self.root.after(30, self._poll)

    def _handle(self, kind, value):
        if kind == "ready":
            self.ready = True
            self._show_idle()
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
        elif kind == "mic_error":
            self.mode = None
            self.btn_mic.configure(text="말하기", bg=KEY)
            self._status("마이크를 열 수 없습니다. 설정에서 마이크를 확인해 주세요", DOT_IDLE)
        elif kind == "check":
            self.check_selection()
        elif kind == "tray":
            self._tray_action(value)
        elif kind == "update":
            self.new_build = value
            self._notice("새 버전 1.1.%d이 나왔습니다 · 설정 > 정보에서 내려받기 페이지를 열 수 있습니다" % value, 9000)
            if self.tray is not None:
                try:
                    self.tray.notify("새 버전 1.1.%d이 나왔습니다. 설정 > 정보에서 내려받으세요." % value, "말로 쓰는 키보드 PC")
                except Exception:  # noqa: BLE001
                    pass
        elif kind == "slow":
            self._flash_job and self.root.after_cancel(self._flash_job)
            self._flash_job = self.root.after(6000, self._after_flash)
            self.status.configure(text="인식이 느리면 설정에서 인식 방식을 '빠름'으로 바꿔 보세요")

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
            self.mode = mode
            self.btn_mic.configure(text="멈춤", bg=LIVE)

    def stop(self):
        self.btn_mic.configure(text="말하기", bg=KEY)
        self.dictation.stop()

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
               "newline": self.cfg["newline"], "name": ""}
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
            if r[2] in ("type", "paste"):
                eff["input_mode"] = r[2]
            if r[3] in ("enter", "shift_enter"):
                eff["newline"] = r[3]
            break
        return eff

    def _output(self, raw):
        if textproc.is_noise(raw):
            return
        self._note_target()
        if self.cfg.get("voice_cmd", True) and self._command(raw):
            return
        eff = self.rule()
        out = textproc.apply(textproc.drop_repeat_tail(raw), self.cfg["dict"], self.cfg["punct"])
        if eff["medical"]:
            out = self.medpack().apply(out)
        if self.cfg.get("grammar", True):
            out = grammar.fix_text(out)[0]
        if not out:
            return
        self._put(out)

    def _put(self, out, attach=True):
        """글 조각 하나를 넣는다 (확인 창을 쓰면 확인 창으로)."""
        if self.confirm is not None or self.cfg.get("confirm"):
            self._confirm_add(out)
            return
        if attach and self.last_out and not self.last_out[-1].isspace() and not textproc.starts_attached(out):
            out = " " + out
        self._emit(out)
        self.last_out = out
        self.history = (self.history + [out])[-30:]
        self._flash(out)

    # ── 말로 고치기 ──
    CMD_UNDO = re.compile(r"^(방금|마지막|조금 전)\s*(말|거|것|문장|내용)?\s*(지워|지우기|삭제|취소|없애)\s*(줘|주세요|해 ?줘|해)?[.!]?$")
    CMD_WORD = re.compile(r"^(한\s*)?(단어|낱말)\s*(지워|삭제)\s*(줘|주세요)?[.!]?$")
    CMD_REPLACE = re.compile(r"^(.{1,20}?)\s*(을|를)\s*(.{1,30}?)\s*(으로|로)\s*(바꿔|고쳐|수정해|변경해)\s*(줘|주세요)?[.!]?$")
    CMD_PHRASE = re.compile(r"^문구\s*(.{1,20}?)\s*(넣어|입력해)?\s*(줘|주세요)?[.!]?$")

    def _command(self, raw):
        """말로 한 고치기 명령이면 처리하고 True."""
        t = raw.strip()
        if self.CMD_UNDO.match(t):
            self._undo_last()
            return True
        if self.CMD_WORD.match(t):
            if self.confirm is not None:
                body = self.confirm_text.get("1.0", "end-1c").rstrip()
                cut = body.rfind(" ")
                self._confirm_set(body[:cut + 1] if cut >= 0 else "")
            else:
                winio.send_ctrl(winio.VK_BACK)
                if self.history:
                    self.history[-1] = re.sub(r"\S+\s*$", "", self.history[-1])
            self._notice("낱말 하나를 지웠습니다")
            return True
        m = self.CMD_PHRASE.match(t)
        if m:
            content = self._find_phrase(m.group(1))
            if content is None:
                if not m.group(2):
                    return False  # '문구 …'로 시작하는 보통 문장일 수 있다
                self._notice("'%s' 문구를 찾지 못했습니다 · 설정 > 문구의 버튼 이름으로 말해 보세요" % m.group(1))
            else:
                self._put(content, attach=False)
            return True
        m = self.CMD_REPLACE.match(t)
        if m:
            # 바꿀 말을 찾지 못하면 명령이 아니라 보통 문장('일정을 다음 주로 바꿔 주세요')으로 넣는다.
            return self._replace(m.group(1).strip(), m.group(3).strip())
        return False

    def _undo_last(self):
        if self.confirm is not None:
            body = self.confirm_text.get("1.0", "end-1c")
            last = self.confirm_chunks[-1] if self.confirm_chunks else ""
            if last and body.endswith(last):
                self.confirm_chunks.pop()
                self._confirm_set(body[:-len(last)])
                self._notice("방금 말한 것을 지웠습니다")
            else:
                self._notice("지울 말을 찾지 못했습니다")
            return
        if not self.history:
            self._notice("지울 말을 찾지 못했습니다")
            return
        last = self.history.pop()
        winio.send_backspaces(len(last))
        self.last_out = self.history[-1] if self.history else ""
        self._notice("방금 말한 것을 지웠습니다")

    def _replace(self, old, new):
        """최근에 넣은 글에서 old를 new로 바꾼다 (커서가 넣은 글 끝에 그대로 있을 때)."""
        if self.confirm is not None:
            body = self.confirm_text.get("1.0", "end-1c")
            i = body.rfind(old)
            if i < 0:
                return False
            self._confirm_set(body[:i] + new + body[i + len(old):])
            self._notice("'%s' → '%s' 바꿨습니다" % (old, new))
            return True
        text = "".join(self.history)
        i = text.rfind(old)
        if i < 0:
            return False
        tail = text[i:]
        new_tail = new + tail[len(old):]
        winio.send_backspaces(len(tail))
        eff = self.rule()
        self._emit(new_tail, eff)
        self.history = [text[:i] + new_tail]
        self.last_out = self.history[0]
        self._notice("'%s' → '%s' 바꿨습니다" % (old, new))
        return True

    def _find_phrase(self, name):
        key = re.sub(r"\s", "", name)
        if not key:
            return None
        phrases = self.cfg["phrases"]
        norm = lambda s: re.sub(r"\s", "", s or "")
        for test in (lambda t, c: norm(t) == key, lambda t, c: norm(t).startswith(key),
                     lambda t, c: key in norm(t), lambda t, c: norm(c).startswith(key)):
            for title, content in phrases:
                if test(title, content):
                    return content
        return None

    # ── 넣기 전 확인 창 ──
    def _confirm_add(self, out):
        if self.confirm is None:
            self._confirm_open()
        body = self.confirm_text.get("1.0", "end-1c")
        if body and not body[-1].isspace() and not textproc.starts_attached(out):
            out = " " + out
        self.confirm_chunks.append(out)
        self.confirm_text.insert("end", out)
        self.confirm_text.see("end")

    def _confirm_set(self, body):
        self.confirm_text.delete("1.0", "end")
        self.confirm_text.insert("1.0", body)

    def _confirm_open(self):
        win = tk.Toplevel(self.root)
        win.title("넣기 전 확인")
        win.attributes("-topmost", True)
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self._confirm_close)
        body = ttk.Frame(win, padding=12)
        body.pack()
        target = self.rule()["name"] or self.target_exe or "선택된 프로그램"
        ttk.Label(body, text="넣을 곳: %s" % target, width=60).grid(row=0, column=0, columnspan=3, sticky="w")
        text = tk.Text(body, width=66, height=6, font=FONT, wrap="word", relief="solid", borderwidth=1)
        text.grid(row=1, column=0, columnspan=3, sticky="we", pady=(6, 6))
        ttk.Label(body, text="고칠 곳이 있으면 고친 뒤 '넣기'(Ctrl+Enter)를 누르세요. 계속 말하면 뒤에 이어 붙습니다.",
                  foreground="#5C6573").grid(row=2, column=0, columnspan=3, sticky="w")
        buttons = ttk.Frame(body)
        buttons.grid(row=3, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="넣기", width=10, command=self._confirm_insert).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="비우기", width=10, command=lambda: (self._confirm_set(""), self.confirm_chunks.clear())).grid(row=0, column=1, padx=4)
        ttk.Button(buttons, text="닫기", width=10, command=self._confirm_close).grid(row=0, column=2, padx=4)
        text.bind("<Control-Return>", lambda e: (self._confirm_insert(), "break")[1])
        win.update_idletasks()
        x = self.root.winfo_x() if self.root.winfo_viewable() else (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2
        y = (self.root.winfo_y() if self.root.winfo_viewable() else win.winfo_screenheight() - 120) - win.winfo_reqheight() - 40
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))
        self.confirm, self.confirm_text, self.confirm_chunks = win, text, []

    def _confirm_close(self):
        if self.confirm is not None:
            self.confirm.destroy()
        self.confirm = None

    def _confirm_insert(self):
        body = self.confirm_text.get("1.0", "end-1c")
        self._confirm_close()
        if not body.strip():
            return
        target = self.target
        self.root.after(10, lambda: winio.focus_window(target))
        self.root.after(220, lambda: self._insert_now(body))

    def _insert_now(self, body):
        attach = self.last_out and not self.last_out[-1].isspace() and not textproc.starts_attached(body)
        out = (" " + body) if attach else body
        self._emit(out)
        self.last_out = out
        self.history = (self.history + [out])[-30:]
        self._flash(out)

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

    def _restore_clip(self, old):
        self.root.clipboard_clear()
        if old is not None:
            self.root.clipboard_append(old)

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
        self.root.clipboard_clear()
        self.root.clipboard_append(fixed)
        self.root.update()
        winio.send_paste()
        self.root.after(700, lambda: self._restore_clip(old))
        self._notice("맞춤법을 %d곳 고쳤습니다 · 되돌리려면 Ctrl+Z" % max(n, 1), 4000)

    # ── 알림 영역·새 버전 ──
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
        elif action == "settings":
            self.open_settings()
        elif action == "quit":
            self.quit()

    def _check_update(self):
        current = updater.current_build()
        if not current:
            return

        def run():
            try:
                latest = updater.latest_build()
            except Exception:  # noqa: BLE001
                return
            if latest > current:
                self.events.put(("update", latest))
        threading.Thread(target=run, daemon=True).start()

    def _emit(self, text, eff=None):
        """지금 선택된 프로그램의 커서 자리에 글자를 넣는다."""
        eff = eff or self.rule()
        if eff["input_mode"] == "paste":
            try:
                old = self.root.clipboard_get()
            except tk.TclError:
                old = None
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update()
            winio.send_paste()
            if old is not None:
                self.root.after(500, lambda: (self.root.clipboard_clear(), self.root.clipboard_append(old)))
        else:
            winio.type_text(text, eff["newline"])

    # ───────────────────────── 문구 버튼 ─────────────────────────

    def medpack(self):
        """의학용어 팩 (처음 쓸 때 한 번 읽는다)."""
        if getattr(self, "_medpack", None) is None:
            self._medpack = medterms.Pack(store.data_dir())
        return self._medpack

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
        phrases = self.cfg["phrases"]
        if not phrases:
            tk.Label(pop, text="설정의 '문구'에서 자주 쓰는 문구를 등록하세요", bg=BG, fg=SUB, font=FONT).grid()
        for i, (title, content) in enumerate(phrases):
            name = (title or content).strip()
            if len(name) > 10:
                name = name[:9] + "…"
            button = self._button(pop, name, lambda c=content: self._phrase(c), width=14)
            button.grid(row=i // 3, column=i % 3, padx=3, pady=3, sticky="ew")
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
        self._put(content, attach=False)

    # ───────────────────────── 설정 창 ─────────────────────────

    def open_settings(self):
        self._close_popup()
        if self.settings is not None and self.settings.winfo_exists():
            self.settings.lift()
            self.settings.focus_force()
            return
        self.settings = SettingsWindow(self)

    def apply_settings(self, new):
        engine_changed = new.get("engine", self.cfg["engine"]) != self.cfg["engine"]
        self.cfg.update(new)
        store.save(self.cfg)
        failed = self._register_hotkeys()
        if engine_changed and not self.headless:
            self.dictation.stop()
            self.ready = False
            self._status("인식 엔진을 바꾸는 중입니다…", DOT_BUSY)
            self.dictation.load(self.cfg["engine"])
        elif not self.dictation.is_listening():
            self._show_idle()
        if failed:
            self._warn_hotkeys(failed)

    def _warn_hotkeys(self, failed):
        names = {"toggle": "켜고 끄는 단축키", "hold": "누르고 말하기 단축키", "check": "맞춤법 검사 단축키"}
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
        self._confirm_close()
        self.hotkeys.stop()
        self.dictation.stop()
        self.root.destroy()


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
    TEST_SECONDS = 5
    TEST_IDLE = "마이크를 고르고 '테스트'를 누른 뒤 5초 동안 말해 보세요.\n소리 크기와 인식된 글을 보여 줍니다."

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self._test = None
        self.title("말로 쓰는 키보드 PC 설정")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        book = ttk.Notebook(self)
        book.pack(fill="both", expand=True, padx=10, pady=10)
        self._tab_general(book)
        self._tab_extra(book)
        self._tab_apps(book)
        self._tab_list(book, "문구", "phrases", ("버튼 이름", "입력될 문구"), multiline=True,
                       hint="막대의 '문구'를 누르면 버튼으로 나옵니다. 버튼을 누르면 커서 자리에 바로 입력됩니다.")
        self._tab_list(book, "교정 사전", "dict", ("잘못 인식되는 말", "바꿀 말"), multiline=False,
                       hint="자주 틀리게 인식되는 말을 올바른 말로 자동으로 바꿉니다. 세 글자 이상이면 띄어쓰기가 달라도 찾아 바꿉니다.")
        self._tab_medical(book)
        self._tab_about(book)
        self.update_idletasks()
        x = (self.winfo_screenwidth() - self.winfo_reqwidth()) // 2
        y = (self.winfo_screenheight() - self.winfo_reqheight()) // 3
        self.geometry("+%d+%d" % (max(0, x), max(0, y)))

    # ── 일반 ──
    def _tab_general(self, book):
        cfg = self.app.cfg
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text="  일반  ")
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
        self._radio_row(tab, 2, "인식 방식", self.v_engine,
                        (("accurate", "정확 (기본)"), ("fast", "빠름")))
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
        self.test_text = ttk.Label(tab, text=self.TEST_IDLE, justify="left", wraplength=470)
        self.test_text.grid(row=8, column=1, columnspan=4, sticky="w", pady=(0, 6))

        hint = ("· 단축키는 이 프로그램이 켜져 있는 동안 다른 프로그램보다 먼저 받습니다.\n"
                "· 글자가 들어가지 않는 프로그램에서는 글자 넣는 방식을 '붙여넣기'로 바꿔 보세요.\n"
                "· 메신저처럼 Enter가 '보내기'인 곳에서는 줄바꿈 키를 'Shift+Enter'로 바꿔 쓰세요.\n"
                "· 인식 방식 '빠름'은 조금 덜 정확하지만 오래된 PC에서도 빨리 됩니다.\n"
                "· 마이크를 바꾼 뒤에는 '저장'을 눌러야 적용됩니다.")
        ttk.Label(tab, text=hint, foreground="#5C6573", justify="left").grid(
            row=9, column=0, columnspan=5, sticky="w", pady=(10, 10))

        buttons = ttk.Frame(tab)
        buttons.grid(row=10, column=0, columnspan=5, sticky="e")
        ttk.Button(buttons, text="저장", width=10, command=self._save).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="닫기", width=10, command=self.destroy).grid(row=0, column=1, padx=4)

    def _radio_row(self, tab, row, label, var, options):
        ttk.Label(tab, text=label, width=20).grid(row=row, column=0, sticky="w", pady=6)
        for c, (value, text) in enumerate(options):
            # 첫 선택지는 열 1~2, 둘째 선택지는 열 3~4: 단축키 줄의 칸과 세로로 맞는다.
            ttk.Radiobutton(tab, text=text, value=value, variable=var).grid(
                row=row, column=1 + c * 2, columnspan=2, sticky="w", pady=6)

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
        self.app.apply_settings(new)
        messagebox.showinfo("설정", "저장했습니다.", parent=self)

    # ── 마이크 테스트 ──
    def _mic_test(self):
        """고른 마이크로 5초 동안 듣고, 소리 크기와 인식된 글을 보여 준다."""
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
        self._test = {"stream": stream, "src": src, "audio": audio, "chunks": [], "peak": 0.0,
                      "start": time.time(), "result": None}
        self.test_button.configure(state="disabled")
        self._test_tick()

    def _test_tick(self):
        test = self._test
        if test is None:
            return
        level = 0.0
        try:
            while True:
                chunk = test["audio"].get_nowait()
                test["chunks"].append(chunk)
                if len(chunk):
                    level = max(level, float(abs(chunk).max()))
        except queue.Empty:
            pass
        test["peak"] = max(test["peak"], level)
        # 소리 크기를 0~100으로: -50dB 이하는 0, 0dB는 100.
        self.meter.configure(value=max(0.0, min(100.0, (20 * math.log10(level + 1e-6) + 50) * 2)))
        left = self.TEST_SECONDS - (time.time() - test["start"])
        if left > 0:
            self.test_text.configure(text="지금 말해 보세요… %d초 남음\n막대가 움직이면 이 마이크로 소리가 들어오는 것입니다." % math.ceil(left))
            self.after(50, self._test_tick)
            return
        self._close_test_stream()
        self.meter.configure(value=0)
        if test["peak"] < 0.02:
            self._test_done("소리가 거의 들리지 않습니다.\n다른 마이크를 골라 다시 테스트해 보세요.")
            return
        rec = self.app.dictation.rec
        if rec is None or not test["chunks"]:
            self._test_done("소리가 들립니다. 이 마이크를 쓰려면 '저장'을 누르세요.\n(인식 엔진을 준비하는 중이라 글자 확인은 건너뛰었습니다.)")
            return
        self.test_text.configure(text="소리가 들립니다.\n글자로 바꾸는 중…")

        def work():
            try:
                import numpy as np
                samples = engine.resample(np.concatenate(test["chunks"]), test["src"])
                parts = [engine.recognize(rec, seg) for seg in engine.split_speech(engine.new_vad(), samples)]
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
        if test["result"]:
            shown = test["result"] if len(test["result"]) <= 60 else test["result"][:59] + "…"
            self._test_done("소리가 들립니다. 이 마이크를 쓰려면 '저장'을 누르세요.\n인식된 글: %s" % shown)
        else:
            self._test_done("소리는 들리지만 말을 알아듣지 못했습니다.\n마이크에 조금 더 가까이 대고 다시 테스트해 보세요.")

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
        book.add(tab, text="  %s  " % title)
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
        book.add(tab, text="  편의 기능  ")
        for col in (1, 2, 3):
            tab.columnconfigure(col, minsize=84)
        tab.columnconfigure(4, minsize=150)

        self.v_confirm = tk.BooleanVar(value=bool(cfg.get("confirm")))
        self.v_grammar = tk.BooleanVar(value=bool(cfg.get("grammar", True)))
        self.v_cmd = tk.BooleanVar(value=bool(cfg.get("voice_cmd", True)))
        self.v_auto = tk.BooleanVar(value=winio.get_autostart())
        self.v_hide = tk.BooleanVar(value=bool(cfg.get("hide_bar")))
        self.v_update = tk.BooleanVar(value=bool(cfg.get("update_check", True)))
        rows = [
            ("넣기 전 확인", self.v_confirm, "말한 글을 바로 넣지 않고 확인 창에서 보고 고친 뒤 넣기"),
            ("맞춤법 다듬기", self.v_grammar, "됬→됐, 할께→할게, 학생와→학생과, 할수있다→할 수 있다처럼 고쳐서 넣기"),
            ("말로 고치기", self.v_cmd, "'방금 거 지워', '한 단어 지워', '○○를 △△로 바꿔', '문구 ○○'를 명령으로 알아듣기"),
            ("자동 실행", self.v_auto, "윈도우를 켤 때 이 프로그램을 자동으로 실행"),
            ("막대 숨기기", self.v_hide, "화면의 막대를 숨기고 알림 영역(시계 옆) 아이콘으로만 쓰기"),
            ("새 버전 알림", self.v_update, "새 버전이 나오면 알려 주기 (인터넷이 막힌 PC에서는 조용히 넘어갑니다)"),
        ]
        for r, (label, var, text) in enumerate(rows):
            ttk.Label(tab, text=label, width=20).grid(row=r, column=0, sticky="w", pady=6)
            ttk.Checkbutton(tab, text=text, variable=var).grid(row=r, column=1, columnspan=4, sticky="w", pady=6)

        r = len(rows)
        ttk.Label(tab, text="맞춤법 검사 단축키", width=20).grid(row=r, column=0, sticky="w", pady=6)
        hk = cfg.get("hotkey_check") or {"mods": ["ctrl", "alt"], "key": "K"}
        self.chk_vars = {}
        for c, (mod, name) in enumerate((("ctrl", "Ctrl"), ("alt", "Alt"), ("shift", "Shift"))):
            self.chk_vars[mod] = tk.BooleanVar(value=mod in hk["mods"])
            ttk.Checkbutton(tab, text=name, variable=self.chk_vars[mod]).grid(row=r, column=c + 1, sticky="w", pady=6)
        self.chk_combo = ttk.Combobox(tab, values=winio.KEY_NAMES, state="readonly", width=14)
        self.chk_combo.set(hk["key"])
        self.chk_combo.grid(row=r, column=4, sticky="w", pady=6)

        hint = ("· 맞춤법 검사 단축키: 한글·메모장·메일 등에서 고칠 글을 마우스로 고른 뒤 누르면, 맞춤법을 다듬어 그 자리에 바꿔 넣습니다.\n"
                "  되돌리려면 그 프로그램에서 Ctrl+Z를 누르세요.\n"
                "· 말로 고치기는 이번에 말로 넣은 글 안에서만 됩니다. 커서를 옮긴 뒤에는 쓰지 마세요.\n"
                "· '문구 인사'처럼 말하면 '문구' 탭에서 버튼 이름이 '인사'인 문구를 넣습니다.\n"
                "· 막대를 숨겨도 단축키는 그대로 듣습니다. 알림 영역 아이콘을 누르면 말하기를 켜고 끕니다.")
        ttk.Label(tab, text=hint, foreground="#5C6573", justify="left").grid(
            row=r + 1, column=0, columnspan=5, sticky="w", pady=(10, 10))
        buttons = ttk.Frame(tab)
        buttons.grid(row=r + 2, column=0, columnspan=5, sticky="e")
        ttk.Button(buttons, text="저장", width=10, command=self._save_extra).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="닫기", width=10, command=self.destroy).grid(row=0, column=1, padx=4)

    def _save_extra(self):
        check = {"mods": [m for m in ("ctrl", "alt", "shift") if self.chk_vars[m].get()], "key": self.chk_combo.get()}
        cfg = self.app.cfg
        if check in (cfg["hotkey_toggle"], cfg["hotkey_hold"]):
            messagebox.showwarning("설정", "맞춤법 검사 단축키를 다른 두 단축키와 다르게 정해 주세요.", parent=self)
            return
        if not check["mods"]:
            messagebox.showwarning("설정", "맞춤법 검사 단축키에는 Ctrl·Alt·Shift 가운데 하나 이상을 골라 주세요.", parent=self)
            return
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
               "update_check": bool(self.v_update.get()), "hotkey_check": check}
        self.app.apply_settings(new)
        self.app.set_bar_visible(not new["hide_bar"])
        if new["hide_bar"] and self.app.tray is None:
            note += "\n알림 영역 아이콘을 만들 수 없어 막대는 그대로 둡니다."
        messagebox.showinfo("설정", "저장했습니다." + note, parent=self)

    # ── 프로그램별 자동 설정 ──
    APP_CHOICES = {
        "medical": (("", "그대로"), ("on", "켜기"), ("off", "끄기")),
        "input": (("", "그대로"), ("type", "직접 입력"), ("paste", "붙여넣기")),
        "newline": (("", "그대로"), ("enter", "Enter"), ("shift_enter", "Shift+Enter")),
    }

    def _tab_apps(self, book):
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text="  프로그램별  ")
        ttk.Label(tab, text=("글자를 넣는 프로그램에 따라 설정을 자동으로 바꿉니다. 예: 전자의무기록 프로그램에서는 의학용어 켜기,\n"
                             "메신저에서는 줄바꿈 키 Shift+Enter. 프로그램은 실행 파일 이름이나 창 제목에 들어간 말로 찾습니다."),
                  foreground="#5C6573", justify="left").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        tree = ttk.Treeview(tab, columns=("a", "b", "c", "d"), show="headings", height=10, selectmode="browse")
        for col, head, width in (("a", "프로그램", 230), ("b", "의학용어", 110), ("c", "글자 넣는 방식", 120), ("d", "줄바꿈 키", 120)):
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
                tree.insert("", "end", iid=str(i), values=(r[0], label("medical", r[1]), label("input", r[2]), label("newline", r[3])))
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
        for r, (kind, head) in enumerate((("medical", "의학용어"), ("input", "글자 넣는 방식"), ("newline", "줄바꿈 키")), start=2):
            ttk.Label(body, text=head, width=16).grid(row=r, column=0, sticky="w", pady=6)
            combo = ttk.Combobox(body, values=[t for _v, t in self.APP_CHOICES[kind]], state="readonly", width=14)
            combo.grid(row=r, column=1, sticky="w", pady=6)
            combos[kind] = combo
        values = rule or ["", "", "", ""]
        name.set(values[0])
        for kind, value in zip(("medical", "input", "newline"), values[1:]):
            combos[kind].set(dict(self.APP_CHOICES[kind]).get(value, "그대로"))

        def save():
            key = name.get().strip()
            if not key:
                messagebox.showwarning("입력", "'프로그램'을 적어 주세요.", parent=win)
                return
            back = lambda kind: {t: v for v, t in self.APP_CHOICES[kind]}[combos[kind].get()]
            win.destroy()
            on_save([key, back("medical"), back("input"), back("newline")])

        buttons = ttk.Frame(body)
        buttons.grid(row=5, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(buttons, text="저장", width=10, command=save).grid(row=0, column=0, padx=4)
        ttk.Button(buttons, text="취소", width=10, command=win.destroy).grid(row=0, column=1, padx=4)
        name.focus_set()

    # ── 의학용어 ──
    def _tab_medical(self, book):
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text="  의학용어  ")
        self.v_medical = tk.BooleanVar(value=bool(self.app.cfg.get("medical")))

        def toggle():
            self.app.cfg["medical"] = bool(self.v_medical.get())
            store.save(self.app.cfg)

        ttk.Checkbutton(tab, text="의학용어 모드 (의무기록용)", variable=self.v_medical, command=toggle).grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(tab, text=("켜면 말로 쓴 글에서 의학 약어를 아래 표처럼 의무기록에서 쓰는 꼴로 바꿉니다.\n"
                             "숫자·단위도 바꿉니다: 혈압 120에 80 → 120/80, 100밀리그램 → 100mg, 36.8도 → 36.8℃\n"
                             "용어 팩은 프로그램에 들어 있어 인터넷 없이 쓰고, 바꾸고 싶은 말은 '교정 사전'에 더하면 됩니다."),
                  foreground="#5C6573", justify="left").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(6, 10))

        pack = self.app.medpack()
        self.med_info = ttk.Label(tab, text="", width=34)
        self.med_info.grid(row=2, column=0, sticky="w")
        ttk.Button(tab, text="최신 용어 팩 받기", width=18, command=self._update_medical).grid(row=2, column=1, sticky="e", padx=4)
        ttk.Button(tab, text="의무기록 문구 넣기", width=18, command=self._add_record_phrases).grid(row=2, column=2, sticky="e", padx=4)

        tree = ttk.Treeview(tab, columns=("a", "b"), show="headings", height=10, selectmode="none")
        tree.heading("a", text="들리는 말")
        tree.heading("b", text="바뀌는 말")
        tree.column("a", width=380, anchor="w")
        tree.column("b", width=200, anchor="w")
        tree.grid(row=3, column=0, columnspan=3, sticky="nsew", pady=(10, 0))
        self.med_tree = tree
        self._fill_medical(pack)

    def _fill_medical(self, pack):
        self.med_info.config(text="용어 팩: %s · 약어 %d개" % (pack.version, pack.count()))
        self.med_tree.delete(*self.med_tree.get_children())
        for spoken, abbr in pack.abbr:
            self.med_tree.insert("", "end", values=(spoken.replace("|", ", "), abbr))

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

    # ── 정보 ──
    def _tab_about(self, book):
        tab = ttk.Frame(book, padding=16)
        book.add(tab, text="  정보  ")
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
                "맞춤법 다듬기의 낱말 빈도: wordfreq (CC BY-SA 4.0, Robyn Speer)")
        ttk.Label(tab, text=text, justify="left").grid(row=1, column=0, sticky="w", pady=(10, 0))

        sync = ttk.LabelFrame(tab, text="휴대폰과 주고받기", padding=10)
        sync.grid(row=2, column=0, sticky="we", pady=(14, 0))
        ttk.Label(sync, text=("휴대폰 '말로 쓰는 키보드'의 설정 > 백업 파일로 저장 파일을 불러오면 문구와 교정 사전을 더합니다.\n"
                              "'휴대폰용 파일 저장'으로 만든 파일은 휴대폰의 백업 파일 불러오기로 읽을 수 있습니다."),
                  foreground="#5C6573", justify="left").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        row = ttk.Frame(sync)
        row.grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Button(row, text="휴대폰 백업 불러오기", width=20, command=self._import_phone).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(row, text="휴대폰용 파일 저장", width=20, command=self._export_phone).grid(row=0, column=1)

        upd = ttk.LabelFrame(tab, text="새 버전", padding=10)
        upd.grid(row=3, column=0, sticky="we", pady=(14, 0))
        self.upd_label = ttk.Label(upd, text=("새 버전 1.1.%d이 나왔습니다." % self.app.new_build) if self.app.new_build
                                   else "내려받기 페이지에서 최신 버전을 받을 수 있습니다.", width=52)
        self.upd_label.grid(row=0, column=0, sticky="w")
        ttk.Button(upd, text="지금 확인", width=12, command=self._check_now).grid(row=0, column=1, padx=(8, 8))
        ttk.Button(upd, text="내려받기 페이지", width=16, command=self._open_page).grid(row=0, column=2)

    def _check_now(self):
        current = updater.current_build()
        try:
            latest = updater.latest_build()
        except Exception:  # noqa: BLE001
            self.upd_label.config(text="확인하지 못했습니다 (인터넷 연결을 확인하세요).")
            return
        if current and latest > current:
            self.app.new_build = latest
            self.upd_label.config(text="새 버전 1.1.%d이 나왔습니다. 내려받기 페이지에서 받으세요." % latest)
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
