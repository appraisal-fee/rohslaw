"""새 버전 알림: GitHub에 올라간 최신 PC 버전 번호를 확인한다 (인터넷이 막혀 있으면 조용히 넘어간다)."""
import json
import re
import urllib.request

API = "https://api.github.com/repos/appraisal-fee/rohslaw/releases?per_page=50"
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
    req = urllib.request.Request(API, headers={"User-Agent": "MalloKeyboardPC", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        items = json.loads(r.read().decode("utf-8"))
    best = 0
    for it in items:
        if it.get("draft") or it.get("prerelease"):
            continue
        m = TAG.match(it.get("tag_name") or "")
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


def apply_update(zip_path, version=None):
    """프로그램을 끈 뒤 받은 파일로 프로그램 폴더를 덮어쓰고 다시 켜는 PowerShell을 띄운다 (설정·사전은 그대로)."""
    import os
    import subprocess
    import sys
    import tempfile
    app_dir = os.path.dirname(sys.executable)
    exe = sys.executable
    work = tempfile.mkdtemp(prefix="malo_update_")
    script = os.path.join(work, "update.ps1")
    q = lambda p: "'" + p.replace("'", "''") + "'"
    lines = [
        "$ErrorActionPreference = 'Stop'",
        "Wait-Process -Id %d -Timeout 60 -ErrorAction SilentlyContinue" % os.getpid(),
        "Start-Sleep -Milliseconds 500",
        "try {",
        "  Expand-Archive -LiteralPath %s -DestinationPath %s -Force" % (q(zip_path), q(os.path.join(work, "x"))),
        "  $src = Get-ChildItem -LiteralPath %s -Directory | Select-Object -First 1" % q(os.path.join(work, "x")),
        "  Copy-Item -Path (Join-Path $src.FullName '*') -Destination %s -Recurse -Force" % q(app_dir),
        # 설치 프로그램으로 깐 경우 '설치된 앱' 목록의 버전도 바꾼다
        "  $k = 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\MalloKeyboardPC_is1'",
        "  if ($%s -and (Test-Path $k)) { Set-ItemProperty -Path $k -Name DisplayVersion -Value %s }" % (
            "true" if version else "false", q(version or "")),
        "} catch {",
        "  Add-Type -AssemblyName PresentationFramework",
        "  [System.Windows.MessageBox]::Show('업데이트를 설치하지 못했습니다: ' + $_.Exception.Message, '말로 쓰는 키보드 PC') | Out-Null",
        "}",
        "Start-Process -FilePath %s" % q(exe),
    ]
    with open(script, "w", encoding="utf-8-sig") as f:
        f.write("\r\n".join(lines) + "\r\n")
    subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", script],
                     creationflags=0x08000000)   # CREATE_NO_WINDOW
