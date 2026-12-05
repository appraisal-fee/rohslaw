"""빌드할 때 건강보험심사평가원 '상병마스터'(공공데이터포털, 공공누리 제1유형)에서 질병명 목록을 만든다.

받지 못하면 조용히 넘어간다 (프로그램은 질병명 교정 없이 동작).
결과: app/data/kcd_names.txt  (상병기호<TAB>한글명)
"""
import csv
import io
import json
import os
import re
import sys
import urllib.request

PAGE = "https://www.data.go.kr/data/15067467/fileData.do"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "data", "kcd_names.txt")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def get(url, data=None):
    req = urllib.request.Request(url, data=data, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(), r.headers.get("Content-Type", "")


def find_download(html):
    m = re.search(r"fileDownload\.do\?atchFileId=(FILE_\d+)(?:&amp;|&)fileDetailSn=(\d+)", html)
    if m:
        return m.group(1), m.group(2)
    m = re.search(r"atchFileId['\"]?\s*[:=]\s*['\"](FILE_\d+)", html)
    if m:
        sn = re.search(r"fileDetailSn['\"]?\s*[:=]\s*['\"]?(\d+)", html)
        return m.group(1), sn.group(1) if sn else "1"
    for uddi in dict.fromkeys(re.findall(r"uddi:[0-9a-fA-F\-_]+", html)):
        try:
            body, _ = get("https://www.data.go.kr/tcs/dss/selectFileDataDownload.do?publicDataPk=15067467"
                          "&publicDataDetailPk=%s&fileDetailSn=1" % uddi)
            obj = json.loads(body.decode("utf-8", "replace"))
        except Exception as e:  # noqa: BLE001
            print("  uddi 조회 실패:", uddi, e)
            continue
        text = json.dumps(obj, ensure_ascii=False)
        m = re.search(r"(FILE_\d+)", text)
        if m:
            sn = re.search(r'"fileDetailSn"\s*:\s*"?(\d+)', text)
            return m.group(1), sn.group(1) if sn else "1"
        print("  uddi 응답에 파일 번호 없음:", text[:300])
    return None


def main():
    try:
        html = get(PAGE)[0].decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        print("상병마스터 페이지를 열지 못했습니다:", e)
        return 0
    found = find_download(html)
    if not found:
        for key in ("fileDownload", "atchFileId", "uddi:", "fn_fileData", "download"):
            i = html.find(key)
            print("  [%s] %s" % (key, html[max(0, i - 200):i + 300].replace("\n", " ") if i >= 0 else "없음"))
        print("상병마스터 내려받기 주소를 찾지 못했습니다.")
        return 0
    url = "https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId=%s&fileDetailSn=%s" % found
    try:
        raw, ctype = get(url)
    except Exception as e:  # noqa: BLE001
        print("상병마스터를 받지 못했습니다:", url, e)
        return 0
    if raw[:2] == b"PK":
        import zipfile
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            name = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
            raw = z.read(name)
    for enc in ("utf-8-sig", "cp949"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        print("글자 인코딩을 알 수 없습니다:", ctype, raw[:80])
        return 0
    rows = list(csv.reader(io.StringIO(text)))
    head = [h.strip() for h in rows[0]]
    try:
        ci, ni = head.index("상병기호"), head.index("한글명")
    except ValueError:
        print("열 이름이 예상과 다릅니다:", head[:10])
        return 0
    out = []
    for r in rows[1:]:
        if len(r) > max(ci, ni) and r[ci].strip() and r[ni].strip():
            out.append("%s\t%s" % (r[ci].strip(), r[ni].strip()))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("# 출처: 건강보험심사평가원_상병마스터 (공공데이터포털, 공공누리 제1유형)\n")
        f.write("\n".join(out) + "\n")
    print("상병마스터 질병명 %d개를 저장했습니다." % len(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
