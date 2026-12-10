import http.client
import json
from threading import Thread
import unittest

from dashboard import create_server


class LocalServerTests(unittest.TestCase):
    def setUp(self):
        self.server = create_server(0)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)

    def test_local_request_and_origin_validation(self):
        port = self.server.server_port
        origin = f"http://127.0.0.1:{port}"
        from contextlib import closing
        with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5)) as client:
            client.request("GET", "/token")
            response = client.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            token = json.loads(response.read())["token"]
            headers = {"Origin": origin, "X-Local-Token": token, "Content-Type": "application/json"}
            for override in ({"Host": "example.invalid"}, {"Origin": "https://example.invalid"}, {"X-Local-Token": "wrong"}):
                client.request("POST", "/api/sample", body="{}", headers=headers | override)
                response = client.getresponse()
                self.assertEqual(response.status, 403)
                response.read()
            client.request("POST", "/api/sample", body="{}", headers=headers)
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            self.assertIn("schema_version", json.loads(response.read()))
