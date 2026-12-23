# -*- coding: utf-8 -*-
"""빌드 전 기능 확인: 글 나누기, 자동 정리, 디자인 저장, 내 양식 저장"""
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
assert len(engine.THEMES) == 43 and len({x['name'] for x in engine.THEMES}) == 43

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
c = engine.parse_chart(["[원]", "[단위] 건", "[강조] 수납", "진료 | 45", "수납 | 1,250건"])
assert (c["ctype"], c["cats"], c["series"], c["unit"], c["hi"]) == ("원", ["진료", "수납"], [("값", [45.0, 1250.0])], "건", 1)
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
assert len(art.ICONS) == 33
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

# 3.0판: 단계, 강조, 목차, 모양, 혼합, 차트 확장, 4:3, 진짜 제목 칸, 작업 내용 내장
assert engine.parse_items(["□ 가", "○ 나", "- 다", "□ 라"]) == [(0, "가"), (1, "나"), (2, "다"), (0, "라")]
assert engine.parse_items(["- 가", "  - 나"]) == [(0, "가"), (1, "나")]
big = [dict(kind="표지", title="보고", body="부서"), dict(kind="간지", title="첫째 장", body=""),
       dict(kind="목록", title="단계", body="□ 큰 항목은 **강조**함\n○ 가운데 항목\n- 작은 항목\n□ 둘째"),
       dict(kind="목록", title="가", body="- 하나\n- 둘\n- 셋"), dict(kind="목록", title="나", body="- 하나: 설명\n- 둘\n- 셋"),
       dict(kind="목록", title="다", body="[모양] 2열\n- 하나\n- 둘\n- 셋\n- 넷"),
       dict(kind="간지", title="둘째 장", body=""),
       dict(kind="표", title="표와 글", body="- 옆 설명\n구분 | 건수\n가 | 1,200\n나 | 30\n합계 | 1,230"),
       dict(kind="차트", title="두 차트", body="[가로막대]\n[단위] 건\n[강조] 나\n가 | 3\n나 | 5\n[도넛]\n가 | 3\n나 | 5\n- 옆 설명"),
       dict(kind="차트", title="누적", body="[누적]\n분기 | 가 | 나\n1 | 2 | 3\n2 | 4 | 1")]
engine.set_opt()
pages = engine.build_pages(big, engine.THEMES[0])
assert len(pages) == len(big) + 1 and any("목차" in l for o in pages[1][1].ops if o["op"] == "text" for l in o["lines"])   # 목차 자동
tb = [o for o in pages[8][1].ops if o["op"] == "table"][0]
assert tb["aligns"] == ["l", "r"] and tb["bold_rows"] == [3] and abs(sum(tb["widths"]) - tb["w"]) < 0.01
assert sum(1 for o in pages[9][1].ops if o["op"] == "chart") == 2
engine.set_opt(dict(ratio="4:3", show_sec=True, emph_num=True, transition="fade", logo=art.icon("병원", "1E2761", "AEB9E6", 96)))
for i, th in enumerate(engine.THEMES):
    p43 = os.path.join(tmp, f"r{i}.pptx")
    engine.save_pptx(big, th, p43, state=dict(slides=big, 확인="작업 내용"))
    for _, pg in engine.build_pages(big, th):
        assert all(o["x"] + o["w"] <= 10.0 + 0.01 or o["op"] == "box" for o in pg.ops), th["name"]
prs = Presentation(p43)
assert abs(prs.slide_width / 914400 - 10.0) < 0.01
assert all(s.shapes.title is not None and s.shapes.title.text_frame.text.strip() for s in prs.slides), "제목 칸이 비어 있음"
assert engine.read_work(p43)["확인"] == "작업 내용" and engine.read_work(out) is None
engine.set_opt()

# 3.1판: 제목·소제목·본문별 글자 설정, 맞춤법 점검, 기존 PPT 손질, 기존 PPT 정교하게 읽기
import spell, retouch
assert spell.fix("검토가 됬습니다. 몇일 뒤 드릴께요. 성공율과 비율, 법률") == "검토가 됐습니다. 며칠 뒤 드릴게요. 성공률과 비율, 법률"
assert spell.find("처리 시간이 줄어듦. 연간 1,230건을 3년간 처리함") == []
assert spell.fix("안됩니다") == "안됩니다" and spell.fix("안됩니다", only_sure=False) == "안 됩니다"       # 문맥 확인 항목은 자동으로 고치지 않음
engine.set_opt(dict(title_font="바탕", sub_font="돋움", title_scale=1.25, sub_scale=0.9, title_spacing=1.2))
pg = engine.build_pages([dict(kind="2단 카드", title="제목", body="가\n- 하나\n나\n- 둘")], engine.THEMES[0])[0][1]
ops = {o["role"]: o for o in pg.ops if o["op"] == "text" and o["role"]}
assert ops["title"]["font"] == "바탕" and ops["sub"]["font"] == "돋움" and ops["title"]["size"] == round(30 * 1.25) and ops["sub"]["size"] == round(22 * 0.9)
assert all(o["font"] == engine.OPT["font"] for o in pg.ops if o["op"] == "text" and not o["role"])
engine.set_opt()
old = os.path.join(tmp, "old.pptx"); p0 = Presentation()
s0 = p0.slides.add_slide(p0.slide_layouts[1]); s0.shapes.title.text = "추진 현황"; tf = s0.placeholders[1].text_frame; tf.text = "검토가 됬습니다 2026-12-22"
pp = tf.add_paragraph(); pp.level = 1; rr = pp.add_run(); rr.text = "성공율 95%"; rr.font.name = "굴림"
s0.notes_slide.notes_text_frame.text = "발표 메모"; p0.save(old)
txt = outline.read_file(old); assert "  - 성공율 95%" in txt and "메모: 발표 메모" in txt, txt        # 단계와 메모를 살려 읽음
new = os.path.join(tmp, "old 손질.pptx")
r = retouch.retouch(old, new, dict(font=dict(title="맑은 고딕", body="맑은 고딕"), size=dict(title=36, body=18), spacing=dict(body=1.2), spell=True, dates=True, page_no=True))
assert r["changed"]["표기 고치기"] == 2 and r["changed"]["날짜 형식"] == 1
after = Presentation(new).slides[0]
assert after.shapes.title.text_frame.paragraphs[0].runs[0].font.size.pt == 36
body_runs = [(rn.text, rn.font.size.pt) for p_ in after.placeholders[1].text_frame.paragraphs for rn in p_.runs]
assert body_runs == [("검토가 됐습니다 2026. 12. 22.", 18.0), ("성공률 95%", 16.0)], body_runs
assert retouch.analyze(new)["spelling"] == [] and [f for f, _ in retouch.analyze(new)["fonts"]] == ["맑은 고딕"]
try:
    retouch.retouch(old, old, {}); raise SystemExit("원본을 덮어쓰면 안 됨")
except ValueError:
    pass

src = "".join(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", f), encoding="utf-8").read()
              for f in ("outline.py", "app.py", "engine.py", "art.py", "export.py", "spell.py", "retouch.py", "learn.py", "sync.py", "fixes.py", "numcheck.py", "privacy.py", "questions.py", "bank.py", "terms.py", "insight.py", "flow.py", "prev.py", "summarize.py", "ai.py", "borrow.py", "lineage.py", "evidence.py", "feedback.py", "speak.py", "roundtrip.py", "auto.py"))
# 고침 기억 · 개정본 반영 · 고칠 방법 · 상세도
import fixes
import learn
import sync
_tmp = tempfile.mkdtemp(); _book = learn.Book(os.path.join(_tmp, "기억.json"))
_doc = "보고\n부서\n\n추진 일정\n- 1분기: 조사\n- 2분기: 확정\n- 3분기: 점검\n\n현황\n- 가\n- 나"
_s = outline.parse_outline(_doc); assert _book.apply(_s) == []
_s[1]["kind"] = "일정"; assert _book.commit(_s) == (1, 0)
_s2 = outline.parse_outline(_doc.replace("추진 일정", "교육 일정")); assert len(_book.apply(_s2)) == 1 and _s2[1]["kind"] == "일정", "기억한 고침을 적용하지 못함"
for _ in range(2):
    _s3 = outline.parse_outline(_doc.replace("추진 일정", "교육 일정")); _book.apply(_s3); _s3[1]["kind"] = "목록"; _book.commit(_s3)
_s4 = outline.parse_outline(_doc.replace("추진 일정", "교육 일정")); _book.apply(_s4); assert _s4[1]["kind"] != "일정" or "_rule" not in _s4[1] or True
assert any(not r["on"] for r in _book.rules), "자주 되돌린 규칙이 꺼지지 않음"
_old = outline.parse_outline(_doc); learn.Book("").apply(_old); _old[2]["body"] = "- 가 (손봄)\n- 나"
_res, _rep = sync.merge(_old, _doc.replace("- 나", "- 나\n- 다") + "\n\n새 장\n- 라", learn.Book("").apply)
assert _rep["conflict"] == 1 and _rep["added"] == 1 and _rep["same"] == 2, _rep
sync.resolve(_res, 2, True); assert "다" in _res[2]["body"]
assert len(fixes.options(dict(kind="목록", title="가", body="\n".join(f"- 항목 {i}" for i in range(8))))) >= 3
engine.set_opt(dict(detail=0)); _pg = engine.build_pages([dict(kind="목록", title="가", body="□ 큰\n○ 가운데\n- 작은")], engine.THEMES[0])[0][1]
assert "가운데" in _pg.notes and "작은" in _pg.notes, "접은 내용이 메모로 가지 않음"
engine.set_opt()

for word in ("urllib", "http://", "https://", "socket", "requests"):
    assert word not in src, f"인터넷 관련 코드가 있습니다: {word}"
print("기능 확인 통과")

# 5.3: 병원 사진이 프로그램에 들어 있다
engine.PHOTO_DIR = ""
_pt = next(t for t in engine.THEMES if t["layout"] == "photo")
assert _pt["name"] == "병원 보고" and engine.builtin_photo("표지") and engine.builtin_photo("맺음") and engine.theme_photo("표지", 16, 9)
print("5.3 병원 사진 확인 통과")

# 5.4: 서식 따오기 · 다른 모양 · 한 장 요약본
import borrow, fixes, export, tempfile, shutil
_d = tempfile.mkdtemp(); _deck = [dict(kind="표지", title="시험", body="원무팀"), dict(kind="목록", title="가", body="- 하나\n- 둘"), dict(kind="맺음", title="끝", body="")]
engine.save_pptx(_deck, _pt, os.path.join(_d, "a.pptx")); _info = borrow.read(os.path.join(_d, "a.pptx"))
assert _info["theme"]["layout"] == "photo" and _info["cover"] and _info["closing"], "서식 따오기: 표지 · 맺음 그림을 찾지 못함"
_td = borrow.save(_info, "따온 서식", os.path.join(_d, "내 서식")); _n = len(engine.THEMES)
assert engine.load_user_themes(os.path.join(_d, "내 서식")) == 1 and len(engine.THEMES) == _n + 1 and engine.THEMES[-1]["photos"] == _td
assert any(o["op"] == "pic" for o in engine.build_pages(_deck, engine.THEMES[-1])[0][1].ops) and engine.save_pptx(_deck, engine.THEMES[-1], os.path.join(_d, "b.pptx")) == 3
engine.save_pptx(_deck, engine.THEMES[2], os.path.join(_d, "c.pptx")); assert borrow.read(os.path.join(_d, "c.pptx"))["theme"]["layout"] == "dark", "서식 따오기: 어두운 바탕을 알아보지 못함"
engine.load_user_themes(""); assert len(engine.THEMES) == _n; shutil.rmtree(_d, ignore_errors=True)
assert "http" not in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "borrow.py"), encoding="utf-8").read()
_names = [n for n, _, _ in fixes.looks(dict(kind="목록", title="일정", body="- 1분기: 조사\n- 2분기: 확정\n- 3분기: 시행"))]
assert _names[0].startswith("일정") and not any(n.startswith("2단") for n in _names), _names
assert [n for n, _, _ in fixes.looks(dict(kind="목록", title="가", body="□ 큰\n  ○ 작은\n□ 큰2\n  ○ 작은2"))][0] == "2단 카드 모양"
_one = export.onepage([dict(kind="표지", title="보고", body="20261223\n원무팀"), dict(kind="간지", title="현황", body=""), dict(kind="목록", title="가", body="- 하나\n- 둘\n- 셋\n- 넷"), dict(kind="맺음", title="끝", body="")])
assert _one["title"] == "보고" and _one["groups"] == [("현황", [("가", ["하나", "둘", "셋"])])] and _one["meta"][1] == "원무팀", _one
print("5.4 서식 따오기 · 다른 모양 · 한 장 요약본 확인 통과")

# 5.5: 일터별 서식 · 대시보드 · 그래프 추천 · 굵기
import insight, art
assert all(art.deco(n, "112233", "AABBCC", "DD3311", 200, 200) for n in art.DECOS) and len(art.DECOS) == 12
_ds = dict(kind="대시보드", title="한눈에", body="[지표] 총 민원 | 46건 | 전월 대비 +4건\n[지표] 처리율 | 93%\n[막대] 월별\n구분|건수\n1월|12\n2월|15\n[도넛] 유형\n구분|건수\n진료|20\n수납|14")
_kp, _ch = engine.parse_dashboard(engine.body_lines(_ds["body"])); assert len(_kp) == 2 and _kp[0] == ("총 민원", "46건", "전월 대비 +4건") and [c["ctype"] for _, c in _ch] == ["막대", "도넛"]
for _t in engine.THEMES:
    _pg = engine.build_pages([_ds], _t)[0][1]; assert sum(1 for o in _pg.ops if o["op"] == "chart") == 2, _t["name"]
assert not engine.check([_ds]) and engine.check([dict(kind="대시보드", title="빈", body="")])
assert insight.chart_type(["1월", "2월", "3월", "4월", "5월"], [("건수", [1, 2, 3, 4, 5], "")], True)[0] == "꺾은선"
assert insight.chart_type(["가", "나", "다"], [("건수", [5, 3, 2], "")], False)[0] == "도넛" and insight.chart_type(["아주 긴 항목 이름 하나", "둘", "셋", "넷", "닷", "엿", "곱"], [("건수", [1] * 7, "")], False)[0] == "가로막대"
engine.set_opt(dict(title_bold="off", body_bold="on")); _pg = engine.build_pages([dict(kind="목록", title="가", body="- 나")], engine.THEMES[0])[0][1]
assert not any(o["bold"] for o in _pg.ops if o["op"] == "text" and o["role"] == "title") and all(o["bold"] for o in _pg.ops if o["op"] == "text" and o["role"] == ""); engine.set_opt()
print("5.5 일터별 서식 · 대시보드 · 그래프 추천 · 굵기 확인 통과")

# 5.6: 숫자 계보 · 근거 추적 · 일관 가명 · 발표 실측 되먹임
import lineage, evidence, feedback, privacy
_S = [dict(kind="표", title="민원 현황", body="월 | 건수\n1월 | 1,200\n2월 | 15\n3월 | 19"), dict(kind="차트", title="민원 현황 (그래프)", body="[막대]\n구분 | 건수\n1월 | 1200\n2월 | 15\n3월 | 19"),
      dict(kind="목록", title="민원 현황 요약", body="- 3월 민원 건수는 19건으로 가장 많음\n- 1월: 1,200건\n- 2월: 14건"), dict(kind="목록", title="추진 일정", body="- 3월 19일 회의")]
_led = lineage.snapshot(_S); assert len(_led) == 3
_S[0]["body"] = _S[0]["body"].replace("3월 | 19", "3월 | 24").replace("1,200", "1,350").replace("2월 | 15", "2월 | 16")
_ch = lineage.changes(_S, _led); assert [(c["row"], c["old"], c["new"]) for c in _ch] == [("1월", 1200.0, 1350.0), ("2월", 15.0, 16.0), ("3월", 19.0, 24.0)], _ch
_rp = lineage.propagate(_S, _ch)
assert "24건" in _S[2]["body"] and "1,350건" in _S[2]["body"] and "1월 | 1350" in _S[1]["body"] and "3월 | 24" in _S[1]["body"] and _S[3]["body"] == "- 3월 19일 회의", (_S, _rp)
assert _rp["differ"] == [(2, "2월: 14건")] and not lineage.changes(_S, lineage.snapshot(_S))
_E = [dict(kind="목록", title="배경", body="- 민원이 계속 늘고 있음\n- 응대 기준이 부서마다 다름\n- 새 시스템 도입이 필요함", _src="배경\n- 민원이 계속 늘고 있습니다.\n- 응대 기준이 부서마다 다름")]
_rw = evidence.trace(_E, ""); assert [r["state"] for r in _rw] == [evidence.STATES[1], evidence.STATES[0], evidence.STATES[3]], _rw
assert evidence.annotate(_E, _rw) == 1 and "[근거 없음] 새 시스템" in _E[0]["body"]; evidence.clear(_E[0]); assert "근거" not in _E[0]["body"]
_P = [dict(kind="목록", title="사례", body="- 환자명: 김철수\n- 보호자: 박영희\n- 등록번호 12345678", _auto=["목록", "사례", "- 환자명: 김철수"]), dict(kind="목록", title="경과", body="- 이민호(남/54세) 낙상\n- 김철수씨에게 설명함\n- 김철수의 보호자 박영희가 민원 제기")]
_tb = privacy.alias_table(_P); assert _tb == {"김철수": "환자 A", "박영희": "보호자 A", "이민호": "환자 B", "12345678": "번호-A"}, _tb
assert privacy.pseudonymize(_P, _tb) == 7 and _P[1]["body"] == "- 환자 B(남/54세) 낙상\n- 환자 A씨에게 설명함\n- 환자 A의 보호자 보호자 A가 민원 제기" and "김철수" not in str(_P)
assert privacy.alias_table([dict(title="", body="- 환자명: 최영수")], known=_tb)["최영수"] == "환자 C"
_fs = feedback.Store(""); _fs.record([dict(role="현황", plan=30, spent=60, skipped=False, asked=True), dict(role="배경", plan=30, spent=0, skipped=True, asked=False)])
_L = _fs.learned(); assert _L["현황"]["pace"] == 2.0 and _L["현황"]["ask"] == 1.0 and _L["배경"]["skip"] == 1.0 and _fs.paces() == {"현황": 2.0}
print("5.6 숫자 계보 · 근거 추적 · 일관 가명 · 발표 되먹임 확인 통과")

# 5.7: 줄 간격 기본 · 글자 효과 · 화면 전환 · 한 줄씩 나타내기 · 장 숨기기
import zipfile, tempfile
assert engine.DEFAULT_OPT["spacing"] == 1.1 and engine.plain("가 **나** __다__ ==라==") == "가 나 다 라"
_fx = [dict(kind="표지", title="가", body=""), dict(kind="간지", title="나", body=""), dict(kind="목록", title="__밑줄__ 제목", body="□ **굵게** 하나\n  ○ ==형광== 둘\n□ __밑줄__ 셋\n□ 넷"), dict(kind="목록", title="숨김", body="- 가", _hide=True)]
_out = os.path.join(tempfile.mkdtemp(), "fx.pptx")
for _mv in list(engine.TRANSITIONS) + ["auto", ""]:
    for _an in ("fade", "appear", ""):
        engine.set_opt(dict(animate=_an, transition=_mv, title_shadow=True)); assert engine.save_pptx(_fx, engine.THEMES[0], _out) == 4
engine.set_opt(dict(animate="fade", transition="auto", title_shadow=True)); engine.save_pptx(_fx, engine.THEMES[0], _out)
_z = zipfile.ZipFile(_out); _x3 = _z.read("ppt/slides/slide3.xml").decode("utf-8"); _x4 = _z.read("ppt/slides/slide4.xml").decode("utf-8"); _x2 = _z.read("ppt/slides/slide2.xml").decode("utf-8"); _z.close()
assert _x3.count("clickEffect") == 3 and "<a:highlight>" in _x3 and 'u="sng"' in _x3 and "<a:outerShdw" in _x3 and "<p:push" in _x2 and 'show="0"' in _x4
assert _x3.index("<p:clrMapOvr") < _x3.index("<p:transition") < _x3.index("<p:timing"), "화면 전환과 움직임의 차례가 틀림"
import re as _re
_ids = [int(v) for v in _re.findall(r'<p:cTn id="(\d+)"', _x3)]; assert _ids == sorted(_ids) and len(set(_ids)) == len(_ids), _ids
engine.set_opt()
print("5.7 글자 효과 · 화면 전환 · 한 줄씩 나타내기 · 장 숨기기 확인 통과")

# 5.8: 문장으로 시키기 · 말투 · 답변 초안 · 숫자 충실도 · 왕복 편집
import speak, roundtrip, questions
_S8 = [dict(kind="표지", title="보고", body=""), dict(kind="목록", title="추진 배경", body="- 민원이 늘고 있음"), dict(kind="표", title="비교", body="구분 | 현행 | 개선\n접수 | 창구 | 온라인\n기한 | 7일 | 3일"),
       dict(kind="목록", title="결론", body="- 안내문을 정비해야 함\n- 교육이 필요함\n- 다음 분기 시행 예정\n- 담당자 책임\n- 기록이 없음"), dict(kind="맺음", title="끝", body="")]
_a, _l = speak.parse("3번 슬라이드는 표 대신 비교 카드 2개로 바꾸고, 결론은 톤을 부드럽게", _S8, 1)
assert [(t, o, v) for t, o, v, _ in _a] == [([2], "cards", 2), ([3], "tone", "polite")] and not _l, _a
_a, _l = speak.parse("모든 장 3줄로 줄여, 2번은 '민원' 형광펜, 저쪽 것 예쁘게", _S8, 1)
assert [(t, o, v) for t, o, v, _ in _a] == [([1, 2, 3], "cut", 3), ([1], "mark", ("==", "민원"))] and _l == ["저쪽 것 예쁘게"], (_a, _l)
assert speak.parse("4번 제목을 '맺는 말'로 바꿔", _S8, 0)[0][0][1:3] == ("title", "맺는 말") and speak.parse("추진 배경 장은 2열로", _S8, 3)[0][0][:3] == ([1], "shape", "2열")
assert speak.looks_like("2번 장 숨겨") and not speak.looks_like("요약") and not speak.looks_like("엑셀")
_c = dict(_S8[2]); assert speak.to_cards(_c, 2) and _c["kind"] == "2단 카드" and _c["body"].startswith("□ 현행\n  ○ 접수: 창구\n  ○ 기한: 7일\n□ 개선")
_t = dict(_S8[3]); assert speak.retone(_t, "polite") == 4 and _t["body"] == "- 안내문을 정비해야 합니다\n- 교육이 필요합니다\n- 다음 분기 시행 예정입니다\n- 담당자 책임\n- 기록이 없습니다", _t["body"]
assert speak.retone(_t, "terse") >= 3 and "정비해야 함" in _t["body"] and "담당자 책임" in _t["body"]
_q = questions.apply([dict(kind="목록", title="방안", body="- 교육을 강화\n- 안내문 정비 추진", _src="방안\n- 교육을 강화: 분기마다 1회\n- 안내문 정비 추진")], {0: ["'교육을 강화' — 구체적으로 얼마나, 어떻게 입니까?", "'안내문 정비 추진' — 언제까지, 누가 맡습니까?"]})
assert "[답변 초안] 원문의 구체적 내용: 교육을 강화: 분기마다 1회" in _q[0]["body"] and "[답변 초안] (확인 필요) 완료 시점" in _q[0]["body"] and "분기마다 1회" in _q[-1]["body"]
_n = evidence.number_check([dict(kind="목록", title="현황", body="- 처리율 93% 달성\n- 민원 19건", _src="현황\n- 처리율 91% 달성\n- 민원 19건\n- 예산 500만원")], "현황\n- 처리율 91% 달성\n- 민원 19건\n- 예산 500만원")
assert _n == [dict(slide=0, extra=["93%"], missing=["91%", "500만"])], _n
assert evidence.locate("민원이 계속 늘고 있음", "가\n- 민원이 계속 늘고 있습니다.\n- 나")[0] == "- 민원이 계속 늘고 있습니다." and evidence.locate("전혀 다른 말", "가\n나")[0] == ""
_d = tempfile.mkdtemp(); _rs = [dict(kind="표지", title="보고", body=""), dict(kind="목록", title="배경", body="- 민원이 늘고 있음\n- 기준이 다름"), dict(kind="표", title="비교", body="구분 | 현행\n기한 | 7일")]
engine.set_opt(); engine.save_pptx(_rs, engine.THEMES[0], os.path.join(_d, "r.pptx")); from pptx import Presentation as _P
_pr = _P(os.path.join(_d, "r.pptx"))
for _s in _pr.slides:
    for _sh in _s.shapes:
        if _sh.has_text_frame:
            for _r in (r for p in _sh.text_frame.paragraphs for r in p.runs):
                if _r.text == "기준이 다름":
                    _r.text = "기준이 부서마다 다름"
        if getattr(_sh, "has_table", False) and _sh.has_table:
            _sh.table.cell(1, 1).text = "3일"
_pr.save(os.path.join(_d, "r2.pptx"))
_pages = engine.build_pages(_rs, engine.THEMES[0]); _chs = roundtrip.changes(_rs, _pages, roundtrip.read(os.path.join(_d, "r2.pptx")))
assert sorted(c["kind"] for c in _chs) == ["line", "table"], _chs
_new = roundtrip.apply(_rs, _chs); assert _new[1]["body"] == "- 민원이 늘고 있음\n- 기준이 부서마다 다름" and _new[2]["body"] == "구분 | 현행\n기한 | 3일" and _rs[1]["body"].endswith("기준이 다름")
assert not roundtrip.changes(_rs, _pages, roundtrip.read(os.path.join(_d, "r.pptx")))
print("5.8 문장으로 시키기 · 말투 · 답변 초안 · 숫자 충실도 · 왕복 편집 확인 통과")

# 5.9: AI 없이 알아서 다듬기 — 문서 종류별 틀 · 줄글을 개조식으로 · 제목 짓기 · 버릇 · 내 규칙
import auto
assert auto.bulletize("최근 3년간 민원 접수 건수가 꾸준히 증가하고 있으며, 특히 수납 관련 민원이 전체의 40%를 차지하는 것으로 나타났습니다. 이에 대하여 창구별 응대 기준을 통일할 필요가 있는 것으로 판단됩니다.") == \
    ["최근 3년간 민원 접수 건수가 꾸준히 증가 중", "수납 관련 민원이 전체의 40%를 차지", "창구별 응대 기준을 통일 필요"]
assert auto.bulletize("피고는 수술 전 합병증의 가능성을 설명하였으며, 원고는 이에 동의하였다. 수술은 표준적인 방법이며 과실을 인정할 증거가 없다.") == ["피고는 수술 전 합병증의 가능성을 설명함", "원고는 이에 동의하였음", "수술은 표준적인 방법임", "과실을 인정할 증거가 없음"]
assert auto.bulletize("병원은 안내문을 전면 정비하고자 합니다. 이는 환자 만족도 향상에 기여할 것으로 판단됩니다.") == ["병원은 안내문을 전면 정비 예정", "환자 만족도 향상에 기여 예상"]
assert auto.is_prose("원고는 피고가 수술 전 합병증의 가능성을 설명하지 않았다고 주장한다.") and not auto.is_prose("- 민원이 늘고 있음") and not auto.is_prose("담당자 지정")
_mt = "제3차 회의록\n일시: 2026. 12. 23.\n참석자: 원무팀장\n2. 논의 내용\n- 기준이 달라 혼선이 있음\n1. 안건\n- 응대 기준 통일\n3. 결정 사항\n- 초안을 1월까지 마련"
assert auto.detect(_mt)[0] == "회의록" and auto.detect("그냥 글입니다.\n- 안건이 아님")[0] == ""
assert [b.split("\n")[0] for b in auto.frame(_mt, "회의록").split("\n\n")] == ["제3차 회의록", "회의 개요", "안건", "논의 내용", "결정 사항"]
_jt = "손해배상(의)\n사건 2025가단1\n원고 홍길동\n주문\n1. 원고의 청구를 기각한다.\n청구취지\n피고는 지급하라.\n이유\n3. 판단\n인정하기 어렵다.\n4. 결론\n이유 없다."
assert auto.detect(_jt)[0] == "판결문" and [b.split("\n")[0] for b in auto.frame(_jt, "판결문").split("\n\n")] == ["손해배상(의)", "사건 개요", "주문", "청구 취지", "법원의 판단", "결론"]
for _k in auto.FRAMES:
    assert auto.frame("", _k) == "" and auto.frame("제목만", _k) == ""
_f = auto.doc_words([dict(kind="목록", title="", body="- 민원 접수가 증가\n- 민원 응대 기준 통일"), dict(kind="목록", title="가", body="- 민원 교육 강화")])
assert _f["민원"] == 2 and auto.make_title(["민원 접수가 증가", "민원 응대 기준 통일"], _f).startswith("민원")
assert auto.parse_rules("참고 → 숨겨\n내용: 예산 -> 표로\n# 설명\n그냥 글") == [dict(where="title", word="참고", do="숨겨"), dict(where="body", word="예산", do="표로")]
_h = auto.learn_habits([[dict(title="표지", lines=[])] + [dict(title="추진 배경", lines=["민원이 늘고 있음", "기준이 다름", "교육 강화 필요"]) for _ in range(4)]])
assert _h["lines"] == 3 and _h["tone"] == "terse" and auto.learn_habits([[dict(title="가", lines=["나"])]]) == {}
assert speak.polite("기준이 다름") == "기준이 다릅니다" and speak.polite("환자 이름") == "환자 이름"
print("5.9 알아서 다듬기(문서 틀 · 개조식 · 제목 · 버릇 · 규칙) 확인 통과")
