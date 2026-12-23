"""「보건의료데이터 활용 가이드라인」(보건복지부·한국보건의료정보원, 2026. 11. 27. 전부개정) 안전기준 점검.

정형 의료데이터 가명처리 안전기준(보도 내용 기준)
- 완전 삭제: 환자 성명, 주민등록번호, 전화번호, 이메일, 건강보험증 번호, 의료인 성명
- 가명처리 후 원본 삭제: 환자등록번호
- 시·도 또는 시·군·구까지만: 상세주소
- 가명처리: 생년월일, 연령, 입·퇴원일, 수술·시술일, 검사일시
- (사망자 기준 등) 계좌·카드번호, 보호자·유족 식별정보, 희귀·유전질환 관련 정보
이 프로그램이 다루는 의무기록 사본(PDF·스캔·문서)은 비정형 자료라
심의 면제 기준(정형 데이터)에 그대로 해당하지 않을 수 있다.
"""
from __future__ import annotations

from .detect import DEMO_METHOD, NAME_STYLES, REL_DATE, YM_DATE

GUIDE_NAME = "보건의료데이터 활용 가이드라인(2026. 11. 전부개정)"

OK, WARN, BAD = "충족", "확인 필요", "미충족"

# (점검 항목, 관련 항목들, 허용 방식, 기준 설명)
RULES = [
    ("환자 성명 삭제", ["환자 이름"], {"전체 가림", "가명", DEMO_METHOD}, "완전 삭제"),
    ("주민등록번호 삭제", ["주민등록번호"], {"전체 가림"}, "완전 삭제 (앞자리도 남기지 않음)"),
    ("전화번호 삭제", ["전화번호"], {"전체 가림", "가명"}, "완전 삭제"),
    ("이메일 삭제", ["이메일"], {"전체 가림", "가명"}, "완전 삭제"),
    ("의료인 성명 삭제", ["의료인 이름"], {"전체 가림", "가명"}, "완전 삭제 (서명 포함)"),
    ("환자등록번호·건강보험증번호", ["등록번호"], {"가명", "전체 가림"}, "등록번호는 가명처리 후 원본 삭제, 보험증번호는 삭제"),
    ("보호자·당사자·제3자 식별정보", ["보호자 이름", "당사자 이름", "제3자 이름"], {"전체 가림", "가명", DEMO_METHOD},
     "삭제 또는 가명처리"),
    ("상세주소", ["주소"], {"부분 가림", "전체 가림", "가명"}, "시·도 또는 시·군·구까지만"),
    ("생년월일", ["생년월일"], {"부분 가림", "전체 가림", "가명", YM_DATE}, "가명처리 (연도 또는 연·월까지)"),
    ("연령", ["나이"], {"부분 가림", "전체 가림", "가명"}, "가명처리 (나이대 등)"),
    ("입·퇴원일·수술·검사일시", ["날짜"], {"부분 가림", "전체 가림", "가명", REL_DATE, YM_DATE},
     "가명처리 (경과일·연도·연월 등)"),
    ("계좌·카드번호", ["계좌·카드번호"], {"전체 가림", "가명"}, "삭제"),
]


def check(methods: dict, name_style: str, findings, special: dict, opts: dict) -> list[tuple[str, str, str, str]]:
    """→ [(점검 항목, 지금 처리, 결과, 설명)]"""
    found = {}
    for f in findings:
        if f.masked:
            found[f.category] = found.get(f.category, 0) + 1
    rows = []
    for title, cats, allowed, rule in RULES:
        cur = " / ".join(f"{c}: {methods.get(c, '-')}" for c in cats)
        n = sum(found.get(c, 0) for c in cats)
        bad = [c for c in cats if methods.get(c) not in allowed]
        # '홍○동(남/40대)'처럼 성을 남기는 모양은 삭제로 보지 않는다
        if not bad and DEMO_METHOD in {methods.get(c) for c in cats} and name_style == NAME_STYLES[0]:
            bad = [c for c in cats if methods.get(c) == DEMO_METHOD]
            rule += " — '홍○동(남/40대)' 모양은 성이 남으므로 '환자A(남/40대)'나 '40대 남성 환자'로"
        if bad:
            status = BAD if n else WARN
            note = f"기준: {rule}" + ("" if n else " (이번 파일에서는 찾지 못함)")
        else:
            status, note = OK, f"기준: {rule}"
        rows.append((title, cur, status, note))
    # 서명
    rows.append(("의료인 서명·도장", "자동 가림 켬" if opts.get("visual") else "자동 가림 끔",
                 OK if opts.get("visual") else WARN, "서명·도장 자리는 미리보기에서도 확인"))
    # 특이정보
    if special:
        words = ", ".join(sorted(special)[:6])
        rows.append(("희귀·유전질환 등 특이정보", f"{len(special)}종 발견 ({words})", WARN,
                     "재식별 위험이 커서 DRB 정규 심의 대상일 수 있음 — 필요하면 직접 가림"))
    else:
        rows.append(("희귀·유전질환 등 특이정보", "찾지 못함", OK, "희귀질환·산정특례·유전자 검사 등 낱말을 찾아봄"))
    # 비정형
    rows.append(("자료 형태", "의무기록 사본(비정형: PDF·스캔·문서)", WARN,
                 "심의 면제 기준은 정형 데이터 대상 — 비정형 자료는 위험도에 따른 DRB 심의 필요할 수 있음"))
    # 추가정보
    pseudo = [c for c, m in methods.items() if m == "가명" and found.get(c)]
    if opts.get("map_saved"):
        rows.append(("추가정보(가명 대응표)", "암호 저장", WARN, "연구자와 다른 담당자가 분리 보관, 접근 기록 관리"))
    elif pseudo:
        rows.append(("추가정보(가명 대응표)", "저장 안 함", OK, "대응표를 남기지 않아 원래 값과 연결할 수 없음"))
    # 문맥으로 이름 찾기·의심 항목
    rows.append(("이름표 없는 이름 찾기(인공지능)", "켬" if opts.get("ner") else "끔", OK if opts.get("ner") else WARN,
                 "본문 속 보호자·제3자 이름 등 이름표 없는 개인정보를 문맥으로 찾음"))
    sus = [f for f in findings if f.level == "의심" and not f.excluded]
    if sus:
        rows.append(("의심 항목 검토", f"검토 안 한 의심 항목 {len(sus)}개", WARN,
                     "[다음 의심] 단추(F3)로 하나씩 확인하고 [확인함]을 누르세요"))
    else:
        rows.append(("의심 항목 검토", "모두 확인함", OK, "번호 검증 실패·인공지능만 찾은 값 등을 사람이 확인"))
    rows.append(("문서 속성(작성자 등) 삭제", "켬" if opts.get("scrub_meta", True) else "끔",
                 OK if opts.get("scrub_meta", True) else WARN, "PDF·한글·워드·엑셀 문서 정보의 작성자·수정자·회사 이름"))
    # 재검사
    rows.append(("처리 후 재검사", "켬" if opts.get("recheck") else "끔", OK if opts.get("recheck") else WARN,
                 "남은 개인정보 확인"))
    return rows


def summary(rows) -> str:
    bad = sum(1 for r in rows if r[2] == BAD)
    warn = sum(1 for r in rows if r[2] == WARN)
    if bad:
        return f"미충족 {bad}개 · 확인 필요 {warn}개 — 연구용으로 쓰기 전에 처리 방식을 맞추세요"
    return f"안전기준 항목 충족 · 확인 필요 {warn}개"


# 가이드라인에 맞춘 연구용 처리 방식
RESEARCH_METHODS = {
    "환자 이름": DEMO_METHOD, "보호자 이름": "전체 가림", "당사자 이름": "전체 가림", "제3자 이름": "전체 가림",
    "의료인 이름": "전체 가림",
    "주민등록번호": "전체 가림", "생년월일": "부분 가림", "나이": "부분 가림", "등록번호": "가명",
    "전화번호": "전체 가림", "주소": "부분 가림", "이메일": "전체 가림", "계좌·카드번호": "전체 가림",
    "날짜": REL_DATE, "사건번호": "가명", "기타 단어": "전체 가림",
}
