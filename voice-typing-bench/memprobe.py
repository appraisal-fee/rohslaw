"""메모리 사용량 재기: 프로그램이 불러오는 것마다 메모리(RSS)가 얼마나 느는지, 작은 모델로 바꾸면 어떤지."""
import os, sys, time, gc
import numpy as np
import psutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "voice-typing-pc", "app"))
P = psutil.Process()


def mb():
    return P.memory_info().rss / 1048576


def step(name, fn):
    gc.collect()
    a = mb()
    t = time.time()
    r = fn()
    gc.collect()
    print("%-34s +%6.0f MB  (지금 %6.0f MB, %.1f초)" % (name, mb() - a, mb(), time.time() - t), flush=True)
    return r


def main():
    import engine
    engine.model_dir = lambda: os.path.join(HERE, "..", "voice-typing-pc", "models")
    print("시작 %.0f MB" % mb())
    step("sherpa_onnx·numpy 불러오기", lambda: __import__("sherpa_onnx"))
    rec = step("정확: faster-whisper turbo int8", lambda: engine.load_recognizer("accurate"))
    rng = np.random.default_rng(0)
    audio = (0.05 * rng.normal(0, 1, 16000 * 6)).astype(np.float32)
    from bench import load_fleurs
    data = load_fleurs()[:10]
    clip = data[0][0].astype(np.float32)
    step("정확: 한 문장 받아쓰기 (첫 번)", lambda: engine.recognize(rec, clip))
    t = time.time()
    for a, sr, ref in data[1:6]:
        engine.recognize(rec, a.astype(np.float32))
    print("   정확: 문장당 %.1f초" % ((time.time() - t) / 5), flush=True)
    step("빠른 미리보기: zipformer", lambda: engine._zipformer(engine.model_dir()))
    step("실시간 입력: streaming zipformer", lambda: engine.live_recognizer())
    step("말끝 판정 VAD", lambda: engine.new_vad())
    step("화자 구분 모델", lambda: engine.Speakers() if hasattr(engine, "Speakers") else None)
    import medterms
    step("상병 이름 목록", lambda: medterms.diseases().count())
    step("약 이름 목록", lambda: medterms.drugs().count())
    import grammar
    step("맞춤법 낱말 목록", lambda: len(grammar._zipf()))
    print("합계 %.0f MB" % mb(), flush=True)

    # 작은 모델 비교 (따로 재기 위해 새 프로세스처럼 기준을 다시 잡는다)
    from faster_whisper import WhisperModel
    from bench import cer
    for repo in ("Systran/faster-whisper-small", "Systran/faster-whisper-medium"):
        m = step(repo + " int8", lambda: WhisperModel(repo, device="cpu", compute_type="int8", cpu_threads=4))
        err = tot = 0
        t = time.time()
        for a, sr, ref in data:
            segs, _ = m.transcribe(a.astype(np.float32), language="ko", beam_size=5, without_timestamps=True,
                                   condition_on_previous_text=False)
            e, n = cer(ref, " ".join(s.text for s in segs))
            err += e; tot += n
        print("   %s: 글자 오류율 %.1f%%, 문장당 %.1f초" % (repo, 100 * err / tot, (time.time() - t) / len(data)), flush=True)
        del m
        gc.collect()
    # 비교 기준: turbo 같은 10문장
    err = tot = 0
    for a, sr, ref in data:
        e, n = cer(ref, engine.recognize(rec, a.astype(np.float32)))
        err += e; tot += n
    print("   turbo 같은 10문장 글자 오류율 %.1f%%" % (100 * err / tot), flush=True)


if __name__ == "__main__":
    main()
