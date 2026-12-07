"""영어 약 성분명 → 한글 표기 (식약처 표기 관례를 흉내 낸 규칙). 받아쓰기 교정용 근사치다."""
import re

ONSET = {"b": "ㅂ", "c": "ㅋ", "d": "ㄷ", "f": "ㅍ", "g": "ㄱ", "h": "ㅎ", "j": "ㅈ", "k": "ㅋ", "l": "ㄹ", "m": "ㅁ",
         "n": "ㄴ", "p": "ㅍ", "q": "ㅋ", "r": "ㄹ", "s": "ㅅ", "t": "ㅌ", "v": "ㅂ", "w": "ㅇ", "x": "ㅈ", "z": "ㅈ",
         "S": "ㅅ", "": "ㅇ"}
CODA = {"m": "ㅁ", "n": "ㄴ", "N": "ㅇ", "l": "ㄹ", "k": "ㄱ", "c": "ㄱ", "p": "ㅂ", "b": "ㅂ", "t": "ㅅ"}
VOWEL = {"a": "ㅏ", "e": "ㅔ", "i": "ㅣ", "o": "ㅗ", "u": "ㅜ", "y": "ㅣ", "ai": "ㅏㅣ", "ei": "ㅔㅣ", "ou": "ㅜ", "oo": "ㅜ",
         "au": "ㅗ", "ae": "ㅔ", "oe": "ㅔ", "eu": "ㅠ", "ea": "ㅣㅏ", "ia": "ㅣㅏ", "io": "ㅣㅗ", "ie": "ㅣㅔ", "iu": "ㅣㅜ",
         "ua": "ㅜㅏ", "ue": "ㅜㅔ", "ui": "ㅜㅣ", "uo": "ㅜㅗ", "oa": "ㅗㅏ", "eo": "ㅔㅗ", "ee": "ㅣ"}
CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
JUNG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
JONG = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ", "ㅁ", "ㅂ", "ㅄ", "ㅅ",
        "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]
# 이중모음 합치기 (ㅣ+ㅏ → ㅑ 등)
GLIDE = {("ㅣ", "ㅏ"): "ㅑ", ("ㅣ", "ㅗ"): "ㅛ", ("ㅣ", "ㅜ"): "ㅠ", ("ㅣ", "ㅔ"): "ㅖ", ("ㅜ", "ㅏ"): "ㅘ", ("ㅜ", "ㅔ"): "ㅞ",
         ("ㅜ", "ㅣ"): "ㅟ", ("ㅗ", "ㅏ"): "ㅘ"}


def _syl(c, v, t=""):
    return chr(0xAC00 + (CHO.index(c) * 21 + JUNG.index(v)) * 28 + JONG.index(t))


def _prep(w, final=True):
    w = w.lower()
    w = re.sub(r"[^a-z]", "", w)
    for a, b in (("ph", "f"), ("th", "t"), ("ch", "k"), ("sch", "sk"), ("rh", "r"), ("ck", "k"), ("qu", "ku"),
                 ("sh", "S"), ("gh", "g"), ("ng", "N")):
        w = w.replace(a, b)
    w = re.sub(r"^x", "z", w)
    w = w.replace("x", "ks")
    w = re.sub(r"c(?=[eiy])", "s", w)
    w = re.sub(r"g(?=[ey])", "j", w) if w.startswith("g") is False else w
    w = re.sub(r"([bdfgklmnprstvz])\1", r"\1", w)     # 겹자음은 하나로 (ll은 아래에서 ㄹㄹ로 다시 다룬다)
    # 끝 e는 소리 내지 않는다 (-ine 인, -ide 이드, -one 온), 다만 -ate 에이트
    if not final:
        return w
    if w.endswith("ate"):
        w = w[:-3] + "eit"
    elif len(w) > 3 and w.endswith("e") and w[-2] not in "aeiou":
        w = w[:-1]
    return w


# 약 이름에 자주 나오는 덩이는 관용 표기로 먼저 바꾼다 (식약처 표기 관례)
PIECES = [("mycin", "마이신"), ("cycline", "사이클린"), ("cyclin", "사이클린"), ("azithro", "아지스로"),
          ("clarithro", "클래리스로"), ("erythro", "에리스로"), ("gliflozin", "글리플로진"), ("gliptin", "글립틴"),
          ("prazole", "프라졸"), ("prazan", "프라잔"), ("coxib", "콕시브"), ("sartan", "사르탄"), ("statin", "스타틴"),
          ("floxacin", "플록사신"), ("pril", "프릴"), ("dipine", "디핀"), ("tidine", "티딘"),
          ("setron", "세트론"), ("zepam", "제팜"), ("zolam", "졸람"), ("profen", "프로펜"), ("cillin", "실린"),
          ("vir", "비르"), ("mab", "맙"), ("tinib", "티닙"), ("parin", "파린"), ("caine", "카인"),
          ("curonium", "쿠로늄"), ("sone", "손"), ("lone", "론"), ("tropium", "트로피움"), ("terol", "테롤")]


def translit(word, final=True):
    w0 = word.lower()
    for en, ko in PIECES:
        i = w0.find(en)
        if i > 0 or (i == 0 and len(en) < len(w0)):
            left, right = w0[:i], w0[i + len(en):]
            return (translit(left, False) if left else "") + ko + (translit(right, final) if right else "")
        if i == 0 and len(en) == len(w0):
            return ko
    return _translit(word, final)


def _translit(word, final=True):
    w = _prep(word, final)
    if not w:
        return ""
    # 낱소리 덩이로 나눈다: 자음 묶음 / 모음 묶음
    parts = re.findall(r"[aeiouy]+|[^aeiouy]+", w)
    # y가 첫머리에서 자음 앞이면 모음으로, 모음 앞이면 반모음 → 여기서는 모두 모음으로 둔다
    out = []          # (초성, 중성, 종성) 목록
    i = 0
    pending = ""      # 앞 모음 뒤에 남은 자음들
    while i < len(parts):
        p = parts[i]
        if p[0] in "aeiouy":
            vs = p
            # 모음 묶음을 앞에서부터 둘씩/하나씩 읽는다
            jung = []
            k = 0
            while k < len(vs):
                two = vs[k:k + 2]
                if len(two) == 2 and two in VOWEL:
                    jung.append(VOWEL[two]); k += 2
                else:
                    jung.append(VOWEL[vs[k]]); k += 1
            flat = list("".join(jung))
            # 앞 자음 묶음: 마지막 자음은 이 모음의 초성, 나머지는 앞 음절 받침 또는 '으' 음절
            cons = pending
            pending = ""
            onset = ""
            if cons:
                onset = cons[-1]
                rest = cons[:-1]
                cluster = ""
                if onset in "lr" and rest and rest[-1] in "bcdfgkptv":
                    cluster = rest[-1]          # pl·pr·cl·tr… 은 한 덩이: 프로, 클로
                    rest = rest[:-1]
                if out and rest:
                    first = rest[0]
                    if out[-1][2] == "" and first in CODA and first != "t":
                        out[-1][2] = CODA[first]
                        rest = rest[1:]
                for ch in rest:
                    out.append([ONSET.get(ch, "ㅇ"), "ㅡ" if ch != "S" else "ㅣ", ""])
                if cluster:
                    out.append([ONSET.get(cluster, "ㅇ"), "ㅡ", "ㄹ" if onset == "l" else ""])
                elif onset == "l" and out and out[-1][2] == "" and out[-1][1] != "ㅡ":
                    out[-1][2] = "ㄹ"        # 모음 사이 l → ㄹㄹ (실린, 올롤)
            # 첫 모음 + 반모음 합치기
            v = flat[0]
            j = 1
            if onset in ("", "w") and len(flat) > 1 and (flat[0], flat[1]) in GLIDE:
                v = GLIDE[(flat[0], flat[1])]; j = 2
            elif onset == "w":
                v = GLIDE.get(("ㅜ", v), v)
            out.append([ONSET.get(onset, "ㅇ"), v, ""])
            for x in flat[j:]:
                out.append(["ㅇ", x, ""])
            i += 1
        else:
            pending = p
            i += 1
    # 끝에 남은 자음
    if pending:
        rest = pending
        final_ok = "mnNl" if not w.endswith("nib") else "mnNlb"
        if out and out[-1][2] == "" and rest[0] in final_ok:
            out[-1][2] = CODA[rest[0]]
            rest = rest[1:]
        for ch in rest:
            out.append([ONSET.get(ch, "ㅇ"), "ㅣ" if ch == "S" else "ㅡ", ""])
    if not out:
        return ""
    return "".join(_syl(c, v, t) for c, v, t in out)


SALTS = {"hydrochloride", "hcl", "hydrobromide", "sulfate", "sulphate", "besylate", "besilate", "mesylate", "mesilate",
         "maleate", "fumarate", "tartrate", "bitartrate", "citrate", "acetate", "succinate", "phosphate", "sodium",
         "potassium", "calcium", "magnesium", "hydrate", "monohydrate", "dihydrate", "trihydrate", "hemihydrate",
         "sesquihydrate", "anhydrous", "disodium", "bromide", "chloride", "nitrate", "lactate", "gluconate", "dipropionate",
         "propionate", "valerate", "trometamol", "tromethamine", "meglumine", "dimeglumine", "hyclate", "pamoate",
         "embonate", "estolate", "stearate", "palmitate", "medoxomil", "cilexetil", "dihydrochloride", "salt", "ext",
         "extract", "and", "ester", "free", "base", "micronized", "oral", "injection", "solution", "tablet", "the"}


def base_names(generic):
    """'amlodipine besylate' → ['amlodipine'], 'amoxicillin/clavulanate' → 두 낱말."""
    g = re.sub(r"\(.*?\)", " ", generic.lower())
    words = re.split(r"[\s,/+&;]+", g)
    out = []
    for w in words:
        w = re.sub(r"[^a-z]", "", w)
        if len(w) >= 5 and w not in SALTS:
            out.append(w)
    return out


TESTS = {"amlodipine": "암로디핀", "losartan": "로사르탄", "valsartan": "발사르탄", "atorvastatin": "아토르바스타틴",
         "metformin": "메트포르민", "amoxicillin": "아목시실린", "ceftriaxone": "세프트리악손", "vancomycin": "반코마이신",
         "levofloxacin": "레보플록사신", "pantoprazole": "판토프라졸", "esomeprazole": "에소메프라졸", "famotidine": "파모티딘",
         "furosemide": "푸로세미드", "spironolactone": "스피로노락톤", "clopidogrel": "클로피도그렐", "warfarin": "와파린",
         "rivaroxaban": "리바록사반", "apixaban": "아픽사반", "carvedilol": "카르베딜롤", "bisoprolol": "비소프롤롤",
         "metoprolol": "메토프롤롤", "propranolol": "프로프라놀롤", "rosuvastatin": "로수바스타틴", "ezetimibe": "에제티미브",
         "sitagliptin": "시타글립틴", "glimepiride": "글리메피리드", "dapagliflozin": "다파글리플로진",
         "levothyroxine": "레보티록신", "prednisolone": "프레드니솔론", "dexamethasone": "덱사메타손",
         "cetirizine": "세티리진", "montelukast": "몬테루카스트", "ambroxol": "암브록솔", "acetylcysteine": "아세틸시스테인",
         "alprazolam": "알프라졸람", "lorazepam": "로라제팜", "zolpidem": "졸피뎀", "escitalopram": "에스시탈로프람",
         "quetiapine": "쿠에티아핀", "risperidone": "리스페리돈", "levetiracetam": "레비티라세탐", "pregabalin": "프레가발린",
         "gabapentin": "가바펜틴", "tamsulosin": "탐스로신", "allopurinol": "알로푸리놀", "colchicine": "콜히친",
         "tramadol": "트라마돌", "ibuprofen": "이부프로펜", "naproxen": "나프록센", "celecoxib": "셀레콕시브",
         "meloxicam": "멜록시캄", "acyclovir": "아시클로버", "fluconazole": "플루코나졸", "metronidazole": "메트로니다졸",
         "clindamycin": "클린다마이신", "azithromycin": "아지스로마이신", "doxycycline": "독시사이클린",
         "ondansetron": "온단세트론", "metoclopramide": "메토클로프라미드", "rebamipide": "레바미피드",
         "lidocaine": "리도카인", "midazolam": "미다졸람", "propofol": "프로포폴", "heparin": "헤파린",
         "enoxaparin": "에녹사파린", "digoxin": "디곡신", "amiodarone": "아미오다론", "nifedipine": "니페디핀",
         "telmisartan": "텔미사르탄", "olmesartan": "올메사르탄", "candesartan": "칸데사르탄", "ramipril": "라미프릴",
         "indapamide": "인다파미드", "cilostazol": "실로스타졸", "donepezil": "도네페질", "memantine": "메만틴",
         "finasteride": "피나스테리드", "solifenacin": "솔리페나신", "febuxostat": "페북소스타트", "tranexamic": "트라넥삼산"}


if __name__ == "__main__":
    ok = 0
    for e, k in TESTS.items():
        t = translit(e)
        ok += t == k
        if t != k:
            print("%-16s %-10s 정답 %s" % (e, t, k))
    print("맞음 %d / %d" % (ok, len(TESTS)))
