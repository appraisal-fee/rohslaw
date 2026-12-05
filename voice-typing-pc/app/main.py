"""말로 쓰는 키보드 PC — 단축키를 누르고 말하면 커서 자리에 글자가 들어간다."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _read_wav(path):
    import wave
    import numpy as np
    import engine
    with wave.open(path, "rb") as w:
        rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    assert width == 2, "16비트 wav만 읽습니다"
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        data = data.reshape(-1, channels)[:, 0]
    return engine._resample(data, rate)


def selftest(out_path):
    """포장된 exe가 제대로 도는지 스스로 점검한다 (빌드 서버에서 실행)."""
    lines, ok = [], True
    try:
        import engine
        audio = _read_wav(os.path.join(engine.model_dir(), "whisper-small", "0.wav"))
        segments = engine.split_speech(engine.new_vad(), audio)
        lines.append("말 구간 %d개 (%.1f초 분량)" % (len(segments), len(audio) / engine.RATE))
        ok = ok and len(segments) > 0
        for kind in ("accurate", "fast"):
            t = time.time()
            rec = engine.load_recognizer(kind)
            loaded = time.time() - t
            t = time.time()
            texts = [engine.recognize(rec, s) for s in segments]
            lines.append("%s: 불러오기 %.1f초, 인식 %.1f초, 결과 %r" % (kind, loaded, time.time() - t, " / ".join(texts)))
            ok = ok and any(texts)
        import sounddevice as sd
        lines.append("소리 장치 라이브러리: %s, 입력 장치 %d개" % (
            sd.get_portaudio_version()[1], sum(1 for d in sd.query_devices() if d["max_input_channels"] > 0)))
        import tkinter  # noqa: F401
        import ui  # noqa: F401
        lines.append("화면 모듈 불러오기 성공")
    except Exception as e:  # noqa: BLE001
        import traceback
        ok = False
        lines.append("오류: %r" % e)
        lines.append(traceback.format_exc())
    lines.append("RESULT: %s" % ("OK" if ok else "FAIL"))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if ok else 1


def uishot(out_dir):
    """화면을 띄워 그림으로 남기고, 글자 넣기와 단축키를 시험한다 (빌드 서버에서 소스로 실행)."""
    import tempfile
    os.environ["APPDATA"] = tempfile.mkdtemp()
    os.makedirs(out_dir, exist_ok=True)
    import tkinter as tk
    from PIL import ImageGrab
    import winio
    from ui import App
    winio.set_dpi_aware()
    root = tk.Tk()
    app = App(root, headless=True)
    seen = []
    original = app._handle
    app._handle = lambda kind, value: (seen.append(kind), original(kind, value))

    def pump(seconds=0.4):
        end = time.time() + seconds
        while time.time() < end:
            root.update()
            time.sleep(0.02)

    def shot(name):
        pump()
        ImageGrab.grab().save(os.path.join(out_dir, name + ".png"))

    report = []
    shot("1-bar")
    app.toggle_phrases()
    shot("2-phrases")
    app.toggle_phrases()
    app.open_settings()
    book = app.settings.winfo_children()[0]
    for i, name in enumerate(("3-general", "4-phrases", "5-dict", "6-medical", "7-about")):
        book.select(i)
        shot(name)
    # 마이크 테스트 단추: 빌드 서버에는 마이크가 없으므로 '열 수 없습니다' 안내가 나와야 한다.
    book.select(0)
    app.settings._mic_test()
    shot("8-mictest")
    report.append("마이크 테스트 안내: %r" % app.settings.test_text.cget("text"))
    import medterms
    sample = "에이치티엔 디엠 과거력, 씨티 상 알오 폐렴. 혈압 120에 80, 아스피린 100밀리그램 큐디"
    report.append("의학용어: %s → %s" % (sample, medterms.Pack().apply(sample)))
    app.settings.destroy()

    # 글자 넣기 시험: 입력 칸을 띄워 놓고 한글·영문·숫자·줄바꿈을 넣어 본다.
    win = tk.Toplevel(root)
    win.title("typing test")
    win.geometry("700x200+100+100")
    text = tk.Text(win, font=("맑은 고딕", 12))
    text.pack(fill="both", expand=True)
    win.lift()
    win.focus_force()
    text.focus_force()
    pump(0.8)
    winio.user32.SetForegroundWindow(winio.user32.GetParent(win.winfo_id()) or win.winfo_id())
    pump(0.5)
    expected = "안녕하세요. 회의 자료 확인 부탁드립니다 ABC 123!\n둘째 줄"
    winio.type_text(expected)
    pump(1.0)
    got = text.get("1.0", "end-1c")
    report.append("글자 넣기: %s (받은 글 %r)" % ("OK" if got == expected else "다름", got))
    shot("7-typing")
    win.destroy()

    # 단축키 시험: Ctrl+Alt+Space 와 Ctrl+Alt+Z 를 눌러 본다.
    report.append("단축키 등록 실패 목록: %r" % (app.hotkeys.failed,))
    K = winio
    for vk in (0x20, ord("Z")):
        K._send([K._key(vk=K.VK_CONTROL), K._key(vk=K.VK_MENU), K._key(vk=vk)])
        pump(0.3)
        K._send([K._key(vk=vk, flags=K.KEYEVENTF_KEYUP), K._key(vk=K.VK_MENU, flags=K.KEYEVENTF_KEYUP),
                 K._key(vk=K.VK_CONTROL, flags=K.KEYEVENTF_KEYUP)])
        pump(0.5)
    report.append("단축키로 받은 신호: %r" % ([k for k in seen if k in ("toggle", "hold_start", "hold_end")],))
    with open(os.path.join(out_dir, "report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n")
    app.quit()
    return 0


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--selftest":
        return selftest(args[1])
    if len(args) == 2 and args[0] == "--uishot":
        return uishot(args[1])
    import tkinter as tk
    from tkinter import messagebox
    import winio
    winio.set_dpi_aware()
    if not winio.single_instance():
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo("말로 쓰는 키보드 PC", "이미 실행 중입니다. 화면 아래쪽의 작은 막대를 찾아보세요.")
        return 0
    from ui import App
    root = tk.Tk()
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
