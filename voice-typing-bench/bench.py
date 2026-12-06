"""한국어 받아쓰기 정확도 비교 (FLEURS 한국어 시험 문장, 글자 오류율 CER)."""
import io, os, re, sys, time, json, tarfile, urllib.request
import numpy as np
import soundfile as sf

N = int(os.environ.get("N", "40"))


def load_fleurs():
    from huggingface_hub import hf_hub_download
    tsv = hf_hub_download("google/fleurs", "data/ko_kr/test.tsv", repo_type="dataset")
    tgz = hf_hub_download("google/fleurs", "data/ko_kr/audio/test.tar.gz", repo_type="dataset")
    rows = {}
    for line in open(tsv, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        rows[p[1]] = p[2]          # 파일 이름 → 원문
    out = []
    with tarfile.open(tgz) as t:
        for m in t:
            name = os.path.basename(m.name)
            if name in rows and len(out) < N:
                a, sr = sf.read(io.BytesIO(t.extractfile(m).read()), dtype="float32")
                out.append((a, sr, rows[name]))
    return out


def norm(s):
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s).lower()


def cer(ref, hyp):
    r, h = norm(ref), norm(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)], max(1, len(r))


def run(name, fn, data):
    err = tot = 0
    t = time.time()
    dur = 0.0
    samples = []
    for i, (a, sr, ref) in enumerate(data):
        hyp = fn(a)
        e, n = cer(ref, hyp)
        err += e; tot += n; dur += len(a) / 16000
        if i < 3:
            samples.append("    원문: %s\n    결과: %s" % (ref, hyp))
    took = time.time() - t
    print("%-34s CER %5.1f%%  시간 %5.1f초 (말 %.0f초, 배율 %.2f)" % (name, 100 * err / tot, took, dur, took / dur), flush=True)
    print("\n".join(samples), flush=True)


def main():
    data = [(a if sr == 16000 else np.interp(np.linspace(0, len(a) - 1, int(len(a) * 16000 / sr)), np.arange(len(a)), a).astype(np.float32), 16000, ref)
            for a, sr, ref in load_fleurs()]
    data = [(a.mean(axis=1).astype(np.float32) if a.ndim > 1 else a, sr, r) for a, sr, r in data]
    print("시험 문장 %d개" % len(data), flush=True)
    only = sys.argv[1:]

    # 1) 지금 쓰는 sherpa-onnx 위스퍼 turbo (greedy)
    if not only or "sherpa" in only:
        import sherpa_onnx
        d = "sherpa-onnx-whisper-turbo"
        r = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=d + "/turbo-encoder.int8.onnx", decoder=d + "/turbo-decoder.int8.onnx",
                                                       tokens=d + "/turbo-tokens.txt", language="ko", num_threads=4)

        def sh(a):
            s = r.create_stream(); s.accept_waveform(16000, a); r.decode_stream(s); return s.result.text
        run("지금: sherpa turbo int8 greedy", sh, data)
        # 한국어 전용 Zipformer
        z = "sherpa-onnx-zipformer-korean-2024-06-24"
        rz = sherpa_onnx.OfflineRecognizer.from_transducer(encoder=z + "/encoder-epoch-99-avg-1.int8.onnx", decoder=z + "/decoder-epoch-99-avg-1.int8.onnx",
                                                           joiner=z + "/joiner-epoch-99-avg-1.int8.onnx", tokens=z + "/tokens.txt", num_threads=4)

        def zs(a):
            s = rz.create_stream(); s.accept_waveform(16000, a); rz.decode_stream(s); return s.result.text
        run("지금: 아주 빠름 zipformer", zs, data)

    from faster_whisper import WhisperModel
    prompt = "다음은 한국어 문장입니다. 맞춤법과 띄어쓰기를 지켜 적습니다."
    for repo, label in (("deepdml/faster-whisper-large-v3-turbo-ct2", "fw turbo"),
                        ("ghost613/faster-whisper-large-v3-turbo-korean", "fw turbo 한국어 미세조정"),
                        ("Systran/faster-whisper-large-v3", "fw large-v3")):
        if only and not any(o in label for o in only):
            continue
        try:
            m = WhisperModel(repo, device="cpu", compute_type="int8", cpu_threads=4)
        except Exception as e:
            print("%s 불러오기 실패: %r" % (label, e), flush=True)
            continue
        for beam, pr in ((1, None), (5, None), (5, prompt)):
            if label == "fw large-v3" and beam == 1:
                continue

            def fw(a, beam=beam, pr=pr):
                segs, _ = m.transcribe(a, language="ko", beam_size=beam, initial_prompt=pr, vad_filter=False,
                                       condition_on_previous_text=False, without_timestamps=True)
                return " ".join(s.text for s in segs)
            run("%s beam%d%s" % (label, beam, " +prompt" if pr else ""), fw, data)


if __name__ == "__main__":
    main()
