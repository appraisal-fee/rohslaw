"""오늘 말로 쓴 양: 말로 넣은 글자 수와, 타자로 쳤을 때보다 아낀 시간을 날짜별로 센다 (글은 저장하지 않고 숫자만)."""
import datetime
import json
import os
import re
import tkinter as tk
from tkinter import ttk

TYPE_PER_MIN = 120       # 타자 분당 300타 ≈ 한글 120글자


def count_chars(text):
    return len(re.sub(r"\s", "", text or ""))


class Stats:
    def __init__(self, folder):
        self.path = os.path.join(folder, "stats.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                self.days = json.load(f).get("days", {})
        except (OSError, ValueError):
            self.days = {}
        self._dirty = 0

    def add(self, text, spoke_sec=None, day=None):
        n = count_chars(text)
        if n <= 0:
            return
        day = day or datetime.date.today().isoformat()
        d = self.days.setdefault(day, {"chars": 0, "sec": 0.0, "count": 0})
        d["chars"] += n
        d["count"] += 1
        d["sec"] = round(d["sec"] + (spoke_sec if spoke_sec else n / 5.5), 1)   # 말하는 시간 (모르면 초당 5.5글자로 셈)
        self._dirty += 1
        if self._dirty >= 5:
            self.save()

    def save(self):
        if not self._dirty:
            return
        self._dirty = 0
        try:
            keep = dict(sorted(self.days.items())[-400:])
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"days": keep}, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            pass

    @staticmethod
    def saved_min(d):
        """타자로 쳤을 때 걸렸을 시간 − 말한 시간 (분)."""
        return max(0.0, d["chars"] / TYPE_PER_MIN - d["sec"] / 60.0)

    def summary(self, days, today=None):
        today = today or datetime.date.today()
        tot = {"chars": 0, "sec": 0.0, "count": 0}
        for i in range(days):
            d = self.days.get((today - datetime.timedelta(days=i)).isoformat())
            if d:
                for k in tot:
                    tot[k] += d[k]
        return tot


def fmt_min(m):
    if m < 1:
        return "%d초" % round(m * 60)
    if m >= 60:
        return "%d시간 %d분" % (m // 60, round(m % 60))
    return "%d분" % round(m)


class StatsWindow:
    def __init__(self, app, stats):
        self.win = w = tk.Toplevel(app.root)
        w.title("말로 쓰는 키보드 PC · 말로 쓴 양")
        w.resizable(False, False)
        w.attributes("-topmost", True)
        stats.save()
        today = datetime.date.today()
        body = ttk.Frame(w, padding=(20, 16))
        body.pack()
        tk.Label(body, text="말로 쓴 양", font=("맑은 고딕", 13, "bold"), fg="#1E3A8A").grid(row=0, column=0, columnspan=4, sticky="w")
        heads = ("", "글자 수", "말한 시간", "아낀 시간")
        for c, h in enumerate(heads):
            tk.Label(body, text=h, font=("맑은 고딕", 10, "bold"), width=12 if c else 10, anchor="w").grid(row=1, column=c, sticky="w", pady=(10, 2))
        rows = (("오늘", 1), ("최근 7일", 7), ("최근 30일", 30))
        for r, (name, n) in enumerate(rows, 2):
            d = stats.summary(n, today)
            vals = (name, "%s자" % format(d["chars"], ","), fmt_min(d["sec"] / 60.0), fmt_min(Stats.saved_min(d)))
            for c, v in enumerate(vals):
                tk.Label(body, text=v, font=("맑은 고딕", 10), width=12 if c else 10, anchor="w").grid(row=r, column=c, sticky="w")
        # 최근 7일 막대
        tk.Label(body, text="최근 7일 (글자 수)", font=("맑은 고딕", 10, "bold"), anchor="w").grid(row=6, column=0, columnspan=4, sticky="w", pady=(14, 4))
        cv = tk.Canvas(body, width=440, height=120, highlightthickness=0, bg="#F7F8FA")
        cv.grid(row=7, column=0, columnspan=4, sticky="w")
        vals = []
        for i in range(6, -1, -1):
            day = today - datetime.timedelta(days=i)
            vals.append((day, stats.days.get(day.isoformat(), {}).get("chars", 0)))
        top = max([v for _d, v in vals] + [1])
        names = "월화수목금토일"
        for i, (day, v) in enumerate(vals):
            x0 = 20 + i * 60
            h = int(80 * v / top)
            cv.create_rectangle(x0, 96 - h, x0 + 36, 96, fill="#3B82F6" if i == 6 else "#93C5FD", width=0)
            cv.create_text(x0 + 18, 108, text=names[day.weekday()], font=("맑은 고딕", 9), fill="#5C6573")
            if v:
                cv.create_text(x0 + 18, 90 - h, text=str(v), font=("맑은 고딕", 8), fill="#1F2937")
        tk.Label(body, text="아낀 시간 = 같은 글을 타자(분당 300타)로 쳤을 때 걸렸을 시간 − 말한 시간. 글 내용은 저장하지 않습니다.",
                 font=("맑은 고딕", 9), fg="#5C6573", anchor="w", wraplength=440, justify="left").grid(row=8, column=0, columnspan=4, sticky="w", pady=(10, 0))
        ttk.Button(body, text="닫기", width=10, command=w.destroy).grid(row=9, column=3, sticky="e", pady=(12, 0))
        w.update_idletasks()
        w.geometry("+%d+%d" % ((w.winfo_screenwidth() - w.winfo_width()) // 2, 140))
