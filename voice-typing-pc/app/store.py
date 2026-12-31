"""설정·문구·교정 사전을 이 PC 안에만 저장한다."""
import copy
import hashlib
import json
import os
import re

DEFAULTS = {
    "hotkey_toggle": {"mods": ["ctrl", "alt"], "key": "Space"},
    "hotkey_hold": {"mods": ["ctrl", "alt"], "key": "Z"},
    "hotkey_check": {"mods": ["ctrl", "alt"], "key": "K"},   # 고른 글 맞춤법 검사
    "hotkey_lookup": {"mods": ["ctrl", "alt"], "key": "M"},  # 고른 낱말 의학용어 찾기 (KMLE)
    "hotkey_register": {"mods": ["ctrl", "alt"], "key": "R"},  # 고른 글을 사전에 등록
    "med_terms": [],            # 내 의학용어 [들리는 말, 바뀌는 말] (엑셀·CSV로 불러옴)
    "med_shared": "",           # 공유폴더의 공용 의학용어 파일 (엑셀·CSV)
    "confirm": False,           # 넣기 전 확인 창
    "grammar": True,            # 맞춤법·띄어쓰기 다듬기
    "voice_cmd": True,          # 말로 고치기 ('방금 거 지워' 등)
    "hide_bar": False,          # 막대 숨기고 알림 영역 아이콘으로만
    "update_check": True,       # 새 버전 알림
    # 프로그램별 자동 설정: [실행 파일·창 제목에 들어간 말, 의학용어(on/off/""), 넣는 방식(type/paste/""), 줄바꿈(enter/shift_enter/"")]
    "app_rules": [["kakaotalk.exe", "", "", "shift_enter"], ["naverworks", "", "paste", "shift_enter"],
                  ["naver works", "", "paste", "shift_enter"], ["lineworks", "", "paste", "shift_enter"]],
    "refine": "auto",           # 뒤에서 다시 고치기: auto(성능 좋은 PC만) / on / off
    "mic_warm": True,           # 마이크 미리 열어 두기
    "learn": True,              # 확인 창에서 고친 말 배우기
    "learned": {},
    "numfmt": True,             # 날짜·숫자 정리
    "date_fmt": "dot",          # korean / dot / dash / compact
    "log_today": False,         # 오늘 넣은 글 목록 (메모리에만)
    "agc": True,                # 음량 자동 조절
    "denoise": False,           # 잡음 줄이기
    "preview": True,            # 말하는 중 미리보기
    "busy_mode": "lock",
    "check_alert": True,        # 숫자·좌우·부정어가 들어간 글을 넣으면 노랗게 알리기
    "clip_private": True,       # 클립보드에 넣는 글을 윈도우 클립보드 기록에 남기지 않기
    "clip_clear": 30,           # 이 프로그램이 복사해 준 글을 지우기까지 (초, 0 = 지우지 않음)
    "hotkey_redo": {"mods": ["ctrl", "alt"], "key": "D"},   # 다시 말하기
    "hotkey_capture": {"mods": ["ctrl", "alt"], "key": "O"},   # 화면에서 골라 글자 읽어 넣기
    "hotkey_recapture": {"mods": ["ctrl", "alt"], "key": "P"},   # 같은 자리 다시 읽어 넣기
    "hotkey_pin": {"mods": ["ctrl", "alt"], "key": "L"},   # 지금 칸을 말이 들어갈 곳으로 고정
    "hotkey_autolock": {"mods": ["ctrl", "alt"], "key": "J"},   # 자동 고정 켜고 끄기
    "side_mode": "hold",        # 마우스 옆 단추: hold(누르는 동안 말하기) / toggle(누를 때마다 켜고 끄기)
    "side_block": True,         # 옆 단추 본래 동작(브라우저 뒤로 가기 등) 막기
    "esc_discard": True,        # 말하는 중 Esc: 방금 말 버리기
    "uia_insert": True,         # 웹 방식 메신저도 창을 바꾸지 않고 넣기 시도
    "phone_link": False,        # 휴대폰 음성 인식 글을 블루투스로 받기
    "block_password": True,     # 비밀번호 칸에는 말을 넣지 않기
    "privacy_warn": True,       # 메신저로 가는 글에 주민등록번호·휴대폰·카드 번호가 있으면 묻기
    "my_voice_only": False,     # 등록한 내 목소리와 다른 말은 넣지 않기
    "hotwords": True,           # 내 단어 우선 인식 (아주 가벼움 엔진)
    "my_dept": "",              # 문구·서식의 {부서}
    "my_phone": "",             # 문구·서식의 {내 전화}
    "hotkey_hanen": {"mods": ["ctrl", "alt"], "key": "H"},   # 고른 글 한영 자판 바꾸기
    "learn_edits": True,
    "learn_no": [],             # '아니요'라고 한 고침 (다시 묻지 않는다)        # 넣은 뒤 손으로 고친 낱말을 사전에 넣을지 묻기
    "save_cpu": False,          # 아껴 쓰기: 뒤에서 고치기 끔 + 인식에 코어 2개만
    "app_pin": "",              # 고정한 프로그램(실행 파일 이름): 꺼도 기억
    "app_pin_room": "",         # 그 프로그램에서 정한 대화방(창 제목, 안 읽은 수 뺌)
    "title_pin": True,          # 창 제목줄에 핀 단추 보이기
    "bar_size": "normal",       # 막대 크기: normal / small
    "bar_theme": "dark",        # 막대 색 (ui.THEMES)
    "bar_colors": {},           # '직접 고르기' 색: bg, fg, edge, lock
    "my_name": "",              # 문구·서식의 {내 이름}
    "side_button": "",          # 마우스 옆 단추로 켜고 끄기: "" / x1 / x2
    "ui_scale": "보통",         # 작게 / 보통 / 크게 / 아주 크게
    "bar_fold": False,          # 쉬는 동안 막대를 작은 점으로 접기
    "sound_on": True,           # 시작·멈춤 소리
    "cursor_dot": False,        # 커서 옆 상태 점
    "talk_max": 15,             # 대화 모드 최대 시간 (분, 0 = 끄지 않음)        # 키보드·마우스 쓸 때: hold 모아 두기 / drop 버리기 / type 그냥 넣기
    "auto_pause": True,         # 키보드·마우스를 쓰면 마이크 잠시 멈춤
    "pause_secs": 2,            # 손을 뗀 뒤 다시 듣기까지 (초)
    "pause_move_2s": True,      # 마우스를 2초 넘게 계속 움직이면 멈춤
    "shared_path": "",          # 공유폴더의 공용 문구·서식 파일
    # 서식: 줄 끝이 ':'인 줄이 칸이 된다.
    "templates": [
        ["SOAP", "S:\nO:\nA:\nP:"],
        ["초진", "주호소:\n현병력:\n과거력:\n활력징후:\n진단:\n계획:"],
        ["경과", "경과:\n검사:\n계획:"],
    ],
    "recent_apps": [],
    "first_run_done": False,
    "speaker_on": True,
    "bar_buttons": ["mode", "mic", "pin", "phrases", "log", "settings", "min", "close"],   # 막대 단추와 차례
    "idle_off": 60,
    "eng_terms": True,          # 한글 발음 영어 의학용어 → 영어 (의학용어 모드)
    "mixed_lang": False,        # 영어 섞어 말하기 (인식 엔진이 언어를 스스로 판단)             # 말이 없으면 자동으로 끄기까지 (초, 0 = 끄지 않음)         # 대화 요약에서 화자 구분 (의사·환자)    # 처음 실행 안내(마이크 설정)를 마쳤는지
    "engine": "auto",           # auto(이 PC 메모리에 맞춤) / accurate(정확, 큰 모델) / light(가벼움, 작은 모델) / fastest(아주 빠름)
    "engine_v4": True,
    "pin_v1": True,
    "min_v1": True,
    "busy_v2": True,            # 1.1.76: 키보드·마우스를 써도 '처음 칸에 계속 넣기'를 기본으로 (한 번만)
    "pcsound_v2": True,
    "engine_v5": True,          # 1.1.57: 변환이 더디다는 의견으로 '자동' = 빠르게 넣고 뒤에서 정확하게 고치기 (한 번만)          # 1.1.55: 4GB PC에서 버벅인다는 의견으로 '자동'을 기본으로 (한 번만)
    "engine_v2": True,
    "engine_v3": True,          # 1.1.48: 잘 못 알아듣는다는 의견으로 '정확 + 실시간 입력'을 기본으로 (한 번만)
    "end_wait": 0.7,            # 말 끝 기다림(초)
    "gate_db": None,            # 주변 소리 거르기 기준(dB): 마이크 테스트로 맞춘다
    "noise_filter": "보통",     # 끔 / 약하게 / 보통 / 강하게
    "live_type": True,
    "ai_fix": False,            # AI 교정 (켜야만 동작, 받아 적은 문장을 Anthropic으로 보냄)
    "ai_key": "",               # API 키 (윈도우 DPAPI로 잠가 저장)         # 실시간 입력: 말하는 동안 바로 넣고 끝에 정확한 인식으로 고치기
    "input_mode": "type",       # type(직접 입력) / paste(붙여넣기)
    "newline": "enter",         # enter / shift_enter
    "punct": True,
    "medical": False,           # 의학용어 모드 (의무기록용 약어·단위 바꾸기)
    "imaging_abbr": True,       # CT·MRI 등 영상 검사 약어는 의학용어 모드와 상관없이 바로잡기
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
    "pc_sound": False,          # PC에서 나는 소리(동영상·화상회의)가 마이크에 들어오면 넣지 않기 (켜면 씀)
    "field_words": True,        # 지금 쓰는 칸에 이미 있는 낱말을 우대 (내 단어 살리기)
    "show_fixes": True,         # 내 단어로 고치거나 뒤에서 고친 낱말을 막대에 잠깐 보이기
}


def data_dir():
    return _dir()


def root_dir():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    path = os.path.join(base, "MalloKeyboardPC")
    os.makedirs(path, exist_ok=True)
    return path


# ── 사용자 (공용 PC에서 사람마다 목소리·사전·설정을 따로) ──
DEFAULT_USER = "기본"


def _profiles_path():
    return os.path.join(root_dir(), "profiles.json")


def profiles():
    """{"current": 이름, "names": [이름…]}"""
    try:
        with open(_profiles_path(), encoding="utf-8") as f:
            obj = json.load(f)
        names = [n for n in obj.get("names", []) if isinstance(n, str) and n.strip()]
        if DEFAULT_USER not in names:
            names.insert(0, DEFAULT_USER)
        cur = obj.get("current") if obj.get("current") in names else DEFAULT_USER
        return {"current": cur, "names": names}
    except (OSError, ValueError):
        return {"current": DEFAULT_USER, "names": [DEFAULT_USER]}


def _write_profiles(obj):
    tmp = _profiles_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _profiles_path())


def safe_name(name):
    return re.sub(r'[\\/:*?"<>|.]', "_", (name or "").strip())[:20]


def profile_dir(name):
    """'기본' 사용자는 예전 자리 그대로, 다른 사용자는 profiles\이름 폴더."""
    if not name or name == DEFAULT_USER:
        return root_dir()
    return os.path.join(root_dir(), "profiles", safe_name(name))


def current_user():
    return profiles()["current"]


def add_user(name):
    """새 사용자를 만든다. 이 PC 기기 설정(마이크·엔진·소리 거르기)만 지금 사용자에게서 옮긴다. 성공하면 None, 아니면 오류 문장."""
    name = safe_name(name)
    if not name:
        return "이름을 적어 주세요."
    obj = profiles()
    if name in obj["names"]:
        return "이미 있는 이름입니다."
    d = profile_dir(name)
    os.makedirs(d, exist_ok=True)
    cur = load()
    seed = {k: cur[k] for k in ("mic", "engine", "gate_db", "refine", "save_cpu", "mic_warm", "ui_scale") if k in cur}
    seed["my_name"] = name
    with open(os.path.join(d, "settings.json"), "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=2)
    obj["names"].append(name)
    _write_profiles(obj)
    return None


def set_user(name):
    obj = profiles()
    if name in obj["names"]:
        obj["current"] = name
        _write_profiles(obj)


def remove_user(name):
    """사용자를 목록에서 지우고 그 사람 폴더도 지운다 ('기본'은 지우지 않는다)."""
    if name == DEFAULT_USER:
        return
    obj = profiles()
    if name in obj["names"]:
        obj["names"].remove(name)
        if obj["current"] == name:
            obj["current"] = DEFAULT_USER
        _write_profiles(obj)
        import shutil
        shutil.rmtree(profile_dir(name), ignore_errors=True)


def _dir():
    path = profile_dir(current_user())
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
            if "first_run_done" not in saved:
                data["first_run_done"] = True   # 이미 쓰던 PC: 처음 실행 안내를 다시 띄우지 않는다
            if not saved.get("engine_v3"):
                # 인식이 엉뚱하다는 의견: 최종 글은 '정확'으로, 속도는 실시간 입력으로, 문장이 덜 끊기게.
                data.update({"engine": "accurate", "live_type": True, "end_wait": 0.7,
                             "engine_v2": True, "engine_v3": True})
            if not saved.get("engine_v4") and data.get("engine") in ("accurate", "fast"):
                data["engine"] = "auto"
            data["engine_v4"] = True
            if not saved.get("pin_v1"):
                # 1.1.79: 막대에 '칸 지정' 단추를 넣는다 (말하기 바로 뒤)
                bb = list(data.get("bar_buttons") or [])
                if "pin" not in bb:
                    i = bb.index("mic") + 1 if "mic" in bb else len(bb)
                    data["bar_buttons"] = bb[:i] + ["pin"] + bb[i:]
                data["pin_v1"] = True
            if not saved.get("min_v1"):
                # 1.1.81: 막대에 최소화(—) 단추 (닫기 바로 앞)
                bb = list(data.get("bar_buttons") or [])
                if "min" not in bb:
                    i = bb.index("close") if "close" in bb else len(bb)
                    data["bar_buttons"] = bb[:i] + ["min"] + bb[i:]
                data["min_v1"] = True
            if not saved.get("busy_v2"):
                # '처음 칸에 계속 넣기'가 새 기본값: 예전 기본값(모아 두기)을 쓰던 사람만 바꾼다
                if saved.get("busy_mode", "hold") == "hold":
                    data["busy_mode"] = "lock"
                data["busy_v2"] = True
            if not saved.get("rules_v2"):
                # 1.1.67: 네이버웍스(옛 라인웍스)는 붙여넣기 + Shift+Enter로 (메신저에 글이 안 들어간다는 의견)
                have = {str(r[0]).lower() for r in data.get("app_rules") or [] if r}
                for r in DEFAULTS["app_rules"]:
                    if r[0] not in have:
                        data.setdefault("app_rules", []).append(list(r))
                data["rules_v2"] = True
            if not saved.get("pcsound_v2"):
                # 1.1.114: 'PC 소리 무시'는 일부 PC에서 프로그램이 꺼지는 원인이 될 수 있어 기본으로 끈다 (원하면 켬)
                data["pc_sound"] = False
                data["pcsound_v2"] = True
            if not saved.get("engine_v5"):
                data["engine"] = "auto"
            data["engine_v5"] = True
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


# ── 설정 통째로 옮기기 (다른 PC·다른 직원) ──
MOVE_SKIP = ("pos", "recent_apps", "cleaned_v3", "learned")
MERGE_KEYS = ("phrases", "dict", "templates", "app_rules")


def export_all(file_path, data):
    obj = {"kind": "malo-keyboard-pc-settings"}
    obj.update({k: v for k, v in data.items() if k not in MOVE_SKIP})
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def import_all(file_path, data):
    """설정은 가져온 것으로 바꾸고, 문구·사전·서식·프로그램별 설정은 지금 것에 더한다. 더한 항목 수를 돌려준다."""
    with open(file_path, encoding="utf-8-sig") as f:
        obj = json.load(f)
    if not isinstance(obj, dict) or obj.get("kind") != "malo-keyboard-pc-settings":
        raise ValueError("말로 쓰는 키보드 PC 설정 파일이 아닙니다")
    added = 0
    for k in DEFAULTS:
        if k in MOVE_SKIP or k not in obj:
            continue
        if k in MERGE_KEYS:
            have = {tuple(x) for x in data.get(k) or []}
            new = [list(x) for x in obj[k] or [] if isinstance(x, (list, tuple)) and tuple(x) not in have]
            data[k] = list(data.get(k) or []) + new
            added += len(new)
        elif isinstance(obj[k], type(DEFAULTS[k])) or DEFAULTS[k] is None:
            data[k] = obj[k]
    return added


def export_shared(file_path, data):
    """공유폴더에 둘 공용 문구·서식 파일을 만든다."""
    obj = {"kind": "malo-keyboard-pc-shared", "phrases": _pairs(data.get("phrases")), "templates": _pairs(data.get("templates")),
           "dict": _pairs(data.get("dict"))}
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


# ── 내 목소리 (화자 구분용 목소리 특징, 이 PC에만 저장) ──
def _voice_path():
    return os.path.join(data_dir(), "voiceprint.json")


def load_voice():
    try:
        with open(_voice_path(), encoding="utf-8") as f:
            v = json.load(f).get("emb")
        return v if isinstance(v, list) and len(v) >= 64 else None
    except (OSError, ValueError, AttributeError):
        return None


def save_voice(vector):
    os.makedirs(data_dir(), exist_ok=True)
    with open(_voice_path(), "w", encoding="utf-8") as f:
        json.dump({"emb": [round(float(x), 6) for x in vector]}, f)


def clear_voice():
    try:
        os.remove(_voice_path())
    except OSError:
        pass
