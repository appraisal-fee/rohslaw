"""UI 자동화(UIA)로 웹 방식 프로그램(네이버웍스·웹 그룹웨어·Chrome·Edge·Electron 앱)의 입력 칸에
창을 바꾸지 않고 글을 넣어 본다. 안전하게 될 때만 쓰고, 안 되면 False를 돌려준다 (그러면 원래 방식으로)."""
import threading
import time

_lock = threading.Lock()
_uia = None
_mod = None
_failed = False
_error = ""

UIA_ValuePatternId = 10002
UIA_EditControlTypeId = 50004
UIA_DocumentControlTypeId = 50030
MAX_LEN = 4000          # 칸에 이미 글이 이렇게 많으면 손대지 않는다


def _get():
    global _uia, _mod, _failed, _error
    if _uia is not None or _failed:
        return _uia
    try:
        import comtypes
        import comtypes.client
        comtypes.CoInitialize()
        try:
            from comtypes.gen import UIAutomationClient as mod      # 빌드할 때 미리 만들어 둔 것
        except ImportError:
            mod = comtypes.client.GetModule("UIAutomationCore.dll")
        _mod = mod
        _uia = comtypes.client.CreateObject(mod.CUIAutomation, interface=mod.IUIAutomation)
    except Exception as e:  # noqa: BLE001
        _failed = True
        _error = repr(e)
        _uia = None
    return _uia


def diag():
    """시험용: 지금 포커스 요소가 어떻게 보이는지."""
    uia = _get()
    if uia is None:
        return "UIA 못 씀: %s" % _error
    try:
        el = uia.GetFocusedElement()
        return "포커스 요소: 종류 %s, 이름 %r, 클래스 %r, %s" % (el.CurrentControlType, el.CurrentName, el.CurrentClassName,
                                                       describe(el))
    except Exception as e:  # noqa: BLE001
        return "포커스 요소 읽기 실패: %r" % e


def focused():
    """지금 키보드 포커스가 있는 입력 칸 (UIA 요소). 쓸 수 없으면 None."""
    with _lock:
        uia = _get()
        if uia is None:
            return None
        try:
            el = uia.GetFocusedElement()
            if el is None or el.CurrentControlType not in (UIA_EditControlTypeId, UIA_DocumentControlTypeId):
                return None
            return el
        except Exception:  # noqa: BLE001
            return None


def focused_is_password():
    """지금 포커스가 비밀번호 칸인가 (웹 페이지·새 방식 프로그램)."""
    with _lock:
        uia = _get()
        if uia is None:
            return False
        try:
            el = uia.GetFocusedElement()
            return bool(el is not None and el.CurrentIsPassword)
        except Exception:  # noqa: BLE001
            return False


def _value_pattern(el):
    pat = el.GetCurrentPattern(UIA_ValuePatternId)
    if not pat:
        return None
    return pat.QueryInterface(_mod.IUIAutomationValuePattern)


def describe(el):
    try:
        vp = _value_pattern(el)
        return "종류 %s, 값 패턴 %s, 읽기 전용 %s" % (el.CurrentControlType, vp is not None,
                                               vp.CurrentIsReadOnly if vp is not None else "-")
    except Exception as e:  # noqa: BLE001
        return "알 수 없음 (%r)" % e


def value(el):
    with _lock:
        try:
            vp = _value_pattern(el)
            return None if vp is None else vp.CurrentValue
        except Exception:  # noqa: BLE001
            return None


def append(el, text):
    """칸 끝에 글을 이어 붙인다 (창을 바꾸지 않음). 붙인 뒤 값이 '전 값 + 글'과 같을 때만 True."""
    with _lock:
        if _get() is None or el is None:
            return False
        try:
            vp = _value_pattern(el)
            if vp is None or vp.CurrentIsReadOnly:
                return False
            before = vp.CurrentValue or ""
            if len(before) > MAX_LEN:
                return False
            want = before + text
            norm = lambda s: s.replace("\r\n", "\n").replace("\u00a0", " ").rstrip("\n")
            vp.SetValue(want)
            # 웹 프로그램은 바뀐 값을 조금 늦게 알려 준다: 바뀔 때까지 잠깐 기다린다
            after = vp.CurrentValue or ""
            end = time.monotonic() + 0.8
            while norm(after) == norm(before) and time.monotonic() < end:
                time.sleep(0.04)
                after = vp.CurrentValue or ""
            if norm(after) == norm(want):
                return True
            if norm(after) == norm(before):
                # 끝내 그대로: 들어가지 않은 것으로 본다 (그러면 원래 방식으로 넣는다)
                return False
            try:
                vp.SetValue(before)              # 이상하게 들어갔으면 되돌린다
            except Exception:  # noqa: BLE001
                pass
            return False
        except Exception:  # noqa: BLE001
            return False
