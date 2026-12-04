"""설정·문구·교정 사전을 이 PC 안에만 저장한다."""
import copy
import json
import os

DEFAULTS = {
    "hotkey_toggle": {"mods": ["ctrl", "alt"], "key": "Space"},
    "hotkey_hold": {"mods": ["ctrl", "alt"], "key": "Z"},
    "engine": "accurate",       # accurate(정확) / fast(빠름)
    "input_mode": "type",       # type(직접 입력) / paste(붙여넣기)
    "newline": "enter",         # enter / shift_enter
    "punct": True,
    "mic": "",
    "pos": None,
    "phrases": [
        ["병원명", "가톨릭대학교 부천성모병원"],
        ["부서", "원무팀 법무Unit"],
        ["인사", "안녕하세요. 가톨릭대학교 부천성모병원 원무팀 법무Unit입니다."],
        ["회신", "확인 후 다시 연락드리겠습니다."],
        ["감사", "감사합니다."],
    ],
    "dict": [
        ["부천 성모 병원", "부천성모병원"],
        ["법무 유닛", "법무Unit"],
        ["원무 팀", "원무팀"],
    ],
}


def _dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    path = os.path.join(base, "MalloKeyboardPC")
    os.makedirs(path, exist_ok=True)
    return path


def path():
    return os.path.join(_dir(), "settings.json")


def load():
    data = copy.deepcopy(DEFAULTS)
    try:
        with open(path(), encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            for k in DEFAULTS:
                if k in saved:
                    data[k] = saved[k]
    except (OSError, ValueError):
        pass
    return data


def save(data):
    tmp = path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path())
