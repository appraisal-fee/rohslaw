"""설정·용도별 설정·단어장 저장."""
from __future__ import annotations

import copy
import json
import os

from .detect import CATEGORIES, DEMO_METHOD, NAME_STYLES, default_method
from .guideline import RESEARCH_METHODS

APP_NAME = "의무기록 비식별 도우미"
APP_VER = "1.8.0"
RULE_VER = "2026.12 (보건의료데이터 활용 가이드라인 2026.11 반영)"
DEVELOPER = "노상엽"


def app_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
    d = os.path.join(base, "의무기록비식별")
    os.makedirs(d, exist_ok=True)
    return d


MASK_COLORS = {"검정": (0, 0, 0), "남색": (30, 58, 110), "회색": (110, 116, 128), "흰색": (255, 255, 255)}

BUILTIN_PRESETS = {
    "법원 제출용": {
        "methods": {"환자 이름": "부분 가림", "보호자 이름": "부분 가림", "주민등록번호": "부분 가림",
                    "등록번호": "전체 가림", "전화번호": "부분 가림", "주소": "부분 가림", "이메일": "전체 가림",
                    "날짜": "가리지 않음", "사건번호": "가리지 않음", "당사자 이름": "부분 가림", "제3자 이름": "부분 가림", "생년월일": "부분 가림", "나이": "부분 가림",
                    "의료인 이름": "가리지 않음", "계좌·카드번호": "전체 가림", "기타 단어": "전체 가림"},
        "visual": True, "recheck": True,
    },
    "연구·학회용": {
        # 보건의료데이터 활용 가이드라인(2026.11) 안전기준에 맞춘 처리 방식
        "methods": dict(RESEARCH_METHODS),
        "visual": True, "recheck": True,
    },
    "경찰·수사기관 제출용": {
        "methods": {"환자 이름": "부분 가림", "보호자 이름": "부분 가림", "주민등록번호": "부분 가림",
                    "등록번호": "전체 가림", "전화번호": "부분 가림", "주소": "부분 가림", "이메일": "전체 가림",
                    "날짜": "가리지 않음", "사건번호": "가리지 않음", "당사자 이름": "부분 가림", "제3자 이름": "부분 가림", "생년월일": "부분 가림", "나이": "부분 가림",
                    "의료인 이름": "가리지 않음", "계좌·카드번호": "전체 가림", "기타 단어": "전체 가림"},
        "visual": True, "recheck": True,
    },
    "교육자료용": {
        "methods": {**{c: "전체 가림" for c in CATEGORIES}, "환자 이름": DEMO_METHOD, "나이": "부분 가림",
                    "생년월일": "부분 가림"},
        "visual": True, "recheck": True,
    },
}

# 이름을 '나이·성별로' 바꿀 때 용도별 기본 모양
BUILTIN_NAME_STYLE = {"법원 제출용": NAME_STYLES[0], "경찰·수사기관 제출용": NAME_STYLES[0],
                      "연구·학회용": NAME_STYLES[1], "교육자료용": NAME_STYLES[2]}

DEFAULTS = {
    "preset": "법원 제출용",
    "methods": copy.deepcopy(BUILTIN_PRESETS["법원 제출용"]["methods"]),
    "visual": True,
    "recheck": True,
    "save_map": False,
    "report": True,
    "out_mode": "same",  # same: 원본 폴더 안 '비식별' 폴더 / pick: 직접 고른 폴더
    "out_dir": "",
    "mask_color": "검정",
    "mask_style": "색 상자",  # 색 상자 / 마크
    "mark_file": "",
    "preset_masks": {},
    "name_styles": {},  # 용도 → 이름 대신 넣을 모양 ('기본' = 따로 정하지 않은 용도)  # 용도 이름 → {"style", "color", "mark"} (없으면 기본 가림 표시를 따름)
    "user_presets": {},
    "always_words": [],  # [[항목, 단어]]
    "never_words": [],  # (예전 형식) [단어] → exclusions 로 옮김
    "exclusions": [],  # [[항목 또는 '전체', 값, 메모]] 늘 제외 목록
    "force_ocr": False,
    "records_only": True,  # 의무기록 쪽만 가리기 (법원·기관 서류 쪽은 그대로)
    "staff_exclude": True,  # 의료진 이름은 가리지 않음
    "label_rules": [],  # 사용자가 가르친 규칙 [[이름표, 항목, 값 모양, 메모]]
    "fast": False,
    "ner": True,  # 인공지능으로 이름표 없는 이름·주소 찾기
    "audit_log": True,  # 내부 작업 기록(해시 포함) 따로 저장
    "audit_dir": "",  # 비우면 %APPDATA%\의무기록비식별\작업기록
    "scrub_meta": True,  # 문서 속성(작성자·수정자 등) 지우기
    "blur_orig": True,  # 미리보기 원본의 개인정보 자리 흐리게
}


class Settings:
    def __init__(self):
        self.path = os.path.join(app_dir(), "settings.json")
        self.data = copy.deepcopy(DEFAULTS)
        try:
            with open(self.path, encoding="utf-8") as f:
                saved = json.load(f)
            self.data.update(saved)
            for c in CATEGORIES:
                self.data["methods"].setdefault(c, default_method(c))
            # 예전 '가리지 않을 단어'를 제외 목록으로 옮김
            old = self.data.get("never_words") or []
            if old:
                have = {e[1] for e in self.data["exclusions"]}
                self.data["exclusions"] += [["전체", w, "예전 단어장"] for w in old if w not in have]
                self.data["never_words"] = []
        except (OSError, ValueError):
            pass

    def __getitem__(self, k):
        return self.data[k]

    def __setitem__(self, k, v):
        self.data[k] = v

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def presets(self) -> dict:
        p = copy.deepcopy(BUILTIN_PRESETS)
        p.update(self.data.get("user_presets", {}))
        return p

    def cur_preset(self) -> str:
        """가림 표시·이름 모양을 따를 용도: 처리 방식만 고쳐 '직접 설정'이 되어도 마지막에 고른 용도를 따른다"""
        p = self.data.get("preset", "")
        return p if p != "직접 설정" else (self.data.get("mask_preset") or p)

    def base_mask(self) -> dict:
        return {"style": self.data.get("mask_style", "색 상자"), "color": self.data.get("mask_color", "검정"),
                "mark": self.data.get("mark_file", "")}

    def mask_for(self, preset: str | None = None) -> dict:
        """용도별 가림 표시. 따로 정하지 않은 용도는 기본 가림 표시를 따른다."""
        name = preset if preset is not None else self.cur_preset()
        return self.data.get("preset_masks", {}).get(name) or self.base_mask()

    def mask_rgb(self, preset: str | None = None):
        return MASK_COLORS.get(self.mask_for(preset).get("color"), (0, 0, 0))

    def mark_path(self, preset: str | None = None):
        m = self.mask_for(preset)
        p = m.get("mark") or ""
        if m.get("style") == "마크" and p and os.path.exists(p):
            return p
        return None

    def name_style(self, preset: str | None = None) -> str:
        name = preset if preset is not None else self.cur_preset()
        ns = self.data.get("name_styles", {})
        return ns.get(name) or BUILTIN_NAME_STYLE.get(name) or ns.get("기본") or NAME_STYLES[1]

    def mask_label(self, preset: str | None = None) -> str:
        m = self.mask_for(preset)
        own = (preset if preset is not None else self.cur_preset()) in self.data.get("preset_masks", {})
        txt = f"{m.get('color', '검정')} 상자" + (" + 마크" if self.mark_path(preset) else "")
        return txt + ("" if own else " (기본)")
