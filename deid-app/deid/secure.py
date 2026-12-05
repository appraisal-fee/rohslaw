"""가명 대응표를 비밀번호로 잠가 저장하고 연다."""
from __future__ import annotations

import base64
import json
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

MAGIC = b"DEIDMAP1"
ROUNDS = 300_000


def _key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ROUNDS)
    return kdf.derive(password.encode("utf-8"))


def save_map(path: str, password: str, rows: list[dict], info: dict):
    salt, nonce = os.urandom(16), os.urandom(12)
    body = json.dumps({"info": info, "rows": rows}, ensure_ascii=False).encode("utf-8")
    ct = AESGCM(_key(password, salt)).encrypt(nonce, body, MAGIC)
    with open(path, "wb") as f:
        f.write(MAGIC + salt + nonce + ct)


def load_map(path: str, password: str) -> dict:
    raw = open(path, "rb").read()
    if not raw.startswith(MAGIC):
        raise ValueError("대응표 파일이 아닙니다.")
    salt, nonce, ct = raw[8:24], raw[24:36], raw[36:]
    try:
        body = AESGCM(_key(password, salt)).decrypt(nonce, ct, MAGIC)
    except Exception as e:  # noqa: BLE001
        raise ValueError("비밀번호가 맞지 않습니다.") from e
    return json.loads(body.decode("utf-8"))


def wipe_file(path: str):
    """임시 파일을 덮어쓴 뒤 지운다."""
    try:
        size = os.path.getsize(path)
        with open(path, "r+b") as f:
            f.write(b"\0" * size)
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        pass
    try:
        os.remove(path)
    except OSError:
        pass


def wipe_dir(d: str):
    if not d or not os.path.isdir(d):
        return
    for root, _, files in os.walk(d, topdown=False):
        for fn in files:
            wipe_file(os.path.join(root, fn))
        try:
            os.rmdir(root)
        except OSError:
            pass


_ = base64  # 예비
