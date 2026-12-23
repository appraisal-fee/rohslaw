# -*- coding: utf-8 -*-
"""문장으로 시키는 수정: "3번 장은 표 대신 카드로 바꾸고, 결론은 말투를 부드럽게"처럼 적은 글을
어느 장에 / 무엇을 할지로 풀어낸다. 전체를 다시 만들지 않고 그 장의 모양이나 말투만 바꾼다. (규칙으로만 알아듣는다)"""
import re

import engine
import flow
import outline

CLAUSE = re.compile(r"\s*(?:,|，|;|그리고|(?<=[고며])\s+(?=\d+\s*(?:번|장|쪽)|결론|마지막|표지|모든|전체|이 장))\s*")
NUMS = re.compile(r"(\d+)\s*(?:~|-|부터)\s*(\d+)\s*(?:번|장|쪽)|(\d+)\s*(?:번째|번|장|쪽)")
CHARTS = ((r"가로\s*막대", "가로막대"), (r"꺾은\s*선|추이|흐름", "꺾은선"), ("도넛", "도넛"), (r"원\s*그래프|파이", "원"), ("누적", "누적"), ("막대|그래프|차트", "막대"))
NOUN_M = {"모임", "책임", "담임", "부임", "취임", "위임", "선임", "연임", "신임", "재임", "타임", "게임", "프레임", "다음", "처음", "마음", "믿음", "웃음", "얼음", "걸음", "모음", "울음", "젊음", "죽음", "묶음", "지침", "방침", "아침", "기침", "이름", "구름", "여름", "흐름", "주름", "기름", "보름", "씨름", "노름", "걸음걸이"}


def looks_like(text):
    """낱말 하나가 아니라 '시키는 문장'인가"""
    t = text.strip()
    return bool(NUMS.search(t) or re.search(r"(바꿔|바꾸|줄여|나눠|숨겨|지워|삭제|부드럽게|간결하게|개조식|옮겨|복제|제목을|로 해|으로 해|강조|형광펜|밑줄|되살려|장[은을]\s|슬라이드[는를]\s)", t)) and len(t) >= 5


def targets(clause, slides, cur):
    out = []
    for m in NUMS.finditer(clause):
        if m.group(1):
            out += list(range(int(m.group(1)) - 1, int(m.group(2))))
        else:
            out.append(int(m.group(3)) - 1)
    body = [i for i, s in enumerate(slides) if s.get("kind") not in ("표지", "간지", "맺음")]
    if not out:
        if re.search(r"모든|전체|전부|모두", clause):
            out = body
        elif re.search(r"결론|마지막|끝\s*장|맺는", clause):
            c = [i for i in body if flow.role(slides[i]) == "결론"] or body[-1:]
            out = c[-1:]
        elif re.search(r"표지|첫\s*장", clause):
            out = [0] if slides else []
        elif re.search(r"이\s*장|지금|현재|여기", clause):
            out = [cur]
        else:
            q = re.search(r"['\"“‘]([^'\"”’]{2,})['\"”’]\s*(?:장|슬라이드)", clause)
            words = [q.group(1)] if q else []
            hit = [i for i, s in enumerate(slides) if any(w in s.get("title", "") for w in words)]
            if not hit:                                   # 제목의 낱말이 그대로 적혀 있으면 그 장
                hit = [i for i in body if len(slides[i].get("title", "").strip()) >= 2 and engine.plain(slides[i]["title"]).split(":")[0].strip() in clause]
            out = hit[:1] if hit else []
    return [i for i in dict.fromkeys(out) if 0 <= i < len(slides)]


def operation(clause):
    """→ (하는 일, 덧붙는 값) 또는 None"""
    c = clause
    m = re.search(r"제목(?:을|은)?\s*['\"“‘]?(.+?)['\"”’]?\s*(?:으로|로)\s*(?:바꿔|바꾸|고쳐|해)", c)
    if m:
        return "title", m.group(1).strip()
    q = re.search(r"['\"“‘]([^'\"”’]+)['\"”’]", c)
    if q and re.search(r"형광펜", c):
        return "mark", ("==", q.group(1))
    if q and re.search(r"밑줄", c):
        return "mark", ("__", q.group(1))
    if q and re.search(r"강조|굵게|진하게", c):
        return "mark", ("**", q.group(1))
    if re.search(r"숨김\s*풀|보이게|다시 보여", c):
        return "unhide", None
    if re.search(r"숨겨|숨기", c):
        return "hide", None
    if re.search(r"되살려|원래\s*내용|줄인\s*것", c):
        return "restore", None
    if re.search(r"복제|하나\s*더", c):
        return "dup", None
    if re.search(r"맨\s*앞", c):
        return "move", "first"
    if re.search(r"맨\s*뒤|맨\s*끝", c):
        return "move", "last"
    if re.search(r"앞으로|위로", c) and re.search(r"옮겨|올려|보내", c):
        return "move", "up"
    if re.search(r"뒤로|아래로", c) and re.search(r"옮겨|내려|보내", c):
        return "move", "down"
    if re.search(r"부드럽게|공손|정중|경어|습니다\s*체|높임", c):
        return "tone", "polite"
    if re.search(r"간결|개조식|짧은\s*말|끝말.*짧|함\s*체", c):
        return "tone", "terse"
    m = re.search(r"(\d)\s*줄", c)
    if m and re.search(r"줄여|줄이|만\s*남|로\s*해|로\s*줄", c):
        return "cut", int(m.group(1))
    if re.search(r"줄여|줄이|짧게|요약|간추", c):
        return "cut", 3
    if re.search(r"나눠|나누|쪼개|두\s*장", c):
        return "split", None
    if re.search(r"카드", c):
        m = re.search(r"카드\s*(\d)\s*개|(\d)\s*개(?:의)?\s*카드", c)
        return "cards", int(m.group(1) or m.group(2)) if m else 0
    if re.search(r"2\s*열|두\s*줄|두\s*칸", c):
        return "shape", "2열"
    if re.search(r"절차|단계|화살표|순서도", c):
        return "kind", "절차"
    if re.search(r"일정|타임라인|시간\s*줄|연표", c):
        return "kind", "일정"
    if re.search(r"큰\s*숫자|숫자\s*강조|숫자로", c):
        return "kind", "숫자"
    for pat, name in CHARTS:
        if re.search(pat, c) and not re.search(r"(그래프|차트|막대)\s*(?:대신|말고)", c):
            return "chart", name
    if re.search(r"표로|표\s*모양", c) and not re.search(r"표\s*(?:대신|말고)", c):
        return "kind", "표"
    if re.search(r"목록|글머리|위에서\s*아래", c):
        return "shape", "기본"
    if re.search(r"지워|삭제|빼\s*줘|없애", c):
        return "delete", None
    return None


def parse(text, slides, cur):
    """→ ([(장 번호들, 하는 일, 값, 그 대목)], [알아듣지 못한 대목])"""
    acts, lost, last = [], [], None
    for clause in [c.strip() for c in CLAUSE.split(text) if c and c.strip()]:
        op = operation(clause); tg = targets(clause, slides, cur)
        if not op:
            lost.append(clause); continue
        if not tg:
            tg = last if last is not None and not NUMS.search(clause) else ([cur] if 0 <= cur < len(slides) else [])
        if not tg:
            lost.append(clause); continue
        acts.append((tg, op[0], op[1], clause)); last = tg
    return acts, lost


# ── 말투
def _jong(ch):
    c = ord(ch)
    return (c - 0xAC00) % 28 if 0xAC00 <= c <= 0xD7A3 else -1


def polite(s):
    """'~함 / ~임 / ~있음'을 '~합니다 / ~입니다 / ~있습니다'로"""
    t = s.rstrip(); dot = t.endswith("."); t = t.rstrip(".").rstrip()
    if len(t) < 2 or any(t.endswith(n) for n in NOUN_M):
        return s
    last = t[-1]
    if last == "음" and _jong(t[-2]) > 0:
        return t[:-1] + "습니다" + ("." if dot else "")
    if last in "함됨임짐킴림줌봄옴름" and _jong(last) == 16 and (t[-2] == " " or 0xAC00 <= ord(t[-2]) <= 0xD7A3):
        return t[:-1] + chr(ord(last) - 16 + 17) + "니다" + ("." if dot else "")
    for a, b in (("한다", "합니다"), ("된다", "됩니다"), ("이다", "입니다"), ("있다", "있습니다"), ("없다", "없습니다"), ("예정", "예정입니다"), ("계획", "계획입니다"), ("필요", "필요합니다")):
        if t.endswith(a):
            return t[:-len(a)] + b + ("." if dot else "")
    return s


def terse(s):
    return outline.short_ending(s)


def retone(sl, how):
    """그 장의 내용 줄 끝말을 바꾼다. → 바꾼 줄 수"""
    f = polite if how == "polite" else terse; n = 0; out = []
    for l in sl.get("body", "").split("\n"):
        if not l.strip() or engine.MEMO.match(l) or l.strip().startswith("[") or "|" in l or "\t" in l:
            out.append(l); continue
        text = engine.strip_mark(l); new = f(text)
        if new != text and text:
            at = l.rfind(text); l = l[:at] + new if at >= 0 else l; n += 1
        out.append(l)
    sl["body"] = "\n".join(out)
    return n


def to_cards(sl, count=0):
    """표를 비교 카드로: 칸마다 카드 하나 (줄 이름: 값). 두 칸짜리 표는 줄마다 카드 하나. → 됐는지"""
    ls = engine.body_lines(sl.get("body", ""))
    rows = engine.parse_rows([l for l in ls if "|" in l or "\t" in l])
    if len(rows) < 2 or len(rows[0]) < 2:
        return False
    memo = [l for l in sl["body"].splitlines() if engine.MEMO.match(l)]
    out = []
    if len(rows[0]) == 2:
        for r in (rows[1:] if len(rows) > 2 else rows)[:count or 6]:
            out += [f"□ {r[0]}", f"  ○ {r[1] if len(r) > 1 else ''}"]
    else:
        for c in range(1, min(len(rows[0]), (count or 4) + 1)):
            out.append(f"□ {rows[0][c]}")
            out += [f"  ○ {r[0]}: {r[c]}" for r in rows[1:] if c < len(r) and r[c].strip()]
    sl["kind"] = "2단 카드"; sl["body"] = "\n".join(out + memo + ["메모: [원문 표] " + " | ".join(r) for r in rows])
    return True
