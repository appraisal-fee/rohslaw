"""장애(장해)제도 길잡이 — 관련 법령·고시의 공포번호·시행일을 legalize-kr 공개 저장소에서 읽어 law-status.json으로 저장."""
import json, os, re, subprocess, sys, tempfile, datetime
LAWS = {
 'kr/국민연금법/시행령.md':'국민연금법 시행령',
 'kr/산업재해보상보험법/법률.md':'산업재해보상보험법',
 'kr/산업재해보상보험법/시행령.md':'산업재해보상보험법 시행령',
 'kr/산업재해보상보험법/시행규칙.md':'산업재해보상보험법 시행규칙',
 'kr/공무원재해보상법/법률.md':'공무원 재해보상법',
 'kr/공무원재해보상법/시행령.md':'공무원 재해보상법 시행령',
 'kr/군인재해보상법/법률.md':'군인 재해보상법',
 'kr/군인재해보상법/시행령.md':'군인 재해보상법 시행령',
 'kr/학교안전사고예방및보상에관한법률/시행령.md':'학교안전사고 예방 및 보상에 관한 법률 시행령',
 'kr/노인장기요양보험법/시행령.md':'노인장기요양보험법 시행령',
 'kr/노인장기요양보험법/시행규칙.md':'노인장기요양보험법 시행규칙',
 'kr/의료법/시행규칙.md':'의료법 시행규칙',
 'kr/자동차손해배상보장법/시행령.md':'자동차손해배상 보장법 시행령',
 'kr/자동차손해배상보장법/시행규칙.md':'자동차손해배상 보장법 시행규칙',
 'kr/병역판정신체검사등검사규칙/국방부령.md':'병역판정 신체검사 등 검사규칙',
 'kr/병역법/시행규칙.md':'병역법 시행규칙',
}
ADM = {
 '보건복지부/_본부/고시/장애정도판정기준/본문.md':'장애정도판정기준',
 '보건복지부/_본부/고시/국민연금 장애심사규정/본문.md':'국민연금 장애심사규정',
 '보건복지부/_본부/고시/근로능력평가의 기준 등에 관한 고시/본문.md':'근로능력평가의 기준 등에 관한 고시',
 '보건복지부/_본부/고시/의료기관의 제증명수수료 항목 및 금액에 관한 기준/본문.md':'의료기관의 제증명수수료 항목 및 금액에 관한 기준',
 '국무총리/금융위원회/금융감독원/세칙/보험업감독업무시행세칙/본문.md':'보험업감독업무시행세칙',
}
def front(path):
    t=open(path,encoding='utf-8').read().split('---')
    out={}
    for line in t[1].splitlines():
        m=re.match(r"^(\S[^:]*):\s*'?([^']*)'?\s*$",line)
        if m: out[m.group(1).strip()]=m.group(2).strip()
    return out
def fetch(repo,files,d):
    subprocess.run(['git','clone','-q','--depth','1','--filter=blob:none','--no-checkout',f'https://github.com/legalize-kr/{repo}',d],check=True)
    subprocess.run(['git','-C',d,'checkout','-q','HEAD','--']+list(files),check=True)
def main(out):
    res={'checked':datetime.date.today().isoformat(),'items':{}}
    with tempfile.TemporaryDirectory() as tmp:
        a=os.path.join(tmp,'l');fetch('legalize-kr',LAWS,a)
        for p,n in LAWS.items():
            f=front(os.path.join(a,p));res['items']['kr:'+p]={'name':n,'no':f.get('공포번호',''),'pub':f.get('공포일자',''),'eff':f.get('시행일자','')}
        b=os.path.join(tmp,'a');fetch('admrule-kr',ADM,b)
        for p,n in ADM.items():
            f=front(os.path.join(b,p));res['items']['adm:'+p]={'name':n,'no':f.get('발령번호',''),'pub':f.get('발령일자',''),'eff':f.get('시행일자','')}
    old=None
    if os.path.exists(out):
        try: old=json.load(open(out,encoding='utf-8'))
        except Exception: old=None
    if old and old.get('items')==res['items']:
        print('변경 없음'); return
    json.dump(res,open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1); print('갱신',out)
if __name__=='__main__': main(sys.argv[1] if len(sys.argv)>1 else 'disability/law-status.json')
