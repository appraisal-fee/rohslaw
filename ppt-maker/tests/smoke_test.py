# -*- coding: utf-8 -*-
"""빌드 전 기능 확인: 글 나누기, 자동 정리, 디자인 14종 저장, 내 양식 저장"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import engine
import outline

TEXT = """업무 개선 계획 보고
원무팀
20261222

추진 배경

추진 배경과 방향
- 반복 업무에 드는 시간을 줄입니다. 서식을 하나로 맞췄습니다.
- 자료가 많습니다

현재 상태와 개선 방안
현재 상태
- 서식이 부서마다 다름
개선 방안
- 공통 서식으로 통일

분기별 일정
분기\t할 일
1분기\t조사
2분기\t확정

세부 과제
""" + "\n".join(f"- 세부 과제 {i}번은 담당자를 정하고 매달 진행 상황을 점검하여 다음 달 계획에 반영한다" for i in range(1, 12)) + """

감사합니다
"""

slides = outline.parse_outline(TEXT)
kinds = [s["kind"] for s in slides]
assert kinds == ["표지", "간지", "목록", "2단 카드", "표", "목록", "맺음"], kinds
tidy = outline.parse_outline(outline.tidy_text(TEXT))
assert [s["kind"] for s in tidy] == kinds
assert tidy[2]["body"].splitlines() == ["- 반복 업무에 드는 시간을 줄임", "- 서식을 하나로 맞췄음", "- 자료가 많음"], tidy[2]["body"]
assert engine.fmt_date("20240814") == "2024. 8. 14."

tmp = tempfile.mkdtemp()
for i, t in enumerate(engine.THEMES):
    n = engine.save_pptx(slides, t, os.path.join(tmp, f"d{i}.pptx"))
    assert n >= len(slides) + 1, (t["name"], n)      # 긴 목록은 다음 장으로 넘어가야 함
assert len(engine.THEMES) == 14

from pptx import Presentation
tpl = os.path.join(tmp, "tpl.pptx"); Presentation().save(tpl)
out = os.path.join(tmp, "out.pptx")
assert engine.save_with_template(slides, tpl, out) >= len(slides) and os.path.getsize(out) > 0
assert outline.read_file(out).strip()
# 2판: 새 종류, 일괄 설정, 점검, 추천, 메모
more = outline.parse_outline("""시험
부서

건수
[원]
진료 | 45
수납 | 25

일정
1분기 | 조사
2분기 | 확정
3분기 | 점검
메모: 발표자 메모
""")
assert [s["kind"] for s in more] == ["표지", "차트", "목록"], [s["kind"] for s in more]
assert engine.parse_chart(["[원]", "진료 | 45", "수납 | 1,250건"]) == ("원", ["진료", "수납"], [("값", [45.0, 1250.0])])
assert engine.suggest(more[2]) == "일정"
more += [dict(kind="절차", title="절차", body="접수: 창구\n확인: 부서\n회신: 7일"), dict(kind="숫자", title="성과", body="42% | 단축\n7일 | 회신"),
         dict(kind="일정", title="일정", body=more[2]["body"]), dict(kind="그림", title="그림", body="[그림] 없는파일.png")]
assert 6 in engine.check(more) and "" not in engine.check(more)
engine.set_opt(dict(scale=1.25, spacing=1.2, title_align="c", body_align="c", marker="num", primary="8B1E3F", accent="2E86AB",
                    footer="바닥글", show_no=False))
for i, t in enumerate(engine.THEMES):
    p = os.path.join(tmp, f"o{i}.pptx")
    assert engine.save_pptx(more + slides, t, p) >= len(more) + len(slides)
prs = Presentation(os.path.join(tmp, "o0.pptx"))
assert any(s.has_notes_slide and "발표자 메모" in s.notes_slide.notes_text_frame.text for s in prs.slides)
assert sum(1 for s in prs.slides for sh in s.shapes if getattr(sh, "has_chart", False) and sh.has_chart) == 1
assert "[원]" in outline.read_file(os.path.join(tmp, "o0.pptx"))      # 만든 PPT의 차트를 다시 읽을 수 있어야 함
engine.set_opt()
assert engine.save_with_template(more, tpl, out) >= len(more)

# 2.1판: 직접 그린 그림 모음, 자동 채우기
import art
assert len(art.ICONS) == 25
for name in art.ICONS:
    assert os.path.getsize(art.icon(name, "1E2761", "AEB9E6", 96)) > 0
assert art.pick("추진 일정") == "달력" and art.pick("예산 현황") == "돈" and art.pick("가나다") == ""
deck = [dict(kind="표지", title="보고", body="부서"), dict(kind="간지", title="추진 배경", body=""),
        dict(kind="목록", title="추진 일정", body="- 가\n- 나"), dict(kind="목록", title="가나다", body="- 가\n[삽화] 방패"),
        dict(kind="목록", title="교육 계획", body="- 가\n[삽화] 없음")]
def pics(page):
    return sum(1 for o in page.ops if o["op"] == "pic")
engine.set_opt()
assert [pics(p) for _, p in engine.build_pages(deck, engine.THEMES[0])] == [1, 1, 1, 1, 0]
engine.set_opt(dict(deco_art=False, auto_art=False))
assert [pics(p) for _, p in engine.build_pages(deck, engine.THEMES[0])] == [0, 0, 0, 1, 0]
engine.set_opt()
for i, t in enumerate(engine.THEMES):
    engine.save_pptx(deck, t, os.path.join(tmp, f"a{i}.pptx"))
assert "그림 모음에" in str(engine.check([dict(kind="목록", title="가", body="- 가\n[삽화] 없는그림")]))
assert "[삽화]" not in outline.read_file(os.path.join(tmp, "a0.pptx"))
assert engine.save_with_template(deck, tpl, out) == len(deck)

src = "".join(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", f), encoding="utf-8").read()
              for f in ("outline.py", "app.py", "engine.py", "art.py"))
for word in ("urllib", "http://", "https://", "socket", "requests"):
    assert word not in src, f"인터넷 관련 코드가 있습니다: {word}"
print("기능 확인 통과")
