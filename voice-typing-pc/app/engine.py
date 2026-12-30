"""오프라인 음성 인식: 마이크 → 말 구간 나누기 → 글자. 인터넷을 쓰지 않고 음성을 저장하지 않는다."""
import os
import re
import queue
import threading
import time

import numpy as np
import sherpa_onnx

RATE = 16000
WINDOW = 512


def model_dir():
    """음성 모델 폴더: 프로그램 폴더의 models (작은 업데이트로 프로그램만 바꿔도 모델은 그대로),
    없으면 예전 배포처럼 프로그램 안(_internal/models)."""
    import sys
    if getattr(sys, "frozen", False):
        beside = os.path.join(os.path.dirname(sys.executable), "models")
        if os.path.isdir(beside):
            return beside
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "models")


THREAD_CAP = None     # 아껴 쓰기: 인식에 쓰는 코어 수 상한 (불러오기 전에 정한다)


def _threads():
    n = os.cpu_count() or 2
    if THREAD_CAP:
        return max(1, min(THREAD_CAP, n))     # '아껴 쓰기': 다른 프로그램이 먼저 돌도록 코어를 적게 쓴다
    # 논리 코어가 많으면 하이퍼스레딩이 섞여 있으므로 절반(실제 코어 수 가까이)만 쓴다.
    return max(1, min(8, n // 2 if n >= 8 else min(4, n)))


HOTWORDS = None      # 내 단어 우선 인식: 낱말 목록 파일 (아주 가벼움 엔진에서 쓴다, 불러오기 전에 정한다)


def _zipformer(mdir):
    d = os.path.join(mdir, "zipformer-ko")
    kw = {}
    vocab = os.path.join(d, "bpe.vocab")
    if HOTWORDS and os.path.exists(HOTWORDS) and os.path.getsize(HOTWORDS) > 0 and os.path.exists(vocab):
        # 사전에 넣은 낱말을 인식할 때부터 우대한다 (일반 문장 120개 시험: 놓친 낱말 19→40개, 다른 글은 나빠지지 않음)
        kw = {"decoding_method": "modified_beam_search", "hotwords_file": HOTWORDS, "hotwords_score": 1.5,
              "modeling_unit": "bpe", "bpe_vocab": vocab}
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=os.path.join(d, "encoder-epoch-99-avg-1.int8.onnx"), decoder=os.path.join(d, "decoder-epoch-99-avg-1.int8.onnx"),
        joiner=os.path.join(d, "joiner-epoch-99-avg-1.int8.onnx"), tokens=os.path.join(d, "tokens.txt"),
        num_threads=_threads(), **kw)


def has_live(mdir=None):
    return os.path.exists(os.path.join(mdir or model_dir(), "zipformer-ko-live", "encoder-epoch-99-avg-1.int8.onnx"))


def live_recognizer(mdir=None):
    """실시간 입력용 스트리밍 인식기 (말하는 동안 낱말을 차례로 내놓는다)."""
    d = os.path.join(mdir or model_dir(), "zipformer-ko-live")
    return sherpa_onnx.OnlineRecognizer.from_transducer(
        tokens=os.path.join(d, "tokens.txt"), encoder=os.path.join(d, "encoder-epoch-99-avg-1.int8.onnx"),
        decoder=os.path.join(d, "decoder-epoch-99-avg-1.int8.onnx"), joiner=os.path.join(d, "joiner-epoch-99-avg-1.int8.onnx"),
        num_threads=max(1, min(2, _threads())), enable_endpoint_detection=False)


def has_fastest(mdir=None):
    return os.path.exists(os.path.join(mdir or model_dir(), "zipformer-ko", "encoder-epoch-99-avg-1.int8.onnx"))


_FW_MODELS = {}


class FWRecognizer:
    """faster-whisper(CTranslate2)로 돌리는 Whisper large-v3-turbo. '정확'은 빔 5, '빠름'은 빔 1."""

    def __init__(self, path, beam, lang, threads=None):
        from faster_whisper import WhisperModel
        for other in [p for p in _FW_MODELS if p != path]:
            del _FW_MODELS[other]          # 다른 모델로 바꾸면 앞 모델 메모리를 돌려준다
        if path not in _FW_MODELS:
            _FW_MODELS[path] = WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=threads or _threads())
        self.model = _FW_MODELS[path]
        self.path = path
        self.beam = beam
        self.lang = lang or None
        self.prompt = None

    def text(self, samples):
        # 작은 모델은 같은 말을 되풀이해 적는 버릇이 있어 반복을 막는다.
        small = "small" in os.path.basename(self.path)
        segs, _info = self.model.transcribe(
            samples, language=self.lang, beam_size=self.beam, vad_filter=False, without_timestamps=True,
            condition_on_previous_text=False, temperature=[0.0, 0.2, 0.4], initial_prompt=self.prompt,
            no_repeat_ngram_size=4 if small else 0, repetition_penalty=1.1 if small else 1.0)
        return _no_repeat(" ".join(s.text.strip() for s in segs).strip())


def _no_repeat(text):
    """'…빛깔고, 여기저기…빛깔고, 여기저기…'처럼 같은 덩이가 잇달아 되풀이되면 한 번만 남긴다."""
    parts = re.split(r"(?<=[,.?!])\s+", text)
    out = []
    for p in parts:
        if out and p.strip(" ,.") and p.strip(" ,.") == out[-1].strip(" ,."):
            continue
        out.append(p)
    text = " ".join(out)
    # 쉼표 없이 되풀이되는 긴 덩이 (8글자 이상이 3번 넘게)
    return re.sub(r"(.{8,}?)(?:\s*\1){2,}", r"\1", text)


def has_fw(mdir=None):
    return os.path.exists(os.path.join(mdir or model_dir(), "fw-turbo", "model.bin"))


def has_sensevoice(mdir=None):
    return os.path.exists(os.path.join(mdir or model_dir(), "sensevoice", "model.int8.onnx"))


def load_sensevoice(mdir=None, lang="ko"):
    """SenseVoice: 한 번에 계산하는 빠른 인식 (말이 끝나면 곧바로 글을 내놓는다)."""
    d = os.path.join(mdir or model_dir(), "sensevoice")
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=os.path.join(d, "model.int8.onnx"), tokens=os.path.join(d, "tokens.txt"),
        language=lang or "auto", use_itn=True, num_threads=_threads())


def refine_kind(mdir=None):
    """'자동'에서 뒤에서 다시 들어 고칠 정확한 모델: 메모리가 넉넉하면 큰 모델, 아니면 작은 모델."""
    return resolve_kind("auto_accurate", mdir)


def has_fw_small(mdir=None):
    return os.path.exists(os.path.join(mdir or model_dir(), "fw-small", "model.bin"))


# 문장이 끝났다고 볼 끝말 (…습니다, …해요, …까?, …죠, 기록체 …함·…음·…됨·…임). '…면·…고·…서' 같은 이음말은 아니다.
_FINAL_END = set("다요까죠네야지자라함음됨임오군래대냐걸게")
_NOT_FINAL = ("면", "고", "서", "며", "만", "데", "니", "도", "러", "려", "든", "나", "아서", "어서")


def sentence_done(text):
    """미리 인식한 글이 한 문장으로 끝났는지: 문장부호로 끝나고, 그 앞 낱말이 문장을 맺는 끝말일 때만."""
    t = (text or "").rstrip()
    if not t or t[-1] not in ".?!。？！":
        return False
    if t[-1] in "?？":
        return True
    body = t.rstrip(".?!。？！ ")
    if not body:
        return False
    last = body[-1]
    if not ("가" <= last <= "힣"):
        return False           # 영어·숫자로 끝나면 확실하지 않으니 기다린다
    if any(body.endswith(n) for n in _NOT_FINAL):
        return False
    return last in _FINAL_END


def strong_pc():
    """뒤에서 큰 모델로 다시 들어 고쳐도 다른 프로그램이 버벅이지 않을 만한 PC (논리 코어 8개 이상, 메모리 8GB 이상)."""
    ram = total_ram_gb()
    return (os.cpu_count() or 2) >= 8 and (ram is None or ram >= 7.5)


def _set_priority(low):
    """뒤에서 고치는 동안에는 이 프로그램을 '보통 아래' 우선순위로 낮춰 다른 프로그램(전자의무기록 등)을 먼저 돌게 한다."""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000 if low else 0x20)   # BELOW_NORMAL / NORMAL
    except Exception:  # noqa: BLE001
        pass


def total_ram_gb():
    """이 PC의 전체 메모리(GB). 모르면 None."""
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return m.ullTotalPhys / 1024 ** 3
    except Exception:  # noqa: BLE001
        pass
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024 ** 3
    except (ValueError, OSError, AttributeError):
        return None


LIGHT_RAM_GB = 6.5     # 이보다 메모리가 적은 PC는 '자동'에서 가벼운 모델을 쓴다


LEAN_RAM_GB = 6.5      # 이보다 메모리가 적은 PC는 '자동'에서 실시간 입력 모델을 띄우지 않는다 ('가벼움'과 같게)


def resolve_kind(kind, mdir=None):
    """'자동'을 이 PC에 맞는 실제 방식으로 바꾼다."""
    if kind == "lean":
        # 가벼움(의학용어): 정확한 빠른 엔진 하나만 띄우고 실시간 입력·뒤에서 고치기·다시 듣기 모델은 띄우지 않는다
        if has_sensevoice(mdir):
            return "lean"
        kind = "tiny"
    if kind == "tiny":
        return "tiny" if has_fastest(mdir) else "sensevoice"
    if kind == "fast":
        kind = "light"           # 예전 설정 '빠름'
    if kind == "fastest":
        kind = "sensevoice" if has_sensevoice(mdir) else "fastest"   # 예전 설정 '아주 빠름'
    if kind == "auto":
        # 자동: 빠른 인식으로 바로 넣고 정확한 모델로 뒤에서 고친다 (빠른 모델이 없으면 예전처럼)
        if has_sensevoice(mdir):
            ram = total_ram_gb()
            return "lean" if (ram is not None and ram < LEAN_RAM_GB) else "auto"
        kind = "auto_accurate"
    if kind == "auto_accurate":
        ram = total_ram_gb()
        kind = "light" if (ram is not None and ram < LIGHT_RAM_GB) else "accurate"
    if kind == "accurate" and not has_fw(mdir) and has_fw_small(mdir):
        kind = "light"           # 가벼운 설치 파일 (큰 모델 없음)
    if kind == "light" and not has_fw_small(mdir) and has_fw(mdir):
        kind = "accurate"
    return kind


def load_recognizer(kind, mdir=None, lang="ko"):
    """lang='ko'이면 한국어로 고정, ''이면 말마다 언어를 스스로 판단 (영어 섞어 말하기)."""
    mdir = mdir or model_dir()
    if kind == "tiny" and has_fastest(mdir):
        return _zipformer(mdir)          # 아주 가벼움: 한국어 전용 Zipformer (메모리·CPU 가장 적게)
    if kind == "fastest" and has_fastest(mdir):
        return _zipformer(mdir)          # 한국어 전용 (영어는 한글 소리로 받은 뒤 영어 용어로 바꾼다)
    kind = resolve_kind(kind, mdir)
    if kind == "tiny" and has_fastest(mdir):
        return _zipformer(mdir)
    if kind in ("auto", "sensevoice", "lean"):
        return load_sensevoice(mdir, lang)
    if kind == "light" and has_fw_small(mdir):
        return FWRecognizer(os.path.join(mdir, "fw-small"), 5, lang)
    if kind == "accurate" and has_fw(mdir):
        return FWRecognizer(os.path.join(mdir, "fw-turbo"), 5, lang)
    # 예전 배포(sherpa-onnx 위스퍼 모델)만 있을 때
    if kind in ("fast", "fastest"):
        d = os.path.join(mdir, "whisper-small")
        return sherpa_onnx.OfflineRecognizer.from_whisper(
            encoder=os.path.join(d, "small-encoder.int8.onnx"), decoder=os.path.join(d, "small-decoder.int8.onnx"),
            tokens=os.path.join(d, "small-tokens.txt"), language=lang, task="transcribe", num_threads=_threads())
    d = os.path.join(mdir, "whisper-turbo")
    return sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=os.path.join(d, "turbo-encoder.int8.onnx"), decoder=os.path.join(d, "turbo-decoder.int8.onnx"),
        tokens=os.path.join(d, "turbo-tokens.txt"), language=lang, task="transcribe", num_threads=_threads())


class Speakers:
    """목소리 특징(화자 임베딩): 같은 사람의 말인지 견준다. 소리는 남기지 않고 숫자 192개만 쓴다."""

    def __init__(self, mdir=None):
        self.path = os.path.join(mdir or model_dir(), "speaker.onnx")
        self.ex = None
        self._lock = threading.Lock()

    def available(self):
        return os.path.exists(self.path)

    def _load(self):
        if self.ex is None:
            cfg = sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=self.path, num_threads=1)
            self.ex = sherpa_onnx.SpeakerEmbeddingExtractor(cfg)
        return self.ex

    def embed(self, samples):
        """16kHz 소리 → 길이 1로 맞춘 특징 벡터. 0.6초보다 짧으면 None."""
        x = np.asarray(samples, dtype=np.float32)
        if len(x) < RATE * 0.6 or not self.available():
            return None
        with self._lock:
            ex = self._load()
            s = ex.create_stream()
            s.accept_waveform(RATE, x)
            s.input_finished()
            if not ex.is_ready(s):
                return None
            v = np.array(ex.compute(s), dtype=np.float32)
        n = float(np.linalg.norm(v))
        return v / n if n > 0 else None


MY_VOICE_MIN = 0.40     # 내 목소리와 이만큼 닮지 않으면 다른 사람 말로 본다 (FLEURS 시험: 같은 사람 최저 0.57, 다른 사람 최대 0.38)


def similarity(a, b):
    return float(np.dot(a, b)) if a is not None and b is not None else -1.0


def new_vad(mdir=None, end_wait=0.6):
    """end_wait: 말이 끝났다고 보기까지 기다리는 쉼(초). 짧을수록 글이 빨리 들어가지만 말 중간 쉼에서 끊길 수 있다."""
    cfg = sherpa_onnx.VadModelConfig()
    cfg.silero_vad.model = os.path.join(mdir or model_dir(), "silero_vad.onnx")
    cfg.silero_vad.threshold = 0.4      # 작게 말한 낱말도 놓치지 않게 (주변 소리는 '주변 소리 거르기'가 맡는다)
    cfg.silero_vad.min_silence_duration = end_wait
    cfg.silero_vad.min_speech_duration = 0.25
    cfg.silero_vad.max_speech_duration = 20
    cfg.sample_rate = RATE
    return sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=60)


def recognize(rec, samples):
    # 앞뒤에 짧은 무음을 붙인다. 말이 뚝 끊긴 채로 넣으면 끝에 첫머리를 되풀이하는 일이 있다.
    samples = np.concatenate([np.zeros(int(RATE * 0.2), dtype=np.float32), samples,
                              np.zeros(int(RATE * 0.5), dtype=np.float32)])
    if isinstance(rec, FWRecognizer):
        return rec.text(samples)
    stream = rec.create_stream()
    stream.accept_waveform(RATE, samples)
    rec.decode_stream(stream)
    return stream.result.text.strip()


def _denoise(x):
    """잡음 줄이기: 말 구간 안에서 가장 조용한 부분을 잡음으로 보고 그만큼 덜어 낸다 (부드럽게)."""
    n, hop = 512, 256
    if len(x) < n * 4:
        return x
    win = np.hanning(n).astype(np.float32)
    frames = 1 + (len(x) - n) // hop
    idx = np.arange(n)[None, :] + hop * np.arange(frames)[:, None]
    spec = np.fft.rfft(x[idx] * win, axis=1)
    mag = np.abs(spec)
    noise = np.percentile(mag, 15, axis=0)
    gain = np.clip(1.0 - 1.3 * noise / np.maximum(mag, 1e-8), 0.2, 1.0)
    # 이웃 칸과 고르게 해서 '뽀글거리는' 소리를 줄인다.
    gain = (gain + np.roll(gain, 1, axis=0) + np.roll(gain, -1, axis=0)) / 3.0
    out = np.fft.irfft(spec * gain, n=n, axis=1) * win
    y = np.zeros(len(x), dtype=np.float32)
    norm = np.zeros(len(x), dtype=np.float32)
    for i in range(frames):
        y[i * hop:i * hop + n] += out[i]
        norm[i * hop:i * hop + n] += win * win
    keep = norm > 1e-3
    y[keep] /= norm[keep]
    y[~keep] = x[~keep]
    return y


def prepare(x, agc=True, denoise=False):
    """인식 전에 소리를 다듬는다: 직류 성분 빼기, (선택) 잡음 줄이기, 음량 자동 조절."""
    x = np.asarray(x, dtype=np.float32)
    if len(x) == 0:
        return x
    x = x - float(np.mean(x))
    if denoise:
        x = _denoise(x)
    if agc:
        rms = float(np.sqrt(np.mean(x * x)))
        peak = float(np.max(np.abs(x)))
        if rms > 1e-5 and peak > 1e-5:
            gain = min(0.1 / rms, 0.95 / peak, 12.0)
            x = x * gain
    return np.clip(x, -1.0, 1.0).astype(np.float32)


def split_speech(vad, samples, flush=True):
    """소리 전체를 말 구간들로 나눈다 (시험·자가 점검용)."""
    out = []
    for i in range(0, len(samples), WINDOW):
        chunk = samples[i:i + WINDOW]
        if len(chunk) < WINDOW:
            chunk = np.concatenate([chunk, np.zeros(WINDOW - len(chunk), dtype=np.float32)])
        vad.accept_waveform(chunk)
        while not vad.empty():
            out.append(np.array(vad.front.samples, dtype=np.float32))
            vad.pop()
    if flush:
        vad.flush()
        while not vad.empty():
            out.append(np.array(vad.front.samples, dtype=np.float32))
            vad.pop()
    return out


def _resample(x, src):
    if src == RATE or len(x) == 0:
        return x
    n = int(round(len(x) * RATE / src))
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def frame_db(x, frame=480):
    """30ms 조각마다 소리 크기(dBFS)."""
    n = len(x) // frame
    if n == 0:
        return np.zeros(0)
    f = x[:n * frame].reshape(n, frame)
    return 20 * np.log10(np.sqrt((f * f).mean(axis=1)) + 1e-9)


def calibrate(quiet, voice):
    """조용할 때 소리와 말할 때 소리로 '이보다 작으면 듣지 않을' 기준(dB)을 정한다.
    (기준, 주변 소리 dB, 목소리 dB)를 돌려준다."""
    q = frame_db(quiet)
    v = frame_db(voice)
    # 주변 소리: 옆 사람 말소리까지 넣어 잰다 (95번째 값 = 주변에서 가장 큰 축의 소리)
    noise = float(np.percentile(q, 95)) if len(q) else -60.0
    loud = v[v > noise + 6]
    talk = float(np.percentile(loud, 70)) if len(loud) >= 10 else float(np.percentile(v, 95)) if len(v) else noise
    gate = noise + 0.45 * (talk - noise)
    gate = min(gate, talk - 12.0)         # 작게 말한 낱말·말끝이 잘리지 않게
    gate = max(gate, noise + 3.0)         # 주변 목소리보다는 늘 높게
    return round(gate, 1), round(noise, 1), round(talk, 1)


class NoiseGate:
    """정한 크기(dB)보다 작은 소리는 지운다: 멀리서 들리는 말소리·주변 잡음이 받아쓰기에 들어가지 않게.
    말 첫머리가 잘리지 않도록 0.15초 늦게 내보내고, 말이 멈춰도 0.35초 동안은 열어 둔다."""
    FRAME = 480
    PRE = 8          # 30ms × 8 = 0.24초 미리 듣기
    HOLD = 17        # 30ms × 17 = 0.51초 붙잡기

    def __init__(self, db):
        self.db = db
        self.rest = np.zeros(0, dtype=np.float32)
        self.queue = []          # [조각, 열림 여부]
        self.hold = 0

    def process(self, x):
        x = np.concatenate([self.rest, x])
        n = len(x) // self.FRAME
        self.rest = x[n * self.FRAME:]
        out = []
        for i in range(n):
            f = x[i * self.FRAME:(i + 1) * self.FRAME]
            loud = 20 * np.log10(np.sqrt(float((f * f).mean())) + 1e-9) >= self.db
            if loud:
                self.hold = self.HOLD
                for item in self.queue:          # 첫머리 살리기
                    item[1] = True
            elif self.hold > 0:
                self.hold -= 1
                loud = True
            self.queue.append([f, loud])
            if len(self.queue) > self.PRE:
                g, ok = self.queue.pop(0)
                out.append(g if ok else np.zeros_like(g))
        return np.concatenate(out) if out else np.zeros(0, dtype=np.float32)


def open_mic(device, audio):
    """마이크를 열어 소리 조각을 audio 줄에 넣는다. (열린 장치, 실제 주파수)를 돌려준다."""
    import sounddevice as sd
    dev = device if device not in ("", None) else None

    put = audio if callable(audio) else audio.put

    def callback(indata, frames, t, status):  # noqa: ARG001
        put(indata[:, 0].copy())

    def start(rate):
        stream = sd.InputStream(device=dev, samplerate=rate, channels=1, dtype="float32",
                                blocksize=int(rate * 0.1), callback=callback)
        stream.start()
        return stream

    try:
        return start(RATE), RATE
    except Exception:  # noqa: BLE001  16kHz를 못 여는 장치는 기본 주파수로 열어 바꿔 쓴다.
        src = int(sd.query_devices(dev, "input")["default_samplerate"])
        return start(src), src


def resample(x, src):
    return _resample(x, src)


class Dictation:
    """받아쓰기 한 묶음을 맡는다. 결과는 on_event(kind, value)로 알린다.

    kind: ready / load_error / state(idle·listening·speech·busy) / text / mic_error / slow
    """

    def __init__(self, on_event):
        self.on_event = on_event
        self.rec = None
        self.kind = None
        self._lock = threading.Lock()
        self._audio = None
        self._session = 0
        self._segments = queue.Queue()
        self._stream = None
        self._listening = False
        self._paused = False
        self._pending = 0
        self._epoch = 0             # 'Esc로 방금 말 버리기': 이 번호가 바뀌면 그 앞의 말은 버린다
        self._discard_req = False
        self._slow = 0
        # 소리 다듬기·미리보기 설정 (화면에서 바꾼다)
        self.opts = {"agc": True, "denoise": False, "preview": True, "speaker": False}
        self.speakers = Speakers()
        self._preview_every = 1.0
        self.quick = None
        self.live_rec = None
        self._live_loading = False
        self.refiner = None       # '자동'에서 뒤에서 다시 들어 고칠 정확한 모델
        self._refine_q = queue.Queue()
        self._uid = 0
        threading.Thread(target=self._refine_loop, daemon=True).start()
        self.post = None          # 최종 글을 한 번 더 다듬는 함수 (AI 교정). 인식 스레드에서 부른다.
        # 내 단어 살리기: 받아쓴 글에서 내 단어와 비슷하게 잘못 적힌 말을 바로잡는다 (mywords.Fixer).
        # 바로 고치지 못한 곳은 가벼운 엔진이 내 단어를 우대해 다시 들어 본 뒤 뒤에서 고친다.
        self.fixer = None
        self.pcsound = None       # PC 소리 무시하기 (pcsound.Loopback)
        self._confirm_q = queue.Queue()
        self._confirm_rec = None
        self._confirmed = {}
        self.confirm_runs = 0
        threading.Thread(target=self._confirm_loop, daemon=True).start()
        threading.Thread(target=self._recognize_loop, daemon=True).start()

    # ── 엔진 ──
    def load(self, kind, lang="ko"):
        def work():
            try:
                rec = load_recognizer(kind, lang=lang)
                # 첫 인식이 느리지 않도록 미리 한 번 돌려 둔다.
                recognize(rec, np.zeros(RATE // 2, dtype=np.float32))
                # 미리보기는 늘 가벼운 한국어 모델로 돌린다: 미리보기가 본 인식을 붙잡아 글이 늦게 들어가는 일을 막는다.
                quick = rec if resolve_kind(kind) in ("auto", "sensevoice", "fastest", "tiny", "lean") else None
                # 실시간 입력이 켜져 있으면 막대 미리보기는 실시간 글로 보여 주므로 미리보기 모델을 따로 띄우지 않는다 (메모리 약 140MB 절약).
                if quick is None and has_fastest() and not self.opts.get("live"):
                    try:
                        quick = _zipformer(model_dir())
                    except Exception:  # noqa: BLE001
                        quick = None
                with self._lock:
                    self.rec, self.kind, self.quick = rec, kind, quick
                    self.refiner = None
                self.on_event("ready", kind)
                if self.opts.get("mic_warm"):
                    self._warm_mic()            # 마이크를 미리 열어 두어 누르자마자 듣는다
                refine = self.opts.get("refine", "auto")
                want = (refine == "on" or (refine == "auto" and strong_pc())) and not self.opts.get("save_cpu")
                if resolve_kind(kind) == "auto" and want:
                    # 정확한 모델은 준비가 끝난 뒤 뒤에서 불러온다 (그동안에도 빠른 인식으로 바로 쓸 수 있다).
                    try:
                        rk = refine_kind()
                        path = os.path.join(model_dir(), "fw-turbo" if rk == "accurate" else "fw-small")
                        n = _threads() - 1 if strong_pc() else 2
                        ref = FWRecognizer(path, 5, lang, threads=max(1, n))
                        with self._lock:
                            if self.kind == kind:
                                self.refiner = ref
                        self.on_event("refine_ready", rk)
                    except Exception:  # noqa: BLE001
                        pass
            except Exception as e:  # noqa: BLE001
                self.on_event("load_error", str(e))
        with self._lock:
            self.rec = None
        threading.Thread(target=work, daemon=True).start()

    def is_ready(self):
        return self.rec is not None

    def is_listening(self):
        return self._listening

    # ── 마이크 ──
    _sink = None          # 지금 소리를 받을 줄 (듣지 않을 때는 None: 미리 열어 둔 마이크 소리는 버린다)
    _src = RATE

    def _put(self, x):
        q = self._sink
        if q is not None:
            q.put(x)

    def _warm_mic(self, device=None):
        """마이크를 미리 열어 둔다 (듣지 않는 동안 소리는 버린다)."""
        if self._stream is not None:
            return
        try:
            self._stream, self._src = open_mic(device if device is not None else getattr(self, "_device", None), self._put)
        except Exception:  # noqa: BLE001
            self._stream = None

    def close_mic(self):
        s, self._stream = self._stream, None
        if s is not None:
            try:
                s.stop()
                s.close()
            except Exception:  # noqa: BLE001
                pass

    def start(self, device=None):
        if self._listening or not self.is_ready():
            return False
        audio = queue.Queue()  # 받아쓰기 한 번마다 새 줄을 써서 앞 묶음과 섞이지 않게 한다.
        if self._stream is not None and device != getattr(self, "_device", None):
            self.close_mic()                         # 마이크를 바꿨으면 새로 연다
        self._device = device
        if self._stream is None:
            try:
                self._stream, self._src = open_mic(device, self._put)
            except Exception as e:  # noqa: BLE001
                self._stream = None
                self.on_event("mic_error", str(e))
                return False
        self._sink = audio
        self._begin(audio, self._src)
        self.on_event("state", "listening")
        return True

    def _begin(self, audio, src):
        self._audio = audio
        self._session += 1
        self._listening = True
        threading.Thread(target=self._segment_loop, args=(src, audio, self._session), daemon=True).start()

    def discard(self):
        """지금 말하는 중인 말과 아직 글로 바뀌지 않은 말을 버린다 (이미 넣은 글은 그대로)."""
        with self._lock:
            self._epoch += 1
            self._discard_req = True
            busy = bool(getattr(self, "_speaking", False)) or self._pending > 0
        return busy

    def pause(self):
        """잠시 멈춤: 마이크는 열어 둔 채 소리를 버린다 (하던 말은 끝까지 글자로 바꾼다)."""
        self._paused = True

    def resume(self):
        self._paused = False

    def is_paused(self):
        return self._paused

    def stop(self):
        self._paused = False
        if not self._listening:
            return
        self._listening = False
        self._speaking = False
        self._sink = None
        if not self.opts.get("mic_warm"):
            self.close_mic()
        self._audio.put(None)

    def lean(self):
        """가벼움 방식인가 (메모리 4GB PC): 실시간 입력·다시 듣기 모델을 띄우지 않는다."""
        return resolve_kind(self.kind or "") == "lean"

    def _live_ok(self):
        return bool(self.opts.get("live")) and not self.lean()

    def _ensure_live(self):
        """실시간 입력을 켰으면 스트리밍 인식기를 뒤에서 불러 둔다."""
        if self.live_rec is not None or self._live_loading or not self._live_ok() or not has_live():
            return
        self._live_loading = True

        def work():
            try:
                self.live_rec = live_recognizer()
            except Exception:  # noqa: BLE001
                self.live_rec = None
            self._live_loading = False
        threading.Thread(target=work, daemon=True).start()

    def _segment_loop(self, src, audio, session):
        vad = new_vad(end_wait=self.opts.get("end_wait", 0.6))
        self._ensure_live()
        lrec, lstream, last_live = None, None, ""
        gate = None
        buf = np.zeros(0, dtype=np.float32)
        speaking = False
        live = []            # 말하는 중인 소리 (미리보기용)
        live_len = 0
        last_preview = 0.0
        was_paused = False

        PAD = int(RATE * 0.3)      # 말 첫머리가 잘리지 않게 말 구간 앞 0.3초를 붙인다
        # 미리 인식: 말이 멎으면(조용 0.25초) 말 끝 기다림이 다 지나기 전에 먼저 인식해 둔다.
        # 그대로 말이 끝나면 그 결과를 바로 쓰고, 다시 말하면 버린다 → 말 끝 기다림이 끝나자마자 글이 들어간다.
        spec = {"sid": 0, "ok": False, "quiet": 0, "peak": -90.0, "prefix": None}
        hist = np.zeros(0, dtype=np.float32)
        fed = 0

        def drain():
            while not vad.empty():
                seg = np.array(vad.front.samples, dtype=np.float32)
                start = vad.front.start
                vad.pop()
                # 이 말이 끝난 시각 (PC 소리와 견줄 때 쓴다): 마지막으로 받은 소리 시각에서 아직 처리 안 한 만큼 뺀다
                t_end = last_audio - len(buf) / RATE - max(0, fed - (start + len(seg))) / RATE
                lo = max(0, start - PAD)
                first = fed - len(hist)          # hist가 담고 있는 첫 표본 위치
                if start > first and lo < start:
                    a = max(lo, first) - first
                    seg = np.concatenate([hist[a:start - first], seg])
                if len(seg) >= RATE * 0.3:
                    with self._lock:
                        self._pending += 1
                    sid = spec["sid"] if spec["ok"] else 0
                    spec["ok"] = False
                    self._segments.put(("final", seg, sid, self._epoch, t_end))
                    cut("live_cut")
                else:
                    cut("live_drop")

        def cut(kind):
            # 말 한 덩이가 끝났다: 실시간 글을 여기서 끊고 다음 말을 새로 받는다.
            nonlocal last_live
            if lstream is not None:
                lrec.reset(lstream)
            if last_live or kind == "live_cut":
                self.on_event(kind, None)
            last_live = ""

        last_audio = time.time()
        lost = False
        next_try = 0.0
        while True:
            try:
                item = audio.get(timeout=1.0)
            except queue.Empty:
                # 마이크 끊김: USB 마이크가 빠지거나 무선 헤드셋이 끊기면 소리 조각이 오지 않는다.
                if not self._listening or session != self._session:
                    break
                t = time.time()
                if t - last_audio > 3.0:
                    if not lost:
                        lost = True
                        self.on_event("mic_lost", None)
                    if t >= next_try:
                        next_try = t + 3.0
                        try:
                            old = self._stream
                            if old is not None:
                                try:
                                    old.close()
                                except Exception:  # noqa: BLE001
                                    pass
                            self._stream, src = open_mic(getattr(self, "_device", None), self._put)
                            self._src = src
                            last_audio = t
                        except Exception:  # noqa: BLE001
                            self._stream = None
                continue
            if item is None:
                break
            last_audio = time.time()
            if lost:
                lost = False
                self.on_event("mic_back", None)
            if self._discard_req:
                self._discard_req = False
                vad = new_vad(end_wait=self.opts.get("end_wait", 0.6))
                buf = np.zeros(0, dtype=np.float32)
                speaking, live, live_len = False, [], 0
                self._speaking = False
                spec.update(ok=False, quiet=0, peak=-90.0)
                cut("live_drop")
                if self._listening and session == self._session:
                    self.on_event("state", "listening")
            if self._paused:
                if not was_paused:
                    was_paused = True
                    vad.flush()
                    drain()
                    vad = new_vad(end_wait=self.opts.get("end_wait", 0.6))
                    buf = np.zeros(0, dtype=np.float32)
                    hist, fed = np.zeros(0, dtype=np.float32), 0
                    speaking, live, live_len = False, [], 0
                continue
            if was_paused:
                was_paused = False
                if session == self._session and self._listening:
                    self.on_event("state", "listening")
            piece = _resample(item, src)
            # 주변 소리 거르기: 기준보다 작은 소리는 지운다.
            gate_db = self.opts.get("gate_db")
            if gate_db is not None:
                if gate is None or gate.db != gate_db:
                    gate = NoiseGate(gate_db)
                piece = gate.process(piece)
                if not len(piece):
                    continue
            # 실시간 입력: 들어온 소리를 스트리밍 인식기에 바로 넣고, 낱말이 늘면 알린다.
            if self._live_ok():
                if lstream is None and self.live_rec is not None:
                    lrec = self.live_rec
                    lstream = lrec.create_stream()
                elif lstream is None:
                    self._ensure_live()
            elif lstream is not None:
                lrec, lstream, last_live = None, None, ""
            if lstream is not None:
                lstream.accept_waveform(RATE, piece)
                while lrec.is_ready(lstream):
                    lrec.decode_stream(lstream)
                txt = lrec.get_result(lstream).strip()
                if txt and txt != last_live and session == self._session and self._listening:
                    last_live = txt
                    self.on_event("live", txt)
            buf = np.concatenate([buf, piece])
            if speaking:
                live.append(piece)
                live_len += len(piece)
            while len(buf) >= WINDOW:
                vad.accept_waveform(buf[:WINDOW])
                hist = np.concatenate([hist, buf[:WINDOW]])[-RATE * 3:]
                fed += WINDOW
                buf = buf[WINDOW:]
            drain()
            now = vad.is_speech_detected()
            if now != speaking and self._listening and session == self._session:
                speaking = now
                self._speaking = now
                live, live_len = ([piece], len(piece)) if now else ([], 0)
                if now:
                    # 말 첫머리 0.6초: 이번 조각(live 첫 조각)은 빼고 그 앞까지만 (같은 소리가 두 번 들어가지 않게)
                    before = hist[:-len(piece)] if len(hist) > len(piece) else np.zeros(0, dtype=np.float32)
                    spec.update(ok=False, quiet=0, peak=-90.0, prefix=before[-int(RATE * 0.6):].copy())
                self.on_event("state", "speech" if now else "listening")
            if speaking and self.opts.get("early", True) and len(piece):
                db = 10 * np.log10(float(np.mean(piece * piece)) + 1e-10)
                spec["peak"] = max(spec["peak"], db)
                if db < max(-50.0, spec["peak"] - 18.0):
                    spec["quiet"] += len(piece)
                else:
                    spec["quiet"] = 0
                    spec["ok"] = False          # 다시 말하기 시작: 미리 인식한 것은 버린다
                # 미리 인식한 글이 문장부호(. ? !)로 끝나면 문장이 끝난 것: 0.4초만 조용해도 바로 넣는다
                # (말 중간의 쉼은 문장부호가 없으므로 말 끝 기다림을 다 채운다 → 문장이 끊기지 않는다)
                de = getattr(self, "_spec_done", None)
                if (spec["ok"] and de and de[0] == spec["sid"] and de[1] and sentence_done(de[1])
                        and spec["quiet"] >= RATE * min(0.4, self.opts.get("end_wait", 0.7))):
                    vad.flush()
                    drain()
                    # 남은 소리 조각이 따로 글이 되지 않게 말 찾기를 새로 시작한다
                    vad = new_vad(end_wait=self.opts.get("end_wait", 0.6))
                    buf = np.zeros(0, dtype=np.float32)
                    speaking, live, live_len = False, [], 0
                    self._speaking = False
                    spec.update(ok=False, quiet=0, peak=-90.0)
                    if self._listening and session == self._session:
                        self.on_event("state", "listening")
                    continue
                if (spec["quiet"] >= RATE * 0.25 and not spec["ok"] and live_len >= RATE * 0.4
                        and self._pending == 0 and self._segments.empty()):
                    self._spec_seq = getattr(self, "_spec_seq", 0) + 1
                    spec["sid"], spec["ok"] = self._spec_seq, True
                    pre = spec["prefix"] if spec["prefix"] is not None else np.zeros(0, dtype=np.float32)
                    self._segments.put(("spec", session, spec["sid"], np.concatenate([pre] + live)))
            # 말하는 중 미리보기: 인식기가 놀고 있을 때만 지금까지의 말을 한 번 돌려 본다.
            t = time.time()
            if (speaking and self.opts.get("preview") and live_len >= RATE and t - last_preview >= self._preview_every
                    and self._pending == 0 and self._segments.empty()):
                last_preview = t
                self._segments.put(("preview", session, np.concatenate(live)[-RATE * 15:]))
        vad.flush()
        drain()
        with self._lock:
            idle = self._pending == 0
        if session == self._session and not self._listening:
            self.on_event("state", "idle" if idle else "busy")

    def _refine_loop(self):
        """빠른 인식으로 넣은 글을 정확한 모델로 다시 들어 본다. 밀리면 오래된 것은 건너뛴다."""
        while True:
            job = self._refine_q.get()
            while self._refine_q.qsize() > 2:
                job = self._refine_q.get()          # 너무 밀리면 최근 것만 고친다
            uid, seg, refiner = job
            waited = 0.0
            while getattr(self, "_speaking", False) and waited < 15.0:   # 말하는 동안은 빠른 인식에 자리를 비켜 준다
                time.sleep(0.2)
                waited += 0.2
            _set_priority(True)
            try:
                text = recognize(refiner, prepare(seg, self.opts.get("agc", True), self.opts.get("denoise", False)))
            except Exception:  # noqa: BLE001
                continue
            finally:
                _set_priority(False)
            if text:
                text = self._apply_mine(uid, text)
                self.on_event("refine", (uid, text))

    def _apply_mine(self, uid, text):
        """뒤에서 다시 들은 글에도 내 단어 고침을 똑같이 적용한다."""
        fixer = self.fixer
        if fixer is None:
            return text
        try:
            for a, b in self._confirmed.get(uid, ()):
                text = text.replace(a, b)
            return fixer.fix(text)[0]
        except Exception:  # noqa: BLE001
            return text

    def _confirm_loop(self):
        """내 단어와 비슷한 말이 있는데 확신이 없을 때: 그 덩이를 가벼운 엔진이 내 단어를 우대해 다시 듣는다 (약 0.5초)."""
        while True:
            uid, seg, text = self._confirm_q.get()
            while self._confirm_q.qsize() > 3:
                uid, seg, text = self._confirm_q.get()
            fixer = self.fixer
            if fixer is None:
                continue
            waited = 0.0
            while getattr(self, "_speaking", False) and waited < 10.0:
                time.sleep(0.2)
                waited += 0.2
            try:
                if self._confirm_rec is None:
                    d = os.path.join(model_dir(), "zipformer-ko")
                    empty = os.path.join(d, "bpe.vocab")
                    hw = os.path.join(os.environ.get("TEMP") or os.path.dirname(os.path.abspath(__file__)), "malo_hot_empty.txt")
                    open(hw, "w").close()
                    self._confirm_rec = sherpa_onnx.OfflineRecognizer.from_transducer(
                        encoder=os.path.join(d, "encoder-epoch-99-avg-1.int8.onnx"),
                        decoder=os.path.join(d, "decoder-epoch-99-avg-1.int8.onnx"),
                        joiner=os.path.join(d, "joiner-epoch-99-avg-1.int8.onnx"), tokens=os.path.join(d, "tokens.txt"),
                        num_threads=min(2, _threads()), decoding_method="modified_beam_search", hotwords_file=hw,
                        hotwords_score=1.5, modeling_unit="bpe", bpe_vocab=empty)
                words = [w for w in fixer.hotwords() if "/" not in w][:400]
                x = prepare(seg, self.opts.get("agc", True), self.opts.get("denoise", False))
                x = np.concatenate([np.zeros(int(RATE * 0.2), dtype=np.float32), x, np.zeros(int(RATE * 0.5), dtype=np.float32)])
                _set_priority(True)
                try:
                    st = self._confirm_rec.create_stream("/".join(words))
                    st.accept_waveform(RATE, x)
                    self._confirm_rec.decode_stream(st)
                    heard = st.result.text
                finally:
                    _set_priority(False)
                self.confirm_runs += 1
                new, ch = fixer.fix(text, confirm=heard)
                if ch:
                    self._confirmed[uid] = ch
                    if len(self._confirmed) > 200:
                        self._confirmed.pop(next(iter(self._confirmed)))
                    self.on_event("refine", (uid, new))
            except Exception:  # noqa: BLE001
                continue

    def _recognize_loop(self):
        while True:
            seg = self._segments.get()
            with self._lock:
                rec = self.rec
                quick = getattr(self, "quick", None)
            sid = 0
            if isinstance(seg, tuple) and seg[0] == "spec":
                _k, session, sid, audio = seg
                if rec is None or session != self._session:
                    continue
                try:
                    txt = recognize(rec, prepare(audio, self.opts.get("agc", True), self.opts.get("denoise", False)))
                except Exception:  # noqa: BLE001
                    txt = None
                self._spec_done = (sid, txt)
                continue
            epoch = self._epoch
            t_end = None
            if isinstance(seg, tuple) and seg[0] == "final":
                _k, seg, sid, epoch, t_end = seg if len(seg) == 5 else (seg + (None,))
            if isinstance(seg, tuple):
                # 무거운 모델만 있을 때 미리보기는 하지 않는다 (본 인식이 늦어진다).
                rec = quick
                _kind, session, audio = seg
                if rec is None or not self._segments.empty() or session != self._session or not self._listening:
                    continue
                t = time.time()
                try:
                    text = recognize(rec, prepare(audio, self.opts.get("agc", True), self.opts.get("denoise", False)))
                except Exception:  # noqa: BLE001
                    text = ""
                took = time.time() - t
                # 미리보기가 느린 PC에서는 덜 자주 돌린다.
                self._preview_every = min(6.0, max(0.8, took * 3.0))
                if text and session == self._session and self._listening:
                    self.on_event("preview", text)
                continue
            text = ""
            mine = self.opts.get("my_voice")
            if (epoch == self._epoch and mine is not None and self.opts.get("my_voice_only")
                    and isinstance(seg, np.ndarray) and len(seg) >= RATE * 1.2):
                try:
                    sim = similarity(self.speakers.embed(seg), mine)
                except Exception:  # noqa: BLE001
                    sim = 1.0
                if -1.0 < sim < MY_VOICE_MIN:          # 다른 사람 목소리: 넣지 않는다
                    self.on_event("other_voice", round(sim, 2))
                    epoch = -1
            pcs = self.pcsound
            if epoch == self._epoch and pcs is not None and t_end is not None and self.opts.get("pc_sound", True):
                try:
                    echo, sim = pcs.is_echo(seg, RATE, t_end)
                except Exception:  # noqa: BLE001
                    echo, sim = False, 0.0
                if echo:                               # 스피커로 나간 PC 소리가 마이크에 들어온 것: 넣지 않는다
                    self.on_event("pc_sound", sim)
                    epoch = -1
            if epoch != self._epoch:            # Esc로 버린 말: 글로 바꾸지 않는다
                self.on_event("seg_done", None)
                with self._lock:
                    self._pending -= 1
                    done = self._pending == 0
                if done and not self._listening:
                    self.on_event("state", "idle")
                continue
            done_early = getattr(self, "_spec_done", None)
            if sid and done_early and done_early[0] == sid and done_early[1] is not None:
                text = done_early[1]                 # 미리 인식해 둔 글을 바로 쓴다
                self._spec_done = None
                self.early_hits = getattr(self, "early_hits", 0) + 1
            elif rec is not None:
                t = time.time()
                try:
                    text = recognize(rec, prepare(seg, self.opts.get("agc", True), self.opts.get("denoise", False)))
                except Exception:  # noqa: BLE001
                    text = ""
                took, dur = time.time() - t, len(seg) / RATE
                self._slow = self._slow + 1 if took > dur * 1.2 else 0
                if self._slow == 3 and self.kind in ("accurate", "fast"):
                    self.on_event("slow", None)
            want_confirm = False
            fixer = self.fixer
            if text and fixer is not None:
                try:
                    text, ch = fixer.fix(text)
                    if ch:
                        self.on_event("myfix", ch)
                    want_confirm = (bool(self.opts.get("confirm")) and not self.opts.get("save_cpu")
                                    and resolve_kind(self.kind or "") not in ("tiny", "lean") and has_fastest()
                                    and isinstance(seg, np.ndarray) and fixer.needs_confirm(text))
                except Exception:  # noqa: BLE001
                    want_confirm = False
            if text and self.post is not None:
                try:
                    text = self.post(text) or text
                except Exception:  # noqa: BLE001
                    pass
            if text and self.opts.get("speaker"):
                try:
                    self.on_event("speaker", self.speakers.embed(seg))   # 바로 뒤의 글이 누구 말인지
                except Exception:  # noqa: BLE001
                    self.on_event("speaker", None)
            if text:
                with self._lock:
                    refiner = self.refiner
                if refiner is not None or want_confirm:
                    self._uid += 1
                    self.on_event("seg_id", self._uid)      # 바로 뒤의 글이 몇 번째 덩이인지 (뒤에서 고칠 때 찾으려고)
                    if want_confirm:
                        self._confirm_q.put((self._uid, seg, text))
                    if refiner is not None:
                        self._refine_q.put((self._uid, seg, refiner))
                if isinstance(seg, np.ndarray):
                    self.on_event("spoke", round(len(seg) / RATE, 1))     # 말로 쓴 양: 말한 시간
                self.on_event("text", text)
            self.on_event("seg_done", None)     # 실시간 입력: 이 덩이의 최종 글 처리가 끝났다
            with self._lock:
                self._pending -= 1
                done = self._pending == 0
            if done and not self._listening:
                self.on_event("state", "idle")
