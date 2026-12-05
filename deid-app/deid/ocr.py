"""윈도우에 들어 있는 글자 인식(OCR) 기능을 쓴다. 인터넷 연결이 필요 없다."""
from __future__ import annotations

import asyncio
import sys

from PIL import Image

_engine = None
_error = ""


def available() -> bool:
    return _get_engine() is not None


def error() -> str:
    return _error


def _get_engine():
    global _engine, _error
    if _engine is not None or _error:
        return _engine
    if sys.platform != "win32":
        _error = "윈도우가 아니어서 글자 인식을 쓸 수 없습니다."
        return None
    try:
        from winrt.windows.globalization import Language
        from winrt.windows.media.ocr import OcrEngine

        lang = Language("ko")
        if OcrEngine.is_language_supported(lang):
            _engine = OcrEngine.try_create_from_language(lang)
        else:
            _engine = OcrEngine.try_create_from_user_profile_languages()
            _error = "" if _engine else "윈도우에 한국어 글자 인식 기능이 없습니다."
    except Exception as e:  # noqa: BLE001
        _error = f"글자 인식 기능을 불러오지 못했습니다: {e}"
        _engine = None
    return _engine


async def _recognize(img: Image.Image):
    from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.storage.streams import DataWriter

    w = DataWriter()
    w.write_bytes(img.tobytes())
    bmp = SoftwareBitmap.create_copy_from_buffer(
        w.detach_buffer(), BitmapPixelFormat.RGBA8, img.width, img.height, BitmapAlphaMode.PREMULTIPLIED
    )
    return await _engine.recognize_async(bmp)


def recognize(img: Image.Image) -> list[list[tuple[str, tuple[float, float, float, float]]]]:
    """줄 목록. 각 줄은 (낱말, (x0, y0, x1, y1)) 목록. 좌표는 넘겨준 그림 기준."""
    if _get_engine() is None:
        return []
    from winrt.windows.media.ocr import OcrEngine

    limit = int(OcrEngine.max_image_dimension or 2600)
    scale = 1.0
    src = img.convert("RGBA")
    if max(src.size) > limit:
        scale = limit / max(src.size)
        src = src.resize((int(src.width * scale), int(src.height * scale)), Image.LANCZOS)
    res = asyncio.run(_recognize(src))
    lines = []
    for line in res.lines:
        words = []
        for wd in line.words:
            r = wd.bounding_rect
            words.append((wd.text, (r.x / scale, r.y / scale, (r.x + r.width) / scale, (r.y + r.height) / scale)))
        if words:
            lines.append(words)
    return lines
