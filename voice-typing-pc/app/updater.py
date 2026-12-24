"""새 버전 알림: GitHub에 올라간 최신 PC 버전 번호를 확인한다 (인터넷이 막혀 있으면 조용히 넘어간다)."""
import json
import re
import urllib.request

REFS = "https://api.github.com/repos/appraisal-fee/rohslaw/git/matching-refs/tags/voice-typing-pc-v1.1."
PAGE = "https://appraisal-fee.github.io/rohslaw/voice-typing/"
TAG = re.compile(r"^voice-typing-pc-v1\.1\.(\d+)$")


def current_build():
    """빌드할 때 넣어 둔 번호 (소스로 실행하면 0)."""
    try:
        from _build import BUILD
        return int(BUILD)
    except Exception:  # noqa: BLE001
        return 0


def latest_build(timeout=8):
    """가장 높은 voice-typing-pc-v1.1.N 번호. 태그 목록으로 찾아 배포가 많이 쌓여도 빠지지 않는다."""
    req = urllib.request.Request(REFS, headers={"User-Agent": "MalloKeyboardPC", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        items = json.loads(r.read().decode("utf-8"))
    best = 0
    for it in items:
        m = TAG.match((it.get("ref") or "").replace("refs/tags/", "", 1))
        if m:
            best = max(best, int(m.group(1)))
    return best


UPDATE_URL = "https://github.com/appraisal-fee/rohslaw/releases/download/voice-typing-pc-v1.1.%d/voice-typing-pc-update.zip"


def download_update(build, path, progress=None, timeout=30):
    """작은 업데이트 파일(프로그램만, 음성 모델 빼고)을 받는다. 없으면 urllib.error.HTTPError."""
    req = urllib.request.Request(UPDATE_URL % build, headers={"User-Agent": "MalloKeyboardPC"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(path, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    return path


def _long(p):
    """윈도우 260자 경로 제한을 넘는 파일도 다루도록 긴 경로 표시를 붙인다."""
    import os
    p = os.path.abspath(p)
    return p if p.startswith("\\\\?\\") else "\\\\?\\" + p


def prepare_update(zip_path):
    """받은 업데이트를 프로그램이 켜져 있는 동안 미리 풀어 둔다 (긴 경로도 풀린다). 풀린 프로그램 폴더 경로를 돌려준다."""
    import os
    import tempfile
    import zipfile
    work = tempfile.mkdtemp(prefix="malo_up_")
    dest = os.path.join(work, "x")
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            name = info.filename.replace("/", os.sep)
            target = os.path.join(dest, name)
            if info.is_dir():
                os.makedirs(_long(target), exist_ok=True)
                continue
            os.makedirs(_long(os.path.dirname(target)), exist_ok=True)
            with z.open(info) as src, open(_long(target), "wb") as out:
                while True:
                    chunk = src.read(1 << 20)
                    if not chunk:
                        break
                    out.write(chunk)
    folders = [d for d in os.listdir(dest) if os.path.isdir(os.path.join(dest, d))]
    if not folders:
        raise OSError("업데이트 파일 안에 프로그램 폴더가 없습니다")
    return os.path.join(dest, folders[0])


def apply_update(zip_path, version=None):
    """받은 업데이트를 풀어 두고, 프로그램이 꺼지면 프로그램 폴더를 덮어쓴 뒤 다시 켜는 PowerShell을 띄운다.
    설정·사전·문구(%APPDATA%)는 건드리지 않는다. 덮어쓰기는 긴 경로도 다루는 robocopy로 한다.
    실패해도 프로그램은 다시 켜고, 무엇이 잘못됐는지 기록 파일에 남겨 켜질 때 알린다."""
    import os
    import subprocess
    import sys
    import tempfile
    src = prepare_update(zip_path)
    app_dir = os.path.dirname(sys.executable)
    exe = sys.executable
    work = tempfile.mkdtemp(prefix="malo_update_")
    script = os.path.join(work, "update.ps1")
    log = os.path.join(tempfile.gettempdir(), "malo_update_result.txt")
    q = lambda p: "'" + p.replace("'", "''") + "'"
    lines = [
        "Start-Transcript -LiteralPath %s -Force | Out-Null" % q(os.path.join(tempfile.gettempdir(), "malo_update_log.txt")),
        "$ErrorActionPreference = 'Continue'",
        "Wait-Process -Id %d -Timeout 60 -ErrorAction SilentlyContinue" % os.getpid(),
        "Start-Sleep -Milliseconds 800",
        "$msg = ''",
        "for ($i = 0; $i -lt 3; $i++) {",
        "  robocopy %s %s /E /IS /IT /R:3 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null" % (q(src), q(app_dir)),
        "  $code = $LASTEXITCODE",
        "  if ($code -lt 8) { $msg = 'ok'; break }",
        "  $msg = '파일을 바꾸지 못했습니다 (robocopy ' + $code + ')'",
        "  Start-Sleep 3",
        "}",
        "if ($msg -eq 'ok') {",
        # 설치 프로그램으로 깐 경우 '설치된 앱' 목록의 버전도 바꾼다
        "  $k = 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\MalloKeyboardPC_is1'",
        "  if ($%s -and (Test-Path $k)) { Set-ItemProperty -Path $k -Name DisplayVersion -Value %s }" % (
            "true" if version else "false", q(version or "")),
        "}",
        "Set-Content -LiteralPath %s -Value ($msg + '|' + %s) -Encoding UTF8" % (q(log), q(version or "")),
        "Start-Process -FilePath %s" % q(exe),
        "Start-Sleep 5",
        "Remove-Item -LiteralPath %s -Recurse -Force -ErrorAction SilentlyContinue" % q(os.path.dirname(os.path.dirname(src))),
    ]
    with open(script, "w", encoding="utf-8-sig") as f:
        f.write("\r\n".join(lines) + "\r\n")
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    subprocess.Popen([ps if os.path.exists(ps) else "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                      "-WindowStyle", "Hidden", "-File", script],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                     creationflags=0x08000000 | 0x00000200)   # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP


def take_result():
    """지난번 업데이트 결과 ('ok' 또는 실패 까닭, 버전). 없으면 None. 한 번 읽으면 지운다."""
    import os
    import tempfile
    path = os.path.join(tempfile.gettempdir(), "malo_update_result.txt")
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read().strip()
        os.remove(path)
    except OSError:
        return None
    msg, _sep, ver = text.partition("|")
    return msg, ver
