"""탐색기 오른쪽 클릭 메뉴 등록·해제 (현재 사용자만, 관리자 권한 불필요)."""
from __future__ import annotations

import sys

KEY_NAME = "DeidMedicalRecord"
LABEL = "의무기록 비식별하기"
TARGETS = [r"Software\Classes\*\shell", r"Software\Classes\Directory\shell"]


def _exe():
    return sys.executable if getattr(sys, "frozen", False) else f'{sys.executable}" "{sys.argv[0]}'


def is_registered() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, TARGETS[0] + "\\" + KEY_NAME).Close()
        return True
    except OSError:
        return False


def register():
    import winreg

    exe = _exe()
    for base in TARGETS:
        k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + "\\" + KEY_NAME)
        winreg.SetValueEx(k, "MUIVerb", 0, winreg.REG_SZ, LABEL)
        winreg.SetValueEx(k, "Icon", 0, winreg.REG_SZ, sys.executable)
        winreg.SetValueEx(k, "MultiSelectModel", 0, winreg.REG_SZ, "Player")
        c = winreg.CreateKey(k, "command")
        winreg.SetValueEx(c, "", 0, winreg.REG_SZ, f'"{exe}" "%1"')
        c.Close()
        k.Close()


def unregister():
    import winreg

    for base in TARGETS:
        for sub in ("\\command", ""):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, base + "\\" + KEY_NAME + sub)
            except OSError:
                pass
