"""빌드 전에 핵심 기능을 확인한다."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from deid import ocr  # noqa: E402
from deid.detect import Collector, build_mapping, replace_text  # noqa: E402

t = "환자명: 홍길동  등록번호: 12345678\n주민등록번호 850101-1234567 전화 010-1234-5678"
c = Collector([], [])
c.add_text("a", t)
fs = c.findings()
mp = build_mapping(fs, {"환자 이름": "부분 가림", "주민등록번호": "부분 가림", "등록번호": "전체 가림", "전화번호": "부분 가림"})
out = replace_text(t, mp)[0]
print(out)
assert "홍길동" not in out and "1234567" not in out and "010-1234" not in out

from deid import ner  # noqa: E402
from deid.detect import ner_items  # noqa: E402

nt = "환자는 딸 김민지와 함께 내원함. 목격자 최강민 씨 진술에 따르면 넘어졌다고 함."
ni = ner_items(nt, ner.find(nt))
print("인공지능 찾기:", ni, ner.last_error())
assert {"김민지", "최강민"} <= {v for _, v, _ in ni}

print("OCR 사용 가능:", ocr.available(), ocr.error())
if sys.platform == "win32" and ocr.available():
    im = Image.new("RGB", (900, 200), "white")
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 48)
    except OSError:
        f = ImageFont.load_default()
    d.text((20, 60), "Phone 010-1234-5678", fill="black", font=f)
    lines = ocr.recognize(im)
    print("OCR 결과:", lines)
    assert lines, "OCR 결과가 비어 있습니다"
print("OK", tempfile.gettempdir())
