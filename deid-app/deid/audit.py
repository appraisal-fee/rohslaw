"""내부 작업 기록(감사 증적). 결과 파일에는 흔적을 남기지 않고 따로 저장한다.

- 개인정보 원문(찾은 이름·번호)은 적지 않는다: 항목·건수·처리 방식·해제 사유만 적는다.
- 원본·결과 파일의 SHA-256 해시를 남겨 나중에 같은 파일인지 확인할 수 있게 한다.
- 기록 자체의 해시를 .sha256 파일로 함께 남겨 고쳐졌는지 알 수 있게 한다.
"""
from __future__ import annotations

import getpass
import hashlib
import json
import os
import platform


def file_hash(path: str) -> str:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except OSError:
        return ""
    return h.hexdigest()


def build(job: dict) -> dict:
    """job: time, app_ver, preset, methods, name_style, options, files[{src, src_path, out, kind, changed, check, warns}],
    findings(목록), guide(rows), mask_label"""
    findings = job.get("findings", [])
    cats = {}
    for f in findings:
        c = cats.setdefault(f.category, {"찾음": 0, "가림": 0, "바꾼 곳": 0, "제외": 0, "해제": 0,
                                         "의심": 0, "의심 확인함": 0, "인공지능": 0})
        c["찾음"] += 1
        if f.masked:
            c["가림"] += 1
            c["바꾼 곳"] += f.total
        if f.excluded:
            c["제외"] += 1
        if not f.enabled and not f.excluded:
            c["해제"] += 1
        if f.level == "의심":
            c["의심"] += 1
        if f.level == "확인함":
            c["의심 확인함"] += 1
        if f.source == "인공지능":
            c["인공지능"] += 1
    off = {}
    for f in findings:
        if not f.enabled and not f.excluded:
            k = f"{f.category} · {f.off_note or '사유 없음'}"
            off[k] = off.get(k, 0) + 1
        if f.excluded:
            k = f"{f.category} · 제외({f.excl}) · {f.excl_note or '메모 없음'}"
            off[k] = off.get(k, 0) + 1
    files = []
    for r in job.get("files", []):
        files.append({
            "원본": os.path.basename(r.get("src_path", "")),
            "원본 SHA-256": file_hash(r.get("src_path", "")),
            "결과": os.path.basename(r.get("out", "")),
            "결과 SHA-256": file_hash(r.get("out", "")),
            "형식": r.get("kind", ""),
            "바꾼 곳": r.get("changed", 0),
            "재검사": r.get("check", ""),
            "경고 수": len(r.get("warns", [])),
        })
    t = job["time"]
    return {
        "기록 종류": "의무기록 비식별 작업 기록",
        "처리 일시": t.strftime("%Y-%m-%d %H:%M:%S"),
        "프로그램": f"의무기록 비식별 도우미 {job.get('app_ver', '')}",
        "규칙 판": job.get("rule_ver", ""),
        "처리 PC 사용자": _user(),
        "PC": platform.node(),
        "용도": job.get("preset", ""),
        "가림 표시": job.get("mask_label", ""),
        "이름 대신 넣는 모양": job.get("name_style", ""),
        "항목별 처리 방식": job.get("methods", {}),
        "선택 기능": job.get("options", {}),
        "항목별 건수": cats,
        "해제·제외 사유별 건수": off,
        "가이드라인 점검": [{"항목": r[0], "결과": r[2]} for r in job.get("guide", [])],
        "파일": files,
        "검수자 확인": job.get("reviewer", ""),
        "알림": "이 기록에는 개인정보 원문을 적지 않았습니다.",
    }


def _user() -> str:
    try:
        return getpass.getuser()
    except Exception:  # noqa: BLE001
        return ""


def save(folder: str, data: dict, stamp: str) -> str:
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"작업기록_{stamp}.json")
    k = 2
    while os.path.exists(path):
        path = os.path.join(folder, f"작업기록_{stamp}_{k}.json")
        k += 1
    raw = json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")
    with open(path, "wb") as f:
        f.write(raw)
    with open(path + ".sha256", "w", encoding="utf-8") as f:
        f.write(f"{hashlib.sha256(raw).hexdigest()}  {os.path.basename(path)}\n")
    return path


def verify(path: str) -> bool:
    """기록 파일이 고쳐지지 않았는지"""
    try:
        with open(path, "rb") as f:
            raw = f.read()
        with open(path + ".sha256", encoding="utf-8") as f:
            want = f.read().split()[0]
    except (OSError, IndexError):
        return False
    return hashlib.sha256(raw).hexdigest() == want
