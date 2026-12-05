"""설정·문구·교정 사전을 이 PC 안에만 저장한다."""
import copy
import hashlib
import json
import os

DEFAULTS = {
    "hotkey_toggle": {"mods": ["ctrl", "alt"], "key": "Space"},
    "hotkey_hold": {"mods": ["ctrl", "alt"], "key": "Z"},
    "hotkey_check": {"mods": ["ctrl", "alt"], "key": "K"},   # 고른 글 맞춤법 검사
    "confirm": False,           # 넣기 전 확인 창
    "grammar": True,            # 맞춤법·띄어쓰기 다듬기
    "voice_cmd": True,          # 말로 고치기 ('방금 거 지워' 등)
    "hide_bar": False,          # 막대 숨기고 알림 영역 아이콘으로만
    "update_check": True,       # 새 버전 알림
    # 프로그램별 자동 설정: [실행 파일·창 제목에 들어간 말, 의학용어(on/off/""), 넣는 방식(type/paste/""), 줄바꿈(enter/shift_enter/"")]
    "app_rules": [["kakaotalk.exe", "", "", "shift_enter"]],
    "recent_apps": [],
    "engine": "accurate",       # accurate(정확) / fast(빠름)
    "input_mode": "type",       # type(직접 입력) / paste(붙여넣기)
    "newline": "enter",         # enter / shift_enter
    "punct": True,
    "medical": False,           # 의학용어 모드 (의무기록용 약어·단위 바꾸기)
    "mic": "",
    "pos": None,
    "phrases": [
        ["인사", "안녕하세요."],
        ["회신", "확인 후 다시 연락드리겠습니다."],
        ["부재", "지금은 통화가 어렵습니다. 끝나는 대로 연락드리겠습니다."],
        ["감사", "감사합니다."],
        ["마무리", "좋은 하루 보내세요."],
    ],
    "dict": [],
    "cleaned_v3": True,
}


def data_dir():
    return _dir()


def _dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    path = os.path.join(base, "MalloKeyboardPC")
    os.makedirs(path, exist_ok=True)
    return path


def path():
    return os.path.join(_dir(), "settings.json")


# 지워야 할 낱말(병원·개인 이름 등)의 지문. 내용 대신 지문만 둔다.
PRIVATE_WORDS = {
    "1d8a7bfb7ead30278ab0abc9cc4f4838db7af01c71ca9b2a8bf77573d729c528",
    "1f5a0d3b085e0173a636cd58362fc65fd0928aa5eb83d3798e4f7751d7f52d42",
    "299b856f8a5f06b746bee1d0bf6625e664326a1c85b3e1bca37817001d56a23c",
    "45a07f39267ffa375d6ca6bd0c55b506e7a9d6f080233499e8334ced169e0ac5",
    "4f4c2d79c47ca512edb75c4d51ffb30e338f4220a6ca9ab12f925ed22ef2308c",
    "67568447fb0fb3806eabaefd09fa34fbe80e1fef263609a66498abf41decfb0f",
    "9053a17540836fcdc1bb0c87890dfa50d444274899c22030606e997ac7c9a1f5",
    "cc21e2f8fbf306fb5b7ea4f2d0d19ddde645fc972a32028e5402267571f27de9",
}


def has_private(text):
    """글 안에 지워야 할 낱말(2~3글자)이 있는지 지문으로 확인한다. 띄어쓰기는 무시한다."""
    t = "".join((text or "").split())
    for n in (2, 3):
        for i in range(len(t) - n + 1):
            if hashlib.sha256(t[i:i + n].encode("utf-8")).hexdigest() in PRIVATE_WORDS:
                return True
    return False


def _clean(data):
    """예전 버전에서 저장된 병원·개인 정보 문구와 사전을 지우고 기본 인사말을 채운다."""
    keep = lambda items: [x for x in items if not (has_private(x[0]) or has_private(x[1]))]
    phrases = keep(data.get("phrases") or [])
    have = {x[1] for x in phrases}
    phrases += [list(x) for x in DEFAULTS["phrases"] if x[1] not in have]
    data["phrases"] = phrases
    data["dict"] = keep(data.get("dict") or [])
    data["cleaned_v3"] = True
    return data


def load():
    data = copy.deepcopy(DEFAULTS)
    saved = None
    try:
        with open(path(), encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            for k in DEFAULTS:
                if k in saved:
                    data[k] = saved[k]
    except (OSError, ValueError):
        pass
    if isinstance(saved, dict) and not saved.get("cleaned_v3"):
        data = _clean(data)
        try:
            save(data)
        except OSError:
            pass
    return data


def save(data):
    tmp = path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path())


# ── 휴대폰(말로 쓰는 키보드)과 문구·교정 사전 주고받기 ──
# 휴대폰 앱의 '백업 파일로 저장' 파일(json)을 그대로 읽고, 휴대폰이 읽을 수 있는 같은 형식으로 저장한다.

def _pairs(items):
    out = []
    for x in items or []:
        if isinstance(x, (list, tuple)) and len(x) >= 2:
            out.append([str(x[0]), str(x[1])])
    return out


def import_phone(file_path, data):
    """휴대폰 백업 파일에서 문구·교정 사전을 가져와 지금 것에 더한다 (같은 것은 건너뜀). (문구 수, 사전 수)를 돌려준다."""
    with open(file_path, encoding="utf-8") as f:
        obj = json.load(f)
    if not isinstance(obj, dict) or "phrases" not in obj or "dict" not in obj:
        raise ValueError("말로 쓰는 키보드 백업 파일이 아닙니다")
    added = []
    for key in ("phrases", "dict"):
        have = {tuple(x) for x in _pairs(data.get(key))}
        new = [x for x in _pairs(obj.get(key)) if tuple(x) not in have]
        data[key] = _pairs(data.get(key)) + new
        added.append(len(new))
    return tuple(added)


def export_phone(file_path, data):
    """휴대폰 앱의 '백업 파일 불러오기'로 읽을 수 있는 파일로 저장한다 (문구·교정 사전만)."""
    obj = {"from": "pc", "phrases": _pairs(data.get("phrases")), "dict": _pairs(data.get("dict"))}
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
