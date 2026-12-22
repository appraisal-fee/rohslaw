# -*- coding: utf-8 -*-
"""고침 기억: 사람이 고친 것을 규칙으로 기억해 두었다가 다음 문서에 먼저 적용한다. (PC 안에서만 동작)

자동으로 만든 슬라이드를 사람이 고치면 '어떤 모양의 내용을(조건) 어떻게 바꿨는지(조치)'를 기록한다.
같은 조건이 다시 나오면 그 조치를 먼저 적용하고, 사람이 다시 되돌리면 그 규칙은 스스로 꺼진다.
"""
import json
import os
import re

import engine

WORD = re.compile(r"[가-힣A-Za-z]{2,}")
STOP = {"그리고", "대한", "관한", "위한", "통한", "따른", "현황과", "계획", "보고", "자료"}


def shape_of(sl):
    return engine.slide_shape(sl.get("body", "")) if sl.get("kind") == "목록" else ""


def set_shape(sl, shape):
    lines = [l for l in sl.get("body", "").splitlines() if not engine.SHAPE.match(l)]
    if shape:
        lines.insert(0, "[모양] " + shape)
    sl["body"] = "\n".join(lines)


def signature(sl):
    """내용의 모양을 나타내는 표식: 종류, 항목 수, 짝(이름|값) 여부, 숫자·시기 여부, 단계 깊이"""
    ls = engine.body_lines(sl.get("body", ""))
    items = [engine.strip_mark(l) for l in ls]
    pairs = [engine.split_pair(l) for l in ls]
    both = [p for p in pairs if p[1]]
    n = len(items)
    bucket = "0" if n == 0 else "1-2" if n <= 2 else "3-4" if n <= 4 else "5-6" if n <= 6 else "7+"
    has_pair = int(n > 0 and len(both) >= n * 0.8)
    num = int(bool(both) and sum(1 for p in both if engine.to_num(p[1]) is not None and len(p[1]) <= 12) >= len(both) * 0.8)
    when = int(bool(both) and sum(1 for p in both if engine.WHEN.match(p[0])) >= len(both) * 0.6)
    tab = int(sum(1 for l in ls if "\t" in l or l.count("|") >= 2) >= max(2, n * 0.7))
    depth = max((l for l, _ in engine.parse_items(ls)), default=0)
    return f"{sl.get('kind', '목록')}|항목{bucket}|짝{has_pair}|숫자{num}|시기{when}|표{tab}|단계{depth}"


def title_words(title):
    return [w for w in WORD.findall(title or "") if w not in STOP][:3]


def describe(r):
    if r["type"] == "text":
        return f"'{r['a']}' → '{r['b']}' (낱말 바꾸기)"
    cond = r["sig"].split("|")
    hint = []
    if cond[2] == "짝1":
        hint.append("'이름: 값' 꼴")
    if cond[3] == "숫자1":
        hint.append("값이 숫자")
    if cond[4] == "시기1":
        hint.append("앞이 시기")
    if cond[5] == "표1":
        hint.append("표 모양")
    hint.append(cond[1].replace("항목", "항목 ") + "개")
    to = r["to_kind"] + (f" · {r['to_shape']}" if r.get("to_shape") else "")
    frm = r["frm"] + (f" · {r['frm_shape']}" if r.get("frm_shape") else "")
    word = f"제목에 '{r['word']}' + " if r["word"] else ""
    return f"{word}{frm} ({', '.join(hint)}) → {to}"


class Book:
    def __init__(self, path):
        self.path = path
        self.rules = []
        try:
            self.rules = json.load(open(path, encoding="utf-8")).get("rules", [])
        except Exception:
            pass

    def save(self):
        try:
            json.dump(dict(rules=self.rules), open(self.path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass

    def _next_id(self):
        return max([r["id"] for r in self.rules] + [0]) + 1

    def _find(self, **key):
        for r in self.rules:
            if all(r.get(k) == v for k, v in key.items()):
                return r
        return None

    # ── 기록
    def record(self, sig, words, frm, frm_shape, to_kind, to_shape):
        """사람이 종류·모양을 바꾼 것을 기억한다. 제목 낱말이 붙은 규칙과 낱말 없는 일반 규칙을 함께 쌓는다."""
        for w in list(words) + [""]:
            r = self._find(type="kind", sig=sig, word=w, frm=frm, frm_shape=frm_shape)
            if r is None:
                r = dict(id=self._next_id(), type="kind", sig=sig, word=w, frm=frm, frm_shape=frm_shape, to_kind=to_kind, to_shape=to_shape,
                         seen=0, kept=0, undone=0, on=True)
                self.rules.append(r)
            if (r["to_kind"], r["to_shape"]) != (to_kind, to_shape):       # 마음이 바뀌었으면 새 조치로 갈아 끼움
                r.update(to_kind=to_kind, to_shape=to_shape, seen=0, kept=0, undone=0, on=True)
            r["seen"] += 1

    def add_text(self, a, b):
        if not a or a == b:
            return
        r = self._find(type="text", a=a)
        if r is None:
            r = dict(id=self._next_id(), type="text", a=a, b=b, seen=0, kept=0, undone=0, on=True, sig="", word="")
            self.rules.append(r)
        r.update(b=b, on=True); r["seen"] += 1
        self.save()

    # ── 적용
    def match(self, sl):
        sig, kind, shape = signature(sl), sl.get("kind", "목록"), shape_of(sl)
        words = title_words(sl.get("title", ""))
        best = None
        for r in self.rules:
            if r["type"] != "kind" or not r["on"] or r["sig"] != sig or r["frm"] != kind or r["frm_shape"] != shape:
                continue
            if r["word"] and r["word"] in words and r["seen"] >= 1:
                return r                                  # 제목 낱말까지 같으면 한 번 고친 것만으로도 적용
            if not r["word"] and r["seen"] >= 2:
                best = r                                  # 낱말 없이 모양만 같으면 두 번 이상 고쳤을 때 적용
        return best

    def apply(self, slides):
        """새로 나눈 슬라이드에 기억한 고침을 먼저 적용한다. → [(슬라이드 번호, 설명)]"""
        done = []
        texts = [r for r in self.rules if r["type"] == "text" and r["on"]]
        for i, sl in enumerate(slides):
            sl["_sig"] = signature(sl)
            sl["_pre"] = [sl.get("kind", "목록"), shape_of(sl)]
            hit = []
            for r in texts:
                if r["a"] in sl.get("title", "") or r["a"] in sl.get("body", ""):
                    sl["title"] = sl.get("title", "").replace(r["a"], r["b"]); sl["body"] = sl.get("body", "").replace(r["a"], r["b"])
                    r["kept"] += 1; hit.append(describe(r))
            r = self.match(sl)
            if r is not None:
                sl["kind"] = r["to_kind"]
                if r["to_kind"] == "목록":
                    set_shape(sl, r["to_shape"])
                sl["_rule"] = r["id"]; hit.append(describe(r))
            if hit:
                done.append((i, " / ".join(hit)))
            sl["_auto"] = [sl.get("kind", "목록"), sl.get("title", ""), sl.get("body", "")]
            sl["_auto_shape"] = shape_of(sl)
        if done:
            self.save()
        return done

    # ── 결과 반영 (저장할 때)
    def commit(self, slides):
        """사람이 고친 것을 규칙으로 쌓고, 먼저 적용했던 규칙이 유지됐는지 되돌려졌는지 센다. → (새로 기억, 꺼진 규칙)"""
        learned = off = 0
        for sl in slides:
            if "_auto" not in sl or "_sig" not in sl:
                continue
            cur = [sl.get("kind", "목록"), shape_of(sl)]
            if sl.get("_done") == cur:
                continue
            auto = [sl["_auto"][0], sl.get("_auto_shape", "")]
            pre = sl.get("_pre", auto)
            words = title_words(sl["_auto"][1])
            rule = next((r for r in self.rules if r["id"] == sl.get("_rule")), None)
            if rule is not None:
                if cur == auto:
                    rule["kept"] += 1
                else:
                    rule["undone"] += 1
                    if rule["undone"] >= 2 and rule["undone"] > rule["kept"]:
                        rule["on"] = False; off += 1          # 자꾸 되돌리는 규칙은 스스로 끔
                    if cur != pre:
                        self.record(sl["_sig"], words, pre[0], pre[1], cur[0], cur[1]); learned += 1
            elif cur != auto:
                self.record(sl["_sig"], words, auto[0], auto[1], cur[0], cur[1]); learned += 1
            sl["_done"] = cur
        if learned or off or any("_rule" in s for s in slides):
            self.save()
        return learned, off

    # ── 부서와 함께 쓰기
    def export_to(self, path):
        json.dump(dict(rules=self.rules), open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    def import_from(self, path):
        """다른 사람의 규칙을 합친다. 같은 조건의 규칙이 이미 있으면 내 것을 둔다. → 새로 들어온 수"""
        n = 0
        for r in json.load(open(path, encoding="utf-8")).get("rules", []):
            if r.get("type") == "text":
                if self._find(type="text", a=r.get("a")) is None:
                    self.rules.append(dict(r, id=self._next_id())); n += 1
            elif self._find(type="kind", sig=r.get("sig"), word=r.get("word"), frm=r.get("frm"), frm_shape=r.get("frm_shape")) is None:
                self.rules.append(dict(r, id=self._next_id())); n += 1
        self.save()
        return n
