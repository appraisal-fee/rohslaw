"""한글 발음으로 받아 적힌 영어 의학용어를 영어로 바꾼다 (의학용어 모드).

  어큐트 어펜디사이티스 의심 → acute appendicitis 의심
  뉴모니아로 입원 → pneumonia로 입원

받아쓰기는 발음을 조금씩 다르게 적으므로 자모 하나(긴 낱말은 둘)까지 다른 것도 알아본다.
우리말 낱말 사전에 있는 말(예: 미디어, 플랜)과 두 글자 이하 낱말은 정확히 같을 때만 바꾼다.
과마다 쓰는 용어는 설정 › 의학용어 › 엑셀·CSV 불러오기로 더한다.
"""
import re

# 영어: 한글 발음들
TERMS = {
    # 일반 수식어
    "acute": "어큐트|아큐트|애큐트|아쿠트", "chronic": "크로닉|크로니크", "subacute": "서브어큐트|섭어큐트",
    "mild": "마일드", "moderate": "모더레이트|모데레이트", "severe": "시비어|씨비어|세비어",
    "bilateral": "바이래터럴|바이레터럴|바이라테랄", "unilateral": "유니래터럴|유니레터럴",
    "proximal": "프록시멀|프록시말", "distal": "디스탈|디스털", "anterior": "앤티리어|안테리어|앤테리어",
    "posterior": "포스테리어|포스티리어", "lateral": "래터럴|레터럴|라테랄", "medial": "미디얼|메디알",
    "superior": "수피리어|슈피리어", "inferior": "인피리어", "benign": "비나인|베나인",
    "malignant": "멀리그넌트|말리그넌트", "primary": "프라이머리", "secondary": "세컨더리|세컨다리",
    "recurrent": "리커런트|리커렌트", "suspected": "서스펙티드|서스펙티드", "negative": "네거티브|네가티브",
    "positive": "파지티브|포지티브|파저티브", "abnormal": "앱노멀|앱노말|애브노멀", "unstable": "언스테이블",
    "improved": "임프루브드|임프로브드", "aggravated": "애그러베이티드|어그래베이티드",
    "diffuse": "디퓨즈|디퓨스", "focal": "포컬|포칼", "localized": "로컬라이즈드|로칼라이즈드",
    "generalized": "제너럴라이즈드|제너랄라이즈드", "intermittent": "인터미턴트|인터미턴트",
    "persistent": "퍼시스턴트|퍼시스텐트", "progressive": "프로그레시브|프로그래시브",
    "multiple": "멀티플", "partial": "파셜|파시얼", "complete": "컴플리트", "total": "토털|토탈",
    "rule out": "룰아웃|룰 아웃", "status post": "스테이터스 포스트",
    # 손상·병리
    "infection": "인펙션|인팩션", "inflammation": "인플러메이션|인플라메이션", "fracture": "프랙처|프렉쳐|프랙쳐|프렉처",
    "dislocation": "디스로케이션|디슬로케이션", "sprain": "스프레인", "strain": "스트레인",
    "contusion": "컨튜전|콘튜전|컨투전", "laceration": "래서레이션|라세레이션|레서레이션", "abrasion": "어브레이전|어브레이젼",
    "hematoma": "헤마토마", "edema": "이디마|에데마|에디마", "effusion": "이퓨전|에퓨전|이퓨젼",
    "stenosis": "스테노시스", "obstruction": "옵스트럭션|오브스트럭션", "perforation": "퍼포레이션|퍼퍼레이션",
    "rupture": "럽처|럽쳐", "hemorrhage": "헤모리지|헤머리지|헤모리쥐", "ischemia": "이스키미아|이스케미아",
    "infarction": "인팍션|인팩션|인파크션|인팍|인팩|인파크|임팍션|임팍|인팍숀", "infarct": "인팍트|인파크트|인팩트", "thrombosis": "쓰롬보시스|트롬보시스|뜨롬보시스",
    "embolism": "엠볼리즘|엠보리즘", "aneurysm": "애뉴리즘|아뉴리즘|어뉴리즘", "necrosis": "네크로시스|니크로시스",
    "atrophy": "아트로피|애트로피", "hypertrophy": "하이퍼트로피", "lesion": "리전|리젼", "mass": "매스",
    "nodule": "노듈|나듈", "cyst": "시스트", "polyp": "폴립|폴맆", "ulcer": "얼서|얼써", "erosion": "이로전|이로젼",
    "tumor": "튜머|튜모", "carcinoma": "카시노마|카르시노마|칼시노마", "adenocarcinoma": "아데노카시노마|애디노카시노마",
    "lymphoma": "림포마", "leukemia": "루키미아|류키미아|루케미아", "metastasis": "메타스타시스|메타스태시스",
    "cancer": "캔서|캔써",
    # 순환
    "hypertension": "하이퍼텐션|하이퍼텐숀", "hypotension": "하이포텐션|하이포텐숀",
    "hyperlipidemia": "하이퍼리피데미아|하이퍼리피디미아", "dyslipidemia": "디스리피데미아|디스리피디미아",
    "arrhythmia": "어리드미아|아리드미아|어리스미아", "atrial": "에이트리얼|에이트리알", "ventricular": "벤트리큘러",
    "fibrillation": "피브릴레이션|파이브릴레이션|피브리레이션", "flutter": "플러터",
    "tachycardia": "타키카디아|태키카디아|타키카르디아", "bradycardia": "브래디카디아|브라디카디아",
    "angina": "앤자이나|안지나|앵자이나", "pectoris": "펙토리스", "myocardial": "마이오카디얼|마이오카디알",
    "congestive": "컨제스티브|콘제스티브", "coronary": "코로나리|코러너리", "artery": "아터리|아터리",
    "cardiac": "카디악|카디액|카르디악", "heart failure": "하트 페일리어|하트 페일류어",
    "failure": "페일리어|페일류어|페일러", "insufficiency": "인서피션시|인서피셔시", "syncope": "싱코피|씽코피",
    "palpitation": "팔피테이션|펄피테이션", "atherosclerosis": "아테로스클레로시스|애써로스클러로시스",
    # 호흡
    "pneumonia": "뉴모니아|누모니아|뉴머니아", "bronchitis": "브롱카이티스|브롱키티스", "asthma": "애즈마|아즈마|애스마",
    "tuberculosis": "튜버큘로시스|투버큘로시스", "pneumothorax": "뉴모쏘락스|뉴모토락스|뉴모소락스",
    "atelectasis": "아텔렉타시스|애털렉타시스", "sinusitis": "사이너사이티스|시누사이티스|사이누사이티스",
    "pharyngitis": "패린자이티스|파린자이티스", "tonsillitis": "톤실라이티스|톤실리티스", "rhinitis": "라이나이티스|리나이티스",
    "otitis": "오타이티스|오티티스", "dyspnea": "디스프니아|디스닙니아|디스피니아", "sputum": "스퓨텀|스푸텀",
    "cough": "코프|커프", "wheezing": "위징|휘징", "crackle": "크래클|크랙클", "hemoptysis": "헤몹티시스|히몹티시스",
    # 소화
    "gastritis": "가스트라이티스|개스트라이티스", "gastroenteritis": "가스트로엔테라이티스|개스트로엔터라이티스",
    "enteritis": "엔테라이티스|엔터라이티스", "colitis": "콜라이티스|콜리티스",
    "appendicitis": "어펜디사이티스|아펜디사이티스|어팬디사이티스", "cholecystitis": "콜레시스타이티스|콜레시스티티스",
    "pancreatitis": "팬크리아타이티스|판크레아티티스|팬크레아타이티스", "hepatitis": "헤파타이티스|헤파티티스",
    "cirrhosis": "시로시스|씨로시스", "cholelithiasis": "콜레리시아시스|콜레리타이어시스",
    "ileus": "일리어스|일레우스", "constipation": "칸스티페이션|콘스티페이션|컨스티페이션",
    "diarrhea": "다이어리아|다이아리아", "nausea": "너지아|노지아|너시아", "vomiting": "보미팅|바미팅",
    "dyspepsia": "디스펩시아|디스펩샤", "hematemesis": "헤마테메시스", "melena": "멜레나|멜리나",
    "abdominal": "앱도미널|앱도미날|업도미널", "tenderness": "텐더니스|텐더네스",
    "rebound": "리바운드", "distension": "디스텐션|디스텐숀",
    # 신장·비뇨
    "renal": "리날|리널|레날", "kidney": "키드니", "nephrolithiasis": "네프로리시아시스|네프로리타이어시스",
    "urolithiasis": "유로리시아시스|유롤리타이어시스", "cystitis": "시스타이티스|시스티티스",
    "pyelonephritis": "파이엘로네프라이티스|파이얼로네프라이티스", "prostatitis": "프로스타타이티스",
    "hematuria": "헤마투리아|헤마츄리아", "dysuria": "디수리아|디슈리아|디스유리아", "proteinuria": "프로테이누리아|프로티누리아",
    # 내분비·대사
    "diabetes": "다이아비티스|다이어비티스|다이아베티스", "mellitus": "멜리투스|멜리터스",
    "hypothyroidism": "하이포타이로이디즘|하이포싸이로이디즘", "hyperthyroidism": "하이퍼타이로이디즘|하이퍼싸이로이디즘",
    "hypoglycemia": "하이포글라이세미아|하이포글리세미아", "hyperglycemia": "하이퍼글라이세미아|하이퍼글리세미아",
    "hyponatremia": "하이포나트레미아|하이포나트리미아", "hyperkalemia": "하이퍼칼레미아|하이퍼칼리미아",
    "hypokalemia": "하이포칼레미아|하이포칼리미아", "acidosis": "애시도시스|아시도시스", "alkalosis": "알칼로시스",
    "dehydration": "디하이드레이션", "obesity": "오비시티|오베시티", "gout": "가우트",
    # 신경·정신
    "stroke": "스트로크|스트록", "seizure": "시저|씨저|시져", "epilepsy": "에필렙시|에필렙씨", "dementia": "디멘시아|디멘샤",
    "delirium": "딜리리움|딜리리엄", "depression": "디프레션|디프레숀", "anxiety": "앵자이어티|앵자이티",
    "insomnia": "인썸니아|인솜니아", "migraine": "마이그레인|마이그레인", "headache": "헤드에이크|헤데이크",
    "vertigo": "버티고|벌티고", "dizziness": "디지니스|디지네스", "numbness": "넘니스|넘네스", "tingling": "팅글링",
    "weakness": "위크니스|위크네스", "paralysis": "패럴리시스|퍼랠러시스", "hemiplegia": "헤미플레지아|헤미플리지아",
    # 근골격
    "arthritis": "아쓰라이티스|아스라이티스|알쓰라이티스", "osteoarthritis": "오스테오아쓰라이티스|오스티오아스라이티스",
    "rheumatoid": "류머토이드|루머토이드", "osteoporosis": "오스테오포로시스|오스티오포로시스",
    "herniated": "허니에이티드|헐니에이티드", "spondylosis": "스폰딜로시스|스판딜로시스",
    "spondylolisthesis": "스폰딜로리스테시스", "tendinitis": "텐디나이티스|텐더나이티스", "bursitis": "버사이티스|벌사이티스",
    "myalgia": "마이알지아|마이앨지아", "arthralgia": "아쓰랄지아|아스랄지아",
    # 피부·감염
    "cellulitis": "셀룰라이티스|셀루라이티스", "dermatitis": "더마타이티스|덜마타이티스", "urticaria": "얼티케리아|어티캐리아",
    "pruritus": "프루라이터스|프루리투스", "rash": "래쉬|래시", "abscess": "앱세스|앱시스", "sepsis": "셉시스|쎕시스",
    "bacteremia": "박테레미아|박터리미아", "fever": "피버|휘버", "chills": "칠즈|칠스",
    # 혈액
    "anemia": "어니미아|아니미아|애니미아", "thrombocytopenia": "쓰롬보사이토피니아|트롬보사이토페니아",
    "leukocytosis": "류코사이토시스|루코사이토시스", "neutropenia": "뉴트로피니아|뉴트로페니아",
    "coagulopathy": "코애귤로퍼씨|코아귤로파시",
    # 기록·진료
    "history": "히스토리", "chief complaint": "치프 컴플레인트|치프 컴플레인", "present illness": "프레즌트 일니스",
    "onset": "온셋|언셋", "duration": "듀레이션", "admission": "어드미션|애드미션", "discharge": "디스차지|디스챠지",
    "observation": "옵저베이션|오브저베이션", "consultation": "컨설테이션|콘설테이션", "referral": "리퍼럴|레퍼럴",
    "follow up": "팔로우업|팔로업|팔로우 업", "impression": "임프레션|임프레숀", "diagnosis": "다이아그노시스|다이애그노시스",
    "differential": "디퍼렌셜|디퍼렌셸", "prognosis": "프로그노시스|프로그너시스", "assessment": "어세스먼트|어쎄스먼트",
    "symptom": "심텀|심프텀|심톰", "pain": "페인", "chest": "체스트", "swelling": "스웰링", "fatigue": "퍼티그|퍼티그",
    # 처치·검사
    "operation": "오퍼레이션|아퍼레이션", "surgery": "서저리|써저리", "laparoscopic": "라파로스코픽|래퍼로스코픽",
    "appendectomy": "어펜덱토미|아펜덱토미", "cholecystectomy": "콜레시스텍토미|콜레시스텍터미",
    "biopsy": "바이옵시|바이옵씨", "endoscopy": "엔도스코피|엔도스카피", "colonoscopy": "콜로노스코피|콜로노스카피",
    "gastroscopy": "가스트로스코피|개스트로스카피", "bronchoscopy": "브롱코스코피|브롱카스카피",
    "sonography": "소노그래피|쏘노그래피", "ultrasonography": "울트라소노그래피", "echocardiography": "에코카디오그래피",
    "angiography": "앤지오그래피|안지오그래피", "injection": "인젝션|인잭션", "infusion": "인퓨전|인퓨젼",
    "transfusion": "트랜스퓨전|트랜스퓨젼", "medication": "메디케이션", "antibiotics": "앤티바이오틱스|안티바이오틱스",
    "analgesic": "애널제식|아날제식", "antipyretic": "앤티파이레틱|안티파이레틱", "suture": "수처|수쳐|슈처",
    "intubation": "인튜베이션|인투베이션", "extubation": "익스튜베이션|엑스튜베이션", "ventilator": "벤틸레이터",
    "nebulizer": "네뷸라이저|네블라이저", "rehabilitation": "리해빌리테이션|리하빌리테이션", "reduction": "리덕션",
    "fixation": "픽세이션|픽쎄이션", "debridement": "디브라이드먼트|데브리드망", "irrigation": "이리게이션",
}

_PARTICLE = re.compile(r"(으로|에서|에게|이나|이며|이고|이다|입니다|이에요|예요|과|와|은|는|이|가|을|를|의|로|에|도|만)$")
_WORD = re.compile(r"[가-힣]+(?:\s[가-힣]+)?")


def _jamo(word):
    out = []
    for ch in word:
        o = ord(ch) - 0xAC00
        if 0 <= o < 11172:
            out += [chr(0x1100 + o // 588), chr(0x1161 + (o % 588) // 28), chr(0x11A7 + o % 28) if o % 28 else ""]
        else:
            out.append(ch)
    return "".join(out)


def _dist(a, b, limit):
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
        if min(cur) > limit:
            return limit + 1
        prev = cur
    return prev[-1]


class EnglishTerms:
    def __init__(self, terms=TERMS):
        self.exact = {}      # 한글 발음 → 영어 (띄어쓰기 없이)
        self.index = {}      # (글자 수) → [발음]
        for eng, prons in terms.items():
            for p in prons.split("|"):
                key = p.replace(" ", "")
                self.exact[key] = eng
                self.index.setdefault(len(key), []).append(key)

    def lookup(self, word, common=None):
        if word in self.exact:
            return self.exact[word]
        if len(word) < 4 or (common and word in common):
            return None
        limit = 1 if len(word) < 6 else 2
        jw = _jamo(word)
        best, bd, tie = None, limit + 1, False
        for n in (len(word) - 1, len(word), len(word) + 1):
            for p in self.index.get(n, []):
                d = _dist(jw, _jamo(p), limit)
                if d < bd:
                    best, bd, tie = p, d, False
                elif d == bd and self.exact.get(p) != self.exact.get(best):
                    tie = True
        return self.exact[best] if best and bd <= limit and not tie else None

    def apply(self, text):
        try:
            import grammar
            common = grammar._zipf()
        except Exception:  # noqa: BLE001
            common = {}
        out, i = [], 0
        tokens = re.split(r"(\s+)", text or "")
        while i < len(tokens):
            tok = tokens[i]
            # 두 낱말 용어 먼저 ('치프 컴플레인트', '룰 아웃')
            if i + 2 < len(tokens) and re.fullmatch(r"[가-힣]+", tok) and re.fullmatch(r"\s+", tokens[i + 1]):
                pair = tok + tokens[i + 2]
                pm = _PARTICLE.search(pair)
                stem, tail = (pair[:pm.start()], pm.group(0)) if pm and len(pair) - len(pm.group(0)) >= 3 else (pair, "")
                eng = self.exact.get(stem) or self.exact.get(pair)
                if eng and " " in eng:
                    out.append(eng + (tail if self.exact.get(stem) else ""))
                    i += 3
                    continue
            m = re.fullmatch(r"([^가-힣]*)([가-힣]+)([^가-힣]*)", tok)
            if m:
                word = m.group(2)
                pm = _PARTICLE.search(word)
                stem, tail = (word[:pm.start()], pm.group(0)) if pm and len(word) - len(pm.group(0)) >= 2 else (word, "")
                eng = self.lookup(stem, common) if stem not in common or stem in self.exact else None
                if eng is None and stem != word:
                    eng, tail = (self.lookup(word, common), "") if word not in common else (None, tail)
                if eng:
                    out.append(m.group(1) + eng + tail + m.group(3))
                    i += 1
                    continue
            out.append(tok)
            i += 1
        return "".join(out)


_ONE = None


def terms():
    global _ONE
    if _ONE is None:
        _ONE = EnglishTerms()
    return _ONE
