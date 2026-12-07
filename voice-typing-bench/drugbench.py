"""약 이름 받아쓰기 시험: 핵심 약 목록으로 가상 처방 문장을 만들고 음성합성 → 받아쓰기 → 약 이름 교정 전후를 잰다.
틀린 문장이 늘지 않는지 보려고 일반 의무기록 50문장·공개 낭독 40문장에도 교정을 걸어 바뀐 곳을 센다."""
import os, random, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "voice-typing-pc", "app")
sys.path.insert(0, APP)
sys.path.insert(0, os.path.join(HERE, "..", "voice-typing-pc"))
import llmbench as lb
from bench import load_fleurs, cer

DOSES = ["5밀리그램", "10밀리그램", "20밀리그램", "50밀리그램", "100밀리그램", "250밀리그램", "500밀리그램", "1그램", "2그램"]
TEMPL = ["{d} {dose}을 하루 한 번 처방합니다.", "{d} {dose} 하루 두 번 복용하도록 합니다.", "{d}을 계속 복용 중입니다.",
         "{d} 투여 후 증상이 호전되었습니다.", "어제부터 {d}을 드시고 있다고 합니다.", "{d} 부작용으로 중단하였습니다.",
         "{d}과 {d2}를 함께 처방합니다.", "{d} {dose} 정맥 주사하였습니다."]


def josa(word, a, b):
    o = ord(word[-1]) - 0xAC00
    return a if (0 <= o < 11172 and o % 28) else b


def make_sentences(n=160):
    core = [l.strip() for l in open(os.path.join(APP, "data", "drug_core.txt"), encoding="utf-8")
            if l.strip() and not l.startswith("#")]
    rng = random.Random(3)
    out = []
    for i in range(n):
        d, d2 = rng.sample(core, 2)
        t = rng.choice(TEMPL)
        s = t.format(d=d, d2=d2, dose=rng.choice(DOSES))
        s = s.replace(d + "을", d + josa(d, "을", "를")).replace(d + "과", d + josa(d, "과", "와"))
        s = s.replace(d2 + "를", d2 + josa(d2, "을", "를"))
        out.append((s, d, d2 if "{d2}" in t else None))
    return out


def main():
    import medterms
    import edge_tts, asyncio, subprocess, soundfile as sf
    from faster_whisper import WhisperModel
    sents = make_sentences()
    rng = np.random.default_rng(5)
    asr = WhisperModel("Zoont/faster-whisper-large-v3-turbo-int8-ct2", device="cpu", compute_type="int8", cpu_threads=4)

    def hear(a):
        segs, _ = asr.transcribe(a, language="ko", beam_size=5, without_timestamps=True, condition_on_previous_text=False)
        return " ".join(s.text.strip() for s in segs).strip()

    pack = medterms.Pack()
    print("약 이름 낱말 %d개 (핵심 %d개)" % (medterms.drugs().count(), len(medterms.drugs().core)), flush=True)
    hit_b = hit_a = total = 0
    wrong = {}
    for i, (s, d, d2) in enumerate(sents):
        mp3, wav = "/tmp/dr%03d.mp3" % i, "/tmp/dr%03d.wav" % i
        for _ in range(3):
            try:
                asyncio.run(edge_tts.Communicate(s, lb.VOICES[i % len(lb.VOICES)]).save(mp3)); break
            except Exception:
                pass
        if subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp3, "-ac", "1", "-ar", "16000", wav]).returncode:
            continue      # 음성합성이 실패한 문장은 건너뛴다
        a, _ = sf.read(wav, dtype="float32")
        p = float(np.mean(a ** 2)) + 1e-9
        n = rng.normal(0, 1, len(a)).astype(np.float32)
        n *= np.sqrt(p / (float(np.mean(n ** 2)) * 100))
        h = hear(np.concatenate([np.zeros(3200, np.float32), a + n, np.zeros(3200, np.float32)]))
        f = pack.apply(h)
        for drug in (d, d2):
            if not drug:
                continue
            total += 1
            hb, ha = drug in h.replace(" ", ""), drug in f.replace(" ", "")
            hit_b += hb; hit_a += ha
            if not ha:
                wrong.setdefault(drug, []).append(h)
            if hb != ha:
                print("  %s 원문: %s\n     받아씀: %s\n     교정: %s" % ("↑" if ha else "↓", s, h, f), flush=True)
    print("\n[약 이름 %d개] 맞게 적힌 비율: 교정 전 %.1f%% → 교정 후 %.1f%%" % (total, 100 * hit_b / total, 100 * hit_a / total), flush=True)
    print("\n교정 뒤에도 틀린 약 이름 (받아쓴 글):", flush=True)
    for drug, hs in sorted(wrong.items()):
        print("  %s ← %s" % (drug, " | ".join(hs[:2])), flush=True)

    # 해가 없는지: 다른 문장에 교정을 걸었을 때 바뀐 곳
    others = {"의무기록 50": lb.synth_med(), "일반 낭독 40": [(a.astype(np.float32), sr, r) for a, sr, r in load_fleurs()]}
    for name, data in others.items():
        changed = worse = better = 0
        for a, sr, ref in data:
            if a.ndim > 1:
                a = a.mean(axis=1)
            if sr != 16000:
                a = np.interp(np.linspace(0, len(a) - 1, int(len(a) * 16000 / sr)), np.arange(len(a)), a).astype(np.float32)
            h = hear(a)
            # 약 이름 교정과 단위 규칙만 본다 (의학 약어 규칙은 원래 글을 바꾸므로 따로)
            f = medterms.drugs().fix(h)
            f = re.sub(r"(\d)\s*(?:큐빅\s?센티미터|cmcm|씨씨|시시)(?![a-z])", r"\1cc", f)
            if f != h:
                changed += 1
                eb, ea = cer(ref, h)[0], cer(ref, f)[0]
                worse += ea > eb; better += ea < eb
                print("  %s [%s] %s → %s" % ("↓" if ea > eb else "↑" if ea < eb else "=", name, h, f), flush=True)
        print("[%s] 교정이 바꾼 문장 %d개 (나아짐 %d · 나빠짐 %d)" % (name, changed, better, worse), flush=True)


if __name__ == "__main__":
    main()
