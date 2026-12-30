"""윈도우 실행 파일을 만들고 zip으로 묶는다 (GitHub Actions 윈도우 빌드에서 실행)."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "dist", "VoiceTyping")
FOLDER = "말로쓰는키보드PC"
EXE = "말로쓰는키보드PC.exe"

GUIDE = """말로 쓰는 키보드 PC

단축키를 누르고 말하면, 지금 커서가 있는 자리에 글자가 들어갑니다.
음성 인식은 이 PC 안에서만 이루어지며 인터넷을 쓰지 않습니다. 음성은 저장하지 않습니다.

[지우기]
윈도우 설정 > 앱 > 설치된 앱에서 '말로 쓰는 키보드 PC'를 제거하거나, 프로그램 설정 > 정보 > 프로그램 지우기,
또는 프로그램 폴더의 '지우기.bat'을 실행합니다. 설정·문구·사전까지 지울지 고를 수 있습니다.

[시작]
1. 이 폴더를 통째로 원하는 곳(예: 바탕 화면, 문서)에 둡니다. 폴더 안의 파일을 따로 떼어 내면 실행되지 않습니다.
2. '말로쓰는키보드PC.exe'를 실행합니다. 화면 아래쪽에 작은 검은 막대가 나타납니다.
3. 막대에 '대기 중'이 보이면 준비가 끝난 것입니다. 처음에는 준비에 10~30초쯤 걸릴 수 있습니다.

[쓰는 법]
1. 글자를 넣을 프로그램(한글, 엑셀, 메신저 등)에서 커서를 원하는 자리에 둡니다.
2. Ctrl+Alt+Space 를 누르고 말합니다. 말을 잠시 멈출 때마다 글자가 들어갑니다.
3. Ctrl+Alt+Space 를 다시 누르면 끝납니다.
   짧게 말할 때는 Ctrl+Alt+Z 를 누른 채 말하고 떼면 됩니다.
4. 막대의 '문구'를 누르면 자주 쓰는 문구 버튼이 나옵니다.
5. 다른 프로그램에서 글을 마우스로 고르고 Ctrl+Alt+K 를 누르면 맞춤법을 다듬어 바꿔 넣습니다.

[말 명령] (그 말만 따로 말합니다)
고치기: "방금 거 지워", "한 단어 지워", "○○를 △△로 바꿔"
넣기: "문구 인사"(문구 단추 이름), "서식 SOAP"(서식 이름), "넣기"(확인 창·서식 창의 글 넣기)
키 누르기: "다음 칸"(Tab), "이전 칸", "엔터", "위로", "아래로 세 번", "저장"(Ctrl+S), "되돌리기" 등

[작성 모드 · 대화 모드]
막대의 '작성 모드' 단추를 누르면 '대화 모드'로 바뀝니다 (처음에는 늘 작성 모드). "대화 모드" · "작성 모드"라고 말해도 됩니다.

[진료 대화 요약] (대화 모드)
"대화 요약"이라고 말한 뒤 환자와 대화하면, 묻는 말은 빼고 답한 활력징후만 칸에 모입니다.
"요약 넣기"라고 하면 한 줄로 들어갑니다 (예: BP 120/80 mmHg, PR 80/min, BT 36.5℃, SpO2 98%).
"대화 넣기"라고 하면 '의사: … / 환자: …'처럼 화자별 대화가 들어갑니다.
설정 > 소리 > 내 목소리 '등록'을 해 두면 내 말은 '의사', 다른 목소리는 '환자'로 나눠 적습니다.

[대화 모드에서 SOAP로]
대화 모드에서 "SOAP로"라고 하면 환자가 말한 증상은 S, 활력징후는 O 칸에 채운 SOAP 서식 창이 열립니다.

[영어 의학용어] 설정 > 의학용어
'한글 발음 영어 용어 → 영어'(처음 켜짐): 어큐트 어펜디사이티스 → acute appendicitis, 뉴모니아로 → pneumonia로
'영어 섞어 말하기'(처음 꺼짐): 인식 엔진이 말마다 한국어·영어를 스스로 판단합니다.

[사전 등록]
잘못 적힌 글을 마우스로 고르고 Ctrl+Alt+R → '바뀔 말'을 적고 저장하면 다음부터 바뀝니다 (고른 글도 바로 바꿈).
설정 > 의학용어의 표 옆 '추가·수정·삭제'로 하나씩 고칠 수도 있습니다.

[상병 코드]
"상병 위장염"이라고 말하거나 막대 '문구' › '상병 찾기'에서 찾아 'K52.9 상세불명의 …' 꼴로 넣습니다.

[키보드·마우스를 쓸 때] 설정 > 소리 (처음: 모아 두기)
말하는 중에 마우스·키보드로 다른 화면을 보면, 그동안 한 말은 '모아 둔 글' 창에 쌓였다가 '넣기'를 누르면 쓰던 창에 들어갑니다.
대화 모드에서는 마우스·키보드를 써도 계속 듣습니다.

[글자 읽어 넣기] Ctrl+Alt+O · 알림 영역 메뉴 · 막대 '읽기' 단추(설정 > 막대에서 올림)
화면에서 읽을 곳을 끌어 고르면 글자를 읽어 창에 보여 줍니다. 고친 뒤 '넣기'(Ctrl+Enter)를 누르면 커서 자리에 들어갑니다.
Win+Shift+S로 잘라 둔 그림은 '붙여 넣기'(또는 창에서 Ctrl+V), 그림 파일은 '그림 열기', 웹캠은 '웹캠으로 찍기'.
'표로 읽기'를 켜면 검사 결과지처럼 칸이 있는 글을 탭으로 나눠 엑셀·표에 칸 맞춰 붙일 수 있습니다.
'의학용어·약 이름·교정 사전 적용'(처음 켜짐)은 말로 넣을 때와 같은 사전으로 읽은 글을 바로잡습니다.
같은 자리 다시 읽기 Ctrl+Alt+P: 마지막에 고른 화면 자리를 다시 읽어 확인 없이 바로 넣습니다.
윈도우에 들어 있는 글자 인식으로 PC 안에서만 읽습니다. 한국어 글자 인식이 없는 PC는 창 아래 단추로 설치합니다(관리자 권한).

[카메라 입력] 알림 영역 메뉴 › 카메라 입력 · 막대 '카메라' 단추 (웹캠 필요)
손짓 명령: 손짓을 잠깐 유지하면 실행됩니다. 처음: 손바닥 = 말하기 켜고 끄기, 엄지 위 = 줄 바꾸기,
  엄지 아래 = 방금 넣은 말 지우기, 브이 = 다시 말하기, 주먹 = 말하기 멈추기. 손짓마다 할 일과 유지 시간은 창에서 바꿉니다.
자리 비움 감지: 정한 시간 동안 사람(얼굴·손)이 안 보이면 말하기를 멈춥니다. '돌아오면 다시 켜기'도 고를 수 있습니다.
종이 문구판: '인쇄 파일 만들기'로 내 문구 12개를 큰 칸으로 인쇄하고, 웹캠이 종이를 내려다보게 두면
  손가락으로 칸을 0.7초쯤 짚을 때 그 문구가 통째로 들어갑니다. 문구를 바꾸면 다시 인쇄하세요.
종이 키보드(시험판): 인쇄한 자판 위 키를 손가락으로 0.5초쯤 짚으면 눌립니다. 빠르게 치기는 어렵습니다.
'프로그램을 켤 때 같이 시작'을 켜면 창 없이 뒤에서 돕니다. 카메라 영상은 PC 안에서만 쓰고 저장하지 않습니다.

[새 버전] 새 버전이 나오면 '지금 설치할까요?'를 묻습니다. '예'를 누르면 받아서 설치하고 다시 켜집니다 (설정·문구·사전은 그대로).
나중에 하려면 알림 영역 메뉴 › 새 버전 설치. 묻지 않게 하려면 설정 > 일반 > '새 버전 바로 설치'를 끕니다.

[안전] 설정 > 안전
숫자·좌우·부정어(없음·않음)가 들어간 글을 넣으면 막대가 노랗게 알립니다 — 저장 전에 꼭 읽어 보세요.
이 프로그램이 클립보드에 넣는 글은 윈도우 클립보드 기록(Win+V)에 남기지 않고, 복사해 준 글은 30초 뒤 지웁니다.
대화 모드는 15분이 지나면 듣기를 끕니다 (시간은 바꿀 수 있음).

[말 없으면 끄기] 설정 > 소리 (처음 1분, 끄지 않음·30초~10분)

[서식] 설정 > 서식
줄 끝이 ':'인 줄이 칸이 됩니다. 서식 창에서 칸마다 말하고 "다음 칸", 다 되면 "넣기".

[편의 기능] 설정 > 편의 기능
넣기 전 확인 창, 고친 말 배우기, 맞춤법 다듬기, 날짜·숫자 정리, 윈도우 시작 시 자동 실행, 막대 숨기기(알림 영역 아이콘), 새 버전 알림
설정 > 프로그램별: 프로그램마다 의학용어·글자 넣는 방식·줄바꿈 키를 자동으로 바꿉니다.
설정 > 소리: 음량 자동 조절, 잡음 줄이기, 말하는 중 미리보기
설정 > 옮기기: 설정 통째로 내보내기·가져오기, 공유폴더의 공용 문구·서식 파일
막대의 '기록': 오늘 말로 넣은 글 (켜 둔 경우, 프로그램을 끄면 지워짐)

[말로 문장부호 넣기]
"마침표", "쉼표", "물음표", "느낌표", "줄바꿈", "문단바꿈"

[안 될 때]
- 글자가 들어가지 않는 프로그램: 설정 > 글자 넣는 방식을 '붙여넣기'로 바꿉니다.
- 관리자 권한으로 실행된 프로그램에는 글자를 넣을 수 없습니다.
- 인식 방식: 기본 '정확'. 말하는 동안 글이 바로 보이는 '실시간 입력'이 켜져 있습니다 (설정 > 소리).
- 단축키가 듣지 않을 때: 설정에서 다른 단축키로 바꿉니다.
- 마이크가 안 잡힐 때: 설정 > 마이크에서 마이크를 고르고 '테스트'를 눌러 5초 동안 말해 봅니다.
  막대가 움직이고 인식된 글이 나오는 마이크를 고른 뒤 '저장'을 누릅니다.

막대는 끌어서 옮길 수 있고, '닫기'를 누르면 프로그램이 끝납니다.

개발자 노상엽
"""


def write_build_number():
    """새 버전 알림에 쓸 빌드 번호를 넣는다 (GitHub Actions 실행 번호 = 배포 버전 1.1.N의 N)."""
    n = int(os.environ.get("GITHUB_RUN_NUMBER") or 0)
    with open(os.path.join(HERE, "app", "_build.py"), "w", encoding="utf-8") as f:
        f.write("BUILD = %d\n" % n)


def main():
    write_build_number()
    # UI 자동화(웹 메신저에 창 안 바꾸고 넣기)용 COM 정의를 미리 만들어 exe에 넣는다.
    subprocess.call([sys.executable, "-c", "import comtypes.client as c; c.GetModule('UIAutomationCore.dll')"])
    # 질병명 목록 (건강보험심사평가원 상병마스터, 공공누리 제1유형). 받지 못해도 빌드는 계속한다.
    subprocess.call([sys.executable, os.path.join(HERE, "tools_fetch_kcd.py")])
    subprocess.check_call([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--noconsole", "--onedir",
        "--name", "VoiceTyping", "--paths", "app", "--collect-all", "sherpa_onnx",
        "--collect-all", "faster_whisper", "--collect-all", "ctranslate2", "--collect-all", "tokenizers", "--collect-all", "av",
        "--hidden-import", "pystray._win32", "--hidden-import", "capture_ui", "--hidden-import", "ocr", "--hidden-import", "camin", "--hidden-import", "camin_ui", "--hidden-import", "winuia", "--hidden-import", "btlink", "--hidden-import", "hanen", "--hidden-import", "guide", "--hidden-import", "report", "--hidden-import", "mywords", "--hidden-import", "pcsound", "--hidden-import", "stats", "--hidden-import", "acccheck", "--collect-all", "soundcard", "--collect-all", "comtypes", "--collect-all", "mediapipe", "--hidden-import", "PIL.ImageTk", "--add-data", os.path.join("app", "data") + os.pathsep + "data",
        os.path.join("app", "main.py"),
    ], cwd=HERE)
    # 음성 모델은 프로그램 옆 models 폴더에 둔다: 작은 업데이트(프로그램만)로 바꿔도 모델은 그대로 쓴다.
    import shutil
    dst = os.path.join(DIST, "models")
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    shutil.copytree(os.path.join(HERE, "models"), dst)
    if len(sys.argv) > 1 and sys.argv[1] == "--zip":
        make_zip()


def make_zip():
    """처음 설치용(모델 포함)과 업데이트용(프로그램만, 모델 빼고) 두 가지를 만든다."""
    # 전체(모델 모두) · 가벼운 설치(큰 모델 빼고, 메모리 4GB PC용) · 업데이트(위스퍼 모델 빼고)
    for out_name, with_models in (("voice-typing-pc.zip", True), ("voice-typing-pc-light.zip", "light"),
                                  ("voice-typing-pc-update.zip", False)):
        out = os.path.join(HERE, out_name)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
            z.writestr(FOLDER + "/사용법.txt", GUIDE.replace("\n", "\r\n"))
            # 지우기.bat: 폴더 안의 exe를 --uninstall로 부른다 (한글 이름을 넣지 않아 코드 페이지와 상관없이 돈다).
            z.writestr(FOLDER + "/지우기.bat", '@echo off\r\nfor %%f in ("%~dp0*.exe") do start "" "%%f" --uninstall\r\n')
            for base, _dirs, files in os.walk(DIST):
                for name in files:
                    full = os.path.join(base, name)
                    rel = os.path.relpath(full, DIST).replace(os.sep, "/")
                    if rel == "VoiceTyping.exe":
                        rel = EXE
                    # 자가 점검에만 쓰는 시험 음성은 넣지 않는다.
                    if rel.endswith("whisper-small/0.wav"):
                        continue
                    # 업데이트용에는 큰 위스퍼 모델만 뺀다 (작은 모델은 새로 생길 수 있어 함께 넣는다).
                    if not with_models and rel.startswith(("models/whisper-", "models/fw-")):
                        continue
                    if with_models == "light" and rel.startswith("models/fw-turbo/"):
                        continue
                    z.write(full, FOLDER + "/" + rel)
        print("%s 완료: %.0f MB" % (out_name, os.path.getsize(out) / 1048576), flush=True)


PACK_SKIP = ("models/whisper-", "models/fw-")     # 큰 선택 모델은 조각 업데이트에 넣지 않는다 (전체 설치로만)


def pack_of(rel):
    """파일이 들어갈 조각 이름: 프로그램 본체(core) / 라이브러리 폴더마다 / 모델 폴더마다."""
    parts = rel.split("/")
    if parts[0] == "_internal" and len(parts) > 2:
        key = "lib-" + parts[1]
    elif parts[0] == "models" and len(parts) > 2:
        key = "model-" + parts[1]
    else:
        key = "core"
    return re.sub(r"[^A-Za-z0-9_.-]", "_", key)


def pack_files():
    """조각 이름 → [(설치 폴더 안 경로, 실제 파일 경로)]. 사용법·지우기 파일은 core에 넣는다."""
    packs = {}
    for base, _dirs, files in os.walk(DIST):
        for name in files:
            full = os.path.join(base, name)
            rel = os.path.relpath(full, DIST).replace(os.sep, "/")
            if rel == "VoiceTyping.exe":
                rel = EXE
            if rel.startswith(PACK_SKIP) or rel.endswith("whisper-small/0.wav") or "/test_wavs/" in rel:
                continue
            packs.setdefault(pack_of(rel), []).append((rel, full))
    extra = os.path.join(HERE, "pack_extra")
    os.makedirs(extra, exist_ok=True)
    for name, body in (("사용법.txt", GUIDE.replace("\n", "\r\n")),
                       ("지우기.bat", '@echo off\r\nfor %%f in ("%~dp0*.exe") do start "" "%%f" --uninstall\r\n')):
        path = os.path.join(extra, name)
        with open(path, "w", encoding="utf-8-sig" if name.endswith(".txt") else "ascii", newline="") as f:
            f.write(body)
        packs["core"].append((name, path))
    return packs


def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def make_packs():
    """조각 업데이트: 프로그램을 조각으로 나누어 올리고, 무엇이 들었는지 manifest.json에 적는다.
    프로그램 안 '새 버전 설치'는 내 PC와 달라진 조각만 받는다 (보통 본체 조각 하나)."""
    sys.path.insert(0, os.path.join(HERE, "app"))
    import _build
    out = os.path.join(HERE, "packs")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    manifest = {"build": int(getattr(_build, "BUILD", 0)), "packs": {}}
    for key, items in sorted(pack_files().items()):
        items.sort()
        files = {rel: file_hash(full) for rel, full in items}
        digest = hashlib.sha256("\n".join("%s %s" % kv for kv in sorted(files.items())).encode("utf-8")).hexdigest()[:16]
        asset = "pk-%s-%s.zip" % (key, digest)
        with zipfile.ZipFile(os.path.join(out, asset), "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
            for rel, full in items:
                z.write(full, rel)
        manifest["packs"][key] = {"hash": digest, "asset": asset, "size": os.path.getsize(os.path.join(out, asset)),
                                  "files": files}
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False)
    # 전체 설치 프로그램에도 조각 상태를 넣어, 다음 업데이트가 달라진 조각만 받게 한다
    with open(os.path.join(DIST, "packs.json"), "w", encoding="utf-8") as f:
        json.dump({k: p["hash"] for k, p in manifest["packs"].items()}, f)
    total = sum(p["size"] for p in manifest["packs"].values())
    core = manifest["packs"]["core"]["size"]
    print("조각 %d개 완료: 모두 %.0f MB, 본체 조각 %.1f MB" % (len(manifest["packs"]), total / 1048576, core / 1048576), flush=True)
    return manifest


def make_update_setup(manifest):
    """작은 업데이트 전용 설치 파일: 최근 배포들과 비교해 바뀐 조각만 담는다 (이미 설치된 PC용).
    담지 않은 조각이 이 PC에서 옛것이면 설치하면서 알려 주고 멈춘다."""
    import glob
    iscc = shutil.which("ISCC") or next(iter(glob.glob(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe")), None)
    if not iscc:
        return
    build = manifest["build"]
    # 최근 배포(최대 10개)의 manifest를 받아, 그중 어느 하나와라도 다른 조각은 모두 담는다
    olds = []
    for b in range(build - 1, max(0, build - 25), -1):
        url = "https://github.com/appraisal-fee/rohslaw/releases/download/voice-typing-pc-v1.1.%d/manifest.json" % b
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "build"}), timeout=20) as r:
                olds.append((b, json.loads(r.read().decode("utf-8"))))
        except Exception:  # noqa: BLE001
            continue
        if len(olds) >= 10:
            break
    include = {"core"}
    for _b, old in olds:
        for key, p in manifest["packs"].items():
            if old["packs"].get(key, {}).get("hash") != p["hash"]:
                include.add(key)
    base = min([b for b, _o in olds] or [build])
    keep = {k: p["hash"] for k, p in manifest["packs"].items() if k not in include}
    stage = os.path.join(HERE, "update_stage")
    shutil.rmtree(stage, ignore_errors=True)
    allfiles = dict((k, v) for k, v in pack_files().items())
    for key in include:
        for rel, full in allfiles.get(key, []):
            dst = os.path.join(stage, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(full, dst)
    # 담지 않은 조각의 기대 해시: 설치하면서 이 PC의 packs.json과 맞춰 본다
    with open(os.path.join(stage, "need_packs.txt"), "w", encoding="utf-8") as f:
        for k, h in sorted(keep.items()):
            f.write("%s=%s\n" % (k, h))
    # packs.json이 없는 PC(예전 가벼운 판·zip): 담지 않은 조각의 파일을 하나하나 견줘 본다
    with open(os.path.join(stage, "need_files.txt"), "w", encoding="utf-8") as f:
        for k in sorted(keep):
            for rel, h in sorted(manifest["packs"][k]["files"].items()):
                f.write("%s|%s\n" % (rel.replace("/", "\\"), h))
    with open(os.path.join(stage, "packs.json"), "w", encoding="utf-8") as f:
        json.dump({k: p["hash"] for k, p in manifest["packs"].items()}, f)
    out = os.path.join(HERE, "update_out")
    shutil.rmtree(out, ignore_errors=True)
    guide = os.path.join(HERE, "사용법.txt")
    subprocess.check_call([iscc, "/Qp", "/DAppVersion=1.1.%d" % build, "/DSrcDir=" + stage, "/DOutDir=" + out,
                           "/DGuideFile=" + guide, "/DUpdateOnly=1", "/DBaseBuild=%d" % base,
                           os.path.join(HERE, "installer.iss")])
    exe = glob.glob(os.path.join(out, "*.exe"))[0]
    with zipfile.ZipFile(os.path.join(HERE, "voice-typing-pc-update-setup.zip"), "w", zipfile.ZIP_STORED, allowZip64=True) as z:
        z.write(exe, os.path.basename(exe))
    print("업데이트 전용 설치 파일 완료: %.0f MB (담은 조각 %s, 비교한 배포 %d개, 1.1.%d 이상에서)"
          % (os.path.getsize(exe) / 1048576, ", ".join(sorted(include)), len(olds), base), flush=True)


def make_setup():
    """Inno Setup으로 설치 프로그램을 만들고 zip으로 묶는다 (exe는 늘 zip으로 배포)."""
    import glob
    import shutil
    iscc = shutil.which("ISCC") or next(iter(glob.glob(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe")), None)
    if not iscc:
        print("Inno Setup이 없어 설치 프로그램은 건너뜁니다.", flush=True)
        return
    sys.path.insert(0, os.path.join(HERE, "app"))
    import _build
    version = "1.1.%d" % getattr(_build, "BUILD", 0)
    guide = os.path.join(HERE, "사용법.txt")
    with open(guide, "w", encoding="utf-8-sig") as f:
        f.write(GUIDE.replace("\n", "\r\n"))
    out = os.path.join(HERE, "setup_out")
    shutil.rmtree(out, ignore_errors=True)
    subprocess.check_call([iscc, "/Qp", "/DAppVersion=" + version, "/DSrcDir=" + DIST, "/DOutDir=" + out,
                           "/DGuideFile=" + guide, os.path.join(HERE, "installer.iss")])
    exe = glob.glob(os.path.join(out, "*.exe"))[0]
    with zipfile.ZipFile(os.path.join(HERE, "voice-typing-pc-setup.zip"), "w", zipfile.ZIP_STORED, allowZip64=True) as z:
        z.write(exe, os.path.basename(exe))
    print("설치 프로그램 완료: %.0f MB" % (os.path.getsize(exe) / 1048576), flush=True)
    # 전체 설치에도 지금 조각 상태를 적어 두어, 다음 업데이트가 달라진 조각만 받게 한다


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--zip-only":
        manifest = make_packs()          # packs.json을 먼저 만들어 zip(가벼운 판 포함)에도 넣는다
        make_zip()
        make_setup()
        make_update_setup(manifest)
    else:
        main()
