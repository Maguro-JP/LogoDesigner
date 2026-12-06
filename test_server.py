"""server.py のテスト。実サーバーを一時ポートで起動して HTTP で確かめる。"""

import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer

import server as server_mod


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server_mod.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request(method, path, body=body, headers=headers or {})
        res = conn.getresponse()
        data = res.read()
        conn.close()
        return res.status, data

    def test_index_is_served(self):
        status, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"LogoDesigner", body)

    def test_static_files_are_restricted(self):
        for path in ("/logo_core.py", "/server.py", "/CHANGELOG.md"):
            with self.subTest(path=path):
                status, _ = self.request("GET", path)
                self.assertEqual(status, 404)

    def test_post_valid_spec_returns_svg(self):
        status, body = self.request(
            "POST", "/api/logo?format=svg",
            body=json.dumps({"brand": "Maguro"}),
            headers={"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertIn(b"<svg", body)

    def test_post_invalid_spec_is_400_with_reason(self):
        status, body = self.request(
            "POST", "/api/logo?format=svg",
            body=json.dumps({"brand": "x" * 31}),
            headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        self.assertIn("brand", json.loads(body)["error"])

    def test_post_requires_format_svg(self):
        status, _ = self.request(
            "POST", "/api/logo", body="{}",
            headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
