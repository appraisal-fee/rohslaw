# -*- coding: utf-8 -*-
"""PC 안에서 도는 AI 엔진으로 요약하기. (인터넷을 쓰지 않는다)

엔진은 프로그램에 들어 있지 않다. 사용자가 따로 받아 'AI 엔진' 폴더에 넣은 실행 파일(llama.cpp의 llama-completion 또는 llama-cli)과
모델 파일(.gguf)을 찾아, 그 실행 파일을 불러 글을 주고 답을 받는다. 이 프로그램은 엔진을 내려받지 않는다.
"""
import os
import re
import subprocess
import tempfile

RUNNERS = ("llama-completion", "llama-cli")
SYSTEM = "너는 병원 행정 보고서를 간추리는 도우미다. 주어진 내용에 있는 사실만 쓴다. 없는 내용이나 숫자를 지어내지 않는다."
GUIDE = ("AI 엔진은 프로그램에 들어 있지 않습니다. 인터넷이 되는 PC에서 아래 두 가지를 받아 'AI 엔진' 폴더에 넣어 주세요.\n\n"
         "① 실행 파일: llama.cpp의 윈도우용 배포 묶음(이름에 win-cpu-x64가 든 zip)을 풀어, 안의 파일을 모두 넣습니다.\n"
         "    (llama-completion.exe 또는 llama-cli.exe와 dll 파일들)\n"
         "② 모델 파일: 한국어를 할 수 있는 GGUF 모델 파일(.gguf) 하나. 크기는 보통 2~5GB입니다.\n\n"
         "· 모델마다 쓰는 조건(라이선스)이 다르니 업무에 써도 되는지 확인하세요.\n"
         "· 병원 PC에 프로그램 · 파일을 들이는 절차가 있으면 먼저 따르세요.\n"
         "· 넣은 뒤에도 이 프로그램은 인터넷을 쓰지 않습니다. 글은 이 PC 밖으로 나가지 않습니다.")


def find(folders):
    """→ dict(exe, model, folder) 또는 None"""
    for folder in folders:
        if not folder or not os.path.isdir(folder):
            continue
        files = os.listdir(folder)
        exe = next((os.path.join(folder, f) for r in RUNNERS for f in files if os.path.splitext(f)[0].lower() == r and os.path.splitext(f)[1].lower() in ("", ".exe")), None)
        models = sorted((f for f in files if f.lower().endswith(".gguf")), key=lambda f: -os.path.getsize(os.path.join(folder, f)))
        if exe and models:
            return dict(exe=exe, model=os.path.join(folder, models[0]), folder=folder)
    return None


def command(eng, prompt_file, tokens=400):
    """엔진을 부르는 명령. 엔진 폴더에 '실행 명령.txt'가 있으면 그 내용을 쓴다. ({exe} {model} {prompt} 자리 표시)"""
    custom = os.path.join(eng["folder"], "실행 명령.txt")
    if os.path.exists(custom):
        import shlex
        line = open(custom, encoding="utf-8-sig").read().strip().splitlines()[0]
        return [a.format(exe=eng["exe"], model=eng["model"], prompt=prompt_file) for a in shlex.split(line, posix=os.name != "nt")]
    base = [eng["exe"], "-m", eng["model"], "-f", prompt_file, "-n", str(tokens), "--temp", "0.2", "-sys", SYSTEM]
    if "completion" in os.path.basename(eng["exe"]).lower():
        return base + ["--jinja", "--single-turn", "--no-display-prompt"]
    return base + ["-st"]


def ask(eng, prompt, timeout=300):
    fd, path = tempfile.mkstemp(suffix=".txt"); os.close(fd)
    try:
        open(path, "w", encoding="utf-8").write(prompt)
        r = subprocess.run(command(eng, path), capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL, cwd=eng["folder"],
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout.decode("utf-8", "replace")
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


MARK = "요약 시작"


def summarize(eng, title, lines, keep=4):
    """한 장의 내용을 keep줄로 간추린다. → [요약 줄…] (못 만들면 빈 목록)

    원문에 없는 숫자가 든 줄은 버린다. (지어낸 숫자를 막기 위해)
    """
    src = "\n".join(lines)
    prompt = (f"아래 [내용]을 가장 중요한 것만 골라 {keep}줄로 간추려라.\n규칙: 한 줄에 한 가지, 40자 안쪽의 개조식(~함, ~임). 각 줄은 '* '로 시작. "
              f"[내용]에 없는 사실이나 숫자는 쓰지 않는다. 다른 말은 덧붙이지 않는다. 먼저 '{MARK}'라고 쓴 뒤 줄을 적는다.\n\n[제목] {title}\n[내용]\n{src}\n")
    out = ask(eng, prompt)
    out = out.rsplit(MARK, 1)[-1]
    nums = set(re.findall(r"\d[\d,.]*", src + " " + title))
    got = []
    for l in out.splitlines():
        m = re.match(r"^\s*(?:[*•\-]|\d{1,2}[.)])\s+(.{3,120})$", l)
        if not m:
            continue
        t = m.group(1).strip().strip("*").strip()
        if all(n in nums for n in re.findall(r"\d[\d,.]*", t)) and t not in got:
            got.append(t)
    return got[:keep]
