"""카메라 입력 창: 손짓 명령 / 종이 키보드(시험판)."""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import camin

HINT = "#5C6573"
PREV_W, PREV_H = 480, 270


class CameraWindow:
    def __init__(self, app):
        self.app = app
        self.cam = None
        self.photo = None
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
        self.v_mode = tk.StringVar(value=app.cfg.get("cam_mode", "gesture"))
        ttk.Radiobutton(modes, text="손짓 명령", value="gesture", variable=self.v_mode,
                        command=self._mode_changed).pack(side="left")
        ttk.Radiobutton(modes, text="종이 키보드 (시험판)", value="paper", variable=self.v_mode,
                        command=self._mode_changed).pack(side="left", padx=(16, 0))

        ttk.Label(body, text="카메라").grid(row=1, column=0, sticky="w", pady=(8, 0))
        row = ttk.Frame(body)
        row.grid(row=1, column=1, sticky="we", pady=(8, 0))
        self.v_cam = tk.StringVar(value=str(app.cfg.get("cam_index", 0)))
        ttk.Combobox(row, textvariable=self.v_cam, values=["0", "1", "2", "3"], width=4, state="readonly").pack(side="left")
        ttk.Label(row, text="번 (노트북 내장 카메라는 보통 0번)", foreground=HINT).pack(side="left", padx=(6, 0))
        self.btn = ttk.Button(row, text="시작", width=10, command=self.toggle)
        self.btn.pack(side="right")

        self.canvas = tk.Canvas(body, width=PREV_W, height=PREV_H, bg="#20242B", highlightthickness=0)
        self.canvas.grid(row=2, column=0, columnspan=2, pady=(10, 4))
        self.canvas.create_text(PREV_W // 2, PREV_H // 2, text="'시작'을 누르면 카메라 화면이 여기에 나옵니다",
                                fill="#A9B0BC", font=("맑은 고딕", 10))
        self.note = ttk.Label(body, text="", foreground=HINT)
        self.note.grid(row=3, column=0, columnspan=2, sticky="w")

        self.help = ttk.Frame(body)
        self.help.grid(row=4, column=0, columnspan=2, sticky="we", pady=(8, 0))
        foot = ttk.Frame(body)
        foot.grid(row=5, column=0, columnspan=2, sticky="we", pady=(10, 0))
        foot.columnconfigure(0, weight=1)
        self.v_prev = tk.BooleanVar(value=True)
        ttk.Checkbutton(foot, text="카메라 화면 보이기", variable=self.v_prev, command=self._prev_changed).grid(
            row=0, column=0, sticky="w")
        self.sheet_btn = ttk.Button(foot, text="종이 키보드 인쇄 파일", command=self.save_sheet)
        self.sheet_btn.grid(row=0, column=1, padx=4)
        ttk.Button(foot, text="닫기", width=10, command=self.close).grid(row=0, column=2, padx=(4, 0))
        self._mode_changed()
        self._place()

    def _place(self):
        win, root = self.win, self.app.root
        win.update_idletasks()
        x = root.winfo_x() if root.winfo_viewable() else (win.winfo_screenwidth() - win.winfo_reqwidth()) // 2
        y = (root.winfo_y() if root.winfo_viewable() else win.winfo_screenheight() - 120) - win.winfo_reqheight() - 40
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))

    def show(self):
        self.win.deiconify()
        self.win.lift()

    def _mode_changed(self):
        for w in self.help.winfo_children():
            w.destroy()
        self.help.columnconfigure(1, weight=1)
        if self.v_mode.get() == "gesture":
            ttk.Label(self.help, text="손짓", font=("맑은 고딕", 10, "bold")).grid(row=0, column=0, sticky="w")
            ttk.Label(self.help, text="하는 일", font=("맑은 고딕", 10, "bold")).grid(row=0, column=1, sticky="w", padx=(24, 0))
            for i, (name, cmd) in enumerate(camin.GESTURES.values(), 1):
                ttk.Label(self.help, text=name).grid(row=i, column=0, sticky="w")
                ttk.Label(self.help, text=camin.COMMAND_NAMES[cmd]).grid(row=i, column=1, sticky="w", padx=(24, 0))
            ttk.Label(self.help, foreground=HINT, wraplength=470, justify="left",
                      text="손짓을 0.6초쯤 유지하면 한 번 실행됩니다. 명령은 지금 커서가 있는 프로그램에 갑니다.").grid(
                row=len(camin.GESTURES) + 1, column=0, columnspan=2, sticky="w", pady=(6, 0))
            self.sheet_btn.state(["disabled"])
        else:
            ttk.Label(self.help, foreground=HINT, wraplength=470, justify="left",
                      text="① '종이 키보드 인쇄 파일'로 PDF를 저장해 A4 가로로 인쇄합니다.\n"
                           "② 웹캠이 종이를 위에서 내려다보게 두고, 네 모서리 표식이 다 보이게 합니다.\n"
                           "③ 집게손가락 끝을 키 위에 0.5초쯤 멈추면 눌립니다. 계속 두면 1.2초마다 한 번 더 눌립니다.\n"
                           "한글은 윈도우 입력기가 한글 상태일 때 들어갑니다 ('한/영' 키로 바꿈). "
                           "시험판이라 빠르게 치기는 어렵고, 손이 표식을 가리지 않게 해 주세요.").grid(row=0, column=0, sticky="w")
            self.sheet_btn.state(["!disabled"])
        if self.cam is not None and self.cam.running():
            self.cam.mode = self.v_mode.get()
        self.app.cfg["cam_mode"] = self.v_mode.get()

    def _prev_changed(self):
        if self.cam is not None:
            self.cam.preview = bool(self.v_prev.get())
        if not self.v_prev.get():
            self.canvas.delete("all")
            self.canvas.create_text(PREV_W // 2, PREV_H // 2, text="카메라 화면을 숨겼습니다 (계속 돌고 있습니다)",
                                    fill="#A9B0BC", font=("맑은 고딕", 10))

    def toggle(self):
        if self.cam is not None and self.cam.running():
            self.stop()
            return
        if not camin.has_model():
            messagebox.showwarning("카메라 입력", "손 알아보기 모델 파일이 없습니다. 프로그램을 다시 설치해 주세요.", parent=self.win)
            return
        self.app.cfg["cam_index"] = int(self.v_cam.get())
        self.cam = camin.CameraInput(lambda k, v: self.app.events.put(("camin", (k, v))),
                                     self.v_mode.get(), int(self.v_cam.get()))
        self.cam.preview = bool(self.v_prev.get())
        self.cam.start()
        self.btn.configure(text="멈춤")
        self.note.configure(text="카메라를 여는 중…")
        # 명령·키는 커서가 있던 프로그램으로 간다: 그 창을 다시 앞으로
        target = self.app.target
        if target:
            self.app.root.after(300, lambda: __import__("winio").focus_window(target))

    def stop(self):
        if self.cam is not None:
            self.cam.stop()
        self.cam = None
        self.btn.configure(text="시작")
        self.note.configure(text="멈췄습니다.")

    def close(self):
        self.stop()
        self.app.camera_win = None
        self.win.destroy()

    def save_sheet(self):
        path = filedialog.asksaveasfilename(parent=self.win, title="종이 키보드 인쇄 파일", defaultextension=".pdf",
                                            initialfile="종이 키보드.pdf",
                                            filetypes=[("PDF", "*.pdf"), ("그림", "*.png")])
        if not path:
            return
        try:
            camin.make_sheet(path, 1.0 if path.lower().endswith(".png") else 1.18)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("카메라 입력", "파일을 만들지 못했습니다: %s" % e, parent=self.win)
            return
        self.note.configure(text="저장했습니다. A4 가로로, '실제 크기'로 인쇄하세요.")

    # ── 카메라 스레드에서 온 일 (화면 스레드에서 처리) ──
    def handle(self, kind, value):
        if kind == "error":
            self.stop()
            self.note.configure(text=value)
        elif kind == "frame":
            rgb, pts, note = value
            self.note.configure(text=note)
            if self.v_prev.get():
                self._draw(rgb, pts)

    def _draw(self, rgb, pts):
        from PIL import Image, ImageTk
        img = Image.fromarray(rgb).resize((PREV_W, PREV_H))
        self.photo = ImageTk.PhotoImage(img)
        c = self.canvas
        c.delete("all")
        c.create_image(0, 0, image=self.photo, anchor="nw")
        if pts:
            xy = [(x * PREV_W, y * PREV_H) for x, y in pts]
            for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
                         (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)):
                c.create_line(*xy[a], *xy[b], fill="#22C55E", width=2)
            x, y = xy[8]
            c.create_oval(x - 6, y - 6, x + 6, y + 6, outline="#FFC83D", width=3)
