"""AI 교정 (선택 기능): 받아 적은 문장을 Claude에 보내 잘못 들린 낱말만 바로잡는다.

켜야만 동작한다. 보내는 글에서 주민등록번호·전화번호·긴 번호(등록번호 등)는 가렸다가 돌아온 뒤 되살린다.
인터넷이 안 되거나 4초 안에 답이 없으면 받아 적은 그대로 쓴다.
"""
import json
import re
import urllib.error
import urllib.request

API = "https://api.anthropic.com/v1/messages"
MODEL = "claude-haiku-5-5"

SYSTEM = (
    "너는 병원 의무기록 음성 받아쓰기의 교정기다. 의사·치과의사·간호사가 말로 적은 문장이 들어온다.\n"
    "할 일: 음성 인식이 잘못 들은 낱말(발음이 비슷한 엉뚱한 말, 틀린 의학용어·약 이름, 잘못 띄어 쓴 말)만 바로잡는다.\n"
    "지킬 것:\n"
    "- 말한 사람이 하지 않은 내용을 더하거나 빼지 않는다. 요약·말투 바꾸기·문장 다듬기를 하지 않는다.\n"
    "- 숫자·용량·좌우·부정(없음/있음)은 문맥상 명백히 잘못 들린 경우가 아니면 그대로 둔다.\n"
    "- [가림1] 같은 자리표시는 그대로 둔다.\n"
    "- 고칠 것이 없으면 받은 문장을 그대로 돌려준다.\n"
    "- 설명 없이 고친 문장 한 줄만 출력한다."
)

_MASKS = (
    re.compile(r"\d{6}\s*-\s*[1-8]\d{6}"),                 # 주민등록번호
    re.compile(r"0\d{1,2}\s*-?\s*\d{3,4}\s*-?\s*\d{4}"),   # 전화번호
    re.compile(r"\d{8,}"),                                 # 등록번호 등 긴 번호
)


def mask(text):
    found = []

    def sub(m):
        found.append(m.group(0))
        return "[가림%d]" % len(found)
    for p in _MASKS:
        text = p.sub(sub, text)
    return text, found


def unmask(text, found):
    for i, v in enumerate(found, start=1):
        text = text.replace("[가림%d]" % i, v)
    return text


def fix(text, key, context=(), terms=(), model=MODEL, timeout=4.0):
    """고친 문장을 돌려준다. 문제가 있으면 원래 문장."""
    if not key or not text.strip():
        return text
    masked, found = mask(text)
    parts = []
    if terms:
        parts.append("이 사용자가 자주 쓰는 용어: " + ", ".join(list(terms)[:300]))
    if context:
        parts.append("바로 앞에 적은 문장: " + " / ".join(mask(c)[0] for c in context))
    parts.append("교정할 문장: " + masked)
    body = {"model": model, "max_tokens": max(64, len(masked) * 3), "temperature": 0,
            "system": SYSTEM, "messages": [{"role": "user", "content": "\n".join(parts)}]}
    req = urllib.request.Request(API, data=json.dumps(body).encode("utf-8"), method="POST", headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        out = "".join(c.get("text", "") for c in data.get("content", []) if c.get("type") == "text").strip()
    except Exception:  # noqa: BLE001
        return text
    out = out.strip().strip('"“”').splitlines()[0].strip() if out else ""
    if out.startswith("교정할 문장:"):
        out = out.split(":", 1)[1].strip()
    # 엉뚱한 답(너무 길거나 짧음, 가림 자리가 사라짐)은 버린다.
    if not out or len(out) > len(masked) * 1.6 + 10 or len(out) < len(masked) * 0.5:
        return text
    if any(("[가림%d]" % i) not in out for i in range(1, len(found) + 1)):
        return text
    return unmask(out, found)


def check(key, model=MODEL):
    """연결 시험: (성공 여부, 안내 글)."""
    body = {"model": model, "max_tokens": 16, "messages": [{"role": "user", "content": "안녕"}]}
    req = urllib.request.Request(API, data=json.dumps(body).encode("utf-8"), method="POST", headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            r.read()
        return True, "연결됐습니다."
    except urllib.error.HTTPError as e:
        return False, {401: "API 키가 맞지 않습니다.", 403: "이 키로는 쓸 수 없습니다.",
                       429: "사용량 한도에 걸렸습니다."}.get(e.code, "서버 오류 (%d)" % e.code)
    except Exception:  # noqa: BLE001
        return False, "인터넷에 연결할 수 없습니다 (병원망에서 막혔을 수 있음)."
