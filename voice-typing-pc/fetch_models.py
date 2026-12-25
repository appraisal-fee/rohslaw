"""빌드할 때 인식 모델을 공식 배포처(k2-fsa/sherpa-onnx 릴리스)에서 받아 models/ 에 필요한 파일만 둔다."""
import os
import shutil
import sys
import tarfile
import urllib.request

BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
SPEAKER_URL = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/"
               "3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx")
GESTURE_URL = ("https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/"
               "float16/1/gesture_recognizer.task")
FACE_URL = ("https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/"
            "float16/1/blaze_face_short_range.tflite")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "models")
TMP = os.path.join(HERE, "_download")

# '정확' 인식: Whisper large-v3-turbo (OpenAI, MIT)를 CTranslate2 int8로 바꾼 것 (faster-whisper로 돌린다).
# 한국어 시험 문장 40개 비교에서 글자 오류율이 sherpa-onnx turbo 6.5% → 2.6%로 줄었다.
FW_REPO = "https://huggingface.co/Zoont/faster-whisper-large-v3-turbo-int8-ct2/resolve/main/"
FW_FILES = ["config.json", "preprocessor_config.json", "tokenizer.json", "vocabulary.json", "model.bin"]
# '가벼움' 인식 (메모리 4GB PC용): Whisper small (OpenAI, MIT)의 CTranslate2 판. 메모리 약 260MB, 문장당 3~4배 빠르다.
FW_SMALL_REPO = "https://huggingface.co/Systran/faster-whisper-small/resolve/main/"
FW_SMALL_FILES = ["config.json", "tokenizer.json", "vocabulary.txt", "model.bin"]

PACKS = {
    # 빠른 인식: SenseVoice Small (Alibaba Group, FunASR Model License v1.1 — 출처·모델 이름 표시 조건으로 사용 허락)
    # 한국어 시험 문장 12초짜리를 0.7초에 처리한다 (위스퍼 turbo는 14초).
    "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17": ("sensevoice", ["model.int8.onnx", "tokens.txt"]),
    # 한국어 전용 Zipformer (k2-fsa, Apache-2.0): 위스퍼보다 열 배 넘게 빠르다 ('아주 빠름'·미리보기)
    "sherpa-onnx-zipformer-korean-2024-06-24": ("zipformer-ko", [
        "encoder-epoch-99-avg-1.int8.onnx", "decoder-epoch-99-avg-1.int8.onnx", "joiner-epoch-99-avg-1.int8.onnx",
        "tokens.txt"]),
    # 실시간(스트리밍) 한국어 Zipformer (k2-fsa, Apache-2.0): 말하는 동안 낱말을 바로 내놓는다 ('실시간 입력')
    "sherpa-onnx-streaming-zipformer-korean-2024-06-16": ("zipformer-ko-live", [
        "encoder-epoch-99-avg-1.int8.onnx", "decoder-epoch-99-avg-1.int8.onnx", "joiner-epoch-99-avg-1.int8.onnx",
        "tokens.txt"]),
    # 자가 점검용 시험 음성 하나만 쓴다.
    "sherpa-onnx-whisper-small": ("whisper-small", ["test_wavs/0.wav"]),
}


def get(url, dest):
    if os.path.exists(dest):
        return
    print("받는 중:", url, flush=True)
    urllib.request.urlretrieve(url, dest + ".part")
    os.replace(dest + ".part", dest)


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(TMP, exist_ok=True)
    get(BASE + "silero_vad.onnx", os.path.join(OUT, "silero_vad.onnx"))
    # 화자 구분(누가 말했는지): 3D-Speaker CAM++ 목소리 특징 모델 (Apache-2.0)
    get(SPEAKER_URL, os.path.join(OUT, "speaker.onnx"))
    # 카메라 입력(손짓 명령·종이 키보드): MediaPipe Gesture Recognizer (Google, Apache-2.0)
    get(GESTURE_URL, os.path.join(OUT, "gesture_recognizer.task"))
    # 자리 비움 감지: MediaPipe 얼굴 찾기 BlazeFace (Google, Apache-2.0)
    get(FACE_URL, os.path.join(OUT, "face_detector.tflite"))
    # 내 단어 우선 인식(핫워드)용 낱말 조각 목록: Zipformer bpe.model에서 뽑아 저장소에 둔 것
    zk = os.path.join(OUT, "zipformer-ko")
    os.makedirs(zk, exist_ok=True)
    import shutil
    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "zipformer-ko-bpe.vocab"),
                os.path.join(zk, "bpe.vocab"))
    if "--speaker-only" in sys.argv:
        return 0
    fw = os.path.join(OUT, "fw-turbo")
    os.makedirs(fw, exist_ok=True)
    for f in FW_FILES:
        get(FW_REPO + f, os.path.join(fw, f))
    small = os.path.join(OUT, "fw-small")
    os.makedirs(small, exist_ok=True)
    for f in FW_SMALL_FILES:
        get(FW_SMALL_REPO + f, os.path.join(small, f))
    for pack, (name, files) in PACKS.items():
        target = os.path.join(OUT, name)
        if all(os.path.exists(os.path.join(target, os.path.basename(f))) for f in files):
            continue
        archive = os.path.join(TMP, pack + ".tar.bz2")
        get(BASE + pack + ".tar.bz2", archive)
        os.makedirs(target, exist_ok=True)
        with tarfile.open(archive, "r:bz2") as tar:
            for f in files:
                member = tar.extractfile(pack + "/" + f)
                with open(os.path.join(target, os.path.basename(f)), "wb") as out:
                    shutil.copyfileobj(member, out)
        os.remove(archive)
    print("모델 준비 완료", flush=True)


if __name__ == "__main__":
    sys.exit(main())
