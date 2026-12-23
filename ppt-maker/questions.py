# -*- coding: utf-8 -*-
"""예상 질문: 출처·단위·비교 기준이 없는 숫자, 풀이 없는 약어, 두루뭉술한 말, 기한 없는 계획을 찾아 질문으로 바꾼다."""
import re

import engine

PCT = re.compile(r"\d[\d,.]*\s*(?:%|퍼센트|배)")
BASE = re.compile(r"대비|전년|전월|전기|작년|지난해|기준|에서|→|->|보다|목표")
BARE = re.compile(r"(?<![\d.,/:\-~])(\d{2,}(?:,\d{3})*)(?![\d.,/:\-~]|\s*(?:%|퍼센트|건|명|원|일|개|회|배|점|세|시간|분|억|만|천|장|곳|년|월|주|차|호|번|조|항|층|병상|례|위|등|종|쪽|과|팀|m|kg|cm|mm|ml|L|g))")
SOURCE = re.compile(r"출처|자료\s*[:：]|통계|조사|기준일|근거|\(\d{4}[.년]")
ABBR = re.compile(r"(?<![A-Za-z])([A-Z]{2,6})(?![A-Za-z])")
KNOWN = {"PPT", "PDF", "PC", "AI", "IT", "CCTV", "QR", "OK", "TV", "CD", "USB", "ID", "FAX", "SMS", "KTX", "ATM", "URL", "APP"}
VAGUE = re.compile(r"대폭|상당히|상당한|크게|많이|다수|일부|적극|지속적|조속|최대한|원활|강화|제고|다소|점차")
PLAN = re.compile(r"예정|계획|추진|도입|시행|개선|마련|검토")
WHENWHO = re.compile(r"\d{1,4}\s*(?:년|월|일|분기|주)|까지|상반기|하반기|담당|주관|팀|부서|Unit")


def for_slide(sl, explained):
    kind = sl.get("kind", "목록")
    if kind in ("표지", "간지", "맺음"):
        return []
    ls = [engine.plain(engine.strip_mark(l)) for l in engine.body_lines(sl.get("body", "")) if not l.strip().startswith("[")]
    text = " ".join([sl.get("title", "")] + ls)
    q = []
    has_num = bool(re.search(r"\d", " ".join(ls)))
    pct = [l for l in ls if PCT.search(l) and not BASE.search(l)]
    if pct and kind not in ("차트", "표"):
        q.append(f"'{pct[0][:28]}' — 무엇과 견준 수치입니까? (기준 시점·비교 대상)")
    if kind in ("숫자", "목록"):
        bare = [l for l in ls if BARE.search(l)]
        if bare:
            q.append(f"'{bare[0][:28]}' — 숫자의 단위가 무엇입니까?")
    if kind == "차트" and not any(l.strip().startswith("[단위]") for l in sl.get("body", "").splitlines()) and not re.search(r"%|건|명|원|회", " ".join(ls)):
        q.append("차트 숫자의 단위가 무엇입니까?")
    if has_num and kind in ("숫자", "차트", "표") and not SOURCE.search(text + " " + sl.get("body", "")):
        q.append("이 숫자의 출처와 기준일은 무엇입니까?")
    for a in dict.fromkeys(ABBR.findall(text)):
        if a not in KNOWN and a not in explained:
            q.append(f"'{a}'은(는) 무엇의 줄임말입니까?"); explained.add(a)
    vague = [l for l in ls if VAGUE.search(l) and not re.search(r"\d", l)]
    if vague:
        q.append(f"'{vague[0][:28]}' — 구체적으로 얼마나, 어떻게 입니까?")
    plan = [l for l in ls if PLAN.search(l) and not WHENWHO.search(l)]
    if plan and kind in ("목록", "2단 카드", "절차"):
        q.append(f"'{plan[0][:28]}' — 언제까지, 누가 맡습니까?")
    return q[:4]


def find(slides):
    """→ {슬라이드 번호: [질문…]}"""
    explained = set()
    for sl in slides:                         # 'ABC(풀이)' 또는 '풀이(ABC)'로 이미 풀어 쓴 약어
        t = sl.get("title", "") + " " + sl.get("body", "")
        explained.update(re.findall(r"([A-Z]{2,6})\s*\(", t)); explained.update(re.findall(r"\(\s*([A-Z]{2,6})\s*\)", t))
    out = {}
    for i, sl in enumerate(slides):
        if sl.get("_qa"):
            continue
        q = for_slide(sl, explained)
        if q:
            out[i] = q
    return out


TAG = "메모: [예상 질문] "
ANS = "메모: [답변 초안] "
NEED = "(확인 필요) "


def answer(q, sl):
    """질문에 대한 답변 초안. 그 장의 원문(_src)과 내용에서 근거가 될 줄을 찾아 쓰고, 없으면 무엇을 준비할지 적는다."""
    src = [engine.plain(engine.strip_mark(l)).strip() for l in (sl.get("_src", "") + "\n" + sl.get("body", "")).splitlines()
           if l.strip() and not l.startswith("메모:") and not l.strip().startswith("[")]
    src = list(dict.fromkeys(src))
    m = re.match(r"'(.+?)'", q); key = m.group(1) if m else ""
    words = [w for w in re.findall(r"[가-힣A-Za-z]{2,}", key)][:4]
    near = [l for l in src if key and l[:28] != key and any(w in l for w in words)]
    def cut(s, n=60):
        return s if len(s) <= n else s[:n - 1] + "…"
    if "무엇과 견준" in q:
        hit = next((l for l in near + src if BASE.search(l) and re.search(r"\d", l)), "")
        return f"원문 기준: {cut(hit)}" if hit else NEED + "비교한 시점과 대상을 적어 두세요. 예) 전년 같은 기간 대비"
    if "단위가 무엇" in q:
        num = re.search(r"\d[\d,]*", key)
        hit = next((l for l in src if num and re.search(re.escape(num.group(0)) + r"\s*(?:%|건|명|원|일|개|회|배|점|억|만|천)", l)), "") if num else ""
        return f"원문 표기: {cut(hit)}" if hit else NEED + "단위(건 · 명 · 원 · % 등)를 숫자 옆에 적어 두세요."
    if "출처와 기준일" in q:
        if sl.get("_xl"):
            import os
            return f"출처: 엑셀 파일 '{os.path.basename(sl['_xl'])}'. 기준일은 파일의 작성일을 확인해 말씀드리겠습니다."
        hit = next((l for l in src if SOURCE.search(l)), "")
        return f"원문 표기: {cut(hit)}" if hit else NEED + "자료를 뽑은 곳(시스템 · 대장 이름)과 기준일을 준비하세요."
    if "줄임말" in q:
        ab = key
        hit = next((l for l in src if re.search(re.escape(ab) + r"\s*\(|\(\s*" + re.escape(ab), l)), "")
        return f"원문 풀이: {cut(hit)}" if hit else NEED + f"'{ab}'의 본딧말을 준비하세요."
    if "구체적으로 얼마나" in q:
        hit = next((l for l in near if re.search(r"\d", l)), "")
        return f"원문의 구체적 내용: {cut(hit)}" if hit else NEED + "횟수 · 대상 · 목표 수치로 답할 수 있게 준비하세요."
    if "언제까지, 누가" in q:
        hit = next((l for l in near + src if WHENWHO.search(l) and l[:28] != key), "")
        return f"원문의 일정 · 담당: {cut(hit)}" if hit else NEED + "완료 시점과 담당 부서를 정해 두세요."
    return NEED + "근거 자료를 준비하세요."


def apply(slides, found):
    """질문을 각 장의 발표자 메모에 넣고, 맨 뒤(맺음 앞)에 '예상 질문과 답변' 장을 만든다. → 새 슬라이드 목록"""
    out = []
    for i, sl in enumerate(slides):
        if sl.get("_qa"):
            continue
        sl = dict(sl)
        lines = [l for l in sl.get("body", "").splitlines() if not l.startswith(TAG)]
        lines = [l for l in lines if not l.startswith(ANS)]
        for q in found.get(i, []):
            lines += [TAG + q, ANS + answer(q, sl)]
        sl["body"] = "\n".join(lines)
        out.append(sl)
    rows = ["장 | 예상 질문 | 답변 준비"]
    for i in sorted(found):
        rows += [f"{i + 1} | {q.replace('|', '/')} | {answer(q, slides[i]).replace('|', '/')}" for q in found[i]]
    if len(rows) > 1:
        qa = dict(kind="표", title="예상 질문과 답변", body="\n".join(rows), _qa=True)
        at = len(out) - 1 if out and out[-1].get("kind") == "맺음" else len(out)
        out.insert(at, qa)
    return out
