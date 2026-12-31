"""문제 보고서: 오류 기록·설정(개인 내용 뺌)·PC 정보를 zip 하나로 묶는다. 음성과 받아쓴 글은 넣지 않는다."""
import json
import os
import platform
import sys
import tempfile
import time
import traceback
import zipfile

import store

_errors = []      # 이번 실행 중 생긴 오류 (최근 200개)


def log_error(where, exc=None):
    """오류를 기억하고 파일에도 남긴다 (글 내용은 남기지 않는다)."""
    line = "%s  %s  %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), where,
                           "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-1500:] if exc else "")
    _errors.append(line)
    del _errors[:-200]
    try:
        path = os.path.join(store.data_dir(), "errors.log")
        if os.path.exists(path) and os.path.getsize(path) > 512 * 1024:
            os.replace(path, path + ".old")
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def install_hooks(root):
    """잡히지 않은 오류를 기록한다 (프로그램은 그대로 돈다)."""
    old = sys.excepthook

    def hook(t, v, tb):
        log_error("처리 안 된 오류", v)
        old(t, v, tb)
    sys.excepthook = hook
    root.report_callback_exception = lambda t, v, tb: log_error("화면 처리 중 오류", v)


SAFE_KEYS_DROP = ("ai_key", "phrases", "templates", "dict", "med_terms", "learned", "recent_apps", "my_name",
                  "my_dept", "my_phone", "app_pin_room", "pos")


def _settings(cfg):
    out = {}
    for k, v in cfg.items():
        if k in SAFE_KEYS_DROP:
            out[k] = "(%d개)" % len(v) if isinstance(v, (list, dict)) else ("(있음)" if v else "(없음)")
        else:
            out[k] = v
    return out


def _pc_info(app):
    info = {"프로그램 버전": "1.1.%s" % getattr(__import__("_build"), "BUILD", "?") if _has_build() else "소스",
            "윈도우": platform.platform(), "CPU 수": os.cpu_count(), "파이썬": sys.version.split()[0],
            "만든 때": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                        ("avail", ctypes.c_ulonglong)] + [("x%d" % i, ctypes.c_ulonglong) for i in range(5)]
        m = MS()
        m.l = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        info["메모리"] = "%.1f GB (남은 것 %.1f GB)" % (m.total / 2 ** 30, m.avail / 2 ** 30)
    except Exception:  # noqa: BLE001
        pass
    try:
        info["화면"] = "%dx%d" % (app.root.winfo_screenwidth(), app.root.winfo_screenheight())
        import engine
        info["인식 방식"] = "%s → %s" % (app.cfg.get("engine"), engine.resolve_kind(app.cfg.get("engine")))
        info["엔진 준비"] = bool(getattr(app, "ready", False))
        info["단축키 등록 실패"] = getattr(app, "_hk_failed", None)
        info["마이크 목록"] = [n for n in engine.list_mics()] if hasattr(engine, "list_mics") else "?"
    except Exception as e:  # noqa: BLE001
        info["정보 읽기 오류"] = repr(e)
    return info


def _has_build():
    try:
        __import__("_build")
        return True
    except Exception:  # noqa: BLE001
        return False


def make(app, folder=None):
    """보고서 zip 경로를 돌려준다 (바탕 화면에 만든다)."""
    folder = folder or os.path.join(os.path.expanduser("~"), "Desktop")
    if not os.path.isdir(folder):
        folder = tempfile.gettempdir()
    path = os.path.join(folder, "말로쓰는키보드PC_문제보고서_%s.zip" % time.strftime("%Y%m%d_%H%M%S"))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("읽어 주세요.txt", "말로 쓰는 키보드 PC 문제 보고서\r\n\r\n"
                   "· 들어 있는 것: 오류 기록, 설정(문구·사전·이름 등 개인 내용은 개수만), PC 정보\r\n"
                   "· 들어 있지 않은 것: 음성, 받아쓴 글, 넣은 글, API 키\r\n"
                   "이 파일을 개발자에게 보내 주세요.\r\n")
        z.writestr("PC 정보.json", json.dumps(_pc_info(app), ensure_ascii=False, indent=2, default=str))
        z.writestr("설정.json", json.dumps(_settings(app.cfg), ensure_ascii=False, indent=2, default=str))
        z.writestr("이번 실행 오류.txt", "\n".join(_errors) or "없음")
        for name in ("errors.log", "errors.log.old"):
            p = os.path.join(store.data_dir(), name)
            if os.path.exists(p):
                z.write(p, name)
        cp = os.path.join(store.root_dir(), "crash.log")        # 갑자기 꺼질 때 남는 기록
        if os.path.exists(cp) and os.path.getsize(cp) > 0:
            z.write(cp, "crash.log")
        for name in ("malo_update_result.txt", "malo_update_log.txt"):
            p = os.path.join(tempfile.gettempdir(), name)
            if os.path.exists(p):
                z.write(p, name)
    return path
