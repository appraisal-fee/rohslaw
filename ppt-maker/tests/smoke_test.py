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
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "outline.py"), encoding="utf-8").read() \
    + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app.py"), encoding="utf-8").read()
for word in ("urllib", "http://", "https://", "socket", "requests"):
    assert word not in src, f"인터넷 관련 코드가 있습니다: {word}"
print("기능 확인 통과")
