"""오프라인 음성 인식: 마이크 → 말 구간 나누기 → 글자. 인터넷을 쓰지 않고 음성을 저장하지 않는다."""
import os
import queue
import threading
import time

import numpy as np
import sherpa_onnx

RATE = 16000
WINDOW = 512


def model_dir():
    import sys
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "models")


def _threads():
    return max(1, min(4, os.cpu_count() or 2))


def load_recognizer(kind, mdir=None):
    mdir = mdir or model_dir()
    if kind == "fast":
        d = os.path.join(mdir, "whisper-small")
        return sherpa_onnx.OfflineRecognizer.from_whisper(
            encoder=os.path.join(d, "small-encoder.int8.onnx"), decoder=os.path.join(d, "small-decoder.int8.onnx"),
            tokens=os.path.join(d, "small-tokens.txt"), language="ko", task="transcribe", num_threads=_threads())
    d = os.path.join(mdir, "whisper-turbo")
    return sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=os.path.join(d, "turbo-encoder.int8.onnx"), decoder=os.path.join(d, "turbo-decoder.int8.onnx"),
        tokens=os.path.join(d, "turbo-tokens.txt"), language="ko", task="transcribe", num_threads=_threads())


def new_vad(mdir=None):
    cfg = sherpa_onnx.VadModelConfig()
    cfg.silero_vad.model = os.path.join(mdir or model_dir(), "silero_vad.onnx")
    cfg.silero_vad.threshold = 0.5
    cfg.silero_vad.min_silence_duration = 0.6
    cfg.silero_vad.min_speech_duration = 0.25
    cfg.silero_vad.max_speech_duration = 20
    cfg.sample_rate = RATE
    return sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=60)


def recognize(rec, samples):
    # 앞뒤에 짧은 무음을 붙인다. 말이 뚝 끊긴 채로 넣으면 끝에 첫머리를 되풀이하는 일이 있다.
    samples = np.concatenate([np.zeros(int(RATE * 0.2), dtype=np.float32), samples,
                              np.zeros(int(RATE * 0.5), dtype=np.float32)])
    stream = rec.create_stream()
    stream.accept_waveform(RATE, samples)
    rec.decode_stream(stream)
    return stream.result.text.strip()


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


def open_mic(device, audio):
    """마이크를 열어 소리 조각을 audio 줄에 넣는다. (열린 장치, 실제 주파수)를 돌려준다."""
    import sounddevice as sd
    dev = device if device not in ("", None) else None

    def callback(indata, frames, t, status):  # noqa: ARG001
        audio.put(indata[:, 0].copy())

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
        self._pending = 0
        self._slow = 0
        threading.Thread(target=self._recognize_loop, daemon=True).start()

    # ── 엔진 ──
    def load(self, kind):
        def work():
            try:
                rec = load_recognizer(kind)
                # 첫 인식이 느리지 않도록 미리 한 번 돌려 둔다.
                recognize(rec, np.zeros(RATE // 2, dtype=np.float32))
                with self._lock:
                    self.rec, self.kind = rec, kind
                self.on_event("ready", kind)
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
    def start(self, device=None):
        if self._listening or not self.is_ready():
            return False
        audio = queue.Queue()  # 받아쓰기 한 번마다 새 줄을 써서 앞 묶음과 섞이지 않게 한다.
        try:
            self._stream, src = open_mic(device, audio)
        except Exception as e:  # noqa: BLE001
            self._stream = None
            self.on_event("mic_error", str(e))
            return False
        self._begin(audio, src)
        self.on_event("state", "listening")
        return True

    def _begin(self, audio, src):
        self._audio = audio
        self._session += 1
        self._listening = True
        threading.Thread(target=self._segment_loop, args=(src, audio, self._session), daemon=True).start()

    def stop(self):
        if not self._listening:
            return
        self._listening = False
        s, self._stream = self._stream, None
        if s is not None:
            try:
                s.stop()
                s.close()
            except Exception:  # noqa: BLE001
                pass
        self._audio.put(None)

    def _segment_loop(self, src, audio, session):
        vad = new_vad()
        buf = np.zeros(0, dtype=np.float32)
        speaking = False

        def drain():
            while not vad.empty():
                seg = np.array(vad.front.samples, dtype=np.float32)
                vad.pop()
                if len(seg) >= RATE * 0.3:
                    with self._lock:
                        self._pending += 1
                    self._segments.put(seg)

        while True:
            item = audio.get()
            if item is None:
                break
            buf = np.concatenate([buf, _resample(item, src)])
            while len(buf) >= WINDOW:
                vad.accept_waveform(buf[:WINDOW])
                buf = buf[WINDOW:]
            drain()
            now = vad.is_speech_detected()
            if now != speaking and self._listening and session == self._session:
                speaking = now
                self.on_event("state", "speech" if now else "listening")
        vad.flush()
        drain()
        with self._lock:
            idle = self._pending == 0
        if session == self._session and not self._listening:
            self.on_event("state", "idle" if idle else "busy")

    def _recognize_loop(self):
        while True:
            seg = self._segments.get()
            with self._lock:
                rec = self.rec
            text = ""
            if rec is not None:
                t = time.time()
                try:
                    text = recognize(rec, seg)
                except Exception:  # noqa: BLE001
                    text = ""
                took, dur = time.time() - t, len(seg) / RATE
                self._slow = self._slow + 1 if took > dur * 1.2 else 0
                if self._slow == 3 and self.kind == "accurate":
                    self.on_event("slow", None)
            if text:
                self.on_event("text", text)
            with self._lock:
                self._pending -= 1
                done = self._pending == 0
            if done and not self._listening:
                self.on_event("state", "idle")
