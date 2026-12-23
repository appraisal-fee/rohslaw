"""카메라 입력: 웹캠으로 손짓 명령을 알아보거나, 종이 키보드 위 손가락을 따라가 키를 누른다.

손 알아보기: MediaPipe Gesture Recognizer (Google, Apache-2.0). PC 안에서만 돌고 영상은 저장하지 않는다.
"""
import os
import threading
import time

import numpy as np

# ── 손짓 명령 ──
# 모델이 알아보는 손짓 → (보여 줄 이름, 기본 명령). 손짓마다 할 일은 설정에서 바꿀 수 있다.
GESTURES = {
    "Open_Palm": ("손바닥 펴기 ✋", "listen"),
    "Thumb_Up": ("엄지 위 👍", "enter"),
    "Thumb_Down": ("엄지 아래 👎", "undo"),
    "Victory": ("브이 ✌", "redo"),
    "Closed_Fist": ("주먹 ✊", "stop"),
    "Pointing_Up": ("검지 위 ☝", "none"),
    "ILoveYou": ("엄지·검지·새끼 펴기 🤟", "none"),
}
COMMAND_NAMES = {"none": "쓰지 않음", "listen": "말하기 켜고 끄기", "stop": "말하기 멈추기",
                 "enter": "줄 바꾸기 (Enter)", "tab": "다음 칸 (Tab)", "undo": "방금 넣은 말 지우기",
                 "redo": "다시 말하기", "capture": "글자 읽어 넣기 (화면에서 고르기)", "recapture": "같은 자리 다시 읽기",
                 "phrases": "문구 창 열고 닫기"}
HOLD = 0.6        # 같은 손짓을 이만큼 유지해야 명령으로 본다 (초, 설정에서 바꿈)
COOLDOWN = 1.5    # 명령 뒤 잠깐 쉰다 (같은 명령이 거듭 나가지 않게)


def gesture_map(cfg_map):
    m = {k: v[1] for k, v in GESTURES.items()}
    for k, v in (cfg_map or {}).items():
        if k in m and v in COMMAND_NAMES:
            m[k] = v
    return m


FACE_URL_NAME = "face_detector.tflite"


def face_model_path():
    import engine
    return os.path.join(engine.model_dir(), FACE_URL_NAME)


def new_face_detector():
    from mediapipe.tasks.python import BaseOptions, vision
    with open(face_model_path(), "rb") as f:
        data = f.read()
    opts = vision.FaceDetectorOptions(base_options=BaseOptions(model_asset_buffer=data),
                                      running_mode=vision.RunningMode.IMAGE, min_detection_confidence=0.5)
    return vision.FaceDetector.create_from_options(opts)


def has_face(det, rgb):
    import mediapipe as mp
    img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
    return bool(det.detect(img).detections)


def model_path():
    import engine
    return os.path.join(engine.model_dir(), "gesture_recognizer.task")


def has_model():
    return os.path.exists(model_path())


def new_recognizer(video=True):
    from mediapipe.tasks.python import BaseOptions, vision
    with open(model_path(), "rb") as f:
        data = f.read()      # 경로에 한글이 있어도 되도록 내용을 직접 넘긴다
    opts = vision.GestureRecognizerOptions(
        base_options=BaseOptions(model_asset_buffer=data),
        running_mode=vision.RunningMode.VIDEO if video else vision.RunningMode.IMAGE,
        num_hands=1, min_hand_detection_confidence=0.5, min_tracking_confidence=0.5)
    return vision.GestureRecognizer.create_from_options(opts)


def recognize_image(rec, rgb, ts_ms=None):
    """RGB 배열 한 장 → (손짓 이름, 점수, 손 마디 21개 [(x, y) 0~1])"""
    import mediapipe as mp
    img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
    res = rec.recognize_for_video(img, int(ts_ms)) if ts_ms is not None else rec.recognize(img)
    name, score, pts = "", 0.0, None
    if res.gestures and res.gestures[0]:
        g = res.gestures[0][0]
        name, score = g.category_name, g.score
    if res.hand_landmarks:
        pts = [(p.x, p.y) for p in res.hand_landmarks[0]]
    return name, score, pts


class GestureGate:
    """손짓이 hold초 동안 이어지면 그 손짓에 정한 명령 하나를 내보낸다."""

    def __init__(self, mapping=None, hold=HOLD):
        self.map = mapping or gesture_map(None)
        self.hold = hold
        self.cur, self.since, self.quiet_until = "", 0.0, 0.0

    def feed(self, name, now):
        if self.map.get(name, "none") == "none":
            self.cur = ""
            return None
        if name != self.cur:
            self.cur, self.since = name, now
            return None
        if now < self.quiet_until or now - self.since < self.hold:
            return None
        self.quiet_until = now + COOLDOWN
        self.since = now + 99   # 손을 바꿨다가 다시 보일 때까지 거듭 내보내지 않는다
        return self.map[name]


# ── 종이 키보드 ──
# 종이 위 키 배치 (종이 너비·높이를 1로 본 좌표). 글자 키는 영어 자리에 한글 자모를 함께 적는다:
# 윈도우 한글 입력기가 한글 상태면 Q 자리 키가 'ㅂ'으로 들어가 글자가 조합된다.
SHEET_W, SHEET_H = 2970, 2100     # A4 가로, 0.1mm 단위
MARGIN = 230                      # 모서리 표식 자리
ROWS = [
    [("1", 0x31), ("2", 0x32), ("3", 0x33), ("4", 0x34), ("5", 0x35), ("6", 0x36), ("7", 0x37), ("8", 0x38),
     ("9", 0x39), ("0", 0x30), ("⌫", 0x08, 1.5)],
    [("Q ㅂ", 0x51), ("W ㅈ", 0x57), ("E ㄷ", 0x45), ("R ㄱ", 0x52), ("T ㅅ", 0x54), ("Y ㅛ", 0x59), ("U ㅕ", 0x55),
     ("I ㅑ", 0x49), ("O ㅐ", 0x4F), ("P ㅔ", 0x50), (".", 0xBE, 1.5)],
    [("A ㅁ", 0x41), ("S ㄴ", 0x53), ("D ㅇ", 0x44), ("F ㄹ", 0x46), ("G ㅎ", 0x47), ("H ㅗ", 0x48), ("J ㅓ", 0x4A),
     ("K ㅏ", 0x4B), ("L ㅣ", 0x4C), ("↵", 0x0D, 2.5)],
    [("⇧", 0x10, 1.5), ("Z ㅋ", 0x5A), ("X ㅌ", 0x58), ("C ㅊ", 0x43), ("V ㅍ", 0x56), ("B ㅠ", 0x42), ("N ㅜ", 0x4E),
     ("M ㅡ", 0x4D), (",", 0xBC), ("?", 0xBF, 1.5)],
    [("한/영", 0x15, 2.0), ("띄어쓰기", 0x20, 7.0), ("⌫", 0x08, 2.0)],
]


def key_boxes():
    """키마다 (글자, 가상 키 코드, x0, y0, x1, y1) — 종이 좌표."""
    left, top = MARGIN + 60, MARGIN + 200
    right, bottom = SHEET_W - MARGIN - 60, SHEET_H - MARGIN - 60
    row_h = (bottom - top) / len(ROWS)
    boxes = []
    for r, row in enumerate(ROWS):
        units = sum(k[2] if len(k) > 2 else 1.0 for k in row)
        unit = (right - left) / units
        x = left
        for k in row:
            w = (k[2] if len(k) > 2 else 1.0) * unit
            boxes.append((k[0], k[1], x, top + r * row_h, x + w, top + (r + 1) * row_h))
            x += w
    return boxes


BOARD_IDS = 4        # 문구판은 표식 4~7번 (종이 키보드는 0~3번) — 어느 종이인지 알아본다
BOARD_COLS = 4


def board_boxes(n):
    """문구판 칸 (번호, 문구 순번, x0, y0, x1, y1) — 칸 n개 (최대 12)를 4열로."""
    n = max(1, min(12, n))
    rows = (n + BOARD_COLS - 1) // BOARD_COLS
    left, top = MARGIN + 60, MARGIN + 200
    right, bottom = SHEET_W - MARGIN - 60, SHEET_H - MARGIN - 60
    cw, rh = (right - left) / BOARD_COLS, (bottom - top) / max(rows, 3)
    return [(str(i + 1), i, left + (i % BOARD_COLS) * cw, top + (i // BOARD_COLS) * rh,
             left + (i % BOARD_COLS + 1) * cw, top + (i // BOARD_COLS + 1) * rh) for i in range(n)]


def _aruco():
    import cv2
    d = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    return cv2, d, cv2.aruco.ArucoDetector(d, cv2.aruco.DetectorParameters())


MARK = 170   # 표식 한 변 (종이 좌표)


def mark_corners():
    """표식 번호 0~3 (왼쪽 위, 오른쪽 위, 오른쪽 아래, 왼쪽 아래)의 안쪽 모서리 → 종이 좌표"""
    m, s = 40, MARK
    return {0: (m + s, m + s), 1: (SHEET_W - m - s, m + s), 2: (SHEET_W - m - s, SHEET_H - m - s),
            3: (m + s, SHEET_H - m - s)}


def make_sheet(path, dpi_scale=1.0, board=None):
    """인쇄용 종이 키보드 그림(PNG 또는 PDF)을 만든다. board에 문구 제목 목록을 주면 문구판을 만든다."""
    from PIL import Image, ImageDraw, ImageFont
    cv2, d, _ = _aruco()
    k = dpi_scale * 0.5          # 0.1mm → 픽셀 (A4 가로 약 1485픽셀, 127dpi; PDF는 150dpi 기준으로 저장)
    W, H = int(SHEET_W * k), int(SHEET_H * k)
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\malgun.ttf", int(42 * k))
        small = ImageFont.truetype(r"C:\Windows\Fonts\malgun.ttf", int(30 * k))
    except OSError:
        font = small = ImageFont.load_default()
    m, s = 40, MARK
    spots = {0: (m, m), 1: (SHEET_W - m - s, m), 2: (SHEET_W - m - s, SHEET_H - m - s), 3: (m, SHEET_H - m - s)}
    base = BOARD_IDS if board is not None else 0
    for i, (x, y) in spots.items():
        mk = cv2.aruco.generateImageMarker(d, base + i, int(s * k))
        img.paste(Image.fromarray(mk).convert("RGB"), (int(x * k), int(y * k)))
    title = "말로 쓰는 키보드 PC · 종이 문구판" if board is not None else "말로 쓰는 키보드 PC · 종이 키보드 (시험판)"
    dr.text((W // 2, int((MARGIN + 60) * k)), title, fill="#333333", font=small, anchor="mm")
    dr.text((W // 2, int((MARGIN + 130) * k)), "손가락 끝을 칸 위에 잠깐 멈추면 들어갑니다 · 네 모서리 표식이 카메라에 다 보이게 두세요",
            fill="#666666", font=small, anchor="mm")
    if board is not None:
        try:
            big = ImageFont.truetype(r"C:\Windows\Fonts\malgun.ttf", int(56 * k))
        except OSError:
            big = font
        items = [(t, x0, y0, x1, y1) for (_n, i, x0, y0, x1, y1), t in zip(board_boxes(len(board)), board)]
    else:
        big = font
        items = [(label, x0, y0, x1, y1) for label, _vk, x0, y0, x1, y1 in key_boxes()]
    for label, x0, y0, x1, y1 in items:
        pad = 12 if board is None else 24
        dr.rounded_rectangle([(x0 + pad) * k, (y0 + pad) * k, (x1 - pad) * k, (y1 - pad) * k],
                             radius=int(24 * k), outline="#444444", width=max(2, int(4 * k)))
        text = label if len(label) <= 12 else label[:11] + "…"
        dr.text(((x0 + x1) / 2 * k, (y0 + y1) / 2 * k), text, fill="#111111", font=big, anchor="mm")
    if path.lower().endswith(".pdf"):
        img.save(path, "PDF", resolution=W / 11.69)
    else:
        img.save(path)
    return path


class PaperKeyboard:
    """카메라 영상에서 종이의 네 표식을 찾아 손가락 끝 위치를 종이 좌표로 바꾸고, 머무르면 키(칸)를 누른다."""
    DWELL = 0.55     # 같은 키 위에 이만큼 머무르면 누름 (초)
    REPEAT = 1.2     # 손가락을 떼지 않고 계속 머무르면 이만큼 뒤 한 번 더

    def __init__(self, board_n=None):
        self.cv2, self.dict, self.det = _aruco()
        self.H = None              # 영상 → 종이 변환
        self.H_at = 0.0
        self.base = BOARD_IDS if board_n is not None else 0
        self.boxes = board_boxes(board_n) if board_n is not None else key_boxes()
        if board_n is not None:
            self.DWELL, self.REPEAT = 0.7, 99.0    # 문구는 한 번만 (손을 떼었다 다시 짚으면 또)
        self.cur, self.since, self.fired = None, 0.0, 0.0
        self.shift = False

    def find_sheet(self, gray, now):
        corners, ids, _ = self.det.detectMarkers(gray)
        if ids is None:
            return False
        want = mark_corners()
        inner = {0: 2, 1: 3, 2: 0, 3: 1}      # 표식마다 종이 안쪽을 향한 꼭짓점 번호
        src, dst = [], []
        for c, i in zip(corners, ids.flatten()):
            i = int(i) - self.base
            if i in want:
                src.append(c[0][inner[i]])
                dst.append(want[i])
        if len(src) < 4:
            return self.H is not None and now - self.H_at < 2.0    # 잠깐 가려져도 앞의 변환을 쓴다
        self.H, _ = self.cv2.findHomography(np.float32(src), np.float32(dst))
        self.H_at = now
        return self.H is not None

    def to_sheet(self, x, y):
        if self.H is None:
            return None
        p = self.H @ np.array([x, y, 1.0])
        return p[0] / p[2], p[1] / p[2]

    def key_at(self, sx, sy):
        for b in self.boxes:
            if b[2] <= sx < b[4] and b[3] <= sy < b[5]:
                return b
        return None

    def feed(self, tip_px, now):
        """손가락 끝(영상 픽셀) → 누를 키 (글자, 가상 키 코드) 또는 None"""
        if tip_px is None or self.H is None:
            self.cur = None
            return None
        s = self.to_sheet(*tip_px)
        b = self.key_at(*s) if s else None
        if b is None or b is not self.cur:
            self.cur, self.since, self.fired = b, now, 0.0
            return None
        if self.fired == 0.0 and now - self.since >= self.DWELL:
            self.fired = now
            return b[0], b[1]
        if self.fired and now - self.fired >= self.REPEAT:
            self.fired = now
            return b[0], b[1]
        return None


class CameraInput:
    """웹캠을 열어 계속 돌린다. on_event(kind, value)를 다른 스레드에서 부른다:
    ('command', 명령) · ('key', (글자, vk)) · ('frame', (RGB 그림, 손 마디, 안내)) · ('error', 글)"""

    def __init__(self, on_event, mode="gesture", camera=0, mapping=None, hold=HOLD, board_n=0, away=0):
        self.on_event, self.mode, self.camera = on_event, mode, camera
        self.mapping, self.hold, self.board_n, self.away = mapping, hold, board_n, away
        self._stop = threading.Event()
        self._thread = None
        self.preview = False

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def running(self):
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def _run(self):
        try:
            import cv2
            rec = new_recognizer(video=True)
        except Exception as e:  # noqa: BLE001
            self.on_event("error", "손 알아보기를 시작하지 못했습니다: %s" % e)
            return
        cap = cv2.VideoCapture(self.camera, cv2.CAP_DSHOW)
        if not cap.isOpened():
            self.on_event("error", "카메라 %d번을 열 수 없습니다. 웹캠이 꽂혀 있는지, 다른 프로그램이 쓰고 있지 않은지 확인하세요."
                          % self.camera)
            return
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)
        gate = GestureGate(self.mapping, self.hold)
        papers = {"paper": PaperKeyboard(), "board": PaperKeyboard(self.board_n or 1)}
        face = None
        if self.away and os.path.exists(face_model_path()):
            try:
                face = new_face_detector()
            except Exception:  # noqa: BLE001
                face = None
        seen_at, away_sent, face_check = time.monotonic(), False, 0.0
        t0, last_ts, last_frame = time.monotonic(), -1, 0.0
        try:
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.05)
                    continue
                now = time.monotonic()
                if self.mode == "gesture":
                    frame = cv2.flip(frame, 1)            # 거울처럼
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                ts = int((now - t0) * 1000)
                if ts <= last_ts:
                    ts = last_ts + 1
                last_ts = ts
                name, score, pts = recognize_image(rec, rgb, ts)
                note = ""
                if self.mode == "gesture":
                    gate.map, gate.hold = self.mapping or gate.map, self.hold
                    cmd = gate.feed(name if score >= 0.6 else "", now)
                    if cmd:
                        self.on_event("command", cmd)
                    note = GESTURES[name][0] if name in GESTURES else ("손이 보입니다" if pts else "손이 안 보입니다")
                    # 자리 비움: 얼굴도 손도 안 보인 지 away초가 지나면 알린다
                    if self.away and face is not None:
                        if pts:
                            seen_at = now
                        elif now - face_check > 0.5:
                            face_check = now
                            if has_face(face, rgb):
                                seen_at = now
                        if now - seen_at >= self.away and not away_sent:
                            away_sent = True
                            self.on_event("away", True)
                        elif now - seen_at < 1.0 and away_sent:
                            away_sent = False
                            self.on_event("away", False)
                        if away_sent:
                            note = "자리 비움 (사람이 안 보입니다)"
                else:
                    paper = papers["board" if self.mode == "board" else "paper"]
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    seen = paper.find_sheet(gray, now)
                    h, w = gray.shape
                    tip = (pts[8][0] * w, pts[8][1] * h) if pts else None     # 집게손가락 끝
                    key = paper.feed(tip, now) if seen else None
                    if key:
                        self.on_event("phrase" if self.mode == "board" else "key", key)
                    if not seen:
                        note = "종이의 네 모서리 표식이 다 보이게 해 주세요"
                    elif paper.cur:
                        note = "손가락: %s" % paper.cur[0]
                    else:
                        note = "종이를 찾았습니다 · 손가락을 키 위에 잠깐 멈추세요"
                if self.preview and now - last_frame > 0.08:
                    last_frame = now
                    self.on_event("frame", (rgb, pts, note))
        finally:
            cap.release()
            rec.close()
            if face is not None:
                face.close()
