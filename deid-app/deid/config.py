"""설정·용도별 설정·단어장 저장."""
from __future__ import annotations

import copy
import json
import os

from .detect import CATEGORIES

APP_NAME = "의무기록 비식별 도우미"
APP_VER = "1.1.0"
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
                    "기타 단어": "전체 가림"},
        "visual": True, "recheck": True,
    },
    "연구·학회용": {
        "methods": {"환자 이름": "가명", "보호자 이름": "가명", "주민등록번호": "전체 가림",
                    "등록번호": "가명", "전화번호": "전체 가림", "주소": "부분 가림", "이메일": "전체 가림",
                    "기타 단어": "가명"},
        "visual": True, "recheck": True,
    },
    "교육자료용": {
        "methods": {c: "전체 가림" for c in CATEGORIES},
        "visual": True, "recheck": True,
    },
}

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
    "user_presets": {},
    "always_words": [],  # [[항목, 단어]]
    "never_words": [],  # [단어]
    "force_ocr": False,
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
                self.data["methods"].setdefault(c, "전체 가림")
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

    def mask_rgb(self):
        return MASK_COLORS.get(self.data.get("mask_color"), (0, 0, 0))

    def mark_path(self):
        p = self.data.get("mark_file") or ""
        if self.data.get("mask_style") == "마크" and p and os.path.exists(p):
            return p
        return None
