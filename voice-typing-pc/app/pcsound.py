"""PC에서 나는 소리 무시하기.

스피커로 나가는 소리(동영상·화상회의·음악)를 함께 듣고, 마이크로 들어온 말이 그 소리와 같은 흐름이면 넣지 않는다.
소리 자체는 저장하지 않고 10ms마다 크기(dB)만 잠깐 기억한다 (최근 40초).
"""
import threading
import time
from collections import deque

import numpy as np

FRAME = 0.01            # 10ms
QUIET_DB = -55.0        # 스피커 소리가 이보다 작으면 비교하지 않는다
ECHO_MIN = 0.64         # 이보다 크게 닮으면 PC 소리로 본다 (시험: PC 소리 91% 거름, 내 말+PC 소리 3% 잘못 거름, 내 말만 0%)


BANDS = 16
_EDGES = None


def bands(x, rate):
    """10ms마다 16개 높낮이 칸의 소리 크기 (dB) — 말소리의 '무늬'. (칸 수, 16)"""
    global _EDGES
    if rate != 16000:
        step = rate // 16000
        k = len(x) // step
        x = x[:k * step].reshape(k, step).mean(axis=1)
    n, hop = 320, 160
    k = (len(x) - n) // hop + 1
    if k <= 0:
        return np.zeros((0, BANDS), dtype=np.float32)
    idx = np.arange(n)[None, :] + hop * np.arange(k)[:, None]
    f = x[idx].astype(np.float32) * np.hanning(n).astype(np.float32)
    p = np.abs(np.fft.rfft(f, axis=1)) ** 2
    if _EDGES is None:
        hz = np.geomspace(200, 4000, BANDS + 1)
        _EDGES = np.clip((hz / 16000 * n).astype(int), 1, n // 2)
    out = np.stack([p[:, _EDGES[i]:max(_EDGES[i] + 1, _EDGES[i + 1])].sum(axis=1) for i in range(BANDS)], axis=1)
    return (10.0 * np.log10(out + 1e-10)).astype(np.float32)


def similarity(mic, spk, max_lag=60):
    """두 소리 무늬가 얼마나 닮았는지 (-1~1). spk는 mic보다 max_lag 칸(0.6초) 앞에서 시작하고 0.2초 더 길다.
    스피커 소리가 마이크로 들어오기까지의 지연과 두 장치의 시각 차이를 감안해 -0.2~+0.6초 어긋남을 찾아본다."""
    best = -1.0
    n = len(mic)
    if n < 40 or len(spk) < n:
        return best
    loud = mic.max(axis=1) > (mic.max() - 45)          # 마이크가 조용한 칸은 빼고 견준다
    m = mic - mic.mean(axis=0)
    for lag in range(-20, max_lag + 1):
        a = max_lag - lag
        if a < 0 or a + n > len(spk):
            continue
        s = spk[a:a + n]
        s = s - s.mean(axis=0)
        mm, ss = m[loud], s[loud]
        c = float(np.sum(mm * ss) / (np.sqrt(np.sum(mm * mm) * np.sum(ss * ss)) + 1e-6))
        best = max(best, c)
    return best


class Loopback:
    """스피커로 나가는 소리 크기를 듣는다. 열 수 없으면 ok=False (그때는 아무것도 거르지 않는다)."""

    def __init__(self):
        self.ok = False
        self.err = ""
        self._frames = deque(maxlen=4000)        # (시각, 16칸 dB)
        self._gen = 0
        self._running = False

    def start(self):
        if self._running:
            return
        self._running = True
        self._gen += 1
        threading.Thread(target=self._run, args=(self._gen,), daemon=True).start()

    def stop(self):
        self._running = False
        self._gen += 1
        self.ok = False

    def _run(self, gen):
        try:
            import soundcard as sc
            spk = sc.default_speaker()
            mic = sc.get_microphone(id=str(spk.name), include_loopback=True)
            rate = 48000
            tail = np.zeros(0, dtype=np.float32)
            with mic.recorder(samplerate=rate, channels=1, blocksize=rate // 50) as rec:
                self.ok = True
                while gen == self._gen:
                    data = rec.record(numframes=rate // 20)          # 50ms
                    now = time.time()
                    x = data[:, 0] if data.ndim > 1 else data
                    tail = np.concatenate([tail, x.astype(np.float32)])
                    b = bands(tail, rate)
                    k = len(b)
                    if k:
                        tail = tail[k * int(rate * FRAME):]
                        for i in range(k):
                            self._frames.append((now - (k - 1 - i) * FRAME, b[i]))
        except Exception as e:  # noqa: BLE001
            self.err = str(e)
            if gen == self._gen:
                self.ok = False
                self._running = False

    def window(self, t0, t1):
        """t0~t1 동안의 스피커 소리 무늬 (10ms 칸). 소리가 오지 않은 칸은 아주 작은 값."""
        n = max(0, int(round((t1 - t0) / FRAME)))
        out = np.full((n, BANDS), -100.0, dtype=np.float32)
        for t, v in list(self._frames):
            if t0 <= t < t1:
                i = int((t - t0) / FRAME)
                if 0 <= i < n:
                    out[i] = v
        return out

    def is_echo(self, seg, rate, t_end):
        """마이크 말 한 덩이(seg, 끝 시각 t_end)가 PC 소리인지. (맞는지, 닮은 정도)"""
        if not self.ok or seg is None or len(seg) < rate * 0.4:
            return False, 0.0
        mic = bands(seg, rate)
        dur = len(mic) * FRAME
        spk = self.window(t_end - dur - 60 * FRAME, t_end + 20 * FRAME)
        if len(spk) == 0 or np.percentile(spk.max(axis=1), 80) < QUIET_DB + 10:
            return False, 0.0                         # 그동안 PC에서 소리가 거의 나지 않았다
        sim = similarity(mic, spk)
        return sim >= ECHO_MIN, round(sim, 2)
