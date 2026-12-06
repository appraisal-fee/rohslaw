"""약 이름 자료 살펴보기: 공공데이터포털 파일을 받아 머리글과 예시 줄을 찍는다."""
import io, json, os, sys, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "voice-typing-pc"))
import tools_fetch_kcd as t

for pk in ("15067461", "15165780", "15120897"):
    print("\n===== %s" % pk, flush=True)
    try:
        html = t.get("https://www.data.go.kr/data/%s/fileData.do" % pk)[0].decode("utf-8", "replace")
        found = t.find_download(html, pk)
        print("파일:", found)
        if not found:
            continue
        raw, ctype = t.get("https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId=%s&fileDetailSn=%s" % found)
        print("형식:", ctype, "크기:", len(raw))
        if raw[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(raw))
            print("압축 안:", z.namelist()[:10])
            raw = z.read(z.namelist()[0])
        for enc in ("utf-8-sig", "cp949"):
            try:
                text = raw.decode(enc); break
            except UnicodeDecodeError:
                continue
        lines = text.splitlines()
        print("줄 수:", len(lines))
        for l in lines[:12]:
            print("  ", l[:300])
        import random
        random.seed(1)
        for l in random.sample(lines[1:], min(15, len(lines) - 1)):
            print(" ~", l[:300])
    except Exception as e:
        print("실패:", e)
