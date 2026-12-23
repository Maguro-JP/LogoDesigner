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

    class QSaveFile:
        """書く相手の代わり。フォルダーが無ければ開けない。中身は書かない"""
        def __init__(self, path): self.path = Path(path)
        def setDirectWriteFallback(self, on): pass
        def open(self, mode): return self.path.parent.is_dir()
        def write(self, data): return len(data)
        def errorString(self): return "書けません"
        def cancelWriting(self): pass
        def commit(self): return True

    core.Qt = Qt
    core.QSaveFile = QSaveFile
    core.QIODevice = Dummy()
    gui.QAction = Dummy; gui.QImage = QImage; gui.QPainter = Dummy; gui.QPixmap = Dummy
    svg.QSvgRenderer = Dummy
    for name in ["QComboBox", "QDialog", "QFormLayout", "QHBoxLayout", "QLabel",
                 "QLineEdit", "QMenu", "QPushButton", "QSizePolicy", "QSpinBox", "QVBoxLayout"]:
        setattr(widgets, name, Dummy)
    widgets.QFileDialog = Dummy
    widgets.QMessageBox = Dummy
    sys.modules.update({"PySide6": qt, "PySide6.QtCore": core, "PySide6.QtGui": gui,
                        "PySide6.QtSvg": svg, "PySide6.QtWidgets": widgets})
    return widgets


class TestExtensionSaveFailure(unittest.TestCase):
    def setUp(self):
        # 偽の Qt と、それで読んだ拡張を残さない。残すと、あとの試験が本物の窓に偽の部品を渡して落ちる
        def ours():
            return {k: v for k, v in sys.modules.items() if k.split(".")[0] in ("PySide6", "logo_designer")}
        before, path = ours(), list(sys.path)

        def restore():
            for name in ours():
                del sys.modules[name]
            sys.modules.update(before)
            sys.path[:] = path
        self.addCleanup(restore)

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


# --- E: #6 上限いっぱいの文字がキャンバスからはみ出す / #7 文字数の数え方 ---
import re as _re
import shutil as _shutil
import subprocess as _subprocess
import xml.etree.ElementTree as _ET

from logo_core import build_svg as _build_svg

_SVG_NS = {"s": "http://www.w3.org/2000/svg"}


def _long_text_elements(svg, size):
    """brand / tagline の <text> のうち、推定幅が収まる範囲を超えるものを返す。

    推定幅は Python / JS 双方の実装と同じ「1文字あたり最大 font-size」とする
    保守的な見積もり。返り値は (要素, 収まる上限幅) のリスト。
    """
    root = _ET.fromstring(svg)
    over = []
    for el in root.findall(".//s:text", _SVG_NS):
        text = el.text or ""
        if not text:
            continue
        fs = float(el.get("font-size"))
        x = float(el.get("x"))
        if el.get("text-anchor") == "middle":
            limit = size * 0.95
        else:  # 左寄せ（icon-left）: x から右端まで
            limit = size - x
        if len(text) * fs > limit:
            over.append((el, limit))
    return over


class TestTextFitsCanvas(unittest.TestCase):
    """#6: 上限文字数でも brand / tagline がキャンバス幅に収まること。"""

    def test_max_length_text_fits_all_layouts(self):
        for layout in ("icon-top", "icon-left", "text-only"):
            with self.subTest(layout=layout):
                svg = _build_svg({
                    "brand": "W" * 30, "tagline": "x" * 60,
                    "size": 512, "layout": layout,
                })
                over = _long_text_elements(svg, 512)
                self.assertTrue(over, "上限文字数のテキストが検出できない")
                for el, limit in over:
                    tl = el.get("textLength")
                    self.assertIsNotNone(
                        tl, f"{layout}: 推定幅を超えるテキストに textLength が無い: {el.text[:10]}")
                    self.assertLessEqual(float(tl), limit,
                                         f"{layout}: textLength={tl} が上限 {limit} を超える")

    def test_max_length_fullwidth_text_fits(self):
        svg = _build_svg({
            "brand": "あ" * 30, "tagline": "い" * 60, "size": 512, "layout": "icon-top",
        })
        for el, limit in _long_text_elements(svg, 512):
            self.assertIsNotNone(el.get("textLength"))
            self.assertLessEqual(float(el.get("textLength")), limit)

    def test_short_text_is_not_distorted(self):
        # 短い文字に textLength を付けると引き伸ばされてしまうので付けない。
        svg = _build_svg({"brand": "Maguro", "tagline": "hi", "size": 512})
        for el in _ET.fromstring(svg).findall(".//s:text", _SVG_NS):
            if (el.text or "") in ("Maguro", "hi"):
                self.assertIsNone(el.get("textLength"))


_JS_HARNESS = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[1], "utf8");
const script = html.split("<script>")[1].split("</script>")[0];

class El {
  constructor(id) {
    this.id = id; this.value = ""; this.checked = false; this.disabled = false;
    this.textContent = ""; this.innerHTML = ""; this.files = [];
  }
  addEventListener() {}
}
const els = {};
const getEl = id => (els[id] = els[id] || new El(id));
// 既定値（index.html の初期値と同じ）
getEl("brand").value = "Maguro"; getEl("tagline").value = "";
getEl("shape").value = "circle"; getEl("style").value = "monogram";
getEl("layout").value = "icon-top"; getEl("primary").value = "#2563eb";
getEl("accent").value = "#f59e0b"; getEl("background").value = "#ffffff";
getEl("textColor").value = "#111827"; getEl("size").value = "512";
global.document = {
  getElementById: getEl,
  querySelectorAll: () => [],
  createElement: () => new El("tmp"),
  body: { appendChild() {} },
};
global.localStorage = { getItem: () => null, setItem: () => {} };
global.URL = { createObjectURL: () => "blob:x", revokeObjectURL: () => {} };

require("vm").runInThisContext(script);

const out = {};
// #7: 絵文字16個（コードポイント16 / UTF-16 32単位）は Python と同じく通ること
getEl("brand").value = "😀".repeat(16);
getEl("preview").innerHTML = "";
update();
out.emoji16_status = getEl("status").textContent;
out.emoji16_preview_has_svg = getEl("preview").innerHTML.includes("<svg");
// 絵文字31個はコードポイントでも上限超えでエラーになること
getEl("brand").value = "😀".repeat(31);
update();
out.emoji31_status = getEl("status").textContent;
// 絵文字 brand のイニシャルが孤立サロゲートでなく絵文字そのものになること
out.emoji_initials = initials("😀abc");
// #6: JS 版でも上限文字が textLength で収まること
getEl("brand").value = "W".repeat(30);
getEl("tagline").value = "x".repeat(60);
getEl("layout").value = "text-only";
out.svg_textonly = buildSvg(collectSpec());
getEl("layout").value = "icon-left";
out.svg_iconleft = buildSvg(collectSpec());
getEl("layout").value = "icon-top";
out.svg_icontop = buildSvg(collectSpec());
// 短い文字には textLength を付けないこと
getEl("brand").value = "Maguro"; getEl("tagline").value = "hi";
out.svg_short = buildSvg(collectSpec());
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(_shutil.which("node"), "node が無い環境では JS 版を検証できない")
class TestJsParity(unittest.TestCase):
    """#6 / #7 の JS 版（index.html）: Python 版と同じ数え方・同じ収め方。"""

    @classmethod
    def setUpClass(cls):
        proc = _subprocess.run(
            ["node", "-e", _JS_HARNESS, str(ROOT / "index.html")],
            capture_output=True, text=True, timeout=60)
        if proc.returncode != 0:
            raise AssertionError(f"node ハーネスが失敗: {proc.stderr[:500]}")
        import json as _json
        cls.out = _json.loads(proc.stdout.strip().splitlines()[-1])

    def test_js_counts_code_points_not_utf16(self):
        self.assertIn("更新しました", self.out["emoji16_status"],
                      f"絵文字16個が JS で拒否されている: {self.out['emoji16_status']}")
        self.assertTrue(self.out["emoji16_preview_has_svg"])
        self.assertIn("30 文字以内", self.out["emoji31_status"],
                      f"絵文字31個が JS で通ってしまう: {self.out['emoji31_status']}")

    def test_js_emoji_initials_not_lone_surrogate(self):
        self.assertEqual(self.out["emoji_initials"], "😀")

    def test_js_max_length_text_fits(self):
        for key in ("svg_textonly", "svg_iconleft", "svg_icontop"):
            with self.subTest(key=key):
                over = _long_text_elements(self.out[key], 512)
                self.assertTrue(over, f"{key}: 上限文字数のテキストが検出できない")
                for el, limit in over:
                    tl = el.get("textLength")
                    self.assertIsNotNone(tl, f"{key}: textLength が無い")
                    self.assertLessEqual(float(tl), limit)

    def test_js_short_text_is_not_distorted(self):
        for el in _ET.fromstring(self.out["svg_short"]).findall(".//s:text", _SVG_NS):
            if (el.text or "") in ("Maguro", "hi"):
                self.assertIsNone(el.get("textLength"))

    def test_js_inputs_do_not_cap_by_utf16_maxlength(self):
        # maxlength は UTF-16 単位で数えるため、コードポイント統一と両立しない。
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for field in ("brand", "tagline"):
            tag = _re.search(r'<input[^>]*id="%s"[^>]*>' % field, html)
            self.assertIsNotNone(tag)
            self.assertNotIn("maxlength", tag.group(0),
                             f"{field} に maxlength が残っている")


if __name__ == "__main__":
    unittest.main()
