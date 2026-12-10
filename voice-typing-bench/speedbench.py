"""속도 비교: 위스퍼가 말 길이와 상관없이 30초로 채워 계산하는 것을 말 길이에 맞추면 얼마나 빨라지고 정확도는 어떤지.
SenseVoice(한국어 지원, 한 번에 계산)도 함께 잰다. 시험 문장: FLEURS 한국어 40개 + 짧게 자른 말(2~5초)."""
import os, sys, time
import numpy as np
from bench import load_fleurs, cer

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "..", "voice-typing-pc", "models")


def run(name, fn, data):
    err = tot = 0
    t = time.time()
    for a, ref in data:
        e, n = cer(ref, fn(a))
        err += e; tot += n
    took = (time.time() - t) / len(data)
    print("%-40s 글자 오류율 %5.1f%%  문장당 %4.1f초" % (name, 100 * err / tot, took), flush=True)


def main():
    data = [(a.astype(np.float32), r) for a, sr, r in load_fleurs()]
    print("문장 %d개, 평균 %.1f초" % (len(data), np.mean([len(a) / 16000 for a, _ in data])), flush=True)
    from faster_whisper import WhisperModel
    for label, path in (("가벼움(small)", os.path.join(MODELS, "fw-small")), ("정확(turbo)", os.path.join(MODELS, "fw-turbo"))):
        m = WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=4)
        for chunk in (None, "auto"):
            def fn(a, chunk=chunk):
                kw = {}
                if chunk == "auto":
                    kw["chunk_length"] = int(min(30, max(8, np.ceil(len(a) / 16000) + 2)))
                segs, _ = m.transcribe(a, language="ko", beam_size=5, without_timestamps=True,
                                       condition_on_previous_text=False, **kw)
                return " ".join(s.text for s in segs)
            try:
                run("%s %s" % (label, "30초 채움" if chunk is None else "말 길이에 맞춤"), fn, data)
            except Exception as e:
                print("%s 말 길이 맞춤 실패: %r" % (label, e), flush=True)
            for beam in (1,):
                pass
        del m
    try:
        import sherpa_onnx
        d = os.path.join(HERE, "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17")
        r = sherpa_onnx.OfflineRecognizer.from_sense_voice(model=d + "/model.int8.onnx", tokens=d + "/tokens.txt",
                                                           language="ko", use_itn=True, num_threads=4)

        def sv(a):
            s = r.create_stream(); s.accept_waveform(16000, a); r.decode_stream(s); return s.result.text
        run("SenseVoice small int8", sv, data)
    except Exception as e:
        print("SenseVoice 실패:", repr(e), flush=True)


if __name__ == "__main__":
    main()
