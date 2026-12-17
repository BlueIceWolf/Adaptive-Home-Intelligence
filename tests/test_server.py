import base64
import json
import time
import unittest
from http.client import HTTPConnection
from threading import Thread

from engine.pairing import PairingStore
from engine.server import EngineServer


class ServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = PairingStore()
        self.pairing_code = "A" * 32
        self.server = EngineServer(
            ("127.0.0.1", 0),
            self.store,
            pairing_codes_enabled=True,
            pairing_admin_code=self.pairing_code,
        )
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(
        self,
        method: str,
        path: str,
        body: dict[str, object] | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, object]]:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        request_headers = dict(headers or {})
        payload = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
            request_headers["Content-Length"] = str(len(payload))
        connection.request(method, path, body=payload, headers=request_headers)
        response = connection.getresponse()
        data = json.loads(response.read())
        connection.close()
        return response.status, data

    def test_health_is_public_and_has_no_credentials(self):
        status, data = self.request("GET", "/health")
        self.assertEqual(status, 200)
        serialized = json.dumps(data)
        self.assertNotIn("pairing", serialized)
        self.assertNotIn("access", serialized)

    def test_pairing_and_authenticated_protocol_request(self):
        status, authorization = self.request(
            "POST",
            "/pairing/request",
            {},
            {"X-AHI-Pairing-Code": self.pairing_code},
        )
        self.assertEqual(status, 201)
        pairing_code = authorization["pairing_code"]
        key = bytes(range(32))
        status, pending = self.request(
            "POST",
            "/pairing/enroll",
            {
                "pairing_code": pairing_code,
                "installation_id": "core-1",
                "access_key": base64.b64encode(key).decode("ascii"),
            },
        )
        self.assertEqual(status, 202)
        status, _ = self.request(
            "POST",
            "/pairing/enroll",
            {
                "pairing_code": pairing_code,
                "installation_id": "core-1",
                "access_key": base64.b64encode(key).decode("ascii"),
                "transaction_id": pending["transaction_id"],
            },
        )
        self.assertEqual(status, 200)

        status, data = self.request(
            "GET",
            "/protocol",
            headers={
                "X-AHI-Installation-ID": "core-1",
                "X-AHI-Access-Key": base64.b64encode(key).decode("ascii"),
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["protocol"]["major"], 1)

        status, data = self.request(
            "POST",
            "/pairing/request",
            {},
            {"X-AHI-Pairing-Code": self.pairing_code},
        )
        self.assertEqual(status, 403)
        self.assertEqual(data["error"], "pairing_disabled")

    def test_protocol_rejects_missing_credentials(self):
        status, data = self.request("GET", "/protocol")
        self.assertEqual(status, 401)
        self.assertEqual(data["error"], "invalid_access_key")

    def test_pairing_is_disabled_by_default(self):
        store = PairingStore()
        server = EngineServer(("127.0.0.1", 0), store)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            connection = HTTPConnection("127.0.0.1", port, timeout=2)
            connection.request("POST", "/pairing/request", body="{}", headers={
                "Content-Type": "application/json",
                "Content-Length": "2",
            })
            response = connection.getresponse()
            self.assertEqual(response.status, 403)
            response.read()
            connection.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_pairing_request_requires_admin_code(self):
        status, _ = self.request("POST", "/pairing/request", {})
        self.assertEqual(status, 401)

    def test_pairing_request_rate_limits_failed_admin_codes(self):
        for _ in range(3):
            status, data = self.request(
                "POST",
                "/pairing/request",
                {},
                {"X-AHI-Pairing-Code": "incorrect"},
            )
            self.assertEqual(status, 401)
            self.assertEqual(
                data["error"], "pairing_admin_authorization_required"
            )

        status, data = self.request(
            "POST",
            "/pairing/request",
            {},
            {"X-AHI-Pairing-Code": self.pairing_code},
        )
        self.assertEqual(status, 429)
        self.assertEqual(data["error"], "pairing_rate_limited")

    def test_rotation_is_staged_and_repeatable(self):
        status, authorization = self.request(
            "POST",
            "/pairing/request",
            {},
            {"X-AHI-Pairing-Code": self.pairing_code},
        )
        self.assertEqual(status, 201)
        pairing_code = authorization["pairing_code"]
        old_key = bytes(range(32))
        status, enrollment = self.request(
            "POST",
            "/pairing/enroll",
            {
                "pairing_code": pairing_code,
                "installation_id": "core-1",
                "access_key": base64.b64encode(old_key).decode("ascii"),
            },
        )
        self.assertEqual(status, 202)
        status, _ = self.request(
            "POST",
            "/pairing/enroll",
            {
                "pairing_code": pairing_code,
                "installation_id": "core-1",
                "access_key": base64.b64encode(old_key).decode("ascii"),
                "transaction_id": enrollment["transaction_id"],
            },
        )
        self.assertEqual(status, 200)

        self.server.pairing_codes_enabled = True
        self.server.pairing_enabled_until = time.time() + 300
        status, authorization = self.request(
            "POST",
            "/pairing/request",
            {},
            {"X-AHI-Pairing-Code": self.pairing_code},
        )
        self.assertEqual(status, 201)
        rotation_code = authorization["pairing_code"]

        new_key = bytes(reversed(range(32)))
        status, pending = self.request(
            "POST",
            "/pairing/rotate",
            {
                "pairing_code": rotation_code,
                "access_key": base64.b64encode(new_key).decode("ascii"),
            },
            {
                "X-AHI-Installation-ID": "core-1",
                "X-AHI-Access-Key": base64.b64encode(old_key).decode("ascii"),
            },
        )
        self.assertEqual(status, 202)
        transaction_id = pending["transaction_id"]

        status, _ = self.request(
            "GET",
            "/protocol",
            headers={
                "X-AHI-Installation-ID": "core-1",
                "X-AHI-Access-Key": base64.b64encode(old_key).decode("ascii"),
            },
        )
        self.assertEqual(status, 200)

        status, _ = self.request(
            "POST",
            "/pairing/rotate",
            {
                "pairing_code": rotation_code,
                "access_key": base64.b64encode(new_key).decode("ascii"),
                "transaction_id": transaction_id,
            },
            {
                "X-AHI-Installation-ID": "core-1",
                "X-AHI-Access-Key": base64.b64encode(old_key).decode("ascii"),
            },
        )
        self.assertEqual(status, 200)

        status, data = self.request(
            "POST",
            "/pairing/request",
            {},
            {"X-AHI-Pairing-Code": self.pairing_code},
        )
        self.assertEqual(status, 403)
        self.assertEqual(data["error"], "pairing_disabled")

        status, _ = self.request(
            "GET",
            "/protocol",
            headers={
                "X-AHI-Installation-ID": "core-1",
                "X-AHI-Access-Key": base64.b64encode(old_key).decode("ascii"),
            },
        )
        self.assertEqual(status, 401)

        status, _ = self.request(
            "GET",
            "/protocol",
            headers={
                "X-AHI-Installation-ID": "core-1",
                "X-AHI-Access-Key": base64.b64encode(new_key).decode("ascii"),
            },
        )
        self.assertEqual(status, 200)

        status, _ = self.request(
            "POST",
            "/pairing/rotate",
            {
                "pairing_code": rotation_code,
                "access_key": base64.b64encode(new_key).decode("ascii"),
                "transaction_id": transaction_id,
            },
            {
                "X-AHI-Installation-ID": "core-1",
                "X-AHI-Access-Key": base64.b64encode(old_key).decode("ascii"),
            },
        )
        self.assertEqual(status, 200)

    def test_oversized_requests_are_rejected(self):
        status, data = self.request(
            "POST",
            "/pairing/enroll",
            {"pairing_code": "x" * 100000},
        )
        self.assertEqual(status, 400)
        self.assertEqual(data["error"], "invalid_request")


if __name__ == "__main__":
    unittest.main()
