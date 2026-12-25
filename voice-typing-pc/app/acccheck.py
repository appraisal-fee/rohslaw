"""내 인식률 점검: 문장 몇 개를 읽으면 내 목소리로 엔진마다 틀리는 비율을 재고, 가장 맞는 설정을 골라 준다."""
import math
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import ttk

import numpy as np

import engine

FONT = ("맑은 고딕", 10)
FONT_BIG = ("맑은 고딕", 14)
FONT_HEAD = ("맑은 고딕", 13, "bold")

SENTENCES = ("환자분께서 어제부터 기침과 가래가 심하다고 하셨습니다.",
             "검사 결과는 다음 주 외래 진료 때 설명드리겠습니다.",
             "보호자에게 수술 동의서 작성을 안내해 주세요.",
             "원무팀으로 전화 주시면 자세히 알려 드리겠습니다.",
             "고혈압과 당뇨로 약을 복용 중이라고 합니다.",
             "회의 자료는 공유 폴더에 올려 두었습니다.")

MAX_SECONDS = 12.0      # 한 문장에 이보다 오래 걸리면 다음으로
END_SILENCE = 1.3       # 말한 뒤 이만큼 조용하면 다음 문장으로


def _norm(s):
    return re.sub(r"[^가-힣A-Za-z0-9]", "", s or "")


def _edits(a, b):
    p = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        c = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            c[j] = min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (ca != cb))
        p = c
    return p[-1]


def error_rate(refs, hyps):
    """글자 오류율(%) — 띄어쓰기·문장부호는 빼고 견준다."""
    e = sum(_edits(_norm(r), _norm(h)) for r, h in zip(refs, hyps))
    n = sum(len(_norm(r)) for r in refs) or 1
    return 100.0 * e / n


def recommend(results):
    """results: [(이름, 키, 오류율, 문장당 초)] → (키, 설명). 키: tiny / fast / refine."""
    ok = [r for r in results if r[2] is not None]
    if not ok:
        return None, "결과를 내지 못했습니다."
    best = min(ok, key=lambda r: r[2])
    by = {r[1]: r for r in ok}
    if best[1] == "refine" and "fast" in by and by["fast"][2] - best[2] < 1.0:
        best = by["fast"]                     # 차이가 거의 없으면 빠른 쪽
    if best[1] == "fast" and "tiny" in by and by["tiny"][2] <= best[2] + 0.3:
        best = by["tiny"]                     # 가벼운 엔진이 내 목소리엔 비슷하게 맞으면 가벼운 쪽
    names = {"tiny": "'아주 가벼움'", "fast": "'자동'(뒤에서 고치기 끔, 가장 빠름)", "refine": "'자동' + 뒤에서 늘 고치기"}
    return best[1], "추천: %s — 내 목소리에서 틀린 비율 %.1f%%" % (names[best[1]], best[2])


class AccuracyWindow:
    def __init__(self, app, test_results=None):
        self.app = app
        self.idx = 0
        self.clips = [None] * len(SENTENCES)
        self.rec = None
        self.choice = None
        w = self.win = tk.Toplevel(app.root)
        w.title("말로 쓰는 키보드 PC · 내 인식률 점검")
        w.resizable(False, False)
        w.attributes("-topmost", True)
        w.protocol("WM_DELETE_WINDOW", self.close)
        tk.Label(w, text="내 목소리로 인식률 재기", font=FONT_HEAD, fg="#1E3A8A", anchor="w").pack(fill="x", padx=20, pady=(18, 2))
        self.step = tk.Label(w, text="", font=FONT, fg="#5C6573", anchor="w")
        self.step.pack(fill="x", padx=20)
        self.body = ttk.Frame(w)
        self.body.pack(fill="both", padx=20, pady=(10, 4))
        self.sentence = tk.Label(self.body, text="", font=FONT_BIG, anchor="w", justify="left", wraplength=600, height=2)
        self.sentence.pack(fill="x")
        self.meter = ttk.Progressbar(self.body, length=600, maximum=100)
        self.meter.pack(fill="x", pady=(8, 2))
        self.info = tk.Label(self.body, text="", font=FONT, anchor="w", justify="left", wraplength=600, height=3)
        self.info.pack(fill="x")
        self.table = ttk.Frame(self.body)
        bar = ttk.Frame(w)
        bar.pack(fill="x", padx=20, pady=(8, 18))
        self.btn_close = ttk.Button(bar, text="그만", width=12, command=self.close)
        self.btn_close.pack(side="left")
        self.btn_again = ttk.Button(bar, text="다시 읽기", width=12, command=self.again)
        self.btn_again.pack(side="left", padx=6)
        self.btn_next = ttk.Button(bar, text="시작", width=12, command=self.start)
        self.btn_next.pack(side="right")
        self.btn_apply = ttk.Button(bar, text="추천대로 바꾸기", width=16, command=self.apply)
        self._intro()
        w.update_idletasks()
        w.geometry("+%d+%d" % ((w.winfo_screenwidth() - w.winfo_width()) // 2, 120))
        if test_results is not None:
            self._show_results(test_results)

    # ── 단계 ──
    def _intro(self):
        self.step.configure(text="문장 %d개 · 약 1분" % len(SENTENCES))
        self.sentence.configure(text="화면에 나오는 문장을 평소처럼 읽어 주세요.")
        self.info.configure(text="한 문장을 다 읽고 잠시 멈추면 다음 문장으로 넘어갑니다.\n"
                                 "다 읽으면 이 PC에 있는 엔진마다 틀린 비율을 재서 가장 맞는 설정을 골라 드립니다. 소리는 저장하지 않습니다.")
        self.btn_again.configure(state="disabled")

    def start(self):
        if self.app.dictation.is_listening():
            self.app.stop()
        if self.rec is None:
            audio = queue.Queue()
            try:
                stream, src = engine.open_mic(self.app.cfg.get("mic") or "", audio)
            except Exception:  # noqa: BLE001
                self.info.configure(text="마이크를 열 수 없습니다. 설정 › 일반에서 마이크를 확인해 주세요.")
                return
            self.rec = {"stream": stream, "src": src, "audio": audio}
        self.btn_next.configure(text="다음", command=self.next)
        self.btn_again.configure(state="normal")
        self._begin(self.idx)

    def _begin(self, i):
        self.idx = i
        self.cur = {"chunks": [], "start": time.time(), "spoke": False, "quiet_since": None}
        self.step.configure(text="%d / %d" % (i + 1, len(SENTENCES)))
        self.sentence.configure(text="「%s」" % SENTENCES[i])
        self.info.configure(text="읽어 주세요… 다 읽고 잠시 멈추면 넘어갑니다.")
        self._drain()
        self._tick()

    def _drain(self):
        try:
            while True:
                self.rec["audio"].get_nowait()
        except queue.Empty:
            pass

    def _tick(self):
        if self.rec is None or self.cur is None:
            return
        level = 0.0
        try:
            while True:
                ch = self.rec["audio"].get_nowait()
                self.cur["chunks"].append(ch)
                if len(ch):
                    level = max(level, float(np.sqrt(np.mean(ch * ch))))
        except queue.Empty:
            pass
        db = 20 * math.log10(level + 1e-7)
        self.meter.configure(value=max(0.0, min(100.0, (db + 60) * 2)))
        gate = self.app.gate_level() if hasattr(self.app, "gate_level") else None
        loud = db > (gate if gate is not None else -42.0)
        now = time.time()
        if loud:
            self.cur["spoke"], self.cur["quiet_since"] = True, None
        elif self.cur["spoke"] and self.cur["quiet_since"] is None:
            self.cur["quiet_since"] = now
        done = (self.cur["spoke"] and self.cur["quiet_since"] and now - self.cur["quiet_since"] >= END_SILENCE) \
            or now - self.cur["start"] > MAX_SECONDS
        if done:
            self.next()
            return
        self.win.after(50, self._tick)

    def again(self):
        if self.rec is not None and self.cur is not None:
            self._begin(self.idx)

    def next(self):
        cur, self.cur = self.cur, None
        if cur is None:
            return
        if cur["chunks"]:
            self.clips[self.idx] = engine.resample(np.concatenate(cur["chunks"]), self.rec["src"])
        if self.idx + 1 < len(SENTENCES):
            self._begin(self.idx + 1)
            return
        self._stop_mic()
        self._measure()

    def _stop_mic(self):
        rec, self.rec = self.rec, None
        if rec is not None:
            try:
                rec["stream"].stop()
                rec["stream"].close()
            except Exception:  # noqa: BLE001
                pass

    # ── 재기 ──
    def _measure(self):
        self.step.configure(text="재는 중")
        self.sentence.configure(text="엔진마다 들어 보는 중입니다…")
        self.meter.configure(mode="indeterminate")
        self.meter.start(12)
        self.btn_next.configure(state="disabled")
        self.btn_again.configure(state="disabled")
        self.out = None
        threading.Thread(target=self._work, daemon=True).start()
        self.win.after(200, self._wait)

    def _engines(self):
        d = self.app.dictation
        out = []
        cur = d.rec
        kind = engine.resolve_kind(self.app.cfg.get("engine", "auto"))
        if engine.has_sensevoice():
            out.append(("자동·빠름", "fast", (lambda: cur) if kind in ("auto", "sensevoice") and cur is not None
                        else (lambda: engine.load_sensevoice())))
        if engine.has_fastest():
            out.append(("아주 가벼움", "tiny", (lambda: cur) if kind == "tiny" and cur is not None
                        else (lambda: engine._zipformer(engine.model_dir()))))
        if d.refiner is not None:
            out.append(("뒤에서 고친 결과", "refine", lambda: d.refiner))
        return out

    def _work(self):
        refs, clips = [], []
        for s, c in zip(SENTENCES, self.clips):
            if c is not None and len(c) > engine.RATE * 0.5:
                refs.append(s)
                clips.append(c)
        results = []
        if not clips:
            self.out = ([], "소리가 거의 들리지 않았습니다. 마이크를 확인하고 다시 해 보세요.")
            return
        opts = self.app.dictation.opts
        gate = self.app.gate_level() if hasattr(self.app, "gate_level") else None
        for name, key, get in self._engines():
            try:
                rec = get()
                hyps, t0 = [], time.time()
                for c in clips:
                    x = engine.NoiseGate(gate).process(c) if gate is not None else c
                    parts = [engine.recognize(rec, engine.prepare(seg, opts.get("agc", True), opts.get("denoise", False)))
                             for seg in engine.split_speech(engine.new_vad(), x)]
                    hyps.append(self.app.process_for_check(" ".join(p for p in parts if p)))
                took = (time.time() - t0) / len(clips)
                results.append((name, key, error_rate(refs, hyps), took))
            except Exception:  # noqa: BLE001
                results.append((name, key, None, None))
        self.out = (results, None)

    def _wait(self):
        if self.out is None:
            self.win.after(200, self._wait)
            return
        self.meter.stop()
        self.meter.configure(mode="determinate", value=0)
        results, err = self.out
        if err:
            self.sentence.configure(text=err)
            self.btn_next.configure(text="처음부터", state="normal", command=self._restart)
            return
        self._show_results(results)

    def _restart(self):
        self.clips = [None] * len(SENTENCES)
        self.idx = 0
        self.btn_next.configure(text="다음", command=self.next)
        self.start()

    def _show_results(self, results):
        self.step.configure(text="결과 (내 목소리 %d문장)" % len(SENTENCES))
        self.sentence.configure(text="엔진마다 틀린 비율 — 낮을수록 정확합니다.")
        self.meter.pack_forget()
        self.info.pack_forget()
        for c in self.table.winfo_children():
            c.destroy()
        self.table.pack(fill="x", pady=(6, 2))
        for col, (txt, wdt) in enumerate((("엔진", 18), ("틀린 비율", 12), ("문장당 걸린 시간", 16))):
            tk.Label(self.table, text=txt, font=("맑은 고딕", 10, "bold"), width=wdt, anchor="w").grid(row=0, column=col, sticky="w")
        key, why = recommend(results)
        for r, (name, k, rate, took) in enumerate(results, 1):
            mark = "  ◀ 추천" if k == key else ""
            tk.Label(self.table, text=name + mark, font=FONT, width=18, anchor="w").grid(row=r, column=0, sticky="w")
            tk.Label(self.table, text="-" if rate is None else "%.1f%%" % rate, font=FONT, width=12, anchor="w").grid(row=r, column=1, sticky="w")
            tk.Label(self.table, text="-" if took is None else "%.2f초" % took, font=FONT, width=16, anchor="w").grid(row=r, column=2, sticky="w")
        tk.Label(self.body, text=why, font=("맑은 고딕", 10, "bold"), fg="#15803D", anchor="w").pack(fill="x", pady=(10, 0))
        self.choice = key
        self.btn_next.pack_forget()
        self.btn_again.pack_forget()
        self.btn_close.configure(text="닫기")
        if key:
            self.btn_apply.pack(side="right")

    def apply(self):
        new = {"tiny": {"engine": "tiny"}, "fast": {"engine": "auto", "refine": "off"},
               "refine": {"engine": "auto", "refine": "on"}}.get(self.choice)
        if new:
            self.app.apply_settings(new)
            self.app._notice("인식 설정을 내 목소리에 맞게 바꿨습니다", 3000)
        self.close()

    def close(self):
        self._stop_mic()
        self.cur = None
        try:
            self.win.destroy()
        except tk.TclError:
            pass
