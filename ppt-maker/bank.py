# -*- coding: utf-8 -*-
"""슬라이드 은행: 전에 만든 슬라이드를 이 PC 안에 모아 두고, 제목으로 비슷한 장을 꺼낸다."""
import json
import os
import re
import time

LIMIT = 3000


def grams(s):
    s = re.sub(r"[^가-힣A-Za-z0-9]", "", s or "").lower()
    return {s[i:i + 2] for i in range(len(s) - 1)} or ({s} if s else set())


class Bank:
    def __init__(self, path):
        self.path = path
        self.items = []
        try:
            self.items = json.load(open(path, encoding="utf-8")).get("items", [])
        except Exception:
            pass
        self._g = {}

    def save(self):
        try:
            json.dump(dict(items=self.items[-LIMIT:]), open(self.path, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception:
            pass

    def add_deck(self, deck, slides, save=True):
        """한 문서의 슬라이드를 담는다. 같은 이름의 문서는 새것으로 바꾼다. → 담은 장 수"""
        self.items = [x for x in self.items if x.get("deck") != deck]
        day = time.strftime("%Y-%m-%d"); n = 0
        for sl in slides:
            if sl.get("kind") in ("표지", "간지", "맺음") or sl.get("_qa") or not (sl.get("title", "").strip() and sl.get("body", "").strip()):
                continue
            self.items.append(dict(deck=deck, day=day, kind=sl.get("kind", "목록"), title=sl["title"], body=sl["body"])); n += 1
        self._g = {}
        if save:
            self.save()
        return n

    def search(self, query, limit=40, skip_deck=""):
        """→ [(점수, 슬라이드)] 점수 높은 순. 찾는 말이 없으면 최근 것부터."""
        q = grams(query)
        if not q:
            return [(0, x) for x in reversed(self.items[-limit:])]
        out = []
        for k, x in enumerate(self.items):
            if skip_deck and x.get("deck") == skip_deck:
                continue
            if k not in self._g:
                self._g[k] = (grams(x["title"]), grams(x["body"]))
            gt, gb = self._g[k]
            score = len(q & gt) / max(1, len(q | gt)) + 0.3 * len(q & gb) / max(1, len(q))
            if score > 0.12:
                out.append((score, x))
        out.sort(key=lambda p: -p[0])
        return out[:limit]

    def decks(self):
        return sorted({x.get("deck", "") for x in self.items})
