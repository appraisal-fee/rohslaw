"""연명의료결정법·시행령·시행규칙 개정 감시 (국가법령정보센터 Open API).
LAW_OC 환경변수(open.law.go.kr 에서 받은 OC 값)가 있어야 동작합니다.
바뀐 것이 있으면 changed.md 를 만들고 종료 코드 2로 끝납니다."""
import json, os, sys, urllib.parse, urllib.request
OC = os.environ.get("LAW_OC", "").strip()
HERE = os.path.dirname(os.path.abspath(__file__))
state = json.load(open(os.path.join(HERE, "law-state.json"), encoding="utf-8"))["laws"]
if not OC:
    print("LAW_OC 비밀값이 없어 건너뜁니다. 저장소 Settings → Secrets and variables → Actions 에 LAW_OC 를 넣으면 감시가 시작됩니다.")
    sys.exit(0)
url = "https://www.law.go.kr/DRF/lawSearch.do?" + urllib.parse.urlencode({"OC": OC, "target": "law", "type": "JSON", "query": "연명의료결정", "display": 20})
with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "lst-guide-law-watch"}), timeout=30) as r:
    data = json.load(r)
items = data.get("LawSearch", {}).get("law", [])
if isinstance(items, dict):
    items = [items]
now = {}
for it in items:
    name = (it.get("법령명한글") or "").strip()
    if name in state:
        now[name] = {"시행일자": str(it.get("시행일자", "")), "공포번호": str(it.get("공포번호", "")), "공포일자": str(it.get("공포일자", "")), "제개정구분명": it.get("제개정구분명", "")}
lines = []
for name, old in state.items():
    cur = now.get(name)
    if not cur:
        lines.append(f"- {name}: 검색 결과에 없음 (API 응답 확인 필요)")
    elif cur["시행일자"] != old["시행일자"] or cur["공포번호"] != old["공포번호"]:
        lines.append(f"- {name}: 앱 기준 시행 {old['시행일자']}·제{old['공포번호']}호 → 현재 시행 {cur['시행일자']}·제{cur['공포번호']}호 ({cur['제개정구분명']}, 공포 {cur['공포일자']})")
if not lines:
    print("변경 없음:", json.dumps(now, ensure_ascii=False))
    sys.exit(0)
body = "국가법령정보센터 확인 결과 앱 기준과 다른 법령이 있습니다.\n\n" + "\n".join(lines) + "\n\n할 일: 개정 내용을 확인해 `lst-guide/content.js`(개정 동향·지침)를 고치고, 반영한 뒤 `tests/lst-guide/law-state.json` 값을 새 시행일자·공포번호로 바꾸세요."
open("changed.md", "w", encoding="utf-8").write(body)
print(body)
sys.exit(2)
