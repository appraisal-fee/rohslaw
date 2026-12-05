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
