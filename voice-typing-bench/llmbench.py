"""PC 안 교정 AI 시험: 받아쓴 글(faster-whisper turbo)을 작은 언어 모델로 고쳤을 때 나아지는지 잰다.

시험 문장: ① 공개 한국어 낭독 문장(FLEURS) 40개 ② 가상 의무기록 문장 50개 (음성합성 + 진료실 잡음).
잰 것: 글자 오류율(교정 전/후), 나빠진 문장 수, 숫자·좌우·부정어가 바뀐 수, 문장당 더 걸린 시간.
"""
import asyncio, os, re, subprocess, sys, time
import numpy as np
import soundfile as sf
from bench import load_fleurs, cer, norm

HERE = os.path.dirname(os.path.abspath(__file__))
SYSTEM = (
    "너는 병원 의무기록 음성 받아쓰기의 교정기다. 의사·치과의사·간호사가 말로 적은 문장이 들어온다.\n"
    "할 일: 음성 인식이 잘못 들은 낱말(발음이 비슷한 엉뚱한 말, 틀린 의학용어·약 이름, 잘못 띄어 쓴 말)만 바로잡는다.\n"
    "지킬 것:\n- 말한 사람이 하지 않은 내용을 더하거나 빼지 않는다. 요약·말투 바꾸기·문장 다듬기를 하지 않는다.\n"
    "- 숫자·용량·좌우·부정(없음/있음)은 문맥상 명백히 잘못 들린 경우가 아니면 그대로 둔다.\n"
    "- 고칠 것이 없으면 받은 문장을 그대로 돌려준다.\n- 설명 없이 고친 문장 한 줄만 출력한다.")
VOICES = ["ko-KR-SunHiNeural", "ko-KR-InJoonNeural", "ko-KR-HyunsuMultilingualNeural"]


def synth_med():
    import edge_tts
    lines = [l.strip() for l in open(os.path.join(HERE, "med_sentences.txt"), encoding="utf-8") if l.strip()]
    rng = np.random.default_rng(7)
    out = []
    for i, text in enumerate(lines):
        mp3 = "/tmp/med%02d.mp3" % i
        wav = "/tmp/med%02d.wav" % i
        if not os.path.exists(wav):
            for attempt in range(3):
                try:
                    asyncio.run(edge_tts.Communicate(text, VOICES[i % len(VOICES)]).save(mp3))
                    break
                except Exception:
                    time.sleep(2)
            if subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp3, "-ac", "1", "-ar", "16000", wav]).returncode:
                continue
        a, _ = sf.read(wav, dtype="float32")
        # 진료실 잡음: 낮은 웅웅거림 + 흰 잡음, 신호 대 잡음비 약 20dB
        p = float(np.mean(a ** 2)) + 1e-9
        n = rng.normal(0, 1, len(a)).astype(np.float32)
        n = np.convolve(n, np.ones(40) / 40, mode="same") + 0.3 * rng.normal(0, 1, len(a)).astype(np.float32)
        n *= np.sqrt(p / (float(np.mean(n ** 2)) * 100))
        out.append((np.concatenate([np.zeros(3200, np.float32), a + n, np.zeros(3200, np.float32)]), 16000, text))
    return out


CRIT = re.compile(r"\d+(?:\.\d+)?|좌측|우측|왼쪽|오른쪽|양쪽|좌|우|없|있|음성|양성")


def crit(s):
    return sorted(CRIT.findall(s))


def find_models():
    from huggingface_hub import HfApi, hf_hub_download
    api = HfApi()
    wanted = [("Qwen/Qwen3-1.7B-GGUF", "Q8_0"), ("Qwen/Qwen3-4B-GGUF", "Q4_K_M")]
    # 카카오 Kanana 1.5 2.1B (Apache-2.0, 한국어 특화): GGUF 변환본이 있으면 쓴다
    try:
        for m in api.list_models(search="kanana-1.5-2.1b-instruct", limit=30):
            if "gguf" in m.id.lower():
                wanted.append((m.id, "Q4_K_M"))
                break
    except Exception as e:
        print("kanana 찾기 실패:", e, flush=True)
    found = []
    for repo, q in wanted:
        try:
            files = [f for f in api.list_repo_files(repo) if f.endswith(".gguf")]
            pick = [f for f in files if q.lower() in f.lower()] or [f for f in files if "q4_k_m" in f.lower()] or files
            if pick:
                found.append((repo, hf_hub_download(repo, pick[0])))
                print("모델:", repo, pick[0], "%.0f MB" % (os.path.getsize(found[-1][1]) / 1048576), flush=True)
        except Exception as e:
            print("모델 받기 실패:", repo, e, flush=True)
    return found


def correct(llm, text, prev, qwen):
    user = ("바로 앞에 적은 문장: " + prev + "\n" if prev else "") + "교정할 문장: " + text + (" /no_think" if qwen else "")
    r = llm.create_chat_completion(messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                                   temperature=0.0, max_tokens=max(64, len(text) * 3))
    out = r["choices"][0]["message"]["content"] or ""
    out = re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()
    out = out.strip().strip('"“”').splitlines()[0].strip() if out.strip() else ""
    if out.startswith("교정할 문장:"):
        out = out.split(":", 1)[1].strip()
    # 앱과 같은 안전장치: 너무 길거나 짧은 답은 버린다
    if not out or len(out) > len(text) * 1.6 + 10 or len(out) < len(text) * 0.5:
        return text, True
    return out, False


def score(pairs):
    err = tot = 0
    for ref, hyp in pairs:
        e, n = cer(ref, hyp)
        err += e; tot += n
    return 100.0 * err / tot


def main():
    from faster_whisper import WhisperModel
    sets = {"일반 낭독 40": [(a.astype(np.float32), sr, r) for a, sr, r in load_fleurs()], "의무기록 50": synth_med()}
    asr = WhisperModel("Zoont/faster-whisper-large-v3-turbo-int8-ct2", device="cpu", compute_type="int8", cpu_threads=4)
    hyps = {}
    for name, data in sets.items():
        hs = []
        for a, sr, ref in data:
            if sr != 16000:
                a = np.interp(np.linspace(0, len(a) - 1, int(len(a) * 16000 / sr)), np.arange(len(a)), a).astype(np.float32)
            if a.ndim > 1:
                a = a.mean(axis=1)
            segs, _ = asr.transcribe(a, language="ko", beam_size=5, without_timestamps=True, condition_on_previous_text=False)
            hs.append((ref, " ".join(s.text.strip() for s in segs).strip()))
        hyps[name] = hs
        print("[%s] 교정 전 글자 오류율 %.1f%%" % (name, score(hs)), flush=True)
        for ref, h in hs[:4]:
            print("    원문: %s\n    받아씀: %s" % (ref, h), flush=True)
    del asr

    from llama_cpp import Llama
    for repo, path in find_models():
        llm = Llama(model_path=path, n_ctx=2048, n_threads=4, verbose=False)
        qwen = "qwen" in repo.lower()
        correct(llm, "시험 문장입니다.", "", qwen)       # 첫 호출 데우기
        print("\n== %s (%.0f MB)" % (repo, os.path.getsize(path) / 1048576), flush=True)
        for name, hs in hyps.items():
            after, worse, better, flip, fixc, guard, times, shown = [], 0, 0, 0, 0, 0, [], []
            prev = ""
            for ref, h in hs:
                t = time.time()
                out, g = correct(llm, h, prev, qwen)
                times.append(time.time() - t)
                guard += g
                prev = out
                after.append((ref, out))
                eb, _ = cer(ref, h)
                ea, _ = cer(ref, out)
                worse += ea > eb
                better += ea < eb
                if crit(out) != crit(h) and crit(out) != crit(ref):
                    flip += 1
                    shown.append("    ⚠ 원문: %s\n      받아씀: %s\n      교정: %s" % (ref, h, out))
                if crit(h) != crit(ref) and crit(out) == crit(ref):
                    fixc += 1
                if ea != eb and len(shown) < 6 and not shown[-1:] == [None]:
                    shown.append("    %s 원문: %s\n      받아씀: %s\n      교정: %s" % ("↑" if ea < eb else "↓", ref, h, out))
            print("[%s] 오류율 %.1f%% → %.1f%% | 나아짐 %d · 나빠짐 %d | 숫자·좌우·부정어 잘못 바꿈 %d · 바로잡음 %d | "
                  "문장당 %.1f초 (최대 %.1f) | 안전장치로 버림 %d"
                  % (name, score(hs), score(after), better, worse, flip, fixc, float(np.mean(times)), max(times), guard), flush=True)
            print("\n".join(shown[:8]), flush=True)
        del llm


if __name__ == "__main__":
    main()
