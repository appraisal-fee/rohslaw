# -*- coding: utf-8 -*-
"""직접 그린 그림 모음 (저작권 문제 없음). 색 두 가지(C: 주색, T: 옅은 색)만으로 그린다."""
import math
import os
import re
import tempfile

N = 4          # 크게 그린 뒤 줄여서 가장자리를 매끈하게


class Pen:
    def __init__(self, size, c, t):
        from PIL import Image, ImageDraw
        self.k = size * N / 100
        self.im = Image.new("RGBA", (size * N, size * N), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.C, self.T = "#" + c, "#" + t

    def q(self, *v):
        return [x * self.k for x in v]

    def R(self, x0, y0, x1, y1, fill, r=0):
        self.d.rounded_rectangle(self.q(x0, y0, x1, y1), radius=r * self.k, fill=fill)

    def E(self, x0, y0, x1, y1, fill):
        self.d.ellipse(self.q(x0, y0, x1, y1), fill=fill)

    def P(self, pts, fill):
        self.d.polygon([tuple(self.q(*p)) for p in pts], fill=fill)

    def L(self, pts, fill, w=7):
        pts = [tuple(self.q(*p)) for p in pts]
        self.d.line(pts, fill=fill, width=int(w * self.k), joint="curve")
        r = w * self.k / 2
        for x, y in pts:
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def i_hospital(p):
    p.R(36, 12, 64, 34, p.C, 5); p.R(16, 30, 84, 90, p.C, 7)
    p.R(45, 38, 55, 66, p.T, 2); p.R(36, 47, 64, 57, p.T, 2); p.R(43, 72, 57, 90, p.T, 3)


def i_doc(p):
    p.R(22, 10, 78, 90, p.C, 9)
    for y, x1 in ((28, 66), (43, 66), (58, 66), (73, 52)):
        p.R(34, y, x1, y + 6, p.T, 3)


def i_chart(p):
    p.R(10, 86, 90, 92, p.T, 3)
    p.R(16, 54, 34, 84, p.C, 4); p.R(41, 36, 59, 84, p.C, 4); p.R(66, 14, 84, 84, p.C, 4)


def i_calendar(p):
    p.R(14, 22, 86, 88, p.C, 9); p.R(29, 10, 38, 32, p.C, 4); p.R(62, 10, 71, 32, p.C, 4)
    p.R(22, 40, 78, 46, p.T, 3)
    for y in (54, 68):
        for x in (24, 40, 56, 68):
            p.R(x, y, x + 9, y + 9, p.T, 2)


def person(p, cx, top, s, fill):
    p.E(cx - 14 * s, top, cx + 14 * s, top + 28 * s, fill)
    p.R(cx - 26 * s, top + 34 * s, cx + 26 * s, top + 92 * s, fill, 22 * s)


def i_person(p):
    person(p, 50, 10, 0.86, p.C)


def i_people(p):
    person(p, 26, 22, 0.62, p.T); person(p, 74, 22, 0.62, p.T); person(p, 50, 14, 0.8, p.C)


def i_clock(p):
    p.E(12, 12, 88, 88, p.C); p.E(22, 22, 78, 78, p.T)
    p.L([(50, 50), (50, 31)], p.C, 6); p.L([(50, 50), (64, 57)], p.C, 6)


def i_check(p):
    p.E(10, 10, 90, 90, p.C); p.L([(31, 52), (45, 66), (70, 37)], p.T, 9)


def i_bulb(p):
    p.E(24, 8, 76, 60, p.C); p.R(38, 52, 62, 72, p.C, 4)
    p.R(38, 76, 62, 83, p.T, 3); p.R(43, 87, 57, 93, p.T, 3)
    p.L([(43, 40), (50, 30), (57, 40)], p.T, 4)


def i_shield(p):
    p.P([(50, 8), (86, 20), (86, 46), (50, 92), (14, 46), (14, 20)], p.C)
    p.E(14, 30, 50, 66, p.C); p.E(50, 30, 86, 66, p.C)
    p.L([(35, 46), (46, 57), (66, 36)], p.T, 8)


def i_scale(p):
    p.R(47, 14, 53, 84, p.C, 3); p.R(28, 82, 72, 91, p.C, 4); p.R(14, 22, 86, 29, p.C, 3); p.E(44, 10, 56, 22, p.C)
    for cx in (22, 78):
        p.L([(cx, 28), (cx - 12, 54)], p.T, 2.5); p.L([(cx, 28), (cx + 12, 54)], p.T, 2.5)
        p.d.pieslice(p.q(cx - 16, 38, cx + 16, 70), 0, 180, fill=p.C)


def i_money(p):
    p.E(10, 10, 90, 90, p.C); p.E(20, 20, 80, 80, p.T)
    p.L([(34, 36), (42, 64), (50, 44), (58, 64), (66, 36)], p.C, 5); p.R(30, 46, 70, 51, p.C, 2)


def i_search(p):
    p.L([(60, 60), (84, 84)], p.C, 13); p.E(10, 10, 68, 68, p.C); p.E(22, 22, 56, 56, p.T)


def i_gear(p):
    pts = []
    for i in range(16):
        a0 = math.pi * 2 * i / 16 - 0.13
        r = 42 if i % 2 == 0 else 31
        for a in (a0, a0 + 0.26):
            pts.append((50 + r * math.cos(a), 50 + r * math.sin(a)))
    p.P(pts, p.C); p.E(20, 20, 80, 80, p.C); p.E(36, 36, 64, 64, p.T)


def i_book(p):
    p.P([(10, 22), (46, 30), (46, 86), (10, 78)], p.C); p.P([(54, 30), (90, 22), (90, 78), (54, 86)], p.C)
    p.R(47, 28, 53, 88, p.T, 2)
    for y in (42, 54, 66):
        p.L([(18, y - 6), (38, y - 2)], p.T, 3); p.L([(62, y - 2), (82, y - 6)], p.T, 3)


def i_talk(p):
    p.R(12, 14, 88, 68, p.C, 15); p.P([(28, 62), (28, 90), (52, 66)], p.C)
    for x in (32, 50, 68):
        p.E(x - 5, 36, x + 5, 46, p.T)


def i_target(p):
    p.E(8, 8, 92, 92, p.C); p.E(21, 21, 79, 79, p.T); p.E(34, 34, 66, 66, p.C); p.E(44, 44, 56, 56, p.T)


def i_growth(p):
    p.R(12, 66, 26, 90, p.T, 3); p.R(34, 54, 48, 90, p.T, 3); p.R(56, 42, 70, 90, p.T, 3); p.R(78, 30, 92, 90, p.T, 3)
    p.L([(12, 52), (36, 34), (52, 44), (80, 14)], p.C, 7); p.P([(90, 6), (92, 28), (70, 12)], p.C)


def i_phone(p):
    p.R(28, 8, 72, 92, p.C, 10); p.R(35, 18, 65, 72, p.T, 3); p.E(45, 77, 55, 87, p.T)


def i_mail(p):
    p.R(10, 22, 90, 80, p.C, 9); p.L([(18, 32), (50, 56), (82, 32)], p.T, 5)


def i_lock(p):
    p.d.ellipse(p.q(28, 10, 72, 62), outline=p.C, width=int(9 * p.k))
    p.R(20, 44, 80, 90, p.C, 9); p.E(44, 56, 56, 68, p.T); p.R(47, 64, 53, 78, p.T, 2)


def i_heart(p):
    p.E(10, 16, 54, 60, p.C); p.E(46, 16, 90, 60, p.C); p.P([(13, 48), (87, 48), (50, 90)], p.C)
    p.R(45, 34, 55, 62, p.T, 2); p.R(36, 43, 64, 53, p.T, 2)


def i_warn(p):
    tri = [(50, 14), (88, 82), (12, 82)]
    p.P(tri, p.C); p.L(tri + tri[:1], p.C, 11)
    p.R(46, 36, 54, 60, p.T, 3); p.E(45, 65, 55, 75, p.T)


def i_flag(p):
    p.R(20, 10, 27, 92, p.C, 3); p.P([(27, 14), (84, 22), (66, 37), (84, 52), (27, 54)], p.C)
    p.R(12, 88, 36, 94, p.T, 3)


def i_present(p):
    p.R(46, 6, 54, 18, p.C, 3); p.R(10, 14, 90, 22, p.C, 3); p.R(14, 20, 86, 66, p.C, 5)
    p.L([(50, 66), (32, 92)], p.C, 5); p.L([(50, 66), (68, 92)], p.C, 5)
    p.R(26, 44, 36, 58, p.T, 2); p.R(45, 36, 55, 58, p.T, 2); p.R(64, 28, 74, 58, p.T, 2)


def i_pill(p):
    p.R(10, 34, 90, 66, p.C, 16); p.R(50, 34, 90, 66, p.T, 16); p.R(50, 34, 64, 66, p.T, 0)
    p.E(16, 72, 36, 92, p.T); p.E(64, 8, 84, 28, p.C)


def i_bed(p):
    p.R(8, 28, 17, 82, p.C, 3); p.R(12, 56, 92, 69, p.C, 4); p.R(84, 60, 92, 82, p.C, 3)
    p.R(22, 43, 42, 56, p.T, 5); p.R(46, 44, 88, 57, p.T, 6)


def i_ambulance(p):
    p.R(40, 24, 52, 34, p.T, 3); p.R(6, 32, 70, 74, p.C, 6); p.P([(68, 44), (82, 44), (94, 58), (94, 74), (68, 74)], p.C)
    p.R(33, 40, 41, 64, p.T, 2); p.R(25, 48, 49, 56, p.T, 2); p.P([(73, 49), (80, 49), (88, 58), (73, 58)], p.T)
    for x in (24, 74):
        p.E(x - 11, 64, x + 11, 86, p.T); p.E(x - 5, 70, x + 5, 80, p.C)


def i_syringe(p):
    p.R(26, 39, 72, 61, p.C, 4); p.R(10, 46, 28, 54, p.C, 2); p.R(6, 36, 13, 64, p.C, 3); p.R(72, 48, 95, 52, p.C, 1)
    for x in (37, 47, 57):
        p.R(x, 39, x + 3, 50, p.T, 1)


def i_pulse(p):
    p.R(8, 16, 92, 84, p.C, 13)
    p.L([(17, 52), (33, 52), (41, 32), (52, 70), (60, 44), (66, 52), (83, 52)], p.T, 5)


def i_medic(p):
    person(p, 50, 10, 0.86, p.C); p.R(46, 54, 54, 76, p.T, 2); p.R(39, 61, 61, 69, p.T, 2)


def i_bandage(p):
    p.R(6, 35, 94, 65, p.C, 15); p.R(36, 35, 64, 65, p.T, 0)
    for x, y in ((44, 44), (56, 44), (50, 50), (44, 56), (56, 56)):
        p.E(x - 2, y - 2, x + 2, y + 2, p.C)


def i_stetho(p):
    p.d.arc(p.q(20, 4, 60, 58), 0, 180, fill=p.C, width=int(6 * p.k))
    p.L([(23, 31), (23, 12)], p.C, 6); p.L([(57, 31), (57, 12)], p.C, 6)
    p.L([(40, 58), (40, 76), (52, 88), (68, 86), (78, 74)], p.C, 6)
    p.E(66, 50, 92, 76, p.C); p.E(74, 58, 84, 68, p.T)


ICONS = {
    "발표": i_present, "병원": i_hospital, "문서": i_doc, "차트": i_chart, "성장": i_growth, "달력": i_calendar,
    "시계": i_clock, "사람": i_person, "사람들": i_people, "말풍선": i_talk, "하트": i_heart, "전구": i_bulb,
    "과녁": i_target, "체크": i_check, "방패": i_shield, "경고": i_warn, "저울": i_scale, "돋보기": i_search,
    "톱니": i_gear, "책": i_book, "돈": i_money, "깃발": i_flag, "자물쇠": i_lock, "전화": i_phone, "편지": i_mail,
    "청진기": i_stetho, "의료진": i_medic, "알약": i_pill, "주사기": i_syringe, "병상": i_bed, "구급차": i_ambulance,
    "심박": i_pulse, "반창고": i_bandage,
}

# 제목의 낱말 → 어울리는 그림 (앞에 있는 것이 먼저)
KEYWORDS = [
    (r"응급|이송|구급|후송", "구급차"), (r"약제|약품|의약|처방|투약|복약", "알약"), (r"주사|접종|채혈|수액", "주사기"),
    (r"입원|병상|병동|병실", "병상"), (r"심전도|맥박|활력|모니터", "심박"), (r"의사|간호사|의료진|전공의|주치의", "의료진"),
    (r"처치|상처|드레싱|수술", "반창고"), (r"진찰|외래|진료", "청진기"),
    (r"일정|기간|달력|주간|월간|연간|분기", "달력"), (r"예산|비용|금액|수입|지출|수가|보상|배상|요금", "돈"),
    (r"교육|연수|학습|강의|훈련|안내서", "책"), (r"성과|실적|효과|증가|향상|성장", "성장"),
    (r"현황|통계|건수|추이|수치|비율", "차트"), (r"목표|비전|방향|중점", "과녁"),
    (r"문제|위험|주의|사고|오류|한계|장애", "경고"), (r"개인정보|보안|비밀|잠금", "자물쇠"),
    (r"안전|보호|예방|대비", "방패"), (r"법|규정|내규|소송|분쟁|판례|책임|계약", "저울"),
    (r"검토|분석|점검|조사|평가|진단|확인", "돋보기"), (r"개선|방안|절차|운영|체계|과정|관리", "톱니"),
    (r"조직|인력|직원|담당|부서|협력|회의", "사람들"), (r"환자|돌봄|간호|진료|의료|건강", "하트"),
    (r"민원|소통|의견|상담|질의|응답|질문", "말풍선"), (r"병원|의원|기관|시설", "병원"),
    (r"문서|서식|보고|기록|자료|양식", "문서"), (r"시간|기한|마감|신속", "시계"),
    (r"연락|전화|통화", "전화"), (r"공문|회신|통지|메일|발송", "편지"),
    (r"배경|제안|아이디어|착안|필요성", "전구"), (r"계획|추진|과제|단계|전략", "깃발"),
    (r"결론|요약|정리|완료|결과", "체크"),
]


def pick(text):
    """글에 어울리는 그림 이름을 고른다. 없으면 빈 글자."""
    for pat, name in KEYWORDS:
        if re.search(pat, text or ""):
            return name
    return ""


def icon(name, color, tint, size=384):
    """그림을 PNG 파일로 만들어 경로를 돌려준다. (같은 그림·색은 한 번만 만든다)"""
    if name not in ICONS:
        return ""
    folder = os.path.join(tempfile.gettempdir(), "ppt_art")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{list(ICONS).index(name):02d}_{color}_{tint}_{size}.png")
    if not os.path.exists(path):
        from PIL import Image
        p = Pen(size, color, tint)
        ICONS[name](p)
        p.im.resize((size, size), Image.LANCZOS).save(path)
    return path
