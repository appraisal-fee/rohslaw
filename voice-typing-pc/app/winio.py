"""윈도우 전용 기능: 커서 자리에 글자 넣기, 전역 단축키, 포커스를 뺏지 않는 창."""
import ctypes
import os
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
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.IsWindow.argtypes = [wintypes.HWND]
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
VK_BACK = 0x08

KEY_NAMES = (["Space"] + [chr(c) for c in range(ord("A"), ord("Z") + 1)]
             + ["F%d" % i for i in range(1, 25)] + ["Pause", "ScrollLock", "Insert"])   # F13~F24: USB 발판·매크로 키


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


def single_instance(name="MalloKeyboardPC.SingleInstance", wait=0.0):
    """이미 실행 중이면 False. wait초 동안은 앞 프로그램이 끝나기를 기다린다 (관리자 권한으로 다시 켤 때)."""
    end = time.time() + wait
    while True:
        handle = kernel32.CreateMutexW(None, False, name)
        if ctypes.get_last_error() != 183:      # ERROR_ALREADY_EXISTS
            single_instance.handle = handle      # 프로그램이 끝날 때까지 잡고 있는다.
            return True
        kernel32.CloseHandle(handle)
        if time.time() >= end:
            return False
        time.sleep(0.25)


# ───────── 관리자 권한 · 받는 칸 알아보기 (메신저에 글이 안 들어갈 때) ─────────

_advapi = ctypes.WinDLL("advapi32", use_last_error=True)
_advapi.OpenProcessToken.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
_advapi.OpenProcessToken.restype = ctypes.c_int
_advapi.GetTokenInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32,
                                        ctypes.POINTER(ctypes.c_uint32)]
_advapi.GetTokenInformation.restype = ctypes.c_int
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)     # 핸들을 64비트로 정확히 주고받는 따로 쓰는 묶음
_k32.GetCurrentProcess.restype = ctypes.c_void_p
_k32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
_k32.OpenProcess.restype = ctypes.c_void_p
_k32.CloseHandle.argtypes = [ctypes.c_void_p]


def _token_elevated(hproc):
    tok = ctypes.c_void_p()
    if not _advapi.OpenProcessToken(hproc, 0x0008, ctypes.byref(tok)):   # TOKEN_QUERY
        return None
    try:
        val = ctypes.c_uint32(0)
        ret = ctypes.c_uint32(0)
        if not _advapi.GetTokenInformation(tok, 20, ctypes.byref(val), 4, ctypes.byref(ret)):  # TokenElevation
            return None
        return bool(val.value)
    finally:
        _k32.CloseHandle(tok)


def self_elevated():
    """이 프로그램이 관리자 권한으로 돌고 있으면 True."""
    try:
        return bool(_token_elevated(_k32.GetCurrentProcess()))
    except Exception:  # noqa: BLE001
        return False


def window_elevated(hwnd):
    """그 창의 프로그램이 관리자 권한이면 True (권한이 높아 들여다볼 수도 없으면 True로 본다)."""
    if not hwnd:
        return False
    pid = ctypes.c_uint32(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return False
    h = _k32.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5                  # 접근 거부: 권한이 더 높은 프로그램
    try:
        return bool(_token_elevated(h))                      # 모르면 막지 않는다
    finally:
        _k32.CloseHandle(h)


def blocked_by_admin(hwnd):
    """그 창이 관리자 권한이라 이 프로그램(일반 권한)이 보내는 자판 입력을 윈도우가 막는 경우."""
    return window_elevated(hwnd) and not self_elevated()


class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("flags", ctypes.c_uint32), ("hwndActive", ctypes.c_void_p),
                ("hwndFocus", ctypes.c_void_p), ("hwndCapture", ctypes.c_void_p), ("hwndMenuOwner", ctypes.c_void_p),
                ("hwndMoveSize", ctypes.c_void_p), ("hwndCaret", ctypes.c_void_p),
                ("rcCaret", ctypes.c_long * 4)]


def focus_control(hwnd=None):
    """지금 글자를 받는 칸(포커스가 있는 자식 창)."""
    hwnd = hwnd or user32.GetForegroundWindow()
    if not hwnd:
        return None
    tid = user32.GetWindowThreadProcessId(hwnd, None)
    info = _GUITHREADINFO()
    info.cbSize = ctypes.sizeof(info)
    if not user32.GetGUIThreadInfo(tid, ctypes.byref(info)):
        return None
    return info.hwndFocus or None


def class_name(hwnd):
    buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(ctypes.c_void_p(hwnd), buf, 128) if hwnd else 0
    return buf.value


def text_length(ctrl):
    """보통 글 칸(Edit·RichEdit)의 글자 수. 알 수 없는 칸이면 None."""
    if not ctrl:
        return None
    cls = class_name(ctrl).lower()
    if not ("edit" in cls or "richedit" in cls):
        return None
    res = ctypes.c_size_t(0)
    ok = user32.SendMessageTimeoutW(ctypes.c_void_p(ctrl), 0x000E, 0, 0, 0x0002, 300, ctypes.byref(res))  # WM_GETTEXTLENGTH
    return int(res.value) if ok else None


def paste_message(ctrl):
    """자판 입력 대신 '붙여넣기' 메시지를 칸에 직접 보낸다 (자판 보안 프로그램이 자판 입력을 막을 때)."""
    if not ctrl:
        return False
    res = ctypes.c_size_t(0)
    return bool(user32.SendMessageTimeoutW(ctypes.c_void_p(ctrl), 0x0302, 0, 0, 0x0002, 500, ctypes.byref(res)))  # WM_PASTE


def relaunch_as_admin(args=""):
    """이 프로그램을 관리자 권한으로 다시 켠다 (윈도우가 '예/아니요'를 묻는다). 시작했으면 True."""
    import sys
    exe = sys.executable
    params = args
    if not getattr(sys, "frozen", False):        # 개발 중 (python main.py)
        params = '"%s" %s' % (os.path.abspath(sys.argv[0]), args)
    r = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
    return r > 32


def make_noactivate(tk_window):
    """눌러도 포커스를 가져가지 않는 창으로 만든다 (글자를 넣을 프로그램이 계속 선택된 채로 남는다)."""
    tk_window.update_idletasks()
    hwnd = user32.GetParent(tk_window.winfo_id()) or tk_window.winfo_id()
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOPMOST | WS_EX_TOOLWINDOW)
    return hwnd


def allow_activate(tk_window):
    """확인 창에서 글을 고칠 수 있도록 다시 포커스를 받을 수 있는 창으로 돌린다."""
    tk_window.update_idletasks()
    hwnd = user32.GetParent(tk_window.winfo_id()) or tk_window.winfo_id()
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style & ~WS_EX_NOACTIVATE)
    return hwnd


def foreground():
    """지금 선택된 창: (창 번호, 실행 파일 이름 소문자, 창 제목, 프로세스 번호)."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None, "", "", 0
    buf = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, buf, 512)
    title = buf.value
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    exe = ""
    handle = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if handle:
        size = wintypes.DWORD(1024)
        path = ctypes.create_unicode_buffer(1024)
        if kernel32.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
            exe = path.value.replace("/", "\\").split("\\")[-1].lower()
        kernel32.CloseHandle(handle)
    return hwnd, exe, title, pid.value


def focus_window(hwnd):
    """글자를 넣을 창을 다시 앞으로 가져온다 (확인 창에서 '넣기'를 누른 뒤)."""
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    fg = user32.GetForegroundWindow()
    cur = kernel32.GetCurrentThreadId()
    other = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    if other and other != cur:
        user32.AttachThreadInput(cur, other, True)
    ok = bool(user32.SetForegroundWindow(hwnd))
    if other and other != cur:
        user32.AttachThreadInput(cur, other, False)
    return ok


def is_window(hwnd):
    return bool(hwnd) and bool(user32.IsWindow(ctypes.c_void_p(hwnd)))


def caret_screen(hwnd):
    """창 hwnd의 글자 커서(캐럿) 화면 위치 (x, y, 높이). 알 수 없으면 None."""
    if not hwnd:
        return None
    tid = user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), None)
    info = _GUITHREADINFO()
    info.cbSize = ctypes.sizeof(info)
    if not tid or not user32.GetGUIThreadInfo(tid, ctypes.byref(info)) or not info.hwndCaret:
        return None
    l, t, r, b = info.rcCaret
    if b <= t:
        return None
    pt = wintypes.POINT(l, t)
    user32.ClientToScreen(ctypes.c_void_p(info.hwndCaret), ctypes.byref(pt))
    return pt.x, pt.y, b - t


def window_rect(hwnd):
    r = wintypes.RECT()
    if not hwnd or not user32.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(r)):
        return None
    return r.left, r.top, r.right, r.bottom


def window_info(hwnd):
    """(실행 파일 이름 소문자, 창 제목)."""
    if not hwnd:
        return "", ""
    buf = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(ctypes.c_void_p(hwnd), buf, 512)
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
    exe = ""
    handle = kernel32.OpenProcess(0x1000, False, pid.value)
    if handle:
        size = wintypes.DWORD(1024)
        path = ctypes.create_unicode_buffer(1024)
        if kernel32.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
            exe = path.value.replace("/", "\\").split("\\")[-1].lower()
        kernel32.CloseHandle(handle)
    return exe, buf.value


def windows_of(exe):
    """그 프로그램(실행 파일 이름)의 보이는 최상위 창들, 앞에 있는 것부터."""
    out = []
    proto = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(h, _l):
        if user32.IsWindowVisible(ctypes.c_void_p(h)) and not user32.GetWindow(ctypes.c_void_p(h), 4):   # 주인 창 없는 것
            n = user32.GetWindowTextLengthW(ctypes.c_void_p(h))
            if n > 0 and window_info(h)[0] == exe:
                out.append(h)
        return True
    user32.EnumWindows(proto(cb), 0)
    return out


def has_caption(hwnd):
    style = user32.GetWindowLongW(ctypes.c_void_p(hwnd), -16)
    return bool(style & 0x00C00000) or bool(style & 0x00040000)     # WS_CAPTION 또는 크기 조절 테두리


def caption_buttons(hwnd):
    """제목줄 최소화·최대화·닫기 단추 자리 (화면 좌표 l, t, r, b). 모르면 None."""
    r = wintypes.RECT()
    try:
        dwm = ctypes.WinDLL("dwmapi")
        if dwm.DwmGetWindowAttribute(ctypes.c_void_p(hwnd), 5, ctypes.byref(r), ctypes.sizeof(r)) != 0:
            return None
    except Exception:  # noqa: BLE001
        return None
    if r.right <= r.left or r.bottom <= r.top:
        return None
    wr = window_rect(hwnd)
    if not wr:
        return None
    return wr[0] + r.left, wr[1] + r.top, wr[0] + r.right, wr[1] + r.bottom


def dpi_scale(hwnd):
    try:
        d = user32.GetDpiForWindow(ctypes.c_void_p(hwnd))
        return d / 96.0 if d else 1.0
    except Exception:  # noqa: BLE001
        return 1.0


def get_text(ctrl):
    """보통 윈도우 입력 칸의 글 (읽을 수 없으면 None)."""
    n = text_length(ctrl)
    if n is None:
        return None
    buf = ctypes.create_unicode_buffer(n + 2)
    res = ctypes.c_size_t(0)
    if not user32.SendMessageTimeoutW(ctypes.c_void_p(ctrl), 0x000D, n + 1, buf, 0x0002, 300, ctypes.byref(res)):
        return None
    return buf.value


def is_password_control(ctrl):
    """보통 윈도우 입력 칸이 비밀번호 칸(글자가 ●로 보이는 칸)인가."""
    if not ctrl:
        return False
    cls = class_name(ctrl).lower()
    if "edit" not in cls:
        return False
    style = user32.GetWindowLongW(ctypes.c_void_p(ctrl), -16)
    if style & 0x0020:                       # ES_PASSWORD
        return True
    try:
        return bool(user32.SendMessageW(ctypes.c_void_p(ctrl), 0x00D2, 0, 0))   # EM_GETPASSWORDCHAR
    except Exception:  # noqa: BLE001
        return False


def is_iconic(hwnd):
    return bool(hwnd) and bool(user32.IsIconic(ctypes.c_void_p(hwnd)))


def show_window(hwnd, cmd):
    return bool(user32.ShowWindow(ctypes.c_void_p(hwnd), cmd))


def root_at(x, y):
    """화면 (x, y)에 실제로 보이는 맨 위 창(최상위 창)."""
    h = user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
    return user32.GetAncestor(ctypes.c_void_p(h), 2) if h else None   # GA_ROOT


def replace_in_control(ctrl, text, erase=0):
    """보통 윈도우 입력 칸(Edit·RichEdit)에 창을 바꾸지 않고 글을 넣는다 (커서 자리에).
    erase만큼 커서 앞 글을 먼저 지운다. 넣었으면 True."""
    before = text_length(ctrl)
    if before is None:
        return False
    res = ctypes.c_size_t(0)
    if erase:
        ok = user32.SendMessageTimeoutW(ctypes.c_void_p(ctrl), 0x00B0, 0, 0, 0x0002, 300, ctypes.byref(res))  # EM_GETSEL
        if not ok:
            return False
        end = (res.value >> 16) & 0xFFFF
        start = max(0, end - erase)
        user32.SendMessageTimeoutW(ctypes.c_void_p(ctrl), 0x00B1, start, end, 0x0002, 300, ctypes.byref(res))  # EM_SETSEL
    body = text.replace("\r\n", "\n").replace("\n", "\r\n")
    buf = ctypes.create_unicode_buffer(body)
    ok = user32.SendMessageTimeoutW(ctypes.c_void_p(ctrl), 0x00C2, 1, buf, 0x0002, 800, ctypes.byref(res))  # EM_REPLACESEL
    if not ok:
        return False
    after = text_length(ctrl)
    return after is not None and after != before or (not body and erase)


def set_focus_control(hwnd, ctrl):
    """창 hwnd 안의 칸 ctrl에 포커스를 준다 (같은 창의 다른 칸을 눌렀어도 원래 칸으로)."""
    if not ctrl or ctrl == hwnd or not is_window(ctrl):
        return False
    cur = kernel32.GetCurrentThreadId()
    other = user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), None)
    if not other:
        return False
    if other != cur:
        user32.AttachThreadInput(cur, other, True)
    try:
        user32.SetFocus(ctypes.c_void_p(ctrl))
    finally:
        if other != cur:
            user32.AttachThreadInput(cur, other, False)
    return True


_HELD_KEYS = (0x01, 0x02, 0x04) + tuple(range(0x08, 0xA0)) + tuple(range(0xA0, 0xA6)) + tuple(range(0xBA, 0xE5))


def user_holding():
    """사용자가 지금 마우스 단추나 자판 키를 누르고 있는가 (끌기·타자 중)."""
    for vk in _HELD_KEYS:
        if user32.GetAsyncKeyState(vk) & 0x8000:
            return True
    return False


def send_backspaces(n):
    """글자 n개를 지운다 (방금 넣은 말 지우기)."""
    wait_modifiers_released()
    items = []
    for _ in range(max(0, n)):
        items += [_key(vk=VK_BACK), _key(vk=VK_BACK, flags=KEYEVENTF_KEYUP)]
        if len(items) >= 40:
            _send(items)
            items = []
            time.sleep(0.005)
    _send(items)


EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E}  # PageUp~방향키, Insert, Delete


def press(vk, ctrl=False, shift=False, alt=False, times=1):
    """키 하나를 (조합키와 함께) times번 누른다: 말로 키 누르기."""
    wait_modifiers_released()
    flag = 0x0001 if vk in EXTENDED else 0  # KEYEVENTF_EXTENDEDKEY
    mods = [m for m, on in ((VK_CONTROL, ctrl), (VK_SHIFT, shift), (VK_MENU, alt)) if on]
    for _ in range(max(1, min(times, 50))):
        items = [_key(vk=m) for m in mods]
        items += [_key(vk=vk, flags=flag), _key(vk=vk, flags=flag | KEYEVENTF_KEYUP)]
        items += [_key(vk=m, flags=KEYEVENTF_KEYUP) for m in reversed(mods)]
        _send(items)
        time.sleep(0.015)


def send_ctrl(vk):
    """Ctrl+키 (Ctrl+Backspace 낱말 지우기, Ctrl+C 복사 등)."""
    wait_modifiers_released()
    _send([_key(vk=VK_CONTROL), _key(vk=vk), _key(vk=vk, flags=KEYEVENTF_KEYUP),
           _key(vk=VK_CONTROL, flags=KEYEVENTF_KEYUP)])


# ── 클립보드 (윈도우 클립보드 기록·클라우드 동기화에 남기지 않기) ──
kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = ctypes.c_void_p
kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
user32.OpenClipboard.argtypes = [wintypes.HWND]
user32.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]
user32.SetClipboardData.restype = ctypes.c_void_p
user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
user32.RegisterClipboardFormatW.restype = wintypes.UINT
_PRIVATE_FORMATS = ("ExcludeClipboardContentFromMonitorProcessing", "CanIncludeInClipboardHistory",
                    "CanUploadToCloudClipboard")


def _global(data):
    h = kernel32.GlobalAlloc(0x0002, len(data))   # GMEM_MOVEABLE
    p = kernel32.GlobalLock(h)
    ctypes.memmove(p, data, len(data))
    kernel32.GlobalUnlock(h)
    return h


def set_clipboard(text, private=True):
    """클립보드에 글을 넣는다. private이면 윈도우 클립보드 기록(Win+V)과 클라우드 동기화에서 빼 달라고 표시한다."""
    for _ in range(20):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.02)
    else:
        return False
    try:
        user32.EmptyClipboard()
        if text is not None:
            user32.SetClipboardData(13, _global((text + "\0").encode("utf-16-le")))   # CF_UNICODETEXT
            if private:
                for name in _PRIVATE_FORMATS:
                    user32.SetClipboardData(user32.RegisterClipboardFormatW(name), _global(b"\0\0\0\0"))
        return True
    finally:
        user32.CloseClipboard()


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]


class ActivityWatch:
    """사용자가 키보드·마우스를 쓰는지 살핀다 (훅 없이 가볍게: 마지막 입력 시각과 마우스 위치를 비교).

    이 프로그램이 넣은 글자, Ctrl·Alt·Win을 누른 단축키, (끄면) 마우스를 움직이기만 한 것은 세지 않는다.
    """

    def __init__(self):
        self._info = LASTINPUTINFO()
        self._info.cbSize = ctypes.sizeof(LASTINPUTINFO)
        self._tick = None
        self._pos = None
        self._move_start = 0.0    # 마우스를 계속 움직이기 시작한 때
        self._move_last = 0.0

    def reset(self):
        self._tick = None
        self._pos = None
        self._move_start = self._move_last = 0.0

    def poll(self, count_moves=False, move_secs=2.0):
        """마지막으로 살핀 뒤 사용자가 키보드·마우스를 썼으면 True.

        count_moves가 켜져 있으면 마우스를 move_secs초 넘게 계속 움직일 때도 True (짧게 움직인 것은 세지 않는다).
        """
        if not user32.GetLastInputInfo(ctypes.byref(self._info)):
            return False
        tick = self._info.dwTime
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        pos = (pt.x, pt.y)
        old_tick, old_pos = self._tick, self._pos
        self._tick, self._pos = tick, pos
        if old_tick is None or tick == old_tick:
            return False
        if time.monotonic() - last_send < 0.3:
            return False   # 방금 이 프로그램이 보낸 키
        if any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in (VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN)):
            return False   # 단축키를 누르는 중
        buttons = any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in (0x01, 0x02, 0x04))
        moved = old_pos is not None and (abs(pos[0] - old_pos[0]) + abs(pos[1] - old_pos[1])) > 0
        if moved and not buttons:
            # 마우스를 움직이기만 함: 0.5초 넘게 쉬지 않고 이어서 move_secs초를 넘기면 센다.
            now = time.monotonic()
            if now - self._move_last > 0.5:
                self._move_start = now
            self._move_last = now
            return count_moves and now - self._move_start >= move_secs
        return True


# ── 윈도우 시작 시 자동 실행 (현재 사용자) ──
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_NAME = "MalloKeyboardPC"


def get_autostart():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            winreg.QueryValueEx(k, _RUN_NAME)
            return True
    except OSError:
        return False


def set_autostart(on, exe_path):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, _RUN_NAME, 0, winreg.REG_SZ, '"%s"' % exe_path)
        else:
            try:
                winreg.DeleteValue(k, _RUN_NAME)
            except OSError:
                pass


def _key(vk=0, scan=0, flags=0):
    item = INPUT()
    item.type = INPUT_KEYBOARD
    item.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    return item


last_send = 0.0   # 이 프로그램이 마지막으로 키를 보낸 때 (사용자 입력과 구분하려고)


def _send(items):
    global last_send
    if not items:
        return 0
    last_send = time.monotonic()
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

    def register(self, toggle, hold, check=None, lookup=None, reg=None, redo=None, capture=None, recapture=None,
                 pin=None, autolock=None, hanen=None):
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
            if check and check.get("key") and not user32.RegisterHotKey(
                    None, 3, mods_of(check["mods"]) | MOD_NOREPEAT, vk_of(check["key"])):
                self.failed.append("check")
            if lookup and lookup.get("key") and not user32.RegisterHotKey(
                    None, 4, mods_of(lookup["mods"]) | MOD_NOREPEAT, vk_of(lookup["key"])):
                self.failed.append("lookup")
            if reg and reg.get("key") and not user32.RegisterHotKey(
                    None, 5, mods_of(reg["mods"]) | MOD_NOREPEAT, vk_of(reg["key"])):
                self.failed.append("register")
            if redo and redo.get("key") and not user32.RegisterHotKey(
                    None, 6, mods_of(redo["mods"]) | MOD_NOREPEAT, vk_of(redo["key"])):
                self.failed.append("redo")
            if capture and capture.get("key") and not user32.RegisterHotKey(
                    None, 7, mods_of(capture["mods"]) | MOD_NOREPEAT, vk_of(capture["key"])):
                self.failed.append("capture")
            if recapture and recapture.get("key") and not user32.RegisterHotKey(
                    None, 8, mods_of(recapture["mods"]) | MOD_NOREPEAT, vk_of(recapture["key"])):
                self.failed.append("recapture")
            if pin and pin.get("key") and not user32.RegisterHotKey(
                    None, 9, mods_of(pin["mods"]) | MOD_NOREPEAT, vk_of(pin["key"])):
                self.failed.append("pin")
            if autolock and autolock.get("key") and not user32.RegisterHotKey(
                    None, 10, mods_of(autolock["mods"]) | MOD_NOREPEAT, vk_of(autolock["key"])):
                self.failed.append("autolock")
            if hanen and hanen.get("key") and not user32.RegisterHotKey(
                    None, 11, mods_of(hanen["mods"]) | MOD_NOREPEAT, vk_of(hanen["key"])):
                self.failed.append("hanen")
            ready.set()
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message != WM_HOTKEY:
                    continue
                if msg.wParam == 1:
                    self.callback("toggle")
                elif msg.wParam == 3:
                    self.callback("check")
                elif msg.wParam == 4:
                    self.callback("lookup")
                elif msg.wParam == 5:
                    self.callback("register")
                elif msg.wParam == 6:
                    self.callback("redo")
                elif msg.wParam == 7:
                    self.callback("capture")
                elif msg.wParam == 8:
                    self.callback("recapture")
                elif msg.wParam == 9:
                    self.callback("pin")
                elif msg.wParam == 10:
                    self.callback("autolock")
                elif msg.wParam == 11:
                    self.callback("hanen")
                elif msg.wParam == 2:
                    self.callback("hold_start")
                    while user32.GetAsyncKeyState(hold_vk) & 0x8000:
                        time.sleep(0.02)
                    self.callback("hold_end")
            user32.UnregisterHotKey(None, 1)
            user32.UnregisterHotKey(None, 2)
            user32.UnregisterHotKey(None, 3)
            user32.UnregisterHotKey(None, 4)
            user32.UnregisterHotKey(None, 5)
            user32.UnregisterHotKey(None, 6)
            user32.UnregisterHotKey(None, 7)
            user32.UnregisterHotKey(None, 8)
            user32.UnregisterHotKey(None, 9)
            user32.UnregisterHotKey(None, 10)
            user32.UnregisterHotKey(None, 11)

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
        ready.wait(2)
        return list(self.failed)

    def stop(self):
        if self._thread is not None and self._thread.is_alive():
            user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            self._thread.join(1)
        self._thread = None


# ── 마우스 옆 단추 (뒤로/앞으로) ──
VK_XBUTTON1, VK_XBUTTON2 = 0x05, 0x06


class _MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


_HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class SideButton:
    """마우스 옆 단추를 누르고 뗄 때 알린다 ("down"/"up").
    block이면 저수준 마우스 훅으로 그 단추를 가로채 본래 동작(브라우저 뒤로 가기 등)이 일어나지 않게 한다."""

    def __init__(self):
        self.which = ""
        self.block = False
        self._down = False
        self._events = []
        self._thread = None
        self._tid = None
        self._proc = None

    def set(self, which, block):
        self.which = which or ""
        want = bool(self.which and block)
        if want and self._thread is None:
            self._start()
        elif not want and self._thread is not None:
            self._stop()
        self.block = want

    def _start(self):
        ready = threading.Event()

        def proc(code, wparam, lparam):
            if code >= 0 and wparam in (0x020B, 0x020C) and self.which:
                data = ctypes.cast(lparam, ctypes.POINTER(_MSLLHOOKSTRUCT)).contents
                btn = (data.mouseData >> 16) & 0xFFFF
                if btn == (1 if self.which == "x1" else 2):
                    self._events.append("down" if wparam == 0x020B else "up")
                    return 1                          # 가로챈다: 본래 동작을 막는다
            return user32.CallNextHookEx(None, code, wparam, lparam)

        def run():
            self._tid = kernel32.GetCurrentThreadId()
            self._proc = _HOOKPROC(proc)
            user32.SetWindowsHookExW.restype = ctypes.c_void_p
            user32.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, ctypes.c_void_p, wintypes.DWORD]
            user32.CallNextHookEx.restype = ctypes.c_ssize_t
            user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
            hook = user32.SetWindowsHookExW(14, self._proc, None, 0)   # WH_MOUSE_LL
            self.hook_ok = bool(hook)
            self.hook_err = 0 if hook else ctypes.get_last_error()
            ready.set()
            if not hook:
                return
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                pass
            if hook:
                user32.UnhookWindowsHookEx(ctypes.c_void_p(hook))

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
        ready.wait(2)
        if not getattr(self, "hook_ok", False):
            self._thread, self._tid = None, None      # 가로채지 못하면 살펴보기 방식으로 (본래 동작은 막지 못함)

    def _stop(self):
        if self._tid:
            user32.PostThreadMessageW(self._tid, 0x0012, 0, 0)   # WM_QUIT
        if self._thread is not None:
            self._thread.join(1)
        self._thread, self._tid = None, None

    def poll(self):
        """새로 일어난 일 하나: "down" / "up" / None."""
        if not self.which:
            return None
        if self._thread is not None:
            return self._events.pop(0) if self._events else None
        vk = VK_XBUTTON1 if self.which == "x1" else VK_XBUTTON2
        down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
        if down == self._down:
            return None
        self._down = down
        return "down" if down else "up"


def hwnd_of(tk_window):
    tk_window.update_idletasks()
    return user32.GetParent(tk_window.winfo_id()) or tk_window.winfo_id()


def cursor_pos():
    p = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def make_click_through(hwnd):
    """창이 마우스를 받지 않고 그 아래로 지나가게 한다 (커서 옆 상태 점)."""
    GWL_EXSTYLE = -20
    WS_EX_LAYERED, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x80000, 0x20, 0x80, 0x08000000
    try:
        get = user32.GetWindowLongW
        set_ = user32.SetWindowLongW
        style = get(hwnd, GWL_EXSTYLE)
        set_(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
    except Exception:  # noqa: BLE001
        pass


# ── 시작·멈춤 소리 ──
_SOUNDS = {}


def _tone(freqs, ms=70, vol=0.25):
    import io
    import math
    import struct
    import wave
    rate = 22050
    frames = bytearray()
    for f in freqs:
        n = int(rate * ms / 1000)
        for i in range(n):
            env = min(1.0, i / (rate * 0.005), (n - i) / (rate * 0.012))
            frames += struct.pack("<h", int(32767 * vol * env * math.sin(2 * math.pi * f * i / rate)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))
    return buf.getvalue()


def beep(kind):
    """kind: on(올라가는 두 음) · off(내려가는 두 음) · pause(낮은 한 음)."""
    try:
        import winsound
    except ImportError:
        return
    # 메모리 소리는 비동기로 못 틀기 때문에 임시 폴더에 wav로 한 번 써 두고 파일 이름으로 튼다.
    if kind not in _SOUNDS:
        import os
        import tempfile
        path = os.path.join(tempfile.gettempdir(), "malo_beep_%s.wav" % kind)
        with open(path, "wb") as f:
            f.write(_tone({"on": (660, 990), "off": (990, 660), "pause": (520,)}.get(kind, (800,))))
        _SOUNDS[kind] = path
    try:
        winsound.PlaySound(_SOUNDS[kind], winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:  # noqa: BLE001
        pass


# ── 비밀 글 보관 (윈도우 DPAPI: 이 PC의 이 사용자만 풀 수 있게 잠근다) ──
class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data, protect):
    try:
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
    except AttributeError:
        return None
    buf = ctypes.create_string_buffer(data, len(data))
    src = _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    dst = _BLOB()
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    if not fn(ctypes.byref(src), None, None, None, None, 0x1, ctypes.byref(dst)):   # CRYPTPROTECT_UI_FORBIDDEN
        return None
    try:
        return ctypes.string_at(dst.pbData, dst.cbData)
    finally:
        kernel32.LocalFree(dst.pbData)


def protect(text):
    import base64
    if not text:
        return ""
    out = _dpapi(text.encode("utf-8"), True)
    return ("dpapi:" + base64.b64encode(out).decode()) if out else ""


def unprotect(blob):
    import base64
    if not blob or not blob.startswith("dpapi:"):
        return ""
    out = _dpapi(base64.b64decode(blob[6:]), False)
    return out.decode("utf-8") if out else ""


def is_fullscreen(hwnd):
    """창이 모니터 전체를 덮는 전체 화면인지 (동영상·발표 등). 바탕 화면·작업 표시줄은 빼고."""
    if not hwnd:
        return False
    try:
        if class_name(hwnd) in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            return False
        if has_caption(hwnd):
            return False                   # 제목줄·테두리가 있으면 최대화한 보통 창 (전체 화면 아님)
        r = wintypes.RECT()
        if not user32.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(r)):
            return False

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        user32.MonitorFromWindow.restype = wintypes.HANDLE
        user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        mon = user32.MonitorFromWindow(hwnd, 2)
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(mi)
        if not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
            return False
        m = mi.rcMonitor
        return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom
    except Exception:  # noqa: BLE001
        return False
