"""휴대폰 연결: 휴대폰 '말로 쓰는 키보드' 앱이 휴대폰 음성 인식(삼성·구글)으로 받아 적은 글을
블루투스로 이 PC에 보내면 받는다. 인터넷·와이파이가 필요 없다 (블루투스 짝 맺기만 해 두면 된다).

받는 방식: 블루투스 RFCOMM(직렬 포트) 서버를 열고, 휴대폰이 찾을 수 있게 서비스 번호(UUID)를 등록한다.
보내는 글: UTF-8, 한 줄에 하나 ("T 글" = 넣을 글, "P" = 연결 확인)."""
import ctypes
import socket
import threading
import uuid
from ctypes import wintypes

SERVICE_UUID = "6d616c6f-6b62-4f00-8e2c-3f0b5c1e7a01"     # 휴대폰 앱과 같은 값
SERVICE_NAME = "말로 쓰는 키보드 PC"


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]

    @classmethod
    def from_uuid(cls, u):
        b = uuid.UUID(u).bytes_le
        g = cls()
        ctypes.memmove(ctypes.byref(g), b, 16)
        return g


class SOCKADDR_BTH(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("addressFamily", wintypes.USHORT), ("btAddr", ctypes.c_ulonglong),
                ("serviceClassId", GUID), ("port", wintypes.ULONG)]


class SOCKET_ADDRESS(ctypes.Structure):
    _fields_ = [("lpSockaddr", ctypes.c_void_p), ("iSockaddrLength", ctypes.c_int)]


class CSADDR_INFO(ctypes.Structure):
    _fields_ = [("LocalAddr", SOCKET_ADDRESS), ("RemoteAddr", SOCKET_ADDRESS),
                ("iSocketType", ctypes.c_int), ("iProtocol", ctypes.c_int)]


class WSAQUERYSETW(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("lpszServiceInstanceName", wintypes.LPWSTR),
                ("lpServiceClassId", ctypes.POINTER(GUID)), ("lpVersion", ctypes.c_void_p),
                ("lpszComment", wintypes.LPWSTR), ("dwNameSpace", wintypes.DWORD),
                ("lpNSProviderId", ctypes.c_void_p), ("lpszContext", wintypes.LPWSTR),
                ("dwNumberOfProtocols", wintypes.DWORD), ("lpafpProtocols", ctypes.c_void_p),
                ("lpszQueryString", wintypes.LPWSTR), ("dwNumberOfCsAddrs", wintypes.DWORD),
                ("lpcsaBuffer", ctypes.POINTER(CSADDR_INFO)), ("dwOutputFlags", wintypes.DWORD),
                ("lpBlob", ctypes.c_void_p)]


AF_BTH = 32
BTHPROTO_RFCOMM = 3
NS_BTH = 16
RNRSERVICE_REGISTER, RNRSERVICE_DELETE = 0, 2


def available():
    """이 PC에서 블루투스 받기를 쓸 수 있는가 (블루투스 장치가 없으면 False)."""
    try:
        s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        s.close()
        return True
    except (OSError, AttributeError):
        return False


class PhoneLink:
    """블루투스로 휴대폰이 보내는 글을 받아 on_text(글)를 부른다 (받는 스레드에서)."""

    def __init__(self, on_text, on_state=None):
        self.on_text = on_text
        self.on_state = on_state or (lambda state, info=None: None)
        self._sock = None
        self._thread = None
        self._stop = False
        self._qs = None
        self.error = ""
        self.connected = None          # 지금 연결된 휴대폰 주소

    def start(self):
        if self._thread is not None:
            return True
        try:
            s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        except (OSError, AttributeError) as e:
            self.error = "이 PC에 블루투스가 없거나 꺼져 있습니다 (%s)" % e
            return False
        bound = False
        for port in [0] + list(range(1, 31)):
            try:
                s.bind(("00:00:00:00:00:00", port))
                bound = True
                break
            except OSError:
                continue
        if not bound:
            s.close()
            self.error = "블루투스 받기 통로를 열지 못했습니다"
            return False
        s.listen(1)
        self._sock = s
        try:
            self._advertise()
        except Exception as e:  # noqa: BLE001
            self.error = "휴대폰이 찾을 수 있게 등록하지 못했습니다 (%r)" % e
        self._stop = False
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()
        self.on_state("waiting")
        return True

    def _advertise(self):
        """휴대폰이 서비스 번호(UUID)로 이 PC를 찾을 수 있게 블루투스 서비스로 등록한다."""
        addr, port = self._sock.getsockname()[:2]
        bth = SOCKADDR_BTH()
        bth.addressFamily = AF_BTH
        bth.btAddr = int(addr.replace(":", ""), 16) if addr else 0
        bth.port = port
        csa = CSADDR_INFO()
        csa.LocalAddr.lpSockaddr = ctypes.cast(ctypes.pointer(bth), ctypes.c_void_p)
        csa.LocalAddr.iSockaddrLength = ctypes.sizeof(bth)
        csa.iSocketType = socket.SOCK_STREAM
        csa.iProtocol = BTHPROTO_RFCOMM
        guid = GUID.from_uuid(SERVICE_UUID)
        qs = WSAQUERYSETW()
        qs.dwSize = ctypes.sizeof(qs)
        qs.lpszServiceInstanceName = SERVICE_NAME
        qs.lpServiceClassId = ctypes.pointer(guid)
        qs.lpszComment = "휴대폰 음성 인식 글 받기"
        qs.dwNameSpace = NS_BTH
        qs.dwNumberOfCsAddrs = 1
        qs.lpcsaBuffer = ctypes.pointer(csa)
        ws = ctypes.WinDLL("ws2_32")
        if ws.WSASetServiceW(ctypes.byref(qs), RNRSERVICE_REGISTER, 0) != 0:
            raise OSError("WSASetService 오류 %d" % ws.WSAGetLastError())
        self._qs = (qs, guid, csa, bth)          # 풀리지 않게 붙잡아 둔다

    def _serve(self):
        while not self._stop:
            try:
                conn, peer = self._sock.accept()
            except OSError:
                break
            self.connected = peer[0] if peer else "?"
            self.on_state("connected", self.connected)
            buf = b""
            try:
                conn.settimeout(None)
                while not self._stop:
                    data = conn.recv(4096)
                    if not data:
                        break
                    buf += data
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        text = line.decode("utf-8", "replace").rstrip("\r")
                        if text.startswith("T ") and text[2:].strip():
                            self.on_text(text[2:].replace("\\n", "\n"))
                        elif text == "P":
                            try:
                                conn.sendall(b"P\n")
                            except OSError:
                                break
            except OSError:
                pass
            finally:
                try:
                    conn.close()
                except OSError:
                    pass
                self.connected = None
                self.on_state("waiting")

    def stop(self):
        self._stop = True
        if self._qs is not None:
            try:
                ctypes.WinDLL("ws2_32").WSASetServiceW(ctypes.byref(self._qs[0]), RNRSERVICE_DELETE, 0)
            except Exception:  # noqa: BLE001
                pass
            self._qs = None
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        self._sock = None
        self._thread = None
        self.on_state("off")
