"""카메라 입력 창: 손짓 명령 / 종이 문구판 / 종이 키보드(시험판). 카메라는 앱이 돌리고 이 창은 설정과 미리보기만 한다."""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import camin

HINT = "#5C6573"
PREV_W, PREV_H = 480, 270
AWAY_CHOICES = (("끔", 0), ("10초", 10), ("20초", 20), ("30초", 30), ("1분", 60))
CMD_KEYS = list(camin.COMMAND_NAMES)


class CameraWindow:
    def __init__(self, app):
        self.app = app
        self.photo = None
        self.pw, self.ph = PREV_W, PREV_H
        cfg = app.cfg
        win = tk.Toplevel(app.root)
        win.title("카메라 입력")
        win.attributes("-topmost", True)
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", self.close)
        self.win = win
        body = ttk.Frame(win, padding=12)
        body.pack()
        body.columnconfigure(1, weight=1)

        ttk.Label(body, text="방식").grid(row=0, column=0, sticky="w")
        modes = ttk.Frame(body)
        modes.grid(row=0, column=1, sticky="w")
        self.v_mode = tk.StringVar(value=cfg.get("cam_mode", "gesture"))
        for i, (val, text) in enumerate((("gesture", "손짓 명령"), ("board", "종이 문구판"), ("paper", "종이 키보드 (시험판)"))):
            ttk.Radiobutton(modes, text=text, value=val, variable=self.v_mode, command=self._mode_changed).pack(
                side="left", padx=(0 if i == 0 else 16, 0))

        ttk.Label(body, text="카메라").grid(row=1, column=0, sticky="w", pady=(8, 0))
        row = ttk.Frame(body)
        row.grid(row=1, column=1, sticky="we", pady=(8, 0))
        self.v_cam = tk.StringVar(value=str(cfg.get("cam_index", 0)))
        ttk.Combobox(row, textvariable=self.v_cam, values=["0", "1", "2", "3"], width=4, state="readonly").pack(side="left")
        ttk.Label(row, text="번 (노트북 내장 카메라는 보통 0번)", foreground=HINT).pack(side="left", padx=(6, 0))
        self.btn = ttk.Button(row, text="시작", width=10, command=self.toggle)
        self.btn.pack(side="right")

        self.canvas = tk.Canvas(body, width=PREV_W, height=PREV_H, bg="#20242B", highlightthickness=0)
        self.canvas.grid(row=2, column=0, columnspan=2, pady=(10, 4))
        self.note = ttk.Label(body, text="", foreground=HINT)
        self.note.grid(row=3, column=0, columnspan=2, sticky="w")

        self.help = ttk.Frame(body)
        self.help.grid(row=4, column=0, columnspan=2, sticky="we", pady=(8, 0))

        foot = ttk.Frame(body)
        foot.grid(row=5, column=0, columnspan=2, sticky="we", pady=(10, 0))
        foot.columnconfigure(0, weight=1)
        checks = ttk.Frame(foot)
        checks.grid(row=0, column=0, sticky="w")
        self.v_prev = tk.BooleanVar(value=True)
        ttk.Checkbutton(checks, text="카메라 화면 보이기", variable=self.v_prev, command=self._prev_changed).pack(anchor="w")
        self.v_auto = tk.BooleanVar(value=bool(cfg.get("cam_autostart", False)))
        ttk.Checkbutton(checks, text="프로그램을 켤 때 같이 시작", variable=self.v_auto, command=self._save).pack(anchor="w")
        self.sheet_btn = ttk.Button(foot, text="인쇄 파일 만들기", command=self.save_sheet)
        self.sheet_btn.grid(row=0, column=1, padx=4, sticky="s")
        ttk.Button(foot, text="닫기", width=10, command=self.close).grid(row=0, column=2, padx=(4, 0), sticky="s")
        self._mode_changed()
        self._refresh_state()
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
        self._refresh_state()

    def close(self):
        self._save()
        if self.app.cam is not None:
            self.app.cam.preview = False
        self.app.camera_win = None
        self.win.destroy()

    def _refresh_state(self):
        running = self.app.cam_running()
        self.btn.configure(text="멈춤" if running else "시작")
        if running and self.app.cam is not None:
            self.app.cam.preview = bool(self.v_prev.get())
        if not running:
            self.canvas.delete("all")
            self.canvas.create_text(self.pw // 2, self.ph // 2, text="'시작'을 누르면 카메라 화면이 여기에 나옵니다",
                                    fill="#A9B0BC", font=("맑은 고딕", 10))

    def _save(self):
        cfg = self.app.cfg
        cfg["cam_mode"] = self.v_mode.get()
        cfg["cam_index"] = int(self.v_cam.get())
        cfg["cam_autostart"] = bool(self.v_auto.get())
        if hasattr(self, "v_cmds"):
            cfg["gesture_map"] = {g: CMD_KEYS[[camin.COMMAND_NAMES[k] for k in CMD_KEYS].index(v.get())]
                                  for g, v in self.v_cmds.items()}
            cfg["gesture_hold"] = round(float(self.v_hold.get()), 1)
            cfg["cam_away"] = dict(AWAY_CHOICES).get(self.v_away.get(), 0)
            cfg["cam_away_resume"] = bool(self.v_resume.get())
        self.app.cam_settings_changed()

    # ── 방식별 설정 ──
    def _mode_changed(self):
        for w in self.help.winfo_children():
            w.destroy()
        cfg = self.app.cfg
        mode = self.v_mode.get()
        h = self.help
        if not self.app.cam_running():
            self.note.configure(text="")
        # 손짓 설정이 길어서, 그때는 카메라 화면을 줄여 작은 모니터에서도 창이 다 보이게 한다
        self.pw, self.ph = (320, 180) if mode == "gesture" else (PREV_W, PREV_H)
        self.canvas.configure(width=self.pw, height=self.ph)
        h.columnconfigure(0, minsize=150)
        h.columnconfigure(1, weight=1)
        if mode == "gesture":
            ttk.Label(h, text="손짓", font=("맑은 고딕", 10, "bold")).grid(row=0, column=0, sticky="w")
            ttk.Label(h, text="하는 일", font=("맑은 고딕", 10, "bold")).grid(row=0, column=1, sticky="w")
            mapping = camin.gesture_map(cfg.get("gesture_map"))
            names = [camin.COMMAND_NAMES[k] for k in CMD_KEYS]
            self.v_cmds = {}
            for i, (g, (label, _d)) in enumerate(camin.GESTURES.items(), 1):
                ttk.Label(h, text=label).grid(row=i, column=0, sticky="w", pady=0)
                v = tk.StringVar(value=camin.COMMAND_NAMES[mapping[g]])
                cb = ttk.Combobox(h, textvariable=v, values=names, state="readonly", width=30)
                cb.grid(row=i, column=1, sticky="w", pady=0)
                cb.bind("<<ComboboxSelected>>", lambda e: self._save())
                self.v_cmds[g] = v
            r = len(camin.GESTURES) + 1
            ttk.Label(h, text="유지 시간").grid(row=r, column=0, sticky="w", pady=(8, 0))
            hold_row = ttk.Frame(h)
            hold_row.grid(row=r, column=1, sticky="w", pady=(8, 0))
            self.v_hold = tk.DoubleVar(value=float(cfg.get("gesture_hold", camin.HOLD)))
            lbl = ttk.Label(hold_row, width=6)
            sc = ttk.Scale(hold_row, from_=0.3, to=1.5, variable=self.v_hold, length=200,
                           command=lambda v: (lbl.configure(text="%.1f초" % float(v))))
            sc.pack(side="left")
            lbl.pack(side="left", padx=(8, 0))
            lbl.configure(text="%.1f초" % self.v_hold.get())
            sc.bind("<ButtonRelease-1>", lambda e: self._save())
            ttk.Label(h, text="자리 비움 감지").grid(row=r + 1, column=0, sticky="w", pady=(6, 0))
            away_row = ttk.Frame(h)
            away_row.grid(row=r + 1, column=1, sticky="w", pady=(6, 0))
            cur = next((t for t, s in AWAY_CHOICES if s == int(cfg.get("cam_away", 0) or 0)), "끔")
            self.v_away = tk.StringVar(value=cur)
            cb = ttk.Combobox(away_row, textvariable=self.v_away, values=[t for t, _s in AWAY_CHOICES],
                              state="readonly", width=6)
            cb.pack(side="left")
            cb.bind("<<ComboboxSelected>>", lambda e: self._save())
            self.v_resume = tk.BooleanVar(value=bool(cfg.get("cam_away_resume", False)))
            ttk.Checkbutton(away_row, text="돌아오면 다시 켜기", variable=self.v_resume, command=self._save).pack(
                side="left", padx=(12, 0))
            ttk.Label(h, foreground=HINT, text="자리 비움: 사람(얼굴·손)이 정한 시간 동안 안 보이면 말하기를 멈춥니다.").grid(
                row=r + 2, column=0, columnspan=2, sticky="w", pady=(4, 0))
            self.sheet_btn.state(["disabled"])
        elif mode == "board":
            board = cfg.get("paper_board") or []
            ttk.Label(h, foreground=HINT, wraplength=470, justify="left",
                      text="자주 쓰는 문구를 큰 칸으로 인쇄해 두고, 손가락으로 칸을 짚으면 그 문구가 통째로 들어갑니다.\n"
                           "① '인쇄 파일 만들기'로 PDF를 저장해 A4 가로로 인쇄합니다 (내 문구·공용 문구 앞 12개).\n"
                           "② 웹캠이 종이를 위에서 보게 두고, 집게손가락을 칸 위에 0.7초쯤 멈추면 들어갑니다.\n"
                           "문구를 바꾸면 다시 인쇄하세요.").grid(row=0, column=0, columnspan=2, sticky="w")
            if board:
                ttk.Label(h, text="인쇄한 문구판 (%d칸)" % len(board), font=("맑은 고딕", 10, "bold")).grid(
                    row=1, column=0, columnspan=2, sticky="w", pady=(8, 2))
                grid = ttk.Frame(h)
                grid.grid(row=2, column=0, columnspan=2, sticky="w")
                for i, (title, _c) in enumerate(board):
                    t = (title or _c or "").strip()
                    ttk.Label(grid, text="%d. %s" % (i + 1, t[:10] + ("…" if len(t) > 10 else "")), width=16).grid(
                        row=i // 4, column=i % 4, sticky="w")
            else:
                ttk.Label(h, text="아직 인쇄한 문구판이 없습니다.", foreground="#B45309").grid(
                    row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))
            self.sheet_btn.state(["!disabled"])
        else:
            ttk.Label(h, foreground=HINT, wraplength=470, justify="left",
                      text="① '인쇄 파일 만들기'로 PDF를 저장해 A4 가로로 인쇄합니다.\n"
                           "② 웹캠이 종이를 위에서 내려다보게 두고, 네 모서리 표식이 다 보이게 합니다.\n"
                           "③ 집게손가락 끝을 키 위에 0.5초쯤 멈추면 눌립니다. 계속 두면 1.2초마다 한 번 더 눌립니다.\n"
                           "한글은 윈도우 입력기가 한글 상태일 때 들어갑니다 ('한/영' 키로 바꿈). "
                           "시험판이라 빠르게 치기는 어렵고, 손이 표식을 가리지 않게 해 주세요.").grid(
                row=0, column=0, columnspan=2, sticky="w")
            self.sheet_btn.state(["!disabled"])
        self._save()
        self._refresh_state()
        self._keep_on_screen()

    def _keep_on_screen(self):
        """방식을 바꿔 창 높이가 달라지면 화면 밖으로 나가지 않게 올린다."""
        win = self.win
        win.update_idletasks()
        y, h = win.winfo_y(), win.winfo_reqheight()
        bottom = win.winfo_screenheight() - 48       # 작업 표시줄 자리
        if y + h > bottom:
            win.geometry("+%d+%d" % (win.winfo_x(), max(0, bottom - h)))

    def _prev_changed(self):
        if self.app.cam is not None:
            self.app.cam.preview = bool(self.v_prev.get())
        if not self.v_prev.get():
            self.canvas.delete("all")
            self.canvas.create_text(self.pw // 2, self.ph // 2, text="카메라 화면을 숨겼습니다 (계속 돌고 있습니다)",
                                    fill="#A9B0BC", font=("맑은 고딕", 10))

    def toggle(self):
        if self.app.cam_running():
            self.app.cam_stop()
            self.note.configure(text="멈췄습니다.")
            self._refresh_state()
            return
        self._save()
        if self.v_mode.get() == "board" and not self.app.cfg.get("paper_board"):
            messagebox.showinfo("카메라 입력", "먼저 '인쇄 파일 만들기'로 문구판을 만들어 인쇄해 주세요.", parent=self.win)
            return
        err = self.app.cam_start(preview=bool(self.v_prev.get()))
        if err:
            messagebox.showwarning("카메라 입력", err, parent=self.win)
            return
        self.note.configure(text="카메라를 여는 중…")
        self._refresh_state()
        target = self.app.target
        if target:       # 명령·글은 커서가 있던 프로그램으로 간다: 그 창을 다시 앞으로
            self.app.root.after(300, lambda: __import__("winio").focus_window(target))

    def save_sheet(self):
        board_mode = self.v_mode.get() == "board"
        name = "종이 문구판.pdf" if board_mode else "종이 키보드.pdf"
        path = filedialog.asksaveasfilename(parent=self.win, title="인쇄 파일", defaultextension=".pdf",
                                            initialfile=name, filetypes=[("PDF", "*.pdf"), ("그림", "*.png")])
        if not path:
            return
        board = None
        if board_mode:
            items = self.app.board_items()
            if not items:
                messagebox.showinfo("카메라 입력", "설정의 '문구'에서 자주 쓰는 문구를 먼저 등록해 주세요.", parent=self.win)
                return
            board = [(t or c).strip() for t, c in items]
        try:
            camin.make_sheet(path, 1.0 if path.lower().endswith(".png") else 1.18, board=board)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("카메라 입력", "파일을 만들지 못했습니다: %s" % e, parent=self.win)
            return
        if board_mode:
            self.app.cfg["paper_board"] = [list(x) for x in items]
            self.app.cam_settings_changed(restart=True)
            self._mode_changed()
        self.note.configure(text="저장했습니다. A4 가로로, '실제 크기'로 인쇄하세요.")

    # ── 카메라에서 온 미리보기 ──
    def handle(self, kind, value):
        if kind == "error":
            self.note.configure(text=value)
            self._refresh_state()
        elif kind == "frame":
            rgb, pts, note = value
            self.note.configure(text=note)
            if self.v_prev.get():
                self._draw(rgb, pts)

    def _draw(self, rgb, pts):
        from PIL import Image, ImageTk
        img = Image.fromarray(rgb).resize((self.pw, self.ph))
        self.photo = ImageTk.PhotoImage(img)
        c = self.canvas
        c.delete("all")
        c.create_image(0, 0, image=self.photo, anchor="nw")
        if pts:
            xy = [(x * self.pw, y * self.ph) for x, y in pts]
            for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
                         (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)):
                c.create_line(*xy[a], *xy[b], fill="#22C55E", width=2)
            x, y = xy[8]
            c.create_oval(x - 6, y - 6, x + 6, y + 6, outline="#FFC83D", width=3)
