"""알림 영역(작업 표시줄 오른쪽) 아이콘."""


def _image():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, 62, 62), fill="#3B82F6")
    d.rounded_rectangle((24, 12, 40, 38), radius=8, fill="white")
    d.arc((16, 18, 48, 46), 0, 180, fill="white", width=4)
    d.line((32, 46, 32, 53), fill="white", width=4)
    d.line((24, 53, 40, 53), fill="white", width=4)
    return img


def start(put):
    """put(동작 이름)으로 화면 쪽에 알린다. 아이콘을 만들지 못하면 None."""
    try:
        import pystray
    except Exception:  # noqa: BLE001
        return None
    item = lambda text, action, **kw: pystray.MenuItem(text, lambda icon, it: put(action), **kw)
    menu = pystray.Menu(
        item("말하기 / 멈춤", "listen", default=True),
        item("작성 모드 / 대화 모드", "mode"),
        item("막대 보이기 / 숨기기", "bar"),
        item("오늘 넣은 글", "log"),
        item("글자 읽어 넣기 (화면·그림)", "capture"),
        item("카메라 입력 (손짓·종이 키보드)", "camera"),
        item("휴대폰에서 받기 (블루투스) 켜기 / 끄기", "phone"),
        item("이 프로그램에 글이 안 들어가요", "fixapp"),
        item("관리자 권한으로 다시 켜기", "admin"),
        item("설정", "settings"),
        item("사용자 바꾸기", "users"),
        item("말로 쓴 양", "stats"),
        item("내 인식률 점검", "acccheck"),
        item("처음 길잡이", "guide"),
        item("문제 보고서 만들기", "report"),
        item("새 버전 설치", "update"),
        pystray.Menu.SEPARATOR,
        item("끝내기", "quit"),
    )
    try:
        icon = pystray.Icon("MalloKeyboardPC", _image(), "말로 쓰는 키보드 PC", menu)
        icon.run_detached()
        return icon
    except Exception:  # noqa: BLE001
        return None
