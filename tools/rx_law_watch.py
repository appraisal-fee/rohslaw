"""처방전대리수령 검토앱 — 기준 조문(의료법 제17조의2, 시행령 제10조의2, 시행규칙 제11조의2·별지 제8호의2서식)을
legalize-kr 공개 저장소에서 읽어 공포번호·시행일·조문 지문(해시)을 rx-proxy/law-status.json 으로 저장합니다.
앱은 이 파일의 지문을 앱에 들어 있는 기준 지문과 비교해 다르면 '기준 조문 개정 감지'를 띄웁니다."""
import datetime, hashlib, json, os, re, subprocess, sys, tempfile

TARGETS = [
    # (키, 파일, 법령명, 조문 제목 정규식)
    ("law17-2", "kr/의료법/법률.md", "의료법", r"제17조의2 \(처방전\)"),
    ("dec10-2", "kr/의료법/시행령.md", "의료법 시행령", r"제10조의2 \(대리수령자의 범위\)"),
    ("rule11-2", "kr/의료법/시행규칙.md", "의료법 시행규칙", r"제11조의2 \(처방전의 대리수령 방법\)"),
    ("elder34", "kr/노인복지법/법률.md", "노인복지법", r"제34조 \(노인의료복지시설\)"),
]


def front(text):
    parts = text.split("---")
    out = {}
    for line in parts[1].splitlines():
        m = re.match(r"^(\S[^:]*):\s*'?([^']*)'?\s*$", line)
        if m:
            out[m.group(1).strip()] = m.group(2).strip()
    return out


def article(text, title_re):
    m = re.search(r"^#+\s*" + title_re + r"\s*$", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    n = re.search(r"^#+\s*제\d+조", rest, re.M)
    body = rest[: n.start()] if n else rest
    return re.sub(r"\s+", "", body)


def main(out):
    res = {"checked": datetime.date.today().isoformat(), "source": "legalize-kr (국가법령정보센터 현행 법령)", "items": {}}
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "l")
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout",
                        "https://github.com/legalize-kr/legalize-kr", d], check=True)
        files = sorted({t[1] for t in TARGETS})
        subprocess.run(["git", "-C", d, "checkout", "-q", "HEAD", "--"] + files, check=True)
        for key, path, name, tre in TARGETS:
            txt = open(os.path.join(d, path), encoding="utf-8").read()
            f = front(txt)
            art = article(txt, tre)
            res["items"][key] = {
                "name": name,
                "art": re.sub(r"\\", "", tre).replace(" (", "(").split("(")[0] if art else "",
                "no": f.get("공포번호", ""), "pub": f.get("공포일자", ""), "eff": f.get("시행일자", ""),
                "hash": hashlib.sha256(art.encode("utf-8")).hexdigest()[:16] if art else "",
            }
    old = None
    if os.path.exists(out):
        try:
            old = json.load(open(out, encoding="utf-8"))
        except Exception:
            old = None
    if old and old.get("items") == res["items"]:
        old["checked"] = res["checked"]
        json.dump(old, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("변경 없음 · 확인일만 갱신")
        return
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("갱신", out)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "rx-proxy/law-status.json")
