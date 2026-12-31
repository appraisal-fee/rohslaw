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
        import numpy as np
        import engine
        audio = _read_wav(os.path.join(engine.model_dir(), "whisper-small", "0.wav"))
        segments = engine.split_speech(engine.new_vad(), audio)
        lines.append("말 구간 %d개 (%.1f초 분량)" % (len(segments), len(audio) / engine.RATE))
        ok = ok and len(segments) > 0
        ok = ok and engine.has_fastest() and engine.has_live()
        lrec = engine.live_recognizer()
        ls = lrec.create_stream()
        t = time.time()
        for s in segments:
            for i in range(0, len(s), 1600):
                ls.accept_waveform(engine.RATE, s[i:i + 1600])
                while lrec.is_ready(ls):
                    lrec.decode_stream(ls)
        lines.append("실시간 인식: %.1f초, 결과 %r" % (time.time() - t, lrec.get_result(ls)))
        for kind in ("fastest", "accurate", "light"):
            t = time.time()
            rec = engine.load_recognizer(kind)
            loaded = time.time() - t
            t = time.time()
            texts = [engine.recognize(rec, s) for s in segments]
            lines.append("%s: 불러오기 %.1f초, 인식 %.1f초, 결과 %r" % (kind, loaded, time.time() - t, " / ".join(texts)))
            ok = ok and any(texts)
            t = time.time()
            cleaned = [engine.recognize(rec, engine.prepare(s, True, True)) for s in segments]
            lines.append("%s + 음량 조절·잡음 줄이기: 인식 %.1f초, 결과 %r" % (kind, time.time() - t, " / ".join(cleaned)))
            ok = ok and any(cleaned)
        t = time.time()
        rec = engine.load_recognizer("fast", lang="")
        mixed = [engine.recognize(rec, s) for s in segments]
        lines.append("fast + 영어 섞어 말하기(언어 자동): 인식 %.1f초, 결과 %r" % (time.time() - t, " / ".join(mixed)))
        ok = ok and any(mixed)
        import sounddevice as sd
        lines.append("소리 장치 라이브러리: %s, 입력 장치 %d개" % (
            sd.get_portaudio_version()[1], sum(1 for d in sd.query_devices() if d["max_input_channels"] > 0)))
        import tkinter  # noqa: F401
        import ui  # noqa: F401
        lines.append("화면 모듈 불러오기 성공")
        import grammar
        fixed = grammar.fix_text("학생와 같이 할께요")[0]
        lines.append("맞춤법 다듬기: 낱말 %d개, 결과 %r" % (len(grammar._zipf()), fixed))
        ok = ok and fixed == "학생과 같이 할게요"
        import updater
        lines.append("빌드 번호: %d" % updater.current_build())
        import uninstall
        import winreg
        uninstall.register("1.1.%d" % updater.current_build())
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, uninstall._KEY) as k:
            name = winreg.QueryValueEx(k, "DisplayName")[0]
            cmd = winreg.QueryValueEx(k, "UninstallString")[0]
        uninstall._unregister()
        lines.append("설치된 앱 목록 등록: %s / 제거 명령 %s" % (name, cmd))
        ok = ok and cmd.endswith("--uninstall")
        sp = engine.Speakers()
        if sp.available() and segments:
            allsp = np.concatenate(segments)
            half = len(allsp) // 2
            a, b = sp.embed(allsp[:half]), sp.embed(allsp[half:])
            lines.append("화자 구분 모델: 같은 사람 두 구간 비슷한 정도 %.2f" % engine.similarity(a, b))
        else:
            lines.append("화자 구분 모델: 없음")
            ok = False
        try:
            import ocr
            import capture_ui  # noqa: F401
            from PIL import Image, ImageDraw, ImageFont
            img = Image.new("RGB", (700, 120), "white")
            ImageDraw.Draw(img).text((20, 30), "Hello 2026 voice keyboard", fill="black",
                                     font=ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 36))
            got, used, langs = ocr.recognize(img, "ko")
            lines.append("글자 인식(포장 후): 언어 %r, 쓴 언어 %s, 결과 %r" % (langs, used, ocr.to_text(got)))
        except Exception as e:  # noqa: BLE001
            lines.append("글자 인식(포장 후) 오류: %r" % e)
        try:
            import numpy as np
            import camin
            import camin_ui  # noqa: F401
            rec = camin.new_recognizer(video=False)
            g = camin.recognize_image(rec, np.full((240, 320, 3), 200, np.uint8))
            rec.close()
            lines.append("손짓 알아보기(포장 후): 모델 있음 %r, 빈 화면 결과 %r" % (camin.has_model(), g[0] or "손 없음"))
            ok = ok and camin.has_model()
        except Exception as e:  # noqa: BLE001
            ok = False
            lines.append("손짓 알아보기(포장 후) 오류: %r" % e)
        import medterms
        d = medterms.diseases()
        lines.append("질병명 %d개, 바로잡기 시험: %r" % (d.count(), medterms.Pack().apply("급성 위장엄으로 내원, 상기도감엄 의심")))
        lines.append("약 이름 낱말 %d개, 바로잡기 시험: %r" % (medterms.drugs().count(), medterms.Pack().apply("타이레롤정 오백 밀리그램 투여, 암노디핀을 복용, 반코미신 1그램 투여")))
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
    import ui
    from ui import App
    import stats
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
    pump(0.2)
    # 동전 모양 막대
    try:
        report.append("동전 모양: %s, 크기 %d" % (app.coin is not None, app.coin.d if app.coin else 0))
        app.root.geometry("+700+500")
        pump(0.3)
        shot("1-coin")
        real0 = app.dictation.is_listening
        app.dictation.is_listening = lambda: True
        app._status("듣는 중… 환자분 혈압은 백이십에", ui.DOT_SPEECH)
        app.coin.draw(force=True)
        pump(0.3)
        shot("1-coin-on")
        app.dictation.is_listening = real0
        app._status("대기 중", ui.DOT_IDLE)
        app.coin._hide_bubble()
        old_lock, old_pin = app.lock, app.pin
        app.pin = app.lock = {"hwnd": 0}
        app.coin.draw(force=True)
        pump(0.2)
        shot("1-coin-pin")
        app.lock, app.pin = old_lock, old_pin
        app.coin.draw(force=True)
        app.coin.open_petals()
        pump(0.3)
        shot("1-coin-petals")
        report.append("동전 둘레 단추: %r" % app.coin.petal_keys())
        app.coin.close_petals()
        for size in ("small", "large"):
            app.cfg["coin_size"] = size
            app.set_shape("coin")
            pump(0.2)
            shot("1-coin-" + size)
        app.cfg["coin_size"] = "medium"
        app.coin._enter()
        pump(0.3)
        shot("1-coin-hover")
        app.coin._leave()
        app.set_shape("bar")
        app.root.geometry("+%d+%d" % ((app.root.winfo_screenwidth() - app.root.winfo_reqwidth()) // 2,
                                       app.root.winfo_screenheight() - app.root.winfo_reqheight() - 90))
        pump(0.3)
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("동전 시험 오류: %r\n%s" % (e, traceback.format_exc()))
        if getattr(app, "coin", None) is not None:
            app.set_shape("bar")
    shot("1-bar")
    real = app.dictation.is_listening
    app.dictation.is_listening = lambda: True
    app.btn_mic.configure(text="멈춤", bg=ui.LIVE)
    app._status("듣는 중…", ui.DOT_LISTEN)
    pump(0.2)
    shot("1c-bar-on")
    app.btn_mic.configure(text="말하기", bg=ui.KEY)
    report.append("막대 흐리게: 꺼짐 투명도→켜짐 %s, 글자색 %s" % (app.root.attributes("-alpha"), app.status.cget("fg")))
    app.dictation.is_listening = real
    pump(0.2)
    # 막대 단추 바꾸기: '지우기'·'상병'을 넣고 '기록'을 빼 본다.
    app.cfg["bar_buttons"] = ["mode", "mic", "undo", "phrases", "disease", "settings", "close"]
    app.layout_bar()
    pump(0.2)
    shot("1d-bar-custom")
    report.append("막대 단추 바꾸기: %r" % [w.cget("text") for w in sorted(
        (b for b in app.bar_btns.values() if b.winfo_ismapped()), key=lambda b: b.grid_info().get("column", 0))])
    app.cfg["bar_buttons"] = list(ui.BAR_DEFAULT)
    # 막대 색·크기·최소화
    try:
        app.lock = {"hwnd": 1, "ctrl": None, "exe": "messenger.exe", "title": "김간호사"}
        app._show_lock()
        app.layout_bar()
        shot("1g-bar-lock")
        for theme in ("light", "blue", "contrast"):
            app.cfg["bar_theme"] = theme
            app.recolor_bar()
            shot("1h-bar-%s" % theme)
        app.cfg["bar_theme"], app.cfg["bar_colors"] = "custom", {"bg": "#5B21B6", "fg": "#FFFFFF", "edge": "#F472B6", "lock": "#FBCFE8"}
        app.recolor_bar()
        shot("1i-bar-custom-color")
        app.cfg["bar_size"] = "small"
        app.layout_bar()
        shot("1j-bar-small")
        app.toggle_minimize()
        shot("1k-bar-min")
        app.toggle_minimize()
        app.cfg["bar_size"], app.cfg["bar_theme"] = "normal", "dark"
        app.recolor_bar()
        app.layout_bar()
        app.lock = None
        app.lock_lbl.grid_remove()
        b0 = app.cfg.get("busy_mode")
        app.toggle_autolock()
        b1 = app.cfg.get("busy_mode")
        app.toggle_autolock()
        report.append("자동 고정 단축키: %s → %s → %s" % (b0, b1, app.cfg.get("busy_mode")))
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("막대 색·크기 시험 오류: %r\n%s" % (e, traceback.format_exc()))
    app.layout_bar()
    pump(0.2)
    app.fold()
    pump(0.2)
    shot("1e-bar-fold")
    report.append("막대 접기: 너비 %d → " % app.root.winfo_width())
    app.unfold()
    pump(0.2)
    report[-1] += "펼침 너비 %d" % app.root.winfo_width()
    app.cfg["cursor_dot"] = True
    app.dictation.is_listening = lambda: True
    app._cursor_dot_tick()
    pump(0.2)
    shot("1f-cursor-dot")
    report.append("커서 옆 점: %s" % (app.cursor_dot is not None and app.cursor_dot.state()))
    app.dictation.is_listening = real
    app._cursor_dot_tick()
    app.cfg["cursor_dot"] = False
    try:
        winio.beep("on")
        report.append("시작 소리: OK")
    except Exception as e:  # noqa: BLE001
        report.append("시작 소리: 오류 %r" % e)
    app.cfg["my_name"] = "노상엽"
    report.append("자동 채움: %s" % app.fill_vars("{오늘}({요일}) {지금} 작성자 {내 이름} {모름}"))
    for said in ("설정 열어 줘", "문구 보여 줘", "막대 숨겨"):
        handled = app._command(said)
        report.append("말 명령 '%s': %s, 설정 창 %s, 문구 창 %s" % (said, handled, app.settings is not None and app.settings.winfo_exists(),
                                                             app.popup is not None))
        if app.settings is not None and app.settings.winfo_exists():
            app.settings.destroy()
        if app.popup is not None:
            app._close_popup()
    report.append("단축키 등록 (다시 말하기 포함): %r" % ([k for k in ("hotkey_redo",) if app.cfg.get(k)],))
    app.toggle_mode()
    shot("1b-bar-talk")
    report.append("모드 단추: 대화 모드 열림 %s" % (app.summary is not None))
    app.toggle_mode()
    report.append("모드 단추: 작성 모드로 돌아옴 %s, 단추 글자 %r" % (app.summary is None, app.btn_mode.cget("text")))
    app.toggle_phrases()
    shot("2-phrases")
    app.toggle_phrases()
    app.open_settings(first_run=True)
    shot("0-firstrun")
    app.settings.first_run = False
    app.settings.destroy()
    app.open_settings()
    book = app.settings.book
    for i, name in enumerate(("3-general", "3b-extra", "3h-keys", "3e-sound", "3c-apps", "3f-bar", "3g-safety", "4-phrases", "4b-templates", "5-dict",
                              "6-medical", "6c-ai", "6b-move", "7-about")):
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
    import grammar
    sample = "회의는 됬습니다 내일 연락드릴께요 학생와 같이 할수있다 몇일"
    report.append("맞춤법: %s → %s" % (sample, grammar.fix_text(sample)))
    import medterms
    import tabular
    if medterms.diseases().count() == 0:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
        import tools_fetch_kcd
        tools_fetch_kcd.main()
        medterms._JA = None
        medterms._DRUG = None
    sample = "급성 위장엄으로 내원, 상기도감엄 의심, 추간판탈출징"
    report.append("질병명 %d개: %s → %s" % (medterms.diseases().count(), sample, medterms.Pack().apply(sample)))
    normal = ("어제부터 머리가 아프고 열이 났어요. 괜찮았어요 그런데 기침이 심해졌습니다. 오늘 아침에 약을 먹었고 "
              "속이 쓰리고 소화가 안 됩니다. 허리가 아파서 걷기 힘들었습니다. 상태가 호전되어 퇴원하였습니다. "
              "보호자와 상담하였고 다음 외래에서 경과를 보기로 하였습니다. 수술 후 통증 조절 중이며 식사는 잘 하십니다. "
              "환자분께서 설명을 듣고 동의하셨습니다. 혈압약을 계속 복용하시고 금연을 권유했습니다.")
    fixed = medterms.diseases().fix(normal)
    changed = [(a, b) for a, b in zip(normal.split(), fixed.split()) if a != b]
    report.append("질병명 바로잡기 오작동 점검 (보통 문장): 바뀐 낱말 %d개 %r" % (len(changed), changed[:10]))
    fixed = medterms.drugs().fix(normal + " 진통제를 처방했고 해열제 투여함. 수액 1리터 투여")
    changed = [(a, b) for a, b in zip(normal.split(), fixed.split()) if a != b]
    report.append("약 이름 바로잡기 오작동 점검 (보통 문장): 바뀐 낱말 %d개 %r" % (len(changed), changed[:10]))
    tmp = os.path.join(os.environ.get("TEMP", "."), "med_template.csv")
    tabular.write_template(tmp)
    report.append("의학용어 양식 읽기: %r" % tabular.read_pairs(tmp)[:3])
    app.cfg["med_terms"] = [["엔지튜브", "L-tube"]]
    report.append("내 용어: %s" % app.medpack().apply("엔지튜브 삽입함, 씨티 촬영"))
    import engterms
    sample = "어큐트 어펜디사이티스 의심, 하이퍼텐션 다이아비티스 멜리투스 있음, 뉴모니아로 입원, 어제부터 머리가 아파요"
    report.append("영어 용어 (%d개): %s → %s" % (len(engterms.terms().exact), sample, engterms.terms().apply(sample)))
    app.cfg["med_terms"] = []
    # 사전 등록: 고른 글 → 등록 창, 의학용어 탭에서 추가한 말이 바로 바뀌는지
    dlg = ui.TermDialog(app.root, "사전에 등록", "엔지 튜브", "", on_save=lambda *a: None, where="med", replace_option=True)
    pump(0.3)
    shot("9i-register")
    dlg.win.destroy()
    app.add_term("엔지 튜브", "L-tube", "med")
    app.add_term("어펜디사이티스", "Appendicitis", "med")
    report.append("사전 등록 뒤: %s" % app.medpack().apply("엔지 튜브 삽입, 어펜디사이티스 의심"))
    app.cfg["med_terms"] = []
    import numfmt
    sample = "이천이십육 년 십이월 오일, 20261205, 삼만 오천 원, 공일공 일이삼사 오육칠팔, 칠십 프로, 이 일은 사 개"
    report.append("날짜·숫자: %s → %s" % (sample, numfmt.apply(sample, "dot")))
    app.settings._app_dialog(None, lambda r: None)
    shot("3d-appdialog")
    for w in app.settings.winfo_children():
        if isinstance(w, tk.Toplevel):
            w.destroy()
    # 설정 찾기
    try:
        app.settings.find_var.set("비밀번호")
        pump(0.4)
        shot("3i-find")
        report.append("설정 찾기 '비밀번호': %r" % [h[2] for h in getattr(app.settings, "_find_hits", [])][:5])
        app.settings._find_go(0)
        pump(0.4)
        shot("3j-find-go")
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("설정 찾기 시험 오류: %r\n%s" % (e, traceback.format_exc()))
    app.settings.destroy()
    # 처음 길잡이 다섯 단계
    try:
        g = app.open_guide()
        for i in range(5):
            pump(0.3)
            shot("0g-guide-%d" % (i + 1))
            g.go(1) if i < 4 else None
        g.finish()
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("길잡이 시험 오류: %r\n%s" % (e, traceback.format_exc()))
    # 개인정보 경고 · 한영 바꾸기 · 자동 채움 · 고친 것 찾기 · 내 단어 목록 · 문제 보고서
    try:
        import hanen
        app.target_exe, app.target_title = "naverworks.exe", "김간호사"
        app._privacy_test = "mask"
        report.append("개인정보 가리기(메신저): %r" % app._privacy_check("환자 주민번호 900101-1234567, 연락처 010-1234-5678 입니다."))
        app.target_exe, app.target_title = "notepad.exe", "메모"
        report.append("개인정보(메신저 아님): %r" % app._privacy_check("900101-1234567"))
        app._privacy_test = None
        report.append("한영 바꾸기: %r %r" % (hanen.convert("dkssudgktpdy"), hanen.convert("안녕")))
        app.cfg["my_dept"], app.cfg["my_phone"] = "원무팀", "2349"
        report.append("자동 채움: %s" % app.fill_vars("{오늘}({요일}) 어제 {어제} 내일 {내일} {부서} {내 전화}"))
        report.append("고친 것 찾기: %r" % app.learn_pairs("처방: 암노디핀을 복용, 반코미신 투여", "처방: 암로디핀을 복용, 반코마이신 투여",
                                                        "암노디핀을 복용, 반코미신 투여"))
        app.cfg["dict"] = [["암노디핀", "암로디핀"], ["반코미신", "반코마이신"]]
        hp = app._write_hotwords()
        n = sum(1 for _ in open(hp, encoding="utf-8")) if hp else 0
        report.append("내 단어 목록: %s줄 (첫 줄 %r)" % (n, open(hp, encoding="utf-8").readline().strip() if hp else None))
        app.cfg["dict"] = []
        import report as rpt
        import zipfile
        rp = rpt.make(app, os.environ.get("TEMP", "."))
        report.append("문제 보고서: %s, 들어 있는 것 %r" % (os.path.basename(rp), zipfile.ZipFile(rp).namelist()))
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("새 기능 시험 오류: %r\n%s" % (e, traceback.format_exc()))
    # 내 단어 살리기 · 칸 안 낱말 · PC 소리 · 말로 쓴 양 · 사용자 · 인식률 점검 · 고친 낱말 보이기
    try:
        import mywords
        import numpy as np
        app.cfg["dict"] = [["아목시실린", "아목시실린"], ["반코마이신", "반코마이신"], ["원무팀", "원무팀"]]
        app._write_hotwords()
        report.append("내 단어 살리기: %r" % (app.fixer.fix("아목시시린을 처방하고 반코마이씬 투여, 원무팀에 연락")[0],))
        report.append("흔한 말 보호: %r" % (app.fixer.fix("있지만 하는 일은 그대로")[0],))
        report.append("의학용어 살리기: %r / %r / %r (우대 낱말 %d개)" % (
            app.fixer.fix("만성신포전으로 주 3회 혈액 토석을 받고 있습니다.")[0],
            app.fixer.fix("대상포진으로 발야시클로버를 처방")[0],
            app.fixer.fix("인터넷 검색 결과가 나왔습니다")[0], len(app.fixer.words)))
        import medterms as _mt
        report.append("CT·MRI 바로잡기: %r" % [_mt.fix_imaging(t) for t in (
            "복부시티에서 이상 소견은 없습니다.", "요체엠알아를 촬영할 예정입니다.", "식티와엠마아를 모두 시행",
            "침대 시트를 갈아 주세요.", "맨시티 경기를 봤습니다.")])
        import numfmt as _nf
        report.append("숫자 정리: %r" % [_nf.apply(t) for t in (
            "혈압은 백이십에 팔십입니다", "혈압은 120180 입니다", "체온 삼십팔 점 오 도", "헤모글로빈 구점이 입니다",
            "통증 점수 칠 점 이상", "오백 밀리그램을", "천오백 씨씨", "오후 열 한 시 삼십 오 분", "내선 이삼사구로",
            "혈소판 십오만입니다", "십분 활용", "검사를 3회 실시하였습니다", "이천에서 출발")])
        report.append("약어 바로잡기: %r" % [_mt.fix_spelled(t) for t in (
            "좌측 엠씨에이 인팍으로 입원", "엠씨에이인팍션 의심", "씨알피가 상승", "디브이치가 의심", "호화로운 비치 리조트", "피시방")])
        app.fixer.set_context(mywords.context_words("부에노스아이레스 출장 보고서. 가문비나무 조사 결과를 정리했습니다."))
        report.append("칸 안 낱말: %r (우대 낱말 %d개)" % (app.fixer.fix("부에노스아레스로 출장")[0], len(app.fixer.context)))
        report.append("확인 글로 고침: %r" % (app.fixer.fix("가뭄비나무를 조사", confirm="가문비나무를 조사")[0],))
        app.fixer.set_context([])
        app.cfg["dict"] = []
        app._write_hotwords()
        report.append("고친 낱말 찾기: %r" % app.changed_words("고열압 환자입니다.", "고혈압 환자입니다."))
        app._fixed_notice([("아목시시린", "아목시실린")])
        shot("9n-fixed-notice")
        import pcsound
        rng = np.random.default_rng(3)
        env = np.repeat((rng.random(60) > 0.45).astype(np.float32), 1600)
        sig = (rng.standard_normal(len(env)).astype(np.float32) * env * 0.3)
        sig = np.convolve(sig, np.hanning(30), "same").astype(np.float32)
        other = np.roll(sig, 40000) * 0.9
        lb = pcsound.Loopback()
        lb.ok = True
        t0 = 1000.0
        spk = pcsound.bands(sig, 16000)
        for i, v in enumerate(spk):
            lb._frames.append((t0 + i * 0.01, v))
        mic = np.concatenate([np.zeros(2400, np.float32), sig])[:len(sig)] * 0.2      # 0.15초 늦게 작게 들어옴
        e1 = lb.is_echo(mic[16000:64000], 16000, t0 + 4.0)
        e2 = lb.is_echo(other[16000:64000], 16000, t0 + 4.0)
        report.append("PC 소리 견주기: 같은 소리 %r, 다른 소리 %r" % (e1, e2))
        real = pcsound.Loopback()
        real.start()
        pump(2.5)
        report.append("스피커 소리 듣기: ok=%s 칸 %d개 %s" % (real.ok, len(real._frames), real.err[:80]))
        real.stop()
        app.stats.add("오늘 말로 넣은 글입니다", 2.0)
        app.stats.add("환자분 혈압은 정상입니다", 1.8)
        sw = stats.StatsWindow(app, app.stats)
        pump(0.3)
        shot("9k-stats")
        report.append("말로 쓴 양: 오늘 %r" % (app.stats.summary(1),))
        sw.win.destroy()
        import store as st
        report.append("사용자 추가: %r, %r" % (st.add_user("김간호"), st.profiles()))
        uw = app.open_users() or None
        pump(0.3)
        shot("9l-users")
        for w in root.winfo_children():
            if isinstance(w, tk.Toplevel) and w.title().endswith("사용자"):
                w.destroy()
        app.switch_user("김간호")
        d1 = st.data_dir()
        app.switch_user("기본")
        report.append("사용자 바꾸기: %s → %s (이름 칸 %r)" % (os.path.basename(d1), os.path.basename(st.data_dir()), app.cfg.get("my_name")))
        import acccheck
        res = [("자동·빠름", "fast", 6.2, 0.41), ("아주 가벼움", "tiny", 9.8, 0.30), ("뒤에서 고친 결과", "refine", 5.9, 1.8)]
        report.append("인식률 추천: %r / %r" % (acccheck.recommend(res), acccheck.recommend([("자동·빠름", "fast", 7.0, 0.4), ("아주 가벼움", "tiny", 7.2, 0.3)])))
        report.append("오류율 계산: %.1f%%" % acccheck.error_rate(["고혈압과 당뇨로"], ["고혈압과 당뇨로"]))
        aw = acccheck.AccuracyWindow(app)
        pump(0.3)
        shot("9m-acc-intro")
        aw.close()
        aw = acccheck.AccuracyWindow(app, test_results=res)
        pump(0.3)
        shot("9m-acc-result")
        aw.close()
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("고도화 기능 시험 오류: %r\n%s" % (e, traceback.format_exc()))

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

    # 실시간 입력: 말하는 동안 들어온 낱말을 바로 넣고, 최종 글이 오면 달라진 끝만 고친다.
    text.delete("1.0", "end")
    pump(0.3)
    app.cfg["live_type"], app.mode, app.target = True, "toggle", None
    app.last_out, app.history = "", []
    steps = []
    for part in ("혈압은", "혈압은 백이", "혈압은 백이십에", "혈압은 백이십에 팔십", "혈압은 백이십에 팔십입니다"):
        app._handle("live", part)
        pump(0.15)
        steps.append(text.get("1.0", "end-1c"))
    app._handle("live_cut", None)
    app._handle("text", "혈압은 백이십에 팔십입니다")
    app._handle("seg_done", None)
    pump(0.4)
    final = text.get("1.0", "end-1c")
    report.append("실시간 입력: 중간 %r → 최종 %r" % (steps, final))
    # 말 명령이면 실시간 글을 지우고 명령만 한다.
    app._handle("live", "방금 말 지워")
    pump(0.15)
    mid = text.get("1.0", "end-1c")
    app._handle("live_cut", None)
    app._handle("text", "방금 말 지워 줘")
    app._handle("seg_done", None)
    pump(0.4)
    report.append("실시간 입력 + 말 명령: 중간 %r → 뒤 %r" % (mid, text.get("1.0", "end-1c")))
    # 최종 글 없이 끝난 덩이는 지운다.
    app._handle("live", "음")
    app._handle("live_cut", None)
    app._handle("seg_done", None)
    pump(0.3)
    report.append("실시간 입력 + 최종 글 없음: %r" % text.get("1.0", "end-1c"))
    # 앞 문장의 최종 글을 기다리는 동안 다음 말이 이어서 실시간으로 들어가도, 최종 글로 바르게 고쳐지는지.
    text.delete("1.0", "end")
    app.last_out, app.history = "", []
    pump(0.2)
    for part in ("주민등록증을", "주민 등록증을 보여 주시겠어요"):
        app._handle("live", part)
    app._handle("live_cut", None)
    for part in ("어제부터", "어제부터 기침이"):
        app._handle("live", part)
    pump(0.2)
    mid = text.get("1.0", "end-1c")
    app._handle("text", "주민등록증을 보여주시겠어요?")
    app._handle("seg_done", None)
    pump(0.2)
    mid2 = text.get("1.0", "end-1c")
    app._handle("live", "어제부터 기침이 나요")
    app._handle("live_cut", None)
    app._handle("text", "어제부터 기침이 나요.")
    app._handle("seg_done", None)
    pump(0.3)
    report.append("실시간 입력 (겹침): %r → %r → %r" % (mid, mid2, text.get("1.0", "end-1c")))

    # 자동(빠르게 넣고 뒤에서 고치기): 앞 문장을 정확한 글로 고쳐도 뒤 문장은 그대로 남는지.
    app.cfg["live_type"] = False
    text.delete("1.0", "end")
    app.last_out, app.history, app.hist_meta = "", [], []
    app.input_at = 0.0
    pump(0.2)
    app._handle("seg_id", 901)
    app._handle("text", "타이레롤 오백 밀리그램 처방합니다.")
    app._handle("seg_id", 902)
    app._handle("text", "다음 주에 다시 오세요.")
    pump(0.3)
    before = text.get("1.0", "end-1c")
    app._handle("refine", (901, "타이레놀 오백 밀리그램을 처방합니다."))
    pump(0.4)
    report.append("뒤에서 고치기: %r → %r" % (before, text.get("1.0", "end-1c")))
    app.cfg["live_type"] = True

    # 확인 창이 켜져 있으면 그 창에 실시간으로 받아 적는다 (회색), 말이 끝나면 최종 글로 바뀐다.
    app.cfg["confirm"] = True
    for part in ("어제부터", "어제부터 기침이", "어제부터 기침이 있어요"):
        app._handle("live", part)
        pump(0.1)
    ed = app.editor
    live_shown = ed.get() if ed is not None else None
    shot("9m-live-confirm")
    app._handle("live_cut", None)
    app._handle("text", "어제부터 기침이 있어요")
    app._handle("seg_done", None)
    pump(0.2)
    report.append("실시간 입력 (확인 창): 중간 %r → 최종 %r, 커서 자리 글 %r" % (
        live_shown, ed.get() if ed is not None else None, text.get("1.0", "end-1c")))
    if app.editor is not None:
        app.editor.close()
        app.editor = None
    app.cfg["confirm"] = False
    app.cfg["live_type"], app.mode = False, None

    # 칸 채우기: 칸 여섯 개에 Tab으로 넘기며 활력징후를 넣는다 (호흡은 말하지 않아 빈칸).
    vw = tk.Toplevel(root)
    vw.title("vitals test")
    vw.geometry("620x80+100+340")
    cells = []
    for c, head in enumerate(("SBP", "DBP", "PR", "RR", "BT", "SpO2")):
        tk.Label(vw, text=head).grid(row=0, column=c)
        e = tk.Entry(vw, width=8)
        e.grid(row=1, column=c, padx=4)
        cells.append(e)
    vw.lift()
    vw.focus_force()
    cells[0].focus_force()
    pump(0.6)
    winio.user32.SetForegroundWindow(winio.user32.GetParent(vw.winfo_id()) or vw.winfo_id())
    cells[0].focus_force()
    pump(0.4)
    app._output("칸 채우기 혈압 백이십에 팔십 맥박 팔십 체온 삼십육 점 오 산소포화도 구십팔")
    pump(1.0)
    report.append("칸 채우기: %r" % [e.get() for e in cells])
    shot("7b-vitals")
    vw.destroy()

    # 넣기 전 확인 창: 말한 글이 확인 창에 모였다가 '넣기'를 누르면 원래 창에 들어가야 한다.
    text.delete("1.0", "end")
    app.target = winio.user32.GetParent(win.winfo_id()) or win.winfo_id()
    app.cfg["confirm"] = True
    app._output("내일 회의 자료를 보내 드릴께요")
    app._output("확인 부탁드립니다")
    shot("9-confirm")
    app._editor_insert()
    pump(1.2)
    report.append("확인 창 넣기: %r" % text.get("1.0", "end-1c"))
    app.cfg["confirm"] = False
    # 말로 고치기: 방금 넣은 것 지우기, 바꾸기
    app.history = []
    app.last_out = ""
    winio.focus_window(app.target)
    pump(0.4)
    app._output("사과를 샀습니다")
    pump(0.5)
    app._output("사과를 배로 바꿔")
    pump(0.6)
    after_replace = text.get("1.0", "end-1c")
    app._output("방금 거 지워")
    pump(0.6)
    report.append("말로 고치기: 바꾸기 뒤 %r, 지우기 뒤 %r" % (after_replace, text.get("1.0", "end-1c")))

    # 말로 키 누르기: '다음 칸'은 Tab, '엔터'는 줄바꿈
    text.delete("1.0", "end")
    winio.focus_window(app.target)
    pump(0.3)
    for said in ("가나", "다음 칸", "다라", "엔터", "마바"):
        app._output(said)
        pump(0.4)
    report.append("말로 키 누르기: %r" % text.get("1.0", "end-1c"))

    # 서식 창: SOAP 칸마다 말하고 '넣기'
    text.delete("1.0", "end")
    app.log_today = True
    app.cfg["log_today"] = True
    app.open_template("SOAP", "S:\nO:\nA:\nP:")
    for said in ("두통이 사흘째 있습니다", "다음 칸", "혈압 120에 80", "다음 칸", "긴장성 두통", "다음 칸", "타이레놀 처방"):
        app._output(said)
        pump(0.2)
    shot("9b-template")
    app._output("넣기")
    pump(1.2)
    report.append("서식 넣기: %r" % text.get("1.0", "end-1c"))

    # 고친 말 배우기: 확인 창에서 같은 말을 두 번 고치면 교정 사전에 더해진다.
    app.cfg["confirm"] = True
    for _ in range(2):
        app._output("엑스레이 검사를 했습니다")
        app.editor.set(app.editor.get().replace("엑스레이", "X-ray"))
        app._editor_insert()
        pump(0.8)
    app.cfg["confirm"] = False
    report.append("고친 말 배우기: 사전 %r" % ([x for x in app.cfg["dict"] if x[1] == "X-ray"],))

    app.toggle_log()
    shot("9c-log")
    app.toggle_log()

    # 키보드·마우스 쓰는 동안 한 말: '모아 두기'면 모아 둔 글 창에 쌓였다가 쓰던 창에 넣는다.
    text.delete("1.0", "end")
    app.last_out = ""
    app.cfg["busy_mode"] = "hold"
    app.paused = True
    app.hold_target = (app.target, "", "")
    app._output("어제부터 기침이 있어요")
    app._output("가래도 조금 있어요")
    pump(0.3)
    shot("9j-hold")
    held = app.editor is not None and app.editor.win.title()
    app.paused = False
    app._editor_insert()
    pump(1.2)
    report.append("모아 두기: 창 %r → 넣은 글 %r" % (held, text.get("1.0", "end-1c")))
    app._output("대화 모드")
    report.append("대화 모드에서 키보드·마우스 쓸 때: %s (type = 계속 들음)" % app.busy_mode())
    app.summary.close()

    # 넣은 글 확인 알림: 숫자·좌우·부정어
    text.delete("1.0", "end")
    app.last_out = ""
    app._output("우측 무릎 통증 없음")
    pump(0.2)
    alert1 = app.status.cget("text")
    shot("9k-alert")

    # 지우기 창: 묻는 창만 띄워 보고 취소한다 (실제로 지우지는 않는다).
    import uninstall

    def _peek():
        for w in root.winfo_children():
            if isinstance(w, tk.Toplevel) and w.title().endswith("지우기"):
                ImageGrab.grab().save(os.path.join(out_dir, "9l-uninstall.png"))
                report.append("지우기 창: 열림")
                w.destroy()
                return
        root.after(300, _peek)
    root.after(800, _peek)
    report.append("지우기 창 결과 (취소): %r" % (uninstall.ask(root),))
    app._output("오늘 상태 좋습니다")
    pump(0.2)
    report.append("확인 알림: %r / 해당 없는 글: %r" % (alert1, app.status.cget("text")))
    # 클립보드: 윈도우 클립보드 기록에서 빼는 표시와 함께 넣고, 정한 시간 뒤 지우기
    app.cfg["clip_clear"] = 1
    app._clip_put("환자 정보 시험", mine=True)
    first = app.root.clipboard_get()
    time.sleep(1.2)
    app._clip_check()
    try:
        after_clear = app.root.clipboard_get()
    except Exception:  # noqa: BLE001
        after_clear = ""
    report.append("클립보드: 넣음 %r → 1초 뒤 %r" % (first, after_clear))
    app.cfg["clip_clear"] = 30

    # 진료 대화 요약: 묻는 말은 빼고 답한 활력징후만 한 줄로 넣는다.
    text.delete("1.0", "end")
    app.last_out = ""
    app._output("대화 요약")
    for said in ("어디가 불편해서 오셨어요?", "어제부터 머리가 아파요", "혈압이 얼마예요?", "백이십에 팔십이요",
                 "체온은요?", "삼십육 점 오 도요", "맥박 팔십 산소포화도 구십팔", "통증은 몇 점 정도예요?", "칠 점이요"):
        app._output(said)
        pump(0.1)
    shot("9d-summary")
    app._output("요약 넣기")
    pump(1.2)
    report.append("대화 요약 넣기: %r" % text.get("1.0", "end-1c"))

    # 화자 구분: 등록한 목소리(의사)와 다른 목소리(환자)를 꾸며서 나눠 적는지 본다.
    import numpy as np
    import store
    rng = np.random.default_rng(1)
    doc, pat = rng.normal(size=192), rng.normal(size=192)
    unit = lambda v: (v / np.linalg.norm(v)).astype(np.float32)
    store.save_voice(unit(doc))
    text.delete("1.0", "end")
    app.last_out = ""
    app._output("대화 요약")
    for who, said in (("d", "어디가 불편해서 오셨어요?"), ("p", "어제부터 머리가 아파요"), ("d", "혈압이 얼마예요?"),
                      ("p", "백이십에 팔십이요"), ("d", "체온 재 볼게요 삼십칠 점 이 도네요"), ("p", "열이 좀 있나요?")):
        app.events.put(("speaker", unit((doc if who == "d" else pat) + rng.normal(size=192) * 0.4)))
        app.events.put(("text", said))
        pump(0.15)
    shot("9e-speakers")
    app._output("대화 넣기")
    pump(1.2)
    report.append("화자별 대화 넣기: %r" % text.get("1.0", "end-1c"))
    store.clear_voice()

    # SOAP로: 대화 모드에서 모은 증상·활력징후가 SOAP 서식의 S·O 칸에 채워지는지
    store.clear_voice()
    app._output("대화 모드")
    for said in ("어디가 불편해서 오셨어요?", "어제부터 머리가 아파요", "열도 나요", "혈압이 얼마예요?", "백삼십에 팔십오요"):
        app._output(said)
        pump(0.1)
    shot("9f-summary-symptom")
    app._output("SOAP로")
    pump(0.3)
    app._output("긴장성 두통")
    app._output("다음 칸")
    app._output("진통제 처방")
    shot("9g-soap")
    text.delete("1.0", "end")
    app.last_out = ""
    app._output("넣기")
    pump(1.2)
    report.append("SOAP로 넣기: %r" % text.get("1.0", "end-1c"))

    # 상병 찾기
    import medterms
    report.append("상병 찾기 '위장염': %r" % medterms.diseases().search("위장염")[:3])
    app.open_disease("폐렴")
    pump(0.3)
    shot("9h-disease")
    if getattr(app, "picker", None) is not None:
        app.picker.win.destroy()
    # 치과·간호 약어, 약 이름
    medterms.save_user_drugs(os.environ.get("TEMP", "."), ["타이레놀정500밀리그램(아세트아미노펜)", "리피토정10밀리그램"])
    medterms.DRUG_USER_DIR = os.environ.get("TEMP", ".")
    medterms._DRUG = None
    sample = "삼육번 엠오디 레진, 아이앤오 체크, 큐포에이치 비에스티, 타이레롤정 오백 밀리그램 투여"
    report.append("치과·간호·약 이름 (약 %d개): %s → %s" % (medterms.drugs().count(), sample, medterms.Pack().apply(sample)))

    # 키보드·마우스 쓰면 잠시 멈춤: 이 프로그램이 보낸 키는 세지 않고, 사람이 친 키(로 꾸민 것)는 센다.
    watch = winio.ActivityWatch()
    watch.poll()
    winio.focus_window(app.target)
    pump(0.2)
    winio.type_text("a")
    pump(0.1)
    own = watch.poll()
    winio.type_text("b")
    winio.last_send = 0.0
    pump(0.1)
    user = watch.poll()
    pump(0.2)
    quiet = watch.poll()
    report.append("입력 중 잠시 멈춤 감지: 이 프로그램 입력 %s, 사용자 입력 %s, 쉴 때 %s" % (own, user, quiet))

    # 마우스를 계속 움직이면 2초 뒤부터 센다 (잠깐 움직인 것은 세지 않는다).
    def wiggle(seconds):
        first = None
        start = time.monotonic()
        step = 6
        while time.monotonic() - start < seconds:
            item = winio.INPUT()
            item.type = 0  # INPUT_MOUSE
            item.u.mi = winio.MOUSEINPUT(step, 0, 0, 0x0001, 0, 0)  # MOUSEEVENTF_MOVE
            winio._send([item])
            winio.last_send = 0.0
            step = -step
            pump(0.1)
            if watch.poll(True, 2.0) and first is None:
                first = time.monotonic() - start
        return first
    watch.reset()
    watch.poll(True, 2.0)
    short = wiggle(1.0)
    pump(0.8)
    long_ = wiggle(3.0)
    report.append("마우스 움직임 감지: 1초 움직임 %r, 3초 움직임에서 처음 센 때 %r초" % (short, long_ and round(long_, 1)))
    win.destroy()

    # 📷 글자 읽어 넣기: 글자 그림을 만들어 윈도우 글자 인식으로 읽어 본다.
    try:
        import ocr
        from PIL import Image, ImageDraw, ImageFont
        langs = ocr.languages()
        report.append("글자 인식 언어: %r" % (langs,))
        samples = [("en", r"C:\Windows\Fonts\arial.ttf", ["Blood pressure 120/80 mmHg,", "pulse 72, temperature 36.5 C.",
                                                              "", "Follow up in two weeks."])]
        if ocr.has_korean():
            for font in (r"C:\Windows\Fonts\malgun.ttf", r"C:\Windows\Fonts\gulim.ttc"):
                if os.path.exists(font):
                    samples.append(("ko", font, ["혈압 120/80, 맥박 72회로 측정되었고", "다음 주에 다시 내원하기로 함.",
                                                 "", "타이레놀 500밀리그램 처방."]))
                    break
        cw = None
        for lang, font, rows in samples:
            img = Image.new("RGB", (900, 260), "white")
            dr = ImageDraw.Draw(img)
            f = ImageFont.truetype(font, 30)
            for i, row in enumerate(rows):
                dr.text((30, 25 + i * 52), row, fill="black", font=f)
            t = time.time()
            lines, used, _l = ocr.recognize(img, lang)
            report.append("글자 읽기(%s, %s): %.1f초, 줄 %d개" % (lang, used, time.time() - t, len(lines)))
            report.append("  합친 글: %r" % ocr.to_text(lines, True))
            report.append("  줄 그대로: %r" % ocr.to_text(lines, False))
        cw = app.open_capture()
        pump(0.5)
        cw._done(lines, used, langs, None)
        pump(0.5)
        shot("9m-capture")
        report.append("글자 읽기 창 글: %r" % cw.text.get("1.0", "end").strip())
        cw.close()
        app.cfg["hotkey_capture"] = app.cfg.get("hotkey_capture")
        report.append("글자 읽기 단축키: %r" % (app.cfg.get("hotkey_capture"),))
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("글자 읽기 시험 오류: %r\n%s" % (e, traceback.format_exc()))

    # 카메라 입력: 손짓 알아보기 (시험 사진) · 종이 키보드 (가상 카메라 화면) · 창
    try:
        import numpy as np
        import cv2
        import camin
        from PIL import Image
        report.append("손짓 모델: %r" % camin.has_model())
        rec = camin.new_recognizer(video=False)
        sample = None
        for name in ("thumb_up", "pointing_up", "victory", "fist", "open_palm"):
            path = os.path.join("testimg", name + ".jpg")
            if not os.path.exists(path):
                continue
            rgb = np.array(Image.open(path).convert("RGB"))
            g, sc, pts = camin.recognize_image(rec, rgb)
            report.append("손짓 사진 %s → %s (%.2f), 손 마디 %s개, 명령 %s" % (
                name, g, sc, len(pts) if pts else 0, camin.GESTURES.get(g, ("", "없음"))[1]))
            if pts and sample is None:
                sample = (rgb, pts, camin.GESTURES.get(g, ("손이 보입니다",))[0])
        rec.close()
        camw = app.open_camera()
        pump(0.5)
        if sample:
            camw.handle("frame", sample)
        pump(0.4)
        shot("9n-camera-gesture")
        sheet = os.path.join(out_dir, "paper.png")
        camin.make_sheet(sheet)
        img = cv2.imread(sheet)
        h, w = img.shape[:2]
        M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]),
                                        np.float32([[180, 60], [800, 90], [900, 500], [60, 470]]))
        cam = cv2.warpPerspective(img, M, (960, 540), borderValue=(90, 90, 90))
        pk = camin.PaperKeyboard()
        found = pk.find_sheet(cv2.cvtColor(cam, cv2.COLOR_BGR2GRAY), 0.0)
        hits = []
        for b in pk.boxes:
            c = M @ np.array([(b[2] + b[4]) / 4, (b[3] + b[5]) / 4, 1.0])
            got = pk.key_at(*pk.to_sheet(c[0] / c[2], c[1] / c[2]))
            hits.append(got is b)
        report.append("종이 키보드: 표식 찾음 %r, 키 %d개 중 %d개 맞음" % (found, len(hits), sum(hits)))
        camw.v_mode.set("paper")
        camw._mode_changed()
        camw.handle("frame", (cv2.cvtColor(cam, cv2.COLOR_BGR2RGB), None, "종이를 찾았습니다 · 손가락을 키 위에 잠깐 멈추세요"))
        pump(0.4)
        shot("9o-camera-paper")
        # 종이 문구판: 문구 7개로 판을 만들어 가상 카메라로 찾고, 칸을 짚어 본다
        app.cfg["phrases"] = [["인사", "안녕하세요. 무엇을 도와드릴까요?"], ["투약 지속", "현재 투약 지속하며 경과 관찰함."],
                              ["검사 예정", "다음 방문 시 혈액검사 예정."], ["생활 교육", "식이·운동 등 생활습관 교육 시행함."],
                              ["재진", "2주 뒤 재진 예정."], ["처방", "처방전 발행함."], ["상담", "보호자와 상담함."]]
        items = app.board_items()
        board = os.path.join(out_dir, "board.png")
        camin.make_sheet(board, board=[t for t, _c in items])
        img = cv2.imread(board)
        h, w = img.shape[:2]
        M = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]),
                                        np.float32([[120, 40], [860, 70], [920, 520], [40, 500]]))
        cam = cv2.warpPerspective(img, M, (960, 540), borderValue=(90, 90, 90))
        pb = camin.PaperKeyboard(len(items))
        found = pb.find_sheet(cv2.cvtColor(cam, cv2.COLOR_BGR2GRAY), 0.0)
        wrong_sheet = camin.PaperKeyboard().find_sheet(cv2.cvtColor(cam, cv2.COLOR_BGR2GRAY), 0.0)
        b = pb.boxes[4]
        c = M @ np.array([(b[2] + b[4]) / 4, (b[3] + b[5]) / 4, 1.0])
        tip = (c[0] / c[2], c[1] / c[2])
        fired = [pb.feed(tip, t) for t in np.arange(0, 3.0, 0.1)]
        fired = [f for f in fired if f]
        report.append("종이 문구판: 칸 %d개, 표식 찾음 %r, 종이 키보드로 잘못 알아봄 %r, 5번 칸 짚기 → %r" % (
            len(items), found, wrong_sheet, fired))
        app.cfg["paper_board"] = [list(x) for x in items]
        camw.v_mode.set("board")
        camw._mode_changed()
        camw.handle("frame", (cv2.cvtColor(cam, cv2.COLOR_BGR2RGB), None, "종이를 찾았습니다 · 손가락을 칸 위에 잠깐 멈추세요"))
        pump(0.4)
        shot("9p-camera-board")
        camw.v_mode.set("gesture")
        camw._mode_changed()
        pump(0.3)
        shot("9q-camera-settings")
        g = camin.GestureGate(camin.gesture_map({"Pointing_Up": "capture", "Thumb_Up": "none"}), 0.4)
        seq = [(n, g.feed(n, t)) for n, t in (("Thumb_Up", 0), ("Thumb_Up", 0.5), ("Pointing_Up", 1.0), ("Pointing_Up", 1.5))]
        report.append("손짓 바꾸기 시험 (검지→글자 읽기, 엄지 위→쓰지 않음, 0.4초): %r" % ([x for x in seq if x[1]],))
        if os.path.exists(camin.face_model_path()):
            fd = camin.new_face_detector()
            for name in ("portrait", "fist"):
                path = os.path.join("testimg", name + ".jpg")
                if os.path.exists(path):
                    report.append("얼굴 찾기 %s → %r" % (name, camin.has_face(fd, np.array(Image.open(path).convert("RGB")))))
            fd.close()
        else:
            report.append("얼굴 찾기 모델 없음")
        camw.close()
        app._camin("command", "enter")
        app._camin("phrase", ("1", 0))
        app._camin("away", True)
        app._camin("away", False)
        report.append("손짓·문구판·자리 비움 처리: 오류 없음")
        # 글자 읽기: 표로 읽기·교정 적용
        tbl = [{"t": "검사명 결과", "x": 10, "y": 10, "h": 20, "w": [{"t": "검사명", "x": 10, "w": 60}, {"t": "결과", "x": 200, "w": 40}]},
               {"t": "Hb 13.2", "x": 10, "y": 42, "h": 20, "w": [{"t": "Hb", "x": 10, "w": 25}, {"t": "13.2", "x": 205, "w": 40}]}]
        app.cfg["ocr_table"], app.cfg["ocr_fix"] = True, True
        report.append("표로 읽기: %r" % app.format_read(tbl))
        app.cfg["ocr_table"] = False
        report.append("읽은 글 교정: %r" % app.fix_read_text("타이레롤정 오백 밀리그램, 암노디핀 복용"))
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("카메라 입력 시험 오류: %r\n%s" % (e, traceback.format_exc()))

    # 메신저 넣기 돕기: 관리자 권한 확인·받는 칸 찾기·규칙 적기
    try:
        fg = winio.user32.GetForegroundWindow()
        report.append("관리자 권한: 이 프로그램 %r, 앞 창 %r, 막힘 %r, 받는 칸 %r(%s), 글자 수 %r" % (
            winio.self_elevated(), winio.window_elevated(fg), winio.blocked_by_admin(fg),
            winio.focus_control(fg), winio.class_name(winio.focus_control(fg) or 0), winio.text_length(winio.focus_control(fg))))
        app.target_exe = "testmessenger.exe"
        app._remember_mode("paste", "shift_enter")
        r1 = app.rule()["input_mode"]
        app._remember_mode("message")
        r2 = app.rule()["input_mode"]
        report.append("넣는 방식 규칙: %s → %s, 받아쓰기 설정 refine=%r mic_warm=%r, 성능 좋은 PC=%r" % (
            r1, r2, app.dictation.opts.get("refine"), app.dictation.opts.get("mic_warm"), __import__("engine").strong_pc()))
        app.cfg["app_rules"] = [x for x in app.cfg["app_rules"] if x[0] != "testmessenger.exe"]
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("메신저 넣기 시험 오류: %r\n%s" % (e, traceback.format_exc()))

    # 처음 칸에 고정: 메모장 A에서 말하기를 켜고 메모장 B를 쓰는 중에 말이 끝나도 A에 들어가는가
    try:
        import ctypes
        import subprocess
        u32 = winio.user32

        def find_notepad(pid, wait=8.0):
            found = []
            proto = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
            end = time.time() + wait
            while time.time() < end and not found:
                def cb(h, _l):
                    p_ = ctypes.c_ulong()
                    u32.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(p_))
                    if p_.value == pid and winio.class_name(h) == "Notepad" and u32.IsWindowVisible(ctypes.c_void_p(h)):
                        found.append(h)
                    return True
                u32.EnumWindows(proto(cb), 0)
                pump(0.2)
            return found[0] if found else None

        def buttons_of(w):
            out = []
            for c in w.winfo_children():
                if c.winfo_class() == "TButton":
                    out.append(c.cget("text"))
                out += buttons_of(c)
            return out

        def edit_of(h):
            return u32.FindWindowExW(ctypes.c_void_p(h), None, "Edit", None) or u32.FindWindowExW(ctypes.c_void_p(h), None, "RichEditD2DPT", None)

        def text_of(ctrl):
            n = winio.text_length(ctrl) or 0
            buf = ctypes.create_unicode_buffer(n + 2)
            u32.SendMessageW(ctypes.c_void_p(ctrl), 0x000D, n + 1, buf)
            return buf.value

        pa = subprocess.Popen(["notepad.exe"])
        pb = subprocess.Popen(["notepad.exe"])
        ha, hb = find_notepad(pa.pid), find_notepad(pb.pid)
        u32.MoveWindow(ctypes.c_void_p(ha), 60, 60, 600, 300, True)
        u32.MoveWindow(ctypes.c_void_p(hb), 700, 60, 600, 300, True)
        ea, eb = edit_of(ha), edit_of(hb)
        report.append("고정 시험 창: A %r(%s) B %r(%s)" % (ha, winio.class_name(ea or 0), hb, winio.class_name(eb or 0)))
        app.headless = False
        app.summary, app.editor = None, None
        app.cfg["busy_mode"], app.cfg["live_type"], app.cfg["input_mode"] = "lock", False, "type"
        app.cfg["app_rules"] = []
        real_listen = app.dictation.is_listening
        app.dictation.is_listening = lambda: True
        winio.focus_window(ha)
        pump(0.6)
        app._set_lock()
        report.append("고정한 칸: %s (A와 같음 %r), 막대 표시 %r" % (
            app.lock and app.lock["exe"], bool(app.lock and app.lock["hwnd"] == ha), app.lock_lbl.cget("text")))
        app.last_out, app.history = "", []
        app._put("첫째 말입니다.")            # A를 쓰는 중: 그냥 들어간다
        pump(0.6)
        winio.focus_window(hb)
        pump(0.6)
        winio.type_text("b")                     # B에서 타자 치는 중
        pump(0.4)
        app._put("둘째 말도 A로.")
        pump(0.8)
        fg_after = u32.GetForegroundWindow()
        report.append("다른 창(B)을 쓰는 중에 넣기: A=%r B=%r, 다시 B로 돌아옴 %r" % (
            text_of(ea), text_of(eb), fg_after == hb))
        shot("8a-lock-bar")
        # 마우스 단추를 누른 채(끌기 중) 끝나지 않으면: 모아 둔 글 창에 보관
        app.lock["ctrl"] = None                # 창을 바꿔야 넣을 수 있는 칸(웹 방식 메신저)인 셈 치고
        u32.mouse_event(0x0002, 0, 0, 0, 0)    # 왼쪽 단추 누름
        pump(0.2)
        t0 = time.time()
        app._put("셋째 말은 보관.")
        held_secs = time.time() - t0
        u32.mouse_event(0x0004, 0, 0, 0, 0)    # 뗌
        pump(0.6)
        report.append("끌기 중 보관: 기다린 %.1f초, 보관 창 %r, 단추 %r, A=%r" % (
            held_secs, app.editor is not None and app.editor.win.title(),
            buttons_of(app.editor.win) if app.editor else None,
            text_of(ea)))
        shot("8b-lock-held")
        if app.editor is not None:
            app.editor.close()
            app.editor = None
        # 붙여넣기 메시지 방식: 창을 바꾸지 않고 A 칸에 바로
        app.cfg["input_mode"] = "message"
        winio.focus_window(hb)
        pump(0.5)
        app._put("넷째는 창 안 바꾸고.")
        pump(0.6)
        report.append("메시지 방식: A=%r, B가 그대로 앞 %r" % (text_of(ea), u32.GetForegroundWindow() == hb))
        # 칸 지정(핀): 자동 고정을 끄고(그냥 넣기) A 칸을 단축키로 지정 → B를 쓰는 중에도, A를 내려 둬도 A로
        app.cfg["input_mode"], app.cfg["busy_mode"] = "type", "type"
        winio.focus_window(ha)
        winio.set_focus_control(ha, ea)
        pump(0.5)
        app.pin_here()
        report.append("칸 지정: %r, 막대 표시 %r" % (bool(app.pin and app.pin["hwnd"] == ha), app.lock_lbl.cget("text")))
        app._pin_mark_tick()
        pump(0.3)
        report.append("화면 핀 보임: %r" % (app.pin_mark is not None and app.pin_mark.state() != "withdrawn"))
        shot("8c-pin")
        winio.focus_window(hb)
        pump(0.5)
        app._set_lock()
        n0 = len(text_of(ea))
        app._put("핀 고정 말.")
        pump(0.5)
        report.append("지정한 칸(B 쓰는 중): A에 들어감 %r, B가 그대로 앞 %r" % (
            "핀 고정 말." in text_of(ea)[n0:], u32.GetForegroundWindow() == hb))
        u32.ShowWindow(ctypes.c_void_p(ha), 6)   # A를 작업 표시줄로 내림
        pump(0.6)
        app._put("내려 둔 창에도.")
        pump(0.6)
        report.append("내려 둔 창에 넣기: %r, A는 그대로 내려가 있음 %r" % (
            "내려 둔 창에도." in text_of(ea), bool(u32.IsIconic(ctypes.c_void_p(ha)))))
        u32.ShowWindow(ctypes.c_void_p(ha), 9)
        winio.focus_window(ha)
        winio.set_focus_control(ha, ea)
        pump(0.5)
        app.pin_here()                         # 같은 칸에서 다시 누르면 풀기
        report.append("같은 칸에서 다시 누르면 풀림: %r" % (app.pin is None))
        app.cfg["busy_mode"] = "lock"
        winio.focus_window(hb)
        pump(0.4)
        app._set_lock()
        # A를 닫으면: 보관
        app.cfg["input_mode"] = "type"
        pa.kill()
        pump(1.0)
        app._put("다섯째는 닫힌 창.")
        pump(0.4)
        report.append("고정한 창이 닫힘: 보관 창 %r" % (app.editor is not None))
        if app.editor is not None:
            app.editor.close()
            app.editor = None
        pb.kill()
        app.dictation.is_listening = real_listen
        app.headless = True
        app.lock = None
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("처음 칸 고정 시험 오류: %r\n%s" % (e, traceback.format_exc()))
        app.headless = True

    # 웹 방식 칸(Edge)에 창을 바꾸지 않고 넣기: textarea / contenteditable, 페이지가 입력을 알아채는지(input 이벤트)
    try:
        import ctypes
        import subprocess
        import tempfile
        import winuia
        u32 = winio.user32
        page = os.path.join(tempfile.mkdtemp(), "uia.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write("""<!doctype html><meta charset=utf-8><title>UIA시험 0</title>
<body style="font:20px sans-serif"><textarea id=t style="width:90%;height:80px" autofocus>처음 글</textarea>
<div id=c contenteditable style="border:1px solid #888;width:90%;height:80px">편집 칸</div>
<script>var n=0;function up(e){n++;document.title='UIA시험 '+n+' '+e.type+' '+(e.target.id)}
t.addEventListener('input',up);c.addEventListener('input',up);
if(location.hash=='#c'){c.focus();var r=document.createRange();r.selectNodeContents(c);r.collapse(false);var s=getSelection();s.removeAllRanges();s.addRange(r);}
</script>""")
        edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
        pn = subprocess.Popen(["notepad.exe"])
        app.headless, app._uia_test = False, True
        app.cfg["busy_mode"], app.cfg["live_type"], app.cfg["input_mode"], app.cfg["uia_insert"] = "lock", False, "type", True
        real_listen = app.dictation.is_listening
        app.dictation.is_listening = lambda: True
        for which in ("t", "c"):
            prof = tempfile.mkdtemp()
            pe = subprocess.Popen([edge, "--no-first-run", "--no-default-browser-check", "--user-data-dir=" + prof,
                                   "--app=file:///" + page.replace("\\", "/") + ("#c" if which == "c" else "")])
            he = None
            end = time.time() + 20
            while time.time() < end and not he:
                pump(0.5)
                he = u32.FindWindowW(None, None)
                found = []
                proto = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

                def cb(h, _l):
                    buf = ctypes.create_unicode_buffer(256)
                    u32.GetWindowTextW(ctypes.c_void_p(h), buf, 256)
                    if buf.value.startswith("UIA시험") and u32.IsWindowVisible(ctypes.c_void_p(h)):
                        found.append(h)
                    return True
                u32.EnumWindows(proto(cb), 0)
                he = found[0] if found else None
            winio.focus_window(he)
            pump(1.5)
            app.pin = None
            report.append("웹 칸(%s) 앞 창 맞음 %r · %s" % (which, u32.GetForegroundWindow() == he, winuia.diag()))
            app._set_lock()
            el = app.lock.get("uia") if app.lock else None
            report.append("웹 칸(%s) 기억: %r, %s" % (which, el is not None, winuia.describe(el) if el is not None else "-"))
            hn = None
            for _ in range(20):
                pump(0.3)
                hn = u32.FindWindowW("Notepad", None)
                if hn:
                    break
            winio.focus_window(hn)
            pump(0.6)
            app.last_out, app.history = "", []
            app._put("창 안 바꾸고 넣음.")
            fg_now = u32.GetForegroundWindow()
            report.append("웹 칸(%s) 넣은 직후 앞 창: 메모장 %r, Edge %r" % (which, fg_now == hn, fg_now == he))
            pump(1.0)
            buf = ctypes.create_unicode_buffer(256)
            u32.GetWindowTextW(ctypes.c_void_p(he), buf, 256)
            report.append("웹 칸(%s) 넣기: 방법 %s, 값 %r, 메모장이 그대로 앞 %r, 페이지가 알아챔(제목) %r" % (
                which, getattr(app, "_away_how", "?"), winuia.value(el) if el is not None else None,
                u32.GetForegroundWindow() == hn, buf.value))
            if which == "t":
                shot("8d-uia-edge")
            pe.kill()
            subprocess.call(["taskkill", "/F", "/IM", "msedge.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            pump(1.0)
        pn.kill()
        app.dictation.is_listening = real_listen
        app.headless, app._uia_test = True, False
        app.lock = None
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("웹 칸 시험 오류: %r\n%s" % (e, traceback.format_exc()))
        app.headless = True

    # 프로그램 고정: 메모장 제목줄 핀 단추를 눌러 고정 → 다른 프로그램을 쓰는 중에도, 메모장을 껐다 켜도 메모장으로
    try:
        import ctypes
        import subprocess
        u32 = winio.user32

        def np_window(pid, wait=8.0):
            end = time.time() + wait
            while time.time() < end:
                for h in winio.windows_of("notepad.exe"):
                    p_ = ctypes.c_ulong()
                    u32.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(p_))
                    if p_.value == pid:
                        return h
                pump(0.2)
            return None

        def np_text(h):
            e = u32.FindWindowExW(ctypes.c_void_p(h), None, "Edit", None)
            n = winio.text_length(e) or 0
            buf = ctypes.create_unicode_buffer(n + 2)
            u32.SendMessageW(ctypes.c_void_p(e), 0x000D, n + 1, buf)
            return buf.value

        app.headless = False
        app.cfg["app_pin"], app.cfg["title_pin"] = "", True
        app.cfg["busy_mode"], app.cfg["input_mode"], app.cfg["live_type"] = "type", "type", False
        app.pin, app.lock, app.app_lock = None, None, None
        real_listen = app.dictation.is_listening
        app.dictation.is_listening = lambda: True
        p1 = subprocess.Popen(["notepad.exe"])
        h1 = np_window(p1.pid)
        u32.MoveWindow(ctypes.c_void_p(h1), 100, 80, 700, 360, True)
        winio.focus_window(h1)
        pump(0.6)
        app._tpin_tick_at = 0
        app._app_pin_tick()
        pump(0.3)
        cb = winio.caption_buttons(h1)
        report.append("제목줄 핀 단추: 보임 %r, 자리 %r, 제목줄 단추 %r" % (
            app.tpin is not None and app.tpin.state() != "withdrawn", getattr(app, "_tpin_geo", None), cb))
        app._tpin_click()
        pump(0.3)
        report.append("핀 누름 → 고정 프로그램 %r, 막대 %r" % (app.cfg.get("app_pin"), app.lock_lbl.cget("text")))
        shot("8e-title-pin")
        pc = subprocess.Popen(["cmd.exe", "/k", "title 다른 프로그램"], creationflags=0x10)    # CREATE_NEW_CONSOLE
        pump(2.0)
        app._set_lock()
        app.last_out, app.history = "", []
        app._put("다른 프로그램 쓰는 중.")
        pump(0.6)
        report.append("다른 프로그램 쓰는 중 넣기: 메모장 %r, 방법 %s" % (np_text(h1), getattr(app, "_away_how", "?")))
        p1.kill()
        pump(0.8)
        p2 = subprocess.Popen(["notepad.exe"])
        h2 = np_window(p2.pid)
        pump(0.5)
        try:
            subprocess.call(["powershell", "-NoProfile", "-Command",
                             "(New-Object -ComObject WScript.Shell).AppActivate('다른 프로그램')"])
        except Exception:  # noqa: BLE001
            pass
        pump(0.8)
        app.last_out = ""
        app._put("다시 켠 메모장에도.")
        pump(0.8)
        report.append("메모장을 껐다 켠 뒤: 새 메모장 %r, 앞 창이 메모장 아님 %r" % (
            np_text(h2), winio.foreground()[1] != "notepad.exe"))
        app._tpin_for = h2
        app._tpin_exe = "notepad.exe"
        app._tpin_click()
        report.append("핀 다시 누름 → 풀림 %r" % (app.cfg.get("app_pin") == ""))
        # 대화방이 여러 개: 같은 프로그램의 창 두 개(방1·방2) 중 방1에 고정 → 방2를 쓰는 중에도 방1로, 방1을 닫으면 모아 둠
        import tempfile
        tdir = tempfile.mkdtemp()
        files = []
        for nm in ("방1.txt", "방2.txt"):
            fp = os.path.join(tdir, nm)
            open(fp, "w", encoding="utf-8").close()
            files.append(fp)
        r1 = subprocess.Popen(["notepad.exe", files[0]])
        g1 = np_window(r1.pid)
        r2 = subprocess.Popen(["notepad.exe", files[1]])
        g2 = np_window(r2.pid)
        pump(0.8)
        app._tpin_for = g1
        app._tpin_click()
        report.append("방1 고정: 프로그램 %r, 대화방 %r, 막대 %r" % (
            app.cfg.get("app_pin"), app.cfg.get("app_pin_room"), app.lock_lbl.cget("text")))
        winio.focus_window(g2)
        pump(0.6)
        app._set_lock()
        app.last_out = ""
        app._put("방1로 가야 함.")
        pump(0.6)
        report.append("방2를 쓰는 중 넣기: 방1 %r, 방2 %r" % (np_text(g1), np_text(g2)))
        winio.focus_window(g1)
        winio.set_focus_control(g1, u32.FindWindowExW(ctypes.c_void_p(g1), None, "Edit", None))
        pump(0.6)
        app.last_out = ""
        app._put("방1에서 바로.")
        pump(0.6)
        report.append("방1을 쓰는 중 넣기: 방1 %r (앞 창 방1 %r, 떨어져 있음 %r, 마지막 넣은 글 %r)" % (
            np_text(g1), u32.GetForegroundWindow() == g1, app._lock_away(), app.last_out))
        r1.kill()
        pump(0.8)
        winio.focus_window(g2)
        pump(0.6)
        app.last_out = ""
        app._put("방1이 닫힘.")
        pump(0.6)
        report.append("방1을 닫은 뒤: 모아 둔 글 창 %r, 방2 %r" % (app.editor is not None, np_text(g2)))
        if app.editor is not None:
            app.editor.close()
            app.editor = None
        r2.kill()
        app.set_app_pin("")
        for pp in (p2, pc):
            pp.kill()
        app.dictation.is_listening = real_listen
        if app.tpin is not None:
            app.tpin.withdraw()
        app.headless, app.lock, app.app_lock = True, None, None
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("프로그램 고정 시험 오류: %r\n%s" % (e, traceback.format_exc()))
        app.headless = True

    # 휴대폰 받기 (블루투스): 블루투스가 없는 PC에서도 오류 없이 안내하는가, 받은 글 처리 경로
    try:
        import btlink
        report.append("휴대폰 받기: 블루투스 있음 %r" % btlink.available())
        ok = app.set_phone_link(True, quiet=True)
        report.append("휴대폰 받기 켜기: %r (%s)" % (ok, getattr(getattr(app, "phone", None), "error", "")))
        app.set_phone_link(False, quiet=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("휴대폰 받기 시험 오류: %r\n%s" % (e, traceback.format_exc()))

    # 고친 것 자동 학습 (메모장) · 비밀번호 칸 막기 (윈폼 비밀번호 칸)
    try:
        import ctypes
        import subprocess
        u32 = winio.user32
        app.headless, app._learn_test = False, True
        app.cfg["busy_mode"], app.cfg["live_type"], app.cfg["input_mode"] = "type", False, "type"
        app.pin, app.lock, app.app_lock, app.cfg["app_pin"] = None, None, None, ""
        pn = subprocess.Popen(["notepad.exe"])
        hn = None
        for _ in range(40):
            pump(0.2)
            for h in winio.windows_of("notepad.exe"):
                hn = h
            if hn:
                break
        en = u32.FindWindowExW(ctypes.c_void_p(hn), None, "Edit", None)
        winio.focus_window(hn)
        winio.set_focus_control(hn, en)
        pump(0.6)
        app.last_out, app.history = "", []
        app._put("처방: 암노디핀을 복용.")
        pump(0.8)
        cur = winio.get_text(en) or ""
        u32.SendMessageW(ctypes.c_void_p(en), 0x000C, 0, ctypes.c_wchar_p(cur.replace("암노디핀", "암로디핀")))
        asked = []
        real_ask = app._learn_ask
        app._learn_ask = lambda pairs: asked.append(pairs)
        app._learn_check()
        app._learn_ask = real_ask
        report.append("고친 것 자동 학습 (메모장): 넣은 글 %r → 물은 것 %r" % (cur, asked))
        app._learn_ask([["암노디핀", "암로디핀"]])
        pump(0.4)
        shot("9j-learn-ask")
        try:
            app._learn_win.destroy()
        except Exception:  # noqa: BLE001
            pass
        pn.kill()
        ps = os.path.join(os.environ.get("TEMP", "."), "pwform.ps1")
        with open(ps, "w", encoding="utf-8-sig") as f:
            f.write("Add-Type -AssemblyName System.Windows.Forms\n$f = New-Object Windows.Forms.Form\n$f.Text = 'pwtest'\n"
                    "$t = New-Object Windows.Forms.TextBox\n$t.UseSystemPasswordChar = $true\n$t.Width = 200\n$f.Controls.Add($t)\n"
                    "$f.Add_Shown({ $f.Activate(); $t.Focus() })\n[void]$f.ShowDialog()\n")
        pp = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps])
        hp = None
        for _ in range(60):
            pump(0.25)
            hp = u32.FindWindowW(None, "pwtest")
            if hp:
                break
        winio.focus_window(hp)
        pump(0.8)
        ctl = winio.focus_control(hp)
        blocked = app._password_target()
        app.last_out = ""
        app._put("비밀번호 말함")
        pump(0.5)
        report.append("비밀번호 칸: 찾음 %r (칸 종류 %s), 넣은 글자 수 %r" % (blocked, winio.class_name(ctl or 0), winio.text_length(ctl) if ctl else None))
        pp.kill()
        app.headless, app._learn_test = True, False
    except Exception as e:  # noqa: BLE001
        import traceback
        report.append("학습·비밀번호 시험 오류: %r\n%s" % (e, traceback.format_exc()))
        app.headless = True

    # 마우스 옆 단추: 가로채서(뒤로 가기 막기) 누름·뗌을 알리는가
    try:
        sb = winio.SideButton()
        sb.set("x1", True)
        pump(0.5)
        winio.user32.mouse_event(0x0080, 0, 0, 1, 0)    # XBUTTON1 누름
        pump(0.3)
        winio.user32.mouse_event(0x0100, 0, 0, 1, 0)    # 뗌
        pump(0.3)
        evs = []
        while True:
            e = sb.poll()
            if not e:
                break
            evs.append(e)
        report.append("마우스 옆 단추(가로채기): 훅 %r (오류 %r), 받은 일 %r" % (
            getattr(sb, "hook_ok", None), getattr(sb, "hook_err", None), evs))
        sb.set("", False)
    except Exception as e:  # noqa: BLE001
        report.append("옆 단추 시험 오류: %r" % e)

    # 말하는 중 Esc로 방금 말 버리기 (엔진): 버린 말은 글이 되지 않는다
    try:
        d = app.dictation
        n0 = d._epoch
        busy = d.discard()
        report.append("Esc 버리기: 번호 %d → %d, 버릴 말 있었음 %r" % (n0, d._epoch, busy))
        d._discard_req = False
    except Exception as e:  # noqa: BLE001
        report.append("Esc 시험 오류: %r" % e)

    # 단축키 시험: Ctrl+Alt+Space 와 Ctrl+Alt+Z 를 눌러 본다.
    report.append("단축키 등록 실패 목록: %r" % (app.hotkeys.failed,))
    K = winio
    for vk in (0x20, ord("Z"), ord("K")):
        K._send([K._key(vk=K.VK_CONTROL), K._key(vk=K.VK_MENU), K._key(vk=vk)])
        pump(0.3)
        K._send([K._key(vk=vk, flags=K.KEYEVENTF_KEYUP), K._key(vk=K.VK_MENU, flags=K.KEYEVENTF_KEYUP),
                 K._key(vk=K.VK_CONTROL, flags=K.KEYEVENTF_KEYUP)])
        pump(0.5)
    report.append("단축키로 받은 신호: %r" % ([k for k in seen if k in ("toggle", "hold_start", "hold_end", "check")],))
    with open(os.path.join(out_dir, "report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n")
    app.quit()
    return 0


def _working_set_mb():
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t), ("PrivateUsage", ctypes.c_size_t)]
    c = PMC()
    c.cb = ctypes.sizeof(c)
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
    k.K32GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return c.WorkingSetSize / 1048576, c.PeakWorkingSetSize / 1048576, c.PrivateUsage / 1048576


def memtest(conf, out_path):
    """인식 방식마다 프로그램이 실제로 쓰는 메모리 (빌드 서버에서 방식마다 따로 켜서 잰다)."""
    import numpy as np
    import engine
    audio = _read_wav(os.path.join(engine.model_dir(), "whisper-small", "0.wav"))
    segs = engine.split_speech(engine.new_vad(), audio)
    base = _working_set_mb()[0]
    rec = live = None
    if conf in ("lean", "auto_low"):
        rec = engine.load_recognizer("sensevoice")
    if conf in ("tiny", "tiny_live"):
        rec = engine.load_recognizer("tiny")
    if conf in ("auto_low", "tiny_live"):
        live = engine.live_recognizer()
    texts = []
    for _ in range(2):
        texts = [engine.recognize(rec, engine.prepare(sg)) for sg in segs] if rec is not None else []
        if live is not None:
            st = live.create_stream()
            for sg in segs:
                st.accept_waveform(engine.RATE, sg)
                while live.is_ready(st):
                    live.decode_stream(st)
    ws, peak, priv = _working_set_mb()
    with open(out_path, "a", encoding="utf-8") as f:
        f.write("%-10s 시작 %4.0fMB → 지금 %4.0fMB (최고 %4.0fMB, 전용 %4.0fMB) %s\n"
                % (conf, base, ws, peak, priv, " / ".join(texts)[:60]))
    return 0


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--selftest":
        return selftest(args[1])
    if len(args) == 3 and args[0] == "--memtest":
        return memtest(args[1], args[2])
    if len(args) == 2 and args[0] == "--uishot":
        return uishot(args[1])
    import tkinter as tk
    from tkinter import messagebox
    import winio
    winio.set_dpi_aware()
    if args[:1] == ["--uninstall"]:
        # 윈도우 '설치된 앱'의 제거 단추나 '지우기.bat'에서 부른다.
        import uninstall
        if "--quiet" in args:
            uninstall.run("--keep-data" not in args, quiet=True)     # 설치 프로그램이 '지우고 새로 설치'로 부를 때
            return 0
        go, remove_data = uninstall.ask()
        if go:
            uninstall.run(remove_data)
        return 0
    if "--update-test" in sys.argv:
        # 업데이트 시험 (빌드 서버용): 최신 버전을 받아 '설치' 단추와 똑같이 덮어쓰고 다시 켠다
        import tempfile
        import updater
        latest = updater.latest_build()
        app_dir = os.path.dirname(sys.executable)
        plan = updater.plan_packs(latest, app_dir)
        src, size = updater.fetch_update(latest, app_dir)
        updater.apply_update(None, "1.1.%d" % latest, src=src)
        with open(os.path.join(tempfile.gettempdir(), "malo_update_test.txt"), "w", encoding="utf-8") as f:
            f.write("%d %d 조각 %s 받은 크기 %.1fMB" % (updater.current_build(), latest,
                                                 ",".join(plan[1]) if plan else "없음(예전 방식)", size / 1048576))
        return 0
    import store
    if not winio.single_instance(wait=10.0 if "--wait-old" in sys.argv else 0.0):
        # 이미 켜져 있다: 켜진 프로그램에 '화면에 다시 보여 줘'를 부탁한다 (숨어 있거나 화면 밖에 있을 때)
        req = os.path.join(store.data_dir(), "show.request")
        try:
            with open(req, "w", encoding="utf-8") as f:
                f.write(str(os.getpid()))
        except OSError:
            pass
        for _ in range(16):
            time.sleep(0.25)
            if not os.path.exists(req):
                return 0                    # 켜진 프로그램이 받아서 화면에 다시 띄웠다
        try:
            os.remove(req)
        except OSError:
            pass
        root = tk.Tk()
        root.withdraw()
        if not messagebox.askyesno("말로 쓰는 키보드 PC",
                                   "이미 켜져 있는데 응답이 없습니다.\n\n이전 프로그램을 끄고 새로 켤까요?"):
            return 0
        root.destroy()
        _kill_others()
        if not winio.single_instance(wait=8.0):
            r2 = tk.Tk()
            r2.withdraw()
            messagebox.showerror("말로 쓰는 키보드 PC", "이전 프로그램을 끄지 못했습니다. PC를 다시 시작한 뒤 켜 주세요.")
            return 0
    safe = _check_last_run(store)
    try:
        import uninstall
        import updater
        uninstall.register("1.1.%d" % updater.current_build())
    except Exception:  # noqa: BLE001
        pass
    from ui import App
    root = tk.Tk()
    app = App(root)
    if safe:
        root.after(3000, lambda: app._notice(safe, 9000))
    root.mainloop()
    _mark_clean(store)
    return 0


def _crash_files(store):
    d = store.root_dir()
    return os.path.join(d, "running.flag"), os.path.join(d, "crash.log")


def _check_last_run(store):
    """지난번에 갑자기 꺼졌으면(정상 종료 표시가 없으면) 꺼지게 했을 만한 기능을 끄고 안전하게 켠다. 안내 글을 돌려준다."""
    import faulthandler
    flag, crash = _crash_files(store)
    try:
        faulthandler.enable(open(crash, "a", encoding="utf-8"))     # 갑자기 꺼질 때 원인을 남긴다
    except OSError:
        pass
    msg = ""
    try:
        n = 0
        if os.path.exists(flag):
            with open(flag, encoding="utf-8") as f:
                parts = f.read().split()
            n = int(parts[1]) + 1 if len(parts) > 1 and parts[1].isdigit() else 1
        if n:
            cfg = store.load()
            changed = []
            if cfg.get("pc_sound"):
                cfg["pc_sound"] = False
                changed.append("PC 소리 무시")
            if n >= 2:
                for key, name, off in (("title_pin", "제목줄 핀", False), ("side_button", "마우스 옆 단추", ""),
                                       ("bar_shape", "동전 모양", "bar"), ("live_type", "실시간 입력", False)):
                    if cfg.get(key) not in (off, None, ""):
                        cfg[key] = off
                        changed.append(name)
            store.save(cfg)
            msg = "지난번에 프로그램이 갑자기 꺼져서 안전하게 켰습니다" + (" (끈 기능: %s)" % ", ".join(changed) if changed else "")
            try:
                import report
                report.log_error("갑자기 꺼진 뒤 다시 켬", RuntimeError("연속 %d번, 끈 기능: %s" % (n, ", ".join(changed) or "없음")))
            except Exception:  # noqa: BLE001
                pass
        with open(flag, "w", encoding="utf-8") as f:
            f.write("%d %d" % (os.getpid(), n))
    except Exception:  # noqa: BLE001
        pass
    return msg


def _mark_clean(store):
    try:
        os.remove(_crash_files(store)[0])
    except OSError:
        pass


def _kill_others():
    """같은 프로그램의 다른 실행(응답 없는 것)을 끈다."""
    import subprocess
    exe = os.path.basename(sys.executable) if getattr(sys, "frozen", False) else None
    if not exe:
        return
    try:
        subprocess.run(["taskkill", "/F", "/IM", exe, "/FI", "PID ne %d" % os.getpid()],
                       capture_output=True, timeout=10, creationflags=0x08000000)
    except Exception:  # noqa: BLE001
        pass
    time.sleep(1.0)


if __name__ == "__main__":
    sys.exit(main())
