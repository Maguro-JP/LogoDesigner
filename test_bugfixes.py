"""報告書 A〜D の再現試験（修正前は失敗するものを含む）。"""
import http.client
import json
import socket
import sys
import threading
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from logo_core import LogoError, validate_spec  # noqa: E402


class TestInvalidUnicodeChars(unittest.TestCase):
    def test_fffe_ffff_rejected_in_brand(self):
        for ch in ["\ufffe", "\uffff"]:
            with self.subTest(ch=hex(ord(ch))), self.assertRaises(LogoError):
                validate_spec({"brand": "Maguro" + ch})

    def test_fffe_ffff_rejected_in_tagline(self):
        for ch in ["\ufffe", "\uffff"]:
            with self.subTest(ch=hex(ord(ch))), self.assertRaises(LogoError):
                validate_spec({"brand": "Maguro", "tagline": "x" + ch})

    def test_lone_surrogate_rejected(self):
        for ch in ["\ud800", "\udfff"]:
            with self.subTest(ch=hex(ord(ch))), self.assertRaises(LogoError):
                validate_spec({"brand": "Maguro" + ch})
            with self.subTest(ch=hex(ord(ch)), field="tagline"), self.assertRaises(LogoError):
                validate_spec({"brand": "Maguro", "tagline": "x" + ch})


class ServerFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server as srv
        cls.srv = srv
        cls.httpd = srv.ThreadingHTTPServer(("127.0.0.1", 0), srv.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            res = conn.getresponse()
            return res.status, res.read()
        finally:
            conn.close()

    def raw(self, payload: bytes):
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as s:
            s.sendall(payload)
            chunks = []
            s.settimeout(5)
            try:
                while True:
                    data = s.recv(65536)
                    if not data:
                        break
                    chunks.append(data)
                    if b"\r\n\r\n" in b"".join(chunks):
                        # read body per Content-Length if present
                        joined = b"".join(chunks)
                        head, _, rest = joined.partition(b"\r\n\r\n")
                        clen = None
                        for line in head.split(b"\r\n"):
                            if line.lower().startswith(b"content-length:"):
                                clen = int(line.split(b":", 1)[1].strip())
                        if clen is not None and len(rest) >= clen:
                            break
            except socket.timeout:
                pass
            return b"".join(chunks)


class TestServerBadInput(ServerFixture):
    def test_deeply_nested_json_returns_400(self):
        body = b"[" * 60000 + b"]" * 60000
        status, data = self.request("POST", "/api/logo?format=svg", body=body,
                                    headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400, data[:200])

    def test_lone_surrogate_brand_returns_400(self):
        body = b'{"brand": "Maguro\\ud800"}'
        status, data = self.request("POST", "/api/logo?format=svg", body=body,
                                    headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400, data[:200])

    def test_non_object_json_returns_400(self):
        for body in [b"[1,2,3]", b'"hello"', b"42", b"null"]:
            with self.subTest(body=body):
                status, data = self.request("POST", "/api/logo?format=svg", body=body,
                                            headers={"Content-Type": "application/json"})
                self.assertEqual(status, 400, data[:200])

    def test_bad_content_length_returns_400(self):
        raw = self.raw(b"POST /api/logo?format=svg HTTP/1.1\r\nHost: x\r\nContent-Length: abc\r\n\r\n")
        self.assertIn(b" 400 ", raw.split(b"\r\n", 1)[0:1][0] if raw else b"", raw[:200])
        self.assertTrue(raw.startswith(b"HTTP/1.1 400") or b"400" in raw.split(b"\r\n")[0], raw[:200])

    def test_fffe_brand_returns_400(self):
        body = json.dumps({"brand": "Maguro\ufffe"}).encode("utf-8")
        status, data = self.request("POST", "/api/logo?format=svg", body=body,
                                    headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400, data[:200])

    def test_valid_request_still_200(self):
        body = json.dumps({"brand": "Maguro"}).encode("utf-8")
        status, data = self.request("POST", "/api/logo?format=svg", body=body,
                                    headers={"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertIn(b"<svg", data)


class TestStaticServing(ServerFixture):
    def test_index_served(self):
        status, data = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"LogoDesigner", data)
        status, _ = self.request("GET", "/index.html")
        self.assertEqual(status, 200)

    def test_repo_files_not_served(self):
        for path in ["/logo_core.py", "/server.py", "/test_logo_core.py",
                     "/atelier_extension/logo_designer/extension.py",
                     "/docs/logo-core.md", "/README.md", "/.git/config"]:
            with self.subTest(path=path):
                status, _ = self.request("GET", path)
                self.assertEqual(status, 404)


class TestSizeFieldHtml(unittest.TestCase):
    def test_size_is_number_input_covering_valid_range(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        # size が 256/512/1024 の select でなく、128〜2048 を入れられる入力欄であること
        self.assertNotIn('<select id="size">', html)
        self.assertRegex(html, r'<input[^>]*type="number"[^>]*id="size"')
        tag = html[html.index('id="size"') - 60: html.index('id="size"') + 120]
        self.assertIn('min="128"', tag)
        self.assertIn('max="2048"', tag)


# --- D: AtelIer 拡張の保存失敗 ---
def _install_fake_qt(save_result=True):
    """PySide6 が無い環境でも extension を読めるよう最小の偽 Qt を入れる。"""
    qt = types.ModuleType("PySide6")
    core = types.ModuleType("PySide6.QtCore")
    gui = types.ModuleType("PySide6.QtGui")
    svg = types.ModuleType("PySide6.QtSvg")
    widgets = types.ModuleType("PySide6.QtWidgets")

    class Qt:
        AlignCenter = 0
        transparent = 0

    class Dummy:
        def __init__(self, *a, **k): pass
        def __call__(self, *a, **k): return Dummy()
        def __getattr__(self, name): return Dummy()

    class QImage:
        Format_ARGB32 = 0
        def __init__(self, *a): pass
        def fill(self, *a): pass
        def save(self, path, fmt): return save_result

    core.Qt = Qt
    gui.QAction = Dummy; gui.QImage = QImage; gui.QPainter = Dummy; gui.QPixmap = Dummy
    svg.QSvgRenderer = Dummy
    for name in ["QComboBox", "QDialog", "QFormLayout", "QHBoxLayout", "QLabel",
                 "QLineEdit", "QMenu", "QPushButton", "QSpinBox", "QVBoxLayout"]:
        setattr(widgets, name, Dummy)
    widgets.QFileDialog = Dummy
    widgets.QMessageBox = Dummy
    sys.modules.update({"PySide6": qt, "PySide6.QtCore": core, "PySide6.QtGui": gui,
                        "PySide6.QtSvg": svg, "PySide6.QtWidgets": widgets})
    return widgets


class TestExtensionSaveFailure(unittest.TestCase):
    def _load_dialog_class(self, save_result=True):
        widgets = _install_fake_qt(save_result=save_result)
        sys.path.insert(0, str(ROOT / "atelier_extension"))
        for mod in list(sys.modules):
            if mod.startswith("logo_designer"):
                del sys.modules[mod]
        import logo_designer.extension as ext
        return ext, widgets

    def _make_dialog(self, ext, widgets, warnings):
        dlg = ext.LogoDialog.__new__(ext.LogoDialog)
        import logo_core
        dlg.core = logo_core
        dlg.current_svg = lambda: "<svg xmlns='http://www.w3.org/2000/svg'></svg>"
        dlg.spec = lambda: {"brand": "Maguro", "size": 512}
        ext.QMessageBox.warning = staticmethod(lambda *a, **k: warnings.append(a))
        return dlg

    def test_svg_save_failure_warns_not_raises(self):
        ext, widgets = self._load_dialog_class()
        warnings = []
        dlg = self._make_dialog(ext, widgets, warnings)
        ext.QFileDialog.getSaveFileName = staticmethod(
            lambda *a, **k: ("/nonexistent-dir-xyz/logo.svg", ""))
        dlg._save_svg()  # 例外が漏れたらここで失敗する
        self.assertTrue(warnings, "SVG 保存失敗が利用者に伝わっていない")

    def test_png_save_failure_warns(self):
        ext, widgets = self._load_dialog_class(save_result=False)
        warnings = []
        dlg = self._make_dialog(ext, widgets, warnings)
        ext.QFileDialog.getSaveFileName = staticmethod(
            lambda *a, **k: ("/tmp/logo-test.png", ""))
        dlg._save_png()
        self.assertTrue(warnings, "PNG 保存失敗（img.save=False）が無言になっている")


if __name__ == "__main__":
    unittest.main()
