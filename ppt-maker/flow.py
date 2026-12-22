# -*- coding: utf-8 -*-
"""논리 흐름: 장 제목으로 역할(배경·현황·문제·대책·일정·효과…)을 짐작해 빠진 고리를 찾고, 결론부터 말하는 순서로 바꾼다."""
import re

ROLES = [   # (역할, 제목에서 찾는 말) — 위에서부터 먼저 맞는 것
    ("결론", r"결론|요청|건의|결정|의결|승인|맺음말|제언|핵심 요약"),
    ("배경", r"배경|목적|필요성|개요|취지|경위"),
    ("효과", r"효과|기대|성과"),
    ("예산", r"예산|비용|소요|재원|인력|견적"),
    ("일정", r"일정|로드맵|시기|단계별|향후"),
    ("대책", r"방안|대책|해결"),
    ("문제", r"문제|원인|쟁점|한계|미흡|애로|위험|리스크"),
    ("현황", r"현황|실태|현재|통계|분석|실적|경과|추이|결과"),
    ("대책", r"계획|추진|전략|과제|조치|대응|개선"),
]
NAMES = {"결론": "결론 · 요청 사항", "효과": "기대 효과", "예산": "소요 예산", "일정": "추진 일정", "대책": "개선 방안", "문제": "문제점", "현황": "현황", "배경": "추진 배경"}
FRONT = ["결론", "대책", "효과", "일정", "예산", "문제", "현황", "배경"]      # 결론부터 말하는 순서
SKIP = ("표지", "간지", "맺음")


def role(sl):
    if sl.get("kind") in SKIP:
        return ""
    if sl.get("_sum"):
        return "결론"
    t = sl.get("title", "")
    for name, rx in ROLES:
        if re.search(rx, t):
            return name
    return "일정" if sl.get("kind") == "일정" else ""


def check(slides):
    """→ ([알림…], [넣으면 좋은 장 (역할, 넣을 자리)])"""
    roles = [role(s) for s in slides]
    has = {r: [i for i, x in enumerate(roles) if x == r] for r in NAMES}
    body = [s for s in slides if s.get("kind") not in SKIP]
    if len(body) < 3 or sum(1 for r in roles if r) < 2:
        return [], []
    msgs, add = [], []
    last = lambda r: has[r][-1] + 1
    end = len(slides) - 1 if slides and slides[-1].get("kind") == "맺음" else len(slides)
    if has["문제"] and not has["대책"]:
        msgs.append("문제점은 있는데 대책(개선 방안)이 없습니다."); add.append(("대책", last("문제")))
    if has["대책"] and not has["일정"]:
        msgs.append("대책은 있는데 언제 할지(추진 일정)가 없습니다."); add.append(("일정", last("대책")))
    if has["대책"] and not has["효과"]:
        msgs.append("대책은 있는데 무엇이 좋아지는지(기대 효과)가 없습니다."); add.append(("효과", end))
    if (has["대책"] or has["문제"]) and not has["현황"] and not has["배경"]:
        msgs.append("현황이나 배경 없이 바로 문제·대책으로 들어갑니다."); add.append(("현황", min((has["문제"] + has["대책"]))))
    if has["대책"] and has["문제"] and has["대책"][0] < has["문제"][0] and not has["결론"]:
        msgs.append(f"대책({has['대책'][0] + 1}장)이 문제점({has['문제'][0] + 1}장)보다 먼저 나옵니다.")
    if has["대책"] and not has["예산"] and len(body) >= 6:
        msgs.append("대책에 드는 비용·인력(소요 예산)이 없습니다.")
    if not has["결론"] and len(body) >= 4:
        msgs.append("결론이나 요청 사항을 정리한 장이 없습니다."); add.append(("결론", end))
    return msgs, add


def add_missing(slides, add):
    """빠진 장의 틀(제목만 있는 빈 장)을 넣는다. → 새 슬라이드 목록"""
    out = list(slides)
    for r, at in sorted(add, key=lambda x: -x[1]):
        out.insert(min(at, len(out)), dict(kind="목록", title=NAMES[r], body=""))
    return out


def front_loaded(slides):
    """결론부터 말하는 순서로 다시 놓는다. 간지는 뺀다. → 새 슬라이드 목록"""
    head = [s for s in slides[:1] if s.get("kind") == "표지"]
    tail = [s for s in slides if s.get("kind") == "맺음"][-1:]
    body = [s for s in slides if s.get("kind") not in SKIP]
    rank = {r: i for i, r in enumerate(FRONT)}
    keyed, cur = [], len(FRONT) - 2.5                 # 역할을 모르는 장은 바로 앞 장을 따라간다 (맨 앞이면 문제 앞쯤에)
    for i, s in enumerate(body):
        if role(s) in rank:
            cur = rank[role(s)]
        keyed.append((cur, i, s))
    return head + [s for _, _, s in sorted(keyed, key=lambda k: (k[0], k[1]))] + tail


def brief(slides, n=3):
    """윗분용 짧은 판: 표지 + 결론·대책·효과 순으로 n장"""
    head = [s for s in slides[:1] if s.get("kind") == "표지"]
    body = [s for s in front_loaded(slides) if s.get("kind") not in SKIP and s.get("body", "").strip()]
    return head + body[:n]


STORY = ["배경", "현황", "문제", "대책", "일정", "예산", "효과", "결론"]      # 차근차근 설명하는 순서
TAIL = ("_qa", "_gl")


def story(slides):
    """배경부터 차근차근 설명하는 순서로 다시 놓는다. 간지가 있으면 간지로 나뉜 묶음 안에서만 옮긴다.

    역할을 짐작하지 못한 장은 바로 앞 장을 따라간다(앞 장의 딸린 장으로 본다). → 새 슬라이드 목록
    """
    rank = {r: i for i, r in enumerate(STORY)}
    head = [s for s in slides[:1] if s.get("kind") == "표지"]
    rest = slides[len(head):]
    pinned = [s for s in rest if s.get("_sum") or s.get("_prev")]                 # 요약 · 지난 보고와 달라진 점은 앞에 둔다
    tail = [s for s in rest if s.get("kind") == "맺음" or any(s.get(k) for k in TAIL)]
    body = [s for s in rest if not any(s is x for x in pinned + tail)]
    blocks = [[]]
    for s in body:
        if s.get("kind") == "간지":
            blocks.append([s])
        else:
            blocks[-1].append(s)
    out = []
    for b in blocks:
        lead = [s for s in b[:1] if s.get("kind") == "간지"]
        items = b[len(lead):]
        keyed, cur = [], -1
        for i, s in enumerate(items):
            r = role(s)
            if r in rank:
                cur = rank[r]
            keyed.append((cur, i, s))
        out += lead + [s for _, _, s in sorted(keyed, key=lambda k: (k[0], k[1]))]
    return head + pinned + out + tail


def suggestions(slides):
    """→ [(이름, 설명, 새 순서)] 지금과 다른 것만"""
    same = lambda a, b: len(a) == len(b) and all(x is y for x, y in zip(a, b))
    out = []
    if sum(1 for s in slides if role(s)) < 2:
        return out
    a = story(slides)
    if not same(a, slides):
        out.append(("차근차근 설명하는 순서", "배경 → 현황 → 문제 → 대책 → 일정 → 예산 → 효과 → 결론. 교육이나 처음 듣는 사람에게 맞습니다.", a))
    b = front_loaded(slides)
    if not same(b, slides) and not same(b, a):
        out.append(("결론부터 말하는 순서", "결론 → 대책 → 효과 → 일정 → 예산 → 문제 → 현황 → 배경. 윗분 보고에 맞습니다. 간지는 뺍니다.", b))
    return out
