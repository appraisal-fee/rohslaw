"""그림에서 도장·바코드·QR·서명 자리를 어림해서 찾는다. (미리보기에서 꼭 확인)"""
from __future__ import annotations

import re

import numpy as np
from PIL import Image

from .detect import compact

Box = tuple[float, float, float, float]


def _components(mask: np.ndarray) -> list[tuple[int, int, int, int, int]]:
    """참인 칸들의 덩어리 → (x0, y0, x1, y1, 칸 수)"""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    out = []
    ys, xs = np.nonzero(mask)
    for y, x in zip(ys, xs):
        if seen[y, x]:
            continue
        stack = [(y, x)]
        seen[y, x] = True
        x0 = x1 = x
        y0 = y1 = y
        n = 0
        while stack:
            cy, cx = stack.pop()
            n += 1
            x0, x1, y0, y1 = min(x0, cx), max(x1, cx), min(y0, cy), max(y1, cy)
            for ny in (cy - 1, cy, cy + 1):
                for nx in (cx - 1, cx, cx + 1):
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
        out.append((x0, y0, x1 + 1, y1 + 1, n))
    return out


def find_stamps(img: Image.Image) -> list[Box]:
    """붉은 도장(인주) 자리."""
    f = 4
    small = img.convert("RGB").resize((max(img.width // f, 1), max(img.height // f, 1)))
    a = np.asarray(small).astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mask = (r > 120) & (r - g > 55) & (r - b > 40)
    if mask.sum() < 15:
        return []
    boxes = []
    for x0, y0, x1, y1, n in _components(mask):
        bw, bh = (x1 - x0) * f, (y1 - y0) * f
        if bw < 25 or bh < 25 or bw > 600 or bh > 600:
            continue
        if max(bw, bh) / max(min(bw, bh), 1) > 3.5:
            continue
        pad = 6
        boxes.append((x0 * f - pad, y0 * f - pad, x1 * f + pad, y1 * f + pad))
    return _merge(boxes)


def find_codes(img: Image.Image) -> list[Box]:
    """바코드·QR 자리: 검은 부분이 절반쯤이고 무늬가 빽빽한 곳."""
    g = np.asarray(img.convert("L")).astype(np.int16)
    cell = 12
    H, W = g.shape[0] // cell, g.shape[1] // cell
    if H < 3 or W < 3:
        return []
    g = g[: H * cell, : W * cell]
    dark = (g < 110).reshape(H, cell, W, cell).mean(axis=(1, 3))
    dx = np.abs(np.diff(g, axis=1))
    dx = np.pad(dx, ((0, 0), (0, 1))).reshape(H, cell, W, cell).mean(axis=(1, 3))
    dy = np.abs(np.diff(g, axis=0))
    dy = np.pad(dy, ((0, 1), (0, 0))).reshape(H, cell, W, cell).mean(axis=(1, 3))
    busy = (dark > 0.28) & (dark < 0.75) & ((dx + dy) > 22)
    grow = busy.copy()
    grow[:, 1:] |= busy[:, :-1]
    grow[:, :-1] |= busy[:, 1:]
    boxes = []
    for x0, y0, x1, y1, n in _components(grow):
        bw, bh = (x1 - x0), (y1 - y0)
        if n < 10 or bw < 4 or bh < 2:
            continue
        fill = n / (bw * bh)
        if fill < 0.55:
            continue
        sub_dx = dx[y0:y1, x0:x1].mean()
        sub_dy = dy[y0:y1, x0:x1].mean()
        is_bar = bw >= bh * 1.6 and sub_dx > sub_dy * 2.2
        is_qr = 0.7 <= bw / bh <= 1.4 and bw >= 5 and sub_dy > 12 and sub_dx > 12
        if is_bar or is_qr:
            pad = cell
            boxes.append((x0 * cell - pad, y0 * cell - pad, x1 * cell + pad, y1 * cell + pad))
    return _merge(boxes)


RE_SIGN = re.compile(r"^(?:\(?인\)?|\(?서명\)?|서명란|서명:?|서명또는인|\(서명또는인\)|signature:?)$", re.I)


def find_signatures(lines: list[list[tuple[str, Box]]]) -> list[Box]:
    """'(인)', '(서명)', '서명:' 같은 글자 둘레를 서명 자리로 본다."""
    boxes = []
    for words in lines:
        for i, (t, (x0, y0, x1, y1)) in enumerate(words):
            ct = compact(t)
            if not RE_SIGN.match(ct):
                continue
            h = max(y1 - y0, 8)
            if ct.endswith(":") or ct in ("서명란",):
                # 오른쪽 빈칸에 서명
                nx = words[i + 1][1][0] if i + 1 < len(words) else x1 + h * 7
                boxes.append((x1 + 2, y0 - h * 0.45, min(nx, x1 + h * 9) - 2, y1 + h * 0.45))
            else:
                boxes.append((x0 - h * 1.6, y0 - h * 0.45, x1 + h * 1.2, y1 + h * 0.45))
    return _merge(boxes)


def _merge(boxes: list[Box]) -> list[Box]:
    boxes = [tuple(map(float, b)) for b in boxes]
    changed = True
    while changed:
        changed = False
        out: list[Box] = []
        for b in boxes:
            for i, o in enumerate(out):
                if b[0] <= o[2] and o[0] <= b[2] and b[1] <= o[3] and o[1] <= b[3]:
                    out[i] = (min(b[0], o[0]), min(b[1], o[1]), max(b[2], o[2]), max(b[3], o[3]))
                    changed = True
                    break
            else:
                out.append(b)
        boxes = out
    return boxes


def locate_in_lines(lines: list[list[tuple[str, Box]]], targets: list[str]) -> list[tuple[str, Box]]:
    """OCR 줄에서 값의 위치를 찾는다. 띄어쓰기는 무시하고 글자 비율로 나눈다."""
    found = []
    tset = sorted({compact(t) for t in targets if compact(t)}, key=len, reverse=True)
    for words in lines:
        chars: list[tuple[str, Box]] = []
        for t, (x0, y0, x1, y1) in words:
            ct = compact(t)
            if not ct:
                continue
            step = (x1 - x0) / len(ct)
            for k, ch in enumerate(ct):
                chars.append((ch, (x0 + step * k, y0, x0 + step * (k + 1), y1)))
        s = "".join(c for c, _ in chars)
        taken = [False] * len(s)
        for tgt in tset:
            start = 0
            while True:
                i = s.find(tgt, start)
                if i < 0:
                    break
                j = i + len(tgt)
                if not any(taken[i:j]):
                    for x in range(i, j):
                        taken[x] = True
                    rs = [b for _, b in chars[i:j]]
                    found.append((tgt, (min(r[0] for r in rs), min(r[1] for r in rs),
                                        max(r[2] for r in rs), max(r[3] for r in rs))))
                start = i + 1
    return found
