"""화면: 항상 위에 떠 있는 작은 막대와 설정 창."""
import math
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import engine
import medterms
import store
import textproc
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

        root.title("말로 쓰는 키보드 PC")
        root.option_add("*Font", FONT)
        ttk.Style().configure(".", font=FONT)
        self._build_bar()

        self.dictation = engine.Dictation(lambda kind, value: self.events.put((kind, value)))
        self.hotkeys = winio.Hotkeys(lambda kind: self.events.put((kind, None)))
        failed = self.hotkeys.register(self.cfg["hotkey_toggle"], self.cfg["hotkey_hold"])
        if headless:
            self.ready = True
            self._show_idle()
        else:
            self._status("인식 엔진을 준비하는 중입니다…", DOT_BUSY)
            self.dictation.load(self.cfg["engine"])
            if failed:
                root.after(300, lambda: self._warn_hotkeys(failed))
        root.after(30, self._poll)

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
        if self.dictation.start(self.cfg.get("mic") or None):
            self.mode = mode
            self.btn_mic.configure(text="멈춤", bg=LIVE)

    def stop(self):
        self.btn_mic.configure(text="말하기", bg=KEY)
        self.dictation.stop()

    def _output(self, raw):
        if textproc.is_noise(raw):
            return
        out = textproc.apply(textproc.drop_repeat_tail(raw), self.cfg["dict"], self.cfg["punct"])
        if self.cfg.get("medical"):
            out = self.medpack().apply(out)
        if not out:
            return
        if self.last_out and not self.last_out[-1].isspace() and not textproc.starts_attached(out):
            out = " " + out
        self._emit(out)
        self.last_out = out
        self._flash(out)

    def _emit(self, text):
        """지금 선택된 프로그램의 커서 자리에 글자를 넣는다."""
        if self.cfg["input_mode"] == "paste":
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
            winio.type_text(text, self.cfg["newline"])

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
        self._emit(content)
        self.last_out = content
        self._flash(content)

    # ───────────────────────── 설정 창 ─────────────────────────

    def open_settings(self):
        self._close_popup()
        if self.settings is not None and self.settings.winfo_exists():
            self.settings.lift()
            self.settings.focus_force()
            return
        self.settings = SettingsWindow(self)

    def apply_settings(self, new):
        engine_changed = new["engine"] != self.cfg["engine"]
        self.cfg.update(new)
        store.save(self.cfg)
        failed = self.hotkeys.register(self.cfg["hotkey_toggle"], self.cfg["hotkey_hold"])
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
        names = {"toggle": "켜고 끄는 단축키", "hold": "누르고 말하기 단축키"}
        messagebox.showwarning(
            "말로 쓰는 키보드 PC",
            "%s를 등록하지 못했습니다.\n다른 프로그램이 이미 쓰는 단축키일 수 있습니다. 설정에서 다른 키로 바꿔 주세요."
            % ", ".join(names[f] for f in failed))

    def quit(self):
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
        ttk.Label(tab, text=("켜면 말로 쓴 글에서 의학 약어·단위를 의무기록에서 쓰는 꼴로 바꿉니다.\n"
                             "  예)  에이치티엔 디엠 → HTN DM      씨티 → CT      알오 폐렴 → R/O 폐렴\n"
                             "        혈압 120에 80 → 혈압 120/80      100밀리그램 큐디 → 100mg qd\n"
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
        ttk.Label(tab, text="말로 쓰는 키보드 PC  %s" % VERSION, font=FONT_BOLD).grid(row=0, column=0, sticky="w")
        text = ("개발자 노상엽\n\n"
                "· 음성 인식은 이 PC 안에서만 이루어집니다. 인터넷을 쓰지 않습니다.\n"
                "· 음성은 저장하지 않으며, 글자로 바꾼 뒤 바로 버립니다.\n"
                "· 문구와 교정 사전, 설정은 이 PC의 사용자 폴더에만 저장됩니다.\n\n"
                "쓰는 법\n"
                "1. 글자를 넣을 프로그램에서 커서를 원하는 자리에 둡니다.\n"
                "2. 켜고 끄는 단축키를 누르고 말합니다. 말을 잠시 멈출 때마다 글자가 들어갑니다.\n"
                "3. 같은 단축키를 다시 누르면 끝납니다.\n"
                "   짧게 말할 때는 '누르고 말하기 단축키'를 누른 채 말하고 떼면 됩니다.\n\n"
                "사용한 공개 소프트웨어: sherpa-onnx (Apache-2.0), OpenAI Whisper 모델 (MIT),\n"
                "Silero VAD (MIT), ONNX Runtime (MIT), PortAudio·sounddevice (MIT)")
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
