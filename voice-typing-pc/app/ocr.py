"""📷 글자 읽어 넣기: 그림 속 글자를 윈도우에 들어 있는 글자 인식(Windows.Media.Ocr)으로 읽는다.

인터넷을 쓰지 않고 PC 안에서만 처리한다. 따로 내려받는 모델이 없다.
윈도우 글자 인식은 PowerShell에서 불러 쓴다 (파이썬 쪽에 추가 라이브러리가 필요 없다).
"""
import glob
import json
import os
import subprocess
import tempfile
import time

CREATE_NO_WINDOW = 0x08000000

_PS = r"""
param([string]$path, [string]$lang)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) {
    $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op))
    $null = $task.Wait(-1)
    $task.Result
}
$langs = @([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | ForEach-Object { $_.LanguageTag })
if ($path -eq 'LANGS') { @{ langs = $langs } | ConvertTo-Json -Compress; exit 0 }
$engine = $null
$used = ''
if ($lang) {
    $l = New-Object Windows.Globalization.Language($lang)
    if ([Windows.Media.Ocr.OcrEngine]::IsLanguageSupported($l)) {
        $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($l)
        $used = $l.LanguageTag
    }
}
if (-not $engine) {
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
    if ($engine) { $used = $engine.RecognizerLanguage.LanguageTag }
}
if (-not $engine) { @{ error = 'noengine'; langs = $langs } | ConvertTo-Json -Compress; exit 0 }
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($path)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$lines = @()
foreach ($line in $result.Lines) {
    $ys = @($line.Words | ForEach-Object { $_.BoundingRect.Y })
    $hs = @($line.Words | ForEach-Object { $_.BoundingRect.Height })
    $xs = @($line.Words | ForEach-Object { $_.BoundingRect.X })
    $ws = @($line.Words | ForEach-Object { @{ t = $_.Text; x = $_.BoundingRect.X; w = $_.BoundingRect.Width } })
    $lines += @{ t = $line.Text; x = ($xs | Measure-Object -Minimum).Minimum;
                 y = ($ys | Measure-Object -Minimum).Minimum; h = ($hs | Measure-Object -Maximum).Maximum; w = $ws }
}
$stream.Dispose()
@{ lang = $used; langs = $langs; lines = $lines } | ConvertTo-Json -Compress -Depth 6
"""


class OcrError(Exception):
    pass


def _script():
    path = os.path.join(tempfile.gettempdir(), "malo_ocr_v2.ps1")
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            if f.read() == _PS:
                return path
    except OSError:
        pass
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write(_PS)
    return path


def _run(args, timeout=60):
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", _script()] + args
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise OcrError("윈도우 글자 인식을 부르지 못했습니다: %s" % e)
    out = p.stdout.decode("utf-8", "replace").strip()
    try:
        return json.loads(out.splitlines()[-1]) if out else {}
    except (ValueError, IndexError):
        err = p.stderr.decode("utf-8", "replace").strip()
        raise OcrError("글자 인식 결과를 읽지 못했습니다: %s" % (err or out)[:300])


def languages():
    """윈도우에 깔린 글자 인식 언어 (예: ['ko', 'en-US'])."""
    return list(_run(["LANGS"], 30).get("langs") or [])


def has_korean():
    return any(l.lower().startswith("ko") for l in languages())


def _prepare(img):
    """작은 글자는 키우고(윈도우 글자 인식은 글자 높이 20~40픽셀에서 잘 읽는다), 너무 큰 그림은 줄인다."""
    from PIL import Image
    img = img.convert("RGB")
    w, h = img.size
    big = max(w, h)
    if big < 1600:
        f = min(3.0, 1600.0 / max(1, big))
        if f > 1.2:
            img = img.resize((int(w * f), int(h * f)), Image.LANCZOS)
    elif big > 9000:
        f = 9000.0 / big
        img = img.resize((int(w * f), int(h * f)), Image.LANCZOS)
    return img


def recognize(img, lang="ko"):
    """그림(PIL)에서 글자를 읽는다. → (줄 목록 [{t, x, y, h}], 쓴 언어, 깔린 언어 목록)"""
    path = os.path.join(tempfile.gettempdir(), "malo_ocr_%d.png" % os.getpid())
    _prepare(img).save(path)
    try:
        res = _run([path, lang or ""])
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    if res.get("error") == "noengine":
        raise OcrError("이 PC에는 윈도우 글자 인식 언어가 없습니다.")
    lines = res.get("lines") or []
    if isinstance(lines, dict):        # 한 줄이면 ConvertTo-Json이 목록 대신 하나만 준다
        lines = [lines]
    return lines, res.get("lang", ""), list(res.get("langs") or [])


def to_text(lines, join=True):
    """줄 목록 → 글. 줄 사이가 넓으면 문단으로 나누고, join이면 문단 안의 줄을 이어 문장으로 만든다."""
    lines = [l for l in lines if str(l.get("t", "")).strip()]
    if not lines:
        return ""
    lines.sort(key=lambda l: (float(l.get("y", 0)), float(l.get("x", 0))))
    hs = sorted(float(l.get("h", 0) or 0) for l in lines)
    unit = hs[len(hs) // 2] or 20.0
    paras, cur, prev = [], [], None
    for l in lines:
        y, h = float(l.get("y", 0)), float(l.get("h", 0) or unit)
        if prev is not None and y - prev > unit * 1.9:
            paras.append(cur)
            cur = []
        cur.append(str(l["t"]).strip())
        prev = y + h
    paras.append(cur)
    out = []
    for p in paras:
        if not join:
            out.append("\n".join(p))
            continue
        s = ""
        for t in p:
            if s.endswith("-"):
                s = s[:-1] + t
            else:
                s = (s + " " + t) if s else t
        out.append(s)
    return ("\n\n" if not join else "\n").join(out)


def to_table(lines):
    """칸이 있는 그림(검사 결과지 등) → 칸마다 탭으로 나눈 글. 엑셀·표에 붙여 넣으면 칸이 맞는다."""
    words = []
    for l in lines:
        ws = l.get("w") or []
        if isinstance(ws, dict):
            ws = [ws]
        h = float(l.get("h", 0) or 20)
        if not ws:
            ws = [{"t": l.get("t", ""), "x": l.get("x", 0), "w": h * len(str(l.get("t", "")))}]
        for w in ws:
            if str(w.get("t", "")).strip():
                words.append((float(l.get("y", 0)), h, float(w.get("x", 0)), float(w.get("w", 0)), str(w["t"])))
    if not words:
        return ""
    hs = sorted(w[1] for w in words)
    unit = hs[len(hs) // 2] or 20.0
    # 줄 묶기: 세로 위치가 글자 높이 절반 안쪽이면 같은 줄
    words.sort(key=lambda w: (w[0], w[2]))
    rows = []
    for w in words:
        if rows and abs(w[0] - rows[-1][0]) < unit * 0.6:
            rows[-1][1].append(w)
        else:
            rows.append([w[0], [w]])
    # 줄마다 칸 나누기: 낱말 사이가 글자 높이의 1.2배보다 넓으면 다른 칸
    cells_by_row = []
    for _y, ws in rows:
        ws.sort(key=lambda w: w[2])
        cells, cur, end = [], None, None
        for w in ws:
            if cur is not None and w[2] - end <= unit * 1.2:
                cur[1] += " " + w[4]
            else:
                cur = [w[2], w[4]]
                cells.append(cur)
            end = w[2] + w[3]
        cells_by_row.append(cells)
    # 칸 줄 맞추기: 칸 왼쪽 위치를 모아 열을 정한다
    starts = sorted(c[0] for cells in cells_by_row for c in cells)
    cols = []
    for x in starts:
        if cols and x - cols[-1][-1] < unit * 1.5:
            cols[-1].append(x)
        else:
            cols.append([x])
    centers = [sum(c) / len(c) for c in cols]
    out = []
    for cells in cells_by_row:
        row = [""] * len(centers)
        for x, t in cells:
            i = min(range(len(centers)), key=lambda k: abs(centers[k] - x))
            row[i] = (row[i] + " " + t).strip()
        while row and not row[-1]:
            row.pop()
        out.append("\t".join(row))
    return "\n".join(out)


# ── 그림 가져오기 ──

def grab_box(box):
    """기억해 둔 영역(가상 화면 좌표 x0, y0, x1, y1)만 다시 찍는다."""
    img, ox, oy = grab_screen()
    x0, y0, x1, y1 = box
    return img.crop((x0 - ox, y0 - oy, x1 - ox, y1 - oy))


def grab_screen():
    """여러 모니터를 합친 전체 화면을 찍는다. → (그림, 왼쪽 x, 위쪽 y)"""
    import ctypes
    from PIL import ImageGrab
    u = ctypes.windll.user32
    x, y = u.GetSystemMetrics(76), u.GetSystemMetrics(77)      # SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN
    img = ImageGrab.grab(all_screens=True)
    return img, x, y


def from_clipboard():
    """클립보드의 그림 (Win+Shift+S로 잘라 둔 것 등). 그림 파일을 복사해 둔 경우도 받는다."""
    from PIL import Image, ImageGrab
    data = ImageGrab.grabclipboard()
    if data is None:
        return None
    if isinstance(data, list):
        for p in data:
            try:
                return Image.open(p)
            except (OSError, ValueError):
                continue
        return None
    return data


def camera_folders():
    home = os.path.expanduser("~")
    cands = [os.path.join(home, "Pictures", "Camera Roll"), os.path.join(home, "Pictures", "카메라 앨범")]
    for od in glob.glob(os.path.join(home, "OneDrive*")):
        cands += [os.path.join(od, "Pictures", "Camera Roll"), os.path.join(od, "사진", "카메라 앨범"),
                  os.path.join(od, "Pictures", "카메라 앨범")]
    return [c for c in cands if os.path.isdir(c)] or [cands[0]]


def newest_photo(since):
    """since(시각) 뒤에 카메라 앱이 저장한 가장 새 사진."""
    best, best_t = None, since
    for d in camera_folders():
        for p in glob.glob(os.path.join(d, "*")):
            if not p.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            try:
                t = os.path.getmtime(p)
            except OSError:
                continue
            if t > best_t:
                best, best_t = p, t
    return best


def open_camera():
    """윈도우 '카메라' 앱을 연다."""
    os.startfile("microsoft.windows.camera:")
    return time.time()


def install_korean():
    """한국어 글자 인식을 관리자 권한으로 설치한다 (사용자가 허용 창에서 '예'를 눌러야 한다)."""
    import ctypes
    cmd = ("-NoProfile -Command \"Add-WindowsCapability -Online -Name 'Language.OCR~~~ko-KR~0.0.1.0'; "
           "Write-Host '끝났습니다. 이 창을 닫고 다시 시도하세요.'; Start-Sleep 5\"")
    r = ctypes.windll.shell32.ShellExecuteW(None, "runas", "powershell", cmd, None, 1)
    return r > 32
