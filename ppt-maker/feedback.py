# -*- coding: utf-8 -*-
"""발표 실측 되먹임: 발표 화면에서 잰 쪽별 시간 · 건너뛴 쪽 · 질문이 나온 쪽을 장의 성격별로 모아 두고, 다음 자료를 만들 때 쓴다."""
import json
import os

import flow


def role_of(sl):
    return flow.role(sl) or sl.get("kind", "목록")


class Store:
    def __init__(self, path):
        self.path = path; self.data = {}
        try:
            self.data = json.load(open(path, encoding="utf-8")) if path and os.path.exists(path) else {}
        except Exception:
            self.data = {}

    def save(self):
        if self.path:
            try:
                json.dump(self.data, open(self.path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            except Exception:
                pass

    def record(self, rows):
        """rows: [dict(role, plan=어림한 초, spent=실제 초, skipped, asked)] 한 번의 발표. → 적어 둔 성격 수"""
        seen = set()
        for r in rows:
            d = self.data.setdefault(r["role"], dict(n=0, ratio=0.0, timed=0, skip=0, ask=0))
            d["n"] += 1; d["skip"] += 1 if r.get("skipped") else 0; d["ask"] += 1 if r.get("asked") else 0
            if not r.get("skipped") and r.get("plan", 0) > 1 and r.get("spent", 0) >= 2:
                d["ratio"] += r["spent"] / r["plan"]; d["timed"] += 1
            seen.add(r["role"])
        self.save()
        return len(seen)

    def learned(self):
        """→ {성격: dict(n, pace=실제/어림 평균(없으면 1), skip=건너뛴 비율, ask=질문 나온 비율)}"""
        out = {}
        for role, d in self.data.items():
            if d.get("n", 0) < 1:
                continue
            out[role] = dict(n=d["n"], pace=(d["ratio"] / d["timed"]) if d.get("timed") else 1.0, skip=d["skip"] / d["n"], ask=d["ask"] / d["n"])
        return out

    def paces(self):
        return {r: max(0.6, min(2.0, v["pace"])) for r, v in self.learned().items() if abs(v["pace"] - 1) >= 0.15}

    def clear(self):
        self.data = {}; self.save()
