# -*- coding: utf-8 -*-
"""환자 정보 저장 전 검사: 주민등록번호·전화번호·등록번호·이름 꼴을 찾아 가린다."""
import re

RULES = [
    ("주민등록번호", re.compile(r"(?<!\d)(\d{6})\s*-\s*[1-8]\d{6}(?!\d)"), lambda m: m.group(1) + "-*******"),
    ("전화번호", re.compile(r"(?<!\d)(01[016789])[-.\s]?\d{3,4}[-.\s]?(\d{4})(?!\d)"), lambda m: f"{m.group(1)}-****-{m.group(2)}"),
    ("등록번호", re.compile(r"((?:등록|환자|병록|차트|수진자)\s*번호\s*[:：]?\s*)\d{5,10}"), lambda m: m.group(1) + "********"),
    ("이름", re.compile(r"((?:환자명?|성명|이름|보호자|수진자)\s*[:：]\s*)([가-힣])[가-힣]{1,3}(?![가-힣])"), lambda m: m.group(1) + m.group(2) + "○○"),
    ("이름", re.compile(r"(?<![가-힣])([가-힣])[가-힣]{1,3}(\s*\((?:남|여|M|F)\s*[/,·]\s*\d{1,3}\s*세?\))"), lambda m: m.group(1) + "○○" + m.group(2)),
]


def find(text):
    """→ [(종류, 찾은 글)]"""
    return [(name, m.group(0)) for name, rx, _ in RULES for m in rx.finditer(text or "")]


def mask(text):
    for _, rx, fn in RULES:
        text = rx.sub(fn, text or "")
    return text


def scan(slides):
    """→ {슬라이드 번호: [(종류, 찾은 글)]}"""
    out = {}
    for i, sl in enumerate(slides):
        hits = find(sl.get("title", "")) + find(sl.get("body", ""))
        if hits:
            out[i] = hits
    return out
