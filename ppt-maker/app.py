# -*- coding: utf-8 -*-
"""PPT 자동 만들기 - 화면 (인터넷을 쓰지 않음)"""
import copy
import html
import json
import os
import re
import shutil
import subprocess
import sys
import time

from PySide6.QtCore import Qt, QFileSystemWatcher, QRectF, QPointF, QSize, QTimer, Signal
from PySide6.QtGui import (QAction, QColor, QFont, QFontDatabase, QFontMetricsF, QIcon, QPageSize, QPdfWriter, QTextDocument, QKeySequence, QPainter, QPen, QPixmap, QPolygonF,
                           QShortcut, QTextCursor)
from PySide6.QtWidgets import (QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFileDialog,
                               QFontComboBox, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
                               QListView, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
                               QPlainTextEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
                               QAbstractItemView)

import ai
import art
import auto
import bank
import borrow
import engine
import evidence
import export
import feedback
import fixes
import flow
import insight
import learn
import lineage
import numcheck
import outline
import prev
import privacy
import questions
import roundtrip
import speak
import retouch
import spell
import summarize
import sync
import terms

APP = "PPT 자동 만들기"
VERSION = "5.9"
FILTER = "읽을 수 있는 파일 (*.txt *.md *.hwp *.hwpx *.docx *.pdf *.pptx *.xlsx *.xlsm *.png *.jpg *.jpeg *.bmp *.gif);;모든 파일 (*.*)"
WORK = "작업 파일 (*.pptwork)"

HINTS = {
    "표지": "내용 1째 줄: 부제 · 2째 줄: 소속 · 3째 줄: 날짜 (숫자 8자리만 넣어도 날짜로 바뀝니다)",
    "간지": "제목 칸에 장 이름을 씁니다. 내용 1째 줄은 짧은 설명입니다. (비워도 됩니다)",
    "목록": "한 줄이 항목 하나입니다. □ ○ - 처럼 기호를 달리하거나 들여쓰면 단계가 됩니다. **낱말** 처럼 감싸면 강조됩니다.",
    "2단 카드": "카드 제목은 그냥 쓰고, 그 아래 내용은 '-'로 시작합니다. 카드는 2~4개까지 놓입니다.",
    "표": "한 줄이 표의 한 줄입니다. 칸은 Tab 또는 | 로 나눕니다. '[위] 글'은 표 위에, '[아래] 글'은 표 아래에, '-'로 시작하는 줄은 표 옆에 놓입니다.",
    "대시보드": "[지표] 이름 | 값 | 덧말 (4개까지). 차트는 [막대] 차트 제목 다음 줄부터 '항목 | 숫자'. [꺾은선] [도넛] 등도 됩니다. (지표가 있으면 차트 3개까지)",
    "차트": "'항목 | 숫자'를 씁니다. 맨 위에 [막대] [가로막대] [누적] [꺾은선] [원] [도넛]. [단위] 건, [강조] 항목 이름도 됩니다. 둘을 쓰면 나란히 놓입니다.",
    "절차": "한 줄이 한 단계입니다. '단계 이름: 설명'처럼 쓰면 이름과 설명이 나뉩니다. (8단계까지)",
    "일정": "한 줄에 '시기 | 할 일'을 씁니다. 예) 1분기 | 서식 조사",
    "숫자": "한 줄에 '숫자 | 설명'을 씁니다. 예) 42% | 처리 시간 단축 (4개까지)",
    "그림": "[그림 고르기], [그림 모음], 캡처 붙여넣기(Ctrl+V)로 넣습니다. 4장까지 놓이며, 글을 쓰면 설명이 됩니다.",
    "맺음": "제목 칸: 맺음말 (비우면 '감사합니다') · 내용 1째 줄: 덧붙이는 말",
}
MEMO_HINT = "  ※ '메모: '로 시작하는 줄은 발표자 메모로 들어갑니다."
ART_KINDS = ("표지", "간지", "목록", "맺음", "그림")

# 마우스를 올리면 나오는 설명 (단추 이름 → 설명)
TIPS = {
    "새로 만들기": "지금 작업을 비우고 처음부터 새로 시작합니다.",
    "작업 열기": "전에 저장해 둔 작업 파일(.pptwork)을 열어 이어서 다듬습니다.",
    "작업 저장": "지금 다듬는 내용과 설정을 작업 파일(.pptwork)로 저장합니다. (Ctrl+S)\nPPT 파일은 오른쪽 아래 [PPT로 저장]으로 만듭니다.",
    "최근 작업 ▾": "최근에 저장한 작업 파일을 바로 엽니다.",
    "맞춤법 점검": "자주 틀리는 표기(됬→됐, 몇일→며칠, 성공율→성공률, 띄어쓰기 등)를 찾아 보여 주고, 고른 것만 고칩니다.\n모든 맞춤법을 잡아내지는 못합니다.",
    "기존 PPT 손질": "이미 만들어진 PPT를 원래 모양 그대로 둔 채, 글꼴·글자 크기·줄 간격·정렬을 제목/소제목/본문별로 한꺼번에 맞춥니다.\n원본은 그대로 두고 새 파일로 저장합니다.",
    "찾아 바꾸기": "모든 슬라이드의 제목과 내용에서 낱말을 찾아 한꺼번에 바꿉니다. (Ctrl+H)",
    "내보내기 ▾": "유인물 PDF(한 장에 여러 슬라이드), 미리보기 그대로 PDF, 발표 원고(메모 모음), 요약 문서(워드)를 만듭니다.",
    "자주 쓰는 문구 ▾": "자주 쓰는 문구를 내용 칸에 바로 넣습니다. 고른 글을 문구로 등록할 수도 있습니다.",
    "도움말": "쓰는 순서와 슬라이드 종류별 쓰는 법, 빠른 글쇠를 보여 줍니다. (F1)",
    "일괄 설정  (글꼴 · 크기 · 정렬 · 색)": "글꼴, 글자 크기, 줄 간격, 정렬, 글머리표, 색, 바닥글, 그림 넣기를\n모든 슬라이드에 한꺼번에 적용합니다.",
    "파일 불러오기": "한글(hwp·hwpx), 워드, PDF, 기존 PPT, 그림, 글 파일을 읽어 옵니다.\n여러 개를 한꺼번에 골라도 됩니다. 창에 끌어다 놓아도 됩니다.",
    "캡처 붙여넣기": "Win+Shift+S로 화면을 캡처한 뒤 누르면 그림 슬라이드로 들어갑니다. (Ctrl+V도 됩니다)",
    "자동 정리": "긴 문장을 문장마다 항목으로 나누고 '~합니다'를 '~함'으로 바꿉니다.\n되돌리려면 왼쪽 글 칸에서 Ctrl+Z를 누르세요.",
    "예시 · 틀 ▾": "예시 글이나 자주 쓰는 틀(업무 보고·교육·회의·사례 보고)을 불러옵니다.",
    "비우기": "왼쪽 글 칸을 비웁니다. (다듬던 슬라이드는 그대로 남습니다)",
    "슬라이드로 나누기  ▶": "왼쪽 글을 빈 줄 기준으로 나눠 슬라이드 목록을 만듭니다.\n종류(목록·표·차트 등)는 내용을 보고 알아서 정합니다.",
    "위로": "고른 슬라이드를 한 칸 위로 옮깁니다.", "아래로": "고른 슬라이드를 한 칸 아래로 옮깁니다.",
    "추가": "고른 슬라이드 다음에 빈 슬라이드를 넣습니다.", "복제": "고른 슬라이드를 똑같이 하나 더 만듭니다.",
    "삭제": "고른 슬라이드를 지웁니다. ([되돌리기]로 되살릴 수 있습니다)",
    "되돌리기": "슬라이드를 옮기거나 지우거나 나누기 바로 전 상태로 되돌립니다.",
    "그림 고르기": "이 PC에 있는 그림 파일을 골라 넣습니다. (종류가 '그림'일 때, 4장까지)",
    "그림 모음": "직접 그려 저작권 걱정이 없는 그림 25종과 내 사진 모음에서 골라 넣습니다.",
    "◀ 앞 장": "미리보기를 앞 장으로 넘깁니다.", "뒷 장 ▶": "미리보기를 뒷 장으로 넘깁니다.",
    "내 양식 불러오기 (.pptx)": "병원 양식 같은 내 PPT 파일의 틀에 내용을 채워 저장합니다.\n끄려면 위에서 디자인을 다시 고르세요.",
    "개정본 반영": "원본 문서가 고쳐졌을 때, 바뀐 곳만 찾아 해당 슬라이드만 새로 고칩니다.\n내가 손본 슬라이드는 덮어쓰지 않고, 원문도 바뀌었으면 둘을 나란히 보여 주고 고르게 합니다.",
    "고침 기억": "내가 고친 것(종류·모양 바꾸기, 낱말 바꾸기)을 기억해 두었다가 다음 문서에 먼저 적용합니다.\n기억한 규칙을 보고, 끄고, 지우고, 부서와 나눌 수 있습니다.",
    "고칠 방법 보기": "이 장을 고치는 방법 몇 가지(2열로 놓기·두 장으로 나누기·문장 다듬기 등)를\n실제 모습으로 나란히 보여 줍니다. 마음에 드는 것을 누르면 바뀝니다.",
    "시간 맞추기": "발표 시간(분)을 넣으면 그 시간에 맞게 분량을 맞춥니다.\n먼저 상세도를 낮추고, 그래도 넘치면 장마다 줄 수를 줄입니다. 줄인 내용은 지우지 않고 발표자 메모로 옮깁니다.\n시간이 넉넉하면 전에 줄여 둔 내용을 되살릴지 묻습니다.",
    "도구 ▾": "숫자 어긋남 살피기, 맨 뒷자리 검사, 예상 질문 만들기, 환자 정보 검사, 예행연습(내 말 빠르기 익히기),\n슬라이드 은행, 접은 내용을 부록 장으로 만들기를 모아 둔 곳입니다.",
    "표 · 차트 넣기": "표처럼 생긴 칸에 바로 쓰거나 엑셀에서 복사한 칸을 붙여넣어 표나 차트를 만듭니다.\n엑셀 파일에서 바로 가져올 수도 있고, 표와 차트를 한 번에 바꿔 볼 수 있습니다.\n표·차트 슬라이드를 고른 채 누르면 그 슬라이드를 고칩니다.",
    "한 번에 만들기": "왼쪽 글을 슬라이드로 나누고, 알아서 고칠 수 있는 곳을 모두 고친 뒤, 바로 PPT로 저장합니다.\n글이 비어 있으면 파일부터 고릅니다. 한 번 누르면 끝까지 갑니다.",
    "모두 알아서 고치기": "'확인' 표시가 있는 곳 가운데 알아서 고칠 수 있는 것을 한꺼번에 고칩니다.\n(어울리는 종류로 바꾸기 · 넘치는 목록 2열로 놓기 · 긴 문장 다듬기 · 확실한 맞춤법 · 띄어쓰기 다른 같은 말 맞추기)\n[되돌리기] 한 번으로 모두 되돌릴 수 있습니다.",
    "디자인 견주기": "지금 고른 장을 모든 디자인으로 한꺼번에 보여 줍니다. 마음에 드는 것을 누르면 바뀝니다.",
    "새로 고침": "원문이 바뀌었으면 바뀐 곳만 찾아 그 슬라이드만 새로 고칩니다.\n불러온 파일이 고쳐졌으면 파일을 다시 읽고, 왼쪽 글을 고쳤으면 그 글로 반영합니다.\n내가 손본 슬라이드는 덮어쓰지 않고, 원문도 바뀐 장은 '충돌'로 표시해 고르게 합니다.",
    "PPT로 저장": "지금 고른 디자인과 설정으로 PPT 파일을 만듭니다.\n저장 전에 고칠 곳이 있으면 먼저 알려 줍니다.",
}

GUIDE = """여기에 발표 내용을 붙여넣으세요.

· 빈 줄마다 새 슬라이드가 됩니다.
· 묶음의 첫 줄이 제목, 나머지가 내용입니다.
· 맨 처음 묶음은 표지가 됩니다.

한글·워드·PDF·기존 PPT·그림 파일은 [파일 불러오기]를 누르거나 이 창에 끌어다 놓으면 됩니다. (여러 개도 됩니다)

처음이라면 [예시·틀]에서 예시를 불러와 보세요."""

SAMPLES = {
    "예시 (모든 종류 보기)": """2027년 업무 개선 계획 보고
원무팀
20270104

추진 배경

추진 배경과 방향
- 반복 업무에 드는 시간을 줄여 본래 업무에 집중
- 서식과 절차를 하나로 맞춰 실수를 예방
- 자료를 한곳에 모아 누구나 바로 찾을 수 있게 정리
메모: 이 줄은 발표자 메모로 들어갑니다.

현재 상태와 개선 방안
현재 상태
- 서식이 부서마다 달라 다시 작성
- 자료가 여러 폴더에 흩어져 있음
개선 방안
- 공통 서식으로 통일
- 공유 폴더 한곳에서 관리

분기별 처리 건수
[막대]
분기 | 올해 | 내년 목표
1분기 | 120 | 150
2분기 | 135 | 160
3분기 | 128 | 170
4분기 | 142 | 180

분기별 일정
분기\t할 일\t담당
1분기\t서식 조사\t법무
2분기\t공통 서식 확정\t입원원무
3분기\t시범 운영\t외래원무
4분기\t결과 점검\t전체

감사합니다
""",
    "틀: 업무 보고": """업무 보고 제목
부서 이름
날짜 (숫자 8자리)

보고 요지
- 한 줄로 요약한 결론
- 결정이 필요한 사항

현황
- 현재 상태
- 주요 수치

문제점과 원인
문제점
- 문제 1
- 문제 2
원인
- 원인 1
- 원인 2

개선 방안
- 방안 1
- 방안 2

추진 일정
1분기 | 준비
2분기 | 시행
3분기 | 점검

감사합니다
""",
    "틀: 교육 자료": """교육 제목
강사 이름 · 소속
날짜 (숫자 8자리)

오늘 배울 내용
- 주제 1
- 주제 2
- 주제 3

주제 1

핵심 내용
- 꼭 기억할 점 1
- 꼭 기억할 점 2

따라 하기
1단계: 준비
2단계: 실행
3단계: 확인

정리
- 오늘의 요점 1
- 오늘의 요점 2

질의 응답
""",
    "틀: 회의 자료": """회의 이름
주관 부서
날짜 (숫자 8자리)

회의 안건
- 안건 1
- 안건 2

안건 1
- 배경
- 검토 내용
- 결정할 사항

안건 2
- 배경
- 검토 내용
- 결정할 사항

앞으로 할 일
이번 주 | 담당자 지정
다음 주 | 초안 검토
이달 말 | 확정

감사합니다
""",
    "틀: 사례 보고": """사례 보고 제목
보고자 · 소속
날짜 (숫자 8자리)

사례 개요
- 언제, 어디서
- 무슨 일이 있었는지

경과
1일차 | 발생
2일차 | 초기 대응
1주차 | 후속 조치

쟁점
쟁점 1
- 내용
- 검토 의견
쟁점 2
- 내용
- 검토 의견

재발 방지 대책
- 대책 1
- 대책 2

감사합니다
""",
}

HELP = """[쓰는 순서]
① 왼쪽에 글을 붙여넣거나 파일을 끌어다 놓습니다. (빈 줄마다 새 슬라이드, 묶음의 첫 줄이 제목)
② [슬라이드로 나누기]를 누르고 가운데에서 순서와 내용을 다듬습니다.
③ 오른쪽에서 디자인을 고르고 [PPT로 저장]을 누릅니다.

[슬라이드 종류별 쓰는 법]
""" + "\n".join(f"· {k:　<6}{v}" for k, v in HINTS.items()) + """

· '메모: '로 시작하는 줄은 발표자 메모로 들어갑니다.
· 글 안에서 **굵게**, __밑줄__, ==형광펜== 처럼 감싸면 그 낱말에 효과가 들어갑니다.
· [일괄 설정]: 화면 전환(알아서 · 서서히 · 밀기 등 8가지), 목록을 누를 때마다 한 줄씩 나타내기, 제목 그림자, 줄 간격(기본은 발표용 110%).
· 목록에서 마우스 오른쪽 단추 → 이 장 숨기기: PPT에는 들어가지만 슬라이드 쇼에서는 건너뜁니다.
· 그림은 [그림 모음]에서 고르거나, 제목 낱말에 맞춰 자동으로 들어갑니다.
· 목록의 단계: □ ○ - 처럼 기호를 달리하거나 줄 앞을 띄우면 2~3단계로 나뉩니다.
· 강조: **낱말** 처럼 별표 두 개로 감싸면 굵은 강조색이 됩니다.
· 목록의 모양: '모양' 칸에서 기본 · 2열 · 카드를 고릅니다.

[내보내기]  오른쪽 아래
· 유인물 PDF(한 장에 2·4·6개), 미리보기 그대로 PDF, 발표 원고(메모 모음), 요약 문서(워드)
· 저장한 PPT를 다시 불러오면 다듬던 상태 그대로 이어서 고칠 수 있습니다.

[일괄 설정]  맨 위 오른쪽
· 글꼴·크기·정렬·색, 화면 비율(16:9 / 4:3), 기관 로고, 목차 자동, 화면 전환, 화면 큰 글씨
· 공용 폴더를 정하면 부서가 같은 설정·사진·틀·양식·문구를 함께 씁니다.

[빠른 글쇠]  슬라이드 목록을 고른 상태에서
· Delete  삭제          · Insert  추가          · Ctrl+D  복제
· Alt+↑ / Alt+↓  순서 옮기기        · Ctrl+Z  되돌리기
· 마우스 오른쪽 단추  종류 바꾸기 등 메뉴

[어디서나]
· Ctrl+V  캡처 그림 붙여넣기    · Ctrl+S  작업 저장    · Ctrl+H  찾아 바꾸기    · F1  도움말
· 미리보기를 누르면 크게 볼 수 있습니다. (← → 로 넘기기)

[맞춤법 점검]  맨 위
· 자주 틀리는 표기(됬→됐, 몇일→며칠, 성공율→성공률, 띄어쓰기 등)를 찾아 고른 것만 고칩니다.
· 모든 맞춤법을 잡아내지는 못합니다. 중요한 문서는 한글이나 워드의 맞춤법 검사도 함께 쓰세요.

[기존 PPT 손질]  맨 위
· 이미 만들어진 PPT를 원래 모양 그대로 둔 채 글꼴·크기·줄 간격·정렬을 제목/소제목/본문별로 맞춥니다.
· 원본은 그대로 두고 새 파일로 저장합니다.
· 단추나 칸에 마우스를 올리면 설명이 나옵니다.

[고침 기억]  왼쪽 아래
· 자동으로 정해진 종류나 모양을 내가 바꾸면, 저장할 때 그 고침을 기억합니다.
· 다음에 비슷한 내용이 나오면 먼저 적용하고 목록에 '기억'이라고 표시합니다. 그 장의 안내 단추를 누르면 원래대로 돌아갑니다.
· 먼저 적용한 것을 두 번 넘게 되돌리면 그 규칙은 스스로 꺼집니다.
· [찾아 바꾸기]에서 '다음 문서에도 먼저 적용'을 켜면 낱말 바꾸기도 기억합니다.

[개정본 반영]  왼쪽 아래
· 원본 문서가 고쳐지면 개정본 파일을 고르거나, 왼쪽 글을 고친 뒤 누릅니다.
· 바뀐 묶음만 새로 고치고(갱신·새로), 내가 손본 장은 그대로 둡니다. 둘 다 바뀐 장은 '충돌'로 표시되어 고를 수 있습니다.

[상세도 · 시간 맞추기]  미리보기 아래
· 상세도를 낮추면 목록의 아래 단계가 접히고, 접힌 내용은 발표자 메모로 옮겨집니다. (지워지지 않습니다)
· [시간 맞추기]에 발표 시간을 넣으면 맞는 상세도를 골라 줍니다.

[고칠 방법 보기]  가운데
· 이 장을 고치는 방법을 실제 모습으로 나란히 보여 줍니다. 누르면 바뀝니다.

[가장 빠른 길]
· [한 번에 만들기] (왼쪽 아래): 나누기 → 알아서 고치기 → PPT 저장까지 한 번에 갑니다. 글이 비어 있으면 파일부터 고릅니다.
· 파일을 프로그램 아이콘(PPT자동만들기.exe) 위에 끌어다 놓으면 바로 읽어 옵니다.
· [모두 알아서 고치기] (가운데): '확인' 가운데 알아서 고칠 수 있는 것을 한꺼번에 고칩니다. [되돌리기] 한 번으로 되돌립니다.
· [내보내기] → 한꺼번에 모두 만들기: 발표용 PPT · 요약판 PPT · 유인물 PDF · 발표 원고 · 요약 문서를 한 폴더에 만듭니다.
· [디자인 견주기] (오른쪽): 지금 장을 모든 디자인(35종)으로 한꺼번에 보고 고릅니다.
· [도구] → 용어 통일 · 한 장 요약 만들기 · 진행 막대 넣기. 목차의 장 이름은 슬라이드 쇼에서 누르면 그 장으로 건너갑니다.

[새로 고침]  가운데
· 불러온 파일을 한글 · 워드에서 고쳐 저장했거나 왼쪽 글을 고치면, 단추에 '● 바뀜' 표시가 뜹니다.
· 누르면 바뀐 곳만 찾아 그 슬라이드만 새로 고칩니다. 내가 손본 슬라이드는 그대로 두고, 원문도 바뀐 장은 '충돌'로 표시합니다.

[더 적게 누르기]
· 다음 할 일 (둘째 줄의 큰 단추): 지금 가장 먼저 하면 좋은 일 하나를 보여 줍니다. Ctrl+Enter만 계속 눌러도 저장까지 갑니다.
· '확인' 알림 글을 누르면 그 문제에 맞는 고침이 바로 열립니다. 목록의 점검 칸을 두 번 눌러도 됩니다.
· 목적 고르기 (왼쪽 아래): '위원회 보고', '윗분 보고', '부서 교육', '회의 자료', '행사 · 안내' 가운데 하나만 누르면 서식 · 분량 · 글자 크기 · 시간을 맞추고 저장까지 합니다.
· 길잡이 (위쪽): 파일을 넣으면 저절로 뜹니다. 내용 살피기 → 순서 → 분량과 시간 → 서식과 화면 비율 → 글자 크기 → 점검 → 저장을
  한 단계씩 따라가며 왜 하는지 설명하고, 지금 자료에 맞는 제안을 합니다. [제안대로] 단추만 눌러 가도 저장까지 갑니다.
· [일괄 설정]: 글꼴 · 크기 · 굵기(진하게) · 줄 간격을 제목 · 소제목 · 본문별로 한꺼번에 정합니다. 화면 비율(16:9 · 4:3)도 여기에 있습니다.
  [화면에 알맞은 글자 크기 제안]은 글이 화면에서 차지하는 비중을 재어 알맞은 크기를 권합니다.
· 미리보기 아래 한 줄: 지금 쪽의 글자가 맨 뒷자리에서 읽히는지 알려 줍니다. (초록 읽힘 · 주황 조금 작음 · 빨강 작음)
· [전체 미리보기]: 만들어질 PPT의 모든 쪽을 한눈에 봅니다.
· 파일을 넣으면 문서 종류(회의록 · 공문 · 판결문 · 개정안 · 사고 보고)를 알아보고 틀에 맞춰 묶은 뒤, 줄글을 개조식으로 바꾸고 제목을 지어 줍니다. (AI 없이, 규칙으로)
· [도구] → 자동으로 만들기 → 내 PPT에서 배우기 / 내 규칙 만들기: 평소 쓰는 줄 수 · 말투와 '낱말 → 할 일' 규칙을 익혀 알아서 다듬을 때 씁니다.
· 미리보기의 글을 마우스 오른쪽 단추로 누르면 그 문장이 원문 어디에서 왔는지 왼쪽 칸에서 노랗게 짚어 줍니다.
· [명령 칸](Ctrl+K)에 문장으로 시킬 수 있습니다. 예) 3번 장은 표 대신 카드로 바꾸고, 결론은 말투를 부드럽게
· [도구] → 점검 → 파워포인트에서 고친 것 가져오기: 저장한 PPT를 파워포인트에서 고쳤다면 바뀐 곳을 찾아 반영합니다.
· [도구] → 점검 → 저장 전 검증 보고: 글꼴 · 넘침 · 개인정보 · 숫자 근거 · 쓰지 않을 말을 한 번에 살핍니다.
· 목록에서 오른쪽 단추 → 이 장만 예전 모습으로: 다른 장은 그대로 두고 그 장만 되돌립니다.
· [도구] → 점검 → 숫자 따라 고치기: 표 · 차트의 숫자를 고치면 그 숫자를 옮겨 쓴 다른 장 · 그래프 · 해석 · 제목까지 한 번에 따라 고칩니다.
· [도구] → 점검 → 근거 추적: 문장마다 원문 근거를 발표자 메모에 달고, 원문에 없는 문장을 가려냅니다.
· [도구] → 점검 → 환자 이름을 가명으로: 같은 사람은 모든 장에서 같은 가명(환자 A)으로 바꿉니다. 대응표는 이 PC에만 둡니다.
· [도구] → 점검 → 발표 환경에 맞게 다시 짜기: 거리 · 화면 · 비율 · 흑백 인쇄에 맞춰 글자 · 표 · 그래프를 다시 짭니다.
· [도구] → 발표 → 지난 발표에서 배운 대로 맞추기: 발표 화면에서 잰 시간 · 건너뛴 쪽 · 질문을 다음 자료에 반영합니다.
· [도구] → 자동으로 만들기 → 그래프 자동 추천: 숫자가 든 표에 어울리는 그래프를 권하고 만들어 줍니다.
· [도구] → 자료 → 엑셀로 대시보드 만들기: 엑셀 숫자로 지표 카드와 그래프를 한 장에 모읍니다.
· 미리보기의 글을 누르면 그 자리에서 바로 고칩니다. [다른 모양 보기]는 같은 내용을 다른 모양 세 가지로 그려 보여 줍니다.
· 디자인 목록 맨 끝의 [+ 서식 따오기]: 다른 PPT의 색 · 글꼴 · 표지 그림을 읽어 새 서식으로 넣습니다. (내용은 가져오지 않습니다)
· 지난번처럼: PPT를 저장할 때 쓴 도구 순서 · 디자인 · 상세도를 기억했다가 그대로 되풀이합니다. 이름을 붙여 간직할 수도 있습니다.
· 명령 칸 (Ctrl+K): '요약', '질문', '흑백'처럼 치면 그 기능이 바로 실행됩니다.
· 자주 쓰는 도구 5개가 둘째 줄에 저절로 올라옵니다.
· [도구] → 더 적게 누르기 → 오른쪽 단추 '보내기'에 넣기: 탐색기에서 문서를 오른쪽 단추 → 보내기 → PPT 자동 만들기.
· [도구] → 더 적게 누르기 → 지켜보는 폴더: 폴더에 문서를 넣으면 옆에 PPT가 만들어집니다. (프로그램이 켜져 있는 동안)

[내용 줄이기 (요약)]  [도구] → 자동으로 만들기
· 규칙으로 줄이기: 장마다 중요한 줄(숫자가 있는 줄, 제목 낱말이 든 줄, 맨 앞 줄, 결론을 나타내는 말이 든 줄)만 남깁니다. 뜻을 이해하지는 못합니다.
· AI 엔진으로 간추리기: 이 PC 안에서 도는 AI가 뜻을 보고 간추립니다. 엔진은 프로그램에 들어 있지 않아 따로 넣어야 합니다. (창의 [AI 엔진 폴더 열기 · 정하기])
· 줄인 줄은 발표자 메모로 옮겨지고, [줄이기 전으로 되돌리기]로 언제든 원래대로 돌아갑니다.

[4.5 도구 묶음]  맨 위 [도구]
· 점검 → 논리 흐름 점검: 배경 · 현황 · 문제 · 대책 · 일정 · 효과 가운데 빠진 고리를 찾고, 빠진 장의 틀을 넣어 줍니다.
· 점검 → 원문 대조 보기: 슬라이드의 글이 원문 어디에서 왔는지 나란히 보여 주고, 빠지거나 바뀐 줄에 색을 칠합니다.
· 자동으로 만들기 → 결론형 제목 제안 · 줄임말 풀이 장 만들기 · 지난 보고와 달라진 점
· 순서 · 판 바꾸기 → 순서 제안 보기: 지금 순서와, 차근차근 설명하는 순서 · 결론부터 말하는 순서를 나란히 보고 고릅니다.
  슬라이드로 나눈 뒤 흐름이 어긋나 보이면 [다음 할 일]에 저절로 뜹니다.
· 순서 · 판 바꾸기 → 결론부터 말하는 순서로 바꾸기 · 윗분용 3장 판 저장
· 발표 → 발표 화면(시간 따라잡기): 늦으면 건너뛰어도 되는 쪽을 권하고, 질문 · 결정 사항을 적습니다. → 후속 조치 문서 만들기
· 자료 → 엑셀 숫자 새로 고침: 엑셀 파일에서 가져온 표 · 차트를 엑셀이 바뀐 대로 다시 읽습니다.
· 미리보기 색 → 흑백으로 인쇄했을 때 / 빨강 · 초록 구분이 어려운 눈으로

[설명 자동 넣기]  맨 위 [도구]
· 표·차트 해석: 숫자를 읽어 '1월 120건 → 4월 150건, 25% 증가', '가장 높은 항목은 …' 같은 문장을 슬라이드 옆과 발표자 메모에 넣습니다.
· 발표 말: 모든 장에 그 장에서 할 말을 발표자 메모로 넣습니다. [한 번에 만들기]를 쓰면 함께 들어갑니다.
· 숫자에서 바로 확인되는 사실만 적습니다. 좋다·나쁘다 같은 판단과 원인은 직접 덧붙여 주세요.

[표 · 차트 넣기]  가운데
· 표처럼 생긴 칸에 바로 쓰거나, 엑셀에서 복사한 칸을 Ctrl+V로 붙여넣습니다. 엑셀·CSV 파일에서 바로 가져올 수도 있습니다.
· '모양'에서 표 · 막대 · 가로 막대 · 누적 · 꺾은선 · 원 · 도넛을 고르면 오른쪽에 바로 보입니다. '표와 차트 둘 다'는 두 장을 만듭니다.
· 표나 차트 슬라이드를 고른 채 누르면 그 슬라이드를 고칩니다.
· 내용 칸에 엑셀 칸을 그냥 붙여넣어도 알아서 표가 됩니다.

[도구]  맨 위
· 숫자 어긋남 살피기: 같은 항목의 숫자가 장마다 다르거나, 합계가 틀리거나, 비율 합이 100%가 아니면 알려 줍니다. (목록의 '확인'에도 나옵니다)
· 거리에 맞춘 글자 크기: 맨 뒷자리까지의 거리(기본 20m)를 넣으면 필요한 글자 크기를 알려 주고, [글자 크기 맞추기]로 모든 슬라이드의 글자를 한꺼번에 키웁니다.
  화면 너비를 모르면 거리의 4분의 1로 어림합니다. (어림 기준: 글자 높이 ≥ 거리 ÷ 200)
· 예상 질문 만들기: 출처·단위·비교 기준이 없는 숫자, 풀이 없는 줄임말, 두루뭉술한 말, 기한 없는 계획을 찾아 질문으로 바꿔 메모와 답변 준비 장에 넣습니다.
· 환자 정보 검사: 주민등록번호·전화번호·등록번호·이름 꼴을 찾아 가립니다. PPT로 저장할 때도 한 번 더 물어봅니다. 모든 개인정보를 잡아내지는 못합니다.
· 예행연습: 장을 넘기며 말해 보면 걸린 시간을 재어 내 말 빠르기를 익히고, 다음부터 발표 시간 어림에 씁니다.
· 슬라이드 은행: PPT로 저장한 장을 이 PC에 모아 두었다가 제목으로 비슷한 장을 꺼내 씁니다. 지난 PPT 폴더를 한꺼번에 담을 수도 있습니다.
· 접은 내용을 부록 장으로: 상세도로 접은 내용을 뒤쪽 부록 장으로 만들고, 본문의 [자세히 보기]와 부록의 [본문으로] 단추로 오갑니다.

[알아 둘 점]
· 창을 닫아도 하던 작업은 자동으로 저장되어 다음에 이어서 할 수 있습니다.
· 이 프로그램은 인터넷을 쓰지 않으며, 모든 처리는 이 PC 안에서만 이루어집니다."""

DEMO = [
    dict(kind="표지", title="발표 제목이 들어갑니다", body="부제 또는 소속\n20270101"),
    dict(kind="목록", title="슬라이드 제목", body="- 첫째 내용이 들어갑니다\n- 둘째 내용이 들어갑니다\n- 셋째 내용이 들어갑니다"),
]
SELFTEST = SAMPLES["예시 (모든 종류 보기)"]

STYLE = """
* { font-family: '맑은 고딕', 'Malgun Gothic', 'Noto Sans CJK KR'; font-size: 10pt; color: #1F2937; }
QMainWindow, QWidget#root, QDialog { background: #F3F5F9; }
QGroupBox { background: #FFFFFF; border: 1px solid #D9DEE8; border-radius: 10px; margin-top: 14px; padding: 14px 12px 12px 12px; font-weight: bold; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; color: #1E2761; font-size: 11pt; }
QPushButton { background: #FFFFFF; border: 1px solid #C5CCDA; border-radius: 6px; min-height: 30px; padding: 0 10px; font-weight: normal; }
QPushButton:hover { background: #EEF2FB; }
QPushButton:disabled { color: #A8AFBD; background: #F3F5F9; }
QPushButton::menu-indicator { width: 0; }
QPushButton#primary { background: #1E2761; color: #FFFFFF; border: 1px solid #1E2761; font-weight: bold; min-height: 38px; }
QPushButton#primary:hover { background: #2B3785; }
QPushButton#suggest { background: #FFF6E0; border: 1px solid #E0A526; color: #6B4A00; }
QPlainTextEdit, QLineEdit, QListWidget, QTreeWidget, QComboBox, QFontComboBox { background: #FFFFFF; border: 1px solid #C5CCDA; border-radius: 6px; padding: 5px; font-weight: normal; selection-background-color: #1E2761; selection-color: #FFFFFF; }
QLineEdit, QComboBox { min-height: 24px; }
QListWidget::item, QTreeWidget::item { padding: 5px 4px; }
QListWidget::item:selected, QTreeWidget::item:selected { background: #1E2761; color: #FFFFFF; }
QListWidget#designs::item { padding: 4px; border-radius: 6px; color: #1F2937; }
QListWidget#designs::item:selected { background: #DCE4F7; color: #1E2761; border: 2px solid #1E2761; }
QHeaderView::section { background: #EEF2FB; border: none; border-bottom: 1px solid #D9DEE8; padding: 5px 6px; font-weight: bold; color: #374151; }
QMenu { background: #FFFFFF; border: 1px solid #C5CCDA; padding: 4px; }
QMenu::item { padding: 6px 18px; }
QMenu::item:selected { background: #EEF2FB; }
QLabel, QCheckBox { font-weight: normal; }
QLabel#hint { color: #6B7280; font-size: 9pt; }
QLabel#field { color: #374151; font-weight: bold; }
"""


def data_dir():
    import tempfile
    for base in (os.environ.get("APPDATA") or os.path.expanduser("~"), tempfile.gettempdir()):
        d = os.path.join(base, "PPT자동만들기")
        try:
            os.makedirs(os.path.join(d, "그림"), exist_ok=True)
            os.makedirs(os.path.join(d, "사진모음"), exist_ok=True)
            return d
        except OSError:
            continue
    return tempfile.gettempdir()


def load_json(name, default):
    try:
        return json.load(open(os.path.join(data_dir(), name), encoding="utf-8"))
    except Exception:
        return default


def save_json(name, data):
    try:
        json.dump(data, open(os.path.join(data_dir(), name), "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass


# ───────────────────────── 슬라이드 그리기 (미리보기·디자인 그림 공용) ─────────────────────────
PIX = {}
_FM = {}


def measure(s, family):
    """실제 글꼴로 글의 폭을 잰다. (엔진이 넘침을 미리 계산하는 데 씀)"""
    fm = _FM.get(family)
    if fm is None:
        f = QFont(family); f.setPixelSize(100)
        fm = _FM[family] = QFontMetricsF(f)
    return fm.horizontalAdvance(s)


def big_style(on):
    return re.sub(r"font-size: (\d+)pt", lambda m: f"font-size: {round(int(m.group(1)) * 1.2)}pt", STYLE) if on else STYLE


def draw_text(p, r, value, size, color, bold, align, anchor, k, em="", font="", shadow=False):
    f = QFont(font or engine.OPT["font"]); f.setPixelSize(max(1, round(size / 72 * k))); f.setBold(bold)
    if shadow:                              # 제목 그림자: 옅은 글자를 살짝 어긋나게 한 번 더 그린다
        d = max(1.0, size / 72 * k * 0.045)
        draw_text(p, r.translated(d, d), engine.plain(value), size, engine.mix(color, "FFFFFF", 0.72) if color.upper() != "FFFFFF" else "000000", bold, align, anchor, k, "", font)
    if "**" in value or "__" in value or "==" in value:                       # 글 안 강조 · 밑줄 · 형광펜
        doc = QTextDocument(); doc.setDefaultFont(f); doc.setDocumentMargin(0)
        def rich(l):
            l = engine.EM.sub(lambda m: f"<b style='color:#{em or color}'>{m.group(1)}</b>", html.escape(l))
            l = engine.UL.sub(lambda m: f"<u>{m.group(1)}</u>", l)
            return engine.HL.sub(lambda m: f"<span style='background-color:#{engine.HL_COLOR}; color:#222222'>{m.group(1)}</span>", l)
        body = "<br>".join(rich(l) for l in value.split("\n"))
        doc.setHtml(f"<div align='{dict(l='left', c='center', r='right')[align]}' style='color:#{color}'>{body}</div>")
        doc.setTextWidth(r.width())
        hgt = doc.size().height()
        y = r.y() + (0 if anchor == "t" else (r.height() - hgt) / 2 if anchor == "m" else r.height() - hgt)
        p.save(); p.translate(r.x(), y); doc.drawContents(p); p.restore()
        return
    p.setFont(f); p.setPen(QColor("#" + color))
    flags = Qt.TextWordWrap | {"l": Qt.AlignLeft, "c": Qt.AlignHCenter, "r": Qt.AlignRight}[align] \
        | {"t": Qt.AlignTop, "m": Qt.AlignVCenter, "b": Qt.AlignBottom}[anchor]
    p.drawText(r.adjusted(0, -40, 0, 40) if anchor == "m" else r, flags, value)


def draw_chart(p, r, o, k):
    cats, series, cols, ct = o["cats"], o["series"], o["colors"], o["ctype"]
    lab = o["size"] / 72 * k * 1.9
    if ct in ("원", "도넛"):
        vals = [max(0, v) for v in series[0][1]]; tot = sum(vals) or 1
        d = min(r.width() * 0.5, r.height() - 0.2 * k)
        pie = QRectF(r.x() + r.width() * 0.05, r.center().y() - d / 2, d, d)
        a = 90 * 16
        p.setPen(Qt.NoPen)
        for i, v in enumerate(vals):
            span = -round(v / tot * 360 * 16)
            p.setBrush(QColor("#" + cols[i])); p.drawPie(pie, a, span); a += span
        if ct == "도넛":
            p.setBrush(QColor("#" + (o.get("back") or "FFFFFF")))
            p.drawEllipse(pie.adjusted(d * 0.27, d * 0.27, -d * 0.27, -d * 0.27))
        lx = pie.right() + 0.4 * k; ly = r.center().y() - lab * len(cats) / 2
        for i, c in enumerate(cats):
            p.setPen(Qt.NoPen); p.setBrush(QColor("#" + cols[i]))
            p.drawRect(QRectF(lx, ly + lab * i + lab * 0.3, lab * 0.4, lab * 0.4))
            draw_text(p, QRectF(lx + lab * 0.7, ly + lab * i, r.right() - lx - lab, lab), f"{c}  {vals[i]:g}{o['unit']}", o["size"], o["color"], False, "l", "m", k)
        return
    many = len(series) > 1
    plot = QRectF(r.x() + 0.3 * k, r.y() + lab * 0.6, r.width() - 0.6 * k, r.height() - lab * (2.9 if many else 1.8))
    if ct == "누적":
        top = max([sum(max(0, vs[i]) for _, vs in series) for i in range(len(cats))] + [1]) * 1.1
    else:
        top = max([v for _, vs in series for v in vs] + [1]) * 1.1
    n = max(1, len(cats))
    p.setPen(QPen(QColor("#" + o["grid"]), 1))
    if ct == "가로막대":
        left = plot.left() + plot.width() * 0.18; pw = plot.right() - left; gh = plot.height() / n
        for g in range(5):
            x = left + pw * g / 4
            p.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
        for ci, c in enumerate(cats):
            draw_text(p, QRectF(plot.left(), plot.top() + gh * ci, left - plot.left() - 0.1 * k, gh), c, o["size"], o["color"], False, "r", "m", k)
        bh = gh * 0.7 / len(series)
        p.setPen(Qt.NoPen)
        for si, (name, vs) in enumerate(series):
            for i, v in enumerate(vs):
                p.setBrush(QColor("#" + (o["points"][i] if o["points"] else cols[si])))
                p.drawRect(QRectF(left, plot.top() + gh * i + gh * 0.15 + bh * si, pw * max(0, v) / top, bh * 0.92))
    else:
        for g in range(5):
            y = plot.bottom() - plot.height() * g / 4
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        gw = plot.width() / n
        for ci, c in enumerate(cats):
            draw_text(p, QRectF(plot.left() + gw * ci, plot.bottom() + 2, gw, lab), c, o["size"], o["color"], False, "c", "m", k)
        base = [0.0] * n
        for si, (name, vs) in enumerate(series):
            col = QColor("#" + cols[si])
            if ct == "꺾은선":
                pts = [QPointF(plot.left() + gw * (i + 0.5), plot.bottom() - plot.height() * max(0, v) / top) for i, v in enumerate(vs)]
                p.setPen(QPen(col, max(1.5, 0.035 * k))); p.setBrush(Qt.NoBrush); p.drawPolyline(QPolygonF(pts))
                p.setBrush(col)
                for pt in pts:
                    p.drawEllipse(pt, 0.06 * k, 0.06 * k)
            elif ct == "누적":
                p.setPen(Qt.NoPen); p.setBrush(col)
                for i, v in enumerate(vs):
                    hh = plot.height() * max(0, v) / top
                    p.drawRect(QRectF(plot.left() + gw * i + gw * 0.22, plot.bottom() - base[i] - hh, gw * 0.56, hh)); base[i] += hh
            else:
                bw = gw * 0.7 / len(series)
                p.setPen(Qt.NoPen)
                for i, v in enumerate(vs):
                    p.setBrush(QColor("#" + (o["points"][i] if o["points"] else cols[si])))
                    hh = plot.height() * max(0, v) / top
                    p.drawRect(QRectF(plot.left() + gw * i + gw * 0.15 + bw * si, plot.bottom() - hh, bw * 0.92, hh))
    if many:
        lw = plot.width() / len(series)
        for si, (name, _) in enumerate(series):
            x = plot.left() + lw * si + lw * 0.3
            p.setPen(Qt.NoPen); p.setBrush(QColor("#" + cols[si]))
            p.drawRect(QRectF(x, r.bottom() - lab * 0.7, lab * 0.4, lab * 0.4))
            draw_text(p, QRectF(x + lab * 0.6, r.bottom() - lab, lw, lab), name, o["size"], o["color"], False, "l", "m", k)


def paint_page(p, frame, page):
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    p.setClipRect(frame)
    k = frame.width() / engine.canvas_w()
    ox, oy = frame.x(), frame.y()
    p.fillRect(frame, QColor("#" + page.bg))
    for o in page.ops:
        r = QRectF(ox + o["x"] * k, oy + o["y"] * k, o["w"] * k, o["h"] * k)
        if o["op"] == "box":
            p.setPen(Qt.NoPen); p.setBrush(QColor("#" + o["fill"]))
            if o["kind"] == "oval":
                p.drawEllipse(r)
            elif o["kind"] == "round":
                rad = o["radius"] * min(r.width(), r.height())
                p.drawRoundedRect(r, rad, rad)
            elif o["kind"] == "tri":
                a, b, c = r.topLeft(), r.bottomLeft(), r.bottomRight()
                if o["flip"] == "h":
                    a, b, c = r.topRight(), r.bottomRight(), r.bottomLeft()
                elif o["flip"] == "v":
                    a, b, c = r.bottomLeft(), r.topLeft(), r.topRight()
                p.drawPolygon(QPolygonF([QPointF(a), QPointF(b), QPointF(c)]))
            elif o["kind"] == "arrow":
                x, y, w, h = r.x(), r.y(), r.width(), r.height()
                p.drawPolygon(QPolygonF([QPointF(x, y + h * .3), QPointF(x + w * .55, y + h * .3), QPointF(x + w * .55, y),
                                         QPointF(x + w, y + h / 2), QPointF(x + w * .55, y + h), QPointF(x + w * .55, y + h * .7),
                                         QPointF(x, y + h * .7)]))
            else:
                p.drawRect(r)
        elif o["op"] == "text":
            draw_text(p, r, "\n".join(o["lines"]), o["size"], o["color"], o["bold"], o["align"], o["anchor"], k, o.get("em", ""), o.get("font", ""), bool(o.get("shadow")))
        elif o["op"] == "pic":
            pm = PIX.get(o["path"])
            if pm is None:
                pm = PIX[o["path"]] = QPixmap(o["path"])
            p.drawPixmap(r, pm, QRectF(pm.rect()))
        elif o["op"] == "chart":
            draw_chart(p, r, o, k)
        elif o["op"] == "table":
            rows = o["rows"]; nr, nc = len(rows), len(rows[0])
            hts = [v * k for v in o["heights"]] if o.get("heights") else [r.height() / nr] * nr
            ys = [r.y()]
            for hv in hts:
                ys.append(ys[-1] + hv)
            xs = [r.x()]
            for wv in o["widths"]:
                xs.append(xs[-1] + wv * k)
            for i in range(nr):
                ch = hts[i]
                fill = o["head_fill"] if i == 0 else (o["fill_a"] if i % 2 else o["fill_b"])
                p.setPen(Qt.NoPen); p.setBrush(QColor("#" + fill))
                p.drawRect(QRectF(r.x(), ys[i], r.width(), ch))
                for j in range(nc):
                    cell = QRectF(xs[j] + 0.18 * k, ys[i], xs[j + 1] - xs[j] - 0.36 * k, ch)
                    al = "c" if i == 0 and o["aligns"][j] == "r" else o["aligns"][j]
                    draw_text(p, cell, engine.plain(rows[i][j]), o["size"], o["head_color"] if i == 0 else o["color"], i == 0 or i in o["bold_rows"], al, "m", k)
    p.restore()


def thumbnail(theme, w=148):
    pm = QPixmap(w, round(w * 9 / 16)); pm.fill(Qt.white)
    keep = dict(engine.OPT); engine.set_opt()
    try:
        page = engine.build_pages([dict(kind="목록", title="슬라이드 제목", body="- 첫째 내용\n- 둘째 내용\n- 셋째 내용")], theme)[0][1]
    finally:
        engine.set_opt(keep)
    p = QPainter(pm); paint_page(p, QRectF(0, 0, pm.width(), pm.height()), page)
    p.setPen(QPen(QColor("#C5CCDA"), 1)); p.setBrush(Qt.NoBrush); p.drawRect(0, 0, pm.width() - 1, pm.height() - 1); p.end()
    return pm


class Combo(QComboBox):
    """마우스 휠로 값이 저절로 바뀌지 않는 고르기 칸"""
    def __init__(self):
        super().__init__(); self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, e):
        e.ignore()


class FontCombo(QFontComboBox):
    def __init__(self):
        super().__init__(); self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, e):
        e.ignore()


class Preview(QWidget):
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.page = None
        self.note = ""
        self.setMinimumSize(380, 214)
        self.pick = None          # 글을 눌렀을 때 부를 함수(글 번호) → 그 자리에서 고치기를 시작했으면 True
        self.can_edit = None      # 글 번호 → 고칠 수 있는 글인지 (마우스 모양을 바꾸는 데 쓴다)
        self.menu = None          # 오른쪽 단추를 눌렀을 때 부를 함수(글 번호 또는 None, 화면 위치)
        self.editor = None
        self.setMouseTracking(True)

    def show_page(self, page, note=""):
        self.end_edit(False)
        self.page, self.note = page, note
        self.update()

    def frame(self):
        cw = engine.canvas_w()
        k = min(self.width() / cw, self.height() / engine.H)
        return k, QRectF((self.width() - cw * k) / 2, (self.height() - engine.H * k) / 2, cw * k, engine.H * k)

    def op_rect(self, o):
        k, fr = self.frame()
        return QRectF(fr.x() + o["x"] * k, fr.y() + o["y"] * k, o["w"] * k, o["h"] * k)

    def op_at(self, pos):
        if self.page is None:
            return None
        hit = None
        for i, o in enumerate(self.page.ops):
            if o["op"] == "text" and any(str(l).strip() for l in o.get("lines", [])) and self.op_rect(o).adjusted(-2, -2, 2, 2).contains(QPointF(pos)):
                if hit is None or o["w"] * o["h"] <= self.page.ops[hit]["w"] * self.page.ops[hit]["h"]:
                    hit = i
        return hit

    def mouseMoveEvent(self, e):
        if self.can_edit:
            i = self.op_at(e.position())
            self.setCursor(Qt.IBeamCursor if i is not None and self.can_edit(i) else Qt.PointingHandCursor)

    def mouseReleaseEvent(self, e):
        if self.editor is not None:
            self.end_edit(True); return
        i = self.op_at(e.position()) if self.pick else None
        if i is not None and self.pick(i):
            return
        self.clicked.emit()

    def contextMenuEvent(self, e):
        if self.menu:
            self.menu(self.op_at(QPointF(e.pos())), e.globalPos())

    def start_edit(self, i, value, done):
        """i번째 글 자리에 입력 칸을 띄운다. Enter: 반영 · Esc: 그만두기"""
        self.end_edit(False)
        o = self.page.ops[i]; k, _ = self.frame(); r = self.op_rect(o)
        ed = QLineEdit(value, self); ed.setObjectName("inline")
        f = QFont(o.get("font") or engine.OPT["font"]); f.setPixelSize(int(max(13, min(22, o["size"] / 72 * k)))); ed.setFont(f)
        h = max(30, f.pixelSize() + 14); w = max(r.width(), 220)
        x = min(max(2, r.x()), max(2, self.width() - w - 2)); y = min(max(2, r.y() + (r.height() - h) / 2 if r.height() < h * 2 else r.y()), self.height() - h - 2)
        ed.setGeometry(int(x), int(y), int(min(w, self.width() - 4)), int(h))
        ed.setStyleSheet("QLineEdit#inline { background: #FFFBE6; color: #111827; border: 2px solid #2563EB; border-radius: 4px; padding: 2px 6px; }")
        ed.setToolTip("Enter: 반영  ·  Esc: 그만두기")
        self.editor, self.edit_done = ed, done
        ed.returnPressed.connect(lambda: self.end_edit(True))
        ed.installEventFilter(self)
        ed.show(); ed.setFocus(); ed.selectAll()

    def eventFilter(self, obj, e):
        if obj is self.editor:
            if e.type() == e.Type.KeyPress and e.key() == Qt.Key_Escape:
                self.end_edit(False); return True
            if e.type() == e.Type.FocusOut:
                QTimer.singleShot(0, lambda: self.end_edit(True))
        return super().eventFilter(obj, e)

    def end_edit(self, keep):
        ed = self.editor
        if ed is None:
            return
        self.editor = None; done = self.edit_done; self.edit_done = None
        value = ed.text(); ed.removeEventFilter(self); ed.hide(); ed.deleteLater()
        if keep and done:
            done(value)

    def paintEvent(self, _):
        p = QPainter(self)
        k, frame = self.frame()
        if self.page is None:
            p.fillRect(frame, QColor("#FFFFFF")); p.setPen(QColor("#6B7280"))
            p.drawText(frame, Qt.AlignCenter | Qt.TextWordWrap, self.note)
        else:
            paint_page(p, frame, self.page)
        p.setPen(QPen(QColor("#C5CCDA"), 1)); p.setBrush(Qt.NoBrush); p.drawRect(frame.adjusted(0, 0, -1, -1))


class BigPreview(QDialog):
    """미리보기를 크게 보는 창 (← → 로 넘기기)"""
    def __init__(self, parent, pages, i):
        super().__init__(parent)
        self.setWindowTitle("크게 보기"); self.resize(1040, 660)
        self.pages, self.i = pages, i
        v = QVBoxLayout(self); v.setContentsMargins(12, 12, 12, 12)
        self.view = Preview(); self.view.setCursor(Qt.ArrowCursor); v.addWidget(self.view, 1)
        h = QHBoxLayout(); h.setSpacing(6)
        b1 = QPushButton("◀ 앞 장"); b2 = QPushButton("뒷 장 ▶"); b3 = QPushButton("닫기")
        self.pos = QLabel("", alignment=Qt.AlignCenter)
        b1.clicked.connect(lambda: self.go(-1)); b2.clicked.connect(lambda: self.go(1)); b3.clicked.connect(self.accept)
        for w in (b1, self.pos, b2, b3):
            h.addWidget(w, 1)
        v.addLayout(h)
        self.go(0)

    def go(self, d):
        self.i = max(0, min(len(self.pages) - 1, self.i + d))
        self.view.show_page(self.pages[self.i][1]); self.pos.setText(f"{self.i + 1} / {len(self.pages)} 장")

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Left, Qt.Key_Up, Qt.Key_PageUp):
            self.go(-1)
        elif e.key() in (Qt.Key_Right, Qt.Key_Down, Qt.Key_PageDown, Qt.Key_Space):
            self.go(1)
        else:
            super().keyPressEvent(e)


class OverviewDialog(QDialog):
    """전체 미리보기: 만들어질 PPT의 모든 쪽을 한눈에 본다. 쪽을 누르면 그 쪽으로 간다."""
    def __init__(self, main, pages, i, note=""):
        super().__init__(main)
        self.setWindowTitle(f"전체 미리보기 - 모두 {len(pages)}쪽"); self.resize(1120, 700); self.pages = pages; self.i = i; self.big = False
        v = QVBoxLayout(self); v.setContentsMargins(12, 12, 12, 12); v.setSpacing(8)
        lab = QLabel(note or "저장하면 이 모습 그대로 PPT가 됩니다. 쪽을 두 번 누르면 그 쪽으로 갑니다.", objectName="hint"); lab.setWordWrap(True); v.addWidget(lab)
        self.lst = QListWidget(); self.lst.setViewMode(QListView.IconMode); self.lst.setResizeMode(QListView.Adjust); self.lst.setMovement(QListView.Static)
        cw = engine.canvas_w(); w = 250; h = round(w * engine.H / cw)
        self.lst.setIconSize(QSize(w, h)); self.lst.setGridSize(QSize(w + 16, h + 34)); self.lst.setSpacing(4)
        self.lst.setToolTip("모든 쪽의 실제 모습입니다. 한 번 누르면 고르고, 두 번 누르면 그 쪽으로 갑니다.")
        for n, (_, pg) in enumerate(pages):
            pm = QPixmap(w, h); pm.fill(Qt.white); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
            paint_page(p, QRectF(0, 0, w, h), pg); p.setPen(QPen(QColor("#C5CCDA"), 1)); p.setBrush(Qt.NoBrush); p.drawRect(0, 0, w - 1, h - 1); p.end()
            ic = QIcon(); ic.addPixmap(pm, QIcon.Normal); ic.addPixmap(pm, QIcon.Selected)
            it = QListWidgetItem(ic, f"{n + 1:02d}  {page_title(pg)[:16]}"); it.setTextAlignment(Qt.AlignHCenter); self.lst.addItem(it)
        self.lst.setCurrentRow(i); self.lst.itemDoubleClicked.connect(lambda _: self.take(False)); v.addWidget(self.lst, 1)
        row = QHBoxLayout(); row.setSpacing(6)
        b1 = QPushButton("이 쪽으로 가기", objectName="primary"); b1.setToolTip("고른 쪽을 가운데 편집 칸과 미리보기에 엽니다."); b1.clicked.connect(lambda: self.take(False))
        b2 = QPushButton("이 쪽 크게 보기"); b2.setToolTip("고른 쪽을 화면 가득 크게 봅니다. ← → 로 넘길 수 있습니다."); b2.clicked.connect(lambda: self.take(True))
        b3 = QPushButton("닫기"); b3.setToolTip("창을 닫습니다."); b3.clicked.connect(self.reject)
        row.addStretch(1)
        for b in (b1, b2, b3):
            b.setFixedWidth(150); row.addWidget(b)
        v.addLayout(row)

    def take(self, big):
        self.i = max(0, self.lst.currentRow()); self.big = big; self.accept()


class PasteEdit(QPlainTextEdit):
    """그림(캡처)을 붙여넣으면 그림 슬라이드로 넘겨 주는 글 칸"""
    imagePasted = Signal(object)
    textPasted = Signal(str)

    def canInsertFromMimeData(self, src):
        return src.hasImage() or super().canInsertFromMimeData(src)

    def insertFromMimeData(self, src):
        if src.hasImage() and not src.hasText():
            self.imagePasted.emit(src.imageData())
        else:
            super().insertFromMimeData(src)
            if src.hasText():
                self.textPasted.emit(src.text())


def grids_from_file(path):
    """엑셀의 시트들(4개까지) 또는 CSV를 [(시트 이름, 줄·칸)]로 읽는다. 시트마다 30줄 × 8칸까지"""
    if path.lower().endswith(".csv"):
        return [(os.path.splitext(os.path.basename(path))[0], grid_from_file(path))]
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True); out = []
    for ws in wb.worksheets[:8]:
        rows = []
        for r in ws.iter_rows(values_only=True):
            rows.append(["" if v is None else (f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)) for v in r])
            if len(rows) > 200:
                break
        rows = [[str(c).strip() for c in r] for r in rows if any(str(c).strip() for c in r)][:30]
        keep = [j for j in range(max((len(r) for r in rows), default=0)) if any(j < len(r) and r[j] for r in rows)][:8]
        rows = [[r[j] if j < len(r) else "" for j in keep] for r in rows]
        if len(rows) >= 3:
            out.append((ws.title, rows))
    return out[:4]


def grid_from_file(path):
    """엑셀(.xlsx·.xlsm)이나 CSV 파일의 첫 시트를 줄·칸으로 읽는다. (30줄 × 8칸까지)"""
    rows = []
    if path.lower().endswith(".csv"):
        import csv
        for enc in ("utf-8-sig", "cp949"):
            try:
                rows = [r for r in csv.reader(open(path, encoding=enc, newline=""))]; break
            except UnicodeDecodeError:
                continue
    else:
        import openpyxl
        ws = openpyxl.load_workbook(path, data_only=True, read_only=True).active
        for r in ws.iter_rows(values_only=True):
            rows.append(["" if v is None else (f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)) for v in r])
    rows = [[str(c).strip() for c in r] for r in rows if any(str(c).strip() for c in r)][:30]
    keep = [j for j in range(max((len(r) for r in rows), default=0)) if any(j < len(r) and r[j] for r in rows)][:8]
    return [[r[j] if j < len(r) else "" for j in keep] for r in rows]


class GridEdit(QTableWidget):
    """엑셀에서 복사한 칸을 그대로 붙여넣을 수 있는 표"""
    changed = Signal()

    def __init__(self):
        super().__init__(5, 3)
        self.horizontalHeader().setDefaultSectionSize(110); self.verticalHeader().setDefaultSectionSize(28)
        self.itemChanged.connect(lambda *_: self.changed.emit())
        self.setToolTip("칸을 눌러 바로 씁니다. 첫 줄은 머리글, 첫 칸은 항목 이름입니다.\n엑셀에서 복사한 칸은 Ctrl+V로 한꺼번에 붙여넣을 수 있습니다. Delete로 고른 칸을 지웁니다.")
        self.label()

    def label(self):
        self.setVerticalHeaderLabels(["머리글"] + [str(i) for i in range(1, self.rowCount())])
        self.setHorizontalHeaderLabels(["항목"] + [f"값 {j}" for j in range(1, self.columnCount())])

    def rows(self):
        out = [[(self.item(r, c).text().strip() if self.item(r, c) else "") for c in range(self.columnCount())] for r in range(self.rowCount())]
        out = [r for r in out if any(r)]
        keep = [j for j in range(self.columnCount()) if any(r[j] for r in out)]
        return [[r[j].replace("|", "/").replace("\n", " ") for j in keep] for r in out]

    def set_rows(self, rows):
        self.blockSignals(True)
        self.setRowCount(max(5, len(rows) + 1)); self.setColumnCount(max(3, max((len(r) for r in rows), default=0)))
        self.clearContents()
        for r, row in enumerate(rows):
            for c, v in enumerate(row):
                self.setItem(r, c, QTableWidgetItem(str(v)))
        self.label(); self.blockSignals(False); self.changed.emit()

    def paste(self, text=None):
        text = QApplication.clipboard().text() if text is None else text
        lines = [l for l in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
        while lines and not lines[-1].strip():
            lines.pop()
        if not lines:
            return
        cells = [l.split("\t") if "\t" in l else ([c.strip() for c in l.strip().strip("|").split("|")] if "|" in l else [l]) for l in lines]
        r0, c0 = max(self.currentRow(), 0), max(self.currentColumn(), 0)
        self.blockSignals(True)
        self.setRowCount(min(31, max(self.rowCount(), r0 + len(cells)))); self.setColumnCount(min(8, max(self.columnCount(), c0 + max(len(r) for r in cells))))
        for i, row in enumerate(cells):
            for j, v in enumerate(row):
                if r0 + i < self.rowCount() and c0 + j < self.columnCount():
                    self.setItem(r0 + i, c0 + j, QTableWidgetItem(v.strip()))
        self.label(); self.blockSignals(False); self.changed.emit()

    def keyPressEvent(self, e):
        if e.matches(QKeySequence.Paste):
            self.paste()
        elif e.key() == Qt.Key_Delete:
            for it in self.selectedItems():
                it.setText("")
        else:
            super().keyPressEvent(e)


class GridDialog(QDialog):
    """표·차트 넣기: 칸에 쓰거나 엑셀에서 붙여넣고, 표나 차트로 바로 본다."""
    LOOKS = ["표", "막대 차트", "가로 막대 차트", "누적 막대 차트", "꺾은선 차트", "원 차트", "도넛 차트", "표와 차트 둘 다 (두 장)"]
    TAGS = {"막대 차트": "막대", "가로 막대 차트": "가로막대", "누적 막대 차트": "누적", "꺾은선 차트": "꺾은선", "원 차트": "원", "도넛 차트": "도넛"}

    def __init__(self, main, sl=None):
        super().__init__(main)
        self.main = main
        self.setWindowTitle("표 · 차트 넣기"); self.resize(1120, 600)
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(8)
        top = QGridLayout(); top.setHorizontalSpacing(8); v.addLayout(top)
        self.title = QLineEdit(); self.title.setToolTip("슬라이드 제목입니다.")
        self.look = Combo(); self.look.addItems(self.LOOKS); self.look.setToolTip("같은 숫자를 표로 볼지 차트로 볼지 고릅니다. 고르면 오른쪽에 바로 보입니다.")
        self.unit = QLineEdit(); self.unit.setPlaceholderText("예) 건, 명, %"); self.unit.setFixedWidth(110); self.unit.setToolTip("차트 숫자 뒤에 붙는 단위입니다. (차트일 때)")
        self.hi = Combo(); self.hi.setToolTip("막대 하나만 눈에 띄게 색을 달리합니다. (값이 한 종류인 막대 차트일 때)")
        top.addWidget(QLabel("제목", objectName="field"), 0, 0); top.addWidget(self.title, 0, 1)
        top.addWidget(QLabel("모양", objectName="field"), 0, 2); top.addWidget(self.look, 0, 3)
        top.addWidget(QLabel("단위", objectName="field"), 0, 4); top.addWidget(self.unit, 0, 5)
        top.addWidget(QLabel("강조", objectName="field"), 0, 6); top.addWidget(self.hi, 0, 7)
        top.setColumnStretch(1, 1)
        mid = QHBoxLayout(); mid.setSpacing(12); v.addLayout(mid, 1)
        left = QVBoxLayout(); left.setSpacing(6); mid.addLayout(left, 5)
        self.grid = GridEdit(); left.addWidget(self.grid, 1)
        bar = QGridLayout(); bar.setSpacing(6); left.addLayout(bar)
        for k, (name, fn, tip) in enumerate((
                ("엑셀에서 붙여넣기", lambda: self.grid.paste(), "엑셀이나 한글 표에서 칸을 복사(Ctrl+C)한 뒤 누르세요. 고른 칸부터 채웁니다. (Ctrl+V도 됩니다)"),
                ("엑셀 파일에서 가져오기", self.from_file, "엑셀(.xlsx)이나 CSV 파일의 첫 시트를 읽어 옵니다. (30줄 × 8칸까지)"),
                ("가로세로 바꾸기", self.flip, "줄과 칸을 서로 바꿉니다."),
                ("모두 지우기", lambda: self.grid.set_rows([]), "표를 비웁니다."),
                ("줄 추가", lambda: self.resize_grid(1, 0), "맨 아래에 줄을 하나 더합니다."),
                ("줄 삭제", lambda: self.resize_grid(-1, 0), "고른 줄(없으면 맨 아래 줄)을 지웁니다."),
                ("칸 추가", lambda: self.resize_grid(0, 1), "맨 오른쪽에 칸을 하나 더합니다. (8칸까지)"),
                ("칸 삭제", lambda: self.resize_grid(0, -1), "고른 칸(없으면 맨 오른쪽 칸)을 지웁니다."))):
            b = QPushButton(name); b.setToolTip(tip); b.clicked.connect(fn); bar.addWidget(b, k // 4, k % 4)
        right = QVBoxLayout(); right.setSpacing(6); mid.addLayout(right, 5)
        self.view = Preview(); self.view.setCursor(Qt.ArrowCursor); right.addWidget(self.view, 1)
        self.msg = QLabel("", objectName="hint"); self.msg.setWordWrap(True); self.msg.setMinimumHeight(40); right.addWidget(self.msg)
        end = QHBoxLayout(); end.setSpacing(6); v.addLayout(end)
        self.ok = QPushButton("슬라이드에 넣기", objectName="primary"); self.ok.setToolTip("지금 보이는 모습으로 슬라이드를 만듭니다."); self.ok.clicked.connect(self.accept)
        no = QPushButton("닫기"); no.setToolTip("넣지 않고 닫습니다."); no.clicked.connect(self.reject)
        self.ins = QCheckBox("해석 문장 함께 넣기"); self.ins.setChecked(main.cfg.get("grid_ins", True))
        self.ins.setToolTip("숫자를 읽어 해석 문장(가장 큰 값, 늘고 줄어든 정도, 합계, 비중)을 표·차트 옆에 넣습니다.\n넣은 뒤에 내용 칸에서 고치거나 지울 수 있습니다.")
        end.addWidget(self.ins, 3); end.addWidget(no, 1); end.addWidget(self.ok, 2)
        self.source = (sl or {}).get("_xl", "")
        self.edit = bool(sl) and sl.get("kind") in ("표", "차트")
        if self.edit:
            self.load(sl); self.ok.setText("이 슬라이드 고치기")
        for sig in (self.grid.changed, self.look.currentIndexChanged, self.unit.textChanged, self.title.textChanged, self.hi.currentIndexChanged, self.ins.toggled):
            sig.connect(self.refresh)
        self.refresh()

    def load(self, sl):
        ls = engine.body_lines(sl.get("body", "")); self.title.setText(sl.get("title", ""))
        self.extra = [l for l in sl.get("body", "").splitlines() if engine.MEMO.match(l) or engine.LEAD.match(l) or engine.FOOT.match(l)
                      or (engine.DASH.match(l) and "|" not in l and "\t" not in l)]
        if sl["kind"] == "차트":
            groups, _ = engine.chart_groups(ls); g = groups[0] if groups else []
            c = engine.parse_chart(g)
            self.look.setCurrentText(next((k for k, t in self.TAGS.items() if t == c["ctype"]), "막대 차트")); self.unit.setText(c["unit"])
            rows = engine.parse_rows([l for l in g if not l.strip().startswith("[")])
            self.grid.set_rows(rows if rows and all(engine.to_num(x) is None for x in rows[0][1:]) else [["항목", "값"]] + rows)
            self.fill_hi(); self.hi.setCurrentIndex(c["hi"] + 1)
        else:
            self.grid.set_rows(engine.parse_rows([l for l in ls if not (engine.DASH.match(l) and "|" not in l and "\t" not in l)]))

    def fill_hi(self):
        cur = self.hi.currentText(); cats = [r[0] for r in self.grid.rows()[1:] if r and r[0]]
        if [self.hi.itemText(i) for i in range(1, self.hi.count())] != cats:
            self.hi.blockSignals(True); self.hi.clear(); self.hi.addItems(["없음"] + cats)
            self.hi.setCurrentIndex(max(0, self.hi.findText(cur))); self.hi.blockSignals(False)

    def resize_grid(self, dr, dc):
        g = self.grid; g.blockSignals(True)
        if dr > 0 and g.rowCount() < 31:
            g.insertRow(g.rowCount())
        elif dr < 0 and g.rowCount() > 2:
            g.removeRow(g.currentRow() if g.currentRow() > 0 else g.rowCount() - 1)
        if dc > 0 and g.columnCount() < 8:
            g.insertColumn(g.columnCount())
        elif dc < 0 and g.columnCount() > 2:
            g.removeColumn(g.currentColumn() if g.currentColumn() > 0 else g.columnCount() - 1)
        g.label(); g.blockSignals(False); g.changed.emit()

    def flip(self):
        rows = self.grid.rows()
        if rows:
            n = max(len(r) for r in rows)
            self.grid.set_rows([[r[j] if j < len(r) else "" for r in rows] for j in range(min(n, 31))][:31])

    def from_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "엑셀 파일에서 가져오기", self.main.cfg.get("dir", ""), "엑셀 · CSV (*.xlsx *.xlsm *.csv)")
        if not path:
            return
        try:
            rows = grid_from_file(path)
        except Exception as e:
            QMessageBox.warning(self, APP, f"파일을 읽지 못했습니다.\n\n{e}"); return
        if not rows:
            QMessageBox.information(self, APP, "파일에 내용이 없습니다."); return
        self.grid.set_rows(rows); self.source = path
        if not self.title.text().strip():
            self.title.setText(os.path.splitext(os.path.basename(path))[0])

    def slides(self):
        """지금 표의 내용으로 만들 슬라이드 목록"""
        rows = self.grid.rows(); look = self.look.currentText(); title = self.title.text().strip()
        if not rows:
            return []
        text = "\n".join(" | ".join(r) for r in rows)
        extra = getattr(self, "extra", [])
        table = dict(kind="표", title=title, body="\n".join([text] + extra))
        if look == "표":
            return [table]
        tag = self.TAGS.get(look, "막대")
        head = [f"[{tag}]"] + ([f"[단위] {self.unit.text().strip()}"] if self.unit.text().strip() else []) + ([f"[강조] {self.hi.currentText()}"] if self.hi.currentIndex() > 0 else [])
        chart = dict(kind="차트", title=title, body="\n".join(head + [text] + extra))
        return [table, dict(chart, body="\n".join(head + [text]))] if look.startswith("표와") else [chart]

    def result(self):
        """넣을 슬라이드 (해석 문장 포함)"""
        out = self.slides()
        self.main.cfg["grid_ins"] = self.ins.isChecked()
        if self.ins.isChecked() and out:
            insight.apply(out[-1:], facts=True)
        return out

    def refresh(self, *_):
        self.fill_hi()
        chart = self.look.currentText() != "표"
        self.unit.setEnabled(chart); self.hi.setEnabled(chart)
        sl = self.result(); rows = self.grid.rows(); warn = ""
        if not sl:
            self.view.show_page(None, "왼쪽 표에 내용을 쓰거나 엑셀에서 붙여넣으세요.\n\n첫 줄은 머리글(구분 · 건수 …),\n첫 칸은 항목 이름입니다."); self.msg.setText(""); self.ok.setEnabled(False)
            return
        self.ok.setEnabled(True)
        try:
            pages = engine.build_pages(sl, self.main.theme()); self.view.show_page(pages[-1][1])
            if chart:
                c = engine.parse_chart(engine.body_lines(sl[-1]["body"]))
                if not c["series"]:
                    warn = "차트로 그릴 숫자가 없습니다. 둘째 칸부터 숫자를 넣어 주세요."
                elif self.look.currentText() in ("원 차트", "도넛 차트") and len(rows[0]) > 2:
                    warn = "원·도넛 차트는 첫 번째 값 칸만 그립니다."
                elif len(c["cats"]) > 10:
                    warn = "항목이 10개를 넘어 차트가 빽빽합니다. 표로 보여 주는 편이 낫습니다."
            else:
                if len(rows) > 8:
                    warn = f"줄이 많아 {len(pages)}장으로 나뉩니다."
                if max(len(r) for r in rows) > 6:
                    warn = "칸이 6개를 넘어 글자가 빽빽합니다."
            bad = numcheck.find(sl)
            if bad:
                warn = (warn + "  " if warn else "") + next(iter(bad.values()))[0]
        except Exception as e:
            self.view.show_page(None, f"미리보기를 그리지 못했습니다.\n{e}")
        self.msg.setText(f"<span style='color:#C2410C; font-weight:bold'>{html.escape(warn)}</span>" if warn else "줄 {}개 · 칸 {}개".format(len(rows) - 1, max(len(r) for r in rows)))


class SlideList(QTreeWidget):
    """번호 · 종류 · 제목 · 점검을 칸에 맞춰 보여 주는 슬라이드 목록 (끌어서 순서 바꾸기)"""
    currentRowChanged = Signal(int)
    reordered = Signal(list)

    def __init__(self):
        super().__init__()
        self.setColumnCount(4); self.setHeaderLabels(["번호", "종류", "제목", "점검"])
        self.setRootIsDecorated(False); self.setUniformRowHeights(True); self.setAllColumnsShowFocus(True)
        hd = self.header(); hd.setStretchLastSection(False); hd.setSectionsMovable(False)
        for c, w in ((0, 46), (1, 78), (3, 52)):
            hd.setSectionResizeMode(c, QHeaderView.Fixed); self.setColumnWidth(c, w)
        hd.setSectionResizeMode(2, QHeaderView.Stretch)
        self.setDragDropMode(QAbstractItemView.InternalMove); self.setDefaultDropAction(Qt.MoveAction)
        self.currentItemChanged.connect(lambda cur, _: self.currentRowChanged.emit(self.indexOfTopLevelItem(cur) if cur else -1))

    def fill(self, slides, issues):
        self.clear()
        for i, s in enumerate(slides):
            it = QTreeWidgetItem([f"{i + 1:02d}", s["kind"], ("(숨김) " if s.get("_hide") else "") + (s["title"] or "(제목 없음)"), ""])
            it.setData(0, Qt.UserRole, i)
            it.setFlags(it.flags() & ~Qt.ItemIsDropEnabled)
            it.setTextAlignment(3, Qt.AlignCenter)
            self.addTopLevelItem(it)
        self.mark(issues)

    def set_row(self, r, s):
        it = self.topLevelItem(r)
        if it:
            it.setText(1, s["kind"]); it.setText(2, ("(숨김) " if s.get("_hide") else "") + (s["title"] or "(제목 없음)"))

    MARKS = {"충돌": ("충돌", "#B91C1C", "원문도 바뀌고 내가 손본 것도 있습니다. 아래 안내 단추를 눌러 고르세요."),
             "갱신": ("갱신", "#1D4ED8", "개정본에서 바뀐 내용으로 새로 고쳤습니다."),
             "새로": ("새로", "#1D4ED8", "개정본에 새로 생긴 내용입니다."),
             "원문 삭제": ("삭제됨", "#6B7280", "개정본에서는 빠진 내용이지만, 내가 손본 장이라 남겨 두었습니다."),
             "기억": ("기억", "#047857", "전에 고친 것을 기억해 먼저 적용했습니다. 아래 안내 단추를 누르면 원래대로 돌아갑니다.")}

    def mark(self, issues, notes=None):
        notes = notes or {}
        for r in range(self.topLevelItemCount()):
            it = self.topLevelItem(r); m = issues.get(r); n = self.MARKS.get(notes.get(r))
            label, color = ("확인", "#C2410C") if m else ("", "#C2410C")
            if n and (n[0] == "충돌" or not m):
                label, color = n[0], n[1]
            it.setText(3, label)
            it.setForeground(3, QColor(color))
            tip = "\n".join(["· " + x for x in m or []] + (["· " + n[2]] if n else []))
            for c in range(4):
                it.setToolTip(c, tip)

    def currentRow(self):
        it = self.currentItem()
        return self.indexOfTopLevelItem(it) if it else -1

    def setCurrentRow(self, r):
        self.setCurrentItem(self.topLevelItem(r))

    def dropEvent(self, e):
        super().dropEvent(e)
        order = [self.topLevelItem(r).data(0, Qt.UserRole) for r in range(self.topLevelItemCount())]
        if sorted(order) == list(range(len(order))) and order != sorted(order):
            self.reordered.emit(order)


# ───────────────────────── 그림 모음 창 ─────────────────────────
class Gallery(QDialog):
    artChosen = Signal(str)
    photoChosen = Signal(str)

    def __init__(self, parent, color, shared=""):
        super().__init__(parent)
        self.setWindowTitle("그림 모음 - 저작권 걱정 없는 그림")
        self.resize(660, 640)
        self.shared = os.path.join(shared, "사진모음") if shared else ""
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(8)
        v.addWidget(QLabel("직접 그린 그림  (누르면 지금 고른 슬라이드에 들어갑니다)", objectName="field"))
        self.icons = QListWidget(objectName="designs")
        self.icons.setViewMode(QListView.IconMode); self.icons.setIconSize(QSize(56, 56)); self.icons.setGridSize(QSize(84, 88))
        self.icons.setResizeMode(QListView.Adjust); self.icons.setMovement(QListView.Static)
        for name, tip in (("자동", "제목의 낱말을 보고 어울리는 그림을 알아서 넣습니다."), ("없음", "이 슬라이드에는 그림을 넣지 않습니다.")):
            it = QListWidgetItem(QIcon(self.word(name)), name); it.setToolTip(tip); it.setTextAlignment(Qt.AlignHCenter); self.icons.addItem(it)
        for name in art.ICONS:
            pm = QPixmap(art.icon(name, color, engine.mix("FFFFFF", color, 0.35), 192))
            ic = QIcon(); ic.addPixmap(pm, QIcon.Normal); ic.addPixmap(pm, QIcon.Selected)
            it = QListWidgetItem(ic, name); it.setToolTip(f"'{name}' 그림을 넣습니다. 색은 고른 디자인에 맞춰 바뀝니다.")
            it.setTextAlignment(Qt.AlignHCenter); self.icons.addItem(it)
        self.icons.itemClicked.connect(lambda it: (self.artChosen.emit(it.text()), self.accept()))
        v.addWidget(self.icons, 3)
        v.addWidget(QLabel("내 사진 모음  (누르면 그림 슬라이드로 들어갑니다)", objectName="field"))
        self.photos = QListWidget(objectName="designs")
        self.photos.setViewMode(QListView.IconMode); self.photos.setIconSize(QSize(120, 80)); self.photos.setGridSize(QSize(136, 112))
        self.photos.setResizeMode(QListView.Adjust); self.photos.setMovement(QListView.Static); self.photos.setWordWrap(True)
        self.photos.itemClicked.connect(lambda it: (self.photoChosen.emit(it.data(Qt.UserRole)), self.accept()))
        v.addWidget(self.photos, 2)
        note = QLabel("사진은 프로그램에 들어 있지 않습니다. 병원에서 직접 찍었거나 써도 된다고 확인한 사진을 [사진 추가]로 담아 두면 "
                      "언제든 골라 쓸 수 있습니다.", objectName="hint")
        note.setWordWrap(True); v.addWidget(note)
        h = QHBoxLayout(); h.setSpacing(6)
        b1 = QPushButton("사진 추가"); b1.setToolTip("이 PC의 사진을 골라 내 사진 모음에 담습니다. (여러 장 가능)"); b1.clicked.connect(self.add_photos)
        b2 = QPushButton("사진 폴더 열기"); b2.setToolTip("내 사진 모음 폴더를 엽니다. 사진을 넣거나 지울 수 있습니다."); b2.clicked.connect(self.open_folder)
        b3 = QPushButton("닫기"); b3.clicked.connect(self.reject)
        for b in (b1, b2, b3):
            b.setFixedHeight(34); h.addWidget(b, 1)
        v.addLayout(h)
        self.load_photos()

    @staticmethod
    def word(text):
        pm = QPixmap(96, 96); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#9AA3B5"), 3, Qt.DashLine)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(8, 8, 80, 80, 14, 14)
        f = QFont(); f.setPixelSize(24); f.setBold(True); p.setFont(f); p.setPen(QColor("#4B5563"))
        p.drawText(pm.rect(), Qt.AlignCenter, text); p.end()
        return pm

    def folder(self):
        return os.path.join(data_dir(), "사진모음")

    def load_photos(self):
        self.photos.clear()
        files = [(self.folder(), f) for f in sorted(os.listdir(self.folder()))]
        if self.shared and os.path.isdir(self.shared):
            files += [(self.shared, f) for f in sorted(os.listdir(self.shared))]
        for folder, f in files:
            if f.lower().endswith(outline.IMAGES):
                path = os.path.join(folder, f)
                pm = QPixmap(path)
                if pm.isNull():
                    continue
                it = QListWidgetItem(QIcon(pm.scaled(240, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation)), os.path.splitext(f)[0])
                it.setData(Qt.UserRole, path); it.setToolTip(f); it.setTextAlignment(Qt.AlignHCenter); self.photos.addItem(it)

    def add_photos(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "사진 추가", "", "그림 (*.png *.jpg *.jpeg *.bmp *.gif)")
        for p in paths:
            try:
                shutil.copy2(p, os.path.join(self.folder(), os.path.basename(p)))
            except Exception:
                pass
        self.load_photos()

    def open_folder(self):
        if hasattr(os, "startfile"):
            os.startfile(self.folder())


# ───────────────────────── 일괄 설정 창 ─────────────────────────
class Settings(QDialog):
    changed = Signal()

    SIZES = [("아주 작게 (80%)", 0.8), ("작게 (90%)", 0.9), ("보통 (100%)", 1.0), ("조금 크게 (106%)", 1.06), ("크게 (112%)", 1.12), ("크게 (118%)", 1.18),
             ("더 크게 (125%)", 1.25), ("더 크게 (132%)", 1.32), ("아주 크게 (140%)", 1.4), ("아주 크게 (150%)", 1.5), ("아주 크게 (160%)", 1.6)]
    BOLDS = [("서식대로", ""), ("진하게", "on"), ("보통 굵기", "off")]
    SPACES = [("좁게 (90%)", 0.9), ("보통 (100%)", 1.0), ("발표용 (110%)", 1.1), ("넓게 (120%)", 1.2), ("아주 넓게 (135%)", 1.35), ("가장 넓게 (150%)", 1.5)]
    ANIMS = [("없음", ""), ("누를 때마다 한 줄씩 서서히", "fade"), ("누를 때마다 한 줄씩 바로", "appear")]
    ALIGNS = [("왼쪽", "l"), ("가운데", "c")]
    MARKS = [("디자인 기본", ""), ("네모", "square"), ("동그라미", "dot"), ("번호", "num"), ("줄표", "dash")]
    RATIOS = [("16:9 (넓은 화면)", "16:9"), ("4:3 (옛 화면·빔 프로젝터)", "4:3")]
    MOVES = [("없음", ""), ("알아서 (장의 성격에 맞게)", "auto"), ("서서히 나타나기", "fade"), ("옆으로 밀기", "push"), ("닦아 내기", "wipe"),
             ("가운데서 갈라지기", "split"), ("덮어 오기", "cover"), ("흩어지며 나타나기", "dissolve"), ("확대되며 나타나기", "zoom")]

    def __init__(self, parent, opt, cfg):
        super().__init__(parent)
        self.setWindowTitle("일괄 설정 - 모든 슬라이드에 한꺼번에 적용")
        self.opt, self.cfg = opt, cfg
        root = QVBoxLayout(self); root.setContentsMargins(16, 14, 16, 14); root.setSpacing(10)
        cols = QHBoxLayout(); cols.setSpacing(12); root.addLayout(cols)

        self.font = FontCombo(); self.font.setWritingSystem(QFontDatabase.Korean); self.font.setCurrentFont(QFont(opt["font"]))
        self.size = self.combo(self.SIZES, opt["scale"]); self.space = self.combo(self.SPACES, opt["spacing"])
        self.t_font = FontCombo(); self.t_font.setWritingSystem(QFontDatabase.Korean); self.t_font.setCurrentFont(QFont(opt["title_font"] or opt["font"]))
        self.s_font = FontCombo(); self.s_font.setWritingSystem(QFontDatabase.Korean); self.s_font.setCurrentFont(QFont(opt["sub_font"] or opt["font"]))
        self.t_size = self.combo(self.SIZES, opt["title_scale"]); self.t_space = self.combo(self.SPACES, opt["title_spacing"])
        self.s_size = self.combo(self.SIZES, opt["sub_scale"]); self.s_space = self.combo(self.SPACES, opt["sub_spacing"])
        self.same = QCheckBox("제목 · 소제목 글꼴을 본문과 같게"); self.same.setChecked(not (opt["title_font"] or opt["sub_font"]))
        self.t_font.setEnabled(not self.same.isChecked()); self.s_font.setEnabled(not self.same.isChecked())
        roles = QWidget(); rg = QGridLayout(roles); rg.setContentsMargins(0, 0, 0, 0); rg.setHorizontalSpacing(6); rg.setVerticalSpacing(6)
        self.t_bold = self.combo(self.BOLDS, opt.get("title_bold", "")); self.s_bold = self.combo(self.BOLDS, opt.get("sub_bold", "")); self.b_bold = self.combo(self.BOLDS, opt.get("body_bold", ""))
        for c, name in enumerate(("글꼴", "크기", "굵기", "줄 간격"), 1):
            rg.addWidget(QLabel(name, objectName="hint"), 0, c)
        for r_, (name, f_, z_, w_, p_) in enumerate((("제목", self.t_font, self.t_size, self.t_bold, self.t_space), ("소제목", self.s_font, self.s_size, self.s_bold, self.s_space),
                                                     ("본문", self.font, self.size, self.b_bold, self.space)), 1):
            rg.addWidget(QLabel(name, objectName="field"), r_, 0); rg.addWidget(f_, r_, 1); rg.addWidget(z_, r_, 2); rg.addWidget(w_, r_, 3); rg.addWidget(p_, r_, 4)
        self.b_sugsize = QPushButton("화면에 알맞은 글자 크기 제안"); self.b_sugsize.clicked.connect(self.suggest_size)
        rg.addWidget(self.same, 4, 1, 1, 2); rg.addWidget(self.b_sugsize, 4, 3, 1, 2)
        rg.setColumnStretch(1, 4); rg.setColumnStretch(2, 3); rg.setColumnStretch(3, 2); rg.setColumnStretch(4, 2)
        self.t_al = self.combo(self.ALIGNS, opt["title_align"]); self.b_al = self.combo(self.ALIGNS, opt["body_align"])
        self.mark = self.combo(self.MARKS, opt["marker"])
        self.c1 = QPushButton(); self.c2 = QPushButton()
        self.c1.clicked.connect(lambda: self.pick("primary")); self.c2.clicked.connect(lambda: self.pick("accent"))
        reset = QPushButton("디자인 원래 색으로"); reset.clicked.connect(self.reset_colors)
        self.emph = QCheckBox("숫자를 자동으로 강조하기"); self.emph.setChecked(opt["emph_num"])
        left = [("ROLES", roles), ("제목 정렬", self.t_al), ("내용 정렬", self.b_al),
                ("글머리표", self.mark), ("주색", self.c1), ("강조색", self.c2), ("", reset), ("강조", self.emph)]

        self.ratio = self.combo(self.RATIOS, opt["ratio"]); self.move_ = self.combo(self.MOVES, opt["transition"])
        self.anim = self.combo(self.ANIMS, opt.get("animate", "")); self.shadow = QCheckBox("제목 글자에 옅은 그림자 넣기"); self.shadow.setChecked(bool(opt.get("title_shadow")))
        self.logo = QPushButton(); self.logo.clicked.connect(self.pick_logo)
        self.logo_x = QPushButton("로고 빼기"); self.logo_x.clicked.connect(lambda: self.set_logo(""))
        self.footer = QLineEdit(opt["footer"]); self.footer.setPlaceholderText("예) 가톨릭대학교 부천성모병원 원무팀")
        self.toc = QCheckBox("목차 슬라이드 자동으로 넣기 (간지가 2개 이상일 때)"); self.toc.setChecked(opt["toc"])
        self.sec = QCheckBox("슬라이드 아래에 지금 장 이름 표시"); self.sec.setChecked(opt["show_sec"])
        self.no = QCheckBox("쪽 번호 표시"); self.no.setChecked(opt["show_no"])
        self.deco = QCheckBox("표지·간지에 장식 그림 넣기"); self.deco.setChecked(opt["deco_art"])
        self.auto = QCheckBox("목록에 내용에 맞는 그림 자동으로 채우기"); self.auto.setChecked(opt["auto_art"])
        self.vary = QCheckBox("목록이 이어지면 카드 모양을 섞어 단조롭지 않게"); self.vary.setChecked(opt["vary"])
        self.pdf = QCheckBox("저장할 때 PDF도 함께 만들기 (파워포인트 필요)"); self.pdf.setChecked(opt["pdf"])
        right = [("화면 비율", self.ratio), ("화면 전환", self.move_), ("목록 나타내기", self.anim), ("글자 효과", self.shadow), ("기관 로고", self.logo), ("", self.logo_x), ("바닥글", self.footer),
                 ("구성", self.toc), ("", self.sec), ("", self.no), ("그림·모양", self.deco), ("", self.auto), ("", self.vary), ("기타", self.pdf)]

        for title, rows in (("글자 · 정렬 · 색", left), ("구성 · 그림 · 기타", right)):
            box = QGroupBox(title); g = QGridLayout(box); g.setHorizontalSpacing(10); g.setVerticalSpacing(8)
            g.setColumnMinimumWidth(1, 250)
            for r, (name, w) in enumerate(rows):
                if name == "ROLES":
                    g.addWidget(w, r, 0, 1, 2); continue
                if name:
                    g.addWidget(QLabel(name, objectName="field"), r, 0)
                g.addWidget(w, r, 1)
            g.setRowStretch(len(rows), 1)
            cols.addWidget(box, 1)

        prog = QGroupBox("프로그램 · 부서 공용"); g = QGridLayout(prog); g.setHorizontalSpacing(8); g.setVerticalSpacing(8)
        self.big = QCheckBox("프로그램 화면 글자 크게 보기"); self.big.setChecked(bool(cfg.get("big")))
        self.shared = QLabel(objectName="hint"); self.shared.setWordWrap(True)
        s1 = QPushButton("공용 폴더 정하기"); s1.clicked.connect(self.pick_shared)
        s2 = QPushButton("공용 설정 가져오기"); s2.clicked.connect(self.pull_shared)
        s3 = QPushButton("지금 설정을 공용으로 올리기"); s3.clicked.connect(self.push_shared)
        g.addWidget(self.big, 0, 0, 1, 3); g.addWidget(self.shared, 1, 0, 1, 3)
        for c, b in enumerate((s1, s2, s3)):
            g.addWidget(b, 2, c)
        root.addWidget(prog)

        h = QHBoxLayout(); h.setSpacing(6)
        b1 = QPushButton("기본값으로 저장"); b1.setToolTip("다음에 새로 만들 때도 이 설정으로 시작합니다."); b1.clicked.connect(self.keep)
        b2 = QPushButton("처음 설정으로"); b2.setToolTip("모든 설정을 프로그램을 처음 켰을 때의 값으로 되돌립니다."); b2.clicked.connect(self.reset_all)
        b3 = QPushButton("닫기", objectName="primary"); b3.setToolTip("설정은 바꾸는 즉시 적용됩니다. 창만 닫습니다."); b3.clicked.connect(self.accept)
        for b in (b1, b2, b3):
            b.setFixedHeight(38); h.addWidget(b, 1)
        root.addLayout(h)

        tips = {self.font: "본문 글꼴입니다. 이 PC에 설치된 한글 글꼴이 나옵니다.\n다른 PC에서 열 때는 그 PC에도 같은 글꼴이 있어야 합니다.",
                self.size: "본문 글자 크기를 한꺼번에 키우거나 줄입니다.",
                self.space: "본문의 줄과 줄 사이 간격입니다. 기본은 발표용(110%)으로, 멀리서도 줄이 붙어 보이지 않는 간격입니다.",
                self.t_font: "슬라이드 제목(표지·간지 제목 포함)의 글꼴입니다.", self.t_size: "제목 글자 크기입니다. 길면 한 줄에 들어가도록 자동으로 줄어듭니다.",
                self.t_space: "제목이 두 줄 이상일 때의 줄 간격입니다.",
                self.s_font: "소제목(카드 제목, 절차 이름, 일정의 시기 등)의 글꼴입니다.", self.s_size: "소제목 글자 크기입니다.",
                self.s_space: "소제목의 줄 간격입니다.",
                self.same: "켜 두면 제목과 소제목도 본문 글꼴을 따릅니다. 끄면 따로 고를 수 있습니다.",
                self.t_bold: "모든 슬라이드의 제목 굵기를 한꺼번에 정합니다. '서식대로'는 서식에 정해진 굵기입니다.",
                self.s_bold: "모든 소제목(카드 제목, 절차 이름 등)의 굵기를 한꺼번에 정합니다.",
                self.b_bold: "모든 본문 글의 굵기를 한꺼번에 정합니다. '진하게'로 하면 멀리서 더 잘 보이지만 강조한 낱말이 덜 눈에 띕니다.",
                self.b_sugsize: "지금 슬라이드의 글이 화면에서 차지하는 비중을 재어, 쪽이 늘지 않으면서 화면을 알맞게 채우는 본문 글자 크기를 제안합니다.\n글자가 화면을 덮는 넓이가 평균 10~15%일 때 읽기 좋습니다.",
                self.t_al: "슬라이드 제목을 왼쪽 또는 가운데에 맞춥니다.",
                self.b_al: "내용 글을 왼쪽 또는 가운데에 맞춥니다. 가운데로 하면 글머리표가 빠집니다.",
                self.mark: "목록 앞에 붙는 표시를 고릅니다. '디자인 기본'은 디자인마다 정해진 모양입니다.",
                self.c1: "제목·띠·표 머리줄에 쓰이는 주색을 바꿉니다. 병원 상징색을 넣어 보세요.",
                self.c2: "글머리표·숫자·차트에 쓰이는 강조색을 바꿉니다.",
                reset: "주색과 강조색을 디자인에 원래 정해진 색으로 되돌립니다.",
                self.emph: "목록 안의 숫자(30%, 120건 등)를 굵은 강조색으로 보여 줍니다.\n낱말을 직접 강조하려면 **낱말** 처럼 별표 두 개로 감싸세요.",
                self.ratio: "슬라이드의 가로세로 비율입니다. 옛 빔 프로젝터나 4:3 화면에는 4:3을 고르세요.",
                self.move_: "슬라이드가 넘어갈 때의 화면 효과입니다. '알아서'는 표지 · 맺음은 천천히 서서히, 간지는 옆으로 밀기, 내용은 빠르게 서서히 넘깁니다.\n저장한 PPT의 슬라이드 쇼에서 보입니다. (미리보기에는 나오지 않습니다)",
                self.anim: "목록 장에서 누를 때마다 큰 항목이 하나씩 나타나게 합니다. 아래 단계 항목은 큰 항목과 함께 나타납니다.\n저장한 PPT의 슬라이드 쇼에서 보입니다. 표 · 차트 · 카드 모양에는 넣지 않습니다.",
                self.shadow: "모든 슬라이드의 제목 글자에 옅은 그림자를 넣어 또렷하게 합니다.\n글 안에서는 **굵게**, __밑줄__, ==형광펜== 처럼 감싸면 그 낱말에 효과가 들어갑니다.",
                self.logo: "기관 로고 그림을 고르면 표지와 모든 내용 슬라이드에 자동으로 들어갑니다.",
                self.logo_x: "넣어 둔 로고를 뺍니다.",
                self.footer: "모든 내용 슬라이드 아래에 작게 들어가는 글입니다. 비우면 나오지 않습니다.",
                self.toc: "간지(장 구분)가 2개 이상이면 표지 다음에 목차 슬라이드를 자동으로 만듭니다.",
                self.sec: "내용 슬라이드 아래에 지금 어느 장인지 작게 보여 줍니다.",
                self.no: "슬라이드 쪽 번호를 보이거나 숨깁니다.",
                self.deco: "표지와 간지에 제목과 어울리는 그림을 넣습니다. 직접 그린 그림이라 저작권 걱정이 없습니다.",
                self.auto: "제목에 '일정', '예산', '교육' 같은 낱말이 있으면 어울리는 그림을 목록 옆에 넣습니다.\n슬라이드마다 [그림 모음]에서 바꾸거나 뺄 수 있습니다.",
                self.vary: "목록 슬라이드가 연달아 나오면 짧은 목록을 카드 모양으로 바꿔 줍니다.\n슬라이드마다 '모양' 칸에서 직접 정할 수도 있습니다.",
                self.pdf: "PPT를 저장할 때 같은 이름의 PDF도 함께 만듭니다. 이 PC에 파워포인트가 설치되어 있어야 합니다.",
                self.big: "이 프로그램 화면의 글자를 크게 보여 줍니다. (만드는 PPT에는 영향이 없습니다)",
                s1: "부서가 함께 쓰는 폴더(공유폴더)를 정합니다.\n그 안의 '사진모음', '틀', '양식' 폴더와 '문구.txt', '공용설정.json'을 함께 씁니다.",
                s2: "공용 폴더에 올려 둔 설정(글꼴·색·로고 등)을 가져와 적용합니다.",
                s3: "지금 설정을 공용 폴더에 올려 부서 사람들이 같은 모양으로 만들 수 있게 합니다."}
        for w, tip in tips.items():
            w.setToolTip(tip)
        self.paint_colors(); self.paint_misc()
        for w in (self.font, self.t_font, self.s_font):
            w.currentFontChanged.connect(self.apply)
        for w in (self.size, self.space, self.t_al, self.b_al, self.mark, self.ratio, self.move_, self.t_size, self.t_space, self.s_size, self.s_space, self.t_bold, self.s_bold, self.b_bold, self.anim):
            w.currentIndexChanged.connect(self.apply)
        self.same.toggled.connect(self.same_toggled)
        self.footer.textEdited.connect(self.apply)
        for w in (self.no, self.pdf, self.deco, self.auto, self.emph, self.toc, self.sec, self.vary, self.shadow):
            w.toggled.connect(self.apply)
        self.big.toggled.connect(self.set_big)

    @staticmethod
    def combo(pairs, value):
        c = Combo()
        for name, v in pairs:
            c.addItem(name, v)
        if isinstance(value, float) and value not in [v for _, v in pairs]:       # [거리에 맞춘 글자 크기]로 정한 값
            c.addItem(f"거리에 맞춤 (×{value:.2f})", value); c.setCurrentIndex(c.count() - 1); return c
        c.setCurrentIndex(max(0, [v for _, v in pairs].index(value) if value in [v for _, v in pairs] else 0))
        return c

    def suggest_size(self):
        main = self.parent()
        got = main.suggest_size() if hasattr(main, "suggest_size") else None
        if got is None:
            return
        c = self.size; c.blockSignals(True)
        i = next((k for k in range(c.count()) if abs(c.itemData(k) - got) < 0.001), -1)
        if i < 0:
            c.addItem(f"제안 크기 (×{got:.2f})", got); i = c.count() - 1
        c.setCurrentIndex(i); c.blockSignals(False)

    def paint_colors(self):
        for b, key in ((self.c1, "primary"), (self.c2, "accent")):
            v = self.opt[key]
            b.setText(f"#{v}  (바꾸기)" if v else "디자인 기본  (바꾸기)")
            b.setStyleSheet(f"background: #{v}; color: #{engine.contrast(v)};" if v else "")

    def paint_misc(self):
        lg = self.opt["logo"]
        self.logo.setText(os.path.basename(lg) + "  (바꾸기)" if lg else "로고 그림 고르기")
        self.logo_x.setEnabled(bool(lg))
        sh = self.cfg.get("shared", "")
        self.shared.setText(f"공용 폴더: {sh}" if sh else "공용 폴더: 정하지 않음  (부서가 함께 쓰는 사진·틀·양식·문구·설정을 두는 곳)")

    def pick(self, key):
        c = QColorDialog.getColor(QColor("#" + (self.opt[key] or "1E2761")), self, "색 고르기")
        if c.isValid():
            self.opt[key] = c.name()[1:].upper(); self.paint_colors(); self.changed.emit()

    def reset_colors(self):
        self.opt["primary"] = self.opt["accent"] = ""; self.paint_colors(); self.changed.emit()

    def pick_logo(self):
        start = os.path.join(self.cfg.get("shared", ""), "양식") if self.cfg.get("shared") else ""
        path, _ = QFileDialog.getOpenFileName(self, "로고 그림 고르기", start, "그림 (*.png *.jpg *.jpeg *.bmp *.gif)")
        if path:
            self.set_logo(path)

    def set_logo(self, path):
        self.opt["logo"] = path; self.paint_misc(); self.changed.emit()

    def set_big(self, on):
        self.cfg["big"] = bool(on); save_json("config.json", self.cfg)
        QApplication.instance().setStyleSheet(big_style(on))

    def pick_shared(self):
        d = QFileDialog.getExistingDirectory(self, "공용 폴더 정하기", self.cfg.get("shared", ""))
        if d:
            self.cfg["shared"] = d; save_json("config.json", self.cfg)
            for sub in ("사진모음", "틀", "양식"):
                try:
                    os.makedirs(os.path.join(d, sub), exist_ok=True)
                except OSError:
                    pass
            self.paint_misc()

    def pull_shared(self):
        sh = self.cfg.get("shared", "")
        try:
            data = json.load(open(os.path.join(sh, "공용설정.json"), encoding="utf-8"))
        except Exception:
            QMessageBox.information(self, APP, "공용 폴더에 올려 둔 설정이 없습니다.\n먼저 공용 폴더를 정하고, 한 사람이 [지금 설정을 공용으로 올리기]를 눌러 주세요.")
            return
        self.opt.clear(); self.opt.update(engine.DEFAULT_OPT); self.opt.update({k: v for k, v in data.items() if k in engine.DEFAULT_OPT})
        self.changed.emit(); self.done(2)

    def push_shared(self):
        sh = self.cfg.get("shared", "")
        if not sh:
            QMessageBox.information(self, APP, "먼저 [공용 폴더 정하기]로 폴더를 정해 주세요.")
            return
        try:
            json.dump(self.opt, open(os.path.join(sh, "공용설정.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            QMessageBox.information(self, APP, "지금 설정을 공용 폴더에 올렸습니다.\n로고는 공용 폴더 안에 있는 그림을 골라야 다른 PC에서도 보입니다.")
        except Exception as e:
            QMessageBox.warning(self, APP, f"공용 폴더에 올리지 못했습니다.\n\n{e}")

    def same_toggled(self, on):
        self.t_font.setEnabled(not on); self.s_font.setEnabled(not on); self.apply()

    def apply(self, *_):
        same = self.same.isChecked()
        self.opt.update(title_font="" if same else self.t_font.currentFont().family(), sub_font="" if same else self.s_font.currentFont().family(),
                        title_scale=self.t_size.currentData(), sub_scale=self.s_size.currentData(),
                        title_spacing=self.t_space.currentData(), sub_spacing=self.s_space.currentData(),
                        title_bold=self.t_bold.currentData(), sub_bold=self.s_bold.currentData(), body_bold=self.b_bold.currentData())
        self.opt.update(font=self.font.currentFont().family(), scale=self.size.currentData(), spacing=self.space.currentData(),
                        title_align=self.t_al.currentData(), body_align=self.b_al.currentData(), marker=self.mark.currentData(),
                        footer=self.footer.text().strip(), show_no=self.no.isChecked(), pdf=self.pdf.isChecked(),
                        deco_art=self.deco.isChecked(), auto_art=self.auto.isChecked(), emph_num=self.emph.isChecked(),
                        toc=self.toc.isChecked(), show_sec=self.sec.isChecked(), vary=self.vary.isChecked(),
                        ratio=self.ratio.currentData(), transition=self.move_.currentData(), animate=self.anim.currentData(), title_shadow=self.shadow.isChecked())
        self.changed.emit()

    def keep(self):
        save_json("기본설정.json", self.opt)
        QMessageBox.information(self, APP, "지금 설정을 기본값으로 저장했습니다.")

    def reset_all(self):
        self.opt.clear(); self.opt.update(engine.DEFAULT_OPT)
        self.changed.emit(); self.done(2)


# ───────────────────────── 맞춤법 점검 창 ─────────────────────────
class SpellDialog(QDialog):
    def __init__(self, parent, slides):
        super().__init__(parent)
        self.setWindowTitle("맞춤법 점검 - 자주 틀리는 표기"); self.resize(760, 520)
        self.chosen = {}
        v = QVBoxLayout(self); v.setContentsMargins(14, 14, 14, 14); v.setSpacing(8)
        self.tree = QTreeWidget(); self.tree.setRootIsDecorated(False); self.tree.setColumnCount(5)
        self.tree.setHeaderLabels(["고침", "장", "지금 표기", "고칠 표기", "설명"])
        hd = self.tree.header()
        for c, w in ((0, 50), (1, 44), (2, 150), (3, 150)):
            hd.setSectionResizeMode(c, QHeaderView.Fixed); self.tree.setColumnWidth(c, w)
        hd.setStretchLastSection(True)
        self.rows = []
        for i, sl in enumerate(slides):
            for bad, good, why, sure in spell.find(sl.get("title", "") + "\n" + sl.get("body", "")):
                it = QTreeWidgetItem(["", f"{i + 1:02d}", bad, good, why + ("" if sure else "  (문맥 확인)")])
                it.setCheckState(0, Qt.Checked if sure else Qt.Unchecked)
                it.setToolTip(4, why); self.tree.addTopLevelItem(it); self.rows.append((it, i, bad, good))
        v.addWidget(self.tree, 1)
        n = len(self.rows)
        msg = (f"고칠 만한 곳 {n}곳을 찾았습니다. 표시한 것만 고칩니다. '문맥 확인'은 맞는 표기일 수도 있어 표시를 꺼 두었습니다."
               if n else "자주 틀리는 표기를 찾지 못했습니다.")
        note = QLabel(msg + "\n이 점검은 자주 틀리는 표기만 찾습니다. 모든 맞춤법과 띄어쓰기를 잡아내지는 못합니다.", objectName="hint")
        note.setWordWrap(True); v.addWidget(note)
        h = QHBoxLayout(); h.setSpacing(6)
        ok = QPushButton("표시한 것 고치기", objectName="primary"); ok.setEnabled(bool(n)); ok.clicked.connect(self.done_ok)
        ok.setToolTip("표시가 켜진 줄만 고칩니다. [되돌리기]로 되돌릴 수 있습니다.")
        no = QPushButton("닫기"); no.clicked.connect(self.reject)
        for b in (ok, no):
            b.setFixedHeight(38); h.addWidget(b, 1)
        v.addLayout(h)

    def done_ok(self):
        for it, i, bad, good in self.rows:
            if it.checkState(0) == Qt.Checked:
                self.chosen.setdefault(i, set()).add((bad, good))
        self.accept()


# ───────────────────────── 기존 PPT 손질 창 ─────────────────────────
class RetouchDialog(QDialog):
    SIZES = {"title": [0, 28, 32, 36, 40, 44], "sub": [0, 18, 20, 22, 24, 28], "body": [0, 14, 16, 18, 20, 22, 24]}
    SPACES = [("그대로", 0), ("좁게 (1.0)", 1.0), ("보통 (1.2)", 1.2), ("넓게 (1.5)", 1.5)]
    ALIGNS = [("그대로", ""), ("왼쪽", "l"), ("가운데", "c")]

    def __init__(self, parent, cfg, logo=""):
        super().__init__(parent)
        self.setWindowTitle("기존 PPT 손질 - 원래 모양은 그대로, 글자만 한꺼번에 맞춤"); self.resize(820, 700)
        self.cfg, self.path = cfg, ""
        v = QVBoxLayout(self); v.setContentsMargins(14, 14, 14, 14); v.setSpacing(8)
        h = QHBoxLayout(); h.setSpacing(6)
        self.b_file = QPushButton("손질할 PPT 고르기"); self.b_file.clicked.connect(self.pick)
        self.b_file.setToolTip("손질할 PPT 파일(.pptx)을 고릅니다. 원본은 바뀌지 않습니다.")
        self.name = QLabel("고른 파일 없음", objectName="hint")
        h.addWidget(self.b_file); h.addWidget(self.name, 1); v.addLayout(h)

        box = QGroupBox("글자  (제목 / 소제목 / 본문별로)"); g = QGridLayout(box); g.setHorizontalSpacing(8); g.setVerticalSpacing(6)
        for c, name in enumerate(("글꼴", "크기", "줄 간격", "정렬"), 1):
            g.addWidget(QLabel(name, objectName="hint"), 0, c)
        fams = ["그대로"] + QFontDatabase.families(QFontDatabase.Korean)
        self.w = {}
        for r, (key, name) in enumerate((("title", "제목"), ("sub", "소제목"), ("body", "본문")), 1):
            f = Combo(); f.addItems(fams)
            z = Combo()
            for pt in self.SIZES[key]:
                z.addItem(f"{pt}pt" if pt else "그대로", pt)
            sp = Combo()
            for nm, val in self.SPACES:
                sp.addItem(nm, val)
            g.addWidget(QLabel(name, objectName="field"), r, 0); g.addWidget(f, r, 1); g.addWidget(z, r, 2); g.addWidget(sp, r, 3)
            al = None
            if key != "sub":
                al = Combo()
                for nm, val in self.ALIGNS:
                    al.addItem(nm, val)
                g.addWidget(al, r, 4)
            self.w[key] = (f, z, sp, al)
            f.setToolTip(f"{name} 글꼴을 하나로 맞춥니다. '그대로'면 바꾸지 않습니다.")
            z.setToolTip(f"{name} 글자 크기를 맞춥니다." + (" 본문은 단계가 깊을수록 2pt씩 작아집니다." if key == "body" else ""))
            sp.setToolTip(f"{name}의 줄 간격을 맞춥니다.")
        g.setColumnStretch(1, 3)
        tip = QLabel("제목: 제목 칸(없으면 맨 위의 짧은 글)  ·  소제목: 부제 칸과 굵게 쓴 짧은 줄  ·  본문: 그 밖의 글과 표 안의 글", objectName="hint")
        g.addWidget(tip, 4, 0, 1, 5)
        v.addWidget(box)

        box2 = QGroupBox("내용 · 덧붙이기"); g2 = QGridLayout(box2); g2.setHorizontalSpacing(8); g2.setVerticalSpacing(6)
        self.spell = QCheckBox("자주 틀리는 표기 고치기 (됬→됐, 몇일→며칠, 성공율→성공률 등 확실한 것만)")
        self.dates = QCheckBox("날짜 형식 맞추기 (2026-12-22, 2026.12.22 → 2026. 12. 22.)")
        self.page = QCheckBox("쪽 번호 넣기 (이미 있는 장은 건너뜀)")
        self.use_logo = QCheckBox("일괄 설정의 기관 로고 넣기" + ("" if logo else "  (일괄 설정에서 로고를 먼저 골라야 합니다)"))
        self.use_logo.setEnabled(bool(logo)); self.logo = logo
        self.footer = QLineEdit(); self.footer.setPlaceholderText("바닥글 (비우면 넣지 않음)")
        self.find = QLineEdit(); self.find.setPlaceholderText("찾을 말"); self.to = QLineEdit(); self.to.setPlaceholderText("바꿀 말")
        for r, w_ in enumerate((self.spell, self.dates, self.page, self.use_logo)):
            g2.addWidget(w_, r, 0, 1, 3)
        g2.addWidget(QLabel("바닥글", objectName="field"), 4, 0); g2.addWidget(self.footer, 4, 1, 1, 2)
        g2.addWidget(QLabel("낱말 바꾸기", objectName="field"), 5, 0); g2.addWidget(self.find, 5, 1); g2.addWidget(self.to, 5, 2)
        v.addWidget(box2)

        self.out = QPlainTextEdit(); self.out.setReadOnly(True)
        self.out.setPlaceholderText("PPT를 고르면 점검 결과가 여기에 나옵니다.\n(글꼴이 섞인 장, 작은 글자, 제목 없는 장, 넘칠 수 있는 글, 자주 틀리는 표기)")
        v.addWidget(self.out, 1)
        h = QHBoxLayout(); h.setSpacing(6)
        self.go = QPushButton("손질해서 새 파일로 저장", objectName="primary"); self.go.setEnabled(False); self.go.clicked.connect(self.run)
        self.go.setToolTip("위에서 정한 대로 손질해 새 파일로 저장합니다. 원본 파일은 그대로 남습니다.")
        cl = QPushButton("닫기"); cl.clicked.connect(self.reject)
        for b in (self.go, cl):
            b.setFixedHeight(38); h.addWidget(b, 1)
        v.addLayout(h)

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "손질할 PPT 고르기", self.cfg.get("dir", ""), "파워포인트 (*.pptx)")
        if path:
            self.load(path)

    def load(self, path):
        try:
            a = retouch.analyze(path)
        except Exception as e:
            QMessageBox.warning(self, APP, f"PPT를 읽지 못했습니다.\n\n{e}"); return
        self.path = path; self.name.setText(path); self.go.setEnabled(True)
        lines = [f"슬라이드 {a['slides']}장", "쓰인 글꼴: " + (", ".join(f for f, _ in a["fonts"][:8]) or "(틀에 정해진 글꼴만 씀)"), ""]
        lines += ["[확인할 곳]"] + ([f"  {n:02d}장  {m}" for n, m in a["issues"]] or ["  없음"]) + [""]
        lines += ["[자주 틀리는 표기]"] + ([f"  {n:02d}장  {b} → {g}" + ("" if s else "  (문맥 확인)") for n, b, g, _, s in a["spelling"]] or ["  없음"])
        self.out.setPlainText("\n".join(lines))

    def options(self):
        o = dict(font={}, size={}, spacing={}, align={})
        for key, (f, z, sp, al) in self.w.items():
            o["font"][key] = "" if f.currentIndex() == 0 else f.currentText()
            o["size"][key] = z.currentData(); o["spacing"][key] = sp.currentData()
            if al is not None:
                o["align"][key] = al.currentData()
        o.update(spell=self.spell.isChecked(), dates=self.dates.isChecked(), page_no=self.page.isChecked(), footer=self.footer.text().strip(),
                 logo=self.logo if self.use_logo.isChecked() else "", replace=[(self.find.text(), self.to.text())] if self.find.text() else [])
        return o

    def run(self):
        base, ext = os.path.splitext(self.path)
        out, _ = QFileDialog.getSaveFileName(self, "손질한 PPT 저장", base + " 손질" + ext, "파워포인트 (*.pptx)")
        if not out:
            return
        if not out.lower().endswith(".pptx"):
            out += ".pptx"
        try:
            r = retouch.retouch(self.path, out, self.options())
        except PermissionError:
            QMessageBox.warning(self, APP, "저장하지 못했습니다.\n같은 이름의 파일이 파워포인트에 열려 있으면 닫고 다시 해 주세요."); return
        except Exception as e:
            QMessageBox.warning(self, APP, f"손질하지 못했습니다.\n\n{e}"); return
        done = "\n".join(f"  {k}: {n}곳" for k, n in r["changed"].items()) or "  바꾼 것이 없습니다. (모두 '그대로'로 두셨습니다)"
        self.out.setPlainText(f"저장했습니다: {out}\n\n[손질한 내용]\n{done}\n\n원본 파일은 그대로 있습니다.")
        if QMessageBox.question(self, APP, "손질한 PPT를 저장했습니다.\n지금 열어 볼까요?") == QMessageBox.Yes and hasattr(os, "startfile"):
            os.startfile(out)


# ───────────────────────── 본 창 ─────────────────────────
HEX = re.compile(r"^[0-9A-Fa-f]{6}$")


def see_color(c, mode):
    """흑백 인쇄나 적록 색 구분이 어려운 눈에 보이는 색으로 바꾼다."""
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    if mode == "gray":
        y = round(0.299 * r + 0.587 * g + 0.114 * b); r, g, b = y, y, y
    else:                                    # 적록 색각(녹색약) 어림
        r, g, b = 0.625 * r + 0.375 * g, 0.7 * r + 0.3 * g, 0.3 * g + 0.7 * b
    return "%02X%02X%02X" % tuple(max(0, min(255, round(v))) for v in (r, g, b))


def tint_page(page, mode):
    """쪽의 모든 색을 바꾼 사본 (그림 파일은 그대로)"""
    def walk(v):
        if isinstance(v, str):
            return see_color(v, mode) if HEX.match(v) else v
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, tuple):
            return tuple(walk(x) for x in v)
        if isinstance(v, dict):
            return {k: (x if k in ("lines", "rows", "cats", "path", "font") else walk(x)) for k, x in v.items()}
        return v
    out = engine.Page(see_color(page.bg, mode)); out.notes = page.notes; out.ops = [walk(o) for o in page.ops]
    return out


def close_colors(page, mode):
    """차트에서 서로 구분하기 어려워진 색이 있는가"""
    for o in page.ops:
        if o["op"] == "chart":
            cols = [see_color(c, mode) for c in (o.get("colors") or [])][:max(1, len(o.get("series", [])) if o.get("ctype") not in ("원", "도넛") else len(o.get("cats", [])))]
            rgb = [(int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)) for c in cols]
            for i in range(len(rgb)):
                for j in range(i + 1, len(rgb)):
                    if sum(abs(a - b) for a, b in zip(rgb[i], rgb[j])) < 90:
                        return True
    return False


def page_title(pg):
    return next((o["lines"][0] for o in pg.ops if o["op"] == "text" and o.get("role") == "title" and o["lines"]), "")


class PresentDialog(QDialog):
    """시간 따라잡기 발표 화면: 목표 시간에 견줘 늦는지 알려 주고, 늦으면 건너뛸 장을 권한다. 질문·결정 사항도 적는다."""
    def __init__(self, main, minutes):
        super().__init__(main)
        self.setWindowTitle("발표 화면 - 시간 따라잡기"); self.resize(1180, 700)
        self.main, self.pages, self.i = main, main.pages, 0
        base = est_list(self.pages, main.slides); k = minutes * 60 / max(1, sum(base))
        self.plan = [b * k for b in base]; self.target = minutes * 60
        self.start = self.t0 = time.time(); self.spent = [0.0] * len(self.pages); self.skipped = set(); self.notes = []
        h = QHBoxLayout(self); h.setContentsMargins(12, 12, 12, 12); h.setSpacing(12)
        left = QVBoxLayout(); h.addLayout(left, 7)
        self.view = Preview(); self.view.setCursor(Qt.ArrowCursor); left.addWidget(self.view, 1)
        self.memo = QLabel("", objectName="hint"); self.memo.setWordWrap(True); self.memo.setMaximumHeight(84); self.memo.setAlignment(Qt.AlignTop | Qt.AlignLeft); left.addWidget(self.memo)
        right = QVBoxLayout(); right.setSpacing(8); h.addLayout(right, 3)
        self.clock = QLabel("", alignment=Qt.AlignCenter); self.clock.setStyleSheet("font-size: 30px; font-weight: bold;"); right.addWidget(self.clock)
        self.state = QLabel("", alignment=Qt.AlignCenter); self.state.setWordWrap(True); self.state.setMinimumHeight(70); right.addWidget(self.state)
        right.addWidget(QLabel("다음 쪽", objectName="field"))
        self.next_view = Preview(); self.next_view.setMinimumSize(200, 112); self.next_view.setCursor(Qt.ArrowCursor); right.addWidget(self.next_view, 1)
        right.addWidget(QLabel("질문 · 결정 사항 적기", objectName="field"))
        row = QHBoxLayout(); row.setSpacing(6)
        self.kind = Combo(); self.kind.addItems(["질문", "결정", "할 일"]); self.kind.setToolTip("적을 내용의 구분입니다.")
        self.line = QLineEdit(); self.line.setPlaceholderText("적고 Enter"); self.line.setToolTip("발표 중에 나온 질문이나 결정 사항을 적습니다. 지금 보고 있는 장과 함께 기록됩니다.")
        self.line.returnPressed.connect(self.add_note); row.addWidget(self.kind, 1); row.addWidget(self.line, 3); right.addLayout(row)
        self.log = QLabel("", objectName="hint"); self.log.setWordWrap(True); self.log.setAlignment(Qt.AlignTop | Qt.AlignLeft); self.log.setMinimumHeight(60); right.addWidget(self.log)
        for name, fn, tip, obj in (("다음 쪽  (→)", self.next, "다음 쪽으로 넘어갑니다. 건너뛰라고 권한 쪽은 알아서 건너뜁니다.", "primary"),
                                   ("앞 쪽  (←)", self.back, "앞 쪽으로 돌아갑니다.", ""),
                                   ("발표 끝내기", self.accept, "발표를 마칩니다. 적어 둔 질문·결정 사항으로 후속 조치 문서를 만들 수 있습니다.", "")):
            b = QPushButton(name, objectName=obj); b.setToolTip(tip); b.clicked.connect(fn); b.setFocusPolicy(Qt.NoFocus); right.addWidget(b)
        self.tick = QTimer(self); self.tick.timeout.connect(self.paint); self.tick.start(500)
        self.show_page()

    def late(self):
        """이대로 가면 목표보다 얼마나 늦게 끝나는가(초)"""
        now = time.time(); cur = now - self.t0 + self.spent[self.i]
        rest = sum(p for j, p in enumerate(self.plan) if j > self.i and j not in self.skipped)
        return (now - self.start) + max(0.0, self.plan[self.i] - cur) + rest - self.target

    def advise(self):
        """늦은 만큼 건너뛸 쪽을 고른다: 부록·이어지는 쪽·답변 준비 장부터, 그다음 오래 걸리는 목록 쪽"""
        late = self.late(); picked = set()
        if late <= 20:
            return picked
        def rank(j):
            idx, pg = self.pages[j]; sl = self.main.slides[idx] if 0 <= idx < len(self.main.slides) else {}
            t = page_title(pg)
            if sl.get("kind") in ("표지", "간지", "맺음") or sl.get("_sum") or sl.get("_prev") or flow.role(sl) in ("결론", "대책"):
                return None
            if t.startswith("부록") or "(계속)" in t or sl.get("_qa") or sl.get("_gl"):
                return 0
            return 1 if sl.get("kind") in ("그림", "2단 카드") or flow.role(sl) in ("배경", "") else 2
        cand = sorted((j for j in range(self.i + 1, len(self.pages)) if rank(j) is not None), key=lambda j: (rank(j), -self.plan[j]))
        for j in cand:
            if late <= 0:
                break
            picked.add(j); late -= self.plan[j]
        return picked

    def show_page(self):
        pg = self.pages[self.i][1]
        self.view.show_page(pg); self.memo.setText(("메모: " + pg.notes.replace("\n", "  ")) if pg.notes else "")
        nxt = next((j for j in range(self.i + 1, len(self.pages)) if j not in self.skipped), None)
        self.next_view.show_page(self.pages[nxt][1] if nxt is not None else None, "마지막 쪽입니다.")
        self.paint()

    def paint(self):
        el = time.time() - self.start; was = self.skipped; self.skipped = self.advise(); late = self.late()
        if was != self.skipped:
            nxt = next((j for j in range(self.i + 1, len(self.pages)) if j not in self.skipped), None)
            self.next_view.show_page(self.pages[nxt][1] if nxt is not None else None, "마지막 쪽입니다.")
        self.clock.setText(f"{clock(el)}  /  {clock(self.target)}")
        txt = f"{self.i + 1} / {len(self.pages)} 쪽"
        if self.skipped:
            txt += f"<br><span style='color:#B91C1C; font-weight:bold'>늦고 있습니다. 건너뛰어도 되는 쪽: {', '.join(str(j + 1) for j in sorted(self.skipped))}</span><br>[다음 쪽]을 누르면 알아서 건너뜁니다."
        elif late > 20:
            txt += f"<br><span style='color:#B91C1C; font-weight:bold'>이대로면 {clock(late)} 늦게 끝납니다. 말을 줄여 주세요.</span>"
        elif late < -30:
            txt += f"<br><span style='color:#047857; font-weight:bold'>{clock(-late)} 여유가 있습니다.</span>"
        else:
            txt += "<br><span style='color:#047857; font-weight:bold'>시간에 맞게 가고 있습니다.</span>"
        self.state.setText(txt)

    def stamp(self):
        self.spent[self.i] += time.time() - self.t0; self.t0 = time.time()

    def next(self):
        self.stamp()
        nxt = next((j for j in range(self.i + 1, len(self.pages)) if j not in self.skipped), None)
        if nxt is None:
            self.accept()
        else:
            self.i = nxt; self.show_page()

    def back(self):
        self.stamp(); self.i = max(0, self.i - 1); self.show_page()

    def add_note(self):
        t = self.line.text().strip()
        if t:
            idx = self.pages[self.i][0]
            self.notes.append(dict(slide=idx + 1, title=page_title(self.pages[self.i][1]), kind=self.kind.currentText(), text=t, who="", due=""))
            self.line.clear(); self.log.setText("<br>".join(html.escape(f"{n['slide']}장 [{n['kind']}] {n['text']}") for n in self.notes[-4:]))
        self.setFocus()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Right, Qt.Key_Down, Qt.Key_PageDown, Qt.Key_Space):
            self.next()
        elif e.key() in (Qt.Key_Left, Qt.Key_Up, Qt.Key_PageUp):
            self.back()
        elif e.key() != Qt.Key_Escape:
            super().keyPressEvent(e)


def followup_docx(path, title, notes):
    """발표 뒤 후속 조치 문서 (워드)"""
    import docx
    d = docx.Document()
    d.add_heading(f"{title} - 후속 조치", 1)
    d.add_paragraph(time.strftime("%Y. %m. %d.") + "  발표에서 나온 질문 · 결정 사항 · 할 일")
    for kind in ("결정", "할 일", "질문"):
        rows = [n for n in notes if n["kind"] == kind]
        if not rows:
            continue
        d.add_heading({"결정": "결정 사항", "할 일": "할 일", "질문": "질문과 답변"}[kind], 2)
        heads = ["장", "내용", "답변"] if kind == "질문" else ["장", "내용", "담당", "기한"]
        t = d.add_table(rows=1, cols=len(heads)); t.style = "Table Grid"
        for c, hname in enumerate(heads):
            t.rows[0].cells[c].text = hname
        for n in rows:
            cells = t.add_row().cells
            cells[0].text = f"{n['slide']}장 {n.get('title', '')}".strip(); cells[1].text = n["text"]
            if kind == "질문":
                cells[2].text = n.get("who", "")
            else:
                cells[2].text = n.get("who", ""); cells[3].text = n.get("due", "")
    d.save(path)


class FollowDialog(QDialog):
    """후속 조치 문서: 적어 둔 질문·결정·할 일을 다듬어 워드 문서로 만든다."""
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.setWindowTitle("후속 조치 문서 만들기"); self.resize(900, 480)
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(8)
        v.addWidget(QLabel("발표에서 나온 질문 · 결정 사항 · 할 일입니다. 담당과 기한(질문은 답변)을 채우고, 줄을 더하거나 지울 수 있습니다.", objectName="hint"))
        self.grid = QTableWidget(0, 5); self.grid.setHorizontalHeaderLabels(["장", "구분", "내용", "담당 (질문은 답변)", "기한"])
        hd = self.grid.horizontalHeader(); hd.setSectionResizeMode(2, QHeaderView.Stretch)
        for c, w in ((0, 50), (1, 80), (3, 200), (4, 110)):
            self.grid.setColumnWidth(c, w)
        self.grid.setToolTip("칸을 눌러 고칩니다. 구분에는 질문 · 결정 · 할 일 가운데 하나를 씁니다. 기한은 숫자 8자리(20270115)만 넣어도 날짜로 바뀝니다.")
        self.grid.itemChanged.connect(self.fix_date); v.addWidget(self.grid, 1)
        for n in main.followups:
            self.add_row(n)
        h = QHBoxLayout(); h.setSpacing(6)
        for name, fn, tip, obj in (("줄 추가", lambda: self.add_row(dict(slide=max(main.cur() + 1, 1), kind="할 일", text="", who="", due="")), "빈 줄을 더합니다.", ""),
                                   ("줄 삭제", lambda: self.grid.removeRow(self.grid.currentRow()), "고른 줄을 지웁니다.", ""),
                                   ("워드 문서로 저장", self.save, "결정 사항 · 할 일 · 질문과 답변으로 나눈 워드 문서를 만듭니다.", "primary"),
                                   ("닫기", self.accept, "적은 내용을 간직한 채 닫습니다.", "")):
            b = QPushButton(name, objectName=obj); b.setToolTip(tip); b.clicked.connect(fn); h.addWidget(b, 1)
        v.addLayout(h)

    def add_row(self, n):
        r = self.grid.rowCount(); self.grid.blockSignals(True); self.grid.insertRow(r)
        for c, val in enumerate((str(n.get("slide", "")), n.get("kind", "할 일"), n.get("text", ""), n.get("who", ""), n.get("due", ""))):
            self.grid.setItem(r, c, QTableWidgetItem(val))
        self.grid.blockSignals(False)

    def fix_date(self, it):
        if it.column() == 4:
            new = engine.fmt_date(it.text())
            if new != it.text():
                it.setText(new)

    def rows(self):
        out = []
        for r in range(self.grid.rowCount()):
            g = [self.grid.item(r, c).text().strip() if self.grid.item(r, c) else "" for c in range(5)]
            if g[2]:
                idx = int(g[0]) if g[0].isdigit() else 0
                title = self.main.slides[idx - 1]["title"] if 0 < idx <= len(self.main.slides) else ""
                out.append(dict(slide=idx or "", title=title, kind=g[1] if g[1] in ("질문", "결정", "할 일") else "할 일", text=g[2], who=g[3], due=g[4]))
        return out

    def accept(self):
        self.main.followups = self.rows(); self.main.touch(); super().accept()

    def save(self):
        notes = self.rows()
        if not notes:
            QMessageBox.information(self, APP, "적어 둔 내용이 없습니다. [줄 추가]로 적어 주세요."); return
        name = self.main.safe_name()
        path, _ = QFileDialog.getSaveFileName(self, "후속 조치 문서 저장", os.path.join(self.main.cfg.get("out", os.path.expanduser("~")), name + " 후속 조치.docx"), "워드 (*.docx)")
        if not path:
            return
        try:
            followup_docx(path if path.lower().endswith(".docx") else path + ".docx", name, notes)
        except Exception as e:
            QMessageBox.warning(self, APP, f"문서를 만들지 못했습니다.\n\n{e}"); return
        self.main.followups = notes; self.main.statusBar().showMessage(f"후속 조치 문서를 만들었습니다: {path}")
        if hasattr(os, "startfile"):
            os.startfile(path)
        super().accept()


class SourceDialog(QDialog):
    """원문 대조 보기: 슬라이드의 글이 원문 어디에서 왔는지 나란히 본다."""
    def __init__(self, main, r):
        super().__init__(main)
        self.main, self.r = main, r
        self.setWindowTitle("원문 대조 보기"); self.resize(1040, 560)
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(8)
        self.info = QLabel("", objectName="hint"); self.info.setWordWrap(True); v.addWidget(self.info)
        h = QHBoxLayout(); h.setSpacing(12); v.addLayout(h, 1)
        self.left, self.right = QTextEdit(), QTextEdit()
        for box, name, tip in ((self.left, "원문", "이 슬라이드를 만들 때의 원문입니다. 붉은 줄은 슬라이드에 빠진 내용입니다."),
                               (self.right, "지금 슬라이드", "지금 슬라이드의 글입니다. 푸른 줄은 원문에 없는(내가 더했거나 바꾼) 내용입니다.")):
            col = QVBoxLayout(); col.addWidget(QLabel(name, objectName="field")); box.setReadOnly(True); box.setToolTip(tip); col.addWidget(box, 1); h.addLayout(col, 1)
        b = QHBoxLayout(); b.setSpacing(6)
        for name, fn, tip in (("◀ 앞 장", lambda: self.go(-1), "앞 장을 봅니다."), ("뒷 장 ▶", lambda: self.go(1), "뒷 장을 봅니다."),
                              ("다른 곳이 있는 다음 장", self.next_diff, "원문과 다른 곳이 있는 다음 장으로 갑니다."), ("닫기", self.accept, "창을 닫습니다.")):
            w = QPushButton(name); w.setToolTip(tip); w.clicked.connect(fn); b.addWidget(w, 1)
        v.addLayout(b)
        self.fill()

    @staticmethod
    def key(l):
        return re.sub(r"[\s|\t·:：\-–—*□○●■▶◆]", "", engine.plain(engine.strip_mark(l)).replace("**", ""))

    def diff(self, sl):
        src = [l for l in sl.get("_src", "").splitlines() if l.strip()]
        now = [l for l in [sl.get("title", "")] + sl.get("body", "").splitlines() if l.strip() and not l.startswith("메모:") and not l.strip().startswith("[")]
        ks, kn = {self.key(l) for l in src}, {self.key(l) for l in now}
        return src, now, [self.key(l) not in kn for l in src], [self.key(l) not in ks for l in now]

    def fill(self):
        sl = self.main.slides[self.r]
        if "_src" not in sl:
            self.left.setPlainText("(이 장은 원문 없이 직접 만들었거나, 프로그램이 만든 장입니다)"); self.right.setPlainText("\n".join([sl.get("title", ""), sl.get("body", "")]))
            self.info.setText(f"{self.r + 1}장  ·  견줄 원문이 없습니다."); return
        src, now, ms, mn = self.diff(sl)
        self.left.setHtml("<br>".join((f"<span style='background:#FEE2E2'>{html.escape(l)}</span>" if m else html.escape(l)) for l, m in zip(src, ms)))
        self.right.setHtml("<br>".join((f"<span style='background:#DBEAFE'>{html.escape(l)}</span>" if m else html.escape(l)) for l, m in zip(now, mn)))
        self.info.setText(f"{self.r + 1}장  ·  원문에서 빠진 줄 {sum(ms)}개(붉은 바탕)  ·  원문에 없는 줄 {sum(mn)}개(푸른 바탕)" + ("" if sum(ms) + sum(mn) else "  ·  원문과 같습니다."))

    def go(self, d):
        self.r = max(0, min(len(self.main.slides) - 1, self.r + d)); self.fill()

    def next_diff(self):
        for j in list(range(self.r + 1, len(self.main.slides))) + list(range(0, self.r)):
            sl = self.main.slides[j]
            if "_src" in sl:
                _, _, ms, mn = self.diff(sl)
                if sum(ms) + sum(mn):
                    self.r = j; self.fill(); return
        QMessageBox.information(self, APP, "원문과 다른 곳이 있는 다른 장이 없습니다.")


class GlossaryDialog(QDialog):
    """줄임말 풀이: 문서에 나온 줄임말을 모아 풀이를 적는다. 적어 둔 풀이는 다음 문서에도 쓴다."""
    def __init__(self, main, words, known):
        super().__init__(main)
        self.setWindowTitle("줄임말 풀이"); self.resize(620, 440)
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(8)
        v.addWidget(QLabel("문서에 나온 줄임말입니다. 풀이를 적으면 '줄임말 풀이' 장을 만들고, 다음 문서에서도 이 풀이를 씁니다.", objectName="hint"))
        self.grid = QTableWidget(len(words), 2); self.grid.setHorizontalHeaderLabels(["줄임말", "풀이"])
        self.grid.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch); self.grid.setColumnWidth(0, 130)
        self.grid.setToolTip("풀이 칸을 눌러 적습니다. 풀이를 비워 둔 줄임말은 장에 넣지 않습니다.")
        for r, wd in enumerate(words):
            self.grid.setItem(r, 0, QTableWidgetItem(wd)); self.grid.setItem(r, 1, QTableWidgetItem(known.get(wd, "")))
        v.addWidget(self.grid, 1)
        ok = QPushButton("풀이 장 만들기", objectName="primary"); ok.setToolTip("풀이를 적은 줄임말로 '줄임말 풀이' 장을 만듭니다."); ok.clicked.connect(self.accept); v.addWidget(ok)

    def value(self):
        out = {}
        for r in range(self.grid.rowCount()):
            a = self.grid.item(r, 0).text().strip() if self.grid.item(r, 0) else ""; b = self.grid.item(r, 1).text().strip() if self.grid.item(r, 1) else ""
            if a and b:
                out[a] = b
        return out


MAKE_EXT = (".hwp", ".hwpx", ".docx", ".pdf", ".txt", ".md")
RECIPES = {   # 목적 고르기: 이름 → (설명, 순서)
    "윗분 보고  (결론부터 · 5분)": ("장마다 4줄로 줄이고, 결론부터 말하는 순서로 바꾸고, 핵심 요약 · 예상 질문 · 표·차트 해석을 넣고, 5분에 맞춰 저장합니다.",
                             [("fix",), ("cut", 4), ("front",), ("summary",), ("insight", "all"), ("questions",), ("fit", 5), ("save",)]),
    "부서 교육  (자세히 · 20분)": ("핵심 요약과 발표 말을 넣고, 진행 막대를 달고, 발표용 · 유인물 · 원고를 한꺼번에 만듭니다.",
                            [("fix",), ("summary",), ("insight", "all"), ("progress", True), ("fit", 20), ("bundle",)]),
    "회의 자료  (10분)": ("표·차트 해석과 예상 질문을 넣고, 10분에 맞춰 저장합니다.",
                       [("fix",), ("insight", "facts"), ("questions",), ("fit", 10), ("save",)]),
    "위원회 보고  (병원 서식 · 15분)": ("'병원 보고' 서식으로 바꾸고, 핵심 요약 · 표·차트 해석 · 예상 질문을 넣고, 뒷자리에서도 읽히게 글자를 맞춘 뒤 15분에 맞춰 저장합니다.",
                               [("look", "병원 보고"), ("fix",), ("summary",), ("insight", "all"), ("questions",), ("far",), ("fit", 15), ("save",)]),
    "행사 · 안내  (큰 글씨 · 5분)": ("꽃 서식으로 바꾸고, 장마다 3줄로 줄이고, 뒷자리에서도 읽히게 글자를 맞춘 뒤 5분에 맞춰 저장합니다.",
                             [("look", "벚꽃 봄"), ("fix",), ("cut", 3), ("far",), ("fit", 5), ("save",)]),
    "보고서 제출용  (읽는 자료 · 자세히)": ("발표 없이 읽는 자료입니다. 줄여 둔 내용을 되살리고 모두 보이게 한 뒤, 표 · 차트 해석과 핵심 요약을 넣어 저장합니다.",
                               [("restore",), ("fix",), ("detail", 2), ("insight", "facts"), ("summary",), ("save",)]),
    "1분 요약용  (핵심만)": ("핵심 요약을 맨 앞에 넣고, 장마다 3줄로 줄이고 큰 항목만 보이게 해 1분에 맞춰 저장합니다.",
                        [("fix",), ("summary",), ("cut", 3), ("detail", 0), ("fit", 1), ("save",)]),
}
PURPOSE_FACTS = {   # 목적 창에 보여 줄 한눈 정보: 이름 → (서식, 분량, 만드는 것)
    "보고서 제출용  (읽는 자료 · 자세히)": ("지금 서식", "모두 보이기 · 해석과 요약 추가", "PPT 1개"),
    "1분 요약용  (핵심만)": ("지금 서식", "장마다 3줄 · 큰 항목만", "PPT 1개"),
    "윗분 보고  (결론부터 · 5분)": ("지금 서식", "장마다 4줄 · 결론부터", "PPT 1개"),
    "부서 교육  (자세히 · 20분)": ("지금 서식", "자세히 · 진행 막대", "발표용 · 유인물 · 원고 등 6가지"),
    "회의 자료  (10분)": ("지금 서식", "그대로 · 해석과 질문 추가", "PPT 1개"),
    "위원회 보고  (병원 서식 · 15분)": ("병원 보고", "요약 · 해석 · 질문 추가", "PPT 1개"),
    "행사 · 안내  (큰 글씨 · 5분)": ("벚꽃 봄", "장마다 3줄 · 큰 글씨", "PPT 1개"),
}
STEP_NAMES = {"fix": "모두 알아서 고치기", "front": "결론부터 말하는 순서", "cut": "내용 줄이기", "summary": "한 장 요약", "insight": "설명 자동 넣기", "questions": "예상 질문",
              "fit": "시간 맞추기", "progress": "진행 막대", "design": "디자인", "look": "서식", "far": "거리에 맞춘 글자", "restore": "줄인 내용 되살리기", "detail": "상세도", "save": "PPT 저장", "bundle": "한꺼번에 모두 만들기"}


def describe_steps(steps):
    out = []
    for st in steps:
        n = STEP_NAMES.get(st[0], st[0])
        if st[0] == "fit":
            n += f" {st[1]}분"
        elif st[0] == "look":
            n += f" '{st[1]}'"
        elif st[0] == "design" and 0 <= st[1] < len(engine.THEMES):
            n += f" '{engine.THEMES[st[1]]['name']}'"
        elif st[0] == "detail":
            n += " " + ("모두", "가운데까지", "큰 항목만")[2 - st[1]] if st[1] in (0, 1, 2) else ""
        out.append(n)
    return " → ".join(out)


class PurposeDialog(QDialog):
    """목적 한 번 고르기: 목적 카드를 누르면 서식 · 분량 · 글자 · 시간 · 저장까지 한 번에 맞춘다."""
    def __init__(self, main):
        super().__init__(main)
        self.setWindowTitle("목적 고르기"); self.steps = None; self.label = ""
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(10)
        lab = QLabel("무엇에 쓸 자료인가요? 하나만 누르면 서식 · 분량 · 글자 크기 · 발표 시간을 맞추고 저장까지 합니다.\n마음에 들지 않으면 [되돌리기]로 돌아갑니다.", objectName="hint")
        lab.setWordWrap(True); v.addWidget(lab)
        grid = QGridLayout(); grid.setSpacing(10); v.addLayout(grid)
        for i, (name, (tip, steps)) in enumerate(RECIPES.items()):
            box = QGroupBox(name.split("  (")[0]); bv = QVBoxLayout(box); bv.setSpacing(4)
            look, amount, made = PURPOSE_FACTS.get(name, ("지금 서식", "", "PPT 1개"))
            mins = next((st[1] for st in steps if st[0] == "fit"), 0)
            info = QLabel(f"서식   {look}\n분량   {amount}\n시간   {str(mins) + '분' if mins else '맞추지 않음'}\n결과   {made}"); info.setFixedHeight(76); info.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            bv.addWidget(info)
            b = QPushButton("이것으로 만들기", objectName="primary"); b.setToolTip(tip + "\n\n" + describe_steps(steps))
            b.clicked.connect(lambda _=False, n=name, s=steps: self.take(n, s)); bv.addWidget(b)
            box.setFixedWidth(232); grid.addWidget(box, i // 3, i % 3)
        mine = QGroupBox("내 순서"); mv = QVBoxLayout(mine); mv.setSpacing(4)
        last = main.cfg.get("last_trail")
        b = QPushButton("지난번처럼"); b.setEnabled(bool(last))
        b.setToolTip(describe_steps(last) if last else "아직 간직한 순서가 없습니다. PPT를 한 번 저장하면 그때 쓴 순서를 기억합니다.")
        b.clicked.connect(lambda: self.take("지난번처럼", last)); mv.addWidget(b)
        for name, steps in list(main.cfg.get("recipes", {}).items())[:2]:
            b = QPushButton(name if len(name) <= 14 else name[:13] + "…"); b.setToolTip(name + "\n" + describe_steps(steps))
            b.clicked.connect(lambda _=False, n=name, s=steps: self.take(n, s)); mv.addWidget(b)
        mv.addStretch(1); mine.setFixedWidth(232); grid.addWidget(mine, len(RECIPES) // 3, len(RECIPES) % 3)
        close = QPushButton("닫기"); close.setToolTip("아무것도 바꾸지 않고 닫습니다."); close.clicked.connect(self.reject)
        h = QHBoxLayout(); h.addStretch(1); h.addWidget(close); v.addLayout(h)

    def take(self, name, steps):
        self.label, self.steps = name, steps; self.accept()


class EnvDialog(QDialog):
    """발표 환경: 거리 · 화면 너비 · 화면 비율 · 흑백 인쇄를 한 묶음으로 넣으면 그에 맞게 글자 · 쪽 나눔 · 표 · 그래프를 다시 짠다."""
    def __init__(self, main):
        super().__init__(main)
        self.setWindowTitle("발표 환경에 맞게 다시 짜기"); self.main = main
        g = QGridLayout(self); g.setContentsMargins(16, 14, 16, 14); g.setHorizontalSpacing(10); g.setVerticalSpacing(8)
        lab = QLabel("발표하는 곳을 알려 주면 글자 크기만이 아니라 쪽 나눔, 표, 그래프 종류까지 그곳에 맞게 다시 짭니다.\n[되돌리기]로 돌아갈 수 있습니다.", objectName="hint"); lab.setWordWrap(True)
        g.addWidget(lab, 0, 0, 1, 2)
        room = main.cfg.get("room", {}); self.envs = main.cfg.get("envs", {})
        self.name = QComboBox(); self.name.setEditable(True); self.name.addItems(list(self.envs)); self.name.setCurrentText(main.cfg.get("env_last", "") if main.cfg.get("env_last") in self.envs else "")
        self.name.lineEdit().setPlaceholderText("예) 대강당, 7층 회의실 (적어 두면 다음에 고르기만 하면 됩니다)")
        self.name.setToolTip("발표 장소의 이름입니다. 적어 두면 이 환경을 간직해 다음에는 고르기만 하면 됩니다.")
        self.dist = QDoubleSpinBox(); self.dist.setRange(1, 60); self.dist.setDecimals(1); self.dist.setSuffix(" m"); self.dist.setValue(room.get("dist", 20))
        self.dist.setToolTip("화면에서 맨 뒷자리까지의 거리입니다.")
        self.screen = QDoubleSpinBox(); self.screen.setRange(0.3, 20); self.screen.setDecimals(1); self.screen.setSuffix(" m"); self.screen.setValue(room.get("screen", room.get("dist", 20) / 4))
        self.screen.setToolTip("화면의 가로 너비입니다. 모르면 거리의 4분의 1쯤으로 넣으세요.")
        self.ratio = Combo(); self.ratio.addItem("16:9 (넓은 화면)", "16:9"); self.ratio.addItem("4:3 (옛 화면 · 빔 프로젝터)", "4:3"); self.ratio.setCurrentIndex(1 if main.opt.get("ratio") == "4:3" else 0)
        self.ratio.setToolTip("발표하는 곳 화면의 가로세로 비율입니다.")
        self.mono = QCheckBox("흑백으로 인쇄해 나눠 준다"); self.mono.setToolTip("켜면 색에 기대지 않는 서식으로 바꾸고, 색으로만 구분되는 원 · 도넛 · 누적 그래프를 막대로 바꿉니다.")
        for r, (n, w) in enumerate((("장소 이름", self.name), ("맨 뒷자리까지 거리", self.dist), ("화면 가로 너비", self.screen), ("화면 비율", self.ratio), ("", self.mono)), 1):
            if n:
                g.addWidget(QLabel(n, objectName="field"), r, 0)
            g.addWidget(w, r, 1)
        self.name.currentTextChanged.connect(self.load)
        ok = QPushButton("이 환경에 맞게 다시 짜기", objectName="primary"); ok.setToolTip("화면 비율 → 글자 크기 → 읽기 어려운 표를 그래프나 두 장으로 → 흑백 대비 순으로 다시 짭니다."); ok.clicked.connect(self.accept)
        no = QPushButton("닫기"); no.setToolTip("바꾸지 않고 닫습니다."); no.clicked.connect(self.reject)
        h = QHBoxLayout(); h.addWidget(ok, 2); h.addWidget(no, 1); g.addLayout(h, 6, 0, 1, 2)
        self.load(self.name.currentText())

    def load(self, name):
        e = self.envs.get(name)
        if e:
            self.dist.setValue(e.get("dist", 20)); self.screen.setValue(e.get("screen", 5)); self.ratio.setCurrentIndex(1 if e.get("ratio") == "4:3" else 0); self.mono.setChecked(bool(e.get("mono")))

    def value(self):
        return dict(name=self.name.currentText().strip(), dist=self.dist.value(), screen=self.screen.value(), ratio=self.ratio.currentData(), mono=self.mono.isChecked())


class CoachDialog(QDialog):
    """길잡이: 파일을 넣은 뒤 PPT가 될 때까지, 순서대로 '왜 하는지'를 설명하고 지금 자료에 맞는 제안을 한다."""
    def __init__(self, main):
        super().__init__(main)
        self.setWindowTitle("길잡이 - 순서대로 따라가며 만들기"); self.main = main; self.i = 0; self.passed = set()
        self.setWindowFlag(Qt.Tool, True); self.resize(640, 430)
        h = QHBoxLayout(self); h.setContentsMargins(14, 12, 14, 12); h.setSpacing(12)
        self.steps = main.coach_steps()
        self.lst = QListWidget(); self.lst.setFixedWidth(170); self.lst.setToolTip("만드는 순서입니다. 눌러서 그 단계로 바로 갈 수 있습니다. 마친 단계에는 ✓가 붙습니다.")
        self.lst.currentRowChanged.connect(self.go); h.addWidget(self.lst)
        v = QVBoxLayout(); v.setSpacing(8); h.addLayout(v, 1)
        self.head = QLabel(""); f = self.head.font(); f.setBold(True); f.setPointSizeF(f.pointSizeF() + 3); self.head.setFont(f); v.addWidget(self.head)
        v.addWidget(QLabel("왜 하나요 · 어떻게 하면 좋은가요", objectName="field"))
        self.why = QLabel("", objectName="hint"); self.why.setWordWrap(True); self.why.setAlignment(Qt.AlignTop | Qt.AlignLeft); self.why.setMinimumHeight(96); v.addWidget(self.why)
        v.addWidget(QLabel("지금 자료를 보고 드리는 제안", objectName="field"))
        self.sug = QLabel(""); self.sug.setWordWrap(True); self.sug.setAlignment(Qt.AlignTop | Qt.AlignLeft); self.sug.setMinimumHeight(96); self.sug.setTextFormat(Qt.PlainText); v.addWidget(self.sug, 1)
        row = QHBoxLayout(); row.setSpacing(6)
        self.b_do = QPushButton("", objectName="primary"); self.b_do.clicked.connect(lambda: self.act(0))
        self.b_more = QPushButton(""); self.b_more.clicked.connect(lambda: self.act(1))
        row.addWidget(self.b_do, 3); row.addWidget(self.b_more, 2); v.addLayout(row)
        row = QHBoxLayout(); row.setSpacing(6)
        b1 = QPushButton("◀ 이전 단계"); b1.setToolTip("앞 단계로 돌아갑니다."); b1.clicked.connect(lambda: self.lst.setCurrentRow(max(0, self.i - 1)))
        self.b_next = QPushButton("다음 단계 ▶"); self.b_next.setToolTip("이 단계는 그대로 두고 다음 단계로 넘어갑니다."); self.b_next.clicked.connect(self.skip)
        b3 = QPushButton("닫기"); b3.setToolTip("길잡이를 닫습니다. 위쪽 [길잡이] 단추로 언제든 다시 열 수 있습니다."); b3.clicked.connect(self.close)
        row.addWidget(b1, 1); row.addWidget(self.b_next, 1); row.addWidget(b3, 1); v.addLayout(row)
        self.auto = QCheckBox("파일을 넣을 때마다 길잡이 열기"); self.auto.setChecked(main.cfg.get("coach", True))
        self.auto.setToolTip("끄면 파일을 넣어도 길잡이가 저절로 뜨지 않습니다. 위쪽 [길잡이] 단추로는 언제든 열 수 있습니다.")
        self.auto.toggled.connect(lambda on: (main.cfg.__setitem__("coach", on), save_json("config.json", main.cfg))); v.addWidget(self.auto)
        self.fill(); self.go(0)

    def fill(self):
        self.lst.blockSignals(True); self.lst.clear()
        for k, st in enumerate(self.steps):
            self.lst.addItem(("✓ " if k in self.passed else f"{k + 1}. ") + st["name"])
        self.lst.setCurrentRow(self.i); self.lst.blockSignals(False)

    def go(self, i):
        if not (0 <= i < len(self.steps)):
            return
        self.i = i; st = self.steps[i]
        self.head.setText(f"{i + 1}단계  {st['name']}"); self.why.setText(st["why"])
        try:
            text, acts = st["suggest"]()
        except Exception as e:
            text, acts = f"이 단계의 제안을 만들지 못했습니다. ({e})", []
        self.acts = acts; self.sug.setText(text)
        for b, a in zip((self.b_do, self.b_more), list(acts) + [None, None]):
            b.setVisible(a is not None)
            if a:
                b.setText(a[0]); b.setToolTip(a[2] if len(a) > 2 else a[0])
        self.b_next.setText("다음 단계 ▶" if i < len(self.steps) - 1 else "마침")

    def act(self, k):
        if k >= len(self.acts):
            return
        self.acts[k][1]()
        if k == 0:
            self.passed.add(self.i)
        self.fill()
        if k == 0 and self.i < len(self.steps) - 1:
            self.lst.setCurrentRow(self.i + 1)
        else:
            self.go(self.i)

    def skip(self):
        self.passed.add(self.i); self.fill()
        if self.i < len(self.steps) - 1:
            self.lst.setCurrentRow(self.i + 1)
        else:
            self.close()


class OrderDialog(QDialog):
    """순서 제안: 지금 순서와 제안하는 순서를 나란히 보여 주고 고르게 한다."""
    def __init__(self, main, options):
        super().__init__(main)
        self.setWindowTitle("순서 제안 - 장 제목으로 짐작한 흐름입니다"); self.resize(360 + 330 * len(options), 560); self.choice = -1
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(8)
        v.addWidget(QLabel("장 제목의 낱말(배경 · 현황 · 문제 · 방안 · 일정 · 효과 · 결론 등)로 역할을 짐작해 순서를 제안합니다. 자리가 바뀌는 장은 굵게 보입니다.", objectName="hint"))
        h = QHBoxLayout(); h.setSpacing(12); v.addLayout(h, 1)
        now = main.slides
        cols = [("지금 순서", "지금 그대로 둡니다.", now)] + list(options)
        for k, (name, why, order) in enumerate(cols):
            box = QGroupBox(name); bv = QVBoxLayout(box); bv.setSpacing(6)
            lst = QListWidget(); lst.setToolTip(why)
            for i, sl in enumerate(order):
                r = flow.role(sl); tag = f"   [{r}]" if r else ("   [간지]" if sl.get("kind") == "간지" else "")
                it = QListWidgetItem(f"{i + 1:02d}  {sl.get('title') or '(제목 없음)'}{tag}")
                was = next((j for j, x in enumerate(now) if x is sl), -1)
                if k and was != i:
                    f = it.font(); f.setBold(True); it.setFont(f); it.setToolTip(f"지금은 {was + 1}번째 장입니다.")
                lst.addItem(it)
            bv.addWidget(lst, 1)
            info = QLabel(why + (f"\n모두 {len(order)}장" if k else ""), objectName="hint"); info.setWordWrap(True); info.setFixedHeight(62); info.setAlignment(Qt.AlignTop | Qt.AlignLeft); bv.addWidget(info)
            b = QPushButton("그대로 두기" if k == 0 else "이 순서로 바꾸기", objectName="" if k == 0 else "primary")
            b.setToolTip(why); b.clicked.connect(lambda _=False, k=k: self.take(k)); bv.addWidget(b)
            h.addWidget(box, 1)

    def take(self, k):
        self.choice = k; self.accept()


class ShortenDialog(QDialog):
    """내용 줄이기(요약): 방식과 줄 수를 고른다."""
    def __init__(self, main):
        super().__init__(main)
        self.main = main; self.mode = ""
        self.setWindowTitle("내용 줄이기 (요약)")
        g = QGridLayout(self); g.setContentsMargins(16, 14, 16, 14); g.setHorizontalSpacing(10); g.setVerticalSpacing(8)
        self.how = Combo(); self.how.addItems(["규칙으로 줄이기  (바로 됩니다)", "AI 엔진으로 간추리기  (엔진을 따로 넣어야 합니다)"])
        self.how.setToolTip("규칙: 숫자가 있는 줄, 제목 낱말이 든 줄, 맨 앞 줄, 결론을 나타내는 말이 든 줄을 남깁니다. 뜻을 이해하지는 못합니다.\nAI 엔진: 이 PC 안에서 도는 AI가 뜻을 보고 새 문장으로 간추립니다. 느리고, 엔진을 따로 넣어야 합니다.")
        self.keep = Combo(); self.keep.addItems(["장마다 3줄", "장마다 4줄", "장마다 5줄"]); self.keep.setCurrentIndex(main.cfg.get("cut_keep", 4) - 3)
        self.keep.setToolTip("한 장에 남길 큰 항목 수입니다. 이보다 적은 장은 그대로 둡니다.")
        self.state = QLabel("", objectName="hint"); self.state.setWordWrap(True); self.state.setMinimumWidth(520)
        g.addWidget(QLabel("방식", objectName="field"), 0, 0); g.addWidget(self.how, 0, 1)
        g.addWidget(QLabel("분량", objectName="field"), 1, 0); g.addWidget(self.keep, 1, 1)
        g.addWidget(self.state, 2, 0, 1, 2)
        h = QHBoxLayout(); h.setSpacing(6)
        for name, mode, tip, obj in (("줄이기", "run", "고른 방식으로 줄입니다. 줄인 줄은 발표자 메모로 옮깁니다.", "primary"),
                                     ("줄이기 전으로 되돌리기", "restore", "줄였던 장을 모두 원래 내용으로 되돌립니다.", ""),
                                     ("AI 엔진 폴더 열기 · 정하기", "engine", "AI 엔진을 넣을 폴더를 열거나 다른 폴더로 정합니다.", ""),
                                     ("닫기", "", "바꾸지 않고 닫습니다.", "")):
            b = QPushButton(name, objectName=obj); b.setToolTip(tip); b.clicked.connect(lambda _=False, m=mode: self.done_with(m)); h.addWidget(b, 1)
        g.addLayout(h, 3, 0, 1, 2)
        self.how.currentIndexChanged.connect(self.paint); self.keep.currentIndexChanged.connect(self.paint); self.paint()

    def paint(self, *_):
        keep = self.keep.currentIndex() + 3
        n = sum(1 for x in self.main.slides if summarize.can_cut(x, keep)); cut = sum(1 for x in self.main.slides if "_full" in x)
        txt = f"줄일 수 있는 장: {n}장" + (f"  ·  이미 줄인 장: {cut}장" if cut else "")
        if self.how.currentIndex() == 1:
            eng = self.main.ai_engine()
            txt += ("\nAI 엔진: " + os.path.basename(eng["exe"]) + " · " + os.path.basename(eng["model"]) + "  (한 장에 수십 초가 걸릴 수 있습니다)") if eng else \
                   "\nAI 엔진이 아직 없습니다. [AI 엔진 폴더 열기 · 정하기]를 눌러 안내를 보세요. 지금은 규칙으로만 줄일 수 있습니다."
        else:
            txt += "\n뜻을 이해해서 고르는 것은 아니니, 줄인 뒤 한 번 읽어 보세요. 빠진 줄은 발표자 메모에 있습니다."
        self.state.setText(txt)

    def done_with(self, mode):
        self.mode = mode; self.accept() if mode else self.reject()


class CommandDialog(QDialog):
    """명령 칸: 하고 싶은 일을 치면 그 기능을 바로 실행한다."""
    def __init__(self, main):
        super().__init__(main)
        self.main = main; self.pick = ""; self.sentence = ""
        self.setWindowTitle("명령 칸 - 하고 싶은 일을 치세요"); self.resize(620, 420)
        v = QVBoxLayout(self); v.setContentsMargins(14, 12, 14, 12); v.setSpacing(8)
        self.q = QLineEdit(); self.q.setPlaceholderText("예) 요약, 질문, 엑셀 …  또는 문장으로: 3번 장은 표 대신 카드로 바꾸고, 결론은 부드럽게")
        self.q.setToolTip("기능 이름이나 설명에 들어 있는 낱말을 칩니다. 여러 낱말은 띄어 씁니다.\n문장으로 시킬 수도 있습니다. 예) 3번 장은 표 대신 카드 2개로 바꾸고, 결론은 말투를 부드럽게 / 모든 장 3줄로 줄여 / 2번 장 숨겨 / 4번 제목을 '맺는 말'로 바꿔\n알아듣는 일: 모양 바꾸기(카드 · 2열 · 절차 · 일정 · 그래프), 줄이기, 나누기, 숨기기, 지우기, 복제, 옮기기, 제목 바꾸기, 말투(부드럽게 · 간결하게), '낱말' 강조 · 밑줄 · 형광펜"); self.q.textChanged.connect(self.fill); v.addWidget(self.q)
        self.lst = QListWidget(); self.lst.setToolTip("찾은 기능입니다. 두 번 누르거나 Enter를 누르면 실행합니다."); self.lst.itemDoubleClicked.connect(lambda _: self.run()); v.addWidget(self.lst, 1)
        self.tip = QLabel("", objectName="hint"); self.tip.setWordWrap(True); self.tip.setMinimumHeight(40); v.addWidget(self.tip)
        self.lst.currentRowChanged.connect(lambda r: self.tip.setText(self.main.commands[self.names[r]][1] if 0 <= r < len(self.names) else ""))
        self.q.returnPressed.connect(self.run); self.fill()

    def fill(self, *_):
        words = self.q.text().replace(" ", " ").split()
        used = self.main.cfg.get("used", {})
        def hit(n):
            text = (n + " " + self.main.commands[n][1]).replace(" ", "")
            return all(w in text for w in words)
        self.names = sorted((n for n in self.main.commands if hit(n)), key=lambda n: (-(all(w in n.replace(" ", "") for w in words) and bool(words)), -used.get(n, 0)))
        self.lst.clear(); self.lst.addItems(self.names)
        if self.names:
            self.lst.setCurrentRow(0)
        text = self.q.text().strip()
        if speak.looks_like(text) and self.main.slides:
            acts, lost = speak.parse(text, self.main.slides, self.main.cur())
            if acts:
                self.tip.setText("문장으로 알아들었습니다 (Enter로 실행):  " + " / ".join(self.main.say_line(a) for a in acts[:4]) + (f"   · 알아듣지 못한 대목: {', '.join(lost)}" if lost else ""))

    def run(self):
        text = self.q.text().strip()
        if speak.looks_like(text) and self.main.slides and speak.parse(text, self.main.slides, self.main.cur())[0]:
            self.sentence = text; self.accept(); return
        r = self.lst.currentRow()
        if 0 <= r < len(self.names):
            self.pick = self.names[r]; self.accept()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Down, Qt.Key_Up):
            self.lst.setCurrentRow(max(0, min(self.lst.count() - 1, self.lst.currentRow() + (1 if e.key() == Qt.Key_Down else -1))))
        else:
            super().keyPressEvent(e)


class SetupDialog(QDialog):
    """처음 한 번만 묻기: 늘 같은 값을 미리 받아 둔다."""
    def __init__(self, main):
        super().__init__(main)
        self.setWindowTitle("처음 설정 - 한 번만 정해 두면 다시 묻지 않습니다")
        g = QGridLayout(self); g.setContentsMargins(16, 14, 16, 14); g.setHorizontalSpacing(10); g.setVerticalSpacing(8)
        room = main.cfg.get("room", {})
        self.org = QLineEdit(main.opt.get("footer", "")); self.org.setPlaceholderText("예) 가톨릭대학교 부천성모병원 원무팀"); self.org.setMinimumWidth(320)
        self.org.setToolTip("슬라이드 아래쪽 바닥글에 들어갑니다. 비워 두면 넣지 않습니다.")
        self.talk = QSpinBox(); self.talk.setRange(1, 180); self.talk.setSuffix(" 분"); self.talk.setValue(main.cfg.get("talk", 10))
        self.talk.setToolTip("평소 발표 시간입니다. [시간 맞추기]와 [발표 화면]에서 이 값으로 시작합니다.")
        self.on = QCheckBox("맨 뒷자리에서 읽기 어려운 글자를 늘 알려 주기"); self.on.setChecked(room.get("on", False)); self.on.setToolTip("켜면 아래 회의실 크기로 늘 검사합니다.")
        self.dist = QDoubleSpinBox(); self.dist.setRange(1, 60); self.dist.setDecimals(1); self.dist.setSuffix(" m"); self.dist.setValue(room.get("dist", 20)); self.dist.setToolTip("화면에서 맨 뒷자리까지의 거리입니다. 모르면 넉넉하게 잡으세요. (기본 20m)")
        self.screen = QDoubleSpinBox(); self.screen.setRange(0.3, 20); self.screen.setDecimals(1); self.screen.setSuffix(" m"); self.screen.setValue(room.get("screen", room.get("dist", 20) / 4)); self.screen.setToolTip("화면의 가로 너비입니다. 모르면 거리의 4분의 1쯤으로 넣으세요.")
        self.font = FontCombo(); self.font.setWritingSystem(QFontDatabase.Korean); self.font.setCurrentFont(QFont(main.opt.get("font") or engine.DEFAULT_OPT["font"]))
        self.font.setToolTip("본문에 쓸 기본 글꼴입니다. 새 작업을 시작할 때마다 이 글꼴로 시작합니다.\nPPT를 여는 PC에 이 글꼴이 없으면 다른 글꼴로 바뀌어 보이니, 병원 PC에 두루 깔린 글꼴을 고르세요.")
        self.t_font = FontCombo(); self.t_font.setWritingSystem(QFontDatabase.Korean); self.t_font.setCurrentFont(QFont(main.opt.get("title_font") or main.opt.get("font") or engine.DEFAULT_OPT["font"]))
        self.t_font.setToolTip("제목과 소제목에 쓸 기본 글꼴입니다.")
        self.same = QCheckBox("제목 글꼴을 본문과 같게"); self.same.setChecked(not main.opt.get("title_font")); self.same.setToolTip("켜면 제목과 소제목도 본문 글꼴을 씁니다.")
        self.same.toggled.connect(lambda on: self.t_font.setEnabled(not on)); self.t_font.setEnabled(not self.same.isChecked())
        self.ratio = Combo(); self.ratio.addItem("16:9 (넓은 화면 · 요즘 모니터와 TV)", "16:9"); self.ratio.addItem("4:3 (옛 화면 · 빔 프로젝터)", "4:3")
        self.ratio.setCurrentIndex(1 if main.opt.get("ratio") == "4:3" else 0)
        self.ratio.setToolTip("슬라이드의 가로세로 비율입니다. 발표하는 곳의 화면에 맞춰 고르세요. [일괄 설정]에서 언제든 바꿀 수 있습니다.")
        rows = (("본문 글꼴", self.font), ("제목 글꼴", self.t_font), ("", self.same), ("화면 비율", self.ratio), ("소속 (바닥글)", self.org), ("평소 발표 시간", self.talk))
        for r, (name, wdg) in enumerate(rows):
            if name:
                g.addWidget(QLabel(name, objectName="field"), r, 0)
            g.addWidget(wdg, r, 1)
        n = len(rows)
        g.addWidget(self.on, n, 0, 1, 2)
        g.addWidget(QLabel("맨 뒷자리까지 거리", objectName="field"), n + 1, 0); g.addWidget(self.dist, n + 1, 1)
        g.addWidget(QLabel("화면 가로 너비", objectName="field"), n + 2, 0); g.addWidget(self.screen, n + 2, 1)
        g.addWidget(QLabel("나중에 [명령 칸](Ctrl+K)에서 '처음 설정'을 치면 다시 고칠 수 있습니다.", objectName="hint"), n + 3, 0, 1, 2)
        ok = QPushButton("정해 두기", objectName="primary"); ok.setToolTip("이 값을 기본으로 간직합니다."); ok.clicked.connect(self.accept); g.addWidget(ok, n + 4, 0, 1, 2)


def strip_meta(sl):
    return {k: v for k, v in sl.items() if not k.startswith("_")}


def page_seconds(pg, memo=0):
    """한 쪽을 말하는 데 걸리는 시간 어림: 20초 + 화면에 보이는 글 읽는 시간 + 내가 쓴 발표자 메모 읽는 시간"""
    shown = sum(len(str(l)) for o in pg.ops if o["op"] == "text" and not o.get("role") for l in o.get("lines", []))
    return 20 + shown / 6 + memo / 5.5


ROLE_PACE = {}        # 장의 성격 → 실제/어림 비율 (발표 화면에서 잰 것으로 배운다)


def est_list(pages, slides):
    out, seen = [], set()
    for idx, pg in pages:
        memo = 0
        if idx not in seen and 0 <= idx < len(slides):
            seen.add(idx)       # 줄여서 메모로 옮긴 줄 · 원문 줄은 말하지 않는 것으로 본다
            memo = sum(len(l) for l in engine.body_lines(slides[idx].get("body", ""), True)[1].split("\n") if not l.startswith(("[줄인 내용]", "[원문]", "[근거]", "[근거 없음]", "[원문 표]", "[답변 초안]")))
        out.append(page_seconds(pg, memo) * (ROLE_PACE.get(feedback.role_of(slides[idx]), 1.0) if ROLE_PACE and 0 <= idx < len(slides) else 1.0))
    return out


def est_seconds(pages, slides, pace=1.0):
    # 부록 쪽은 물어볼 때만 여는 쪽이라 발표 시간에 넣지 않는다
    return sum(sec for sec, (_, pg) in zip(est_list(pages, slides), pages) if not getattr(pg, "appendix", False) and not getattr(pg, "hidden", False)) * pace


def clock(sec):
    return f"{int(sec) // 60}:{int(sec) % 60:02d}"


class RehearseDialog(QDialog):
    """예행연습: 장을 넘기며 말해 보고 쪽마다 걸린 시간을 잰다."""
    def __init__(self, main):
        super().__init__(main)
        self.setWindowTitle("예행연습 - 말하면서 넘겨 보세요"); self.resize(1000, 660)
        self.pages = main.pages; self.i = 0; self.times = [0.0] * len(self.pages); self.t0 = time.time()
        v = QVBoxLayout(self); v.setContentsMargins(12, 12, 12, 12)
        self.view = Preview(); self.view.setCursor(Qt.ArrowCursor); v.addWidget(self.view, 1)
        self.note = QLabel("", objectName="hint"); self.note.setWordWrap(True); self.note.setMaximumHeight(70); v.addWidget(self.note)
        h = QHBoxLayout(); h.setSpacing(6)
        self.pos = QLabel("", alignment=Qt.AlignCenter)
        b1 = QPushButton("다음 쪽  (Space)", objectName="primary"); b1.setToolTip("이 쪽에 걸린 시간을 적고 다음 쪽으로 넘어갑니다."); b1.clicked.connect(self.next)
        b2 = QPushButton("여기까지 하고 끝내기"); b2.setToolTip("지금까지 잰 시간으로 내 말 빠르기를 익힙니다."); b2.clicked.connect(self.finish)
        b3 = QPushButton("그만두기"); b3.setToolTip("시간을 적지 않고 닫습니다."); b3.clicked.connect(self.reject)
        h.addWidget(self.pos, 2); h.addWidget(b1, 2); h.addWidget(b2, 2); h.addWidget(b3, 1); v.addLayout(h)
        self.tick = QTimer(self); self.tick.timeout.connect(self.paint); self.tick.start(250)
        self.show_page()

    def show_page(self):
        self.view.show_page(self.pages[self.i][1]); self.note.setText(("메모: " + self.pages[self.i][1].notes.replace("\n", "  ")) if self.pages[self.i][1].notes else "")
        self.paint()

    def paint(self):
        now = time.time() - self.t0
        self.pos.setText(f"{self.i + 1} / {len(self.pages)} 쪽   ·   이 쪽 {clock(now)}   ·   전체 {clock(sum(self.times) + now)}")

    def stamp(self):
        self.times[self.i] += time.time() - self.t0; self.t0 = time.time()

    def next(self):
        self.stamp()
        if self.i + 1 >= len(self.pages):
            self.accept()
        else:
            self.i += 1; self.show_page()

    def finish(self):
        self.stamp(); self.accept()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Right, Qt.Key_Down, Qt.Key_PageDown, Qt.Key_Return, Qt.Key_Enter):
            self.next()
        else:
            super().keyPressEvent(e)


class BankDialog(QDialog):
    """슬라이드 은행: 전에 만든 장을 찾아 지금 작업에 넣는다."""
    def __init__(self, main, query=""):
        super().__init__(main)
        self.main, self.bank, self.hits = main, main.bank, []
        self.setWindowTitle("슬라이드 은행 - 전에 만든 장 꺼내 쓰기"); self.resize(1040, 560)
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(8)
        self.q = QLineEdit(query); self.q.setPlaceholderText("찾을 말 (제목이나 내용의 낱말). 비우면 최근에 담은 장부터 보입니다.")
        self.q.setToolTip("제목이나 내용에 들어 있는 낱말로 찾습니다."); self.q.textChanged.connect(self.fill); v.addWidget(self.q)
        h = QHBoxLayout(); h.setSpacing(12); v.addLayout(h, 1)
        self.lst = QListWidget(); self.lst.setToolTip("찾은 장입니다. 누르면 오른쪽에 모습이 보입니다. 두 번 누르면 바로 넣습니다.")
        self.lst.currentRowChanged.connect(self.show_item); self.lst.itemDoubleClicked.connect(lambda _: self.take()); h.addWidget(self.lst, 4)
        self.view = Preview(); self.view.setCursor(Qt.ArrowCursor); h.addWidget(self.view, 5)
        self.info = QLabel("", objectName="hint"); v.addWidget(self.info)
        b = QHBoxLayout(); b.setSpacing(6)
        for name, fn, tip, obj in (("이 장 넣기", self.take, "고른 장을 지금 고른 슬라이드 다음에 넣습니다.", "primary"),
                                   ("지난 PPT 폴더 담기", self.index_folder, "폴더를 고르면 그 안의 PPT 파일을 읽어 은행에 담습니다. (원래 파일은 바꾸지 않습니다)", ""),
                                   ("은행 비우기", self.clear, "담아 둔 장을 모두 지웁니다. (PPT 파일은 지워지지 않습니다)", ""),
                                   ("닫기", self.accept, "창을 닫습니다.", "")):
            w = QPushButton(name, objectName=obj); w.setToolTip(tip); w.clicked.connect(fn); b.addWidget(w, 1)
        v.addLayout(b)
        self.fill()

    def fill(self, *_):
        self.hits = [x for _, x in self.bank.search(self.q.text())]
        self.lst.clear()
        for x in self.hits:
            self.lst.addItem(f"{x['title']}   ·   {x['kind']}   ·   {x.get('deck', '')}")
        self.info.setText(f"은행에 담긴 장 {len(self.bank.items)}개 (문서 {len(self.bank.decks())}개)  ·  PPT로 저장할 때마다 자동으로 담깁니다.")
        if self.hits:
            self.lst.setCurrentRow(0)
        else:
            self.view.show_page(None, "찾은 장이 없습니다.")

    def show_item(self, r):
        if 0 <= r < len(self.hits):
            x = self.hits[r]
            try:
                self.view.show_page(engine.build_pages([dict(kind=x["kind"], title=x["title"], body=x["body"])], self.main.theme())[0][1])
            except Exception as e:
                self.view.show_page(None, f"미리보기를 그리지 못했습니다.\n{e}")

    def take(self):
        r = self.lst.currentRow()
        if 0 <= r < len(self.hits):
            x = self.hits[r]; self.main.insert_slide(dict(kind=x["kind"], title=x["title"], body=x["body"]))
            self.main.statusBar().showMessage(f"'{x['title']}' 장을 넣었습니다."); self.accept()

    def index_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "지난 PPT가 있는 폴더 고르기", self.main.cfg.get("out", ""))
        if not folder:
            return
        files = [os.path.join(d, f) for d, _, fs in os.walk(folder) for f in fs if f.lower().endswith(".pptx") and not f.startswith("~$")][:300]
        self.main.busy(True); n = bad = 0
        try:
            for p in files:
                try:
                    st = engine.read_work(p)
                    slides = st["slides"] if st and st.get("slides") else outline.parse_outline(outline.read_file(p))
                    n += self.bank.add_deck(os.path.basename(p), slides, save=False)
                except Exception:
                    bad += 1
                QApplication.processEvents()
            self.bank.save()
        finally:
            self.main.busy(False)
        self.fill()
        QMessageBox.information(self, APP, f"PPT {len(files) - bad}개에서 {n}장을 담았습니다." + (f"\n읽지 못한 파일 {bad}개는 건너뛰었습니다." if bad else ""))

    def clear(self):
        if QMessageBox.question(self, APP, "은행에 담아 둔 장을 모두 지울까요?") == QMessageBox.Yes:
            self.bank.items = []; self.bank._g = {}; self.bank.save(); self.fill()


class RoomDialog(QDialog):
    """거리에 맞춘 글자 크기: 맨 뒷자리까지의 거리로 필요한 글자 크기를 셈해 제안한다."""
    def __init__(self, main):
        super().__init__(main)
        self.main = main; self.mode = ""
        room = main.cfg.get("room", {})
        self.setWindowTitle("거리에 맞춘 글자 크기")
        g = QGridLayout(self); g.setContentsMargins(16, 14, 16, 14); g.setHorizontalSpacing(10); g.setVerticalSpacing(8)
        self.dist = QDoubleSpinBox(); self.dist.setRange(1, 60); self.dist.setDecimals(1); self.dist.setSuffix(" m"); self.dist.setValue(room.get("dist", 20))
        self.dist.setToolTip("화면에서 맨 뒷자리 청중까지의 거리입니다. 모르면 넉넉하게 잡으세요. (기본 20m)")
        self.auto = QCheckBox("화면 크기를 모름  (거리의 4분의 1로 어림)"); self.auto.setChecked(room.get("auto", "screen" not in room))
        self.auto.setToolTip("회의실은 보통 뒷자리가 멀수록 화면도 큽니다. 화면 너비를 모르면 거리의 4분의 1로 어림합니다.\n화면이 그보다 작으면 글자가 더 커야 하니, 아는 경우에는 끄고 직접 넣으세요.")
        self.screen = QDoubleSpinBox(); self.screen.setRange(0.3, 20); self.screen.setDecimals(1); self.screen.setSuffix(" m"); self.screen.setValue(room.get("screen", room.get("dist", 20) / 4))
        self.screen.setToolTip("빔 프로젝터 화면이나 모니터의 가로 너비입니다. (100인치 화면은 약 2.2m, 65인치 TV는 약 1.4m)")
        self.all = Combo(); self.all.addItems(["본문의 큰 항목이 읽히게  (권장)", "표와 아래 단계의 작은 글자까지 읽히게  (쪽수가 많이 늘어남)"])
        self.all.setCurrentIndex(1 if room.get("all") else 0)
        self.all.setToolTip("권장: 목록의 큰 항목과 본문 글이 맨 뒷자리에서 읽히게 맞춥니다. 표와 아래 단계 글자는 그보다 작을 수 있습니다.\n작은 글자까지: 표 칸과 아래 단계까지 모두 읽히게 맞춥니다. 한 장에 담기는 내용이 크게 줄어 쪽수가 많이 늘어납니다.")
        self.on = QCheckBox("앞으로도 이 거리에서 읽기 어려운 글자를 늘 알려 주기"); self.on.setChecked(room.get("on", True))
        self.on.setToolTip("켜면 목록의 '확인'과 [다음 할 일]에 함께 나옵니다.")
        self.info = QLabel("", objectName="hint"); self.info.setWordWrap(True); self.info.setMinimumWidth(500); self.info.setMinimumHeight(86); self.info.setTextFormat(Qt.RichText)
        g.addWidget(QLabel("맨 뒷자리까지 거리", objectName="field"), 0, 0); g.addWidget(self.dist, 0, 1)
        g.addWidget(QLabel("화면 가로 너비", objectName="field"), 1, 0); g.addWidget(self.screen, 1, 1)
        g.addWidget(self.auto, 2, 1); g.addWidget(QLabel("맞추는 기준", objectName="field"), 3, 0); g.addWidget(self.all, 3, 1)
        g.addWidget(self.on, 4, 0, 1, 2); g.addWidget(self.info, 5, 0, 1, 2)
        h = QHBoxLayout(); h.setSpacing(6)
        for name, mode, tip, obj in (("글자 크기 맞추기", "fit", "맨 뒷자리에서 가장 작은 글자까지 읽히도록 모든 슬라이드의 글자 크기를 한꺼번에 키웁니다. [일괄 설정]에서 되돌릴 수 있습니다.", "primary"),
                                     ("검사만 하기", "check", "글자 크기는 그대로 두고, 읽기 어려운 장만 알려 줍니다.", ""),
                                     ("닫기", "", "바꾸지 않고 닫습니다.", "")):
            b = QPushButton(name, objectName=obj); b.setToolTip(tip); b.clicked.connect(lambda _=False, m=mode: self.done_with(m)); h.addWidget(b, 1)
        g.addLayout(h, 6, 0, 1, 2)
        self.dist.valueChanged.connect(self.paint); self.screen.valueChanged.connect(self.paint); self.auto.toggled.connect(self.paint); self.all.currentIndexChanged.connect(self.paint); self.paint()

    def value(self):
        return dict(on=self.on.isChecked(), dist=self.dist.value(), screen=self.screen.value(), auto=self.auto.isChecked(), all=self.all.currentIndex() == 1)

    def paint(self, *_):
        if self.auto.isChecked():
            self.screen.blockSignals(True); self.screen.setValue(round(self.dist.value() / 4, 1)); self.screen.blockSignals(False)
        self.screen.setEnabled(not self.auto.isChecked())
        need = self.main.need_pt(self.value()); every = self.all.currentIndex() == 1
        now = self.main.low_pt(self.main.pages, every) if self.main.slides else 0
        txt = f"이 자리에서 읽히려면 글자가 <b>{need:.0f}pt 이상</b>이어야 합니다.  (어림 기준: 글자 높이 ≥ 거리 ÷ 200)"
        if now:
            txt += f"<br>지금 {'가장 작은 글자' if every else '본문 큰 항목 가운데 가장 작은 글자'}는 {now:g}pt입니다. " + ("이미 읽힙니다." if now >= need - 0.5 else "<span style='color:#C2410C; font-weight:bold'>키워야 합니다.</span>")
        if need > 30:
            txt += "<br><span style='color:#C2410C'>이 거리와 화면에서는 글자를 아주 크게 해야 해서 한 장에 담기는 내용이 크게 줄어듭니다. 화면이 더 크지 않은지 확인하거나, 상세도를 낮추는 편이 좋습니다.</span>"
        self.info.setText(txt)

    def done_with(self, mode):
        self.mode = mode; self.accept() if mode else self.reject()


def pages_pixmap(slides, theme, w=250, limit=2):
    """슬라이드 묶음을 실제 모습으로 그린 작은 그림 (위에서 아래로 limit쪽까지) → (그림, 전체 쪽수)"""
    pages = [p for _, p in engine.build_pages(slides, theme)]
    cw = engine.canvas_w(); h = round(w * engine.H / cw); show = pages[:limit] or [None]
    pm = QPixmap(w, (h + 6) * len(show) - 6); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
    for i, pg in enumerate(show):
        fr = QRectF(0, i * (h + 6), w, h)
        if pg is None:
            p.fillRect(fr, QColor("#FFFFFF"))
        else:
            paint_page(p, fr, pg)
        p.setPen(QPen(QColor("#C5CCDA"), 1)); p.setBrush(Qt.NoBrush); p.drawRect(fr.adjusted(0, 0, -1, -1))
    p.end()
    return pm, len(pages)


class ChoiceDialog(QDialog):
    """고칠 방법을 실제 모습으로 나란히 보여 주고 고르게 하는 창"""
    def __init__(self, parent, title, intro, options, theme, pick="이것으로 바꾸기"):
        super().__init__(parent)
        self.setWindowTitle(title); self.choice = -1
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(10)
        lab = QLabel(intro, objectName="hint"); lab.setWordWrap(True); v.addWidget(lab)
        grid = QGridLayout(); grid.setSpacing(12); v.addLayout(grid)
        cols = 3 if len(options) > 4 else max(2, min(4, len(options)))
        for i, (name, why, slides) in enumerate(options):
            box = QGroupBox(name); bv = QVBoxLayout(box); bv.setSpacing(6)
            try:
                pm, n = pages_pixmap(slides, theme)
            except Exception:
                pm, n = QPixmap(250, 141), 0
            pic = QLabel(); pic.setPixmap(pm); pic.setAlignment(Qt.AlignHCenter | Qt.AlignTop); pic.setFixedHeight(288)
            bv.addWidget(pic)
            info = QLabel(f"{why}\n모두 {n}쪽" + ("  (위 2쪽만 보임)" if n > 2 else ""), objectName="hint"); info.setWordWrap(True); info.setFixedHeight(56)
            info.setAlignment(Qt.AlignTop | Qt.AlignLeft); bv.addWidget(info)
            b = QPushButton(name if i == 0 else pick, objectName="" if i == 0 else "primary")
            b.setToolTip(why); b.clicked.connect(lambda _=False, i=i: self.take(i)); bv.addWidget(b)
            grid.addWidget(box, i // cols, i % cols)

    def take(self, i):
        self.choice = i; self.accept()


class LearnDialog(QDialog):
    """기억한 고침을 보고, 끄고, 지우고, 부서와 나누는 창"""
    def __init__(self, main):
        super().__init__(main)
        self.main, self.book = main, main.book
        self.setWindowTitle("고침 기억 - 내가 고친 것을 다음 문서에 먼저 적용"); self.resize(860, 520)
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(8)
        self.on = QCheckBox("고침 기억 쓰기  (끄면 기억하지도, 먼저 적용하지도 않습니다)"); self.on.setChecked(main.cfg.get("learn", True))
        self.on.setToolTip("끄면 자동으로 정한 그대로만 보여 줍니다. 이미 기억한 규칙은 지워지지 않습니다.")
        self.on.toggled.connect(self.toggle); v.addWidget(self.on)
        self.tree = QTreeWidget(); self.tree.setRootIsDecorated(False); self.tree.setColumnCount(5)
        self.tree.setHeaderLabels(["쓰기", "이런 내용이 나오면 → 이렇게 바꿈", "상태", "유지", "되돌림"])
        hd = self.tree.header(); hd.setStretchLastSection(False); hd.setSectionResizeMode(1, QHeaderView.Stretch)
        for c, w in ((0, 50), (2, 170), (3, 50), (4, 60)):
            hd.setSectionResizeMode(c, QHeaderView.Fixed); self.tree.setColumnWidth(c, w)
        self.tree.setToolTip("기억한 규칙입니다. '쓰기' 칸의 표시를 끄면 그 규칙만 쉬게 합니다.\n유지: 먼저 적용한 것을 그대로 둔 횟수 · 되돌림: 내가 다시 바꾼 횟수")
        self.tree.itemChanged.connect(self.item_changed); v.addWidget(self.tree, 1)
        h = QHBoxLayout(); h.setSpacing(6)
        for name, fn, tip in (("낱말 바꾸기 추가", self.add_text, "늘 바꿔 쓰는 낱말을 등록합니다. 다음 문서부터 자동으로 바꿉니다."),
                              ("고른 규칙 지우기", self.remove, "고른 규칙을 지웁니다."),
                              ("이번 문서 원래대로", self.revert_all, "이번 문서에 먼저 적용한 고침을 모두 원래대로 돌립니다."),
                              ("내보내기", self.export, "기억한 규칙을 파일로 내보냅니다. 공용 폴더를 정해 두었으면 그곳에 저장합니다."),
                              ("가져오기", self.bring, "다른 사람이 내보낸 규칙을 합칩니다. 같은 조건의 내 규칙은 그대로 둡니다."),
                              ("닫기", self.accept, "창을 닫습니다.")):
            b = QPushButton(name); b.setToolTip(tip); b.clicked.connect(fn); h.addWidget(b, 1)
        v.addLayout(h)
        self.fill()

    def state_of(self, r):
        if not r["on"]:
            return "꺼짐" + ("  (자주 되돌림)" if r["undone"] >= 2 else "")
        if r["type"] == "kind" and not r["word"] and r["seen"] < 2:
            return "대기  (한 번 더 고치면 적용)"
        return "적용 중"

    def fill(self):
        self.tree.blockSignals(True); self.tree.clear()
        for r in self.book.rules:
            it = QTreeWidgetItem(["", learn.describe(r), self.state_of(r), str(r["kept"]), str(r["undone"])])
            it.setData(0, Qt.UserRole, r["id"]); it.setCheckState(0, Qt.Checked if r["on"] else Qt.Unchecked)
            it.setTextAlignment(3, Qt.AlignCenter); it.setTextAlignment(4, Qt.AlignCenter)
            self.tree.addTopLevelItem(it)
        self.tree.blockSignals(False)

    def toggle(self, on):
        self.main.cfg["learn"] = on; save_json("config.json", self.main.cfg)

    def item_changed(self, it, col):
        if col == 0:
            for r in self.book.rules:
                if r["id"] == it.data(0, Qt.UserRole):
                    r["on"] = it.checkState(0) == Qt.Checked
                    if r["on"]:
                        r["undone"] = 0
            self.book.save(); self.fill()

    def add_text(self):
        a, ok = QInputDialog.getText(self, "낱말 바꾸기 추가", "바꿀 낱말 (문서에 나오는 말)")
        if not ok or not a.strip():
            return
        b, ok = QInputDialog.getText(self, "낱말 바꾸기 추가", f"'{a.strip()}'을(를) 무엇으로 바꿀까요?")
        if ok:
            self.book.add_text(a.strip(), b.strip()); self.fill()

    def remove(self):
        it = self.tree.currentItem()
        if it:
            self.book.rules[:] = [r for r in self.book.rules if r["id"] != it.data(0, Qt.UserRole)]
            self.book.save(); self.fill()

    def revert_all(self):
        n = self.main.revert_rules()
        QMessageBox.information(self, APP, f"{n}장을 원래대로 돌렸습니다." if n else "이번 문서에 먼저 적용한 고침이 없습니다.")

    def export(self):
        start = os.path.join(self.main.cfg.get("shared") or self.main.cfg.get("out", os.path.expanduser("~")), "고침기억.json")
        path, _ = QFileDialog.getSaveFileName(self, "고침 기억 내보내기", start, "고침 기억 (*.json)")
        if path:
            try:
                self.book.export_to(path if path.lower().endswith(".json") else path + ".json")
            except Exception as e:
                QMessageBox.warning(self, APP, f"내보내지 못했습니다.\n\n{e}")

    def bring(self):
        path, _ = QFileDialog.getOpenFileName(self, "고침 기억 가져오기", self.main.cfg.get("shared") or self.main.cfg.get("out", ""), "고침 기억 (*.json)")
        if path:
            try:
                n = self.book.import_from(path)
            except Exception as e:
                QMessageBox.warning(self, APP, f"가져오지 못했습니다.\n\n{e}"); return
            self.fill(); QMessageBox.information(self, APP, f"규칙 {n}개를 새로 가져왔습니다.")


class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP} {VERSION}")
        self.resize(1270, 730)
        self.setAcceptDrops(True)
        self.slides, self.pages, self.undo = [], [], []
        self.page_i = 0
        self.template = ""
        self.work_path = ""
        self.loading = False
        self.edit_snapped = False
        self.last_ppt = ""
        self.cfg = load_json("config.json", {})
        self.src_files = []; self.split_text = ""
        engine.PHOTO_DIR = os.path.join(data_dir(), "서식 그림")
        self.my_themes = os.path.join(data_dir(), "내 서식"); engine.load_user_themes(self.my_themes)
        self.followups = []; self.trail = []; self.replaying = False; self.dirty = False; self.commands = {}; self.next_fn = None; self.cur_issues = []
        self.book = learn.Book(os.path.join(data_dir(), "고침기억.json"))
        self.bank = bank.Bank(os.path.join(data_dir(), "슬라이드은행.json"))
        self.habits = auto.load_habits(os.path.join(data_dir(), "내 버릇.json"))
        self.lock = None; self.ledger = {}; self.talks = feedback.Store(os.path.join(data_dir(), "발표기록.json")); ROLE_PACE.clear(); ROLE_PACE.update(self.talks.paces())
        self.opt = dict(engine.DEFAULT_OPT); self.opt.update(load_json("기본설정.json", {}))
        engine.set_opt(self.opt)
        self.saver = QTimer(self); self.saver.setSingleShot(True); self.saver.setInterval(1500); self.saver.timeout.connect(self.autosave)

        root = QWidget(objectName="root"); self.setCentralWidget(root)
        col = QVBoxLayout(root); col.setContentsMargins(14, 10, 14, 8); col.setSpacing(4)
        col.addLayout(self._top())
        bar = QHBoxLayout(); bar.setSpacing(6)
        self.b_next = QPushButton("", objectName="primary"); self.b_next.clicked.connect(self.do_next)
        self.b_next.setToolTip("지금 상태에서 가장 먼저 하면 좋은 일 하나를 보여 줍니다. 누르면 바로 합니다. (Ctrl+Enter)\n계속 누르기만 해도 저장까지 갑니다.")
        bar.addWidget(self.b_next, 5)
        self.quick = []
        for _ in range(5):
            b = QPushButton(""); b.clicked.connect(lambda _=False, b=b: self.run_cmd(b.property("cmd"))); self.quick.append(b); bar.addWidget(b, 2)
        b_cmd = QPushButton("명령 칸"); b_cmd.setFixedWidth(104); b_cmd.clicked.connect(self.command_box)
        b_cmd.setToolTip("하고 싶은 일을 낱말로 치면 그 기능을 바로 실행합니다. (Ctrl+K)\n예) 요약, 질문, 흑백, 엑셀, 발표"); bar.addWidget(b_cmd)
        b_coach = QPushButton("길잡이"); b_coach.setFixedWidth(104); b_coach.clicked.connect(self.open_coach); self.coach = None
        b_coach.setToolTip("PPT를 만드는 순서를 한 단계씩 따라가며, 왜 하는지 설명하고 지금 자료에 맞는 제안을 합니다.\n내용 살피기 → 순서 → 분량과 시간 → 서식과 화면 비율 → 글자 크기 → 점검 → 저장"); bar.addWidget(b_coach)
        col.addLayout(bar)
        row = QHBoxLayout(); row.setSpacing(12)
        row.addWidget(self._left(), 29); row.addWidget(self._middle(), 35); row.addWidget(self._right(), 36)
        col.addLayout(row, 1)
        self.statusBar().addPermanentWidget(QLabel("인터넷 없이 동작  ·  개발: 노상엽  "))
        self.statusBar().showMessage("내용을 붙여넣거나 파일을 끌어다 놓으세요.")
        self.apply_tips(); self.load_lock()
        QShortcut(QKeySequence.Paste, self, activated=self.paste_capture)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save_work)
        QShortcut(QKeySequence("Ctrl+H"), self, activated=self.find_replace)
        QShortcut(QKeySequence("F1"), self, activated=self.show_help)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.command_box)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.do_next)
        self.build_commands(); self.fill_quick(); self.update_next_now()
        self.hint.linkActivated.connect(self.issue_clicked); self.lst.itemDoubleClicked.connect(self.list_double)
        self.watcher = QFileSystemWatcher(self); self.watcher.directoryChanged.connect(lambda _: QTimer.singleShot(2500, self.scan_watch)); self.watch_done = set()
        if self.cfg.get("watch") and os.path.isdir(self.cfg["watch"]):
            self.watcher.addPath(self.cfg["watch"])
        for key, fn in (("Delete", self.delete), ("Insert", self.add), ("Ctrl+D", self.clone), ("Ctrl+Z", self.undo_last),
                        ("Alt+Up", lambda: self.move(-1)), ("Alt+Down", lambda: self.move(1))):
            QShortcut(QKeySequence(key), self.lst, activated=fn, context=Qt.WidgetShortcut)
        self.lst.setContextMenuPolicy(Qt.CustomContextMenu); self.lst.customContextMenuRequested.connect(self.list_menu)
        self.restore_window(); self.retitle()
        self.refresh_list(); self.rebuild()

    def apply_tips(self):
        for b in self.findChildren(QPushButton):
            if b.text() in TIPS:
                b.setToolTip(TIPS[b.text()])
        self.src.setToolTip("발표 내용을 붙여넣는 곳입니다. 빈 줄마다 새 슬라이드가 되고, 묶음의 첫 줄이 제목입니다.")
        self.lst.setToolTip("슬라이드 목록입니다. 눌러서 고르고, 끌어서 순서를 바꿉니다. 마우스 오른쪽 단추로 메뉴가 나옵니다.\n'확인' 표시가 있으면 그 장을 눌러 아래 안내에서 고칠 곳을 보세요.")
        self.shape.setToolTip("목록을 놓는 모양입니다. 자동: 알아서 · 기본: 위에서 아래로 · 2열: 두 줄로 · 카드: 격자 카드(2~6개)")
        self.kind.setToolTip("이 슬라이드를 어떤 모양으로 보여 줄지 고릅니다.\n목록 · 2단 카드 · 표 · 차트 · 절차 · 일정 · 숫자 · 그림 등")
        self.title.setToolTip("슬라이드 제목입니다. 길면 글자 크기가 자동으로 줄어듭니다. Enter를 누르면 내용 칸으로 넘어갑니다.")
        self.body.setToolTip("슬라이드 내용입니다. 종류마다 쓰는 법은 아래 안내를 보세요.")
        self.prev.setToolTip("지금 고른 슬라이드가 실제로 어떻게 나올지 보여 줍니다.\n제목이나 글을 누르면 그 자리에서 바로 고칩니다. (Enter: 반영 · Esc: 그만두기)\n글이 아닌 곳을 누르면 크게 봅니다. 글을 마우스 오른쪽 단추로 누르면 그 문장이 원문 어디에서 왔는지 왼쪽 칸에서 짚어 줍니다.")
        self.designs.setToolTip("눌러서 고르면 미리보기에 바로 반영됩니다. 맨 끝의 [+ 서식 따오기]를 누르면 다른 PPT의 색 · 글꼴 · 표지 그림을 읽어 새 서식으로 넣습니다.")
        self.b_sug.setToolTip("내용 모양을 보고 더 잘 어울리는 슬라이드 종류를 추천합니다. 누르면 바뀝니다.")

    # ── 맨 위 줄
    def _top(self):
        h = QHBoxLayout(); h.setSpacing(6)
        for name, fn in (("새로 만들기", self.new_work), ("작업 열기", self.open_work), ("작업 저장", self.save_work)):
            b = QPushButton(name); b.setFixedWidth(104); b.clicked.connect(fn); h.addWidget(b)
        self.b_recent = QPushButton("최근 작업 ▾"); self.b_recent.setFixedWidth(104)
        self.recent_menu = QMenu(self); self.b_recent.setMenu(self.recent_menu); self.recent_menu.aboutToShow.connect(self.fill_recent)
        h.addWidget(self.b_recent)
        h.addStretch(1)
        for name, fn in (("맞춤법 점검", self.spell_check), ("기존 PPT 손질", self.retouch_ppt), ("찾아 바꾸기", self.find_replace), ("도움말", self.show_help)):
            b = QPushButton(name); b.setFixedWidth(104); b.clicked.connect(fn); h.addWidget(b)
        bt = QPushButton("도구 ▾"); bt.setFixedWidth(104); tm = QMenu(self); tm.setToolTipsVisible(True); bt.setMenu(tm); h.addWidget(bt)
        groups = (
            ("점검", (("저장 전 검증 보고", self.preflight, "저장하기 전에 한 번에 살핍니다: 다른 PC에 없을 수 있는 글꼴, 넘치는 장, 작은 글자, 개인정보, 숫자 어긋남, 원문에 없는 숫자 · 빠진 숫자, 쓰지 않기로 한 말, 사라진 그림 · 엑셀 파일."),
                    ("쓰지 않을 말 정하기  (금칙어)", self.set_banned, "기관에서 쓰지 않기로 한 말을 적어 두면, 저장 전 검증에서 그 말이 든 장을 알려 줍니다."),
                    ("파워포인트에서 고친 것 가져오기", self.pull_edits, "이 프로그램으로 만든 PPT를 파워포인트에서 직접 고쳤다면, 그 파일을 고르세요. 바뀐 제목 · 문장 · 표 · 새로 넣은 장을 찾아 지금 다듬는 내용에 반영합니다."),
                    ("숫자 따라 고치기  (숫자 계보)", self.follow_numbers, "표나 차트의 숫자(원본)를 고친 뒤 누르면, 그 숫자를 옮겨 쓴 다른 장 · 그래프 · 해석 문장 · 결론형 제목 · 핵심 요약까지 한 번에 따라 고칩니다.\n손으로 다른 숫자를 적어 둔 곳은 고치지 않고 알려 줍니다. 엑셀과 묶인 표는 엑셀부터 다시 읽습니다."),
                    ("근거 추적  (문장마다 원문 달기)", self.trace_evidence, "슬라이드의 문장마다 원문 어느 줄에서 왔는지 찾아 발표자 메모에 달고, 원문에 없는 문장을 가려냅니다.\n근거 대조표를 워드 문서로 뽑을 수도 있습니다."),
                    ("발표 환경에 맞게 다시 짜기", self.reflow, "거리 · 화면 너비 · 화면 비율 · 흑백 인쇄 여부를 한 묶음으로 넣으면 글자 크기, 쪽 나눔, 읽기 어려운 표, 그래프 종류까지 그에 맞게 다시 짭니다."),
                    ("숫자 어긋남 살피기", self.show_numbers, "같은 항목의 숫자가 장마다 다르거나, 합계가 틀리거나, 비율 합이 100%가 아닌 곳을 찾습니다."),
                    ("논리 흐름 점검", self.check_flow, "배경 · 현황 · 문제 · 대책 · 일정 · 효과 가운데 빠진 고리를 찾습니다. 빠진 장의 틀을 넣어 줄 수도 있습니다."),
                    ("원문 대조 보기", self.show_source, "슬라이드의 글이 원문 어디에서 왔는지 나란히 보여 줍니다. 빠지거나 바뀐 줄에 색을 칠합니다."),
                    ("거리에 맞춘 글자 크기  (맨 뒷자리 검사)", self.room_check, "맨 뒷자리까지의 거리(기본 20m)를 넣으면 필요한 글자 크기를 셈해 알려 주고, 누르면 모든 슬라이드의 글자를 그에 맞게 키웁니다."),
                    ("환자 이름을 가명으로  (같은 사람은 같은 가명)", self.pseudonymize, "환자 이름과 등록번호를 그냥 가리지 않고, 같은 사람은 모든 장에서 같은 가명(환자 A, 환자 B)으로 바꿉니다.\n사례의 흐름은 읽히고 누구인지는 드러나지 않습니다. 대응표는 이 PC에만 두고 PPT에는 넣지 않습니다."),
                    ("환자 정보 검사", self.privacy_check, "주민등록번호·전화번호·등록번호·이름 꼴을 찾아 가립니다."),
                    ("용어 통일  (띄어쓰기 다른 같은 말)", self.unify_terms, "'환자 안전'과 '환자안전'처럼 같은 말인데 띄어쓰기가 다른 것을 찾아 많이 쓴 쪽으로 맞춥니다."))),
            ("자동으로 만들기", (("설명 자동 넣기  (표·차트 해석 · 발표 말)", self.add_insight, "표와 차트의 숫자를 읽어 해석 문장을 슬라이드 옆과 발표자 메모에 넣습니다.\n고르면 모든 장에 발표할 말도 메모로 넣습니다."),
                          ("알아서 다듬기  (AI 없이)", self.smart_pass, "줄글을 개조식으로 바꾸고, 제목 없는 문단에 제목을 짓고, 내 PPT에서 배운 버릇과 내 규칙을 적용하고, 숫자에 그래프를 붙이고, 넘치는 장을 고칩니다.\n모두 규칙으로만 합니다. 파일을 넣을 때 저절로 한 번 돌고, 여기서 다시 돌릴 수 있습니다."),
                          ("내 PPT에서 배우기", self.learn_from_ppts, "전에 만든 PPT 여러 개를 고르면 장마다 몇 줄을 쓰는지, 제목 길이, 말투(~함 / ~합니다)를 세어 익혀 둡니다.\n다음부터 [알아서 다듬기]가 그 버릇대로 맞춥니다. 내용은 간직하지 않고 숫자만 간직합니다."),
                          ("내 규칙 만들기", self.edit_rules, "'낱말 → 할 일'을 한 줄에 하나씩 적어 둡니다. 제목에 그 낱말이 든 장에 그 일을 저절로 합니다.\n예) 참고 → 숨겨  /  추진 일정 → 일정으로  /  결론 → 맨 앞으로  /  내용: 예산 → 3줄로 줄여"),
                          ("파일을 넣으면 알아서 다듬기  (켜기 / 끄기)", self.toggle_smart, "켜 두면 파일을 넣을 때 문서 종류(회의록 · 공문 · 판결문 · 개정안 · 사고 보고)를 알아보고 틀에 맞춰 묶은 뒤, 알아서 다듬기까지 한 번에 합니다."),
                          ("그래프 자동 추천  (표 → 그래프)", self.auto_charts, "숫자가 든 표를 찾아 어울리는 그래프(막대 · 꺾은선 · 도넛 · 가로 막대 · 누적)를 권하고, 누르면 만들어 줍니다.\n시기 순서면 꺾은선, 몫을 나타내면 도넛, 이름이 길면 가로 막대를 고릅니다."),
                          ("내용 줄이기  (요약)", self.shorten, "장마다 중요한 줄만 남기고, 줄인 줄은 발표자 메모로 옮깁니다. 규칙으로 바로 줄이거나, 따로 넣은 AI 엔진으로 간추립니다.\n언제든 줄이기 전으로 되돌릴 수 있습니다."),
                          ("결론형 제목 제안", self.suggest_titles, "'민원 현황' 같은 제목을 '민원 현황: 1월 대비 4월 25% 증가'처럼 핵심이 담긴 제목으로 바꿔 제안합니다. (표 · 차트 · 숫자 장)"),
                          ("한 장 요약 만들기", self.make_summary, "모든 장의 제목과 첫 항목을 모아 '핵심 요약' 한 장을 표지 다음에 만듭니다."),
                          ("예상 질문 만들기", self.make_questions, "나올 만한 질문을 찾아 발표자 메모와 답변 준비 장에 넣습니다."),
                          ("줄임말 풀이 장 만들기", self.make_glossary, "문서에 나온 줄임말을 모아 풀이 장을 만듭니다. 한 번 적은 풀이는 다음 문서에도 씁니다."),
                          ("지난 보고와 달라진 점", self.compare_prev, "지난 PPT나 작업 파일을 고르면 같은 항목의 숫자를 견줘 '지난 보고와 달라진 점' 장을 만듭니다."))),
            ("순서 · 판 바꾸기", (("순서 제안 보기", self.suggest_order, "장 제목으로 흐름을 짐작해, 차근차근 설명하는 순서와 결론부터 말하는 순서를 지금 순서와 나란히 보여 줍니다. 고르면 바뀝니다."),
                           ("결론부터 말하는 순서로 바꾸기", self.front_load, "결론 · 대책 · 효과 · 일정을 앞에, 현황 · 배경을 뒤에 놓습니다. 간지는 뺍니다. [되돌리기]로 되돌립니다."),
                           ("윗분용 3장 판 저장", self.save_brief, "표지와 결론 · 대책 · 효과 순으로 고른 3장만 담은 짧은 PPT를 따로 저장합니다. 지금 작업은 바뀌지 않습니다."))),
            ("발표", (("예행연습  (내 말 빠르기 익히기)", self.rehearse, "장을 넘기며 말해 보면 걸린 시간을 재어, 다음부터 발표 시간 어림에 씁니다."),
                    ("발표 화면  (시간 따라잡기)", self.present, "발표 시간을 넣고 시작하면 늦는지 알려 주고, 늦으면 건너뛰어도 되는 쪽을 권합니다. 질문 · 결정 사항도 적을 수 있습니다."),
                    ("지난 발표에서 배운 대로 맞추기", self.apply_learned, "발표 화면에서 잰 쪽별 시간 · 건너뛴 쪽 · 질문이 나온 쪽을 장의 성격별로 기억해 두었다가, 지금 자료에 미리 반영합니다.\n자주 건너뛴 성격의 장은 줄이고, 질문이 나왔던 성격의 장에는 준비 메모를 붙입니다."),
                    ("후속 조치 문서 만들기", self.follow_up, "발표에서 적은 질문 · 결정 사항 · 할 일을 담당 · 기한과 함께 워드 문서로 만듭니다."))),
            ("자료", (("슬라이드 은행", self.open_bank, "전에 만든 장을 찾아 지금 작업에 넣습니다."),
                    ("엑셀로 대시보드 만들기", self.excel_dashboard, "엑셀 파일을 고르면 시트마다 숫자를 읽어 지표 카드와 그래프를 한 장에 모은 대시보드 장을 만듭니다.\n그래프 종류는 숫자 모양을 보고 알아서 고릅니다. (시트 4개 · 항목 8개까지)"),
                    ("엑셀 숫자 새로 고침", self.refresh_excel, "엑셀 파일에서 가져온 표 · 차트를, 엑셀이 바뀐 대로 다시 읽어 그 장만 고칩니다."))),
        )
        for gname, items in groups:
            sub = tm.addMenu(gname); sub.setToolTipsVisible(True)
            for name, fn, tip in items:
                self.commands[name] = (fn, tip)
                act = sub.addAction(name, lambda n=name: self.run_cmd(n)); act.setToolTip(tip)
        wm = tm.addMenu("더 적게 누르기"); wm.setToolTipsVisible(True)
        for name, fn, tip in (("오른쪽 단추 '보내기'에 넣기 / 빼기", self.toggle_sendto, "탐색기에서 문서를 오른쪽 단추로 누르고 '보내기 → PPT 자동 만들기'를 고르면 바로 PPT가 만들어지게 합니다.\n한 번 더 누르면 뺍니다. 관리자 권한은 필요 없습니다."),
                              ("지켜보는 폴더 정하기 / 끄기", self.toggle_watch, "정해 둔 폴더에 문서를 넣으면 그 옆에 PPT를 알아서 만듭니다. 이 프로그램이 켜져 있는 동안에만 동작합니다."),
                              ("지난번처럼  (내 순서 되풀이)", self.repeat_last, "지난번에 PPT를 만들 때 쓴 도구 순서와 디자인 · 상세도를 그대로 되풀이합니다."),
                              ("지금 순서를 이름 붙여 간직하기", self.keep_recipe, "방금까지 쓴 도구 순서를 이름을 붙여 [목적 고르기]에 넣어 둡니다."),
                              ("지난번처럼 저장", self.quick_save, "지난번에 저장한 폴더에, 묻지 않고 바로 PPT로 저장합니다."),
                              ("기관 서식으로 잠그기 / 풀기", self.toggle_lock, "지금 고른 서식 · 글꼴 · 색 · 소속 · 로고를 '기관 서식'으로 묶어 둡니다. 잠근 동안에는 서식과 글꼴 · 색을 바꿀 수 없고 내용만 바꿉니다.\n만들어진 '기관 서식.json'을 프로그램 폴더에 함께 넣어 나눠 주면 직원 모두 같은 서식으로 묶입니다."),
                              ("서식 따오기  (다른 PPT의 색 · 글꼴 · 표지 그림)", self.borrow_theme, "마음에 드는 PPT 파일을 고르면 색 · 글꼴 · 표지와 맺음 그림을 읽어 새 서식으로 넣습니다.\n그 파일의 글과 표 같은 내용은 가져오지 않습니다. 복잡한 구도까지 똑같이 옮기지는 못합니다."),
                              ("저장할 때 한 장 요약본도 함께  (켜기 / 끄기)", self.toggle_onepage, "켜 두면 PPT를 저장할 때 핵심만 모은 A4 한 장 PDF를 같은 폴더에 함께 만듭니다. 미리 돌리는 자료로 쓸 수 있습니다."),
                              ("서식 사진 바꾸기  (표지 · 맺음)", self.theme_photos, "'병원 보고' 서식에는 병원 사진이 들어 있어 고르기만 하면 됩니다.\n다른 사진을 쓰고 싶을 때만 여기서 표지 · 맺음 사진을 바꿉니다. 바꾼 사진은 이 PC에만 간직됩니다."),
                              ("처음 설정 다시 하기", self.first_setup, "소속 · 평소 발표 시간 · 회의실 크기를 다시 정합니다.")):
            self.commands[name] = (fn, tip)
            act = wm.addAction(name, lambda n=name: self.run_cmd(n)); act.setToolTip(tip)
        vm = tm.addMenu("미리보기 색"); vm.setToolTipsVisible(True); self.view_mode = ""; self.view_acts = []
        for name, mode, tip in (("보통", "", "원래 색으로 봅니다."), ("흑백으로 인쇄했을 때", "gray", "흑백 프린터로 뽑았을 때의 모습으로 봅니다. 차트 색이 구분되는지 확인하세요."),
                                ("빨강 · 초록 구분이 어려운 눈으로", "cvd", "빨강과 초록을 구분하기 어려운 사람에게 보이는 색을 어림해 봅니다.")):
            act = vm.addAction(name); act.setCheckable(True); act.setChecked(mode == ""); act.setToolTip(tip)
            act.triggered.connect(lambda _=False, m=mode: self.set_view_mode(m)); self.view_acts.append((mode, act))
        tm.addSeparator()
        self.a_apx = tm.addAction("접은 내용을 부록 장으로  (오가는 단추 달기)"); self.a_apx.setCheckable(True); self.a_apx.setChecked(self.opt.get("appendix", True))
        self.a_apx.setToolTip("상세도로 접은 내용을 뒤쪽 부록 장으로 만들고, 본문과 부록을 오가는 단추를 답니다.")
        self.a_apx.toggled.connect(self.appendix_toggled)
        self.a_prog = tm.addAction("진행 막대 넣기  (지금 어디쯤인지)"); self.a_prog.setCheckable(True); self.a_prog.setChecked(self.opt.get("progress", False))
        self.a_prog.setToolTip("쪽마다 맨 아래에 발표가 어디쯤 왔는지 보여 주는 가는 막대를 넣습니다.")
        self.a_prog.toggled.connect(lambda on: None if self.loading else (self.opt.__setitem__("progress", on), self.note_step("progress", on), self.opt_changed()))
        b = QPushButton("일괄 설정  (글꼴 · 크기 · 정렬 · 색)"); b.setFixedWidth(236); b.clicked.connect(self.settings); h.addWidget(b)
        return h

    # ── 왼쪽: 내용 넣기
    def _left(self):
        g = QGroupBox("① 내용 넣기"); v = QVBoxLayout(g); v.setSpacing(8)
        grid = QGridLayout(); grid.setSpacing(6)
        b1 = QPushButton("파일 불러오기"); b1.clicked.connect(self.pick_file)
        b2 = QPushButton("캡처 붙여넣기"); b2.clicked.connect(self.paste_capture)
        b2.setToolTip("Win+Shift+S로 화면을 캡처한 뒤 누르세요. Ctrl+V도 됩니다.")
        b3 = QPushButton("자동 정리"); b3.clicked.connect(self.auto_tidy)
        b3.setToolTip("긴 문장을 문장마다 항목으로 나누고 '~합니다'를 '~함'으로 바꿉니다.")
        b4 = QPushButton("예시 · 틀 ▾"); self.sample_menu = QMenu(self)
        self.sample_menu.aboutToShow.connect(self.fill_samples); b4.setMenu(self.sample_menu)
        b5 = QPushButton("비우기"); b5.clicked.connect(lambda: self.set_source(""))
        grid.addWidget(b1, 0, 0); grid.addWidget(b2, 0, 1); grid.addWidget(b3, 0, 2)
        grid.addWidget(b4, 1, 0, 1, 2); grid.addWidget(b5, 1, 2)
        b6 = QPushButton("개정본 반영"); b6.clicked.connect(self.merge_revision)
        b7 = QPushButton("고침 기억"); b7.clicked.connect(lambda: (LearnDialog(self).exec(), self.refresh_list(max(self.cur(), 0)), self.rebuild()))
        grid.addWidget(b6, 2, 0, 1, 2); grid.addWidget(b7, 2, 2)
        v.addLayout(grid)
        self.src = PasteEdit(); self.src.setPlaceholderText(GUIDE); self.src.setAcceptDrops(False)
        self.src.imagePasted.connect(self.add_capture); self.src.textChanged.connect(self.touch)
        v.addWidget(self.src, 1)
        v.addWidget(QLabel("빈 줄마다 새 슬라이드 · 첫 줄이 제목 · '-'로 시작하면 내용", objectName="hint"))
        go = QPushButton("슬라이드로 나누기  ▶", objectName="primary"); go.clicked.connect(self.split)
        v.addWidget(go)
        one = QPushButton("한 번에 만들기"); one.clicked.connect(self.one_shot)
        aim = QPushButton("목적 고르기"); self.recipe_menu = QMenu(self); self.recipe_menu.setToolTipsVisible(True)
        self.recipe_menu.aboutToShow.connect(self.fill_recipes); aim.clicked.connect(self.pick_purpose)
        aim.setToolTip("'위원회 보고', '윗분 보고', '부서 교육'처럼 목적 하나만 고르면 서식 · 분량 · 글자 크기 · 발표 시간을 맞추고 저장까지 합니다.\n지난번에 쓴 순서나 이름 붙여 둔 내 순서도 여기에 있습니다.")
        hb = QHBoxLayout(); hb.setSpacing(6); hb.addWidget(one, 1); hb.addWidget(aim, 1); v.addLayout(hb)
        return g

    # ── 가운데: 슬라이드 다듬기
    def _middle(self):
        g = QGroupBox("② 슬라이드 다듬기"); v = QVBoxLayout(g); v.setSpacing(8)
        self.lst = SlideList(); self.lst.currentRowChanged.connect(self.select); self.lst.reordered.connect(self.reorder)
        v.addWidget(self.lst, 4)
        h = QHBoxLayout(); h.setSpacing(6)
        for name, fn in (("위로", lambda: self.move(-1)), ("아래로", lambda: self.move(1)), ("추가", self.add),
                         ("복제", self.clone), ("삭제", self.delete), ("되돌리기", self.undo_last)):
            b = QPushButton(name); b.clicked.connect(fn); h.addWidget(b, 1)
        v.addLayout(h)
        b_all = QPushButton("모두 알아서 고치기"); b_all.clicked.connect(self.auto_fix_all)
        self.b_ref = QPushButton("새로 고침"); self.b_ref.clicked.connect(self.refresh_content)
        hr = QHBoxLayout(); hr.setSpacing(6); hr.addWidget(self.b_ref, 1); hr.addWidget(b_all, 1); v.addLayout(hr)
        form = QGridLayout(); form.setHorizontalSpacing(8); form.setVerticalSpacing(6); form.setColumnStretch(1, 1)
        self.kind = Combo(); self.kind.addItems(engine.KINDS); self.kind.currentTextChanged.connect(self.kind_changed)
        self.shape = Combo(); self.shape.addItems(["모양: 자동", "모양: 기본", "모양: 2열", "모양: 카드"]); self.shape.currentIndexChanged.connect(self.shape_changed)
        self.b_pic = QPushButton("그림 고르기"); self.b_pic.clicked.connect(self.pick_picture)
        self.b_gal = QPushButton("그림 모음"); self.b_gal.clicked.connect(self.gallery)
        self.title = QLineEdit(); self.title.textEdited.connect(self.edited)
        self.body = PasteEdit(); self.body.textChanged.connect(self.edited); self.body.imagePasted.connect(self.add_capture)
        self.body.setAcceptDrops(False); self.title.returnPressed.connect(self.body.setFocus)
        form.addWidget(QLabel("종류", objectName="field"), 0, 0); form.addWidget(self.kind, 0, 1); form.addWidget(self.shape, 0, 2); form.addWidget(self.b_pic, 0, 3); form.addWidget(self.b_gal, 0, 4)
        form.addWidget(QLabel("제목", objectName="field"), 1, 0); form.addWidget(self.title, 1, 1, 1, 4)
        form.addWidget(QLabel("내용", objectName="field"), 2, 0, Qt.AlignTop); form.addWidget(self.body, 2, 1, 1, 4)
        self.b_snip = QPushButton("자주 쓰는 문구 ▾"); self.snip_menu = QMenu(self); self.snip_menu.aboutToShow.connect(self.fill_snips)
        self.b_snip.setMenu(self.snip_menu)
        self.b_grid = QPushButton("표 · 차트 넣기"); self.b_grid.clicked.connect(self.grid_dialog)
        self.b_fix = QPushButton("고칠 방법 보기"); self.b_fix.clicked.connect(self.fix_options)
        tools = QHBoxLayout(); tools.setSpacing(6); tools.addWidget(self.b_snip, 1); tools.addWidget(self.b_grid, 1); tools.addWidget(self.b_fix, 1)
        form.addLayout(tools, 3, 1, 1, 4)
        self.body.textPasted.connect(self.body_pasted)
        v.addLayout(form, 5)
        self.hint = QLabel("", objectName="hint"); self.hint.setWordWrap(True); self.hint.setMinimumHeight(64)
        self.hint.setTextFormat(Qt.RichText)
        self.hint.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        v.addWidget(self.hint)
        self.b_sug = QPushButton("", objectName="suggest"); self.b_sug.clicked.connect(self.take_suggestion); self.b_sug.hide()
        v.addWidget(self.b_sug)
        self.b_note = QPushButton("", objectName="suggest"); self.b_note.clicked.connect(self.note_clicked); self.b_note.hide()
        v.addWidget(self.b_note)
        self.b_bank = QPushButton("", objectName="suggest"); self.b_bank.clicked.connect(lambda: self.open_bank(self.title.text())); self.b_bank.hide()
        self.b_bank.setToolTip("슬라이드 은행에서 전에 만든 비슷한 장을 보여 줍니다. 골라서 넣을 수 있습니다.")
        v.addWidget(self.b_bank)
        return g

    # ── 오른쪽: 디자인 · 저장
    def _right(self):
        g = QGroupBox("③ 디자인 고르기 · 저장"); v = QVBoxLayout(g); v.setSpacing(8)
        self.prev = Preview(); v.addWidget(self.prev, 6)
        self.prev.setCursor(Qt.PointingHandCursor); self.prev.clicked.connect(self.big_preview)
        self.prev.pick = self.preview_pick; self.prev.can_edit = lambda i: bool(self.edit_target(i)); self.prev.menu = self.preview_menu
        h = QHBoxLayout(); h.setSpacing(6)
        b1 = QPushButton("◀ 앞 장"); b1.clicked.connect(lambda: self.flip(-1))
        b2 = QPushButton("뒷 장 ▶"); b2.clicked.connect(lambda: self.flip(1))
        self.pos = QLabel("", alignment=Qt.AlignCenter)
        b_all = QPushButton("전체 미리보기"); b_all.clicked.connect(self.overview)
        b_all.setToolTip("만들어질 PPT의 모든 쪽을 한눈에 봅니다. 저장하기 전에 전체 모습을 확인하세요.")
        h.addWidget(b1, 2); h.addWidget(self.pos, 3); h.addWidget(b2, 2); h.addWidget(b_all, 3)
        v.addLayout(h)
        self.size_note = QLabel("", alignment=Qt.AlignCenter); self.size_note.setTextFormat(Qt.RichText)
        self.size_note.setToolTip("지금 보는 쪽의 글자가 맨 뒷자리에서 읽히는지 알려 줍니다.\n기준: 화면에 비친 글자 높이가 거리의 200분의 1 이상 (20m면 10cm). 거리는 [도구] → 점검 → 거리에 맞춘 글자 크기에서 바꿉니다.\n빨간 글씨면 그 쪽의 글자가 작다는 뜻입니다.")
        v.addWidget(self.size_note)
        hd = QHBoxLayout(); hd.setSpacing(6)
        self.detail = Combo(); self.detail.addItems(["상세도: 모두 보이기", "상세도: 가운데 항목까지", "상세도: 큰 항목만"])
        self.detail.setToolTip("목록을 얼마나 자세히 보여 줄지 고릅니다.\n접은 아래 단계는 지우지 않고 그 장의 발표자 메모로 옮깁니다.")
        self.detail.setCurrentIndex(2 - self.opt.get("detail", 2)); self.detail.currentIndexChanged.connect(self.detail_changed)
        b_fit = QPushButton("시간 맞추기"); b_fit.clicked.connect(self.fit_time)
        b_alt = QPushButton("다른 모양 보기"); b_alt.clicked.connect(self.alt_looks)
        b_alt.setToolTip("지금 보는 장을 같은 내용, 다른 모양 세 가지로 그려서 나란히 보여 줍니다. 마음에 드는 그림을 누르면 바뀝니다.")
        hd.addWidget(self.detail, 4); hd.addWidget(b_fit, 2); hd.addWidget(b_alt, 3)
        v.addLayout(hd)
        self.designs = QListWidget(objectName="designs")
        self.designs.setViewMode(QListView.IconMode); self.designs.setIconSize(QSize(100, 56)); self.designs.setGridSize(QSize(113, 88))
        self.designs.setResizeMode(QListView.Adjust); self.designs.setMovement(QListView.Static); self.designs.setWordWrap(True)
        self.designs.setSpacing(2)
        self.last_design = 0; self.fill_designs(0); self.designs.currentRowChanged.connect(self.design_changed)
        self.designs.setContextMenuPolicy(Qt.CustomContextMenu); self.designs.customContextMenuRequested.connect(self.design_menu)
        v.addWidget(self.designs, 5)
        self.b_tpl = QPushButton("내 양식 불러오기 (.pptx)"); self.b_tpl.clicked.connect(self.pick_template)
        b_exp = QPushButton("내보내기 ▾"); m = QMenu(self)
        m.addAction("유인물 PDF  (한 장에 여러 슬라이드)", self.export_handout)
        m.addAction("미리보기 그대로 PDF  (한 장에 한 슬라이드)", lambda: self.export_handout(1))
        m.addAction("발표 원고  (제목과 메모 모음, 글 파일)", self.export_notes)
        m.addAction("요약 문서  (워드 파일)", self.export_summary)
        m.addAction("한 장 요약본  (A4 한 장 PDF)", self.export_onepage)
        m.addSeparator()
        m.addAction("한꺼번에 모두 만들기  (발표용 · 요약판 · 유인물 · 원고 · 요약 문서 · 한 장 요약본)", self.save_bundle)
        b_exp.setMenu(m)
        b_cmp = QPushButton("디자인 견주기"); b_cmp.clicked.connect(self.compare_designs)
        h2 = QHBoxLayout(); h2.setSpacing(6); h2.addWidget(self.b_tpl, 3); h2.addWidget(b_cmp, 2); h2.addWidget(b_exp, 2)
        v.addLayout(h2)
        save = QPushButton("PPT로 저장", objectName="primary"); save.clicked.connect(self.save)
        v.addWidget(save)
        return g

    # ── 최소 동작: 한 번에 만들기 · 모두 알아서 고치기 · 한꺼번에 모두 만들기
    def privacy_gate(self):
        """저장 전에 개인정보로 보이는 내용을 묻는다. → 계속해도 되면 True"""
        hits = privacy.scan(self.slides)
        if not hits:
            return True
        k = sum(len(v) for v in hits.values())
        box = QMessageBox(QMessageBox.Warning, APP, f"개인정보로 보이는 내용이 {k}곳 있습니다.\n(" + ", ".join(sorted({n for v in hits.values() for n, _ in v})) + ")\n\n가리고 저장할까요?", parent=self)
        b_mask = box.addButton("가리고 저장", QMessageBox.AcceptRole); b_keep = box.addButton("그대로 저장", QMessageBox.DestructiveRole)
        box.addButton("돌아가서 보기", QMessageBox.RejectRole); box.exec()
        if box.clickedButton() is b_mask:
            self.mask_all(); return True
        if box.clickedButton() is b_keep:
            return True
        self.lst.setCurrentRow(min(hits)); return False

    def auto_fix(self, target=None):
        """알아서 고칠 수 있는 곳을 모두 고친다. target을 주면 그 목록을, 아니면 지금 작업을 고친다. → 고친 내용 {이름: 횟수}"""
        slides = self.slides if target is None else target
        done = {}
        def mark(name, k=1):
            if k:
                done[name] = done.get(name, 0) + k
        out = []
        for sl in slides:
            before = (sl["kind"], sl["title"], sl["body"])
            t2, b2 = spell.fix(sl["title"]), spell.fix(sl["body"])
            if (t2, b2) != (sl["title"], sl["body"]):
                sl["title"], sl["body"] = t2, b2; mark("맞춤법")
            sug = engine.suggest(sl)
            if sug:
                sl["kind"] = sug; mark("어울리는 종류로 바꿈")
            new = [sl]
            issues = engine.check([sl]).get(0, [])
            if sl["kind"] == "목록" and issues:
                opts = {n: x for n, _, x in fixes.options(sl)}
                def count(x):
                    try:
                        return len(engine.build_pages([strip_meta(y) for y in x], self.theme()))
                    except Exception:
                        return 99
                now = count([sl])
                if any("길어" in m for m in issues) and "문장 다듬기" in opts and count(opts["문장 다듬기"]) <= now + 1:
                    sl.update(body=opts["문장 다듬기"][0]["body"]); mark("긴 문장 다듬음")
                    opts = {n: x for n, _, x in fixes.options(sl)}; now = count([sl])
                if now > 1:
                    best = min((n for n in ("두 줄(2열)로 놓기", "카드로 놓기") if n in opts), key=lambda n: count(opts[n]), default=None)
                    if best and count(opts[best]) < now:
                        sl.update(body=opts[best][0]["body"]); mark("넘치는 목록을 한 장에 담음")
            elif sl["kind"] == "2단 카드" and any("4개까지" in m for m in issues):
                opts = {n: x for n, _, x in fixes.options(sl)}
                if "두 장으로 나누기" in opts:
                    new = [dict(sl, **{k: v for k, v in opts["두 장으로 나누기"][0].items() if not k.startswith("_")}), strip_meta(opts["두 장으로 나누기"][1])]
                    mark("카드를 두 장으로 나눔")
            if "_auto" in new[0] and (new[0]["kind"], new[0]["title"], new[0]["body"]) != before:      # 프로그램이 고친 것은 '내가 고친 것'으로 기억하지 않는다
                new[0]["_auto"] = [new[0]["kind"], new[0]["title"], new[0]["body"]]; new[0]["_auto_shape"] = learn.shape_of(new[0])
            out += new
        slides[:] = out
        pairs = terms.find(slides)
        if pairs:
            mark("띄어쓰기 다른 같은 말 맞춤", terms.unify(slides, pairs))
        return done

    def auto_fix_all(self, quiet=False):
        if not self.need_slides():
            return {}
        self.snap()
        try:
            done = self.auto_fix()
        except Exception as e:
            self.slides = self.undo.pop()
            QMessageBox.warning(self, APP, f"고치는 중에 문제가 생겨 그대로 두었습니다.\n\n{e}"); return {}
        if not done:
            self.undo.pop()
        self.note_step("fix")
        self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        left = sum(len(m) for m in self.check().values())
        msg = ("  ·  ".join(f"{k} {v}곳" for k, v in done.items()) if done else "알아서 고칠 곳이 없습니다.") + (f"\n\n직접 봐야 할 곳이 {left}건 남았습니다. (목록의 '확인')" if left else "")
        self.statusBar().showMessage("모두 알아서 고치기: " + msg.replace("\n\n", "  "))
        if not quiet:
            QMessageBox.information(self, APP, msg + ("\n\n[되돌리기] 한 번으로 모두 되돌릴 수 있습니다." if done else ""))
        return done

    def one_shot(self):
        if not self.src.toPlainText().strip():
            paths, _ = QFileDialog.getOpenFileNames(self, "PPT로 만들 파일 고르기", self.cfg.get("dir", ""), FILTER)
            if not paths:
                return
            self.busy(True)
            try:
                text, errors = outline.read_files(paths)
            finally:
                self.busy(False)
            if errors:
                QMessageBox.warning(self, APP, "읽지 못한 파일이 있습니다.\n\n" + "\n".join(errors))
            if not text.strip():
                return
            self.cfg["dir"] = os.path.dirname(paths[0]); save_json("config.json", self.cfg)
            self.set_source(text)
        self.split(force=True)
        if self.slides:
            self.auto_fix_all(quiet=True)
            self.add_insight("all")                    # 표·차트 해석과 발표 말까지 넣는다
            self.save()

    def save_bundle(self, folder=None):
        if not self.need_slides() or not self.privacy_gate():
            return
        folder = folder if isinstance(folder, str) and folder else QFileDialog.getExistingDirectory(self, "모두 만들어 넣을 폴더 고르기", self.cfg.get("out", os.path.expanduser("~")))
        if not folder:
            return
        name = self.safe_name(); out = os.path.join(folder, name)
        self.busy(True); made, failed = [], []
        keep = dict(self.opt)
        try:
            os.makedirs(out, exist_ok=True)
            def run(label, fn):
                try:
                    fn(); made.append(label)
                except Exception as e:
                    failed.append(f"{label}: {e}")
            engine.set_opt(self.opt)
            run("발표용 PPT", lambda: engine.save_pptx(self.slides, self.theme(), os.path.join(out, f"{name} 발표용.pptx"), state=self.state()))
            def brief():
                engine.set_opt(dict(self.opt, detail=0, appendix=True))
                engine.save_pptx(self.slides, self.theme(), os.path.join(out, f"{name} 요약판.pptx"))
            run("요약판 PPT  (큰 항목만 · 접은 내용은 부록과 메모)", brief)
            engine.set_opt(self.opt)
            run("유인물 PDF", lambda: write_pdf(os.path.join(out, f"{name} 유인물.pdf"), [p for _, p in engine.build_pages(self.slides, self.theme())], 6))
            run("발표 원고", lambda: open(os.path.join(out, f"{name} 발표 원고.txt"), "w", encoding="utf-8-sig").write(export.notes_text(self.slides)))
            run("요약 문서", lambda: export.summary_docx(self.slides, os.path.join(out, f"{name} 요약.docx")))
            run("한 장 요약본  (A4 한 장)", lambda: self.onepage_to(os.path.join(out, f"{name} 한 장 요약.pdf")))
        finally:
            self.opt.clear(); self.opt.update(keep); engine.set_opt(self.opt); self.busy(False)
        self.cfg["out"] = folder; save_json("config.json", self.cfg); self.dirty = False; self.bundled = True; self.keep_trail("bundle"); self.update_next()
        self.bank.add_deck(f"{name} 발표용.pptx", self.slides)
        learned = self.learn_commit()
        self.statusBar().showMessage(f"모두 만들었습니다: {out}" + learned)
        QMessageBox.information(self, APP, f"'{name}' 폴더에 {len(made)}가지를 만들었습니다.\n\n" + "\n".join("· " + m for m in made) + ("\n\n만들지 못한 것\n" + "\n".join(failed) if failed else ""))
        if hasattr(os, "startfile"):
            os.startfile(out)
        return out

    def compare_designs(self):
        r = self.cur()
        sl = [strip_meta(self.slides[r])] if r >= 0 else DEMO[:1]
        d = QDialog(self); d.setWindowTitle(f"디자인 견주기 - 지금 고른 장을 {len(engine.THEMES)}종으로"); v = QVBoxLayout(d); v.setContentsMargins(14, 12, 14, 12)
        g = QGridLayout(); g.setSpacing(8); v.addLayout(g)
        for i, t in enumerate(engine.THEMES):
            try:
                pm, _ = pages_pixmap(sl, t, w=176, limit=1)
            except Exception:
                continue
            b = QPushButton(); b.setIcon(QIcon(pm)); b.setIconSize(pm.size()); b.setFixedSize(pm.width() + 12, pm.height() + 12); b.setFlat(True)
            b.setToolTip(f"'{t['name']}' 디자인으로 바꿉니다."); b.clicked.connect(lambda _=False, i=i: (self.designs.setCurrentRow(i), d.accept()))
            lab = QLabel(f"{i + 1:02d} {t['name']}" + ("  (지금)" if i == self.designs.currentRow() else ""), alignment=Qt.AlignHCenter)
            g.addWidget(b, (i // 7) * 2, i % 7); g.addWidget(lab, (i // 7) * 2 + 1, i % 7)
        d.exec()

    def add_insight(self, mode=None):
        if not self.need_slides():
            return
        if mode is None:
            n = sum(1 for s in self.slides if insight.describe(s))
            box = QMessageBox(QMessageBox.Question, APP, f"설명을 자동으로 넣습니다.  (해석할 수 있는 표·차트: {n}장)\n\n"
                              "· 표·차트 해석: 숫자에서 바로 확인되는 사실(가장 큰 값, 늘고 줄어든 정도, 합계, 비중)을 슬라이드 옆과 발표자 메모에 넣습니다.\n"
                              "· 발표 말: 모든 장에 그 장에서 할 말을 발표자 메모로 넣습니다.\n\n전에 자동으로 넣은 설명은 새것으로 바뀌고, 직접 쓴 내용은 그대로 둡니다.", parent=self)
            b1 = box.addButton("표·차트 해석만", QMessageBox.AcceptRole); b2 = box.addButton("해석 + 모든 장 발표 말", QMessageBox.AcceptRole)
            b3 = box.addButton("자동 설명 지우기", QMessageBox.DestructiveRole); box.addButton("취소", QMessageBox.RejectRole); box.exec()
            mode = {b1: "facts", b2: "all", b3: "clear"}.get(box.clickedButton())
            if not mode:
                return
        self.snap()
        if mode != "clear":
            self.note_step("insight", mode)
        nf, ns = insight.apply(self.slides, facts=mode != "clear", speech=mode == "all")
        for s in self.slides:                         # 프로그램이 넣은 설명은 '내가 고친 것'으로 보지 않는다
            if "_auto" in s and s["_auto"][0] == s["kind"]:
                s["_auto"] = [s["kind"], s["title"], s["body"]]
        self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        self.statusBar().showMessage("자동 설명을 지웠습니다." if mode == "clear" else f"표·차트 해석 {nf}장" + (f", 발표 말 {ns}장" if ns else "") + "을 넣었습니다. [되돌리기]로 되돌릴 수 있습니다.")
        return nf, ns

    def unify_terms(self):
        if not self.need_slides():
            return
        pairs = terms.find(self.slides)
        if not pairs:
            QMessageBox.information(self, APP, "띄어쓰기가 서로 다른 같은 말을 찾지 못했습니다.")
            return
        lines = [f"· {j} ({nj}번)  /  {s} ({ns}번)   →   {j if nj >= ns else s}" for j, s, nj, ns in pairs]
        box = QMessageBox(QMessageBox.Question, APP, "같은 말인데 띄어쓰기가 다른 곳이 있습니다. 많이 쓴 쪽으로 맞출까요?\n\n" + "\n".join(lines[:14]), QMessageBox.Yes | QMessageBox.No, self)
        box.button(QMessageBox.Yes).setText("모두 맞추기"); box.button(QMessageBox.No).setText("그대로 두기")
        if box.exec() == QMessageBox.Yes:
            self.snap(); n = terms.unify(self.slides, pairs)
            self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
            self.statusBar().showMessage(f"{n}곳을 맞췄습니다. [되돌리기]로 되돌릴 수 있습니다.")

    def make_summary(self):
        if not self.need_slides():
            return
        body = [s for s in self.slides if s.get("kind") not in ("표지", "간지", "맺음") and not s.get("_qa") and not s.get("_sum") and s.get("title", "").strip()]
        if len(body) < 2:
            QMessageBox.information(self, APP, "요약할 장이 2장 이상 있어야 합니다."); return
        lines = []
        secs = [s for s in self.slides if s.get("kind") == "간지" and s.get("title", "").strip()]
        if len(body) > 7 and len(secs) >= 2:                 # 장이 많으면 간지(큰 장)별로 묶는다
            cur = None
            for s in self.slides:
                if s.get("kind") == "간지" and s.get("title", "").strip():
                    cur = s["title"].strip(); lines.append("□ " + cur)
                elif s in body and cur and sum(1 for l in lines if l.startswith("  ○")) < 14:
                    lines.append("  ○ " + s["title"].strip())
        else:
            for s in body[:7]:
                lines.append("□ " + s["title"].strip())
                items = [engine.plain(x) for l, x in engine.parse_items(engine.body_lines(s.get("body", ""))) if l == 0] if s["kind"] == "목록" else []
                if items:
                    lines.append("  ○ " + (items[0] if len(items[0]) <= 44 else items[0][:43] + "…"))
        self.snap()
        self.slides = [s for s in self.slides if not s.get("_sum")]
        at = 1 if self.slides and self.slides[0].get("kind") == "표지" else 0
        self.slides.insert(at, dict(kind="목록", title="핵심 요약", body="\n".join(lines), _sum=True))
        self.refresh_list(at); self.rebuild(); self.touch()
        self.note_step("summary")
        self.statusBar().showMessage("'핵심 요약' 장을 만들었습니다. 다시 누르면 새로 만듭니다.")

    # ── 4.6: 다음 할 일 · 바로 고침 · 목적 고르기 · 내 순서 · 명령 칸 · 보내기 · 지켜보는 폴더
    def build_commands(self):
        for name, fn, tip in (("한 번에 만들기", self.one_shot, TIPS["한 번에 만들기"]), ("모두 알아서 고치기", self.auto_fix_all, TIPS["모두 알아서 고치기"]),
                              ("표 · 차트 넣기", self.grid_dialog, TIPS["표 · 차트 넣기"]), ("고칠 방법 보기", self.fix_options, TIPS["고칠 방법 보기"]),
                              ("디자인 견주기", self.compare_designs, TIPS["디자인 견주기"]), ("시간 맞추기", self.fit_time, TIPS["시간 맞추기"]),
                              ("개정본 반영", self.merge_revision, TIPS["개정본 반영"]), ("맞춤법 점검", self.spell_check, TIPS["맞춤법 점검"]),
                              ("기존 PPT 손질", self.retouch_ppt, TIPS["기존 PPT 손질"]), ("찾아 바꾸기", self.find_replace, TIPS["찾아 바꾸기"]),
                              ("PPT로 저장", self.save, TIPS["PPT로 저장"]), ("한꺼번에 모두 만들기", self.save_bundle, "발표용 PPT · 요약판 PPT · 유인물 PDF · 발표 원고 · 요약 문서를 한 폴더에 만듭니다."),
                              ("일괄 설정", self.settings, "글꼴, 글자 크기, 줄 간격, 정렬, 색을 모든 슬라이드에 한꺼번에 적용합니다."), ("파일 불러오기", self.pick_file, TIPS["파일 불러오기"]),
                              ("미리보기 색: 흑백 인쇄", lambda: self.set_view_mode("gray"), "흑백 프린터로 뽑았을 때의 모습으로 봅니다."),
                              ("미리보기 색: 보통", lambda: self.set_view_mode(""), "원래 색으로 봅니다."), ("도움말", self.show_help, TIPS["도움말"])):
            self.commands.setdefault(name, (fn, tip))

    def run_cmd(self, name):
        if name not in self.commands:
            return
        used = self.cfg.setdefault("used", {}); used[name] = used.get(name, 0) + 1; save_json("config.json", self.cfg)
        self.fill_quick()
        self.commands[name][0]()

    def fill_quick(self):
        used = self.cfg.get("used", {})
        base = ["설명 자동 넣기  (표·차트 해석 · 발표 말)", "한 장 요약 만들기", "예상 질문 만들기", "발표 화면  (시간 따라잡기)", "슬라이드 은행"]
        top = sorted((n for n in used if n in self.commands), key=lambda n: -used[n])[:5]
        names = top + [n for n in base if n not in top and n in self.commands][:5 - len(top)]
        for b, n in zip(self.quick, names):
            b.setText(n.split("  (")[0]); b.setProperty("cmd", n); b.setToolTip(self.commands[n][1] + "\n\n(자주 쓰는 도구가 이 줄에 저절로 올라옵니다)")

    def command_box(self):
        d = CommandDialog(self)
        if d.exec() == QDialog.Accepted and d.sentence:
            self.say(d.sentence)
        elif d.result() == QDialog.Accepted and d.pick:
            self.run_cmd(d.pick)

    def fixable(self):
        """[모두 알아서 고치기]가 실제로 고칠 것이 있는가 (사본에 돌려 본다)"""
        try:
            return bool(self.auto_fix(copy.deepcopy(self.slides)))
        except Exception:
            return False

    def next_action(self):
        """지금 가장 먼저 하면 좋은 일 → (단추 글, 할 일)"""
        if not self.slides:
            if self.src.toPlainText().strip():
                return "왼쪽 글을 슬라이드로 나누기", self.split
            return "시작: PPT로 만들 파일 고르기  (또는 왼쪽에 글을 붙여넣으세요)", self.pick_file
        why = self.content_changed()
        if why and any("_src" in x for x in self.slides) and getattr(self, "ack_ref", None) != (why, self.src.toPlainText() if why == "글" else str(self.changed_files())):
            key = (why, self.src.toPlainText() if why == "글" else str(self.changed_files()))
            return ("불러온 파일이 바뀌었습니다" if why == "파일" else "왼쪽 글이 바뀌었습니다") + " → 바뀐 곳만 새로 고침", lambda: (setattr(self, "ack_ref", key), self.refresh_content())
        conflict = next((i for i, x in enumerate(self.slides) if x.get("_mark") == "충돌" and "_new" in x), None)
        if conflict is not None:
            return f"{conflict + 1}장: 개정본과 내가 손본 것이 다릅니다 → 나란히 보고 고르기", lambda: (self.lst.setCurrentRow(conflict), self.note_clicked())
        hits = privacy.scan(self.slides)
        if hits and getattr(self, "ack_priv", None) != repr(hits):        # 한 번 보고 그대로 두기로 한 것은 다시 권하지 않는다
            return f"개인정보로 보이는 내용 {sum(len(v) for v in hits.values())}곳 → 살펴보고 가리기", lambda: (setattr(self, "ack_priv", repr(hits)), self.privacy_check())
        if self.fixable():
            return "알아서 고칠 수 있는 곳이 있습니다 → 모두 알아서 고치기", self.auto_fix_all
        if getattr(self, "ack_order", None) != [id(x) for x in self.slides]:
            opts = flow.suggestions(self.slides)
            if any("차근차근" in o[0] for o in opts):          # 흐름이 어긋나 보일 때만 먼저 권한다
                return "장 순서를 바꾸면 흐름이 더 자연스럽습니다 → 순서 제안 보기", self.suggest_order
        if self.cfg.get("room", {}).get("on"):
            far = self.backseat()
            if far and getattr(self, "ack_room", None) != (sorted(far), self.opt["scale"]):
                return (f"맨 뒷자리({self.cfg.get('room', {}).get('dist', 20):g}m)에서 읽기 어려운 장 {len(far)}장 → 글자 크기 맞추기",
                        lambda: (setattr(self, "ack_room", (sorted(far), self.opt["scale"])), self.room_check()))
        nums = numcheck.find(self.slides)
        if nums and getattr(self, "ack_nums", None) != repr(sorted(nums.items())):
            return f"숫자가 어긋난 곳 {len(nums)}장 → 살펴보기", lambda: (setattr(self, "ack_nums", repr(sorted(nums.items()))), self.show_numbers())
        bare = [x for x in self.slides if x.get("kind") in ("표", "차트") and not x.get("_ins") and "메모: [" not in x.get("body", "") and insight.describe(x)
                and not any(engine.DASH.match(l) and "|" not in l and "\t" not in l for l in x.get("body", "").splitlines())]
        if bare and not self.cfg.get("skip_insight"):
            return f"표 · 차트 {len(bare)}장에 해석이 없습니다 → 해석 넣기", lambda: self.add_insight("facts")
        left = self.check()
        if left and not getattr(self, "seen_left", None) == sorted(left):
            return f"직접 봐야 할 곳 {sum(len(m) for m in left.values())}건 → 첫 번째 장으로 가기", lambda: (setattr(self, "seen_left", sorted(left)), self.lst.setCurrentRow(min(left)))
        if self.dirty:
            return "다 됐습니다 → PPT로 저장", self.save
        if getattr(self, "bundled", False):
            return "다 됐습니다. 고칠 곳이 생기면 여기에 다시 알려 드립니다.", lambda: None
        return "저장했습니다 → 한꺼번에 모두 만들기  (유인물 · 원고 · 요약 문서까지)", self.save_bundle

    def update_next(self):
        """글을 치는 동안 버벅이지 않게, 잠깐 뒤에 한 번만 다시 살핀다."""
        if not hasattr(self, "next_timer"):
            self.next_timer = QTimer(self); self.next_timer.setSingleShot(True); self.next_timer.setInterval(500); self.next_timer.timeout.connect(self.update_next_now)
        self.next_timer.start()

    def update_next_now(self):
        try:
            self.paint_refresh()
        except Exception:
            pass
        try:
            label, fn = self.next_action()
        except Exception:
            label, fn = "PPT로 저장", self.save
        self.next_fn = fn; self.b_next.setText("다음 할 일:  " + label)

    def do_next(self):
        self.update_next_now()
        if self.next_fn:
            self.next_fn(); self.update_next_now()

    def issue_clicked(self, link):
        k = int(link.split(":")[1]) if link.startswith("fix:") and link.split(":")[1].isdigit() else -1
        if 0 <= k < len(self.cur_issues):
            self.quick_fix(self.cur(), self.cur_issues[k])

    def list_double(self, it, col):
        r = self.lst.indexOfTopLevelItem(it)
        if col == 3 and 0 <= r < len(self.slides):
            if self.slides[r].get("_mark") == "충돌" or self.rule_live(self.slides[r]):
                self.note_clicked(); return
            ms = self.check().get(r, [])
            if ms:
                self.quick_fix(r, ms[0])

    def quick_fix(self, r, msg):
        """알림 하나를 그에 맞는 방법으로 바로 고친다."""
        if r < 0:
            return
        sl = self.slides[r]
        if "개인정보" in msg:
            self.snap(); sl["title"] = privacy.mask(sl["title"]); sl["body"] = privacy.mask(sl["body"])
            self.refresh_list(r); self.rebuild(); self.touch(); self.statusBar().showMessage("이 장의 개인정보로 보이는 내용을 가렸습니다. [되돌리기]로 되돌릴 수 있습니다.")
        elif "제목이 비어" in msg:
            self.title.setFocus(); self.statusBar().showMessage("제목을 적어 주세요.")
        elif "그림이 없습니다" in msg or "그림 파일을 찾을 수 없습니다" in msg:
            self.pick_picture()
        elif "합계가 맞지" in msg or "비율을 더하면" in msg or "표 내용이 없습니다" in msg or "차트로 그릴 숫자" in msg:
            self.grid_dialog() if sl["kind"] in ("표", "차트") else self.show_numbers()
        elif "장마다 다릅니다" in msg:
            self.show_numbers()
        elif "내용이 없습니다" in msg:
            self.body.setFocus(); self.statusBar().showMessage("내용을 적어 주세요. 전에 만든 비슷한 장이 있으면 아래에 알려 드립니다.")
        else:
            self.fix_options()

    # 내 순서 기억 · 목적 고르기
    def note_step(self, *step):
        if not self.replaying:
            self.trail = [x for x in self.trail if x[0] != step[0] or step[0] == "insight"] + [list(step)]

    def keep_trail(self, last):
        """저장할 때: 이번에 쓴 순서에 디자인 · 상세도를 붙여 '지난번 순서'로 간직한다."""
        if self.replaying:
            return
        steps = [x for x in self.trail if x[0] not in ("save", "bundle", "design", "detail")]
        if not any(x[0] == "fit" for x in steps):
            steps.append(["detail", self.opt.get("detail", 2)])
        self.cfg["last_trail"] = steps + [["design", self.designs.currentRow()], [last]]; save_json("config.json", self.cfg)

    def ensure_slides(self):
        if self.slides:
            return True
        if not self.src.toPlainText().strip():
            paths, _ = QFileDialog.getOpenFileNames(self, "PPT로 만들 파일 고르기", self.cfg.get("dir", ""), FILTER)
            if not paths:
                return False
            self.busy(True)
            try:
                text, errors = outline.read_files(paths)
            finally:
                self.busy(False)
            if errors:
                QMessageBox.warning(self, APP, "읽지 못한 파일이 있습니다.\n\n" + "\n".join(errors))
            if not text.strip():
                return False
            self.cfg["dir"] = os.path.dirname(paths[0]); save_json("config.json", self.cfg)
            self.set_source(text)
        self.split(force=True)
        return bool(self.slides)

    def fit_to(self, want):
        """발표 시간에 맞춘다: 먼저 상세도를 낮추고, 그래도 넘치면 장마다 줄 수를 줄인다(줄인 줄은 메모로)."""
        mins = {d: self.minutes_at(d) for d in (2, 1, 0)}
        pick = next((d for d in (2, 1, 0) if mins[d] <= want + 0.5), 0)
        self.detail.setCurrentIndex(2 - pick)
        self.fit_cut = None
        if mins[pick] > want + 0.5:
            best = None
            for keep in (5, 4, 3):
                trial = copy.deepcopy(self.slides)
                if not sum(1 for x in trial if summarize.can_cut(x, keep) and summarize.cut_rule(x, keep)):
                    continue
                best = (keep, self.minutes_at(0, trial))
                if best[1] <= want + 0.5:
                    break
            if best and best[1] < mins[0] - 0.2:
                self.shorten("run", best[0], False); self.fit_cut = best
        return pick, mins

    def do_step(self, st):
        name = st[0]
        if name == "fix":
            self.auto_fix_all(quiet=True)
        elif name == "insight":
            self.add_insight(st[1] if len(st) > 1 else "facts")
        elif name == "summary":
            self.make_summary()
        elif name == "questions":
            found = questions.find(self.slides)
            if found:
                self.slides = questions.apply(self.slides, found)
        elif name == "front":
            self.slides = flow.front_loaded(self.slides)
        elif name == "cut":
            self.shorten("run", st[1] if len(st) > 1 else 4, False)
        elif name == "fit":
            self.refresh_list(0); self.rebuild(); self.fit_to(st[1])
        elif name == "progress":
            self.opt["progress"] = bool(st[1]); self.opt_changed()
        elif name == "design" and 0 <= st[1] < len(engine.THEMES):
            self.designs.setCurrentRow(st[1])
        elif name == "look":
            i = next((k for k, t in enumerate(engine.THEMES) if t["name"] == st[1]), None)
            if i is not None:
                self.designs.setCurrentRow(i)
        elif name == "far":
            self.refresh_list(0); self.rebuild(); self.fit_distance(quiet=True)
        elif name == "restore":
            if any("_full" in x for x in self.slides):
                self.shorten("restore")
        elif name == "detail" and st[1] in (0, 1, 2):
            self.detail.setCurrentIndex(2 - st[1])
        elif name == "save":
            self.refresh_list(0); self.rebuild(); return self.quick_save()
        elif name == "bundle":
            self.refresh_list(0); self.rebuild(); return self.save_bundle(self.cfg.get("out") if os.path.isdir(self.cfg.get("out", "")) else None)

    def run_recipe(self, steps, label=""):
        if not steps or not self.ensure_slides():
            return
        self.snap(); self.replaying = True
        try:
            for st in steps:
                self.do_step(st)
        except Exception as e:
            QMessageBox.warning(self, APP, f"순서를 돌리다 멈췄습니다.\n\n{e}")
        finally:
            self.replaying = False
        self.refresh_list(0); self.rebuild(); self.touch()
        if label and label != "지난번처럼":
            self.cfg["last_trail"] = [list(x) for x in steps]; save_json("config.json", self.cfg)
        if label:
            self.statusBar().showMessage(f"'{label.split('  (')[0]}' 순서를 마쳤습니다:  {describe_steps(steps)}")

    # ── 5.9: AI 없이 알아서 다듬기 · 내 PPT에서 배우기 · 내 규칙
    def toggle_smart(self):
        on = not self.cfg.get("smart", True); self.cfg["smart"] = on; save_json("config.json", self.cfg)
        self.statusBar().showMessage("이제 파일을 넣으면 문서 종류를 알아보고 알아서 다듬습니다." if on else "파일을 넣어도 알아서 다듬지 않습니다. [도구] → 자동으로 만들기 → 알아서 다듬기로 직접 돌릴 수 있습니다.")
        return on

    def smart_pass(self, quiet=False, keep_undo=False):
        """알아서 다듬기 (AI 없이). → 한 일 목록"""
        if not self.need_slides():
            return []
        if not keep_undo:
            self.snap()
        mark = len(self.undo); did = []; replay = self.replaying; self.replaying = True
        try:
            prose = titled = 0; made = []
            for sl in self.slides:                          # ① 줄글 → 개조식
                kind = sl.get("kind"); t = sl.get("title", "").strip()
                if kind in ("표지", "맺음", "표", "차트", "대시보드", "그림"):
                    continue
                body_empty = not any(l.strip() for l in engine.body_lines(sl.get("body", "")))
                if auto.is_prose(t) and (kind == "간지" or body_empty or len(t) > 34):
                    new = auto.bulletize(t)
                    if new:
                        sl["kind"] = "목록" if kind == "간지" else kind
                        sl["body"] = "\n".join(["- " + x for x in new] + ([sl["body"]] if sl.get("body", "").strip() else []) + ["메모: [원문] " + t]); sl["title"] = ""; prose += 1; made.append(sl)
                if sl.get("kind") in ("목록", "2단 카드"):
                    out, changed = [], False
                    for l in sl.get("body", "").split("\n"):
                        text = engine.strip_mark(l)
                        if l.strip() and not engine.MEMO.match(l) and not l.strip().startswith("[") and auto.is_prose(text) and len(text) >= 40:
                            new = auto.bulletize(text)
                            if new and (len(new) > 1 or len(new[0]) < len(text) - 4):
                                at = l.rfind(text); pre = l[:at] if at > 0 else "- "
                                out += [pre + x for x in new] + ["메모: [원문] " + text]; changed = True; continue
                        out.append(l)
                    if changed:
                        notes = [l for l in out if engine.MEMO.match(l)]; sl["body"] = "\n".join([l for l in out if not engine.MEMO.match(l)] + notes); prose += 1
            if prose:
                did.append(f"줄글 {prose}장을 개조식으로")
            freq = auto.doc_words(self.slides); summarize.DOC.clear(); summarize.DOC.update(freq)
            for sl in self.slides:                          # ② 제목 없는 장에 제목 짓기
                if sl.get("kind") in ("목록", "2단 카드", "절차", "일정", "숫자") and not sl.get("title", "").strip():
                    sl["title"] = auto.make_title([engine.strip_mark(l) for l in engine.body_lines(sl.get("body", ""))], freq) or "내용"; titled += 1
            if titled:
                did.append(f"제목 {titled}개를 지음")
            h = self.habits                                 # ③ 내 PPT에서 배운 버릇
            if h:
                tone = cut = 0
                for sl in self.slides:
                    if sl.get("kind") != "목록" or any(sl.get(k) for k in ("_sum", "_qa", "_gl")):
                        continue
                    if h.get("tone"):
                        tone += bool(speak.retone(sl, h["tone"]))
                    keep = max(3, int(h.get("lines_max", 0)))
                    if keep and summarize.can_cut(sl, keep) and summarize.cut_rule(sl, keep):
                        cut += 1
                if tone:
                    did.append(f"말투를 평소대로({'~합니다' if h['tone'] == 'polite' else '~함'}) {tone}장")
                if cut:
                    did.append(f"평소보다 긴 {cut}장을 {max(3, int(h['lines_max']))}줄로 (줄인 줄은 메모로)")
            rules = auto.parse_rules(self.cfg.get("rules_text", "")); ran = 0     # ④ 내 규칙
            for rule in rules:
                for sl in [x for x in list(self.slides) if x.get("kind") not in ("표지", "맺음")]:
                    where = sl.get("title", "") if rule["where"] == "title" else "\n".join(engine.body_lines(sl.get("body", "")))
                    if rule["word"] in engine.plain(where) and sl in self.slides and not sl.get("_ruled") == rule["word"] + rule["do"]:
                        done, _ = self.say(f"{self.slides.index(sl) + 1}번 장 {rule['do']}", quiet=True)
                        if done:
                            sl["_ruled"] = rule["word"] + rule["do"]; ran += 1
            if ran:
                did.append(f"내 규칙 {ran}번 적용")
            fixed = self.auto_fix_all(quiet=True)           # ⑤ 넘치는 장 고치기
            if fixed:
                did.append("넘치는 장을 고침")
            n = self.auto_charts("add")                     # ⑥ 표의 숫자에 그래프
            if n:
                did.append(f"그래프 {n}개를 붙임")
        finally:
            self.replaying = replay; del self.undo[mark:]
        if not did and not keep_undo and self.undo:
            self.undo.pop()
        self.ledger = lineage.snapshot(self.slides) if keep_undo else (self.ledger or lineage.snapshot(self.slides))
        self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        msg = ("알아서 다듬었습니다: " + " · ".join(did) + "   [되돌리기]로 돌아갑니다.") if did else "알아서 다듬을 것이 없습니다."
        self.statusBar().showMessage(msg)
        if not quiet:
            QMessageBox.information(self, APP, msg.replace(": ", "\n\n· ", 1).replace(" · ", "\n· ").replace("   [", "\n\n[") + "\n\n(규칙으로만 다듬습니다. 뜻을 이해하는 것은 아니니 한 번 훑어봐 주세요. 원래 문장은 발표자 메모에 '[원문]'으로 남겨 둡니다)")
        return did

    def learn_from_ppts(self, paths=None, quiet=False):
        """내 PPT에서 배우기: 전에 만든 PPT들의 장당 줄 수 · 제목 길이 · 말투를 세어 버릇으로 간직한다. → 버릇 dict"""
        if paths is None:
            paths, _ = QFileDialog.getOpenFileNames(self, "배울 PPT 고르기 (여러 개)", self.cfg.get("out", ""), "파워포인트 (*.pptx)")
        if not paths:
            return None
        decks = []; self.busy(True)
        for p_ in paths:
            try:
                decks.append([dict(title=f["title"], lines=[t for t in f["texts"] if t.strip() != f["title"].strip() and not re.fullmatch(r"\d{1,3}", t.strip())]) for f in roundtrip.read(p_)])
            except Exception:
                continue
        self.busy(False)
        h = auto.learn_habits(decks)
        if not h:
            QMessageBox.information(self, APP, "배울 만큼의 내용을 찾지 못했습니다.\n글이 든 슬라이드가 3장 넘게 있는 PPT를 골라 주세요."); return {}
        self.habits = h; auto.save_habits(os.path.join(data_dir(), "내 버릇.json"), h)
        tone = {"polite": "~합니다 (높임말)", "terse": "~함 (개조식)", "": "섞여 있음 (말투는 건드리지 않음)"}[h.get("tone", "")]
        if quiet:
            return h
        QMessageBox.information(self, APP, f"PPT {h['decks']}개 · {h['slides']}장에서 배웠습니다.\n\n· 한 장의 줄 수: 보통 {h['lines']}줄, 많아야 {h['lines_max']}줄\n· 제목 길이: 보통 {h['title_len']}자\n· 한 줄 길이: 보통 {h['line_len']}자\n· 말투: {tone}\n\n"
                                           "다음부터 [알아서 다듬기]가 이 버릇대로 맞춥니다. (내용은 간직하지 않고 이 숫자만 간직합니다)\n잊게 하려면 [내 PPT에서 배우기]를 다시 눌러 다른 PPT로 배우게 하세요.")
        return h

    def edit_rules(self):
        text, ok = QInputDialog.getMultiLineText(self, "내 규칙 만들기", "한 줄에 하나씩 '낱말 → 할 일'로 적습니다. 제목에 그 낱말이 든 장에 그 일을 저절로 합니다.\n"
                                                 "내용에 든 낱말로 하려면 '내용: 낱말 → 할 일'.  (화살표는 -> 로 쳐도 됩니다)\n\n"
                                                 "예)  참고 -> 숨겨\n      추진 일정 -> 일정으로\n      결론 -> 맨 앞으로\n      내용: 예산 -> 3줄로 줄여\n\n"
                                                 "할 일은 [명령 칸]에서 문장으로 시키는 말과 같습니다. (카드로 · 2열로 · 그래프로 · 숨겨 · 줄여 · 부드럽게 …)", self.cfg.get("rules_text", ""))
        if not ok:
            return None
        rules = auto.parse_rules(text); bad = [r for r in rules if not speak.operation(r["do"])]
        self.cfg["rules_text"] = text; save_json("config.json", self.cfg)
        self.statusBar().showMessage(f"내 규칙 {len(rules)}개를 간직했습니다." + (f"  알아듣지 못한 할 일: {', '.join(r['do'] for r in bad[:3])}" if bad else "  [알아서 다듬기]와 파일을 넣을 때 적용합니다."))
        return rules

    # ── 5.8: 원문 짚기 · 문장으로 시키기 · 왕복 편집 · 저장 전 검증 · 이 장만 되돌리기 · 기관 서식 잠금
    def preview_menu(self, i, pos):
        if not self.slides or not self.pages:
            return
        m = QMenu(self); m.setToolTipsVisible(True)
        if i is not None:
            a = m.addAction("이 문장이 원문 어디에서 왔는지 보기", lambda: self.show_origin(i)); a.setToolTip("왼쪽 원문 칸에서 그 줄을 찾아 노랗게 짚어 줍니다.")
            if self.edit_target(i):
                m.addAction("이 문장 고치기", lambda: self.preview_pick(i))
        m.addAction("다른 모양 보기", self.alt_looks); m.addAction("이 장만 예전 모습으로…", self.slide_versions); m.addAction("전체 미리보기", self.overview); m.addAction("크게 보기", self.big_preview)
        m.exec(pos)

    def show_origin(self, i):
        """미리보기의 그 문장이 원문 어느 줄에서 왔는지 왼쪽 원문 칸에서 짚어 준다. → 찾은 원문 줄 또는 ''"""
        idx, pg = self.pages[self.page_i]
        if not (0 <= i < len(pg.ops)) or not (0 <= idx < len(self.slides)):
            return ""
        text = engine.plain("".join(str(l) for l in pg.ops[i].get("lines", [])))
        sl = self.slides[idx]; src = self.src.toPlainText()
        line, score = evidence.locate(text, src, sl.get("_src", ""))
        made = any(engine.plain(engine.strip_mark(l)).replace(" ", "") == text.replace(" ", "") for l in sl.get("_ins", []))
        if not line or made or sl.get("_sum") or sl.get("_qa"):
            self.statusBar().showMessage("이 문장은 원문에서 찾지 못했습니다. " + ("프로그램이 숫자에서 만든 문장입니다." if made or sl.get("_sum") or sl.get("_qa") else "직접 넣었거나 크게 고친 문장일 수 있습니다."))
            return ""
        doc = self.src.document(); cur = doc.find(line.strip())
        if cur.isNull():
            cur = doc.find(engine.strip_mark(line).strip())
        if cur.isNull():
            self.statusBar().showMessage(f"원문: {line.strip()[:80]}  (왼쪽 칸의 글이 바뀌어 자리를 짚지 못했습니다)"); return line
        from PySide6.QtGui import QTextCharFormat
        sel = QTextEdit.ExtraSelection(); f = QTextCharFormat(); f.setBackground(QColor("#FFF176")); f.setForeground(QColor("#111827")); sel.format = f; sel.cursor = cur
        self.src.setExtraSelections([sel]); c2 = QTextCursor(cur); c2.clearSelection(); self.src.setTextCursor(c2); self.src.centerCursor()
        self.statusBar().showMessage(("원문 그대로입니다" if score >= 0.99 else "원문을 다듬은 문장입니다") + f" · 원문 {cur.blockNumber() + 1}번째 줄: {line.strip()[:70]}")
        return line

    def say_line(self, act):
        tg, op, arg, _ = act
        who = "모든 장" if len(tg) > 3 else ", ".join(f"{i + 1}장" for i in tg)
        what = {"cards": "카드로", "shape": f"{arg} 모양으로", "kind": f"{arg}(으)로", "chart": f"{arg} 그래프로", "cut": f"{arg}줄로 줄이기", "split": "나누기", "hide": "숨기기", "unhide": "숨김 풀기",
                "delete": "지우기", "dup": "복제", "move": {"first": "맨 앞으로", "last": "맨 뒤로", "up": "앞으로", "down": "뒤로"}.get(arg, "옮기기"), "title": f"제목을 '{arg}'(으)로",
                "tone": "말투를 부드럽게" if arg == "polite" else "말투를 간결하게", "mark": f"'{arg[1]}' " + {"**": "강조", "__": "밑줄", "==": "형광펜"}.get(arg[0], "") if isinstance(arg, tuple) else "", "restore": "줄인 내용 되살리기"}.get(op, op)
        return f"{who} {what}"

    def say(self, text, quiet=False):
        """문장으로 시키는 수정. 전체를 다시 만들지 않고 그 장의 모양 · 말투 · 분량만 바꾼다. → (한 일 목록, 못 한 대목 목록)"""
        if not self.need_slides():
            return [], [text]
        acts, lost = speak.parse(text, self.slides, self.cur())
        if not acts:
            if not quiet:
                QMessageBox.information(self, APP, "무엇을 하라는 말인지 알아듣지 못했습니다.\n\n이렇게 적어 보세요.\n· 3번 장은 표 대신 카드로 바꿔\n· 결론은 말투를 부드럽게\n· 모든 장 3줄로 줄여\n· 2번 장 숨겨  /  4번 제목을 '맺는 말'로 바꿔")
            return [], lost or [text]
        self.snap(); done = []; fail = list(lost)
        ids = [id(x) for x in self.slides]
        for tg, op, arg, clause in acts:
            ok = 0
            for sl in [x for x in list(self.slides) if id(x) in {ids[i] for i in tg if i < len(ids)}]:
                r = self.slides.index(sl); kind = sl.get("kind")
                if op == "cards":
                    ok += speak.to_cards(sl, arg) if kind == "표" else self.reshape(sl, "목록", "카드")
                elif op == "shape":
                    ok += self.reshape(sl, "목록", arg)
                elif op == "kind":
                    ok += self.reshape(sl, arg, "")
                elif op == "chart":
                    cats, ser, timed = insight.series_of(sl, other=True) if kind in ("표", "차트") else self.list_series(sl) if kind == "목록" else ([], [], False)
                    if kind == "차트":
                        new = re.sub(r"^\s*\[(?:막대|가로막대|누적|꺾은선|원|도넛)\]", f"[{arg}]", sl["body"], count=1, flags=re.M); ok += new != sl["body"] or f"[{arg}]" in sl["body"]; sl["body"] = new
                    elif cats and ser:
                        memo = [l for l in sl["body"].splitlines() if engine.MEMO.match(l)]
                        keep = ["메모: [원문] " + engine.strip_mark(l) for l in engine.body_lines(sl["body"])] if kind == "목록" else []
                        sl["kind"] = "차트"; sl["body"] = "\n".join([insight.chart_body(cats, ser, arg)] + memo + keep); ok += 1
                elif op == "cut":
                    ok += bool(summarize.can_cut(sl, arg) and summarize.cut_rule(sl, arg))
                elif op == "restore":
                    ok += bool("_full" in sl and (summarize.restore(sl) or True))
                elif op == "split":
                    parts = next((new for nm, _, new in fixes.options(sl) if nm == "두 장으로 나누기"), None)
                    if parts and len(parts) == 2:
                        self.slides[r:r + 1] = [dict(x) for x in parts]; ok += 1
                elif op == "hide":
                    sl["_hide"] = True; ok += 1
                elif op == "unhide":
                    ok += bool(sl.pop("_hide", None))
                elif op == "delete":
                    if len(self.slides) > 1:
                        self.slides.remove(sl); ok += 1
                elif op == "dup":
                    c = copy.deepcopy(sl); c.pop("_id", None); self.slides.insert(r + 1, c); ok += 1
                elif op == "move":
                    self.slides.remove(sl); to = {"first": 1 if self.slides and self.slides[0].get("kind") == "표지" else 0, "last": len(self.slides) - (1 if self.slides and self.slides[-1].get("kind") == "맺음" else 0),
                                                 "up": max(0, r - 1), "down": min(len(self.slides), r + 1)}[arg]
                    self.slides.insert(to, sl); ok += to != r
                elif op == "title":
                    sl["title"] = arg; ok += 1
                elif op == "tone":
                    ok += bool(speak.retone(sl, arg))
                elif op == "mark":
                    wrap, word = arg; before = sl["body"]
                    sl["body"] = "\n".join(l if engine.MEMO.match(l) or f"{wrap}{word}{wrap}" in l else l.replace(word, f"{wrap}{word}{wrap}") for l in sl["body"].split("\n"))
                    if word in sl.get("title", "") and f"{wrap}{word}{wrap}" not in sl["title"] and before == sl["body"]:
                        sl["title"] = sl["title"].replace(word, f"{wrap}{word}{wrap}")
                    ok += before != sl["body"] or f"{wrap}{word}{wrap}" in sl.get("title", "")
            (done if ok else fail).append(self.say_line((tg, op, arg, clause)) if ok else clause + "  (그 장에는 할 수 없는 일입니다)")
        if not done:
            self.undo.pop()
        self.ledger = self.ledger or lineage.snapshot(self.slides)
        self.refresh_list(min(max(acts[0][0][0], 0), len(self.slides) - 1)); self.rebuild(); self.touch()
        msg = ("한 일: " + " / ".join(done) if done else "한 일이 없습니다.") + ("   · 못 한 대목: " + " / ".join(fail) if fail else "") + ("   [되돌리기]로 돌아갑니다." if done else "")
        self.statusBar().showMessage(msg)
        if fail and not quiet:
            QMessageBox.information(self, APP, msg.replace("   · ", "\n\n").replace("   [", "\n\n["))
        return done, fail

    def reshape(self, sl, kind, shape):
        """그 장을 다른 모양으로 바꾼다. 내용이 빠지면 바꾸지 않는다. → 바꿨는지"""
        if sl.get("kind") not in ("목록", "2단 카드", "절차", "일정", "숫자") or kind == "표":
            return False
        new = fixes._shape(sl, shape if kind == "목록" else ""); new["kind"] = kind
        words = [w for l in engine.body_lines(sl.get("body", "")) for w in (self.squeeze(x) for x in engine.strip_mark(l).split()) if len(w) >= 2]
        try:
            got = self.shown_text([new])
        except Exception:
            return False
        if not all(w in got for w in words):
            return False
        sl["kind"] = new["kind"]; sl["body"] = new["body"]
        return True

    def pull_edits(self, path="", quiet=False):
        """왕복 편집: 파워포인트에서 고친 PPT를 읽어, 바뀐 곳을 지금 다듬는 내용에 반영한다. → 반영한 변경 수"""
        if not path:
            if not self.need_slides():
                return 0
            path, _ = QFileDialog.getOpenFileName(self, "파워포인트에서 고친 PPT 고르기", os.path.dirname(self.last_ppt) if self.last_ppt else self.cfg.get("out", ""), "파워포인트 (*.pptx)")
        if not path:
            return 0
        try:
            found = roundtrip.read(path); chs = roundtrip.changes(self.slides, self.pages, found)
        except Exception as e:
            if not quiet:
                QMessageBox.warning(self, APP, f"그 파일을 읽지 못했습니다.\n\n{e}")
            return 0
        use = [c for c in chs if c["kind"] not in ("skip", "gone")]; skip = [c for c in chs if c["kind"] == "skip"]; gone = [c for c in chs if c["kind"] == "gone"]
        if not chs:
            if not quiet:
                QMessageBox.information(self, APP, "파워포인트에서 고친 곳을 찾지 못했습니다.\n\n(글과 표만 견줍니다. 색 · 위치 · 그림 · 그래프의 숫자를 고친 것은 찾지 못합니다)")
            return 0
        name = {"title": "제목", "line": "문장", "add": "새 줄", "drop": "지운 줄", "table": "표", "new": "새 장"}
        lines = [f"· {c['slide'] + 1:02d}장 {name[c['kind']]}: " + (f"{str(c.get('old', ''))[:22]} → {str(c.get('new', ''))[:26]}" if c["kind"] in ("title", "line", "table") else str(c.get("new") or c.get("old") or c.get("title", ""))[:44]) for c in use[:10]]
        text = f"파워포인트에서 고친 곳 {len(use)}군데를 찾았습니다.\n\n" + "\n".join(lines) + (f"\n… 외 {len(use) - 10}군데" if len(use) > 10 else "")
        if gone:
            text += f"\n\n파워포인트에서 지운 장: {', '.join(c['old'][:12] for c in gone[:5])}  (여기서는 지우지 않았습니다. 필요하면 직접 지워 주세요)"
        if skip:
            text += f"\n\n자리를 찾지 못해 반영하지 못한 글 {len(skip)}군데: " + " / ".join(str(c.get("new", ""))[:18] for c in skip[:4])
        if not use:
            if not quiet:
                QMessageBox.information(self, APP, text)
            return 0
        if not self.replaying and QMessageBox.question(self, APP, text + "\n\n지금 다듬는 내용에 반영할까요?") != QMessageBox.Yes:
            return 0
        self.snap(); self.slides = roundtrip.apply(self.slides, use)
        self.refresh_list(use[0]["slide"] if use[0]["slide"] >= 0 else 0); self.rebuild(); self.touch()
        moved = len(lineage.changes(self.slides, self.ledger)) if self.ledger else 0
        self.statusBar().showMessage(f"파워포인트에서 고친 {len(use)}군데를 반영했습니다. (목록의 '갱신' · '새로' 표시)" + (f"  표의 숫자 {moved}개가 바뀌었습니다. [숫자 따라 고치기]로 다른 장도 맞추세요." if moved else ""))
        return len(use)

    SAFE_FONTS = {"맑은 고딕", "Malgun Gothic", "굴림", "굴림체", "돋움", "돋움체", "바탕", "바탕체", "궁서", "궁서체", "Arial", "Calibri", "Times New Roman", "Tahoma", "Verdana"}

    def preflight_items(self):
        """저장 전 검증 → [("ok" | "warn" | "info", 항목, 설명)]"""
        out = []; fams = set(QFontDatabase.families())
        used = list(dict.fromkeys(f for f in (self.opt.get("font"), self.opt.get("title_font"), self.opt.get("sub_font")) if f))
        gone = [f for f in used if f not in fams]; rare = [f for f in used if f in fams and f not in self.SAFE_FONTS]
        if gone:
            out.append(("warn", "이 PC에 없는 글꼴", f"{', '.join(gone)} — 다른 글꼴로 바뀌어 보입니다. [일괄 설정]에서 글꼴을 바꾸세요."))
        if rare:
            out.append(("warn", "다른 PC에 없을 수 있는 글꼴", f"{', '.join(rare)} — 발표할 PC에 이 글꼴이 없으면 다른 글꼴로 바뀌어 줄이 넘칠 수 있습니다. 발표 PC에 글꼴을 깔거나 PDF도 함께 가져가세요."))
        if not gone and not rare:
            out.append(("ok", "글꼴", f"{', '.join(used) or '기본 글꼴'} — 윈도우에 기본으로 들어 있는 글꼴입니다."))
        issues = {i: [m for m in ms if not m.startswith("개인정보")] for i, ms in self.check().items()}; issues = {i: ms for i, ms in issues.items() if ms}
        out.append(("warn", "넘치거나 손볼 장", f"{len(issues)}장 — " + ", ".join(f"{i + 1}장" for i in sorted(issues)[:10]) + "  ([모두 알아서 고치기])") if issues else ("ok", "넘치는 장", "없습니다."))
        if self.cfg.get("room", {}).get("on"):
            need = self.need_pt(); low = sorted({idx + 1 for idx, pg in self.pages if 0 <= idx < len(self.slides) and self.slides[idx].get("kind") not in ("표지", "간지", "맺음") and (self.page_main(pg) or 99) < need * 0.8})
            out.append(("warn", "뒷자리에서 작은 글자", f"{len(low)}장 — " + ", ".join(f"{n}장" for n in low[:10]) + f"  (기준 {need:.0f}pt)") if low else ("ok", "글자 크기", f"맨 뒷자리 기준({need:.0f}pt)에 맞습니다."))
        pv = privacy.scan(self.slides)
        out.append(("warn", "개인정보", f"{sum(len(v) for v in pv.values())}곳 — 이름 · 번호로 보이는 내용이 있습니다. ([환자 이름을 가명으로])") if pv else ("ok", "개인정보", "이름 · 번호 꼴을 찾지 못했습니다."))
        moved = len(lineage.changes(self.slides, self.ledger)) if self.ledger else 0
        if moved:
            out.append(("warn", "바뀐 원본 숫자", f"{moved}개 — 표 · 차트의 숫자가 바뀌었습니다. 옮겨 쓴 다른 장도 고쳐야 합니다. ([숫자 따라 고치기])"))
        nc = evidence.number_check(self.slides, self.split_text or self.src.toPlainText())
        ex = [(r["slide"], r["extra"]) for r in nc if r["extra"]]; ms = [(r["slide"], r["missing"]) for r in nc if r["missing"]]
        if ex:
            out.append(("warn", "원문에 없는 숫자", " / ".join(f"{i + 1}장 {', '.join(v[:3])}" for i, v in ex[:5]) + "  (직접 넣은 숫자면 출처를 준비하세요)"))
        if ms:
            out.append(("warn", "원문에서 빠진 숫자", " / ".join(f"{i + 1}장 {', '.join(v[:3])}" for i, v in ms[:5]) + "  (일부러 뺐다면 그대로 두세요)"))
        if not ex and not ms:
            out.append(("ok", "숫자의 근거", "슬라이드의 숫자가 원문과 맞습니다."))
        bad = [(i, w) for i, sl in enumerate(self.slides) for w in self.cfg.get("banned", []) if w and w in engine.plain(sl.get("title", "") + "\n" + "\n".join(engine.body_lines(sl.get("body", ""))))]
        if bad:
            out.append(("warn", "쓰지 않기로 한 말", " / ".join(f"{i + 1}장 '{w}'" for i, w in bad[:8])))
        lost = []
        for i, sl in enumerate(self.slides):
            for p_ in engine.picture_paths(engine.body_lines(sl.get("body", "")))[0]:
                if p_ and not os.path.exists(p_):
                    lost.append(f"{i + 1}장 그림")
            for k in ("_xl", "_xl_dash"):
                if sl.get(k) and not os.path.exists(sl[k]):
                    lost.append(f"{i + 1}장 엑셀")
        if lost:
            out.append(("warn", "찾을 수 없는 파일", ", ".join(lost[:8]) + " — 파일을 옮기거나 지운 것 같습니다."))
        hid = sum(1 for x in self.slides if x.get("_hide"))
        if hid:
            out.append(("info", "숨긴 장", f"{hid}장 — 슬라이드 쇼에서는 건너뜁니다."))
        out.append(("info", "분량", f"{len(self.pages)}쪽 · 발표 약 {self.talk_minutes()}분 · 화면 비율 {self.opt.get('ratio', '16:9')}"))
        return out

    def preflight(self):
        if not self.need_slides():
            return None
        items = self.preflight_items(); warn = sum(1 for lv, _, _ in items if lv == "warn")
        sign = {"ok": "✓", "warn": "!", "info": "·"}
        text = (f"저장 전에 확인할 것이 {warn}가지 있습니다." if warn else "걸리는 것이 없습니다. 저장해도 좋습니다.") + "\n\n" + "\n".join(f"{sign[lv]}  {t}: {d}" for lv, t, d in sorted(items, key=lambda x: {"warn": 0, "ok": 1, "info": 2}[x[0]]))
        QMessageBox.information(self, APP, text)
        return items

    def set_banned(self):
        text, ok = QInputDialog.getText(self, "쓰지 않을 말 정하기", "기관에서 쓰지 않기로 한 말을 쉼표로 나눠 적어 주세요.\n저장 전 검증에서 이 말이 든 장을 알려 줍니다. (비우면 검사하지 않습니다)", text=", ".join(self.cfg.get("banned", [])))
        if ok:
            self.cfg["banned"] = [w.strip() for w in re.split(r"[,，]", text) if w.strip()]; save_json("config.json", self.cfg)
            self.statusBar().showMessage(f"쓰지 않을 말 {len(self.cfg['banned'])}개를 간직했습니다.")
        return self.cfg.get("banned", [])

    def slide_versions(self):
        """이 장만 예전 모습으로: 이번에 프로그램을 켠 뒤 이 장이 거쳐 온 모습을 그림으로 보여 주고, 고르면 이 장만 되돌린다."""
        r = self.cur()
        if r < 0:
            return None
        sl = self.slides[r]; sid = sl.get("_id"); now = (sl.get("kind"), sl.get("title"), sl.get("body")); seen = {now}; olds = []
        for snap_ in reversed(self.undo):
            for x in snap_:
                if sid and x.get("_id") == sid:
                    key = (x.get("kind"), x.get("title"), x.get("body"))
                    if key not in seen:
                        seen.add(key); olds.append(x)
        if not olds:
            QMessageBox.information(self, APP, "이 장은 되돌릴 예전 모습이 없습니다.\n\n(프로그램을 켠 뒤에 고친 것만 기억합니다. 껐다 켜면 예전 모습은 사라집니다)"); return None
        opts = [("지금 모습", "바꾸지 않습니다.", [strip_meta(sl)])] + [(f"{k + 1}번 전 모습", "이 장만 이 모습으로 되돌립니다. 다른 장은 그대로 둡니다.", [strip_meta(x)]) for k, x in enumerate(olds[:5])]
        d = ChoiceDialog(self, "이 장만 예전 모습으로", "이 장이 거쳐 온 모습입니다. 고르면 이 장만 되돌리고 다른 장은 그대로 둡니다.", opts, self.theme())
        if d.exec() == QDialog.Accepted and d.choice > 0:
            self.snap(); old = copy.deepcopy(olds[d.choice - 1]); self.slides[r] = old
            self.refresh_list(r); self.rebuild(); self.touch(); self.statusBar().showMessage("이 장만 예전 모습으로 되돌렸습니다.")
            return old
        return None

    LOCK_KEYS = ("font", "title_font", "sub_font", "primary", "accent", "footer", "logo", "marker")

    def lock_settings(self, d):
        """기관 서식으로 잠겨 있으면 설정 창의 글꼴 · 색 · 소속 · 로고 칸을 막는다."""
        if not getattr(self, "lock", None):
            return False
        for wd in (d.font, d.t_font, d.s_font, d.same, d.c1, d.c2, d.logo, d.footer, d.mark):
            wd.setEnabled(False); wd.setToolTip(f"기관 서식('{self.lock['design']}')으로 잠겨 있어 바꿀 수 없습니다.\n풀려면 [도구] → 더 적게 누르기 → 기관 서식으로 잠그기 / 풀기")
        d.setWindowTitle(d.windowTitle() + "  -  기관 서식으로 잠김")
        return True

    def lock_paths(self):
        base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
        return [os.path.join(base, "기관 서식.json"), os.path.join(data_dir(), "기관 서식.json")]

    def load_lock(self):
        """프로그램 폴더나 내 자료 폴더에 '기관 서식.json'이 있으면 그 서식으로 묶는다."""
        self.lock = None
        for p_ in self.lock_paths():
            try:
                v = json.load(open(p_, encoding="utf-8"))
                if isinstance(v, dict) and v.get("design"):
                    self.lock = v; break
            except Exception:
                continue
        if self.lock:
            i = next((k for k, t in enumerate(engine.THEMES) if t["name"] == self.lock["design"]), None)
            if i is None:
                self.lock = None; return None
            for k in self.LOCK_KEYS:
                if k in self.lock.get("opt", {}):
                    self.opt[k] = self.lock["opt"][k]
            engine.set_opt(self.opt); self.designs.blockSignals(True); self.designs.setCurrentRow(i); self.designs.blockSignals(False); self.last_design = i
        return self.lock

    def toggle_lock(self):
        if getattr(self, "lock", None):
            if QMessageBox.question(self, APP, f"지금 '{self.lock['design']}' 서식으로 잠겨 있습니다. 잠금을 풀까요?\n\n(이 PC의 '기관 서식.json'을 지웁니다. 프로그램 폴더에 든 파일은 지울 권한이 없으면 남을 수 있습니다)") != QMessageBox.Yes:
                return self.lock
            for p_ in self.lock_paths():
                try:
                    os.remove(p_)
                except OSError:
                    pass
            self.load_lock(); self.statusBar().showMessage("기관 서식 잠금을 풀었습니다." if not self.lock else "프로그램 폴더의 '기관 서식.json'을 지우지 못해 잠금이 남아 있습니다. 그 파일을 직접 지워 주세요.")
            return self.lock
        t = self.theme()
        if t.get("user"):
            QMessageBox.information(self, APP, "따온 서식은 이 PC에만 있어서 기관 서식으로 묶을 수 없습니다.\n처음부터 들어 있는 서식(예: 병원 보고)을 고른 뒤 다시 눌러 주세요."); return None
        if QMessageBox.question(self, APP, f"지금 서식 '{t['name']}'과 글꼴 · 색 · 소속 · 로고를 기관 서식으로 잠글까요?\n\n잠근 동안에는 서식과 글꼴 · 색 · 소속 · 로고를 바꿀 수 없고 내용만 바꿉니다.\n만들어지는 '기관 서식.json'을 프로그램 폴더(실행 파일 옆)에 넣어 나눠 주면 직원 모두 같은 서식으로 묶입니다.") != QMessageBox.Yes:
            return None
        rules = dict(design=t["name"], opt={k: self.opt.get(k, "") for k in self.LOCK_KEYS}, made=time.strftime("%Y-%m-%d"))
        path = self.lock_paths()[1]
        json.dump(rules, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        self.load_lock(); self.statusBar().showMessage(f"기관 서식으로 잠갔습니다. 나눠 줄 파일: {path}")
        return self.lock

    # ── 5.6: 숫자 계보 · 근거 추적 · 일관 가명 · 발표 실측 되먹임 · 발표 환경 재조판
    def follow_numbers(self, quiet=False):
        """숫자 따라 고치기: 원본(표 · 차트)의 숫자가 바뀐 것을 찾아, 옮겨 쓴 곳까지 한 번에 고친다. → 결과 dict 또는 None"""
        if not self.need_slides():
            return None
        self.snap(); xl = 0
        for sl in self.slides:                              # 엑셀과 묶인 표는 엑셀부터 다시 읽는다
            if sl.get("_xl") and os.path.exists(sl["_xl"]):
                try:
                    before = sl["body"]; self.set_rows(sl, grid_from_file(sl["_xl"])); xl += sl["body"] != before
                except Exception:
                    pass
        if not self.ledger:
            self.ledger = lineage.snapshot(self.slides)
        chs = lineage.changes(self.slides, self.ledger)
        if not chs:
            self.undo.pop()
            if not quiet:
                QMessageBox.information(self, APP, f"원본 숫자가 바뀐 곳이 없습니다.\n\n지금 기억하고 있는 원본 숫자는 {len(self.ledger)}개입니다. 표나 차트의 숫자를 고친 뒤 다시 누르면,\n그 숫자를 옮겨 쓴 다른 장 · 그래프 · 해석 문장 · 제목까지 한 번에 따라 고칩니다.")
            return dict(fixed=[], differ=[], redone=0, titles=0, changed=[])
        rep_ = lineage.propagate(self.slides, chs); rep_["changed"] = chs
        if any(x.get("_sum") for x in self.slides):
            keep = self.replaying; self.replaying = True
            try:
                self.make_summary(); self.undo.pop()
            finally:
                self.replaying = keep
        for j in {j for j, *_ in rep_["fixed"]}:
            self.slides[j]["_mark"] = "갱신"
        self.ledger = lineage.snapshot(self.slides)
        self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        if not quiet:
            show = lambda v, u: numcheck.show(v, u)
            lines = [f"· {c['title'][:12]} · {c['row']}{' ' + c['col'] if c['col'] else ''}:  {show(c['old'], c['unit'])} → {show(c['new'], c['unit'])}" for c in chs[:8]]
            where = sorted({j + 1 for j, *_ in rep_["fixed"]})
            msg = f"원본 숫자 {len(chs)}개가 바뀌었습니다.\n\n" + "\n".join(lines) + (f"\n… 외 {len(chs) - 8}개" if len(chs) > 8 else "")
            msg += f"\n\n따라 고친 곳: {len(rep_['fixed'])}군데" + (f"  ({', '.join(f'{n}장' for n in where[:10])})" if where else "")
            msg += f"\n다시 쓴 해석: {rep_['redone']}장 · 다시 쓴 결론형 제목: {rep_['titles']}개" + (f" · 엑셀에서 다시 읽은 표: {xl}장" if xl else "")
            if rep_["differ"]:
                msg += "\n\n원본과 다른 숫자가 적힌 곳 (고치지 않았습니다. 확인해 주세요)\n" + "\n".join(f"· {j + 1:02d}장  {t[:40]}" for j, t in rep_["differ"][:6])
            QMessageBox.information(self, APP, msg + "\n\n[되돌리기]로 돌아갈 수 있습니다.")
        return rep_

    def trace_evidence(self, mode=None):
        """근거 추적. mode: 'memo'(메모에 달기) · 'docx'(대조표 저장) · 'clear'(단 것 지우기)"""
        if not self.need_slides():
            return None
        for sl in self.slides:
            evidence.clear(sl)
        rows = evidence.trace(self.slides, self.split_text or self.src.toPlainText())
        counts = {st: sum(1 for r in rows if r["state"] == st) for st in evidence.STATES}
        if mode is None:
            none = [r for r in rows if r["state"] == evidence.STATES[3]]
            text = "슬라이드의 문장 " + str(len(rows)) + "개를 원문과 맞춰 봤습니다.\n\n" + "\n".join(f"· {k}: {v}개" for k, v in counts.items())
            if none:
                text += "\n\n원문에서 찾지 못한 문장\n" + "\n".join(f"· {r['slide'] + 1:02d}장  {r['text'][:44]}" for r in none[:6]) + (f"\n… 외 {len(none) - 6}개" if len(none) > 6 else "")
            box = QMessageBox(QMessageBox.Question, APP, text, parent=self)
            b1 = box.addButton("발표자 메모에 근거 달기", QMessageBox.AcceptRole); b2 = box.addButton("근거 대조표 저장 (워드)", QMessageBox.AcceptRole)
            b3 = box.addButton("달아 둔 근거 지우기", QMessageBox.DestructiveRole); box.addButton("닫기", QMessageBox.RejectRole); box.exec()
            mode = {b1: "memo", b2: "docx", b3: "clear"}.get(box.clickedButton())
        if mode == "memo":
            self.snap(); n = evidence.annotate(self.slides, rows)
            self.statusBar().showMessage(f"{n}장의 발표자 메모에 근거를 달았습니다. 원문에 없는 문장 {counts[evidence.STATES[3]]}개는 '[근거 없음]'으로 표시했습니다.")
        elif mode == "docx":
            path = self.export_path("근거 대조표 저장", " 근거 대조표.docx", "워드 (*.docx)")
            if path:
                try:
                    evidence.to_docx(path, self.slides, rows, self.safe_name()); self.statusBar().showMessage(f"근거 대조표를 만들었습니다: {path}")
                except Exception as e:
                    QMessageBox.warning(self, APP, f"근거 대조표를 만들지 못했습니다.\n\n{e}")
        elif mode == "clear":
            self.snap(); self.statusBar().showMessage("달아 둔 근거 메모를 지웠습니다.")
        if mode in ("memo", "clear"):
            self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        return rows

    def alias_path(self):
        d = os.path.join(data_dir(), "가명 대응표"); os.makedirs(d, exist_ok=True)
        return os.path.join(d, self.safe_name() + ".json")

    def pseudonymize(self, extra=None, quiet=False):
        """환자 이름과 등록번호를, 같은 사람은 같은 가명으로 바꾼다. 대응표는 이 PC에만 둔다. → 대응표"""
        if not self.need_slides():
            return None
        known = load_json(os.path.join("가명 대응표", self.safe_name() + ".json"), {}) if os.path.exists(self.alias_path()) else {}
        if extra is None:
            found = privacy.people(self.slides)
            text, ok = QInputDialog.getText(self, "환자 이름을 가명으로", f"알아본 이름: {', '.join(n for _, n in found) or '없음'}\n\n프로그램은 '환자명: 홍길동', '홍길동(남/54세)'처럼 적힌 이름만 알아봅니다.\n더 바꿀 이름이 있으면 쉼표로 나눠 적어 주세요. (없으면 비워 두고 확인)")
            if not ok:
                return None
            extra = [x for x in re.split(r"[,，\s]+", text) if x.strip()]
        table = privacy.alias_table(self.slides, extra, known)
        used = {k: v for k, v in table.items() if any(k in (x.get("title", "") + x.get("body", "")) for x in self.slides)}
        if not used:
            if not quiet:
                QMessageBox.information(self, APP, "가명으로 바꿀 이름이나 등록번호를 찾지 못했습니다.")
            return {}
        self.snap(); n = privacy.pseudonymize(self.slides, table)
        src = self.src.toPlainText(); holder = [dict(title="", body=src), dict(title="", body=self.split_text)]; privacy.pseudonymize(holder, table)
        self.loading = True; self.src.setPlainText(holder[0]["body"]); self.loading = False; self.split_text = holder[1]["body"]
        fl = [dict(title="", body=json.dumps(self.followups, ensure_ascii=False))]; privacy.pseudonymize(fl, table); self.followups = json.loads(fl[0]["body"])
        try:
            json.dump(table, open(self.alias_path(), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass
        self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        if not quiet:
            lines = "\n".join(f"· {k[0]}{'○' * (len(k) - 1) if not k.isdigit() else '*' * (len(k) - 1)}  →  {v}" for k, v in list(used.items())[:10])
            QMessageBox.information(self, APP, f"{len(used)}명(건)을 가명으로 바꿨습니다. 모두 {n}곳.\n\n{lines}\n\n같은 사람은 모든 장에서 같은 가명입니다. 왼쪽 원문 칸도 함께 바꿨습니다.\n"
                                               f"대응표(실제 이름 ↔ 가명)는 이 PC에만 있고 PPT에는 들어가지 않습니다.\n{self.alias_path()}\n\n이름 꼴이 아닌 식별 정보(주소 · 병실 · 날짜 조합 등)는 직접 확인해 주세요.")
        return used

    def record_talk(self, d):
        """발표 화면에서 잰 것을 장의 성격별로 적어 둔다."""
        try:
            d.stamp()
        except Exception:
            pass
        if sum(d.spent) < 20:                               # 넘겨 보기만 한 것은 배우지 않는다
            return 0
        asked = {n.get("slide") for n in d.notes if "질문" in str(n.get("kind", ""))}
        rows, seen = [], {}
        for j, (idx, pg) in enumerate(d.pages):
            if not (0 <= idx < len(self.slides)) or self.slides[idx].get("kind") in ("표지", "간지", "맺음") or getattr(pg, "appendix", False):
                continue
            r = seen.setdefault(idx, dict(role=feedback.role_of(self.slides[idx]), plan=0.0, spent=0.0, skipped=True, asked=(idx + 1) in asked))
            r["plan"] += d.plan[j] if j < len(d.plan) else 0; r["spent"] += d.spent[j]; r["skipped"] = r["skipped"] and (j in d.skipped or d.spent[j] < 1.5)
        rows = list(seen.values()); n = self.talks.record(rows)
        ROLE_PACE.clear(); ROLE_PACE.update(self.talks.paces())
        if n:
            self.statusBar().showMessage(f"이번 발표에서 장의 성격 {n}가지를 배웠습니다. 다음 자료에서 [도구] → 발표 → 지난 발표에서 배운 대로 맞추기로 씁니다.")
        return n

    def apply_learned(self, quiet=False):
        """지난 발표에서 배운 것을 지금 자료에 미리 반영한다. → dict(cut=줄인 장, ask=준비 메모를 단 장)"""
        if not self.need_slides():
            return None
        L = self.talks.learned()
        if not L:
            if not quiet:
                QMessageBox.information(self, APP, "아직 배운 것이 없습니다.\n\n[도구] → 발표 → 발표 화면으로 발표(또는 연습)를 한 번 하면, 쪽마다 걸린 시간 · 건너뛴 쪽 · 질문이 나온 쪽을\n장의 성격(배경 · 현황 · 문제 · 방안 · 일정 · 효과 등)별로 기억합니다.")
            return dict(cut=[], ask=[])
        skip = {r for r, v in L.items() if v["skip"] >= 0.5}; ask = {r for r, v in L.items() if v["ask"] >= 0.3}
        lines = [f"· {r}: 발표 {v['n']}번" + (f" · 어림보다 {v['pace']:.1f}배 걸림" if abs(v["pace"] - 1) >= 0.15 else "") + (f" · {v['skip'] * 100:.0f}% 건너뜀" if v["skip"] else "") + (f" · {v['ask'] * 100:.0f}% 질문 나옴" if v["ask"] else "") for r, v in L.items()]
        if not quiet and QMessageBox.question(self, APP, "지난 발표에서 배운 것\n\n" + "\n".join(lines[:12]) + "\n\n지금 자료에 반영할까요?\n· 자주 건너뛴 성격의 장 → 장마다 3줄로 줄임 (줄인 줄은 메모로)\n· 질문이 나왔던 성격의 장 → 준비 메모와 예상 질문을 붙임\n· 발표 시간 어림은 이미 성격별 빠르기로 셈하고 있습니다.") != QMessageBox.Yes:
            return None
        self.snap(); cut, asked = [], []
        TAGQ = "메모: [예상 질문] "
        for i, sl in enumerate(self.slides):
            if sl.get("kind") in ("표지", "간지", "맺음"):
                continue
            role = feedback.role_of(sl)
            if role in skip and summarize.can_cut(sl, 3) and summarize.cut_rule(sl, 3):
                cut.append(i)
            if role in ask and not any(l.startswith(TAGQ + "지난 발표") for l in sl.get("body", "").splitlines()):
                sl["body"] = sl.get("body", "").rstrip("\n") + f"\n{TAGQ}지난 발표에서 '{role}' 장에서 질문이 나왔습니다. 근거 숫자와 출처, 다음 조치를 미리 준비하세요."; asked.append(i)
        if asked:
            found = questions.find(self.slides)
            if found:
                self.slides = questions.apply(self.slides, found)
        if not cut and not asked:
            self.undo.pop()
        self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        self.statusBar().showMessage(f"배운 대로 맞췄습니다: 줄인 장 {len(cut)}장 · 질문 준비 메모 {len(asked)}장. 발표 시간 어림도 성격별 빠르기를 따릅니다.")
        return dict(cut=cut, ask=asked)

    def reflow(self, env=None):
        """발표 환경에 맞게 다시 짜기. env: dict(name, dist, screen, ratio, mono) → 한 일 목록"""
        if not self.need_slides():
            return None
        if env is None:
            d = EnvDialog(self)
            if d.exec() != QDialog.Accepted:
                return None
            env = d.value()
        self.snap(); did = []; keep_replay = self.replaying
        if env.get("name"):
            self.cfg.setdefault("envs", {})[env["name"]] = {k: env[k] for k in ("dist", "screen", "ratio", "mono")}; self.cfg["env_last"] = env["name"]
        self.cfg["room"] = dict(on=True, dist=env["dist"], screen=env["screen"], auto=False); save_json("config.json", self.cfg)
        if self.opt.get("ratio") != env["ratio"]:
            self.opt["ratio"] = env["ratio"]; did.append(f"화면 비율을 {env['ratio']}로 바꿈")
        if env.get("mono"):
            i = next((k for k, t in enumerate(engine.THEMES) if t["name"] == "흑백 굵은 글씨"), None)
            if i is not None and self.designs.currentRow() != i:
                self.designs.blockSignals(True); self.designs.setCurrentRow(i); self.designs.blockSignals(False); self.last_design = i; did.append("서식을 '흑백 굵은 글씨'로 바꿈")
            n = 0
            for sl in self.slides:
                if sl.get("kind") in ("차트", "대시보드"):
                    new = re.sub(r"^(\s*)\[(?:원|도넛)\]", r"\1[가로막대]", sl["body"], flags=re.M); new = re.sub(r"^(\s*)\[누적\]", r"\1[막대]", new, flags=re.M)
                    if new != sl["body"]:
                        sl["body"] = new; n += 1
            if n:
                did.append(f"색으로만 구분되는 그래프 {n}장을 막대로 바꿈")
        self.opt_changed()
        self.replaying = True
        try:
            was = self.opt["scale"]; self.fit_distance(quiet=True)
            if abs(self.opt["scale"] - was) > 0.001:
                did.append(f"글자 크기를 {round(was * 100)}% → {round(self.opt['scale'] * 100)}%로 맞춤")
            need = self.need_pt(); small = [n - 1 for n in self.small_tables(self.pages, need)]; charted = split2 = 0
            for i in sorted(set(small), reverse=True):
                sl = self.slides[i]
                if sl.get("kind") != "표":
                    continue
                rows = engine.parse_rows([l for l in engine.body_lines(sl.get("body", "")) if "|" in l or "\t" in l])
                memo = [l for l in sl["body"].splitlines() if engine.MEMO.match(l)]
                cats, ser, timed = insight.series_of(sl, other=True)
                if 2 <= len(cats) <= 10 and ser and len(ser) <= 3 and not env.get("keep_tables"):
                    kind, _ = insight.chart_type(cats, ser, timed)
                    if env.get("mono") and kind in ("도넛", "원", "누적"):
                        kind = "가로막대"
                    sl["kind"] = "차트"; sl["body"] = "\n".join([insight.chart_body(cats, ser, kind)] + memo + ["메모: [원문 표] " + " | ".join(r) for r in rows]); charted += 1
                elif rows and len(rows[0]) >= 4:
                    nc = len(rows[0]); mid = 1 + (nc - 1 + 1) // 2
                    a = [" | ".join(r[:mid]) for r in rows]; b = [" | ".join([r[0]] + r[mid:]) for r in rows if len(r) > mid or r is rows[0]]
                    t = sl.get("title", "")
                    self.slides[i:i + 1] = [dict(sl, title=f"{t} (1)", body="\n".join(a + memo)), dict(kind="표", title=f"{t} (2)", body="\n".join(b))]; split2 += 1
            if charted:
                did.append(f"뒷자리에서 읽기 어려운 표 {charted}장을 그래프로 바꿈 (원래 표는 발표자 메모에 둠)")
            if split2:
                did.append(f"칸이 많은 표 {split2}장을 두 장으로 나눔")
            self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
            left = [n for n in self.small_tables(self.pages, need) if self.slides[n - 1].get("kind") == "표"]
        finally:
            self.replaying = keep_replay
        if not did:
            did.append("바꿀 것이 없습니다. 지금 모습이 이 환경에 맞습니다.")
        if left:
            did.append(f"아직 글자가 작은 표: {', '.join(f'{n}장' for n in left[:8])}  (나누거나 그래프로 바꿀 수 없는 표입니다. 줄이나 칸을 줄여 주세요)")
        if not keep_replay:
            QMessageBox.information(self, APP, f"{(env.get('name') or '이 환경')}  ·  맨 뒷자리 {env['dist']:g}m · 화면 {env['screen']:g}m · {env['ratio']}" + (" · 흑백 인쇄" if env.get("mono") else "")
                                    + f"\n필요한 글자 크기: {need:.0f}pt 이상\n\n" + "\n".join("· " + x for x in did) + "\n\n[되돌리기]로 돌아갈 수 있습니다.")
        return did

    # ── 5.5: 길잡이 · 화면에 알맞은 글자 크기
    def open_coach(self):
        if not self.need_slides():
            return None
        if self.coach is not None:
            self.coach.close()
        self.coach = CoachDialog(self); self.coach.show(); self.coach.raise_()
        return self.coach

    def density(self, pages=None):
        """쪽마다 글(과 표 · 차트)이 화면에서 차지하는 비중(0~1). 표지 · 간지 · 맺음 · 부록 쪽은 뺀다. → [(쪽 번호, 비중)]"""
        pages = self.pages if pages is None else pages
        area = engine.canvas_w() * engine.H; out = []
        for n, (idx, pg) in enumerate(pages):
            if not (0 <= idx < len(self.slides)) or self.slides[idx].get("kind") in ("표지", "간지", "맺음") or getattr(pg, "appendix", False):
                continue
            ink = 0.0
            for o in pg.ops:
                if o["op"] == "text" and o.get("role") in ("", "sub") and o.get("size", 0) >= 12:
                    lh = o["size"] / 72 * 1.25
                    for l in o.get("lines", []):
                        if str(l).strip():
                            ink += lh * measure(engine.plain(str(l)), o.get("font") or engine.OPT["font"]) / 100 * o["size"] / 72
                elif o["op"] in ("table", "chart"):
                    ink += o["w"] * o["h"] * 0.5
            out.append((n, min(1.0, ink / area)))
        return out

    def size_advice(self):
        """글이 화면에서 차지하는 비중을 보고 본문 글자 크기 배율을 제안한다.
        → dict(now=지금 배율, pick=제안 배율, rows=[(배율, 쪽수, 평균 비중, 가장 빽빽한 쪽 비중)], base=보통 크기일 때 쪽수, crowded=가장 빽빽한 장 제목)"""
        keep = dict(engine.OPT); rows = []
        try:
            for sc in (0.9, 1.0, 1.06, 1.12, 1.18, 1.25, 1.32, 1.4):
                engine.set_opt(dict(self.opt, scale=sc)); pg = engine.build_pages(self.slides, self.theme()); d = [v for _, v in self.density(pg)]
                rows.append((sc, len(pg), sum(d) / len(d) if d else 0.0, max(d) if d else 0.0))
        finally:
            engine.set_opt(keep)
        base = min(n for sc, n, _, _ in rows if sc <= 1.0)
        ok = [r for r in rows if r[1] <= base and r[2] <= 0.15 and r[3] <= 0.24]      # 글자가 덮는 넓이 기준: 평균 15% · 가장 빽빽한 장 24%까지
        pick = max(ok, key=lambda r: r[0])[0] if ok else min((r for r in rows if r[1] <= base), key=lambda r: r[3])[0]
        cur = self.density(); worst = max(cur, key=lambda x: x[1]) if cur else None
        return dict(now=self.opt["scale"], pick=pick, rows=rows, base=base, mean=sum(v for _, v in cur) / len(cur) if cur else 0.0,
                    worst=worst[1] if worst else 0.0, crowded=self.slides[self.pages[worst[0]][0]].get("title", "") if worst else "", tight=not ok)

    def set_scale(self, sc):
        self.snap(); self.opt["scale"] = sc; self.opt_changed()
        self.statusBar().showMessage(f"본문 글자 크기를 {round(sc * 100)}%로 맞췄습니다. [일괄 설정]에서 언제든 바꿀 수 있습니다.")

    def size_text(self, a):
        pct = lambda v: f"{round(v * 100)}%"
        lines = [f"지금: 글자 크기 {pct(a['now'])} · 글이 화면의 평균 {pct(a['mean'])}, 가장 빽빽한 장('{a['crowded'][:14]}') {pct(a['worst'])}"]
        row = next(r for r in a["rows"] if r[0] == a["pick"])
        if abs(a["pick"] - a["now"]) < 0.001:
            lines.append("제안: 지금 크기가 알맞습니다.")
        else:
            lines.append(f"제안: {pct(a['pick'])}  → 평균 {pct(row[2])}, 가장 빽빽한 장 {pct(row[3])}, 모두 {row[1]}쪽 (쪽이 늘지 않는 가장 큰 크기)")
        if a["tight"]:
            lines.append("글이 많은 장이 있습니다. 글자를 줄이기보다 [내용 줄이기]나 [고칠 방법 보기]로 나누는 편이 좋습니다.")
        need = self.need_pt() if self.cfg.get("room", {}).get("on") else 0
        if need:
            lines.append(f"맨 뒷자리 기준으로는 본문이 {need:.0f}pt 이상이어야 합니다. 거리가 먼 곳이면 [거리에 맞춘 글자 크기]를 쓰세요.")
        return "\n".join(lines)

    def suggest_size(self):
        """화면에 알맞은 글자 크기 제안 → 적용한 배율 (그대로 두면 None)"""
        if not self.need_slides():
            return None
        a = self.size_advice(); text = self.size_text(a)
        table = "\n".join(f"· {round(sc * 100):>3}%   {n}쪽   평균 {round(m * 100)}%   가장 빽빽한 장 {round(w * 100)}%" + ("   ← 제안" if sc == a["pick"] else "") for sc, n, m, w in a["rows"])
        note = "\n\n(비중은 글자가 화면을 덮는 넓이입니다. 평균 10~15%일 때 읽기 좋고, 한 장이 24%를 넘으면 빽빽해 보입니다. 제안은 140%까지 합니다)"
        if abs(a["pick"] - a["now"]) < 0.001:
            QMessageBox.information(self, APP, text + "\n\n" + table + note); return None
        if QMessageBox.question(self, APP, text + "\n\n" + table + note + f"\n\n본문 글자 크기를 {round(a['pick'] * 100)}%로 바꿀까요?") != QMessageBox.Yes:
            return None
        self.set_scale(a["pick"]); return a["pick"]

    def coach_steps(self):
        m = self
        def look():
            kinds = {}
            for x in m.slides:
                kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
            issues = m.check(); n = len(issues); adv = m.chart_advice()
            text = f"모두 {len(m.slides)}장으로 나눴습니다.  (" + " · ".join(f"{k} {v}" for k, v in kinds.items()) + ")"
            if adv:
                text += f"\n그래프로 보여 주면 좋은 표가 {len(adv)}개 있습니다. 예) '{m.slides[adv[0][0]]['title'][:14]}' → {adv[0][1]} 그래프"
            graph = ("그래프 추천대로 넣기", lambda: m.auto_charts("add"), "숫자가 든 표 다음에 어울리는 그래프 장을 넣습니다.") if adv else ("표 · 차트 해석 넣기", lambda: m.add_insight("facts"), "표와 차트의 숫자를 읽어 해석 문장을 넣습니다.")
            if n:
                first = sorted(issues.items())[0]
                text += f"\n확인할 곳이 {n}장 있습니다. 예) {first[0] + 1:02d}장: {first[1][0][:60]}"
                return text, [("모두 알아서 고치기", lambda: m.auto_fix_all(quiet=True), "넘치는 장을 나누고 긴 문장을 다듬는 등, 프로그램이 고칠 수 있는 것을 한꺼번에 고칩니다."), graph]
            return text + "\n손볼 곳이 없습니다. 가운데 목록에서 장 제목이 그 장의 내용을 잘 말해 주는지만 훑어보세요.", \
                [("그대로 두고 다음으로", lambda: None, "바꾸지 않고 다음 단계로 갑니다."), graph]
        def order():
            opts = flow.suggestions(m.slides)
            now = " → ".join(x["title"][:8] for x in m.slides if x["kind"] not in ("표지", "맺음"))[:110]
            if not opts:
                return f"지금: {now}\n지금 순서가 자연스럽습니다. (또는 장 제목만으로는 역할을 짐작하지 못했습니다)", [("그대로 두고 다음으로", lambda: None, "순서를 바꾸지 않습니다.")]
            name, why, new = opts[0]
            def take():
                m.snap(); m.slides = list(new); m.ack_order = [id(x) for x in m.slides]; m.refresh_list(0); m.rebuild(); m.touch()
            text = f"지금: {now}\n제안 '{name}': " + " → ".join(x["title"][:8] for x in new if x["kind"] not in ("표지", "맺음"))[:110] + f"\n{why}"
            return text, [(f"'{name}'로 바꾸기", take, why), ("다른 순서도 보기", m.suggest_order, "차근차근 설명하는 순서와 결론부터 말하는 순서를 나란히 보여 줍니다.")]
        def amount():
            mins = m.talk_minutes(); want = m.cfg.get("talk", 10); body = [x for x in m.slides if x["kind"] == "목록"]
            long = sum(1 for x in body if len(engine.body_lines(x.get("body", ""))) > 6)
            text = f"지금 분량: {len(m.pages)}쪽 · 발표 약 {mins}분  (평소 발표 시간 {want}분)" + (f"\n7줄이 넘는 장이 {long}장 있습니다." if long else "")
            if mins > want:
                return text + f"\n{want}분에 맞추려면 내용을 접거나 줄여야 합니다. 줄인 내용은 발표자 메모에 남습니다.", \
                    [(f"{want}분에 맞추기", lambda: (m.snap(), m.fit_to(want)), "먼저 상세도를 낮추고, 그래도 넘치면 장마다 줄 수를 줄입니다."), ("다른 시간으로 맞추기", m.fit_time, "발표 시간을 직접 넣어 맞춥니다.")]
            return text + "\n시간 안에 들어옵니다.", [("그대로 두고 다음으로", lambda: None, "분량을 바꾸지 않습니다."), ("다른 시간으로 맞추기", m.fit_time, "발표 시간을 직접 넣어 맞춥니다.")]
        def style():
            r = m.opt.get("ratio", "16:9"); other = "4:3" if r == "16:9" else "16:9"
            def flip():
                m.opt["ratio"] = other; m.opt_changed()
            return (f"지금 서식: {m.theme()['name']}   ·   화면 비율: {r}\n발표하는 곳의 화면이 {other}이면 비율을 바꾸세요. 비율이 맞지 않으면 화면 양옆이나 위아래가 비어 보입니다.",
                    [("서식 견주어 고르기", m.compare_designs, "지금 장을 모든 서식으로 그려 나란히 보여 줍니다. 마음에 드는 것을 누르면 바뀝니다."),
                     (f"화면 비율을 {other}로 바꾸기", flip, "16:9는 요즘 모니터와 TV, 4:3은 옛 화면과 빔 프로젝터에 맞습니다.")])
        def size():
            a = m.size_advice(); text = m.size_text(a)
            if abs(a["pick"] - a["now"]) < 0.001:
                return text, [("그대로 두고 다음으로", lambda: None, "글자 크기를 바꾸지 않습니다."), ("거리로 맞추기", m.room_check, "맨 뒷자리까지의 거리를 넣어 필요한 글자 크기를 셈합니다.")]
            return text, [(f"글자 크기 {round(a['pick'] * 100)}%로 맞추기", lambda: m.set_scale(a["pick"]), "쪽이 늘지 않으면서 화면을 알맞게 채우는 크기입니다."),
                          ("거리로 맞추기", m.room_check, "맨 뒷자리까지의 거리를 넣어 필요한 글자 크기를 셈합니다.")]
        def final():
            n = len(m.check())
            try:
                nums = len(numcheck.find(m.slides))
            except Exception:
                nums = 0
            moved = len(lineage.changes(m.slides, m.ledger)) if m.ledger else 0
            if moved:
                return (f"표 · 차트의 원본 숫자 {moved}개가 처음과 달라졌습니다. 그 숫자를 옮겨 쓴 다른 장도 함께 고쳐야 합니다.",
                        [("숫자 따라 고치기", m.follow_numbers, "바뀐 원본 숫자를 옮겨 쓴 다른 장 · 그래프 · 해석 문장 · 제목까지 한 번에 고칩니다."), ("근거 추적", m.trace_evidence, "문장마다 원문 근거를 찾아 메모에 답니다.")])
            text = f"확인할 곳 {n}장 · 숫자가 어긋나 보이는 곳 {nums}건"
            if n:
                return text + "\n저장하기 전에 고쳐 두면 좋습니다.", [("모두 알아서 고치기", lambda: m.auto_fix_all(quiet=True), "프로그램이 고칠 수 있는 것을 한꺼번에 고칩니다."), ("맞춤법 점검", m.spell_check, "틀리기 쉬운 맞춤법과 띄어쓰기를 찾습니다.")]
            if nums:
                return text + "\n같은 항목의 숫자가 장마다 다르거나 합계가 맞지 않는 곳이 있습니다.", [("숫자 어긋남 살피기", m.show_numbers, "어긋난 숫자를 보여 줍니다."), ("맞춤법 점검", m.spell_check, "틀리기 쉬운 맞춤법과 띄어쓰기를 찾습니다.")]
            return text + "\n걸리는 곳이 없습니다.", [("그대로 두고 다음으로", lambda: None, "다음 단계로 갑니다."), ("맞춤법 점검", m.spell_check, "틀리기 쉬운 맞춤법과 띄어쓰기를 찾습니다.")]
        def keep():
            return (f"'{m.theme()['name']}' 서식 · {len(m.pages)}쪽 · 발표 약 {m.talk_minutes()}분으로 저장합니다.\n말할 내용은 발표자 메모에 들어 있습니다.",
                    [("PPT로 저장", m.save, "PPT 파일로 저장합니다."), ("한꺼번에 모두 만들기", m.save_bundle, "발표용 · 요약판 · 유인물 · 원고 · 요약 문서 · 한 장 요약본을 한 폴더에 만듭니다.")])
        return [
            dict(name="내용 살피기", suggest=look, why="한 장에는 한 가지 이야기만 담습니다. 장 제목만 읽어도 무슨 말인지 알 수 있어야 합니다.\n넣은 글을 프로그램이 장으로 나눴으니, 잘못 나뉜 곳이나 넘치는 장이 없는지 먼저 봅니다."),
            dict(name="순서 잡기", suggest=order, why="듣는 사람이 따라오기 쉬운 순서가 있습니다. 처음 듣는 사람에게는 배경 → 현황 → 문제 → 방안 → 일정 → 효과,\n윗분 보고에는 결론과 방안을 먼저 말하는 순서가 맞습니다."),
            dict(name="분량과 시간", suggest=amount, why="한 쪽에 1분 30초에서 2분쯤이 알맞습니다. 한 장에는 다섯 줄 안팎이 읽기 좋습니다.\n화면에는 핵심만 두고, 자세한 말은 발표자 메모로 옮겨 말로 풉니다."),
            dict(name="서식과 화면 비율", suggest=style, why="서식은 내용보다 튀지 않는 것이 좋습니다. 병원 보고에는 '병원 보고'나 차분한 색의 서식이 무난합니다.\n화면 비율은 발표하는 곳의 화면에 맞춥니다. 요즘 모니터와 TV는 16:9, 옛 빔 프로젝터는 4:3입니다."),
            dict(name="글자 크기", suggest=size, why="글자는 클수록 잘 보이지만, 글이 화면을 너무 많이 덮으면 빽빽해 보입니다.\n글자가 화면을 덮는 넓이가 평균 10~15%이고 쪽이 늘지 않는 가장 큰 크기가 알맞습니다. 먼 자리까지 보여야 하면 거리로 맞춥니다."),
            dict(name="마지막 점검", suggest=final, why="틀린 숫자 하나가 발표 전체의 믿음을 깎습니다. 장마다 숫자가 서로 맞는지, 넘치는 글이 없는지,\n환자 이름 같은 개인정보가 남아 있지 않은지 봅니다. 저장할 때 개인정보는 한 번 더 검사합니다."),
            dict(name="저장", suggest=keep, why="저장한 PPT는 파워포인트에서 그대로 열어 고칠 수 있습니다.\n미리 돌릴 자료가 필요하면 한 장 요약본이나 유인물을 함께 만듭니다."),
        ]

    def pick_purpose(self):
        d = PurposeDialog(self)
        if d.exec() == QDialog.Accepted and d.steps:
            self.run_recipe(d.steps, d.label)

    def fill_recipes(self):
        m = self.recipe_menu; m.clear()
        for name, (tip, steps) in RECIPES.items():
            a = m.addAction(name, lambda n=name, s=steps: self.run_recipe(s, n)); a.setToolTip(tip + "\n\n" + describe_steps(steps))
        m.addSeparator()
        last = self.cfg.get("last_trail")
        a = m.addAction("지난번처럼  (내 순서 되풀이)", self.repeat_last); a.setEnabled(bool(last))
        a.setToolTip(describe_steps(last) if last else "아직 간직한 순서가 없습니다. PPT를 한 번 저장하면 그때 쓴 순서를 기억합니다.")
        for name, steps in self.cfg.get("recipes", {}).items():
            a = m.addAction("내 순서: " + name, lambda n=name, s=steps: self.run_recipe(s, n)); a.setToolTip(describe_steps(steps))

    def repeat_last(self):
        last = self.cfg.get("last_trail")
        if not last:
            QMessageBox.information(self, APP, "아직 간직한 순서가 없습니다.\n\nPPT를 한 번 저장하면, 그때 쓴 도구 순서와 디자인 · 상세도를 기억합니다.")
            return
        self.run_recipe(last, "지난번처럼")

    def keep_recipe(self):
        steps = self.cfg.get("last_trail") if not self.trail else [x for x in self.trail if x[0] not in ("design", "detail")] + [["detail", self.opt.get("detail", 2)], ["design", self.designs.currentRow()], ["save"]]
        if not steps:
            QMessageBox.information(self, APP, "간직할 순서가 없습니다. 도구를 써서 PPT를 한 번 만든 뒤에 눌러 주세요."); return
        name, ok = QInputDialog.getText(self, "지금 순서를 이름 붙여 간직하기", "이 순서의 이름  (예: 월례 보고)\n\n" + describe_steps(steps))
        if ok and name.strip():
            self.cfg.setdefault("recipes", {})[name.strip()] = steps; save_json("config.json", self.cfg)
            self.statusBar().showMessage(f"'{name.strip()}' 순서를 [목적 고르기]에 넣었습니다.")

    def free_path(self, folder, name, ext=".pptx"):
        path = os.path.join(folder, name + ext); k = 2
        while os.path.exists(path) and path != self.last_ppt:
            path = os.path.join(folder, f"{name} {k}{ext}"); k += 1
        return path

    def quick_save(self):
        """묻지 않고 지난번 폴더에 바로 저장한다."""
        if not self.need_slides() or not self.privacy_gate():
            return ""
        folder = self.cfg.get("out", "")
        if not os.path.isdir(folder):
            return self.save()
        path = self.free_path(folder, self.safe_name())
        engine.set_opt(self.opt); learned = self.learn_commit(); self.busy(True)
        try:
            n = engine.save_with_template(self.slides, self.template, path) if self.template else engine.save_pptx(self.slides, self.theme(), path, state=self.state())
        except Exception as e:
            self.busy(False); QMessageBox.warning(self, APP, f"저장하지 못했습니다.\n\n{e}"); return ""
        self.busy(False); self.last_ppt = path; self.dirty = False
        self.bank.add_deck(os.path.basename(path), self.slides); self.keep_trail("save"); self.update_next()
        self.statusBar().showMessage(f"저장했습니다: {path}  ({n}장)" + learned + self.onepage_beside(path))
        if hasattr(os, "startfile"):
            os.startfile(path)
        return path

    def first_setup(self):
        d = SetupDialog(self)
        if d.exec() == QDialog.Accepted:
            self.cfg["talk"] = d.talk.value(); self.cfg["room"] = dict(on=d.on.isChecked(), dist=d.dist.value(), screen=d.screen.value(), auto=False)
            self.opt["footer"] = d.org.text().strip(); self.opt["font"] = d.font.currentFont().family()
            tf = "" if d.same.isChecked() else d.t_font.currentFont().family()
            self.opt["title_font"] = tf; self.opt["sub_font"] = tf; self.opt["ratio"] = d.ratio.currentData()
            save_json("기본설정.json", dict(load_json("기본설정.json", {}), footer=self.opt["footer"], font=self.opt["font"], title_font=tf, sub_font=tf, ratio=self.opt["ratio"]))
            self.opt_changed()
        self.cfg["setup"] = True; save_json("config.json", self.cfg)

    # 프로그램을 열지 않아도 되게: 보내기 · 지켜보는 폴더
    def make_file(self, path, out=None):
        """문서 하나를 묻지 않고 PPT로 만든다. 지금 다듬고 있는 작업은 건드리지 않는다. → (만든 파일, 장 수, 가린 개인정보 수)"""
        text, errors = outline.read_files([path])
        if errors or not text.strip():
            raise ValueError(errors[0] if errors else "내용이 없습니다")
        slides = outline.parse_outline(text); self.finalize(slides)
        self.auto_fix(slides); insight.apply(slides, facts=True, speech=True)
        masked = sum(len(v) for v in privacy.scan(slides).values())
        for x in slides:
            x["title"] = privacy.mask(x["title"]); x["body"] = privacy.mask(x["body"])
        out = out or self.free_path(os.path.dirname(path), os.path.splitext(os.path.basename(path))[0])
        engine.set_opt(self.opt)
        st = dict(version=VERSION, slides=slides, opt=self.opt, design=self.designs.currentRow(), template="", source=text)
        n = engine.save_pptx(slides, self.theme(), out, state=st)
        return out, n, masked

    def make_files(self, paths):
        """'보내기'나 --make로 받은 문서들을 바로 PPT로 만든다."""
        made, failed = [], []
        self.busy(True)
        for p in paths:
            try:
                made.append(self.make_file(p))
            except Exception as e:
                failed.append(f"{os.path.basename(p)}: {e}")
        self.busy(False)
        if made:
            st = engine.read_work(made[-1][0])
            if st:
                self.set_state(st); self.last_ppt = made[-1][0]; self.dirty = False; self.update_next()
            hid = sum(m for _, _, m in made)
            self.statusBar().showMessage(f"PPT {len(made)}개를 만들었습니다: {made[-1][0]}" + (f"  ·  개인정보로 보이는 내용 {hid}곳을 가렸습니다" if hid else ""))
            if hasattr(os, "startfile"):
                os.startfile(made[-1][0])
        if failed:
            QMessageBox.warning(self, APP, "만들지 못한 파일이 있습니다.\n\n" + "\n".join(failed))
        return made

    def sendto_path(self):
        base = os.environ.get("APPDATA", "")
        return os.path.join(base, "Microsoft", "Windows", "SendTo", "PPT 자동 만들기.lnk") if base else ""

    def toggle_sendto(self):
        link = self.sendto_path()
        if not link or not os.path.isdir(os.path.dirname(link)):
            QMessageBox.information(self, APP, "이 PC에서는 '보내기' 폴더를 찾지 못했습니다. (윈도우에서만 됩니다)"); return
        if os.path.exists(link):
            os.remove(link); QMessageBox.information(self, APP, "오른쪽 단추 '보내기'에서 뺐습니다."); return
        if not getattr(sys, "frozen", False):
            QMessageBox.information(self, APP, "실행 파일(PPT자동만들기.exe)로 켰을 때만 넣을 수 있습니다."); return
        q = lambda v: v.replace("'", "''")
        cmd = f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{q(link)}'); $s.TargetPath='{q(sys.executable)}'; $s.Arguments='--make'; $s.WorkingDirectory='{q(os.path.dirname(sys.executable))}'; $s.Save()"
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            pass
        if os.path.exists(link):
            QMessageBox.information(self, APP, "넣었습니다.\n\n탐색기에서 한글 · 워드 · PDF 문서를 오른쪽 단추로 누르고\n'보내기 → PPT 자동 만들기'를 고르면, 문서 옆에 PPT가 바로 만들어집니다.\n(윈도우 11에서는 '추가 옵션 표시'를 먼저 눌러야 '보내기'가 보입니다)\n\n프로그램 폴더를 옮기면 다시 넣어 주세요.")
        else:
            QMessageBox.warning(self, APP, "넣지 못했습니다. 병원 PC의 보안 설정으로 막혔을 수 있습니다.")

    def toggle_watch(self):
        cur = self.cfg.get("watch", "")
        if cur:
            self.watcher.removePaths(self.watcher.directories() or [cur]) if self.watcher.directories() else None
            self.cfg["watch"] = ""; save_json("config.json", self.cfg)
            QMessageBox.information(self, APP, f"지켜보기를 껐습니다.\n({cur})"); return
        folder = QFileDialog.getExistingDirectory(self, "지켜볼 폴더 고르기 - 여기에 문서를 넣으면 PPT가 만들어집니다", self.cfg.get("dir", ""))
        if not folder:
            return
        self.cfg["watch"] = folder; save_json("config.json", self.cfg)
        self.watch_done = {f for f in os.listdir(folder)}          # 이미 있던 파일은 만들지 않는다
        self.watcher.addPath(folder)
        QMessageBox.information(self, APP, f"이제 이 폴더에 한글 · 워드 · PDF · 글 파일을 넣으면 옆에 PPT가 만들어집니다.\n({folder})\n\n"
                                "· 이 프로그램이 켜져 있는 동안에만 동작합니다.\n· 개인정보로 보이는 내용은 가려서 만듭니다.\n· 끄려면 같은 메뉴를 한 번 더 누르세요.")

    def scan_watch(self):
        folder = self.cfg.get("watch", "")
        if not folder or not os.path.isdir(folder):
            return
        now = time.time(); made = []
        for f in sorted(os.listdir(folder)):
            p = os.path.join(folder, f)
            if f in self.watch_done or f.startswith("~$") or not f.lower().endswith(MAKE_EXT) or not os.path.isfile(p):
                continue
            if now - os.path.getmtime(p) < 2:                      # 아직 복사 중일 수 있다
                QTimer.singleShot(2500, self.scan_watch); continue
            self.watch_done.add(f)
            if os.path.exists(os.path.splitext(p)[0] + ".pptx"):
                continue
            try:
                out, n, hid = self.make_file(p, os.path.splitext(p)[0] + ".pptx"); made.append(os.path.basename(out)); self.watch_done.add(os.path.basename(out))
            except Exception as e:
                self.statusBar().showMessage(f"지켜보는 폴더: '{f}'을(를) PPT로 만들지 못했습니다. ({e})")
        if made:
            self.statusBar().showMessage(f"지켜보는 폴더: {', '.join(made)} 을(를) 만들었습니다.")
        return made

    # ── 4.5: 미리보기 색 · 논리 흐름 · 결론형 제목 · 두괄식 · 지난 보고 · 엑셀 새로 고침 · 원문 대조 · 줄임말 · 발표 화면
    def set_view_mode(self, mode):
        self.view_mode = mode
        for m, act in self.view_acts:
            act.setChecked(m == mode)
        self.show_page()
        if mode:
            bad = sorted({idx + 1 for idx, pg in self.pages if close_colors(pg, mode)})
            name = "흑백 인쇄" if mode == "gray" else "빨강 · 초록 구분이 어려운 눈"
            self.statusBar().showMessage(f"미리보기: {name}  ·  " + (f"차트 색이 서로 구분하기 어려운 장: {', '.join(map(str, bad))}  (디자인이나 차트 종류를 바꿔 보세요)" if bad else "차트 색은 구분됩니다.") + "  ·  저장되는 PPT의 색은 바뀌지 않습니다.")
        else:
            self.statusBar().showMessage("미리보기를 원래 색으로 돌렸습니다.")

    def check_flow(self):
        if not self.need_slides():
            return
        msgs, add = flow.check(self.slides)
        if not msgs:
            QMessageBox.information(self, APP, "빠진 고리를 찾지 못했습니다.\n\n(장 제목의 낱말로 배경 · 현황 · 문제 · 대책 · 일정 · 효과 · 결론을 짐작해 살폈습니다.\n제목이 3장 이상 이런 낱말을 담고 있어야 살필 수 있습니다)")
            return
        text = "장 제목으로 짐작한 흐름입니다.\n\n" + "\n".join("· " + m for m in msgs)
        if not add:
            QMessageBox.warning(self, APP, text); return
        box = QMessageBox(QMessageBox.Question, APP, text + "\n\n빠진 장의 틀(제목만 있는 빈 장)을 넣을까요?\n  " + ", ".join(flow.NAMES[r] for r, _ in add), QMessageBox.Yes | QMessageBox.No, self)
        box.button(QMessageBox.Yes).setText("빈 장 넣기"); box.button(QMessageBox.No).setText("닫기")
        if box.exec() == QMessageBox.Yes:
            self.snap(); self.slides = flow.add_missing(self.slides, add)
            self.refresh_list(next((i for i, x in enumerate(self.slides) if not x.get("body") and x.get("title") in flow.NAMES.values()), 0)); self.rebuild(); self.touch()
            self.statusBar().showMessage(f"빈 장 {len(add)}개를 넣었습니다. 내용을 채워 주세요. [되돌리기]로 되돌릴 수 있습니다.")

    def suggest_titles(self):
        if not self.need_slides():
            return
        found = [(i, insight.headline(sl)) for i, sl in enumerate(self.slides)]
        found = [(i, t) for i, t in found if t]
        if not found:
            QMessageBox.information(self, APP, "바꿔 제안할 제목이 없습니다.\n\n(숫자가 있는 표 · 차트 · 숫자 장의 짧은 제목만 바꿔 제안합니다)")
            return
        lines = [f"{i + 1:02d}장  {self.slides[i]['title']}\n        →  {t}" for i, t in found]
        box = QMessageBox(QMessageBox.Question, APP, "제목을 핵심이 담긴 꼴로 바꿀까요?\n\n" + "\n".join(lines[:10]) + (f"\n… 외 {len(lines) - 10}장" if len(lines) > 10 else ""), QMessageBox.Yes | QMessageBox.No, self)
        box.button(QMessageBox.Yes).setText("모두 바꾸기"); box.button(QMessageBox.No).setText("그대로 두기")
        if box.exec() == QMessageBox.Yes:
            self.snap()
            for i, t in found:
                self.slides[i]["title"] = t
            self.refresh_list(found[0][0]); self.rebuild(); self.touch()
            self.statusBar().showMessage(f"제목 {len(found)}개를 바꿨습니다. [되돌리기]로 되돌릴 수 있습니다.")
        return found

    # ── 4.8: 내용 줄이기 (규칙 · AI 엔진)
    def ai_folders(self):
        exe_dir = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
        return [self.cfg.get("ai_dir", ""), os.path.join(exe_dir, "AI 엔진"), os.path.join(data_dir(), "AI 엔진")]

    def ai_engine(self):
        try:
            return ai.find(self.ai_folders())
        except Exception:
            return None

    def ai_setup(self):
        folder = next((f for f in self.ai_folders() if f and os.path.isdir(f)), "") or self.ai_folders()[1]
        box = QMessageBox(QMessageBox.Information, APP, ai.GUIDE + f"\n\n지금 찾는 폴더:\n{folder}", parent=self)
        b_open = box.addButton("이 폴더 열기", QMessageBox.AcceptRole); b_pick = box.addButton("다른 폴더로 정하기", QMessageBox.ActionRole)
        box.addButton("닫기", QMessageBox.RejectRole); box.exec()
        if box.clickedButton() is b_open:
            try:
                os.makedirs(folder, exist_ok=True)
            except OSError:
                folder = self.ai_folders()[2]; os.makedirs(folder, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(folder)
        elif box.clickedButton() is b_pick:
            got = QFileDialog.getExistingDirectory(self, "AI 엔진이 든 폴더 고르기", folder if os.path.isdir(folder) else "")
            if got:
                self.cfg["ai_dir"] = got; save_json("config.json", self.cfg)
                eng = self.ai_engine()
                QMessageBox.information(self, APP, f"AI 엔진을 찾았습니다.\n{os.path.basename(eng['exe'])} · {os.path.basename(eng['model'])}" if eng else "이 폴더에서 실행 파일(llama-completion 또는 llama-cli)과 모델 파일(.gguf)을 함께 찾지 못했습니다.")

    def shorten(self, mode=None, keep=None, use_ai=None):
        if not self.need_slides():
            return
        if mode is None:
            d = ShortenDialog(self)
            if d.exec() != QDialog.Accepted:
                return
            mode, keep, use_ai = d.mode, d.keep.currentIndex() + 3, d.how.currentIndex() == 1
            self.cfg["cut_keep"] = keep; save_json("config.json", self.cfg)
        if mode == "engine":
            self.ai_setup(); return
        self.snap()
        def rebase(x):                       # 프로그램이 줄인 것은 '내가 고친 것'으로 보지 않는다
            if "_auto" in x and x["_auto"][0] == x["kind"]:
                x["_auto"] = [x["kind"], x["title"], x["body"]]
        if mode == "restore":
            n = sum(1 for x in self.slides if summarize.restore(x) and (rebase(x) or True))
            self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
            self.statusBar().showMessage(f"{n}장을 줄이기 전으로 되돌렸습니다." if n else "줄였던 장이 없습니다.")
            return n
        eng = self.ai_engine() if use_ai else None
        if use_ai and not eng:
            self.undo.pop(); self.ai_setup(); return
        done = by_ai = failed = 0
        self.busy(True)
        try:
            for i, x in enumerate(self.slides):
                if not summarize.can_cut(x, keep):
                    continue
                got = []
                if eng:
                    self.statusBar().showMessage(f"AI 엔진으로 간추리는 중…  {i + 1} / {len(self.slides)}장  (오래 걸릴 수 있습니다)"); QApplication.processEvents()
                    try:
                        items, _ = summarize.split_body(x.get("_full", x["body"]))
                        got = ai.summarize(eng, x.get("title", ""), [engine.plain(engine.strip_mark(l)) for l in items], keep)
                    except Exception:
                        got = []
                    if len(got) >= 2:
                        summarize.apply_ai(x, got); by_ai += 1
                    else:
                        failed += 1
                if len(got) < 2:
                    summarize.cut_rule(x, keep)
                rebase(x); done += 1
        finally:
            self.busy(False)
        if not done:
            self.undo.pop()
        self.note_step("cut", keep)
        self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        msg = (f"{done}장을 장마다 {keep}줄로 줄였습니다." if done else "줄일 장이 없습니다. (모든 장이 이미 그보다 짧습니다)")
        if eng:
            msg += f"  AI 엔진 {by_ai}장" + (f", AI가 답을 못 내 규칙으로 줄인 장 {failed}장" if failed else "")
        self.statusBar().showMessage(msg + ("  줄인 줄은 발표자 메모에 있습니다. [되돌리기]나 [줄이기 전으로 되돌리기]로 돌아갑니다." if done else ""))
        return done

    # ── 5.2: 사진 서식에 쓸 사진
    def theme_photos(self):
        folder = engine.PHOTO_DIR
        have = {w: next((f for f in (os.listdir(folder) if os.path.isdir(folder) else []) if os.path.splitext(f)[0] == w and f.lower().endswith(engine.IMG_EXT)), "") for w in ("표지", "맺음")}
        box = QMessageBox(QMessageBox.Question, APP, "'병원 보고' 서식의 사진을 바꿉니다. 바꾸지 않으면 프로그램에 든 병원 사진을 씁니다.\n\n"
                          f"· 표지 사진: {'바꿔 둠' if have['표지'] else '병원 사진 (기본)'}\n· 맺음 사진: {'바꿔 둠' if have['맺음'] else '병원 사진 (기본)'}\n\n"
                          "사진은 서식에 맞게 가운데를 잘라 씁니다. 가로로 긴 사진이 표지에 잘 맞습니다.\n쓸 권리가 있는 사진(병원 사진, 직접 찍은 사진 등)만 넣어 주세요.", parent=self)
        b1 = box.addButton("표지 사진 고르기", QMessageBox.AcceptRole); b2 = box.addButton("맺음 사진 고르기", QMessageBox.AcceptRole)
        b3 = box.addButton("병원 사진으로 되돌리기", QMessageBox.DestructiveRole); box.addButton("닫기", QMessageBox.RejectRole); box.exec()
        which = {b1: "표지", b2: "맺음"}.get(box.clickedButton())
        if box.clickedButton() is b3:
            for f in have.values():
                if f:
                    os.remove(os.path.join(folder, f))
            self.rebuild(); self.statusBar().showMessage("병원 사진으로 되돌렸습니다."); return
        if not which:
            return
        path, _ = QFileDialog.getOpenFileName(self, f"{which} 사진 고르기", self.cfg.get("dir", ""), "그림 (*.jpg *.jpeg *.png *.bmp)")
        if path:
            self.set_theme_photo(which, path)
            i = next((k for k, t in enumerate(engine.THEMES) if t["layout"] == "photo"), None)
            if i is not None and QMessageBox.question(self, APP, f"{which} 사진을 넣었습니다.\n지금 '병원 보고' 서식으로 바꿔 볼까요?") == QMessageBox.Yes:
                self.designs.setCurrentRow(i)
            self.theme_photos()

    def set_theme_photo(self, which, path):
        folder = engine.PHOTO_DIR; os.makedirs(folder, exist_ok=True)
        for f in os.listdir(folder):
            if os.path.splitext(f)[0] == which:
                os.remove(os.path.join(folder, f))
        shutil.copyfile(path, os.path.join(folder, which + os.path.splitext(path)[1].lower()))
        self.rebuild()

    # ── 5.1: 새로 고침 (원문이 바뀌었을 때)
    def remember_files(self, paths):
        self.src_files = [[p, os.path.getmtime(p)] for p in paths if os.path.isfile(p) and not p.lower().endswith(outline.IMAGES)]

    def changed_files(self):
        out = []
        for p, m in self.src_files:
            try:
                if abs(os.path.getmtime(p) - m) > 1:
                    out.append(p)
            except OSError:
                pass
        return out

    def content_changed(self):
        """원문이 슬라이드를 만든 뒤에 바뀌었는가 → '' / '파일' / '글'"""
        if not self.slides:
            return ""
        if self.changed_files():
            return "파일"
        norm = lambda t: "\n".join(l.rstrip() for l in t.strip().splitlines())      # 줄 끝 표시(CR/LF)만 다른 것은 같은 글이다
        return "글" if self.src.toPlainText().strip() and norm(self.src.toPlainText()) != norm(self.split_text) else ""

    def paint_refresh(self):
        why = self.content_changed()
        self.b_ref.setText("새로 고침" + ("   ● 불러온 파일이 바뀜" if why == "파일" else "   ● 왼쪽 글이 바뀜" if why == "글" else ""))
        f = self.b_ref.font(); f.setBold(bool(why)); self.b_ref.setFont(f)

    def refresh_content(self, quiet=False):
        if not self.slides:
            if self.src.toPlainText().strip():
                self.split()
            else:
                QMessageBox.information(self, APP, "먼저 왼쪽 칸에 내용을 넣거나 파일을 불러와 주세요.")
            return
        why = self.content_changed()
        if not why:
            QMessageBox.information(self, APP, "바뀐 내용이 없습니다.\n\n불러온 파일을 고쳐 저장했거나 왼쪽 글을 고쳤을 때, 바뀐 곳만 찾아 그 슬라이드만 새로 고칩니다.")
            return
        if not any("_src" in x for x in self.slides):
            QMessageBox.information(self, APP, "원문과 묶인 슬라이드가 없어 바뀐 곳만 고칠 수 없습니다.\n왼쪽의 [슬라이드로 나누기]로 다시 나눠 주세요."); return
        text = self.src.toPlainText()
        if why == "파일":
            if "\n".join(self.src.toPlainText().split()) != "\n".join(self.split_text.split()) and QMessageBox.question(
                    self, APP, "불러온 파일이 바뀌었습니다. 파일을 다시 읽어 반영할까요?\n\n왼쪽 칸에서 직접 고친 글은 파일 내용으로 바뀝니다.\n('아니요'를 누르면 파일은 두고 왼쪽 글로 반영합니다)") != QMessageBox.Yes:
                pass
            else:
                self.busy(True)
                try:
                    text, errors = outline.read_files([p for p, _ in self.src_files if os.path.isfile(p)])
                finally:
                    self.busy(False)
                if errors:
                    QMessageBox.warning(self, APP, "다시 읽지 못한 파일이 있습니다.\n\n" + "\n".join(errors))
                if not text.strip():
                    return
            self.remember_files([p for p, _ in self.src_files])
        rep = self.apply_revision(text, quiet=quiet)
        self.paint_refresh()
        return rep

    def suggest_order(self):
        if not self.need_slides():
            return
        opts = flow.suggestions(self.slides)
        self.ack_order = [id(x) for x in self.slides]
        if not opts:
            QMessageBox.information(self, APP, "바꿔 제안할 순서가 없습니다.\n\n지금 순서가 이미 자연스럽거나, 장 제목에서 역할(배경 · 현황 · 문제 · 방안 · 일정 · 효과 · 결론)을 짐작하지 못했습니다.")
            return
        d = OrderDialog(self, opts)
        if d.exec() == QDialog.Accepted and d.choice > 0:
            name, _, order = opts[d.choice - 1]
            self.snap(); self.slides = list(order)
            if "결론부터" in name:
                self.note_step("front")
            self.ack_order = [id(x) for x in self.slides]
            self.refresh_list(0); self.rebuild(); self.touch()
            self.statusBar().showMessage(f"'{name}'(으)로 바꿨습니다. [되돌리기]로 되돌릴 수 있습니다.")

    def front_load(self):
        if not self.need_slides():
            return
        new = flow.front_loaded(self.slides)
        if [id(x) for x in new] == [id(x) for x in self.slides]:
            QMessageBox.information(self, APP, "이미 결론부터 말하는 순서이거나, 장 제목으로 역할을 짐작하지 못했습니다."); return
        self.snap(); self.slides = new; self.note_step("front")
        self.refresh_list(1 if len(new) > 1 else 0); self.rebuild(); self.touch()
        self.statusBar().showMessage("결론 · 대책 · 효과를 앞으로 옮겼습니다. 간지는 뺐습니다. [되돌리기]로 되돌릴 수 있습니다.")

    def save_brief(self):
        if not self.need_slides() or not self.privacy_gate():
            return
        sl = [strip_meta(x) for x in flow.brief(self.slides, 3)]
        path, _ = QFileDialog.getSaveFileName(self, "윗분용 3장 판 저장", os.path.join(self.cfg.get("out", os.path.expanduser("~")), self.safe_name() + " 3장 판.pptx"), "파워포인트 (*.pptx)")
        if not path:
            return
        keep = dict(engine.OPT)
        try:
            engine.set_opt(dict(self.opt, detail=min(self.opt.get("detail", 2), 1), toc=False))
            n = engine.save_pptx(sl, self.theme(), path if path.lower().endswith(".pptx") else path + ".pptx")
        except Exception as e:
            QMessageBox.warning(self, APP, f"저장하지 못했습니다.\n\n{e}"); return
        finally:
            engine.set_opt(keep)
        self.statusBar().showMessage(f"3장 판을 저장했습니다: {path}  ({n}장)")
        if hasattr(os, "startfile"):
            os.startfile(path)
        return path

    def compare_prev(self):
        if not self.need_slides():
            return
        path, _ = QFileDialog.getOpenFileName(self, "지난 보고 파일 고르기", self.cfg.get("out", ""), "지난 보고 (*.pptx *.pptwork *.hwp *.hwpx *.docx *.pdf *.txt)")
        if not path:
            return
        self.busy(True)
        try:
            if path.lower().endswith(".pptwork"):
                old = json.load(open(path, encoding="utf-8")).get("slides", [])
            else:
                st = engine.read_work(path) if path.lower().endswith(".pptx") else None
                old = st["slides"] if st and st.get("slides") else outline.parse_outline(outline.read_file(path))
        except Exception as e:
            self.busy(False); QMessageBox.warning(self, APP, f"지난 보고를 읽지 못했습니다.\n\n{e}"); return
        self.busy(False)
        changed, same, fresh = prev.compare(old, self.slides)
        if not changed:
            QMessageBox.information(self, APP, f"같은 이름으로 견줄 수 있는 숫자 가운데 달라진 것이 없습니다.\n\n같은 숫자 {same}개 · 이번에 새로 나온 숫자 {fresh}개\n(항목 이름이 지난 보고와 같아야 견줄 수 있습니다)")
            return
        self.snap()
        self.slides = [x for x in self.slides if not x.get("_prev")]
        at = next((i + 1 for i, x in enumerate(self.slides) if x.get("_sum")), 1 if self.slides and self.slides[0].get("kind") == "표지" else 0)
        self.slides.insert(at, prev.slide(changed))
        self.refresh_list(at); self.rebuild(); self.touch()
        self.statusBar().showMessage(f"달라진 숫자 {len(changed)}개로 '지난 보고와 달라진 점' 장을 만들었습니다. (같은 숫자 {same}개)")
        return changed

    @staticmethod
    def set_rows(sl, rows):
        """표·차트 슬라이드의 숫자 줄만 새것으로 바꾼다. (차트 종류·단위·설명·메모는 그대로)"""
        lines = sl.get("body", "").splitlines()
        is_data = lambda l: ("|" in l or "\t" in l) and not l.startswith("메모:") and not l.strip().startswith("[")
        at = next((i for i, l in enumerate(lines) if is_data(l)), len(lines))
        rest = [l for l in lines if not is_data(l)]
        head = [l for l in lines[:at] if not is_data(l)]
        sl["body"] = "\n".join(head + [" | ".join(r) for r in rows] + rest[len(head):])

    def refresh_excel(self):
        linked = [(i, x) for i, x in enumerate(self.slides) if x.get("_xl")]
        if not linked:
            QMessageBox.information(self, APP, "엑셀 파일과 묶인 장이 없습니다.\n\n[표 · 차트 넣기]의 [엑셀 파일에서 가져오기]로 만든 표 · 차트부터 새로 고칠 수 있습니다.")
            return
        self.snap(); done, gone = [], []
        for i, sl in linked:
            try:
                rows = grid_from_file(sl["_xl"])
            except Exception:
                gone.append(f"{i + 1}장 ({os.path.basename(sl['_xl'])})"); continue
            before = sl["body"]
            had = bool(sl.get("_ins")) or any(l.startswith(insight.NOTE_TAG) for l in before.splitlines())
            if had:
                insight.apply([sl], facts=False)
            self.set_rows(sl, rows)
            if had:
                insight.apply([sl], facts=True)
            if sl["body"] != before:
                done.append(i); sl["_mark"] = "갱신"
        if not done:
            self.undo.pop()
        self.refresh_list(done[0] if done else max(self.cur(), 0)); self.rebuild(); self.touch()
        QMessageBox.information(self, APP, (f"엑셀이 바뀐 {len(done)}장을 새로 고쳤습니다. (목록의 '갱신' 표시)" if done else "엑셀과 달라진 장이 없습니다.")
                                + ("\n\n엑셀 파일을 찾지 못한 장\n" + "\n".join(gone) if gone else ""))
        return done

    def show_source(self):
        if self.need_slides():
            SourceDialog(self, max(self.cur(), 0)).exec()

    def make_glossary(self):
        if not self.need_slides():
            return
        text = "\n".join(x.get("title", "") + "\n" + x.get("body", "") for x in self.slides if not x.get("_gl"))
        words = [w for w in dict.fromkeys(questions.ABBR.findall(text)) if w not in questions.KNOWN]
        if not words:
            QMessageBox.information(self, APP, "문서에서 줄임말(영문 대문자 2~6자)을 찾지 못했습니다."); return
        known = load_json("줄임말.json", {})
        for a, b in re.findall(r"([A-Z]{2,6})\s*\(([^()]{2,30})\)", text):        # 문서 안에 'ABC(풀이)'로 풀어 쓴 것
            known.setdefault(a, b.strip())
        d = GlossaryDialog(self, words, known)
        if d.exec() != QDialog.Accepted:
            return
        got = d.value()
        if not got:
            return
        known.update(got); save_json("줄임말.json", known)
        self.snap()
        self.slides = [x for x in self.slides if not x.get("_gl")]
        at = len(self.slides) - 1 if self.slides and self.slides[-1].get("kind") == "맺음" else len(self.slides)
        self.slides.insert(at, dict(kind="표", title="줄임말 풀이", body="\n".join(["줄임말 | 풀이"] + [f"{a} | {b.replace('|', '/')}" for a, b in got.items()]), _gl=True))
        self.refresh_list(at); self.rebuild(); self.touch()
        self.statusBar().showMessage(f"줄임말 {len(got)}개의 풀이 장을 만들었습니다.")

    def present(self):
        if not self.need_slides() or not self.pages:
            return
        want, ok = QInputDialog.getInt(self, "발표 화면", "발표 시간은 몇 분인가요?", self.cfg.get("talk", 10), 1, 180)
        if not ok:
            return
        self.cfg["talk"] = want; save_json("config.json", self.cfg)
        d = PresentDialog(self, want); d.exec()
        self.record_talk(d)
        if d.notes:
            self.followups += d.notes; self.touch()
            if QMessageBox.question(self, APP, f"질문 · 결정 사항 {len(d.notes)}건을 적었습니다.\n지금 후속 조치 문서를 만들까요?") == QMessageBox.Yes:
                self.follow_up()

    def follow_up(self):
        FollowDialog(self).exec()

    # ── 표 · 차트 넣기
    def grid_dialog(self, rows=None, title=""):
        r = self.cur()
        cur = self.slides[r] if r >= 0 else None
        d = GridDialog(self, cur if rows is None else None)
        if rows:
            d.grid.set_rows(rows); d.title.setText(title)
        if d.exec() != QDialog.Accepted:
            return
        new = d.result(); save_json("config.json", self.cfg)
        if not new:
            return
        for x in new:
            if d.source:
                x["_xl"] = d.source                    # 어느 엑셀 파일에서 왔는지 기억 ([도구] → 엑셀 숫자 새로 고침)
            else:
                x.pop("_xl", None)
        self.snap()
        if d.edit and cur is not None:               # 표·차트 슬라이드를 고른 채 열었으면 그 슬라이드를 고친다
            new[0] = dict({k: v for k, v in cur.items() if k.startswith("_")}, **new[0])
            self.slides[r:r + 1] = new; at = r
        elif cur is not None and not cur.get("body", "").strip() and cur.get("kind") not in ("표지", "간지", "맺음"):
            if not new[0]["title"]:
                for x in new:
                    x["title"] = cur.get("title", "")
            self.slides[r:r + 1] = new; at = r           # 빈 장이면 그 자리에
        else:
            at = r + 1 if r >= 0 else len(self.slides)
            self.slides[at:at] = new
        self.refresh_list(at); self.rebuild(); self.touch()
        self.statusBar().showMessage("표·차트를 넣었습니다. 고치려면 그 장을 고른 채 [표 · 차트 넣기]를 다시 누르세요.")

    def body_pasted(self, text):
        """엑셀에서 복사한 칸을 내용 칸에 붙여넣으면 알아서 표로 바꾼다."""
        r = self.cur()
        if r < 0 or self.loading:
            return
        lines = [l for l in text.splitlines() if l.strip()]
        if len(lines) >= 2 and sum(1 for l in lines if "\t" in l) >= len(lines) * 0.8 and self.kind.currentText() == "목록":
            body = [l for l in self.body.toPlainText().splitlines() if l.strip()]
            if len(body) == len(lines):                  # 붙여넣은 것 말고는 내용이 없을 때만
                self.kind.setCurrentText("표")
                self.statusBar().showMessage("엑셀에서 붙여넣은 칸을 표로 바꿨습니다. 차트로 보려면 [표 · 차트 넣기]를 누르세요.")

    # ── 점검 모음
    def check(self):
        """슬라이드마다 확인할 곳: 모양 점검 + 숫자 어긋남 + 개인정보 + 맨 뒷자리"""
        out = {i: list(m) for i, m in engine.check(self.slides).items()}
        try:
            for i, m in numcheck.find(self.slides).items():
                out.setdefault(i, []).extend(m)
            for i, hits in privacy.scan(self.slides).items():
                out.setdefault(i, []).append("개인정보로 보이는 내용이 있습니다: " + ", ".join(sorted({k for k, _ in hits})))
            if self.cfg.get("room", {}).get("on"):
                for i, m in self.backseat().items():
                    out.setdefault(i, []).append(m)
        except Exception:
            pass
        return out

    def need_pt(self, room=None):
        """맨 뒷자리에서 읽히는 가장 작은 글자 크기(pt): 글자 높이 ≥ 거리 ÷ 200. 화면 너비를 모르면 거리의 4분의 1로 어림한다."""
        room = self.cfg.get("room", {}) if room is None else room
        dist = room.get("dist", 20)
        screen = dist / 4 if room.get("auto", "screen" not in room) else room.get("screen", dist / 4)
        return dist / 200 / (0.8 * screen / (engine.canvas_w() * 72))

    @staticmethod
    def page_sizes(pg):
        sizes = [o["size"] for o in pg.ops if o["op"] == "text" and o.get("role") in ("", "sub") and o["y"] < engine.H - 0.8
                 and len("".join(o["lines"]).strip()) >= 2 and not "".join(o["lines"]).strip().isdigit()]
        return sizes + [o["size"] for o in pg.ops if o["op"] in ("table", "chart") and o.get("size")]

    def min_body_pt(self, pages):
        return min((v for _, pg in pages for v in self.page_sizes(pg)), default=0)

    @staticmethod
    def page_main(pg):
        """그 쪽 본문의 큰 항목 글자 크기. 표·차트가 주인 쪽은 None (칸 수 때문에 글자를 마음대로 키울 수 없다)"""
        if any(o["op"] in ("table", "chart") for o in pg.ops):
            return None
        sizes = [o["size"] for o in pg.ops if o["op"] == "text" and o.get("role") == "" and o["y"] < engine.H - 0.8
                 and len("".join(o["lines"]).strip()) >= 2 and not "".join(o["lines"]).strip().isdigit()]
        return max(sizes) if sizes else None

    def low_pt(self, pages, every=False):
        """맞추는 기준이 되는 글자 크기: every면 가장 작은 글자, 아니면 쪽마다 큰 항목 가운데 가장 작은 것"""
        pages = [(i, pg) for i, pg in pages if self.is_body(i)]          # 표지 · 간지 · 맺음은 제목이 주인 쪽이라 뺀다
        if every:
            return self.min_body_pt(pages)
        return min(self.slide_mains(pages).values(), default=0)

    def slide_mains(self, pages):
        """장마다 본문 큰 항목의 글자 크기 (한 장이 여러 쪽으로 나뉘면 그 가운데 가장 큰 것: 이어지는 쪽에는 아래 단계만 있을 수 있다)"""
        out = {}
        for idx, pg in pages:
            v = self.page_main(pg)
            if v and self.is_body(idx):
                out[idx] = max(out.get(idx, 0), v)
        return out

    def is_body(self, idx):
        return 0 <= idx < len(self.slides) and self.slides[idx].get("kind") not in ("표지", "간지", "맺음")

    def small_tables(self, pages, need):
        return sorted({idx + 1 for idx, pg in pages for o in pg.ops if o["op"] in ("table", "chart") and o.get("size", 99) < need - 0.5})

    def backseat(self):
        need = self.need_pt(); out = {}; every = self.cfg.get("room", {}).get("all", False)
        if every:
            lows = {}
            for idx, pg in self.pages:
                sizes = self.page_sizes(pg)
                if sizes and self.is_body(idx):
                    lows[idx] = min(lows.get(idx, 999), min(sizes))
        else:
            lows = self.slide_mains(self.pages)
        for idx, low in lows.items():
            if low < need - 0.5:
                out[idx] = f"맨 뒷자리({self.cfg.get('room', {}).get('dist', 20):g}m)에서 읽기 어렵습니다: {'가장 작은 글자' if every else '큰 항목 글자'} {low:g}pt, 필요 {need:.0f}pt"
        return out

    # ── 도구
    def need_slides(self):
        if not self.slides:
            QMessageBox.information(self, APP, "먼저 슬라이드를 만들어 주세요.")
        return bool(self.slides)

    def show_numbers(self):
        if not self.need_slides():
            return
        found = numcheck.find(self.slides)
        if not found:
            QMessageBox.information(self, APP, "어긋난 숫자를 찾지 못했습니다.\n\n(같은 이름의 숫자가 장마다 다른지, 합계가 맞는지, 비율 합이 100%인지 살폈습니다)")
            return
        lines = list(dict.fromkeys(f"{i + 1:02d}장  {m}" if "장마다" not in m else m for i, ms in sorted(found.items()) for m in ms))
        QMessageBox.warning(self, APP, "숫자를 확인해 주세요.\n\n" + "\n".join(lines[:14]) + (f"\n… 외 {len(lines) - 14}건" if len(lines) > 14 else ""))
        self.lst.setCurrentRow(min(found))

    def room_check(self):
        d = RoomDialog(self)
        if d.exec() != QDialog.Accepted:
            return
        self.cfg["room"] = d.value(); save_json("config.json", self.cfg)
        if d.mode == "fit":
            return self.fit_distance()
        self.rebuild()
        if not self.slides:
            QMessageBox.information(self, APP, f"이 자리에서는 글자가 {self.need_pt():.0f}pt 이상이어야 맨 뒷자리에서 읽힙니다."); return
        bad = self.backseat()
        if bad:
            QMessageBox.warning(self, APP, f"글자가 {self.need_pt():.0f}pt 이상이어야 맨 뒷자리에서 읽힙니다.\n\n읽기 어려운 장: {len(bad)}장  (목록에 '확인'으로 표시했습니다)\n\n"
                                "같은 창의 [글자 크기 맞추기]를 누르면 한꺼번에 키웁니다.")
            self.lst.setCurrentRow(min(bad))
        else:
            QMessageBox.information(self, APP, f"모든 장이 맨 뒷자리에서 읽힙니다.  (필요한 글자 크기 {self.need_pt():.0f}pt 이상)")

    def fit_distance(self, quiet=False):
        """맨 뒷자리에서 가장 작은 글자까지 읽히는 가장 작은 '글자 크기' 배율을 찾아 적용한다."""
        if not self.need_slides():
            return
        need = self.need_pt(); before = len(self.pages); was = self.opt["scale"]; every = self.cfg.get("room", {}).get("all", False)
        keep = dict(engine.OPT); pick = None
        steps = (1.0, 1.06, 1.12, 1.18, 1.25, 1.32, 1.4, 1.5, 1.6) + ((1.75, 1.9) if every else ())
        self.busy(True)
        try:
            for sc in steps:
                engine.set_opt(dict(self.opt, scale=sc))
                if self.low_pt(engine.build_pages(self.slides, self.theme()), every) >= need - 0.5:
                    pick = sc; break
        finally:
            engine.set_opt(keep); self.busy(False)
        short = pick is None
        self.opt["scale"] = pick or steps[-1]
        self.opt_changed()
        after = len(self.pages); now = self.low_pt(self.pages, every); what = "가장 작은 글자" if every else "본문 큰 항목"
        self.ack_room = None
        msg = (f"맨 뒷자리({self.cfg.get('room', {}).get('dist', 20):g}m)에서 읽히도록 글자를 맞췄습니다.\n\n· 필요한 글자: {need:.0f}pt 이상\n· {what}: {now:g}pt\n· 글자 크기 배율: {was:g} → {self.opt['scale']:g}\n· 쪽수: {before}쪽 → {after}쪽"
               if self.opt["scale"] != was else f"지금 글자 크기로 이미 맨 뒷자리에서 읽힙니다.  (필요 {need:.0f}pt, {what} {now:g}pt)")
        if short:
            msg += f"\n\n가장 크게 키워도 {now:g}pt여서 {need:.0f}pt에 못 미칩니다. 화면이 더 크지 않은지 확인하거나, 내용을 줄여야 합니다."
        small = self.small_tables(self.pages, need)
        if small and not every:
            msg += f"\n\n표 · 차트가 있는 {len(small)}장은 칸 수 때문에 글자가 {need:.0f}pt보다 작습니다. (장 번호: {', '.join(map(str, small[:12]))})\n맨 뒷자리에서는 표의 세부 글자가 안 보일 수 있으니, 핵심 숫자는 말로 짚거나 표를 나눠 주세요."
        self.statusBar().showMessage(msg.replace("\n\n", "  ").replace("\n", "  "))
        if quiet:
            return self.opt["scale"]
        if (after > before * 1.3 or short) and self.opt.get("detail", 2) > 0:
            box = QMessageBox(QMessageBox.Information, APP, msg + "\n\n글자가 커져 쪽수가 많이 늘었습니다. 아래 단계를 접어(상세도 낮추기) 쪽수를 줄일까요?\n접은 내용은 발표자 메모와 부록 장으로 옮겨집니다.", parent=self)
            b_yes = box.addButton("큰 항목만 보이기", QMessageBox.AcceptRole); box.addButton("그대로 두기", QMessageBox.RejectRole); box.exec()
            if box.clickedButton() is b_yes:
                self.detail.setCurrentIndex(2)
        else:
            QMessageBox.information(self, APP, msg + ("\n\n[일괄 설정]의 글자 크기에서 되돌릴 수 있습니다." if self.opt["scale"] != was else ""))
        return self.opt["scale"]

    def make_questions(self):
        if not self.need_slides():
            return
        found = questions.find(self.slides)
        if not found:
            QMessageBox.information(self, APP, "따로 나올 만한 질문을 찾지 못했습니다.")
            return
        lines = [f"{i + 1:02d}장  {q}" for i, qs in sorted(found.items()) for q in qs]
        box = QMessageBox(QMessageBox.Question, APP, f"나올 만한 질문 {len(lines)}개를 찾았습니다.\n\n" + "\n".join(lines[:12]) + (f"\n… 외 {len(lines) - 12}개" if len(lines) > 12 else "")
                          + "\n\n각 장의 발표자 메모에 적고, 뒤쪽에 '예상 질문과 답변' 장을 만들까요?", QMessageBox.Yes | QMessageBox.No, self)
        box.button(QMessageBox.Yes).setText("메모와 답변 장에 넣기"); box.button(QMessageBox.No).setText("닫기")
        if box.exec() == QMessageBox.Yes:
            self.snap(); self.slides = questions.apply(self.slides, found); self.note_step("questions")
            self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
            self.statusBar().showMessage("예상 질문을 넣었습니다. [되돌리기]로 되돌릴 수 있습니다.")

    def mask_all(self):
        self.snap()
        for s in self.slides:
            s["title"] = privacy.mask(s["title"]); s["body"] = privacy.mask(s["body"])
        self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()

    def privacy_check(self):
        if not self.need_slides():
            return
        found = privacy.scan(self.slides)
        if not found:
            QMessageBox.information(self, APP, "주민등록번호·전화번호·등록번호·이름 꼴을 찾지 못했습니다.\n\n(모든 개인정보를 잡아내지는 못합니다. 그림 속 글자는 살피지 못합니다)")
            return
        lines = [f"{i + 1:02d}장  {k}: {privacy.mask(v)}" for i, hs in sorted(found.items()) for k, v in hs]
        box = QMessageBox(QMessageBox.Warning, APP, f"개인정보로 보이는 내용 {len(lines)}곳을 찾았습니다.  (아래는 가린 모습)\n\n" + "\n".join(lines[:12]) + (f"\n… 외 {len(lines) - 12}곳" if len(lines) > 12 else "")
                          + "\n\n모두 가릴까요?", QMessageBox.Yes | QMessageBox.No, self)
        box.button(QMessageBox.Yes).setText("모두 가리기"); box.button(QMessageBox.No).setText("그대로 두기")
        if box.exec() == QMessageBox.Yes:
            self.mask_all(); self.statusBar().showMessage(f"{len(lines)}곳을 가렸습니다. [되돌리기]로 되돌릴 수 있습니다.")

    def rehearse(self):
        if not self.need_slides() or not self.pages:
            return
        d = RehearseDialog(self)
        if d.exec() == QDialog.Accepted:
            self.learn_pace(d.times)

    def learn_pace(self, times):
        base = est_list(self.pages, self.slides)
        used = [(t, b, i) for i, (t, b) in enumerate(zip(times, base)) if t >= 2]
        if len(used) < 2:
            QMessageBox.information(self, APP, "잰 쪽이 너무 적어 말 빠르기를 익히지 못했습니다. (2쪽 이상, 쪽마다 2초 이상)")
            return 0
        k = max(0.3, min(3.0, sum(t for t, _, _ in used) / sum(b for _, b, _ in used)))
        old = self.cfg.get("pace")
        self.cfg["pace"] = round(k if not old else (old + k) / 2, 3); self.cfg["pace_n"] = self.cfg.get("pace_n", 0) + 1
        save_json("config.json", self.cfg)
        slow = sorted(used, key=lambda u: -u[0])[:3]
        lines = "\n".join(f"· {i + 1}쪽 ({self.slides[self.pages[i][0]]['title'][:18] if 0 <= self.pages[i][0] < len(self.slides) else ''}): {clock(t)}" for t, _, i in slow)
        self.show_page()
        QMessageBox.information(self, APP, f"잰 시간: {clock(sum(t for t, _, _ in used))}  ({len(used)}쪽)\n\n오래 걸린 쪽\n{lines}\n\n"
                                f"내 말 빠르기는 어림값의 {self.cfg['pace']:.2f}배입니다. (예행연습 {self.cfg['pace_n']}번 평균)\n다음부터 발표 시간 어림과 [시간 맞추기]에 이 빠르기를 씁니다.")
        return self.cfg["pace"]

    def open_bank(self, query=""):
        BankDialog(self, query if isinstance(query, str) else "").exec()

    def insert_slide(self, sl):
        self.snap()
        r = self.cur() + 1 if self.slides else 0
        cur = self.slides[r - 1] if r else None
        if cur is not None and not cur.get("body", "").strip() and "_src" not in cur and cur.get("kind") not in ("표지", "간지", "맺음"):
            self.slides[r - 1] = sl; r -= 1                # 제목만 쓴 빈 장이면 그 자리에 넣는다
        else:
            self.slides.insert(r, sl)
        self.refresh_list(r); self.rebuild(); self.touch()

    def appendix_toggled(self, on):
        if not self.loading:
            self.opt["appendix"] = on; self.opt_changed()

    # ── 고침 기억
    def finalize(self, slides):
        """새로 나눈 슬라이드에 기억한 고침을 먼저 적용하고, 사람이 고쳤는지 견줄 기준 상태를 남긴다."""
        book = self.book if self.cfg.get("learn", True) else learn.Book("")
        done = book.apply(slides)
        for i, _ in done:
            if "_rule" in slides[i]:
                slides[i]["_mark"] = "기억"
        return done

    def learn_commit(self):
        if not self.cfg.get("learn", True):
            return ""
        try:
            learned, off = self.book.commit(self.slides)
        except Exception:
            return ""
        msg = (f"  ·  고침 {learned}건을 기억했습니다" if learned else "") + (f"  ·  자주 되돌린 규칙 {off}개를 껐습니다" if off else "")
        return msg

    def rule_live(self, s):
        """먼저 적용한 고침이 아직 그대로인가"""
        return "_rule" in s and "_auto" in s and [s["kind"], learn.shape_of(s)] == [s["_auto"][0], s.get("_auto_shape", "")]

    def revert_rule(self, s):
        pre = s.get("_pre")
        if not pre or not self.rule_live(s):
            return False
        s["kind"] = pre[0]
        if pre[0] == "목록":
            learn.set_shape(s, pre[1])
        if s.get("_mark") == "기억":
            s.pop("_mark")
        return True

    def revert_rules(self):
        self.snap()
        n = sum(1 for s in self.slides if self.revert_rule(s))
        if n:
            self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        else:
            self.undo.pop()
        return n

    def notes_of(self):
        out = {}
        for i, s in enumerate(self.slides):
            m = s.get("_mark")
            if m == "기억" and not self.rule_live(s):
                m = None
            if m:
                out[i] = m
        return out

    def note_clicked(self):
        r = self.cur()
        if r < 0:
            return
        s = self.slides[r]
        if s.get("_mark") == "충돌" and "_new" in s:
            d = ChoiceDialog(self, "개정본과 내가 손본 것이 다릅니다", "원문이 바뀐 장인데 내가 손본 내용도 있습니다. 어느 쪽을 쓸지 골라 주세요.",
                             [("내가 손본 것 그대로", "지금 슬라이드를 그대로 둡니다. 개정본의 바뀐 내용은 들어가지 않습니다.", [strip_meta(s)]),
                              ("개정본 내용으로", "개정본에서 바뀐 내용으로 새로 고칩니다. 내가 손본 것은 사라집니다.", [strip_meta(s["_new"])])],
                             self.theme(), pick="개정본으로 바꾸기")
            if d.exec() == QDialog.Accepted and d.choice >= 0:
                self.snap(); sync.resolve(self.slides, r, d.choice == 1)
                self.refresh_list(r); self.rebuild(); self.touch()
        elif self.rule_live(s):
            self.snap()
            if self.revert_rule(s):
                self.refresh_list(r); self.rebuild(); self.touch()
                self.statusBar().showMessage("원래대로 돌렸습니다. 두 번 넘게 되돌리면 이 규칙은 스스로 꺼집니다.")

    # ── 개정본 반영
    def merge_revision(self):
        if not any("_src" in s for s in self.slides):
            QMessageBox.information(self, APP, "원문과 묶인 슬라이드가 없습니다.\n\n[슬라이드로 나누기]나 [파일 불러오기]로 만든 슬라이드부터 쓸 수 있습니다.\n(4.0보다 앞선 판에서 만든 작업은 한 번 다시 나눠야 합니다)")
            return
        box = QMessageBox(QMessageBox.Question, APP, "고쳐진 원본(개정본)을 어디에서 가져올까요?\n\n바뀐 곳만 새로 고치고, 내가 손본 슬라이드는 그대로 둡니다.", parent=self)
        b_file = box.addButton("개정본 파일 고르기", QMessageBox.AcceptRole)
        b_text = box.addButton("왼쪽 칸에 고쳐 둔 글로", QMessageBox.AcceptRole)
        box.addButton("취소", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is b_file:
            paths, _ = QFileDialog.getOpenFileNames(self, "개정본 파일 고르기", self.cfg.get("dir", ""), FILTER)
            if not paths:
                return
            self.busy(True)
            try:
                text, errors = outline.read_files(paths)
            finally:
                self.busy(False)
            if errors:
                QMessageBox.warning(self, APP, "읽지 못한 파일이 있습니다.\n\n" + "\n".join(errors))
        elif box.clickedButton() is b_text:
            text = self.src.toPlainText()
        else:
            return
        if not text.strip():
            return
        self.apply_revision(text)

    def apply_revision(self, text, quiet=False):
        self.snap()
        for s in self.slides:
            if s.get("_mark") in ("갱신", "새로"):
                s.pop("_mark")
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        self.slides, rep = sync.merge(self.slides, text, self.finalize); self.split_text = text
        if self.src.toPlainText() != text:
            self.loading = True; self.set_source(text); self.loading = False
        first = next((i for i, s in enumerate(self.slides) if s.get("_mark") == "충돌"), None)
        if first is None:
            first = next((i for i, s in enumerate(self.slides) if s.get("_mark") in ("갱신", "새로")), 0)
        self.refresh_list(first); self.rebuild(); self.touch()
        changed = rep["updated"] + rep["added"] + rep["removed"] + rep["conflict"] + rep["kept_deleted"]
        msg = (f"그대로 {rep['same']}장  ·  갱신 {rep['updated']}장  ·  새로 {rep['added']}장  ·  빠짐 {rep['removed']}장"
               f"  ·  충돌 {rep['conflict']}장  ·  원문에서 빠졌지만 남김 {rep['kept_deleted']}장")
        self.statusBar().showMessage("개정본 반영: " + msg)
        if not quiet:
            QMessageBox.information(self, APP, ("개정본을 반영했습니다.\n\n" if changed else "바뀐 곳이 없습니다.\n\n") + msg.replace("  ·  ", "\n")
                                    + ("\n\n'충돌' 표시가 있는 장은 안내 단추를 눌러 어느 쪽을 쓸지 골라 주세요." if rep["conflict"] else "")
                                    + "\n\n[되돌리기]로 반영 전 상태로 돌아갈 수 있습니다.")
        return rep

    # ── 고칠 방법 보기
    def fix_options(self):
        r = self.cur()
        if r < 0:
            return
        def look(sl):                      # 실제로 그려질 모습 (같으면 보여 줄 필요가 없는 방법)
            try:
                return repr([pg.ops for _, pg in engine.build_pages([strip_meta(x) for x in sl], self.theme())])
            except Exception:
                return None
        opts, seen = [], set()
        for o in fixes.options(self.slides[r]):
            key = look(o[2])
            if key is not None and key not in seen:
                seen.add(key); opts.append(o)
        for o in self.looks_of(r):
            key = look(o[2])
            if key is not None and key not in seen and len(opts) < 6:
                seen.add(key); opts.append(o)
        if len(opts) < 2:
            QMessageBox.information(self, APP, "이 장은 따로 제안할 방법이 없습니다.")
            return
        d = ChoiceDialog(self, "고칠 방법 보기", "이 장을 고치는 방법입니다. 실제로 나올 모습을 보고 마음에 드는 것을 누르세요.",
                         [(n, w, [strip_meta(x) for x in sl]) for n, w, sl in opts], self.theme())
        if d.exec() == QDialog.Accepted and d.choice > 0:
            self.apply_fix(r, opts[d.choice][2])

    @staticmethod
    def squeeze(v):
        return re.sub(r"[\s:：|·,()\[\]\-–—•▪○●□■▶◆]", "", engine.plain(str(v)))

    def shown_text(self, slides):
        """슬라이드를 그렸을 때 화면에 실제로 나오는 글 (빈칸 · 기호 없이 이어 붙임)"""
        out = []
        def walk(v):
            if isinstance(v, str):
                out.append(self.squeeze(v))
            elif isinstance(v, (list, tuple)):
                for x in v:
                    walk(x)
        for _, pg in engine.build_pages([strip_meta(x) for x in slides], self.theme()):
            for o in pg.ops:
                for k in ("lines", "rows", "cats", "series", "labels"):
                    walk(o.get(k))
        return "".join(out)

    def looks_of(self, r):
        """같은 내용을 다른 모양으로 놓은 안 (내용이 빠지지 않고, 지금과 다르게 보이는 것만)"""
        sl = self.slides[r]
        words = [w for l in engine.body_lines(sl.get("body", "")) for w in (self.squeeze(x) for x in engine.strip_mark(l).split()) if len(w) >= 2]
        def look(x):
            return repr([pg.ops for _, pg in engine.build_pages([strip_meta(v) for v in x], self.theme())])
        try:
            seen = {look([sl])}
        except Exception:
            return []
        out = []
        for name, why, new in fixes.looks(sl):
            try:
                key = look(new)
                if key in seen:
                    continue
                got = self.shown_text(new)
                if all(w in got for w in words):
                    seen.add(key); out.append((name, why, new))
            except Exception:
                continue
        return out

    def alt_looks(self):
        """다른 모양 보기: 지금 보는 장을 같은 내용 · 다른 모양 세 가지로 그려 보여 준다."""
        if not self.need_slides():
            return
        r = self.pages[self.page_i][0] if self.pages and 0 <= self.pages[self.page_i][0] < len(self.slides) else self.cur()
        if r < 0:
            return
        if self.cur() != r:
            self.lst.setCurrentRow(r)
        opts = self.looks_of(r)[:3]
        if not opts:
            if self.slides[r].get("kind") in ("표지", "간지", "맺음", "그림"):
                QMessageBox.information(self, APP, "표지 · 간지 · 맺음 · 그림 장은 모양이 서식에 따라 정해집니다.\n오른쪽 아래 디자인 목록에서 다른 서식을 골라 보세요.")
            else:
                QMessageBox.information(self, APP, "이 장은 내용을 빠뜨리지 않고 달리 놓을 모양이 없습니다.\n[고칠 방법 보기]에서 나누기 · 다듬기를 살펴보세요.")
            return
        opts = [("그대로 두기", "바꾸지 않습니다.", [dict(self.slides[r])])] + opts
        d = ChoiceDialog(self, "다른 모양 보기", "같은 내용을 다른 모양으로 그려 봤습니다. 마음에 드는 것을 누르세요. 내용은 빠지지 않습니다.",
                         [(n, w, [strip_meta(x) for x in sl]) for n, w, sl in opts], self.theme())
        if d.exec() == QDialog.Accepted and d.choice > 0:
            self.apply_fix(r, opts[d.choice][2])

    # ── 5.4: 미리보기에서 바로 고치기
    def edit_target(self, i):
        """미리보기의 i번째 글이 슬라이드의 어느 글인지 → ('title' | 'body', 줄 번호, 지금 글) 또는 None"""
        if not self.slides or not self.pages or self.template:
            return None
        idx, pg = self.pages[self.page_i]
        if not (0 <= idx < len(self.slides)) or not (0 <= i < len(pg.ops)):
            return None
        o = pg.ops[i]
        if o.get("op") != "text" or o.get("link") is not None or o.get("role") == "jump":
            return None
        nosp = lambda v: re.sub(r"\s+", "", engine.plain(str(v)))
        shown = nosp("".join(str(l) for l in o.get("lines", [])))
        if not shown:
            return None
        sl = self.slides[idx]
        if nosp(sl.get("title", "")) == shown and o.get("role") == "title":
            return ("title", -1, sl["title"])
        lines = sl.get("body", "").split("\n")
        hits = [n for n, l in enumerate(lines) if l.strip() and not engine.MEMO.match(l) and not engine.ART.match(l) and not engine.SHAPE.match(l)
                and nosp(engine.fmt_date(engine.strip_mark(l)) if sl.get("kind") == "표지" else engine.strip_mark(l)) == shown]
        if len(hits) == 1:
            return ("body", hits[0], engine.strip_mark(lines[hits[0]]))
        if nosp(sl.get("title", "")) == shown:
            return ("title", -1, sl["title"])
        return None

    def preview_pick(self, i):
        t = self.edit_target(i)
        if not t:
            return False
        idx = self.pages[self.page_i][0]
        self.prev.start_edit(i, t[2], lambda new, idx=idx, t=t: self.preview_commit(idx, t, new))
        return True

    def preview_commit(self, idx, t, new):
        where, n, old = t; new = new.strip()
        if not new or new == old.strip() or not (0 <= idx < len(self.slides)):
            return
        sl = self.slides[idx]
        if where == "title":
            if sl.get("title") != old:
                return
            self.snap(); sl["title"] = new
        else:
            lines = sl.get("body", "").split("\n")
            if n >= len(lines) or engine.strip_mark(lines[n]) != old:
                return
            at = lines[n].rfind(old) if old else -1
            self.snap(); lines[n] = (lines[n][:at] if at >= 0 else "- ") + new; sl["body"] = "\n".join(lines)
        if sl.get("_mark") in ("갱신", "새로"):
            sl.pop("_mark")
        keep = self.page_i
        self.lst.set_row(idx, sl)
        if self.cur() == idx:
            self.select(idx)
        self.rebuild(); self.touch()
        if keep < len(self.pages) and self.pages[keep][0] == idx:
            self.page_i = keep; self.show_page()
        else:
            self.goto_slide(idx)
        self.statusBar().showMessage("미리보기에서 고쳤습니다. [되돌리기](Ctrl+Z)로 돌아갑니다.")

    # ── 5.4: 한 장 요약본
    def onepage_to(self, path):
        write_onepage(path, export.onepage(self.slides, insight.headline), self.theme())

    def export_onepage(self):
        if not self.need_slides() or not self.privacy_gate():
            return
        path = self.export_path("한 장 요약본 내보내기", " 한 장 요약.pdf", "PDF (*.pdf)")
        if not path:
            return
        try:
            self.onepage_to(path)
        except Exception as e:
            QMessageBox.warning(self, APP, f"한 장 요약본을 만들지 못했습니다.\n\n{e}"); return
        self.statusBar().showMessage(f"한 장 요약본을 만들었습니다: {path}")
        if hasattr(os, "startfile"):
            os.startfile(path)
        return path

    def toggle_onepage(self):
        on = not self.cfg.get("onepage", False); self.cfg["onepage"] = on; save_json("config.json", self.cfg)
        self.statusBar().showMessage("이제 PPT를 저장할 때 한 장 요약본(PDF)도 같은 폴더에 함께 만듭니다." if on else "저장할 때 한 장 요약본을 함께 만들지 않습니다.")
        return on

    def onepage_beside(self, pptx):
        """켜 두었으면 PPT 옆에 한 장 요약본을 만든다. → 덧붙일 안내 글"""
        if not self.cfg.get("onepage"):
            return ""
        try:
            self.onepage_to(os.path.splitext(pptx)[0] + " 한 장 요약.pdf"); return "  한 장 요약본도 함께 만들었습니다."
        except Exception:
            return "  (한 장 요약본은 만들지 못했습니다)"

    def apply_fix(self, r, new):
        self.snap()
        new = [dict(new[0])] + [strip_meta(x) for x in new[1:]]       # 원문과의 묶음·기억 표시는 첫 장에만 남긴다
        self.slides[r:r + 1] = new
        self.refresh_list(r); self.rebuild(); self.touch()
        self.statusBar().showMessage("바꿨습니다. [되돌리기]로 되돌릴 수 있습니다.")

    # ── 상세도 · 시간 맞추기
    def detail_changed(self, i):
        if not self.loading:
            self.opt["detail"] = 2 - i
            self.opt_changed()

    def minutes_at(self, detail, slides=None):
        keep = dict(engine.OPT); slides = self.slides if slides is None else slides
        try:
            engine.set_opt(dict(self.opt, detail=detail))
            return est_seconds(engine.build_pages(slides, self.theme()), slides, self.cfg.get("pace", 1.0)) / 60
        finally:
            engine.set_opt(keep)

    def fit_time(self):
        if not self.slides:
            QMessageBox.information(self, APP, "먼저 슬라이드를 만들어 주세요.")
            return
        want, ok = QInputDialog.getInt(self, "시간 맞추기", "발표 시간은 몇 분인가요?", self.cfg.get("talk", 10), 1, 180)
        if not ok:
            return
        self.cfg["talk"] = want; save_json("config.json", self.cfg)
        full = [x for x in self.slides if "_full" in x]
        if full:                                   # 전에 줄여 둔 내용을 되살려도 시간이 맞으면 먼저 되살릴지 묻는다
            trial = copy.deepcopy(self.slides)
            for x in trial:
                summarize.restore(x)
            if self.minutes_at(2, trial) <= want + 0.5 and QMessageBox.question(self, APP, f"줄여 둔 내용을 모두 되살려도 {want}분 안에 들어옵니다.\n되살릴까요?") == QMessageBox.Yes:
                self.shorten("restore")
        pick, mins = self.fit_to(want); self.note_step("fit", want)
        names = {2: "모두 보이기", 1: "가운데 항목까지", 0: "큰 항목만"}
        lines = "\n".join(f"· {names[d]}: 약 {max(1, round(mins[d]))}분" for d in (2, 1, 0))
        cut = getattr(self, "fit_cut", None)
        if cut:
            lines += f"\n· 큰 항목만 + 장마다 {cut[0]}줄: 약 {max(1, round(cut[1]))}분"
            now = cut[1]
            tail = f"\n\n상세도만으로는 넘쳐서 장마다 {cut[0]}줄로 줄였습니다. 줄인 줄은 발표자 메모에 있고, [되돌리기]로 돌아갑니다."
            if now > want + 0.5:
                tail += f"\n그래도 약 {max(1, round(now - want))}분 넘칩니다. 슬라이드 수를 줄이거나, [도구] → 발표 화면에서 건너뛸 쪽을 안내받으세요."
        elif mins[pick] <= want + 0.5:
            tail = f"\n\n'{names[pick]}'(으)로 맞췄습니다." + ("" if pick == 2 else " 접은 내용은 발표자 메모에 들어 있습니다.")
        else:
            tail = f"\n\n큰 항목만 보여도 약 {max(1, round(mins[0] - want))}분 넘치고, 더 줄일 줄도 없습니다. 슬라이드 수를 줄여 주세요."
        QMessageBox.information(self, APP, f"발표 {want}분 기준 어림\n\n{lines}{tail}\n\n(한 쪽에 20초와 글·메모 읽는 시간으로 어림한 값입니다)")

    # ── 맞춤법 점검 · 기존 PPT 손질
    def spell_check(self):
        if not self.slides:
            QMessageBox.information(self, APP, "먼저 슬라이드를 만들어 주세요.")
            return
        d = SpellDialog(self, self.slides)
        if d.exec() != QDialog.Accepted or not d.chosen:
            return
        self.snap()
        n = 0
        for i, pairs in d.chosen.items():
            s = self.slides[i]
            s["title"] = spell.fix(s["title"], chosen=pairs); s["body"] = spell.fix(s["body"], chosen=pairs); n += len(pairs)
        self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        self.statusBar().showMessage(f"표기 {n}가지를 고쳤습니다. [되돌리기]로 되돌릴 수 있습니다.")

    def retouch_ppt(self, path=""):
        d = RetouchDialog(self, self.cfg, self.opt["logo"] if os.path.exists(self.opt["logo"] or "") else "")
        if path:
            d.load(path)
        d.exec()

    # ── 모양 · 문구 · 틀 · 내보내기
    def shape_changed(self, i):
        if self.loading or self.cur() < 0:
            return
        lines = [l for l in self.body.toPlainText().splitlines() if not engine.SHAPE.match(l)]
        if i > 0:
            lines.insert(0, "[모양] " + ("기본", "2열", "카드")[i - 1])
        self.body.setPlainText("\n".join(lines))

    def shared_dir(self, sub=""):
        sh = self.cfg.get("shared", "")
        return os.path.join(sh, sub) if sh and os.path.isdir(os.path.join(sh, sub)) else ""

    def user_files(self, sub):
        out = []
        for folder in (os.path.join(data_dir(), sub), self.shared_dir(sub)):
            if folder and os.path.isdir(folder):
                out += [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.lower().endswith(".txt")]
        return out

    def fill_samples(self):
        m = self.sample_menu; m.clear()
        for name in SAMPLES:
            m.addAction(name, lambda n=name: self.load_sample(n))
        mine = self.user_files("틀")
        if mine:
            m.addSeparator()
            for p in mine:
                m.addAction("내 틀: " + os.path.splitext(os.path.basename(p))[0], lambda p=p: self.ingest(outline.read_txt(p), "틀을 불러왔습니다"))
        m.addSeparator()
        m.addAction("지금 왼쪽 글을 내 틀로 등록…", self.save_template)

    def save_template(self):
        text = self.src.toPlainText().strip()
        if not text:
            QMessageBox.information(self, APP, "먼저 왼쪽 칸에 틀로 쓸 글을 넣어 주세요.")
            return
        name, ok = QInputDialog.getText(self, APP, "틀 이름을 정해 주세요.")
        name = "".join(c for c in name if c not in '\\/:*?"<>|').strip()
        if ok and name:
            os.makedirs(os.path.join(data_dir(), "틀"), exist_ok=True)
            open(os.path.join(data_dir(), "틀", name + ".txt"), "w", encoding="utf-8").write(text)
            self.statusBar().showMessage(f"'{name}' 틀을 등록했습니다. [예시 · 틀]에서 불러올 수 있습니다.")

    def snips(self):
        out = []
        for p in (os.path.join(data_dir(), "문구.txt"), os.path.join(self.cfg.get("shared", "") or "?", "문구.txt")):
            if os.path.isfile(p):
                out += [l.strip() for l in outline.read_txt(p).splitlines() if l.strip()]
        return list(dict.fromkeys(out))

    def fill_snips(self):
        m = self.snip_menu; m.clear()
        items = self.snips()
        for s in items[:30]:
            m.addAction(s if len(s) <= 40 else s[:38] + "…", lambda s=s: self.body.insertPlainText(s))
        if not items:
            a = m.addAction("등록한 문구가 없습니다"); a.setEnabled(False)
        m.addSeparator()
        m.addAction("내용 칸에서 고른 글을 문구로 등록", self.add_snip)

    def add_snip(self):
        s = self.body.textCursor().selectedText().replace("\u2029", " ").strip()
        if not s:
            QMessageBox.information(self, APP, "내용 칸에서 문구로 등록할 글을 마우스로 끌어 고른 뒤 다시 눌러 주세요.")
            return
        with open(os.path.join(data_dir(), "문구.txt"), "a", encoding="utf-8") as f:
            f.write(s + "\n")
        self.statusBar().showMessage("문구를 등록했습니다.")

    def export_path(self, title, suffix, flt):
        if not self.slides:
            QMessageBox.information(self, APP, "먼저 슬라이드를 만들어 주세요.")
            return ""
        start = os.path.join(self.cfg.get("out", os.path.expanduser("~")), self.safe_name() + suffix)
        path, _ = QFileDialog.getSaveFileName(self, title, start, flt)
        if path:
            self.cfg["out"] = os.path.dirname(path); save_json("config.json", self.cfg)
        return path

    def export_handout(self, per=0):
        if not self.slides:
            QMessageBox.information(self, APP, "먼저 슬라이드를 만들어 주세요.")
            return
        if not per:
            item, ok = QInputDialog.getItem(self, APP, "한 장(A4)에 슬라이드를 몇 개씩 넣을까요?", ["2개", "4개", "6개"], 2, False)
            if not ok:
                return
            per = int(item[0])
        path = self.export_path("PDF로 내보내기", " 유인물.pdf" if per > 1 else ".pdf", "PDF (*.pdf)")
        if not path:
            return
        self.busy(True)
        try:
            write_pdf(path, [p for _, p in self.pages], per)
        except Exception as e:
            self.busy(False); QMessageBox.warning(self, APP, f"PDF를 만들지 못했습니다.\n\n{e}"); return
        self.busy(False)
        self.statusBar().showMessage(f"PDF를 만들었습니다: {path}")
        if hasattr(os, "startfile"):
            os.startfile(path)

    def export_notes(self):
        path = self.export_path("발표 원고 내보내기", " 발표 원고.txt", "글 파일 (*.txt)")
        if path:
            open(path, "w", encoding="utf-8-sig").write(export.notes_text(self.slides))
            self.statusBar().showMessage(f"발표 원고를 만들었습니다: {path}")

    def export_summary(self):
        path = self.export_path("요약 문서 내보내기", " 요약.docx", "워드 (*.docx)")
        if not path:
            return
        try:
            export.summary_docx(self.slides, path)
        except Exception as e:
            QMessageBox.warning(self, APP, f"요약 문서를 만들지 못했습니다.\n\n{e}"); return
        self.statusBar().showMessage(f"요약 문서를 만들었습니다: {path}")

    def talk_minutes(self):
        return max(1, round(est_seconds(self.pages, self.slides, self.cfg.get("pace", 1.0)) / 60))

    # ── 편의 기능
    def restore_window(self):
        g = self.cfg.get("geo")
        scr = QApplication.primaryScreen().availableGeometry() if QApplication.primaryScreen() else None
        if g and scr and len(g) == 4 and g[2] <= scr.width() and g[3] <= scr.height() and scr.contains(g[0] + 40, g[1] + 40):
            self.setGeometry(*g)
        elif scr:
            self.resize(min(1270, scr.width() - 20), min(730, scr.height() - 60))
        if self.cfg.get("max"):
            self.setWindowState(self.windowState() | Qt.WindowMaximized)

    def retitle(self):
        name = os.path.splitext(os.path.basename(self.work_path))[0] if self.work_path else "새 작업"
        self.setWindowTitle(f"{APP} {VERSION}  -  {name}")

    def show_help(self):
        d = QDialog(self); d.setWindowTitle("도움말"); d.resize(760, 620)
        v = QVBoxLayout(d); v.setContentsMargins(14, 14, 14, 14)
        t = QPlainTextEdit(HELP); t.setReadOnly(True); v.addWidget(t)
        b = QPushButton("닫기", objectName="primary"); b.clicked.connect(d.accept); v.addWidget(b)
        d.exec()

    def size_line(self, page):
        """지금 쪽의 글자 크기가 뒷자리에서 읽히는지 한 줄로 알려 준다."""
        idx, pg = page
        if not (0 <= idx < len(self.slides)) or self.slides[idx].get("kind") in ("표지", "간지", "맺음"):
            return ""
        need = self.need_pt(); dist = self.cfg.get("room", {}).get("dist", 20)
        main = self.page_main(pg); sizes = self.page_sizes(pg)
        if not sizes:
            return ""
        small = min(sizes); what = f"본문 글자 {main:g}pt" if main else f"표 · 차트 글자 {small:g}pt"
        got = main or small
        if got + 0.5 >= need:
            verdict, col = "읽힙니다", "#15803D"
        elif got >= need * 0.8:
            verdict, col = "조금 작습니다", "#B45309"
        else:
            verdict, col = "작습니다", "#B91C1C"
        tail = f" · 가장 작은 글자 {small:g}pt" if main and small < main else ""
        return f"<span style='color:{col}'>이 쪽 {what}{tail}  ·  맨 뒷자리({dist:g}m) 기준 {need:.0f}pt 이상  →  <b>{verdict}</b></span>"

    def overview(self):
        """전체 미리보기"""
        if not self.pages:
            return
        d = OverviewDialog(self, self.pages, self.page_i, "" if self.slides else "아직 내용이 없어 견본을 보여 줍니다.")
        if d.exec() == QDialog.Accepted:
            self.page_i = min(d.i, len(self.pages) - 1); idx = self.pages[self.page_i][0]
            if self.slides and 0 <= idx < len(self.slides) and self.cur() != idx:
                keep = self.page_i; self.lst.setCurrentRow(idx); self.page_i = keep
            self.show_page()
            if d.big:
                self.big_preview()

    # ── 5.5: 그래프 자동 추천 · 엑셀 대시보드
    @staticmethod
    def list_series(sl):
        """목록에 '항목: 숫자' 꼴로 적힌 숫자들 → (항목들, [(이름, 값들, 단위)], 시기 순서인가). 그래프로 그릴 만하지 않으면 ([], [], False)"""
        items = [x for _, x in engine.parse_items(engine.body_lines(sl.get("body", "")))]
        pairs = [(engine.plain(a), numcheck.num(b)) for a, b in (engine.split_pair(x) for x in items) if a and b]
        pairs = [(a, v) for a, v in pairs if v]
        if not (3 <= len(pairs) <= 10) or len(pairs) < len(items) * 0.6 or len({v[1] for _, v in pairs}) != 1:
            return [], [], False
        cats = [a for a, _ in pairs]
        timed = sum(1 for c in cats if re.search(r"\d\s*(?:월|분기|년|주|일)|상반기|하반기", c)) >= len(cats) * 0.6
        return cats, [("값", [v[0] for _, v in pairs], pairs[0][1][1])], timed

    def chart_advice(self):
        """그래프로 보여 주면 좋은 표 → [(장 번호, 그래프 종류, 까닭, 차트 내용 글)]"""
        out = []
        for r, sl in enumerate(self.slides):
            if sl.get("kind") == "목록":                    # 문장 속 숫자: '항목: 숫자' 꼴이 세 줄 넘게 이어지면 그래프로 권한다
                cats, ser, timed = self.list_series(sl)
                nxt = self.slides[r + 1] if r + 1 < len(self.slides) else None
                if cats and not (nxt is not None and nxt.get("kind") == "차트" and nxt.get("title", "").startswith(sl.get("title", "")[:6])):
                    kind, why = insight.chart_type(cats, ser, timed)
                    out.append((r, kind, "목록에 적힌 숫자입니다. " + why, insight.chart_body(cats, ser, kind)))
                continue
            if sl.get("kind") != "표":
                continue
            cats, ser, timed = insight.series_of(sl, other=True)
            if not (2 <= len(cats) <= 10) or not ser:
                continue
            nxt = self.slides[r + 1] if r + 1 < len(self.slides) else None
            if nxt is not None and nxt.get("kind") in ("차트", "대시보드") and nxt.get("title", "").startswith(sl.get("title", "")[:6]):
                continue
            kind, why = insight.chart_type(cats, ser, timed)
            out.append((r, kind, why, insight.chart_body(cats, ser, kind)))
        return out

    def auto_charts(self, mode=None):
        """그래프 자동 추천: 숫자가 든 표를 찾아 어울리는 그래프를 권하고 만들어 준다. mode: 'add'(표 옆에 넣기) · 'swap'(표를 바꾸기)"""
        if not self.need_slides():
            return 0
        adv = self.chart_advice()
        if not adv:
            if mode is None:
                QMessageBox.information(self, APP, "그래프로 바꿀 만한 표가 없습니다.\n\n숫자가 든 표(항목 2~10개)가 있으면 어울리는 그래프를 권해 드립니다.\n엑셀 숫자는 [표 · 차트 넣기]나 [엑셀로 대시보드 만들기]로 넣을 수 있습니다.")
            return 0
        if mode is None:
            lines = "\n".join(f"· {r + 1:02d}장 '{self.slides[r]['title'][:16]}'  →  {k} 그래프\n   {why}" for r, k, why, _ in adv[:8])
            box = QMessageBox(QMessageBox.Question, APP, f"그래프로 보여 주면 좋은 표가 {len(adv)}개 있습니다.\n\n{lines}", parent=self)
            b1 = box.addButton("표 다음에 그래프 장 넣기", QMessageBox.AcceptRole); b2 = box.addButton("표를 그래프로 바꾸기", QMessageBox.AcceptRole); box.addButton("닫기", QMessageBox.RejectRole)
            box.exec(); mode = {b1: "add", b2: "swap"}.get(box.clickedButton())
            if not mode:
                return 0
        self.snap()
        for r, kind, why, body in reversed(adv):
            sl = self.slides[r]
            if mode == "swap" and sl.get("kind") == "표":
                keep = [l for l in sl.get("body", "").splitlines() if engine.MEMO.match(l)]
                sl["kind"] = "차트"; sl["body"] = "\n".join([body] + keep)
            else:
                self.slides.insert(r + 1, dict(kind="차트", title=sl.get("title", "") + " (그래프)", body=body))
        self.refresh_list(adv[0][0] + (1 if mode == "add" else 0)); self.rebuild(); self.touch()
        self.statusBar().showMessage(f"그래프 {len(adv)}개를 만들었습니다. 종류는 그 장의 내용 첫 줄([막대] · [꺾은선] · [도넛] 등)을 바꾸면 달라집니다. [되돌리기]로 돌아갑니다.")
        return len(adv)

    def excel_dashboard(self, path=""):
        """엑셀 파일의 시트들을 읽어 지표 카드와 그래프를 한 장에 모은 대시보드 장을 만든다."""
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "대시보드로 만들 엑셀 고르기", self.cfg.get("dir", ""), "엑셀 · CSV (*.xlsx *.xlsm *.csv)")
        if not path:
            return None
        self.busy(True)
        try:
            grids = grids_from_file(path)
        except Exception as e:
            self.busy(False); QMessageBox.warning(self, APP, f"엑셀을 읽지 못했습니다.\n\n{e}"); return None
        self.busy(False)
        kpis, panels = [], []
        for name, rows in grids:
            sl = dict(kind="표", title=name, body="\n".join(" | ".join(r) for r in rows))
            cats, ser, timed = insight.series_of(sl, other=True)
            if len(cats) < 2 or not ser:
                continue
            cats, ser = cats[:8], [(n, v[:8], u) for n, v, u in ser]
            kind, _ = insight.chart_type(cats, ser, timed)
            panels.append(f"[{kind}] {name}\n" + "\n".join(insight.chart_body(cats, ser, kind).splitlines()[1:]))
            n, vals, unit = ser[0]; label = name if len(grids) > 1 else n
            best = cats[max(range(len(vals)), key=lambda i: vals[i])]
            if len(kpis) >= 4:
                continue
            if timed:
                a, b = vals[0], vals[-1]; p = insight.pct(a, b)
                move = (f"{cats[0]} 대비 " + (f"{abs(p):.0f}% " if p is not None and unit not in ("%", "퍼센트") else insight.fmt(abs(b - a), "%p" if unit in ("%", "퍼센트") else unit) + " ") + ("증가" if b > a else "감소")) if a != b else "변동 없음"
                kpis.append(f"[지표] {label} ({cats[-1]}) | {insight.fmt(b, unit)} | {move}")
            elif unit in ("%", "퍼센트"):
                kpis.append(f"[지표] {label} 평균 | {insight.fmt(round(sum(vals) / len(vals), 1), unit)} | 가장 높은 항목: {best}")
            else:
                kpis.append(f"[지표] {label} 합계 | {insight.fmt(sum(vals), unit)} | 가장 많은 항목: {best}")
        if not panels:
            QMessageBox.information(self, APP, "이 엑셀에서는 그래프로 그릴 숫자 표를 찾지 못했습니다.\n\n시트마다 첫 줄은 제목 줄, 첫 칸은 항목 이름, 나머지 칸은 숫자인 표여야 합니다. (시트 4개 · 항목 8개까지)")
            return None
        if len(kpis) < 2:
            kpis = kpis[:1]
        title = os.path.splitext(os.path.basename(path))[0][:24] + " 한눈에"
        sl = dict(kind="대시보드", title=title, body="\n".join(kpis + panels[:3 if kpis else 4]), _xl_dash=path)
        self.cfg["dir"] = os.path.dirname(path); save_json("config.json", self.cfg)
        self.insert_slide(sl)
        more = len(panels) - (3 if kpis else 4)
        self.statusBar().showMessage(f"대시보드 장을 만들었습니다: 지표 {len(kpis)}개 · 그래프 {min(len(panels), 3 if kpis else 4)}개" + (f"  (시트가 많아 {more}개는 넣지 않았습니다)" if more > 0 else "") + "  내용 칸에서 숫자와 이름을 고칠 수 있습니다.")
        return sl

    def big_preview(self):
        if self.pages:
            d = BigPreview(self, self.pages, self.page_i); d.exec()
            self.page_i = d.i; self.show_page()

    def list_menu(self, pos):
        if self.cur() < 0:
            return
        m = QMenu(self)
        for name, fn in (("위로  (Alt+↑)", lambda: self.move(-1)), ("아래로  (Alt+↓)", lambda: self.move(1)), ("추가  (Insert)", self.add),
                         ("복제  (Ctrl+D)", self.clone), ("삭제  (Delete)", self.delete)):
            m.addAction(name, fn)
        m.addAction("이 장만 예전 모습으로…", self.slide_versions)
        hid = self.slides[self.cur()].get("_hide")
        m.addAction("숨김 풀기" if hid else "이 장 숨기기  (슬라이드 쇼에서 건너뛰기)", self.toggle_hide)
        m.addSeparator()
        sub = m.addMenu("종류 바꾸기")
        for k in engine.KINDS:
            sub.addAction(k, lambda k=k: self.kind.setCurrentText(k))
        m.exec(self.lst.viewport().mapToGlobal(pos))

    def toggle_hide(self):
        """이 장을 숨긴다: PPT에는 들어가지만 슬라이드 쇼에서는 건너뛴다. (파워포인트의 '슬라이드 숨기기')"""
        r = self.cur()
        if r < 0:
            return
        self.snap(); sl = self.slides[r]
        if sl.get("_hide"):
            sl.pop("_hide")
        else:
            sl["_hide"] = True
        self.lst.set_row(r, sl); self.rebuild(); self.touch()
        self.statusBar().showMessage("이 장을 숨겼습니다. 저장한 PPT에는 들어 있지만 슬라이드 쇼에서는 건너뜁니다. 발표 시간에도 넣지 않습니다." if sl.get("_hide") else "숨김을 풀었습니다.")

    def find_replace(self):
        if not self.slides:
            QMessageBox.information(self, APP, "먼저 슬라이드를 만들어 주세요.")
            return
        d = QDialog(self); d.setWindowTitle("찾아 바꾸기 - 모든 슬라이드")
        g = QGridLayout(d); g.setContentsMargins(16, 14, 16, 14); g.setHorizontalSpacing(10); g.setVerticalSpacing(8)
        a, b = QLineEdit(), QLineEdit(); a.setMinimumWidth(300)
        a.setToolTip("찾을 낱말을 넣습니다."); b.setToolTip("바꿀 낱말을 넣습니다. 비우면 찾은 낱말을 지웁니다.")
        g.addWidget(QLabel("찾을 말", objectName="field"), 0, 0); g.addWidget(a, 0, 1)
        g.addWidget(QLabel("바꿀 말", objectName="field"), 1, 0); g.addWidget(b, 1, 1)
        keep = QCheckBox("다음 문서에도 먼저 적용  (고침 기억)"); keep.setToolTip("켜면 이 낱말 바꾸기를 기억해, 다음에 만드는 문서에서도 자동으로 바꿉니다.")
        g.addWidget(keep, 2, 1)
        ok = QPushButton("모두 바꾸기", objectName="primary"); ok.clicked.connect(d.accept); g.addWidget(ok, 3, 0, 1, 2)
        if d.exec() != QDialog.Accepted or not a.text():
            return
        old, new = a.text(), b.text()
        if keep.isChecked():
            self.book.add_text(old, new)
        n = sum(s["title"].count(old) + s["body"].count(old) for s in self.slides)
        if not n:
            QMessageBox.information(self, APP, f"'{old}'을(를) 찾지 못했습니다.")
            return
        self.snap()
        for s in self.slides:
            s["title"] = s["title"].replace(old, new); s["body"] = s["body"].replace(old, new)
        self.refresh_list(max(self.cur(), 0)); self.rebuild(); self.touch()
        self.statusBar().showMessage(f"{n}곳을 바꿨습니다. [되돌리기]로 되돌릴 수 있습니다.")

    def busy(self, on):
        if on:
            QApplication.setOverrideCursor(Qt.WaitCursor); QApplication.processEvents()
        else:
            QApplication.restoreOverrideCursor()

    def ask_mode(self):
        """왼쪽에 이미 글이 있을 때: 바꿀지, 덧붙일지 묻는다. → 'replace' / 'append' / ''"""
        if not self.src.toPlainText().strip() and not self.slides:
            return "replace"
        box = QMessageBox(QMessageBox.Question, APP, "이미 넣어 둔 내용이 있습니다. 어떻게 할까요?", QMessageBox.NoButton, self)
        b1 = box.addButton("뒤에 덧붙이기", QMessageBox.AcceptRole); b2 = box.addButton("새 내용으로 바꾸기", QMessageBox.DestructiveRole)
        box.addButton("취소", QMessageBox.RejectRole); box.setDefaultButton(b1)
        box.exec()
        return "append" if box.clickedButton() is b1 else "replace" if box.clickedButton() is b2 else ""

    def ingest(self, text, label):
        """읽어 온 글을 넣는다. 덧붙일 때는 다듬어 둔 슬라이드를 그대로 두고 뒤에 잇는다."""
        mode = self.ask_mode()
        if not mode:
            return
        if mode == "replace":
            kind = ""
            if self.cfg.get("smart", True):               # 문서 종류를 알아보면 그 틀에 맞춰 먼저 묶는다
                kind, _ = auto.detect(text); framed = auto.frame(text, kind) if kind else ""
                text, kind = (framed, kind) if framed else (text, "")
            self.set_source(text); self.split(force=True)
            if self.slides and self.cfg.get("smart", True):
                did = self.smart_pass(quiet=True, keep_undo=True)
                label += (f"  ·  '{kind}' 틀로 묶음" if kind else "") + (f"  ·  알아서 다듬음: {', '.join(did[:3])}" if did else "")
            if self.slides and self.cfg.get("coach", True) and not self.replaying:
                QTimer.singleShot(0, self.open_coach)
        else:
            self.snap()
            new = outline.parse_outline(text)
            if new and self.slides and new[0]["kind"] == "표지":
                new[0]["kind"] = "간지"
            self.finalize(new)
            first = len(self.slides)
            self.slides += new
            self.set_source((self.src.toPlainText().rstrip() + "\n\n" + text.strip()).strip())
            self.refresh_list(first); self.rebuild(); self.touch()
        self.statusBar().showMessage(f"{label}  →  슬라이드 {len(self.slides)}장")

    # ── 작업 상태 · 자동 저장
    def state(self):
        return dict(version=VERSION, slides=self.slides, opt=self.opt, design=self.designs.currentRow(), followups=self.followups,
                    src_files=self.src_files, split_text=self.split_text, ledger=self.ledger,
                    template=self.template, source=self.src.toPlainText())

    def set_state(self, st):
        self.loading = True
        self.slides = [dict({k: v for k, v in s.items() if k.startswith("_")}, kind=s.get("kind", "목록") if s.get("kind") in engine.KINDS else "목록",
                            title=s.get("title", ""), body=s.get("body", "")) for s in st.get("slides", [])]
        self.opt.clear(); self.opt.update(engine.DEFAULT_OPT); self.opt.update({k: v for k, v in st.get("opt", {}).items() if k in engine.DEFAULT_OPT})
        engine.set_opt(self.opt)
        self.src_files = [list(x) for x in st.get("src_files", []) if isinstance(x, (list, tuple)) and len(x) == 2]
        self.split_text = st.get("split_text", st.get("source", ""))
        self.ledger = {str(k): [float(v[0]), str(v[1])] for k, v in (st.get("ledger") or {}).items() if isinstance(v, (list, tuple)) and len(v) == 2} or lineage.snapshot(self.slides)
        self.src.setPlainText(st.get("source", "")); self.followups = [n for n in st.get("followups", []) if isinstance(n, dict)]
        self.template = st.get("template", "") if os.path.exists(st.get("template", "") or "") else ""
        self.b_tpl.setText(f"내 양식: {os.path.basename(self.template)}  (끄려면 디자인을 고르세요)" if self.template else "내 양식 불러오기 (.pptx)")
        d = st.get("design", 0)
        self.designs.setCurrentRow(d if 0 <= d < len(engine.THEMES) else 0); self.last_design = self.designs.currentRow()
        self.detail.setCurrentIndex(2 - self.opt.get("detail", 2)); self.a_apx.setChecked(self.opt.get("appendix", True)); self.a_prog.setChecked(self.opt.get("progress", False))
        self.loading = False
        self.undo = []
        self.refresh_list(0); self.rebuild()

    def touch(self, *_):
        if not self.loading:
            self.dirty = True; self.bundled = False; self.saver.start()
            self.update_next()

    def autosave(self):
        save_json("이어하기.json", self.state())

    def offer_resume(self):
        st = load_json("이어하기.json", {})
        if st.get("slides") or st.get("source", "").strip():
            if QMessageBox.question(self, APP, "지난번에 하던 작업이 남아 있습니다.\n이어서 할까요?\n\n('아니요'를 누르면 남은 작업을 지우고 새로 시작합니다)") == QMessageBox.Yes:
                self.set_state(st)
            else:
                save_json("이어하기.json", {})

    def new_work(self):
        if (self.slides or self.src.toPlainText().strip()) and QMessageBox.question(self, APP, "지금 작업을 비우고 새로 시작할까요?") != QMessageBox.Yes:
            return
        self.work_path = ""; self.last_ppt = ""
        self.trail = []
        self.set_state(dict(opt=dict(engine.DEFAULT_OPT, **load_json("기본설정.json", {}))))
        self.autosave(); self.retitle()

    def save_work(self):
        path = self.work_path
        if not path:
            name = self.safe_name()
            path, _ = QFileDialog.getSaveFileName(self, "작업 저장", os.path.join(self.cfg.get("out", os.path.expanduser("~")), name + ".pptwork"), WORK)
            if not path:
                return
            if not path.lower().endswith(".pptwork"):
                path += ".pptwork"
        try:
            json.dump(self.state(), open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception as e:
            QMessageBox.warning(self, APP, f"작업을 저장하지 못했습니다.\n\n{e}")
            return
        self.work_path = path; self.remember(path); self.retitle()
        self.statusBar().showMessage(f"작업을 저장했습니다: {path}" + self.learn_commit())

    def open_work(self, path=""):
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "작업 열기", self.cfg.get("out", ""), WORK)
        if not path:
            return
        try:
            st = json.load(open(path, encoding="utf-8"))
        except Exception as e:
            QMessageBox.warning(self, APP, f"작업 파일을 열지 못했습니다.\n\n{e}")
            return
        self.set_state(st); self.work_path = path; self.last_ppt = ""; self.remember(path); self.retitle()
        self.statusBar().showMessage(f"작업을 열었습니다: {path}")

    def remember(self, path):
        rec = [p for p in self.cfg.get("recent", []) if p != path]
        self.cfg["recent"] = [path] + rec[:7]; save_json("config.json", self.cfg)

    def fill_recent(self):
        self.recent_menu.clear()
        rec = [p for p in self.cfg.get("recent", []) if os.path.exists(p)]
        if not rec:
            a = self.recent_menu.addAction("최근에 저장한 작업이 없습니다"); a.setEnabled(False)
        for p in rec:
            self.recent_menu.addAction(os.path.basename(p), lambda p=p: self.open_work(p))

    def safe_name(self):
        t = self.slides[0]["title"] if self.slides else ""
        return "".join(c for c in (t or "발표 자료") if c not in '\\/:*?"<>|()').strip() or "발표 자료"

    def snap(self):
        for x in self.slides:                       # 장마다 이름표를 붙여 둔다 (이 장만 예전 모습으로 되돌릴 때 같은 장을 찾는 데 쓴다)
            if "_id" not in x:
                self.next_id = getattr(self, "next_id", 0) + 1; x["_id"] = f"{int(time.time()) % 100000}-{self.next_id}"
        self.undo.append(copy.deepcopy(self.slides)); del self.undo[:-40]

    def undo_last(self):
        if not self.undo:
            self.statusBar().showMessage("되돌릴 것이 없습니다.")
            return
        self.slides = self.undo.pop()
        self.refresh_list(min(max(self.cur(), 0), len(self.slides) - 1)); self.rebuild(); self.touch()

    # ── 내용 넣기
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.load_files(paths)

    def pick_file(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "파일 불러오기 (여러 개 고를 수 있습니다)", self.cfg.get("dir", ""), FILTER)
        if paths:
            self.load_files(paths)

    def load_files(self, paths):
        if len(paths) == 1 and paths[0].lower().endswith(".pptwork"):
            self.open_work(paths[0]); return
        if len(paths) == 1 and paths[0].lower().endswith(".pptx"):
            st = engine.read_work(paths[0])
            if st and QMessageBox.question(self, APP, "이 프로그램으로 만든 PPT입니다.\n만들 때 다듬던 상태 그대로 불러올까요?\n\n"
                                           "(파워포인트에서 따로 고친 내용이 있으면 찾아서 반영할지 이어서 묻습니다.\n'아니요'를 누르면 PPT의 글을 읽어 옵니다)") == QMessageBox.Yes:
                self.set_state(st); self.work_path = ""; self.last_ppt = paths[0]; self.retitle(); self.touch()
                self.pull_edits(paths[0], quiet=True)
                return
        pics = [p for p in paths if p.lower().endswith(outline.IMAGES)]
        if pics and len(pics) == len(paths) and self.slides:      # 그림만 놓으면 그림 슬라이드를 덧붙임
            for p in pics:
                self.add_picture_slide(p)
            return
        self.busy(True)
        try:
            text, errors = outline.read_files(paths)
        finally:
            self.busy(False)
        if errors:
            QMessageBox.warning(self, APP, "읽지 못한 파일이 있습니다.\n\n" + "\n".join(errors))
        if not text.strip():
            return
        self.cfg["dir"] = os.path.dirname(paths[0]); save_json("config.json", self.cfg)
        if not (self.slides and self.src.toPlainText().strip()):      # 덧붙이는 경우가 아니면, 어느 파일에서 왔는지 기억해 둔다 ([새로 고침]에 씀)
            self.remember_files(paths)
        self.ingest(text, f"파일 {len(paths)}개를 불러왔습니다")

    def load_sample(self, name):
        self.ingest(SAMPLES[name], f"'{name}'을(를) 불러왔습니다")

    def set_source(self, text):
        c = self.src.textCursor(); c.select(QTextCursor.Document); c.insertText(text)   # Ctrl+Z로 되돌릴 수 있게

    def split(self, force=False):
        text = self.src.toPlainText()
        if not text.strip():
            QMessageBox.information(self, APP, "먼저 왼쪽 칸에 내용을 넣어 주세요.")
            return
        if self.slides and not force and QMessageBox.question(self, APP, "지금 다듬고 있는 슬라이드를 지우고 왼쪽 글로 다시 나눌까요?\n([되돌리기]로 되돌릴 수 있습니다)") != QMessageBox.Yes:
            return
        self.snap()
        self.slides = outline.parse_outline(text); self.split_text = text
        done = self.finalize(self.slides); self.ledger = lineage.snapshot(self.slides)
        self.refresh_list(0); self.rebuild(); self.touch()
        tip = "  ·  순서 제안이 있습니다. (둘째 줄 [다음 할 일])" if any("차근차근" in o[0] for o in flow.suggestions(self.slides)) else ""
        self.statusBar().showMessage(f"슬라이드 {len(self.slides)}장으로 나눴습니다." + (f"  전에 고친 것 {len(done)}곳을 먼저 적용했습니다. (목록의 '기억' 표시)" if done else "") + tip)

    def auto_tidy(self):
        text = self.src.toPlainText()
        if not text.strip():
            QMessageBox.information(self, APP, "먼저 왼쪽 칸에 정리할 내용을 넣어 주세요.")
            return
        self.set_source(outline.tidy_text(text))
        self.statusBar().showMessage("긴 문장을 항목으로 나누고 끝말을 짧게 다듬었습니다. 되돌리려면 왼쪽 칸에서 Ctrl+Z를 누르세요.")
        self.split()

    # ── 캡처 · 그림
    def paste_capture(self):
        img = QApplication.clipboard().image()
        if img.isNull():
            QMessageBox.information(self, APP, "붙여넣을 그림이 없습니다.\n\nWin+Shift+S로 화면을 캡처한 뒤 다시 눌러 주세요.\n그림 파일을 이 창에 끌어다 놓아도 됩니다.")
            return
        self.add_capture(img)

    def add_capture(self, img):
        if img is None or img.isNull():
            return
        path = os.path.join(data_dir(), "그림", time.strftime("캡처_%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}.png")
        if not img.save(path, "PNG"):
            QMessageBox.warning(self, APP, "캡처 그림을 저장하지 못했습니다.")
            return
        r = self.cur()
        if r >= 0 and self.slides[r]["kind"] == "그림":
            self.snap(); self.body.setPlainText(("[그림] " + path + "\n" + self.body.toPlainText()).strip())
        else:
            self.add_picture_slide(path)
        self.statusBar().showMessage("캡처 그림을 넣었습니다.")

    def add_picture_slide(self, path):
        self.snap()
        r = self.cur() + 1 if self.slides else 0
        self.slides.insert(r, dict(kind="그림", title="", body="[그림] " + path))
        self.refresh_list(r); self.rebuild(); self.touch()

    def gallery(self):
        if self.cur() < 0:
            QMessageBox.information(self, APP, "먼저 그림을 넣을 슬라이드를 골라 주세요.")
            return
        t = engine.themed(self.theme())
        d = Gallery(self, t["accent"] if t["layout"] == "dark" else t["primary"], self.cfg.get("shared", ""))
        d.artChosen.connect(self.apply_art); d.photoChosen.connect(self.apply_photo)
        d.exec()

    def apply_art(self, name):
        r = self.cur()
        if r < 0:
            return
        s = self.slides[r]
        if s["kind"] not in ART_KINDS:
            QMessageBox.information(self, APP, f"'{s['kind']}' 종류에는 그림 모음의 그림이 들어가지 않습니다.\n표지 · 간지 · 목록 · 맺음 · 그림 종류에서 쓸 수 있습니다.")
            return
        self.snap()
        lines = [l for l in self.body.toPlainText().splitlines() if not engine.ART.match(l)]
        if s["kind"] == "그림":
            if name in art.ICONS:
                t = engine.themed(self.theme()); c = t["accent"] if t["layout"] == "dark" else t["primary"]
                src = art.icon(name, c, engine.mix("FFFFFF", c, 0.35), 512)
                dst = os.path.join(data_dir(), "그림", f"그림모음_{name}_{c}.png")
                shutil.copyfile(src, dst)
                lines.insert(0, "[그림] " + dst)
        elif name != "자동":
            lines.insert(0, "[삽화] " + name)
        self.body.setPlainText("\n".join(lines))
        self.statusBar().showMessage(f"그림 모음: '{name}'을(를) 적용했습니다.")

    def apply_photo(self, path):
        r = self.cur()
        if r >= 0 and self.slides[r]["kind"] == "그림":
            self.snap(); self.body.setPlainText(("[그림] " + path + "\n" + self.body.toPlainText()).strip())
        else:
            self.add_picture_slide(path)

    def pick_picture(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "그림 고르기 (4장까지)", self.cfg.get("dir", ""), "그림 (*.png *.jpg *.jpeg *.bmp *.gif)")
        if paths:
            self.body.setPlainText("\n".join(["[그림] " + p for p in paths] + [self.body.toPlainText()]).strip())

    # ── 슬라이드 목록
    def refresh_list(self, row=None):
        self.loading = True
        self.lst.fill(self.slides, self.check())
        self.lst.mark(self.check(), self.notes_of())
        self.loading = False
        has = bool(self.slides)
        for w in (self.kind, self.title, self.body, self.shape, self.b_snip, self.b_fix):
            w.setEnabled(has)
        if has:
            self.lst.setCurrentRow(min(row or 0, len(self.slides) - 1))
        else:
            self.loading = True; self.title.clear(); self.body.clear(); self.loading = False
            self.hint.setText("왼쪽에서 [슬라이드로 나누기]를 누르거나 [추가]로 한 장씩 만들 수 있습니다.")
            self.b_pic.setEnabled(False); self.b_gal.setEnabled(False); self.b_sug.hide(); self.b_note.hide(); self.b_bank.hide()

    def cur(self):
        r = self.lst.currentRow()
        return r if 0 <= r < len(self.slides) else -1

    def select(self, r):
        if self.loading or r < 0 or r >= len(self.slides):
            return
        s = self.slides[r]
        self.loading = True
        self.kind.setCurrentText(s["kind"]); self.title.setText(s["title"]); self.body.setPlainText(s["body"])
        sh = engine.slide_shape(s["body"])
        self.shape.setCurrentIndex(("기본", "2열", "카드").index(sh) + 1 if sh in ("기본", "2열", "카드") else 0)
        self.loading = False
        self.edit_snapped = False
        for k_, v_ in lineage.snapshot(self.slides).items():          # 새로 생긴 표 · 차트의 숫자를 원본으로 적어 둔다 (이미 적은 값은 건드리지 않는다)
            self.ledger.setdefault(k_, v_)
        self.show_hint(s); self.goto_slide(r)

    def show_hint(self, s):
        text = HINTS[s["kind"]] + ("" if s["kind"] in ("표지", "간지", "맺음") else MEMO_HINT)
        issues = self.check().get(self.cur(), [])
        self.cur_issues = list(issues)
        if issues:
            text += "<br>" + " · ".join(f"<a href='fix:{k}' style='color:#C2410C; font-weight:bold'>확인: {html.escape(m)}</a>" for k, m in enumerate(issues)) + "  <span style='color:#6B7280'>(누르면 바로 고칩니다)</span>"
        self.hint.setText(text)
        self.b_pic.setEnabled(s["kind"] == "그림"); self.b_gal.setEnabled(s["kind"] in ART_KINDS)
        self.shape.setEnabled(s["kind"] == "목록")
        sug = engine.suggest(s)
        self.b_sug.setVisible(bool(sug)); self.b_sug.setProperty("kind", sug)
        if sug:
            self.b_sug.setText(f"추천: 이 장은 '{sug}'(으)로 보여 주면 더 잘 읽힙니다.  눌러서 바꾸기")
        note = ""
        if s.get("_mark") == "충돌" and "_new" in s:
            note = "충돌: 원문도 바뀌고 내가 손본 것도 있습니다.  눌러서 나란히 보고 고르기"
        elif self.rule_live(s):
            pre = s.get("_pre", ["", ""])
            now = s["kind"] + (f" · {learn.shape_of(s)}" if learn.shape_of(s) else "")
            note = f"기억: 전에 고친 대로 '{pre[0]}' → '{now}'(으)로 먼저 바꿨습니다.  눌러서 원래대로"
        self.b_note.setVisible(bool(note)); self.b_note.setText(note)
        hit = self.bank.search(s["title"], 1) if len(s["title"].strip()) >= 2 and not s["body"].strip() and s["kind"] not in ("표지", "간지", "맺음") else []
        self.b_bank.setVisible(bool(hit) and hit[0][0] >= 0.45)
        if hit:
            self.b_bank.setText(f"은행: 전에 만든 비슷한 장이 있습니다 — '{hit[0][1]['title'][:24]}'  눌러서 보기")
        self.b_note.setToolTip("개정본과 내가 손본 것을 실제 모습으로 나란히 보여 줍니다." if note.startswith("충돌") else "먼저 적용한 고침을 되돌립니다. 두 번 넘게 되돌리면 이 규칙은 스스로 꺼집니다.")

    def take_suggestion(self):
        k = self.b_sug.property("kind")
        if k:
            self.kind.setCurrentText(k)

    def kind_changed(self, *_):
        self.edited()

    def edited(self, *_):
        r = self.cur()
        if self.loading or r < 0:
            return
        if not self.edit_snapped:             # 이 장을 고치기 전 상태를 한 번 담아 둔다 ([되돌리기]용)
            self.snap(); self.edit_snapped = True
        s = self.slides[r]
        s["kind"], s["title"], s["body"] = self.kind.currentText(), self.title.text(), self.body.toPlainText()
        if s.get("_mark") in ("갱신", "새로"):
            s.pop("_mark")
        self.lst.set_row(r, s); self.show_hint(s)
        self.rebuild(); self.goto_slide(r); self.touch()

    def reorder(self, order):
        self.snap()
        cur = self.lst.currentRow()
        self.slides = [self.slides[i] for i in order]
        self.refresh_list(max(cur, 0)); self.rebuild(); self.touch()

    def move(self, d):
        r = self.cur(); n = r + d
        if r < 0 or not 0 <= n < len(self.slides):
            return
        self.snap()
        self.slides[r], self.slides[n] = self.slides[n], self.slides[r]
        self.refresh_list(n); self.rebuild(); self.touch()

    def add(self):
        self.snap()
        r = self.cur() + 1 if self.slides else 0
        self.slides.insert(r, dict(kind="목록" if self.slides else "표지", title="", body=""))
        self.refresh_list(r); self.rebuild(); self.title.setFocus(); self.touch()

    def clone(self):
        r = self.cur()
        if r >= 0:
            self.snap(); self.slides.insert(r + 1, strip_meta(self.slides[r])); self.refresh_list(r + 1); self.rebuild(); self.touch()

    def delete(self):
        r = self.cur()
        if r >= 0:
            self.snap(); del self.slides[r]; self.refresh_list(max(0, r - 1)); self.rebuild(); self.touch()

    # ── 디자인 · 일괄 설정 · 미리보기
    def theme(self):
        r = self.designs.currentRow()
        return engine.THEMES[r if 0 <= r < len(engine.THEMES) else 0]

    def fill_designs(self, row=None):
        """디자인 목록을 다시 채운다. 맨 끝은 [+ 서식 따오기] 칸."""
        d = self.designs; d.blockSignals(True); d.clear()
        for i, t in enumerate(engine.THEMES, 1):
            pm = thumbnail(t); ic = QIcon(); ic.addPixmap(pm, QIcon.Normal); ic.addPixmap(pm, QIcon.Selected)
            it = QListWidgetItem(ic, f"{i:02d} {t['name']}"); it.setTextAlignment(Qt.AlignHCenter)
            it.setToolTip(f"'{t['name']}' 디자인으로 바꿉니다." + ("\n따온 서식입니다. 마우스 오른쪽 단추로 지울 수 있습니다." if t.get("user") else "")); d.addItem(it)
        pm = QPixmap(148, 83); pm.fill(QColor("#F3F4F6")); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#9CA3AF"), 2, Qt.DashLine)); p.drawRect(2, 2, 143, 78)
        f = QFont(engine.OPT["font"]); f.setPixelSize(38); p.setFont(f); p.setPen(QColor("#2563EB")); p.drawText(QRectF(0, 0, 148, 80), Qt.AlignCenter, "+"); p.end()
        ic = QIcon(); ic.addPixmap(pm, QIcon.Normal); ic.addPixmap(pm, QIcon.Selected)
        it = QListWidgetItem(ic, "서식 따오기"); it.setTextAlignment(Qt.AlignHCenter)
        it.setToolTip("마음에 드는 PPT 파일을 고르면 색 · 글꼴 · 표지와 맺음 그림을 읽어 새 서식으로 넣습니다.\n그 파일의 글과 표 같은 내용은 가져오지 않습니다."); d.addItem(it)
        row = self.last_design if row is None else row
        self.last_design = row if 0 <= row < len(engine.THEMES) else 0
        d.setCurrentRow(self.last_design); d.blockSignals(False)

    def design_menu(self, pos):
        it = self.designs.itemAt(pos); r = self.designs.row(it) if it else -1
        if not (0 <= r < len(engine.THEMES)) or not engine.THEMES[r].get("user"):
            return
        m = QMenu(self); m.addAction(f"'{engine.THEMES[r]['name']}' 서식 지우기", lambda: self.drop_theme(r)); m.exec(self.designs.viewport().mapToGlobal(pos))

    def drop_theme(self, r):
        t = engine.THEMES[r]
        if not t.get("user") or QMessageBox.question(self, APP, f"따온 서식 '{t['name']}'을(를) 지울까요?\n이미 저장한 PPT는 바뀌지 않습니다.") != QMessageBox.Yes:
            return
        cur = self.designs.currentRow()
        shutil.rmtree(t["user"], ignore_errors=True); engine.load_user_themes(self.my_themes)
        self.fill_designs(0 if cur == r else cur - (1 if cur > r else 0)); self.rebuild()
        self.statusBar().showMessage(f"'{t['name']}' 서식을 지웠습니다.")

    def borrow_theme(self, path="", name=""):
        """서식 따오기: PPT 파일의 색 · 글꼴 · 표지/맺음 그림으로 새 서식을 만든다. → 새 서식 번호 또는 None"""
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "서식을 따올 PPT 고르기", self.cfg.get("dir", ""), "파워포인트 (*.pptx *.potx)")
        if not path:
            return None
        self.busy(True)
        try:
            info = borrow.read(path)
        except Exception as e:
            self.busy(False); QMessageBox.warning(self, APP, f"이 파일에서는 서식을 읽지 못했습니다.\n\n{e}"); return None
        self.busy(False)
        if not name:
            name, ok = QInputDialog.getText(self, "서식 따오기", "찾아낸 것:  " + " · ".join(info["found"]) + "\n\n새 서식의 이름을 적어 주세요.", text=borrow.safe(os.path.splitext(os.path.basename(path))[0])[:14])
            if not ok:
                return None
        try:
            d = borrow.save(info, name, self.my_themes)
        except Exception as e:
            QMessageBox.warning(self, APP, f"서식을 넣지 못했습니다.\n\n{e}"); return None
        engine.load_user_themes(self.my_themes)
        i = next((k for k, t in enumerate(engine.THEMES) if t.get("user") == d), len(engine.THEMES) - 1)
        self.fill_designs(i); self.rebuild(); self.touch()
        fams = set(QFontDatabase.families())
        fonts = [(k, info.get(k, "")) for k in ("font", "title_font") if info.get(k) in fams]
        if fonts and not self.replaying and any(self.opt.get(k) != v for k, v in fonts) and QMessageBox.question(
                self, APP, "그 파일이 쓰던 글꼴도 따라 쓸까요?\n\n" + "\n".join(("본문  " if k == "font" else "제목  ") + v for k, v in fonts) + "\n\n[일괄 설정]에서 언제든 바꿀 수 있습니다.") == QMessageBox.Yes:
            for k, v in fonts:
                self.opt[k] = v
            self.opt_changed()
        self.statusBar().showMessage(f"'{engine.THEMES[i]['name']}' 서식을 넣었습니다. ({' · '.join(info['found'])})  색과 글꼴, 표지 그림을 따왔고 내용은 가져오지 않았습니다.")
        return i

    def design_changed(self, r):
        if self.loading:
            return
        lock = getattr(self, "lock", None)
        if lock and 0 <= r < len(engine.THEMES) and engine.THEMES[r]["name"] != lock.get("design") and not self.loading:
            i = next((k for k, t in enumerate(engine.THEMES) if t["name"] == lock.get("design")), self.last_design)
            self.designs.blockSignals(True); self.designs.setCurrentRow(i); self.designs.blockSignals(False); self.last_design = i
            self.statusBar().showMessage(f"기관 서식으로 잠겨 있어 서식을 바꿀 수 없습니다. ('{lock.get('design')}')  풀려면 [도구] → 더 적게 누르기 → 기관 서식으로 잠그기 / 풀기"); return
        if r >= len(engine.THEMES):               # [+ 서식 따오기] 칸
            self.designs.blockSignals(True); self.designs.setCurrentRow(self.last_design); self.designs.blockSignals(False)
            QTimer.singleShot(0, self.borrow_theme); return
        self.last_design = r
        if self.template:
            self.template = ""; self.b_tpl.setText("내 양식 불러오기 (.pptx)")
        self.rebuild(); self.touch()

    def pick_template(self):
        path, _ = QFileDialog.getOpenFileName(self, "내 양식 불러오기", self.shared_dir("양식") or self.cfg.get("dir", ""), "파워포인트 (*.pptx)")
        if not path:
            return
        self.template = path
        self.b_tpl.setText(f"내 양식: {os.path.basename(path)}  (끄려면 디자인을 고르세요)")
        self.rebuild(); self.touch()
        QMessageBox.information(self, APP, "저장할 때 이 양식의 틀에 내용을 채웁니다.\n미리보기는 고른 디자인으로 보이므로, 실제 모양은 저장한 뒤 확인해 주세요.\n(글꼴·색·정렬은 양식에 정해진 대로 따릅니다)")

    def settings(self):
        d = Settings(self, self.opt, self.cfg)
        d.changed.connect(self.opt_changed)
        self.lock_settings(d)
        d.exec()
        self.opt_changed()

    def opt_changed(self):
        engine.set_opt(self.opt)
        if self.a_prog.isChecked() != self.opt.get("progress", False):
            self.loading = True; self.a_prog.setChecked(self.opt.get("progress", False)); self.loading = False
        if self.a_apx.isChecked() != self.opt.get("appendix", True):
            self.loading = True; self.a_apx.setChecked(self.opt.get("appendix", True)); self.loading = False
        if self.detail.currentIndex() != 2 - self.opt.get("detail", 2):
            self.loading = True; self.detail.setCurrentIndex(2 - self.opt.get("detail", 2)); self.loading = False
        self.rebuild(); self.touch()

    def rebuild(self):
        engine.set_opt(self.opt)
        try:
            self.pages = engine.build_pages(self.slides or DEMO, self.theme())
        except Exception as e:
            self.pages = []; self.prev.show_page(None, f"미리보기를 그리지 못했습니다.\n{e}")
            return
        if self.slides and not self.loading:
            self.lst.mark(self.check(), self.notes_of())
        self.page_i = min(self.page_i, max(0, len(self.pages) - 1))
        self.show_page(); self.update_next()

    def goto_slide(self, r):
        for i, (idx, _) in enumerate(self.pages):
            if idx == r:
                self.page_i = i; break
        self.show_page()

    def flip(self, d):
        if self.pages:
            self.page_i = max(0, min(len(self.pages) - 1, self.page_i + d)); self.show_page()

    def show_page(self):
        if not self.pages:
            return
        pg = self.pages[self.page_i][1]
        self.prev.show_page(tint_page(pg, self.view_mode) if self.view_mode else pg)
        self.pos.setText(f"{self.page_i + 1} / {len(self.pages)} 장" + (f"  ·  발표 약 {self.talk_minutes()}분" if self.slides else "  (견본)"))
        self.pos.setToolTip("발표 시간은 한 쪽에 20초와 화면의 글·발표자 메모 읽는 시간으로 어림한 값입니다.\n[도구] → 예행연습을 하면 내 말 빠르기에 맞춰집니다.")
        self.size_note.setText(self.size_line(self.pages[self.page_i]) if self.slides else "")

    # ── 저장
    def save(self):
        if not self.slides:
            QMessageBox.information(self, APP, "저장할 슬라이드가 없습니다.\n먼저 내용을 넣고 [슬라이드로 나누기]를 눌러 주세요.")
            return
        if not self.privacy_gate():
            return
        issues = {i: [m for m in ms if not m.startswith("개인정보")] for i, ms in self.check().items()}
        issues = {i: ms for i, ms in issues.items() if ms}
        extra = [] if self.replaying else [f"· {t}: {d}" for lv, t, d in self.preflight_items() if lv == "warn" and t not in ("넘치거나 손볼 장", "개인정보")]
        if issues or extra:
            lines = [f"{i + 1:02d}장  {m}" for i, ms in sorted(issues.items()) for m in ms] + extra
            more = f"\n… 외 {len(lines) - 12}건" if len(lines) > 12 else ""
            box = QMessageBox(QMessageBox.Warning, APP, "저장 전에 확인할 곳이 있습니다.\n\n" + "\n".join(lines[:12]) + more + "\n\n그대로 저장할까요?",
                              QMessageBox.Yes | QMessageBox.No, self)
            box.button(QMessageBox.Yes).setText("그대로 저장"); box.button(QMessageBox.No).setText("돌아가서 고치기")
            if box.exec() != QMessageBox.Yes:
                self.lst.setCurrentRow(min(issues)) if issues else None; return
        start = self.last_ppt or os.path.join(self.cfg.get("out", os.path.expanduser("~")), self.safe_name() + ".pptx")
        path, _ = QFileDialog.getSaveFileName(self, "PPT로 저장", start, "파워포인트 (*.pptx)")
        if not path:
            return
        if not path.lower().endswith(".pptx"):
            path += ".pptx"
        engine.set_opt(self.opt)
        learned = self.learn_commit()
        self.busy(True)
        try:
            n = engine.save_with_template(self.slides, self.template, path) if self.template else engine.save_pptx(self.slides, self.theme(), path, state=self.state())
        except PermissionError:
            self.busy(False)
            QMessageBox.warning(self, APP, "저장하지 못했습니다.\n같은 이름의 파일이 파워포인트에 열려 있으면 닫고 다시 저장해 주세요.")
            return
        except Exception as e:
            self.busy(False)
            QMessageBox.warning(self, APP, f"저장하지 못했습니다.\n\n{e}")
            return
        self.cfg["out"] = os.path.dirname(path); save_json("config.json", self.cfg); self.last_ppt = path
        self.bank.add_deck(os.path.basename(path), self.slides); self.dirty = False; self.keep_trail("save"); self.update_next()
        msg = f"{n}장으로 저장했습니다."
        if self.opt["pdf"]:
            msg += "\nPDF도 함께 만들었습니다." if export_pdf(path) else "\nPDF는 만들지 못했습니다. (이 PC에 파워포인트가 있어야 합니다)"
        one = self.onepage_beside(path); msg += "\n한 장 요약본(PDF)도 함께 만들었습니다." if one.startswith("  한") else ""
        self.busy(False)
        self.statusBar().showMessage(f"저장했습니다: {path}  ({n}장)" + learned + one)
        if QMessageBox.question(self, APP, msg + "\n지금 열어 볼까요?") == QMessageBox.Yes and hasattr(os, "startfile"):
            os.startfile(path)

    def changeEvent(self, e):
        if e.type() == e.Type.ActivationChange and self.isActiveWindow() and hasattr(self, "b_ref"):     # 다른 프로그램에서 파일을 고치고 돌아왔을 때
            self.update_next()
        super().changeEvent(e)

    def closeEvent(self, e):
        self.autosave()
        self.cfg["max"] = self.isMaximized()
        if not self.isMaximized():
            g = self.geometry(); self.cfg["geo"] = [g.x(), g.y(), g.width(), g.height()]
        save_json("config.json", self.cfg)
        e.accept()


def write_pdf(path, pages, per):
    """미리보기 그림 그대로 PDF를 만든다. per: A4 한 장에 넣을 슬라이드 수 (1이면 슬라이드 크기 그대로 한 장씩)"""
    w = QPdfWriter(path); w.setResolution(150)
    cw = engine.canvas_w()
    if per == 1:
        from PySide6.QtCore import QSizeF, QMarginsF
        from PySide6.QtGui import QPageLayout
        w.setPageSize(QPageSize(QSizeF(cw * 25.4, engine.H * 25.4), QPageSize.Millimeter))
        w.setPageMargins(QMarginsF(0, 0, 0, 0))
        p = QPainter(w)
        for i, pg in enumerate(pages):
            if i:
                w.newPage()
            paint_page(p, QRectF(0, 0, w.width(), w.height()), pg)
        p.end()
        return
    w.setPageSize(QPageSize(QPageSize.A4))
    p = QPainter(w)
    W_, H_ = w.width(), w.height()
    cols = 1 if per == 2 else 2; rows = per // cols
    gap = W_ * 0.035; sw = (W_ - gap * (cols - 1)) / cols; sh = sw * engine.H / cw
    cell = (H_ - gap * (rows - 1)) / rows
    if sh > cell * 0.92:
        sh = cell * 0.92; sw = sh * cw / engine.H
    f = QFont(engine.OPT["font"]); f.setPixelSize(int(W_ * 0.014))
    for i, pg in enumerate(pages):
        if i and i % per == 0:
            w.newPage()
        r, c = divmod(i % per, cols)
        x = c * ((W_ - gap * (cols - 1)) / cols + gap) + ((W_ - gap * (cols - 1)) / cols - sw) / 2
        y = r * (cell + gap)
        frame = QRectF(x, y, sw, sh)
        paint_page(p, frame, pg)
        p.setPen(QPen(QColor("#9AA3B5"), 2)); p.setBrush(Qt.NoBrush); p.drawRect(frame)
        p.setFont(f); p.setPen(QColor("#4B5563"))
        p.drawText(QRectF(x, y + sh + 4, sw, cell - sh), Qt.AlignLeft | Qt.AlignTop, f"{i + 1}")
    p.end()


def write_onepage(path, data, theme):
    """핵심만 모은 A4 한 장 PDF. 한 장에 들어갈 때까지 글자를 줄이고, 그래도 넘치면 장마다 줄 수를 줄인다."""
    from PySide6.QtCore import QMarginsF, QSizeF
    w = QPdfWriter(path); w.setResolution(150); w.setPageSize(QPageSize(QPageSize.A4)); w.setPageMargins(QMarginsF(0, 0, 0, 0))
    W_, H_ = w.width(), w.height(); mx = W_ * 0.07; top = H_ * 0.05; head_h = H_ * 0.085
    P = "#" + (theme["primary"] if theme["layout"] != "dark" else theme["bg"]); ink = "#1F2937"
    esc = lambda v: html.escape(engine.plain(str(v)))
    def build(pt, per, with_sec):
        out = [f"<div style='font-size:{pt}pt; color:{ink}; line-height:135%'>"]
        for sec, items in data["groups"]:
            if sec and with_sec:
                out.append(f"<p style='margin:{pt * 0.9:.0f}px 0 2px 0; font-size:{pt + 1.5}pt; font-weight:bold; color:{P}'>{esc(sec)}</p>")
            out.append("<table cellspacing='0' cellpadding='0' width='100%'>")
            for title, lines in items:
                body = "".join(f"<div>· {esc(l)}</div>" for l in lines[:per])
                out.append(f"<tr><td width='30%' style='padding:{pt * 0.35:.0f}px 8px {pt * 0.35:.0f}px 0; font-weight:bold; vertical-align:top'>{esc(title)}</td>"
                           f"<td style='padding:{pt * 0.35:.0f}px 0; vertical-align:top'>{body or '&nbsp;'}</td></tr>")
            out.append("</table>")
        return "".join(out) + "</div>"
    doc = QTextDocument(); doc.documentLayout().setPaintDevice(w); doc.setDocumentMargin(0)
    f = QFont(engine.OPT["font"]); doc.setDefaultFont(f)
    room = H_ - top - head_h - H_ * 0.035 - H_ * 0.06; fits = False
    for per, with_sec in ((3, True), (2, True), (1, True), (1, False), (0, False)):
        for pt in (11, 10.5, 10, 9.5, 9, 8.5, 8, 7.5, 7):
            doc.setHtml(build(pt, per, with_sec)); doc.setTextWidth(W_ - mx * 2)
            if doc.size().height() <= room:
                fits = True; break
        if fits:
            break
    p = QPainter(w)
    p.fillRect(QRectF(0, top, W_, head_h), QColor(P))
    tf = QFont(engine.OPT["title_font"] or engine.OPT["font"]); tf.setBold(True); tf.setPixelSize(int(head_h * 0.36)); p.setFont(tf); p.setPen(QColor("#FFFFFF"))
    title = QFontMetricsF(tf).elidedText(engine.plain(data["title"]), Qt.ElideRight, W_ - mx * 2 - W_ * 0.2)
    p.drawText(QRectF(mx, top, W_ - mx * 2, head_h), Qt.AlignVCenter | Qt.AlignLeft, title)
    sf = QFont(engine.OPT["font"]); sf.setPixelSize(int(head_h * 0.17)); p.setFont(sf)
    p.drawText(QRectF(mx, top, W_ - mx * 2, head_h - head_h * 0.16), Qt.AlignBottom | Qt.AlignRight, "한 장 요약")
    p.setPen(QColor("#4B5563")); meta = "   ·   ".join(engine.plain(m) for m in data["meta"])
    p.drawText(QRectF(mx, top + head_h, W_ - mx * 2, H_ * 0.035), Qt.AlignVCenter | Qt.AlignRight, QFontMetricsF(sf).elidedText(meta, Qt.ElideRight, W_ - mx * 2))
    p.save(); p.translate(mx, top + head_h + H_ * 0.035); p.setClipRect(QRectF(0, 0, W_ - mx * 2, room)); doc.drawContents(p); p.restore()
    p.setPen(QPen(QColor("#D1D5DB"), 2)); p.drawLine(QPointF(mx, H_ - H_ * 0.05), QPointF(W_ - mx, H_ - H_ * 0.05))
    p.setPen(QColor("#6B7280")); p.drawText(QRectF(mx, H_ - H_ * 0.05, W_ - mx * 2, H_ * 0.03), Qt.AlignVCenter | Qt.AlignLeft, f"슬라이드 {data['count']}장을 한 장으로 간추림" + ("" if fits else "  (내용이 많아 아래쪽 일부는 실리지 않았습니다)"))
    p.end()
    return fits


def export_pdf(pptx):
    """이 PC에 설치된 파워포인트로 PDF를 함께 만든다. (인터넷을 쓰지 않음)"""
    if os.name != "nt":
        return False
    pdf = os.path.splitext(pptx)[0] + ".pdf"
    script = ("$a = New-Object -ComObject PowerPoint.Application; "
              "$p = $a.Presentations.Open($env:PPT_IN, $true, $false, $false); "
              "$p.SaveAs($env:PPT_OUT, 32); $p.Close(); $a.Quit()")
    try:
        env = dict(os.environ, PPT_IN=os.path.abspath(pptx), PPT_OUT=os.path.abspath(pdf))
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], env=env, timeout=120,
                       capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return os.path.exists(pdf)
    except Exception:
        return False


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(big_style(load_json("config.json", {}).get("big")))
    engine.MEASURE = measure
    w = Main()
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest":   # 빌드한 실행 파일 자가 점검
        import tempfile
        try:
            w.loading = True; w.src.setPlainText(SELFTEST); w.loading = False
            w.slides = outline.parse_outline(outline.tidy_text(SELFTEST)); w.refresh_list(0); w.rebuild()
            out = os.path.join(tempfile.mkdtemp(), "selftest.pptx")
            n = sum(engine.save_pptx(w.slides, t, out) for t in engine.THEMES)
            import docx, olefile, openpyxl, pypdf             # 파일 읽기 도구가 함께 묶였는지 확인
            w.opt.update(ratio="4:3", transition="fade"); engine.set_opt(w.opt)
            engine.save_pptx(w.slides, engine.THEMES[0], out, state=w.state())
            assert engine.read_work(out) is not None, "작업 내용을 PPT에 넣지 못함"
            write_pdf(os.path.join(os.path.dirname(out), "selftest.pdf"), [p for _, p in engine.build_pages(w.slides, engine.THEMES[0])], 6)
            export.summary_docx(w.slides, os.path.join(os.path.dirname(out), "selftest.docx"))
            fixed = os.path.join(os.path.dirname(out), "selftest 손질.pptx")
            retouch.retouch(out, fixed, dict(font=dict(title="맑은 고딕", sub="", body="맑은 고딕"), size=dict(title=36, sub=0, body=18), spell=True, page_no=True))
            assert retouch.analyze(fixed)["slides"] and spell.fix("검토가 됬습니다") == "검토가 됐습니다", "손질·맞춤법 점검 실패"
            w.opt.update(engine.DEFAULT_OPT); engine.set_opt(w.opt)
            w.book = learn.Book(os.path.join(os.path.dirname(out), "기억.json")); w.finalize(w.slides)
            k = next(i for i, x in enumerate(w.slides) if x["kind"] == "목록"); w.slides[k]["kind"] = "절차"; w.learn_commit()
            assert w.book.rules, "고침 기억 실패"
            rep_ = w.apply_revision(SELFTEST + "\n\n새로 넣은 장\n- 하나\n- 둘", quiet=True)
            assert rep_["added"] == 1, "개정본 반영 실패"
            assert len(fixes.options(dict(kind="목록", title="가", body="- 하나\n- 둘\n- 셋\n- 넷"))) >= 2 and w.minutes_at(0) <= w.minutes_at(2), "고칠 방법·상세도 실패"
            assert numcheck.find([dict(kind="표", title="가", body="구분|건수\n가|1\n나|2\n합계|4")]) and privacy.mask("010-1234-5678") != "010-1234-5678", "숫자·개인정보 검사 실패"
            gd = GridDialog(w); gd.grid.paste("구분\t건수\n가\t10\n나\t20"); gd.look.setCurrentText("막대 차트")
            assert gd.slides()[0]["kind"] == "차트" and engine.parse_chart(engine.body_lines(gd.slides()[0]["body"]))["series"], "표·차트 넣기 실패"
            assert questions.find([dict(kind="목록", title="가", body="- KPI 대폭 개선")]), "예상 질문 실패"
            assert insight.describe(dict(kind="차트", title="가", body="1월|10\n2월|14\n3월|9")) and insight.talk(w.slides[1]), "설명 자동 넣기 실패"
            big_ = dict(kind="목록", title="추진 과제", body="\n".join(f"- 과제 {k}번 내용" for k in range(8)) + "\n- 처리 시간 30% 단축 목표")
            assert summarize.cut_rule(big_, 4) == 5 and "30%" in big_["body"].split("메모:")[0] and summarize.restore(big_) and ai.find([os.path.dirname(out)]) is None, "내용 줄이기 실패"
            f_ = os.path.join(os.path.dirname(out), "새로고침.txt"); open(f_, "w", encoding="utf-8").write(SELFTEST); w.slides = []; w.src.clear(); w.load_files([f_])
            open(f_, "w", encoding="utf-8").write(SELFTEST + "\n\n새로 생긴 장\n- 하나\n- 둘"); os.utime(f_, (time.time() + 5,) * 2)
            assert w.content_changed() == "파일" and w.refresh_content(quiet=True)["added"] == 1 and not w.content_changed(), "새로 고침 실패"
            ph_ = os.path.join(os.path.dirname(out), "사진.png"); QPixmap(640, 360).save(ph_); keep_dir_ = engine.PHOTO_DIR; engine.PHOTO_DIR = os.path.join(os.path.dirname(out), "서식 그림")
            w.set_theme_photo("표지", ph_); pt_ = next(t for t in engine.THEMES if t["layout"] == "photo")
            assert any(o["op"] == "pic" for o in engine.build_pages(w.slides, pt_)[0][1].ops) and engine.save_pptx(w.slides, pt_, out), "사진 서식 실패"
            nt_ = next(t for t in engine.THEMES if t["layout"] == "nature"); assert any(o["op"] == "pic" for o in engine.build_pages(w.slides, nt_)[0][1].ops), "자연 서식 실패"
            engine.PHOTO_DIR = ""; pg_ = engine.build_pages(w.slides, pt_)
            assert engine.builtin_photo("표지") and engine.builtin_photo("맺음") and any(o["op"] == "pic" for o in pg_[0][1].ops) and any(o["op"] == "pic" for o in engine.build_pages([dict(kind="맺음", title="감사합니다", body="")], pt_)[0][1].ops), "병원 사진이 프로그램에 들어 있지 않음"
            engine.PHOTO_DIR = keep_dir_; engine.save_pptx(w.slides, engine.THEMES[0], out, state=w.state())
            assert len(engine.THEMES) >= 35 and SetupDialog(w).font.currentFont().family(), "서식 추가·글꼴 기본값 실패"
            # 5.4: 서식 따오기 · 미리보기에서 고치기 · 다른 모양 · 목적 창 · 시간 맞추기 · 한 장 요약본
            keep_my_ = w.my_themes; w.my_themes = os.path.join(os.path.dirname(out), "내 서식"); shutil.rmtree(w.my_themes, ignore_errors=True)
            engine.PHOTO_DIR = ""; src_ = os.path.join(os.path.dirname(out), "따올 파일.pptx"); engine.save_pptx(w.slides, pt_, src_); engine.PHOTO_DIR = keep_dir_
            bi_ = w.borrow_theme(src_, "시험 서식"); bt_ = engine.THEMES[bi_]
            assert bt_.get("user") and bt_["layout"] == "photo" and w.designs.count() == len(engine.THEMES) + 1 and any(o["op"] == "pic" for o in engine.build_pages(w.slides, bt_)[0][1].ops) and engine.save_pptx(w.slides, bt_, out), "서식 따오기 실패"
            shutil.rmtree(bt_["user"], ignore_errors=True); engine.load_user_themes(w.my_themes); w.fill_designs(0); w.my_themes = keep_my_; engine.load_user_themes(keep_my_); w.fill_designs(0); w.rebuild()
            r_ = next(i for i, x in enumerate(w.slides) if x["kind"] == "목록" and len(engine.body_lines(x["body"])) >= 2); w.refresh_list(r_); w.rebuild(); w.goto_slide(r_)
            k_ = next(k for k in range(len(w.pages[w.page_i][1].ops)) if (w.edit_target(k) or [""])[0] == "body"); t_ = w.edit_target(k_)
            assert w.preview_pick(k_) and w.prev.editor is not None; w.prev.editor.setText("미리보기에서 고친 줄"); w.prev.end_edit(True)
            assert "미리보기에서 고친 줄" in w.slides[r_]["body"] and "미리보기에서 고친 줄" in w.body.toPlainText(), "미리보기에서 고치기 실패"
            w.undo_last(); assert t_[2] in w.slides[r_]["body"], "미리보기 고침 되돌리기 실패"
            w.slides.append(dict(kind="목록", title="모양 시험", body="- 1분기: 조사\n- 2분기: 확정\n- 3분기: 시행")); w.refresh_list(len(w.slides) - 1); w.rebuild()
            assert len(w.looks_of(len(w.slides) - 1)) >= 2 and PurposeDialog(w).findChildren(QPushButton), "다른 모양·목적 창 실패"
            w.slides.pop(); w.slides.append(dict(kind="목록", title="긴 장", body="\n".join(f"- 항목 {i} 조금 긴 설명이 붙은 줄" for i in range(9)))); w.refresh_list(0); w.rebuild()
            m0_ = w.minutes_at(0); w.fit_to(0.2); assert w.fit_cut and w.minutes_at(0) < m0_, "시간 맞추기(줄 수 줄이기) 실패"
            w.undo_last(); w.slides.pop(); w.detail.setCurrentIndex(0); w.refresh_list(0); w.rebuild()
            # 5.5: 길잡이 · 굵기 일괄 설정 · 화면에 알맞은 글자 크기
            co_ = w.open_coach(); assert co_ and len(co_.steps) == 7 and co_.head.text() and co_.sug.text() and co_.b_do.text(), "길잡이 실패"
            for i_ in range(7):
                co_.lst.setCurrentRow(i_); assert co_.sug.text() and "만들지 못했습니다" not in co_.sug.text(), f"길잡이 {i_ + 1}단계 실패"
            co_.close(); adv_ = w.size_advice(); assert adv_["pick"] in [r[0] for r in adv_["rows"]] and w.size_text(adv_) and w.density() is not None, "글자 크기 제안 실패"
            w.opt.update(title_bold="off", body_bold="on"); engine.set_opt(w.opt); pb_ = engine.build_pages([dict(kind="목록", title="가", body="- 나")], engine.THEMES[0])[0][1]
            assert [o["bold"] for o in pb_.ops if o["op"] == "text" and o["role"] == "title"] == [False] and any(o["bold"] for o in pb_.ops if o["op"] == "text" and o["role"] == ""), "굵기 일괄 설정 실패"
            w.opt.update(title_bold="", body_bold=""); engine.set_opt(w.opt); sg_ = Settings(w, w.opt, w.cfg); assert sg_.t_bold.count() == 3 and sg_.ratio.count() == 2 and SetupDialog(w).ratio.count() == 2, "설정 칸 실패"
            ws_ = [dict(kind="표지", title="가", body=""), dict(kind="표", title="월별 건수", body="월 | 건수\n1월 | 12\n2월 | 15\n3월 | 19\n4월 | 17\n5월 | 23"), dict(kind="표", title="유형", body="유형 | 건수\n진료 | 48\n수납 | 31\n기타 | 13")]
            keep_sl_ = w.slides; w.slides = ws_; w.refresh_list(0); w.rebuild(); ad_ = w.chart_advice()
            assert [k for _, k, _, _ in ad_] == ["꺾은선", "도넛"] and "기타" in ad_[1][3] and w.auto_charts("add") == 2 and [x["kind"] for x in w.slides] == ["표지", "표", "차트", "표", "차트"], "그래프 자동 추천 실패"
            import openpyxl; xb_ = openpyxl.Workbook(); xs_ = xb_.active; xs_.title = "월별"; [xs_.append(r) for r in (["월", "건수"], ["1월", 12], ["2월", 15], ["3월", 19])]
            xs_ = xb_.create_sheet("유형"); [xs_.append(r) for r in (["유형", "건수"], ["진료", 48], ["수납", 31], ["기타", 13])]; xp_ = os.path.join(os.path.dirname(out), "통계.xlsx"); xb_.save(xp_)
            ds_ = w.excel_dashboard(xp_); kp_, ch_ = engine.parse_dashboard(engine.body_lines(ds_["body"]))
            assert ds_["kind"] == "대시보드" and len(kp_) == 2 and len(ch_) == 2 and "| 92 |" in ds_["body"] and engine.save_pptx(w.slides, engine.THEMES[0], out) and engine.save_pptx(w.slides, engine.THEMES[-1], out), "엑셀 대시보드 실패"
            ov_ = OverviewDialog(w, w.pages, 0); assert ov_.lst.count() == len(w.pages) and w.size_line(w.pages[1]), "전체 미리보기·글자 크기 알림 실패"
            w.slides = keep_sl_; w.undo.clear(); w.refresh_list(0); w.rebuild()
            # 5.6: 숫자 계보 · 근거 추적 · 일관 가명 · 발표 실측 되먹임 · 발표 환경 재조판
            keep_sl_ = w.slides; keep_src_ = w.src.toPlainText(); keep_st_ = w.split_text
            w.slides = [dict(kind="표지", title="가", body=""), dict(kind="표", title="민원 현황", body="월 | 건수\n1월 | 12\n2월 | 15\n3월 | 19"),
                        dict(kind="목록", title="민원 현황 요약", body="- 3월 민원 건수는 19건으로 가장 많음\n- 환자명: 김철수\n- 김철수씨에게 설명함", _src="민원 현황 요약\n- 3월 민원 건수는 19건으로 가장 많습니다.\n- 환자명: 김철수"),
                        dict(kind="표", title="부서별", body="부서 | 접수 | 처리 | 미처리 | 처리율\n외래 | 120 | 114 | 6 | 95%\n입원 | 98 | 89 | 9 | 91%")]
            w.refresh_list(0); w.rebuild(); w.auto_charts("add"); w.ledger = lineage.snapshot(w.slides)
            w.slides[1]["body"] = w.slides[1]["body"].replace("3월 | 19", "3월 | 27"); fn_ = w.follow_numbers(quiet=True)
            assert len(fn_["changed"]) == 1 and "27건" in w.slides[3]["body"] and "3월 | 27" in w.slides[2]["body"] and not w.follow_numbers(quiet=True)["changed"], "숫자 계보 실패"
            ev_ = w.trace_evidence("memo"); assert {r["state"] for r in ev_} >= {evidence.STATES[1], evidence.STATES[3]} and "[근거]" in w.slides[3]["body"] and "[근거 없음]" in w.slides[3]["body"], "근거 추적 실패"
            evidence.to_docx(os.path.join(os.path.dirname(out), "근거.docx"), w.slides, ev_); w.trace_evidence("clear"); assert "[근거" not in w.slides[3]["body"]
            al_ = w.pseudonymize(extra=[], quiet=True); assert al_ == {"김철수": "환자 A"} and "환자 A씨에게" in w.slides[3]["body"] and "김철수" not in json.dumps(w.state(), ensure_ascii=False) and os.path.exists(w.alias_path()), "일관 가명 실패"
            os.remove(w.alias_path())
            class Talk_: pass
            tk_ = Talk_(); tk_.pages = w.pages; tk_.plan = est_list(w.pages, w.slides); tk_.spent = [p * 2 for p in tk_.plan]; tk_.skipped = set(); tk_.notes = [dict(slide=4, kind="질문", text="가")]; tk_.stamp = lambda: None
            keep_talk_ = w.talks; w.talks = feedback.Store(os.path.join(os.path.dirname(out), "발표기록.json")); w.talks.clear()
            assert w.record_talk(tk_) >= 1 and ROLE_PACE and w.apply_learned(quiet=True)["ask"], "발표 실측 되먹임 실패"
            w.talks = keep_talk_; ROLE_PACE.clear(); ROLE_PACE.update(w.talks.paces())
            keep_cfg_ = (dict(w.cfg.get("room", {})), dict(w.cfg.get("envs", {})), w.cfg.get("env_last"), dict(w.opt), w.designs.currentRow())
            w.replaying = True; rf_ = w.reflow(dict(name="", dist=25, screen=4, ratio="4:3", mono=True)); w.replaying = False
            assert w.opt["ratio"] == "4:3" and w.theme()["name"] == "흑백 굵은 글씨" and any("그래프로" in x or "두 장" in x for x in rf_) and engine.save_pptx(w.slides, w.theme(), out), "발표 환경 재조판 실패"
            assert EnvDialog(w).value()["dist"] == 25
            w.cfg["room"], w.cfg["envs"], w.cfg["env_last"] = keep_cfg_[0], keep_cfg_[1], keep_cfg_[2]; w.opt.clear(); w.opt.update(keep_cfg_[3]); engine.set_opt(w.opt); w.designs.setCurrentRow(keep_cfg_[4]); save_json("config.json", w.cfg)
            w.slides = keep_sl_; w.loading = True; w.src.setPlainText(keep_src_); w.loading = False; w.split_text = keep_st_; w.ledger = lineage.snapshot(w.slides); w.undo.clear(); w.refresh_list(0); w.rebuild()
            # 5.7: 줄 간격 기본 · 글자 효과 · 화면 전환 · 한 줄씩 나타내기 · 장 숨기기
            assert engine.DEFAULT_OPT["spacing"] == 1.1 and engine.plain("가 **나** __다__ ==라==") == "가 나 다 라"
            fx_ = [dict(kind="표지", title="가", body=""), dict(kind="간지", title="나", body=""), dict(kind="목록", title="__밑줄__ 제목", body="□ **굵게** 하나\n  ○ ==형광== 둘\n□ __밑줄__ 셋\n□ 넷"), dict(kind="목록", title="숨김", body="- 가", _hide=True)]
            engine.set_opt(dict(w.opt, animate="fade", transition="auto", title_shadow=True)); engine.save_pptx(fx_, engine.THEMES[0], out)
            import zipfile; zx_ = zipfile.ZipFile(out); x3_ = zx_.read("ppt/slides/slide3.xml").decode("utf-8"); x4_ = zx_.read("ppt/slides/slide4.xml").decode("utf-8"); x2_ = zx_.read("ppt/slides/slide2.xml").decode("utf-8"); zx_.close()
            assert x3_.count("clickEffect") == 3 and "<a:highlight>" in x3_ and 'u="sng"' in x3_ and "<a:outerShdw" in x3_ and "<p:fade/>" in x3_ and "<p:push" in x2_ and 'show="0"' in x4_ and x3_.index("<p:transition") < x3_.index("<p:timing"), "글자 효과·화면 전환·나타내기 실패"
            pm_ = QPixmap(400, 225); pp_ = QPainter(pm_); paint_page(pp_, QRectF(0, 0, 400, 225), engine.build_pages(fx_, engine.THEMES[0])[2][1]); pp_.end()
            engine.set_opt(w.opt); sg2_ = Settings(w, w.opt, w.cfg); assert sg2_.move_.count() == 9 and sg2_.anim.count() == 3 and sg2_.space.count() >= 6
            # 5.8: 원문 짚기 · 문장으로 시키기 · 왕복 편집 · 저장 전 검증 · 이 장만 되돌리기 · 기관 서식 잠금 · 답변 초안
            keep_sl_ = w.slides; keep_src_ = w.src.toPlainText(); keep_st_ = w.split_text; keep_led_ = w.ledger
            w.loading = True; w.src.setPlainText("보고\n원무팀\n\n추진 배경\n- 민원이 계속 늘고 있습니다.\n- 처리율 91%에 머물러 있습니다.\n\n월별 접수\n- 1월: 12건\n- 2월: 15건\n- 3월: 19건\n\n현행과 개선\n구분\t현행\t개선\n접수\t창구\t온라인\n기한\t7일\t3일\n\n결론\n- 안내문을 정비해야 함\n- 교육이 필요함\n- 다음 분기 시행 예정\n- 예산 확보\n\n감사합니다"); w.loading = False
            w.split(force=True); w.lst.setCurrentRow(1); w.goto_slide(1); pg8_ = w.pages[w.page_i][1]
            k8_ = next(k for k in range(len(pg8_.ops)) if "민원" in "".join(pg8_.ops[k].get("lines", []))); assert "민원이 계속" in w.show_origin(k8_) and len(w.src.extraSelections()) == 1, "원문 짚기 실패"
            assert [k for _, k, _, _ in w.chart_advice()] == ["막대"], "문장 속 숫자 그래프 추천 실패"
            dn_, fl_ = w.say("4번 슬라이드는 표 대신 비교 카드 2개로 바꾸고, 결론은 톤을 부드럽게", quiet=True)
            assert len(dn_) == 2 and not fl_ and w.slides[3]["kind"] == "2단 카드" and "정비해야 합니다" in w.slides[4]["body"] and "필요합니다" in w.slides[4]["body"], "문장으로 시키기 실패"
            w.undo_last(); assert w.slides[3]["kind"] == "표"
            dn_, fl_ = w.say("3번 장은 꺾은선 그래프로, 2번 장 숨겨, 저쪽 것 예쁘게", quiet=True); assert len(dn_) == 2 and len(fl_) == 1 and w.slides[2]["kind"] == "차트" and w.slides[1].get("_hide"), "문장으로 시키기(그래프 · 숨기기) 실패"
            w.undo_last(); w.say("2번 제목을 '둘째 제목'으로 바꿔", quiet=True); w.say("2번 제목을 '셋째 제목'으로 바꿔", quiet=True)
            sv_ = [x for snap_ in w.undo for x in snap_ if x.get("_id") == w.slides[1].get("_id")]; assert w.slides[1].get("_id") and {"추진 배경", "둘째 제목"} <= {x["title"] for x in sv_}, "장마다 예전 모습 기억 실패"
            w.undo_last(); w.undo_last()
            rt_ = os.path.join(os.path.dirname(out), "왕복.pptx"); engine.save_pptx(w.slides, w.theme(), rt_, state=w.state())
            from pptx import Presentation as P8_; pr_ = P8_(rt_)
            for s8_ in pr_.slides:
                for sh_ in s8_.shapes:
                    if sh_.has_text_frame:
                        for r8_ in (r for p in sh_.text_frame.paragraphs for r in p.runs):
                            if "처리율" in r8_.text:
                                r8_.text = "처리율 93%로 올랐습니다"
                    if getattr(sh_, "has_table", False) and sh_.has_table:
                        sh_.table.cell(2, 2).text = "2일"
            n8_ = pr_.slides.add_slide(pr_.slide_layouts[5]); n8_.shapes.title.text = "새로 넣은 장"; pr_.save(rt_)
            w.replaying = True; got_ = w.pull_edits(rt_, quiet=True); w.replaying = False
            assert got_ == 3 and "처리율 93%로 올랐습니다" in w.slides[1]["body"] and "기한 | 7일 | 2일" in w.slides[3]["body"] and any(x["title"] == "새로 넣은 장" for x in w.slides), "왕복 편집 실패"
            w.cfg["banned"] = ["민원"]; pf_ = {t: lv for lv, t, _ in w.preflight_items()}; w.cfg["banned"] = []
            assert pf_.get("쓰지 않기로 한 말") == "warn" and pf_.get("바뀐 원본 숫자") == "warn" and "분량" in pf_ and ("글꼴" in pf_ or "다른 PC에 없을 수 있는 글꼴" in pf_ or "이 PC에 없는 글꼴" in pf_), "저장 전 검증 실패"
            qa8_ = questions.apply([dict(kind="목록", title="방안", body="- 교육을 강화", _src="방안\n- 교육을 강화: 분기마다 1회, 전 직원 대상")], {0: ["'교육을 강화' — 구체적으로 얼마나, 어떻게 입니까?"]})
            assert "[답변 초안] 원문의 구체적 내용: 교육을 강화: 분기마다 1회" in qa8_[0]["body"], "답변 초안 실패"
            keep_lock_ = w.lock_paths; w.lock_paths = lambda: [os.path.join(os.path.dirname(out), "기관 서식.json")]; QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes) if False else QMessageBox.question
            w.designs.setCurrentRow(0); json.dump(dict(design=engine.THEMES[0]["name"], opt=dict(footer="잠근 소속")), open(w.lock_paths()[0], "w", encoding="utf-8"), ensure_ascii=False); w.load_lock()
            w.designs.setCurrentRow(5); assert w.lock and w.designs.currentRow() == 0 and w.opt["footer"] == "잠근 소속" and w.lock_settings(Settings(w, w.opt, w.cfg)), "기관 서식 잠금 실패"
            os.remove(w.lock_paths()[0]); w.load_lock(); w.lock_paths = keep_lock_; w.opt["footer"] = ""; assert w.lock is None
            assert len(RECIPES) == 7 and PurposeDialog(w).findChildren(QPushButton)
            w.slides = keep_sl_; w.loading = True; w.src.setPlainText(keep_src_); w.loading = False; w.split_text = keep_st_; w.ledger = keep_led_; w.undo.clear(); w.src.setExtraSelections([]); w.refresh_list(0); w.rebuild()
            # 5.9: 문서 종류별 틀 · 줄글을 개조식으로 · 제목 짓기 · 내 PPT에서 배우기 · 내 규칙
            keep_sl_ = w.slides; keep_src_ = w.src.toPlainText(); keep_st_ = w.split_text; keep_led_ = w.ledger; keep_h_ = w.habits; keep_r_ = w.cfg.get("rules_text", ""); keep_am_ = Main.ask_mode; Main.ask_mode = lambda self: "replace"
            keep_co_ = w.cfg.get("coach", True); w.cfg["coach"] = False; w.cfg["smart"] = True; w.habits = {}; w.cfg["rules_text"] = ""
            f9_ = os.path.join(os.path.dirname(out), "줄글.txt"); open(f9_, "w", encoding="utf-8").write("민원 대응 개선\n원무팀\n\n최근 3년간 민원 접수 건수가 꾸준히 증가하고 있으며, 특히 수납 관련 민원이 전체의 40%를 차지하는 것으로 나타났습니다. 이에 대하여 창구별 응대 기준을 통일할 필요가 있는 것으로 판단됩니다.\n\n개선 방안\n- 병원은 안내문을 전면 정비하고자 하며, 분기마다 교육을 실시하도록 하겠습니다.\n- 담당자 지정")
            w.load_files([f9_]); b9_ = w.slides[1]["body"]
            assert w.slides[1]["kind"] == "목록" and w.slides[1]["title"] and "꾸준히 증가 중" in b9_ and "40%를 차지" in b9_ and "통일 필요" in b9_ and "[원문]" in b9_ and "정비 예정" in w.slides[2]["body"], "줄글을 개조식으로 · 제목 짓기 실패"
            w.undo_last(); f9_ = os.path.join(os.path.dirname(out), "회의록.txt"); open(f9_, "w", encoding="utf-8").write("제3차 회의록\n일시: 2026. 12. 23.\n참석자: 원무팀장\n2. 논의 내용\n- 기준이 달라 혼선이 있음\n1. 안건\n- 응대 기준 통일\n3. 결정 사항\n- 초안을 1월까지 마련")
            w.load_files([f9_]); assert [x["title"] for x in w.slides] == ["제3차 회의록", "회의 개요", "안건", "논의 내용", "결정 사항"], "문서 종류별 틀 실패"
            dk_ = os.path.join(os.path.dirname(out), "지난.pptx"); engine.save_pptx([dict(kind="표지", title="가", body="")] + [dict(kind="목록", title=f"장 {i}", body="- 민원이 늘고 있습니다\n- 기준이 다릅니다\n- 교육을 강화합니다\n- 안내문을 고칩니다") for i in range(4)], engine.THEMES[0], dk_)
            h9_ = w.learn_from_ppts([dk_], quiet=True); assert h9_ and h9_["tone"] == "polite" and h9_["lines"] == 4, "내 PPT에서 배우기 실패"
            w.cfg["rules_text"] = "결정 -> 맨 앞으로\n내용: 혼선 -> 숨겨"; r9_ = w.smart_pass(quiet=True)
            assert w.slides[1]["title"] == "결정 사항" and "마련합니다" not in w.slides[1]["body"] and any(x.get("_hide") for x in w.slides) and any("내 규칙" in x for x in r9_) and "혼선이 있습니다" in "".join(x["body"] for x in w.slides), "내 규칙 · 버릇 적용 실패"
            try:
                os.remove(os.path.join(data_dir(), "내 버릇.json"))
            except OSError:
                pass
            if keep_h_:
                auto.save_habits(os.path.join(data_dir(), "내 버릇.json"), keep_h_)
            w.habits = keep_h_; w.cfg["rules_text"] = keep_r_; w.cfg["coach"] = keep_co_; Main.ask_mode = keep_am_; summarize.DOC.clear(); save_json("config.json", w.cfg)
            w.slides = keep_sl_; w.loading = True; w.src.setPlainText(keep_src_); w.loading = False; w.split_text = keep_st_; w.ledger = keep_led_; w.undo.clear(); w.refresh_list(0); w.rebuild()
            op_ = os.path.join(os.path.dirname(out), "한 장 요약.pdf"); w.onepage_to(op_); assert os.path.getsize(op_) > 1000 and export.onepage(w.slides)["groups"], "한 장 요약본 실패"
            assert flow.suggestions(outline.parse_outline("가\n나\n\n개선 방안\n- 가\n\n문제점\n- 나\n\n추진 배경\n- 다")), "순서 제안 실패"
            assert flow.check(outline.parse_outline("가\n나\n\n문제점\n- 가\n\n현황\n- 나\n\n참고\n- 다"))[0] and insight.headline(dict(kind="차트", title="월별", body="1월|10\n2월|14")), "논리 흐름·결론형 제목 실패"
            assert tint_page(w.pages[0][1], "gray").bg and prev.compare([dict(kind="목록", title="가", body="- 접수 건수: 1건")], [dict(kind="목록", title="가", body="- 접수 건수: 2건")])[0], "색 바꿔 보기·지난 보고 견주기 실패"
            pd_ = PresentDialog(w, 5); pd_.next(); pd_.line.setText("질문"); pd_.add_note(); followup_docx(os.path.join(os.path.dirname(out), "후속.docx"), "시험", pd_.notes); pd_.tick.stop()
            src_ = os.path.join(os.path.dirname(out), "보내기 시험.txt"); open(src_, "w", encoding="utf-8").write(SELFTEST)
            made_ = w.make_file(src_); assert os.path.exists(made_[0]) and engine.read_work(made_[0]), "보내기로 바로 만들기 실패"
            w.cfg["watch"] = os.path.dirname(out); w.watch_done = set(os.listdir(w.cfg["watch"])); open(os.path.join(w.cfg["watch"], "지켜보기.txt"), "w", encoding="utf-8").write(SELFTEST)
            os.utime(os.path.join(w.cfg["watch"], "지켜보기.txt"), (time.time() - 10,) * 2); assert w.scan_watch(), "지켜보는 폴더 실패"; w.cfg["watch"] = ""
            w.update_next_now(); assert w.b_next.text() and CommandDialog(w).names and describe_steps(RECIPES["회의 자료  (10분)"][1]), "다음 할 일·명령 칸 실패"
            assert terms.find([dict(kind="목록", title="가", body="- 환자 안전 강화\n- 환자안전 교육")]), "용어 통일 실패"
            keep_ = copy.deepcopy(w.slides); w.auto_fix(); w.slides = keep_
            w.bank = bank.Bank(os.path.join(os.path.dirname(out), "은행.json")); assert w.bank.add_deck("시험", w.slides) and w.bank.search(w.slides[1]["title"]), "슬라이드 은행 실패"
            w.cfg["room"] = dict(on=True, dist=30, screen=1.0, auto=False); assert w.check() is not None and w.need_pt() > 20, "맨 뒷자리 검사 실패"
            w.cfg["room"] = dict(on=True, dist=20, auto=True); sc_ = w.fit_distance(quiet=True); assert sc_ >= 1.0 and w.low_pt(w.pages) >= w.need_pt() - 0.5, "거리에 맞춘 글자 크기 실패"
            w.opt["scale"] = 1.0; w.opt_changed(); w.cfg.pop("room")
            w.opt.update(detail=0); engine.set_opt(w.opt); engine.save_pptx([dict(kind="목록", title="가", body="□ 큰\n○ 작은")], engine.THEMES[0], out)
            from pptx import Presentation
            assert len(Presentation(out).slides) == 2, "숨은 부록 실패"
            w.opt.update(detail=2); engine.set_opt(w.opt); engine.save_pptx(w.slides, engine.THEMES[0], out, state=w.state())
            assert outline.read_file(out).strip(), "만든 PPT를 다시 읽지 못함"
            w.show(); app.processEvents(); ok = not w.grab().isNull()
            msg = f"OK 슬라이드 {len(w.slides)}장, 디자인 {len(engine.THEMES)}종 저장 {n}쪽, 화면 {'정상' if ok else '실패'}"
            code = 0 if ok else 1
        except Exception as e:
            msg, code = f"실패: {e!r}", 1
        open(sys.argv[2], "w", encoding="utf-8").write(msg)
        sys.exit(code)
    if len(sys.argv) >= 3 and sys.argv[1] == "--shot":      # 화면 점검용
        w.loading = True; w.src.setPlainText(SELFTEST); w.loading = False
        w.slides = outline.parse_outline(SELFTEST); w.refresh_list(int(sys.argv[3]) if len(sys.argv) > 3 else 0)
        if len(sys.argv) > 4:
            w.designs.setCurrentRow(int(sys.argv[4]))
        w.rebuild(); w.goto_slide(w.cur())
        w.show(); app.processEvents(); w.grab().save(sys.argv[2])
        if len(sys.argv) > 5:
            d = Settings(w, w.opt, w.cfg); d.show(); app.processEvents(); d.grab().save(sys.argv[5])
        if len(sys.argv) > 6:
            g = Gallery(w, "1E2761"); g.show(); app.processEvents(); g.grab().save(sys.argv[6])
        return
    w.show()
    given = [a for a in sys.argv[1:] if os.path.isfile(a)]        # 파일을 실행 파일 위에 끌어다 놓으면 바로 읽어 온다
    if "--make" in sys.argv[1:] and given:                        # 오른쪽 단추 '보내기': 묻지 않고 바로 PPT로 만든다
        QTimer.singleShot(200, lambda: w.make_files(given))
    elif given:
        QTimer.singleShot(200, lambda: w.load_files(given))
    else:
        QTimer.singleShot(200, lambda: (None if w.cfg.get("setup") else w.first_setup(), w.offer_resume()))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
