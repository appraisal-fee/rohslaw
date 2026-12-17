"""지우기(언인스톨): 윈도우 '설치된 앱' 목록에 올리고, 프로그램·설정을 깨끗이 지운다.

zip을 풀어 쓰는 프로그램이라 설치 프로그램이 없다. 그래서 처음 실행할 때 사용자 레지스트리(HKCU)에
'설치된 앱' 항목을 직접 만들어 두고, 그 항목의 제거 단추가 이 프로그램을 --uninstall 로 부르게 한다.
"""
import os
import shutil
import subprocess
import sys
import tempfile

APP_NAME = "말로 쓰는 키보드 PC"
_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\MalloKeyboardPC"
# 프로그램 폴더 안에서 지울 것: 우리가 만든 것만 지우고, 사용자가 넣어 둔 다른 파일은 건드리지 않는다.
OURS = ("_internal", "models", "사용법.txt", "지우기.bat")


def app_dir():
    return os.path.dirname(sys.executable)


def _folder_size_kb(path):
    total = 0
    for base, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(base, f))
            except OSError:
                pass
    return total // 1024


def installed_by_setup():
    """설치 프로그램으로 깔았으면 그 제거 프로그램 경로 (unins000.exe), 아니면 None."""
    p = os.path.join(app_dir(), "unins000.exe")
    return p if os.path.exists(p) else None


def register(version):
    """윈도우 설정 › 앱 › 설치된 앱 목록에 올린다 (관리자 권한 없이 이 사용자에게만)."""
    if not getattr(sys, "frozen", False):
        return
    import winreg
    if installed_by_setup():
        # 설치 프로그램이 이미 목록에 올렸다: zip 시절 항목이 남아 있으면 지운다.
        _unregister()
        return
    exe = sys.executable
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _KEY) as k:
        old = None
        try:
            old = winreg.QueryValueEx(k, "InstallLocation")[0]
        except OSError:
            pass
        values = {"DisplayName": APP_NAME, "DisplayVersion": version, "Publisher": "노상엽",
                  "DisplayIcon": exe, "InstallLocation": app_dir(),
                  "UninstallString": '"%s" --uninstall' % exe, "QuietUninstallString": '"%s" --uninstall --quiet' % exe}
        for name, value in values.items():
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
        if old != app_dir():   # 크기는 폴더가 바뀔 때만 다시 잰다 (시작이 느려지지 않게)
            winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, _folder_size_kb(app_dir()))


def _unregister():
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _KEY)
    except OSError:
        pass


def run(remove_data, quiet=False):
    """자동 시작·앱 목록·임시 파일을 지우고, (고르면) 설정 폴더도 지운 뒤,
    프로그램이 끝나면 프로그램 폴더를 지우는 PowerShell을 띄운다."""
    import winio
    try:
        winio.set_autostart(False, sys.executable)
    except OSError:
        pass
    _unregister()
    tmp = tempfile.gettempdir()
    for name in os.listdir(tmp):
        if name.startswith(("malo_beep_", "malo_update_", "malo_dl_")):
            p = os.path.join(tmp, name)
            shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else _try_remove(p)
    if remove_data:
        import store
        shutil.rmtree(store.data_dir(), ignore_errors=True)
    if not getattr(sys, "frozen", False):
        return
    folder, exe = app_dir(), sys.executable
    q = lambda p: "'" + p.replace("'", "''") + "'"
    items = [os.path.join(folder, n) for n in OURS] + [exe]
    lines = [
        "$ErrorActionPreference = 'SilentlyContinue'",
        "Wait-Process -Id %d -Timeout 60" % os.getpid(),
        # 따로 켜져 있던 같은 프로그램도 끈다.
        "Get-Process | Where-Object { $_.Path -eq %s } | Stop-Process -Force" % q(exe),
        "Start-Sleep -Milliseconds 800",
    ]
    for p in items:
        lines.append("Remove-Item -LiteralPath %s -Recurse -Force" % q(p))
    lines.append("if (-not (Get-ChildItem -LiteralPath %s -Force)) { Remove-Item -LiteralPath %s -Force }" % (q(folder), q(folder)))
    if not quiet:      # 설치 프로그램이 부를 때는 알림 창을 띄우지 않는다
        lines += [
            "Add-Type -AssemblyName PresentationFramework",
            "[System.Windows.MessageBox]::Show('%s을(를) 지웠습니다.', '%s') | Out-Null" % (APP_NAME, APP_NAME),
        ]
    lines.append("Remove-Item -LiteralPath $PSCommandPath -Force")
    script = os.path.join(tempfile.mkdtemp(prefix="malo_uninstall_"), "uninstall.ps1")
    with open(script, "w", encoding="utf-8-sig") as f:
        f.write("\r\n".join(lines) + "\r\n")
    subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", script],
                     cwd=tempfile.gettempdir(), creationflags=0x08000000)


def _try_remove(p):
    try:
        os.remove(p)
    except OSError:
        pass


def ask(parent=None):
    """지울지 묻는 창. 지우기로 하면 (True, 설정도 지울지), 아니면 (False, False)."""
    import tkinter as tk
    from tkinter import ttk
    import store
    own = parent is None
    if own:
        root = tk.Tk()
        root.withdraw()
        parent = root
    win = tk.Toplevel(parent)
    win.title(APP_NAME + " 지우기")
    win.resizable(False, False)
    win.attributes("-topmost", True)
    body = ttk.Frame(win, padding=18)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text=APP_NAME + "을(를) 이 PC에서 지울까요?", font=("맑은 고딕", 11, "bold")).grid(
        row=0, column=0, sticky="w")
    ttk.Label(body, justify="left", text=(
        "· 프로그램 폴더(프로그램·음성 모델), 윈도우 시작 때 켜기, '설치된 앱' 목록에서 지웁니다.\n"
        "· 프로그램 폴더에 직접 넣어 둔 다른 파일은 지우지 않습니다.")).grid(row=1, column=0, sticky="w", pady=(10, 8))
    v = tk.BooleanVar(value=True)
    ttk.Checkbutton(body, variable=v, text="설정·문구·서식·교정 사전·의학용어·내 목소리도 함께 지우기").grid(
        row=2, column=0, sticky="w")
    ttk.Label(body, foreground="#5C6573", justify="left", text=(
        "  끄면 다시 설치할 때 그대로 쓸 수 있습니다. 남겨 둘 것이 있으면 먼저 설정 › 옮기기 › 설정 내보내기를 하세요.\n"
        "  저장 위치: " + store.data_dir())).grid(row=3, column=0, sticky="w", pady=(2, 12))
    result = [False]
    buttons = ttk.Frame(body)
    buttons.grid(row=4, column=0, sticky="e")

    def go():
        result[0] = True
        win.destroy()
    ttk.Button(buttons, text="지우기", width=10, command=go).grid(row=0, column=0, padx=4)
    ttk.Button(buttons, text="취소", width=10, command=win.destroy).grid(row=0, column=1, padx=4)
    win.protocol("WM_DELETE_WINDOW", win.destroy)
    win.update_idletasks()
    x = (win.winfo_screenwidth() - win.winfo_width()) // 2
    y = (win.winfo_screenheight() - win.winfo_height()) // 3
    win.geometry("+%d+%d" % (x, y))
    win.grab_set()
    win.focus_force()
    parent.wait_window(win)
    remove = bool(v.get())
    if own:
        parent.destroy()
    return (result[0], remove) if result[0] else (False, False)
