import os
import sys


def selftest(out_path: str) -> int:
    """빌드된 exe 안에서 핵심 기능이 도는지 확인한다(빌드 점검용)."""
    lines, ok = [], True

    def check(name, fn):
        nonlocal ok
        try:
            r = fn()
            lines.append(f"[통과] {name} {r or ''}")
        except Exception as e:  # noqa: BLE001
            ok = False
            lines.append(f"[실패] {name}: {e!r}")

    import tempfile

    tmp = tempfile.mkdtemp(prefix="deid_selftest_")

    def t_detect():
        from deid.detect import Collector, build_mapping, replace_text

        t = "환자명: 홍길동  주민등록번호 850101-1234567 전화 010-1234-5678"
        c = Collector([], [])
        c.add_text("a", t)
        mp = build_mapping(c.findings(), {"환자 이름": "부분 가림", "주민등록번호": "부분 가림", "전화번호": "부분 가림"})
        out = replace_text(t, mp)[0]
        assert "홍길동" not in out and "1234567" not in out, out
        return out

    def t_pdf():
        import pymupdf

        from deid.detect import Collector, build_mapping
        from deid.handlers import open_document

        p = os.path.join(tmp, "t.pdf")
        d = pymupdf.open()
        pg = d.new_page()
        pg.insert_font(fontname="kr", fontbuffer=pymupdf.Font("korea").buffer)
        pg.insert_text((60, 80), "환자명: 홍길동   등록번호: 12345678", fontname="kr", fontsize=12)
        d.save(p)
        doc = open_document(p)
        doc.load({})
        c = Collector([], [])
        c.add_text(p, doc.text)
        mp = build_mapping(c.findings(), {"환자 이름": "가명", "등록번호": "전체 가림"})
        o = os.path.join(tmp, "o.pdf")
        doc.save(mp, o, {})
        txt = pymupdf.open(o)[0].get_text()
        assert "홍길동" not in txt and "12345678" not in txt, txt
        return txt.replace("\n", " ")

    def t_ocr():
        from PIL import Image, ImageDraw, ImageFont

        from deid import ocr

        if not ocr.available():
            if "불러오지" in ocr.error():
                raise RuntimeError(ocr.error())
            return "사용 불가: " + ocr.error()
        im = Image.new("RGB", (1000, 200), "white")
        dr = ImageDraw.Draw(im)
        f = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 48)
        dr.text((20, 60), "Phone 010-1234-5678", fill="black", font=f)
        lines_ = ocr.recognize(im)
        assert lines_, "인식 결과 없음"
        return " / ".join(" ".join(w for w, _ in ln) for ln in lines_)

    def t_crypto():
        from deid import secure

        p = os.path.join(tmp, "m.deidmap")
        secure.save_map(p, "test1234", [{"value": "홍길동"}], {})
        assert secure.load_map(p, "test1234")["rows"][0]["value"] == "홍길동"

    def t_report():
        from deid import report

        report.make_report(os.path.join(tmp, "r.pdf"), {"methods": {}, "files": [], "counts": {}, "boxes": {}})

    def t_qt():
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from deid.gui import MainWindow

        app = QApplication.instance() or QApplication([])
        w = MainWindow([])
        w.close()
        return app.applicationName()

    def t_pool():
        import time

        import pymupdf

        from deid import engine
        from deid.detect import Collector, build_mapping

        paths = []
        for k in range(2):
            p = os.path.join(tmp, f"pool{k}.pdf")
            d = pymupdf.open()
            for _ in range(20):
                pg = d.new_page()
                pg.insert_font(fontname="kr", fontbuffer=pymupdf.Font("korea").buffer)
                pg.insert_text((60, 80), "환자명: 홍길동   등록번호: 12345678", fontname="kr", fontsize=12)
            d.save(p)
            paths.append(p)
        opts = {"visual": True, "tmp": tmp, "mask_color": (30, 58, 110)}
        t = time.time()
        docs, errs = engine.analyze(paths, opts, lambda *a: None)
        assert not errs and len(docs) == 2, errs
        c = Collector([], [])
        for p, d in docs.items():
            c.add_text(p, d.text)
        fs = c.findings()
        mp = build_mapping(fs, {"환자 이름": "부분 가림", "등록번호": "전체 가림"})
        jobs = [(docs[p], os.path.join(tmp, f"o{i}.pdf")) for i, p in enumerate(paths)]
        res = engine.make(jobs, mp, opts, lambda *a: None, True, [], lambda d: fs)
        assert all(r["check"] == "이상 없음" for r in res), res
        engine.shutdown()
        return f"코어 {engine.workers()}개, {time.time() - t:.1f}초"

    for name, fn in (("찾기·바꾸기", t_detect), ("병렬 처리", t_pool), ("PDF 처리", t_pdf), ("글자 인식", t_ocr),
                     ("대응표 잠금", t_crypto), ("보고서", t_report), ("화면", t_qt)):
        check(name, fn)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest":
        sys.exit(selftest(sys.argv[2]))
    from deid.gui import main

    sys.exit(main())
