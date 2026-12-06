"""공공데이터포털 의약품 목록 파일들을 받아 열과 예시를 본다."""
import sys
sys.path.insert(0, "../voice-typing-pc")
import tools_fetch_kcd as t

for pk in sys.argv[1:]:
    try:
        html = t.get("https://www.data.go.kr/data/%s/fileData.do" % pk).decode("utf-8", "replace")
        import re
        title = re.search(r"<title>(.*?)</title>", html, re.S)
        print("==", pk, title.group(1).strip() if title else "")
        rows = t.download_rows(pk)
        if not rows:
            print("  받지 못함")
            continue
        print("  줄 수:", len(rows))
        print("  열:", rows[0])
        for r in rows[1:8]:
            print("  ", r)
        import random
        random.seed(1)
        for r in random.sample(rows[1:], min(8, len(rows) - 1)):
            print("  *", r)
    except Exception as e:
        print("  오류:", repr(e))
