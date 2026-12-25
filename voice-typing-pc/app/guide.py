"""처음 켤 때 길잡이: 마이크 → 말해 보기 → 메신저 → 핀 → 안전, 다섯 단계로 안내한다."""
import tkinter as tk
from tkinter import ttk

import winio

FONT = ("맑은 고딕", 10)
FONT_BOLD = ("맑은 고딕", 13, "bold")


class GuideWindow:
    def __init__(self, app):
        self.app = app
        self.step = 0
        w = self.win = tk.Toplevel(app.root)
        w.title("말로 쓰는 키보드 PC · 처음 길잡이")
        w.resizable(False, False)
        w.attributes("-topmost", True)
        w.protocol("WM_DELETE_WINDOW", self.finish)
        self.head = tk.Label(w, text="", font=FONT_BOLD, anchor="w", fg="#1E3A8A")
        self.head.pack(fill="x", padx=20, pady=(18, 4))
        self.dots = tk.Label(w, text="", font=FONT, anchor="w", fg="#5C6573")
        self.dots.pack(fill="x", padx=20)
        self.body = tk.Label(w, text="", font=FONT, anchor="nw", justify="left", wraplength=560, height=9)
        self.body.pack(fill="x", padx=20, pady=(10, 6))
        self.extra = ttk.Frame(w)
        self.extra.pack(fill="x", padx=20)
        bar = ttk.Frame(w)
        bar.pack(fill="x", padx=20, pady=(12, 18))
        self.back = ttk.Button(bar, text="이전", width=10, command=lambda: self.go(-1))
        self.back.pack(side="left")
        ttk.Button(bar, text="그만 보기", width=10, command=self.finish).pack(side="left", padx=6)
        self.next = ttk.Button(bar, text="다음", width=10, command=lambda: self.go(1))
        self.next.pack(side="right")
        self.steps = self._steps()
        self.show()
        w.update_idletasks()
        x = (w.winfo_screenwidth() - w.winfo_width()) // 2
        w.geometry("+%d+%d" % (x, 120))

    def _hk(self, key):
        return winio.hotkey_label(self.app.cfg.get(key) or {"mods": ["ctrl", "alt"], "key": "?"})

    def _steps(self):
        a = self.app
        return [
            ("① 마이크 맞추기",
             "먼저 마이크를 맞춥니다. 아래 단추를 누르면 설정 창이 열립니다.\n\n"
             "· 마이크를 고르고 '테스트'를 누르세요.\n"
             "· 6초 동안은 그대로 계세요 (옆 사람 대화·전화 소리도 평소처럼). 그 소리를 거르도록 맞춥니다.\n"
             "· 이어서 15초 동안 화면에 보이는 문장을 읽으세요. 내 목소리도 함께 등록됩니다.\n"
             "· 글이 나오면 '저장'을 누르세요.",
             [("마이크 테스트 열기", lambda: a.open_settings(first_run=True))]),
            ("② 말해 보기",
             "%s를 누르고 말한 뒤, 다시 누르면 끝납니다. 누르고 있는 동안만 들으려면 %s를 누른 채로 말하세요.\n\n"
             "아래 칸을 한 번 누르고 말해 보세요. 말을 멈추면 곧 글이 들어옵니다.\n"
             "· 틀린 말은 '교정 사전'에, 약 이름은 '의학용어'에 넣어 두면 다음부터 맞게 적습니다.\n"
             "· 말하는 중에 Esc를 누르면 방금 말만 버립니다." % (self._hk("hotkey_toggle"), self._hk("hotkey_hold")),
             "try"),
            ("③ 메신저에 넣기",
             "메신저처럼 Enter가 '보내기'인 곳에서는 줄바꿈을 Shift+Enter로 넣습니다 (카카오톡·네이버웍스는 미리 맞춰 두었습니다).\n\n"
             "· 글이 아예 안 들어가는 프로그램이 있으면 알림 영역 아이콘 › '이 프로그램에 글이 안 들어가요'를 누르세요.\n"
             "· 메신저로 가는 글에 주민등록번호·휴대폰 번호가 있으면 넣기 전에 묻습니다.",
             [("프로그램별 설정 열기", lambda: a.open_settings())]),
            ("④ 핀 꽂기 — 말이 들어갈 곳 정하기",
             "마우스로 다른 창을 보면서 말해도, 말은 정한 곳에 들어갑니다.\n\n"
             "· 자동 고정: 말하기를 켤 때 커서가 있던 칸에 계속 넣습니다 (%s로 켜고 끄기).\n"
             "· 창 핀: 창 제목줄의 핀 단추를 누르면 그 프로그램·그 대화방에 넣습니다 (껐다 켜도 기억).\n"
             "· 칸 지정: 원하는 칸에서 %s를 누르면 그 칸에 넣습니다.\n"
             "· 막대 아래에 '→ 넣을 곳'이 보입니다." % (self._hk("hotkey_autolock"), self._hk("hotkey_pin")),
             None),
            ("⑤ 안전하게 쓰기",
             "· 비밀번호 칸에는 말을 넣지 않습니다 (🔒).\n"
             "· 설정 › 안전에서 '다른 사람 목소리 넣지 않기'를 켜면 등록한 내 목소리만 넣습니다.\n"
             "· 소리는 저장하지 않고, 인식은 이 PC 안에서만 합니다 (AI 교정을 켠 경우만 인터넷 사용).\n"
             "· 문제가 생기면 알림 영역 아이콘 › '문제 보고서 만들기'로 파일 하나를 만들어 개발자에게 보내 주세요.\n\n"
             "이 길잡이는 알림 영역 아이콘 › '처음 길잡이'에서 다시 볼 수 있습니다.",
             None),
        ]

    def show(self):
        title, text, extra = self.steps[self.step]
        self.head.config(text=title)
        self.dots.config(text="  ".join("●" if i == self.step else "○" for i in range(len(self.steps))))
        self.body.config(text=text)
        for c in self.extra.winfo_children():
            c.destroy()
        if extra == "try":
            box = tk.Text(self.extra, width=64, height=3, font=FONT, relief="solid", borderwidth=1)
            box.pack(anchor="w")
            box.insert("1.0", "")
            box.focus_set()
        elif extra:
            for text_, cmd in extra:
                ttk.Button(self.extra, text=text_, command=cmd).pack(anchor="w")
        self.back.config(state="normal" if self.step > 0 else "disabled")
        self.next.config(text="마치기" if self.step == len(self.steps) - 1 else "다음")

    def go(self, d):
        if self.step + d >= len(self.steps):
            self.finish()
            return
        self.step = max(0, self.step + d)
        self.show()

    def finish(self):
        self.app.cfg["first_run_done"] = True
        import store
        store.save(self.app.cfg)
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        self.app.guide = None
