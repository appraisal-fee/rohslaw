"""빌드할 때 인식 모델을 공식 배포처(k2-fsa/sherpa-onnx 릴리스)에서 받아 models/ 에 필요한 파일만 둔다."""
import os
import shutil
import sys
import tarfile
import urllib.request

BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
SPEAKER_URL = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/"
               "3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "models")
TMP = os.path.join(HERE, "_download")

PACKS = {
    "sherpa-onnx-whisper-turbo": ("whisper-turbo", [
        "turbo-encoder.int8.onnx", "turbo-decoder.int8.onnx", "turbo-tokens.txt"]),
    # 한국어 전용 Zipformer (k2-fsa, Apache-2.0): 위스퍼보다 열 배 넘게 빠르다 ('아주 빠름'·미리보기)
    "sherpa-onnx-zipformer-korean-2024-06-24": ("zipformer-ko", [
        "encoder-epoch-99-avg-1.int8.onnx", "decoder-epoch-99-avg-1.int8.onnx", "joiner-epoch-99-avg-1.int8.onnx",
        "tokens.txt"]),
    # 실시간(스트리밍) 한국어 Zipformer (k2-fsa, Apache-2.0): 말하는 동안 낱말을 바로 내놓는다 ('실시간 입력')
    "sherpa-onnx-streaming-zipformer-korean-2024-06-16": ("zipformer-ko-live", [
        "encoder-epoch-99-avg-1.int8.onnx", "decoder-epoch-99-avg-1.int8.onnx", "joiner-epoch-99-avg-1.int8.onnx",
        "tokens.txt"]),
    "sherpa-onnx-whisper-small": ("whisper-small", [
        "small-encoder.int8.onnx", "small-decoder.int8.onnx", "small-tokens.txt", "test_wavs/0.wav"]),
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
    if "--speaker-only" in sys.argv:
        return 0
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
