"""인공지능 이름 인식(문맥으로 사람 이름·주소·번호 찾기).

PC 안에서만 돌아가는 작은 한국어 개인정보 인식 모델(KoMask, KoELECTRA-small, int8 ONNX)을 쓴다.
모델 출처: ChungRyeung, korean-pii-koelectra-small-ner-komask (Apache License 2.0)
  https://huggingface.co/chungryeung/korean-pii-koelectra-small-ner-komask
  자세한 출처 표기는 assets/ner/NOTICE, 사용 허락 조건은 assets/ner/LICENSE 를 보세요.
인터넷 연결은 쓰지 않는다.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading

MAX_LEN = 256
STRIDE = 224
MIN_SCORE = 0.60

# 모델 이름표 → 이 프로그램 항목 (없는 것은 쓰지 않음)
# 번호·날짜처럼 모양이 뚜렷한 것은 규칙(정규식·검증 자리)이 더 정확하므로, 문맥이 필요한 이름·주소만 쓴다.
LABEL_TO_CAT = {
    "PERSON": "인물",  # 문맥으로 환자·보호자·의료인·제3자를 다시 고름
    "ADDRESS": "주소",
}

_JOSA_LONG = re.compile(
    r"(?:한테서|한테|에게서|에게|께서|에서|으로|로부터|부터|까지|처럼|보다|이랑|하고|님께서|님께|님이|님은|님의|님)$"
)
_JOSA_SHORT = re.compile(r"(?:은|는|이|가|을|를|의|와|과|도|만|께|씨)$")
_COMPOUND = ("남궁", "선우", "제갈", "황보", "사공", "독고", "서문")
_STRIP = " ,.;:{}<>\"'·•()[]"

_lock = threading.Lock()
_model = None
_error = ""


def model_dir() -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, "assets", "ner")


def available() -> bool:
    d = model_dir()
    if not os.path.exists(os.path.join(d, "model.onnx")):
        return False
    try:
        import onnxruntime  # noqa: F401
        import tokenizers  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return True


def last_error() -> str:
    return _error


class _Model:
    def __init__(self, threads: int):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.np = np
        d = model_dir()
        so = ort.SessionOptions()
        so.intra_op_num_threads = max(1, threads)
        so.inter_op_num_threads = 1
        so.log_severity_level = 3
        self.sess = ort.InferenceSession(os.path.join(d, "model.onnx"), sess_options=so,
                                         providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.sess.get_inputs()}
        self.tok = Tokenizer.from_file(os.path.join(d, "tokenizer.json"))
        for name, val in (("no_padding", None), ("no_truncation", None)):
            fn = getattr(self.tok, name, None)
            if fn:
                fn()
            else:  # tokenizers 1.x
                try:
                    setattr(self.tok, name.replace("no_", ""), None)
                except Exception:  # noqa: BLE001
                    pass
        self.cls = self.tok.token_to_id("[CLS]") or 2
        self.sep = self.tok.token_to_id("[SEP]") or 3
        self.pad = self.tok.token_to_id("[PAD]") or 0
        with open(os.path.join(d, "label_map.json"), encoding="utf-8") as f:
            self.id2label = {int(k): v for k, v in json.load(f).items()}

    def _run(self, wins):
        np = self.np
        L = max(len(w) for w in wins)
        ids = np.full((len(wins), L), self.pad, dtype=np.int64)
        mask = np.zeros((len(wins), L), dtype=np.int64)
        for r, w in enumerate(wins):
            ids[r, :len(w)] = w
            mask[r, :len(w)] = 1
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self.inputs:
            feed["token_type_ids"] = np.zeros_like(ids)
        out = self.sess.run(None, feed)[0]
        return [out[r, :len(wins[r])] for r in range(len(wins))]

    def spans(self, text: str):
        """→ [(모델 이름표, 시작, 끝, 점수)]"""
        np = self.np
        enc = self.tok.encode(text, add_special_tokens=False)
        ids, offs = enc.ids, enc.offsets
        n = len(ids)
        if not n:
            return []
        body = MAX_LEN - 2
        starts, wins, pos = [], [], 0
        while pos < n:
            end = min(n, pos + body)
            starts.append(pos)
            wins.append([self.cls] + ids[pos:end] + [self.sep])
            if end == n:
                break
            pos += min(STRIDE, body)
        logits = []
        for i in range(0, len(wins), 8):
            logits.extend(self._run(wins[i:i + 8]))
        merged = np.zeros((n, logits[0].shape[-1]), dtype=np.float32)
        best = np.full(n, -1, dtype=np.int32)
        for ws, wl in zip(starts, logits):
            b = wl[1:-1]
            m = b.shape[0]
            for li in range(m):  # 창 가운데에 가까운 예측을 쓴다
                gi = ws + li
                dist = min(li, m - 1 - li)
                if ws == 0 and li < body // 2:
                    dist = max(dist, body // 2)
                if ws + m == n and li > m // 2:
                    dist = max(dist, body // 2)
                if dist > best[gi]:
                    best[gi] = dist
                    merged[gi] = b[li]
        e = np.exp(merged - merged.max(axis=-1, keepdims=True))
        prob = e / e.sum(axis=-1, keepdims=True)
        pid = prob.argmax(axis=-1)
        psc = prob[np.arange(n), pid]
        out, cur = [], None
        for i in range(n):
            s, t = offs[i]
            if t <= s:
                continue
            lab = self.id2label.get(int(pid[i]), "O")
            if lab == "O":
                if cur:
                    out.append(cur)
                cur = None
                continue
            pre, et = lab.split("-", 1)
            if pre == "I" and cur and cur[0] == et and s <= cur[2] + 2:
                cur[2] = t
                cur[3].append(float(psc[i]))
            else:
                if cur:
                    out.append(cur)
                cur = [et, s, t, [float(psc[i])]]
        if cur:
            out.append(cur)
        joined = []  # 주소는 '123, 501동 1203호'처럼 끊긴 조각을 잇는다
        for sp in out:
            if joined and sp[0] == "ADDRESS" == joined[-1][0] and \
                    re.fullmatch(r"[\s,]{0,3}", text[joined[-1][2]:sp[1]]):
                joined[-1][2] = sp[2]
                joined[-1][3].extend(sp[3])
            else:
                joined.append(sp)
        return [(et, s, t, sum(sc) / len(sc)) for et, s, t, sc in joined]


def _get(threads=None):
    global _model, _error
    with _lock:
        if _model is None:
            try:
                _model = _Model(threads or max(1, min(8, (os.cpu_count() or 2))))
            except Exception as e:  # noqa: BLE001
                _error = str(e)
                _model = False
        return _model or None


def _clean(et: str, v: str) -> str:
    v = v.strip(_STRIP)
    if et == "PERSON":
        m = _JOSA_LONG.search(v)
        if m and m.start() >= 2:
            v = v[:m.start()]
        elif len(v) >= 4 and not v.startswith(_COMPOUND):
            m = _JOSA_SHORT.search(v)
            if m and m.start() >= 2:
                v = v[:m.start()]
    return v.strip(_STRIP)


def find(text: str):
    """글에서 찾은 것 → [(항목, 값, 점수, 시작)]. 모델을 못 쓰면 빈 목록."""
    if not text or not text.strip() or not available():
        return []
    m = _get()
    if not m:
        return []
    res = []
    for et, s, t, sc in m.spans(text):
        cat = LABEL_TO_CAT.get(et)
        if not cat or sc < MIN_SCORE:
            continue
        raw = text[s:t]
        if "\n" in raw or "\t" in raw:  # 줄을 넘는 값은 믿기 어렵다
            continue
        v = _clean(et, raw)
        if len(v.replace(" ", "")) < 2:
            continue
        if et == "PERSON" and not re.fullmatch(r"[가-힣]{2,4}|[가-힣](?: [가-힣]){1,3}|[A-Z][A-Za-z]+(?:[ ,]+[A-Z][A-Za-z]+){1,3}", v):
            continue
        res.append((cat, v, round(sc, 3), s))
    return res
