"""빌드할 때 공공데이터포털에서 의학 낱말 목록을 받는다. 받지 못하면 조용히 넘어간다.

  - 건강보험심사평가원_상병마스터 (공공누리 제1유형) → app/data/kcd_names.txt  (상병기호<TAB>한글명)
  - 국민건강보험공단_약가DB기본 (이용허락범위 제한 없음) → app/data/drug_names.txt (약 이름 낱말)
"""
import csv
import io
import json
import os
import re
import sys
import urllib.request

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app", "data")
OUT = os.path.join(DATA, "kcd_names.txt")
KCD_ID, DRUG_ID = "15067467", "15120897"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def get(url, data=None):
    req = urllib.request.Request(url, data=data, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(), r.headers.get("Content-Type", "")


def find_download(html, pk=KCD_ID):
    m = re.search(r"fileDownload\.do\?atchFileId=(FILE_\d+)(?:&amp;|&)fileDetailSn=(\d+)", html)
    if m:
        return m.group(1), m.group(2)
    m = re.search(r"atchFileId['\"]?\s*[:=]\s*['\"](FILE_\d+)", html)
    if m:
        sn = re.search(r"fileDetailSn['\"]?\s*[:=]\s*['\"]?(\d+)", html)
        return m.group(1), sn.group(1) if sn else "1"
    for uddi in dict.fromkeys(re.findall(r"uddi:[0-9a-fA-F\-_]+", html)):
        try:
            body, _ = get("https://www.data.go.kr/tcs/dss/selectFileDataDownload.do?publicDataPk=%s"
                          "&publicDataDetailPk=%s&fileDetailSn=1" % (pk, uddi))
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


def download_rows(pk):
    """공공데이터포털 파일데이터(pk)를 받아 CSV 줄 목록으로 돌려준다. 못 받으면 None."""
    try:
        html = get("https://www.data.go.kr/data/%s/fileData.do" % pk)[0].decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        print("페이지를 열지 못했습니다:", pk, e)
        return None
    found = find_download(html, pk)
    if not found:
        for key in ("fileDownload", "atchFileId", "uddi:", "fn_fileData", "download"):
            i = html.find(key)
            print("  [%s] %s" % (key, html[max(0, i - 200):i + 300].replace("\n", " ") if i >= 0 else "없음"))
        print("내려받기 주소를 찾지 못했습니다:", pk)
        return None
    url = "https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId=%s&fileDetailSn=%s" % found
    print("  내려받기:", pk, found)
    try:
        raw, ctype = get(url)
    except Exception as e:  # noqa: BLE001
        print("받지 못했습니다:", url, e)
        return None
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
        return None
    rows = list(csv.reader(io.StringIO(text)))
    print("  %s: %d줄, %d바이트" % (pk, len(rows), len(raw)))
    return rows


def kcd():
    rows = download_rows(KCD_ID)
    if not rows:
        return
    head = [h.strip() for h in rows[0]]
    try:
        ci, ni = head.index("상병기호"), head.index("한글명")
    except ValueError:
        print("상병마스터 열 이름이 예상과 다릅니다:", head[:10])
        return
    out = []
    for r in rows[1:]:
        if len(r) > max(ci, ni) and r[ci].strip() and r[ni].strip():
            out.append("%s\t%s" % (r[ci].strip(), r[ni].strip()))
    os.makedirs(DATA, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("# 출처: 건강보험심사평가원_상병마스터 (공공데이터포털, 공공누리 제1유형)\n")
        f.write("\n".join(out) + "\n")
    print("상병마스터 질병명 %d개를 저장했습니다." % len(out))


def drugs():
    rows = download_rows(DRUG_ID)
    if not rows:
        return
    head = [h.strip() for h in rows[0]]
    print("약가DB 열:", head[:8], "예:", rows[1][:3] if len(rows) > 1 else None)
    cols = [i for i, h in enumerate(head) if h in ("약품명", "제품명", "한글상품명", "품목명", "주성분명")]
    if not cols:
        print("약 이름 열을 찾지 못했습니다.")
        return
    words = set()
    for r in rows[1:]:
        for i in cols:
            if i < len(r):
                # '타이레놀정500밀리그램(아세트아미노펜)' → 앞의 한글 덩어리 '타이레놀정', 괄호 안 '아세트아미노펜'
                for w in re.findall(r"[가-힣]{3,}", r[i]):
                    if w not in ("밀리그램", "마이크로그램", "그램", "밀리리터", "킬로그램", "국제단위"):
                        words.add(w)
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "drug_names.txt"), "w", encoding="utf-8") as f:
        f.write("# 출처: 국민건강보험공단_약가DB기본 (공공데이터포털, 이용허락범위 제한 없음)\n")
        f.write("\n".join(sorted(words)) + "\n")
    print("약 이름 낱말 %d개를 저장했습니다." % len(words))


HIRA_DRUG_ID = "15067461"   # 건강보험심사평가원_약가마스터_의약품주성분 (공공누리 제1유형)


def drugs_hira():
    """주성분 일반명(대부분 영어)을 한글 표기로 바꿔 약 이름 낱말 목록을 만든다."""
    import tools_translit as tl
    rows = download_rows(HIRA_DRUG_ID)
    if not rows:
        print("약가마스터 주성분을 받지 못했습니다.")
        return
    head = [h.strip() for h in rows[0]]
    if "일반명" not in head:
        print("일반명 열이 없습니다:", head)
        return
    col = head.index("일반명")
    words = set()
    skip = {"밀리그램", "마이크로그램", "그램", "밀리리터", "킬로그램", "국제단위", "엑스", "추출물", "건조엑스", "농축액"}
    for r in rows[1:]:
        if col >= len(r):
            continue
        g = r[col]
        for w in re.findall(r"[가-힣]{3,}", g):          # 한글로 적힌 일반명은 그대로
            if w not in skip:
                words.add(w)
        for b in tl.base_names(g):
            k = tl.translit(b)
            if len(k) >= 3:
                words.add(k)
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "drug_names.txt"), "w", encoding="utf-8") as f:
        f.write("# 출처: 건강보험심사평가원_약가마스터_의약품주성분 (공공데이터포털, 공공누리 제1유형)\n")
        f.write("# 영어 일반명은 한글 표기 규칙으로 바꾼 근사치입니다.\n")
        f.write("\n".join(sorted(words)) + "\n")
    print("약 이름 낱말 %d개를 저장했습니다 (주성분 %d줄)." % (len(words), len(rows) - 1))


def main():
    kcd()
    drugs_hira()
    # 국민건강보험공단_약가DB기본(15120897)은 공개 파일이 32줄짜리 견본뿐이라 받지 않는다.
    # 약 이름은 각 병원의 원내 약품 목록(엑셀)을 '의학용어' 탭에서 불러와 쓴다.
    return 0


if __name__ == "__main__":
    sys.exit(main())
