"""윈도우 전용 기능: 커서 자리에 글자 넣기, 전역 단축키, 포커스를 뺏지 않는 창."""
import ctypes
import threading
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

ULONG_PTR = ctypes.c_size_t

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
VK_SHIFT, VK_CONTROL, VK_MENU, VK_RETURN = 0x10, 0x11, 0x12, 0x0D
VK_LWIN, VK_RWIN = 0x5B, 0x5C

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x0001, 0x0002, 0x0004, 0x4000

GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.GetParent.argtypes = [wintypes.HWND]
user32.GetParent.restype = wintypes.HWND
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = wintypes.LONG
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
user32.SetWindowLongW.restype = wintypes.LONG
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
kernel32.GetCurrentThreadId.restype = wintypes.DWORD
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE

KEY_NAMES = (["Space"] + [chr(c) for c in range(ord("A"), ord("Z") + 1)]
             + ["F%d" % i for i in range(1, 13)] + ["Pause", "ScrollLock", "Insert"])


def vk_of(name):
    if name == "Space":
        return 0x20
    if len(name) == 1 and name.isalpha():
        return ord(name.upper())
    if name.startswith("F") and name[1:].isdigit():
        return 0x70 + int(name[1:]) - 1
    return {"Pause": 0x13, "ScrollLock": 0x91, "Insert": 0x2D}.get(name, 0)


def mods_of(mods):
    value = 0
    if "ctrl" in mods:
        value |= MOD_CONTROL
    if "alt" in mods:
        value |= MOD_ALT
    if "shift" in mods:
        value |= MOD_SHIFT
    return value


def hotkey_label(hk):
    names = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift"}
    parts = [names[m] for m in ("ctrl", "alt", "shift") if m in hk.get("mods", [])]
    return "+".join(parts + [hk.get("key", "")])


def set_dpi_aware():
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        try:
            user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass


def single_instance(name="MalloKeyboardPC.SingleInstance"):
    """이미 실행 중이면 False."""
    handle = kernel32.CreateMutexW(None, False, name)
    single_instance.handle = handle  # 프로그램이 끝날 때까지 잡고 있는다.
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def make_noactivate(tk_window):
    """눌러도 포커스를 가져가지 않는 창으로 만든다 (글자를 넣을 프로그램이 계속 선택된 채로 남는다)."""
    tk_window.update_idletasks()
    hwnd = user32.GetParent(tk_window.winfo_id()) or tk_window.winfo_id()
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_TOOLWINDOW)
    return hwnd


def _key(vk=0, scan=0, flags=0):
    item = INPUT()
    item.type = INPUT_KEYBOARD
    item.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    return item


def _send(items):
    if not items:
        return 0
    array = (INPUT * len(items))(*items)
    return user32.SendInput(len(items), array, ctypes.sizeof(INPUT))


def wait_modifiers_released(timeout=1.5):
    """단축키의 Ctrl·Alt·Shift가 아직 눌려 있으면 글자가 단축키로 먹히므로 잠시 기다린다."""
    end = time.time() + timeout
    while time.time() < end:
        if not any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in (VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN)):
            return True
        time.sleep(0.02)
    return False


def type_text(text, newline="enter"):
    """지금 선택된 프로그램의 커서 자리에 글자를 넣는다."""
    wait_modifiers_released()
    items = []
    for ch in text.replace("\r\n", "\n"):
        if ch == "\n":
            _send(items)
            items = []
            keys = []
            if newline == "shift_enter":
                keys.append(_key(vk=VK_SHIFT))
            keys += [_key(vk=VK_RETURN), _key(vk=VK_RETURN, flags=KEYEVENTF_KEYUP)]
            if newline == "shift_enter":
                keys.append(_key(vk=VK_SHIFT, flags=KEYEVENTF_KEYUP))
            _send(keys)
            time.sleep(0.03)
            continue
        data = ch.encode("utf-16-le")
        for i in range(0, len(data), 2):
            unit = data[i] | (data[i + 1] << 8)
            items.append(_key(scan=unit, flags=KEYEVENTF_UNICODE))
            items.append(_key(scan=unit, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))
        if len(items) >= 40:
            _send(items)
            items = []
            time.sleep(0.005)
    _send(items)


def send_paste():
    wait_modifiers_released()
    _send([_key(vk=VK_CONTROL), _key(vk=ord("V")), _key(vk=ord("V"), flags=KEYEVENTF_KEYUP),
           _key(vk=VK_CONTROL, flags=KEYEVENTF_KEYUP)])


class Hotkeys:
    """전역 단축키 두 개: 켜고 끄기(toggle), 누르고 있는 동안만(hold)."""

    def __init__(self, callback):
        self.callback = callback
        self._thread = None
        self._tid = 0
        self.failed = []

    def register(self, toggle, hold):
        self.stop()
        ready = threading.Event()
        self.failed = []

        def run():
            self._tid = kernel32.GetCurrentThreadId()
            hold_vk = vk_of(hold["key"])
            if not user32.RegisterHotKey(None, 1, mods_of(toggle["mods"]) | MOD_NOREPEAT, vk_of(toggle["key"])):
                self.failed.append("toggle")
            if not user32.RegisterHotKey(None, 2, mods_of(hold["mods"]) | MOD_NOREPEAT, hold_vk):
                self.failed.append("hold")
            ready.set()
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message != WM_HOTKEY:
                    continue
                if msg.wParam == 1:
                    self.callback("toggle")
                elif msg.wParam == 2:
                    self.callback("hold_start")
                    while user32.GetAsyncKeyState(hold_vk) & 0x8000:
                        time.sleep(0.02)
                    self.callback("hold_end")
            user32.UnregisterHotKey(None, 1)
            user32.UnregisterHotKey(None, 2)

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
        ready.wait(2)
        return list(self.failed)

    def stop(self):
        if self._thread is not None and self._thread.is_alive():
            user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            self._thread.join(1)
        self._thread = None
