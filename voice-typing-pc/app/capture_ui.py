"""📷 글자 읽어 넣기 창: 화면 일부·붙여 넣은 그림·그림 파일·웹캠 사진의 글자를 읽어 커서 자리에 넣는다."""
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import ocr

FONT = ("맑은 고딕", 10)
HINT = "#5C6573"


class RegionPicker:
    """화면 전체를 찍어 흐리게 깔고, 끌어서 고른 곳만 잘라 돌려준다. Esc나 오른쪽 단추는 취소."""

    def __init__(self, root, done):
        from PIL import ImageEnhance, ImageTk
        self.done = done
        self.img, ox, oy = ocr.grab_screen()
        self.origin = (ox, oy)
        w, h = self.img.size
        dim = ImageEnhance.Brightness(self.img).enhance(0.55)
        self.win = win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.geometry("%dx%d+%d+%d" % (w, h, ox, oy))
        self.photo = ImageTk.PhotoImage(dim)
        self.cv = cv = tk.Canvas(win, width=w, height=h, highlightthickness=0, cursor="crosshair")
        cv.pack()
        cv.create_image(0, 0, image=self.photo, anchor="nw")
        cx = -ox + root.winfo_screenwidth() // 2       # 주 모니터 가운데 위쪽에 안내를 띄운다
        cv.create_text(cx, -oy + 40, text="읽을 곳을 끌어서 고르세요 · 취소는 Esc",
                       fill="white", font=("맑은 고딕", 16, "bold"))
        self.rect = None
        self.start = None
        cv.bind("<ButtonPress-1>", self._down)
        cv.bind("<B1-Motion>", self._move)
        cv.bind("<ButtonRelease-1>", self._up)
        cv.bind("<ButtonPress-3>", lambda e: self._cancel())
        win.bind("<Escape>", lambda e: self._cancel())
        win.focus_force()

    def _down(self, e):
        self.start = (e.x, e.y)
        if self.rect:
            self.cv.delete(self.rect)
        self.rect = self.cv.create_rectangle(e.x, e.y, e.x, e.y, outline="#22C55E", width=2)

    def _move(self, e):
        if self.start:
            self.cv.coords(self.rect, self.start[0], self.start[1], e.x, e.y)

    def _up(self, e):
        if not self.start:
            return
        x1, y1 = self.start
        x0, x1 = sorted((x1, e.x))
        y0, y1 = sorted((y1, e.y))
        self.win.destroy()
        if x1 - x0 < 8 or y1 - y0 < 8:
            self.done(None, None)
            return
        ox, oy = self.origin
        self.done(self.img.crop((x0, y0, x1, y1)), (x0 + ox, y0 + oy, x1 + ox, y1 + oy))

    def _cancel(self):
        self.win.destroy()
        self.done(None, None)


class CaptureWindow:
    def __init__(self, app):
        self.app = app
        self.busy = False
        self.cam_since = None
        win = tk.Toplevel(app.root)
        win.title("글자 읽어 넣기")
        win.attributes("-topmost", True)
        win.protocol("WM_DELETE_WINDOW", self.close)
        self.win = win
        body = ttk.Frame(win, padding=12)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)

        top = ttk.Frame(body)
        top.grid(row=0, column=0, columnspan=2, sticky="we")
        for i in range(5):
            top.columnconfigure(i, weight=1, uniform="src")
        ttk.Button(top, text="🖵 화면에서 고르기", command=self.pick_region).grid(row=0, column=0, sticky="we", padx=(0, 4))
        ttk.Button(top, text="📋 붙여 넣기", command=self.paste).grid(row=0, column=1, sticky="we", padx=4)
        ttk.Button(top, text="🖼 그림 열기", command=self.open_file).grid(row=0, column=2, sticky="we", padx=4)
        ttk.Button(top, text="📷 웹캠으로 찍기", command=self.camera).grid(row=0, column=3, sticky="we", padx=4)
        self.again_btn = ttk.Button(top, text="↻ 같은 자리", command=self.read_again)
        self.again_btn.grid(row=0, column=4, sticky="we", padx=(4, 0))
        if not app.cfg.get("ocr_region"):
            self.again_btn.state(["disabled"])

        self.status = ttk.Label(body, foreground=HINT, wraplength=560, justify="left",
                                text="화면에서 고르거나, Win+Shift+S로 잘라 둔 그림을 Ctrl+V로 붙여 넣으세요. "
                                     "그림은 PC 밖으로 나가지 않습니다.")
        self.status.grid(row=1, column=0, columnspan=2, sticky="we", pady=(10, 6))

        opt = ttk.Frame(body)
        opt.grid(row=2, column=0, columnspan=2, sticky="we")
        opt.columnconfigure(0, weight=1, uniform="opt")
        opt.columnconfigure(1, weight=1, uniform="opt")
        self.v_join = tk.BooleanVar(value=bool(app.cfg.get("ocr_join", True)))
        self.v_table = tk.BooleanVar(value=bool(app.cfg.get("ocr_table", False)))
        self.v_fix = tk.BooleanVar(value=bool(app.cfg.get("ocr_fix", True)))
        self.v_add = tk.BooleanVar(value=False)
        ttk.Checkbutton(opt, text="줄바꿈을 합쳐 문장으로 잇기", variable=self.v_join,
                        command=self._rejoin).grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(opt, text="표로 읽기 (칸을 탭으로 나눔)", variable=self.v_table,
                        command=self._rejoin).grid(row=0, column=1, sticky="w")
        ttk.Checkbutton(opt, text="의학용어·약 이름·교정 사전 적용", variable=self.v_fix,
                        command=self._rejoin).grid(row=1, column=0, sticky="w")
        ttk.Checkbutton(opt, text="읽은 글을 아래에 이어 붙이기", variable=self.v_add).grid(row=1, column=1, sticky="w")

        self.text = tk.Text(body, width=70, height=14, font=FONT, wrap="word", undo=True)
        self.text.grid(row=3, column=0, sticky="nsew")
        sb = ttk.Scrollbar(body, orient="vertical", command=self.text.yview)
        sb.grid(row=3, column=1, sticky="ns")
        self.text.configure(yscrollcommand=sb.set)

        foot = ttk.Frame(body)
        foot.grid(row=4, column=0, columnspan=2, sticky="we", pady=(10, 0))
        foot.columnconfigure(0, weight=1)
        self.ko_btn = ttk.Button(foot, text="한국어 글자 인식 설치", command=self.install_ko)
        ttk.Button(foot, text="넣기", width=10, command=self.insert).grid(row=0, column=1, padx=4)
        ttk.Button(foot, text="복사", width=10, command=self.copy).grid(row=0, column=2, padx=4)
        ttk.Button(foot, text="닫기", width=10, command=self.close).grid(row=0, column=3, padx=(4, 0))

        self.lines = []
        win.bind("<Control-v>", lambda e: self._ctrl_v(e))
        win.bind("<Control-Return>", lambda e: self.insert())
        win.bind("<Escape>", lambda e: self.close())
        self._place()

    # ── 창 ──
    def _place(self):
        win, root = self.win, self.app.root
        win.update_idletasks()
        x = root.winfo_x() if root.winfo_viewable() else (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2
        y = (root.winfo_y() if root.winfo_viewable() else win.winfo_screenheight() - 120) - win.winfo_reqheight() - 40
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))

    def show(self):
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()

    def _save_opts(self):
        self.app.cfg["ocr_join"] = bool(self.v_join.get())
        self.app.cfg["ocr_table"] = bool(self.v_table.get())
        self.app.cfg["ocr_fix"] = bool(self.v_fix.get())

    def close(self):
        self.cam_since = None
        self._save_opts()
        self.app.capture_win = None
        self.win.destroy()

    def _say(self, text):
        self.status.configure(text=text)

    # ── 그림 가져오기 ──
    def pick_region(self):
        if self.busy:
            return
        root = self.app.root
        bar_shown = root.winfo_viewable()
        self.win.withdraw()
        if bar_shown:
            root.withdraw()

        def go():
            def done(img, box):
                if bar_shown:
                    root.deiconify()
                self.show()
                if img is None:
                    self._say("고르기를 취소했습니다.")
                else:
                    self.app.cfg["ocr_region"] = list(box)
                    self.again_btn.state(["!disabled"])
                    self.read(img)
            try:
                RegionPicker(root, done)
            except Exception as e:  # noqa: BLE001
                done(None, None)
                self._say("화면을 찍지 못했습니다: %s" % e)
        root.after(250, go)

    def read_again(self):
        """마지막에 고른 화면 영역을 다시 찍어 읽는다."""
        box = self.app.cfg.get("ocr_region")
        if not box:
            self._say("아직 화면에서 고른 곳이 없습니다. '화면에서 고르기'를 먼저 쓰세요.")
            return
        self.win.withdraw()

        def go():
            try:
                img = ocr.grab_box(box)
            except Exception as e:  # noqa: BLE001
                self.show()
                self._say("화면을 찍지 못했습니다: %s" % e)
                return
            self.show()
            self.read(img)
        self.win.after(200, go)

    def _ctrl_v(self, e):
        # 글 칸에 글자를 붙여 넣는 중이면 그대로 두고, 클립보드에 그림이 있을 때만 읽는다.
        img = None
        try:
            img = ocr.from_clipboard()
        except Exception:  # noqa: BLE001
            img = None
        if img is None:
            return None
        self.read(img)
        return "break"

    def paste(self):
        try:
            img = ocr.from_clipboard()
        except Exception:  # noqa: BLE001
            img = None
        if img is None:
            self._say("클립보드에 그림이 없습니다. Win+Shift+S로 읽을 곳을 잘라 둔 뒤 다시 누르세요.")
            return
        self.read(img)

    def open_file(self):
        path = filedialog.askopenfilename(parent=self.win, title="글자를 읽을 그림",
                                          filetypes=[("그림", "*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp"),
                                                     ("모든 파일", "*.*")])
        if path:
            self.read_path(path)

    def read_path(self, path):
        from PIL import Image
        try:
            img = Image.open(path)
            img.load()
        except (OSError, ValueError) as e:
            self._say("그림을 열 수 없습니다: %s" % e)
            return
        self.read(img)

    def camera(self):
        try:
            self.cam_since = ocr.open_camera()
        except OSError:
            self._say("윈도우 '카메라' 앱을 열 수 없습니다. 웹캠이 없거나 카메라 앱이 지워졌을 수 있습니다.")
            return
        self._say("카메라 앱에서 사진을 찍으면 자동으로 가져와 읽습니다. (2분 동안 기다립니다)")
        self._watch_camera(time.time() + 120)

    def _watch_camera(self, until):
        if self.cam_since is None:
            return
        p = ocr.newest_photo(self.cam_since)
        if p:
            self.cam_since = None
            self.win.after(800, lambda: (self.show(), self.read_path(p)))   # 저장이 끝나기를 잠깐 기다린다
            return
        if time.time() > until:
            self.cam_since = None
            self._say("새 사진이 없어 기다리기를 멈췄습니다. 찍은 사진은 '그림 열기'로 고를 수 있습니다.")
            return
        self.win.after(700, lambda: self._watch_camera(until))

    # ── 읽기 ──
    def read(self, img):
        if self.busy:
            return
        self.busy = True
        self._say("글자를 읽는 중…")

        def work():
            try:
                lines, lang, langs = ocr.recognize(img, "ko")
                res = (lines, lang, langs, None)
            except Exception as e:  # noqa: BLE001
                res = ([], "", [], str(e))
            self.app.root.after(0, lambda: self._done(*res))
        threading.Thread(target=work, daemon=True).start()

    def _done(self, lines, lang, langs, err):
        self.busy = False
        if not self.win.winfo_exists():
            return
        no_ko = bool(langs) and not any(str(l).lower().startswith("ko") for l in langs)
        if no_ko:
            self.ko_btn.grid(row=0, column=0, sticky="w")
        if err:
            self._say(err + (" 아래 '한국어 글자 인식 설치'를 눌러 설치할 수 있습니다." if no_ko else ""))
            return
        new = self._format(lines)
        if not new.strip():
            self._say("글자를 찾지 못했습니다. 글자가 또렷하게 크게 보이도록 다시 골라 보세요.")
            return
        if self.v_add.get():
            self.lines = self.lines + [dict(l, y=float(l.get("y", 0)) + 100000 * (len(self.lines) + 1)) for l in lines]
            cur = self.text.get("1.0", "end").rstrip()
            self.text.delete("1.0", "end")
            self.text.insert("1.0", (cur + "\n" + new) if cur else new)
        else:
            self.lines = list(lines)
            self.text.delete("1.0", "end")
            self.text.insert("1.0", new)
        msg = "읽었습니다. 틀린 곳을 고친 뒤 '넣기'를 누르세요 (Ctrl+Enter)."
        if no_ko:
            msg = ("이 PC에는 한국어 글자 인식이 없어 '%s'로 읽었습니다. 한글을 읽으려면 아래 단추로 설치하세요." % lang)
        self._say(msg)
        self.text.focus_set()

    def _format(self, lines):
        self._save_opts()
        return self.app.format_read(lines)

    def _rejoin(self):
        self._save_opts()
        if self.lines and not self.v_add.get():
            self.text.delete("1.0", "end")
            self.text.insert("1.0", self._format(self.lines))

    # ── 내보내기 ──
    def copy(self):
        t = self.text.get("1.0", "end").rstrip("\n")
        self.app._clip_put(t)
        self._say("복사했습니다.")

    def insert(self):
        t = self.text.get("1.0", "end").rstrip("\n")
        if not t.strip():
            self._say("넣을 글이 없습니다.")
            return "break"
        self.app.put_captured(t)
        self.close()
        return "break"

    def install_ko(self):
        if not messagebox.askyesno(
                "한국어 글자 인식 설치",
                "윈도우에 한국어 글자 인식 기능을 설치합니다.\n관리자 권한을 묻는 창이 뜨면 '예'를 누르세요.\n"
                "병원 PC라 권한이 없으면 전산팀에 'Language.OCR ko-KR 기능 설치'를 요청하세요.\n\n계속할까요?",
                parent=self.win):
            return
        if not ocr.install_korean():
            self._say("설치를 시작하지 못했습니다. 관리자 권한이 필요합니다.")
        else:
            self._say("설치 창에서 '끝났습니다'가 나오면 다시 읽어 보세요.")
